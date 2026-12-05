from datetime import datetime, time
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.auth import usuario_logado
from app.core.database import get_db
from app.models.models import HorarioDeFuncionamento, Restaurante, Tags, Usuario
from app.schemas.schemas import HorarioItem, RestauranteLista, RestauranteResposta

router = APIRouter(prefix="/restaurantes", tags=["Restaurantes"])

FUSO = ZoneInfo("America/Sao_Paulo")


def para_resposta(r: Restaurante) -> RestauranteResposta:
    return RestauranteResposta(
        id=r.RestauranteID,
        nome=r.Nome,
        endereco=r.Endereço,
        telefone=r.Telefone,
        latitude=r.Latitude,
        longitude=r.Longitude,
        notaGoogle=float(r.NotaGoogle) if r.NotaGoogle is not None else None,
        googlePlacesId=r.GooglePlacesID,
        tags=[t.NomeTag for t in r.tags if t.NomeTag],
    )


def buscar_ou_404(db: Session, restaurante_id: int) -> Restaurante:
    r = db.get(Restaurante, restaurante_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Restaurante não encontrado")
    return r


@router.get("", response_model=RestauranteLista)
def listar(
    nome: str | None = None,
    tag: str | None = None,
    pagina: int = Query(1, ge=1),
    tamanho: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
    abertoAgora: bool = False,
):
    consulta = select(Restaurante)
    if nome:
        consulta = consulta.where(Restaurante.Nome.ilike(f"%{nome}%"))
    if tag:
        consulta = consulta.where(
            Restaurante.tags.any(func.lower(Tags.NomeTag) == tag.lower())
        )

    if abertoAgora:
        agora = datetime.now(FUSO)
        dia = agora.isoweekday()  # 1=segunda ... 7=domingo
        hora = agora.time().replace(second=0, microsecond=0)

        no_mesmo_dia = and_(
            HorarioDeFuncionamento.HorarioDeAbertura <= HorarioDeFuncionamento.HorarioDeFechamento,
            HorarioDeFuncionamento.HorarioDeAbertura <= hora,
            hora < HorarioDeFuncionamento.HorarioDeFechamento,
        )
        passa_da_meia_noite = and_(
            HorarioDeFuncionamento.HorarioDeAbertura > HorarioDeFuncionamento.HorarioDeFechamento,
            or_(
                hora >= HorarioDeFuncionamento.HorarioDeAbertura,
                hora < HorarioDeFuncionamento.HorarioDeFechamento,
            ),
        )
        abertos = select(HorarioDeFuncionamento.RestauranteID).where(
            HorarioDeFuncionamento.DiaDaSemana == dia,
            or_(no_mesmo_dia, passa_da_meia_noite),
        )
        consulta = consulta.where(Restaurante.RestauranteID.in_(abertos))

    total = db.scalar(select(func.count()).select_from(consulta.subquery()))
    itens = db.scalars(
        consulta.order_by(Restaurante.RestauranteID)
        .offset((pagina - 1) * tamanho)
        .limit(tamanho)
    ).all()

    return RestauranteLista(itens=[para_resposta(r) for r in itens], total=total)


@router.get("/{restaurante_id}", response_model=RestauranteResposta)
def detalhe(
    restaurante_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    return para_resposta(buscar_ou_404(db, restaurante_id))


def para_horario(h: HorarioDeFuncionamento) -> HorarioItem:
    return HorarioItem(
        diaDaSemana=h.DiaDaSemana,
        abertura=h.HorarioDeAbertura.strftime("%H:%M"),
        fechamento=h.HorarioDeFechamento.strftime("%H:%M"),
    )


@router.get("/{restaurante_id}/horarios", response_model=list[HorarioItem])
def listar_horarios(
    restaurante_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    buscar_ou_404(db, restaurante_id)
    horarios = db.scalars(
        select(HorarioDeFuncionamento)
        .where(HorarioDeFuncionamento.RestauranteID == restaurante_id)
        .order_by(HorarioDeFuncionamento.DiaDaSemana, HorarioDeFuncionamento.HorarioDeAbertura)
    ).all()
    return [para_horario(h) for h in horarios]


@router.put("/{restaurante_id}/horarios", response_model=list[HorarioItem])
def substituir_horarios(
    restaurante_id: int,
    itens: list[HorarioItem],
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    buscar_ou_404(db, restaurante_id)
    for item in itens:
        if item.abertura >= item.fechamento:
            raise HTTPException(
                status_code=400, detail="A abertura deve ser antes do fechamento"
            )
    for antigo in db.scalars(
        select(HorarioDeFuncionamento).where(
            HorarioDeFuncionamento.RestauranteID == restaurante_id
        )
    ).all():
        db.delete(antigo)
    for item in itens:
        db.add(
            HorarioDeFuncionamento(
                RestauranteID=restaurante_id,
                DiaDaSemana=item.diaDaSemana,
                HorarioDeAbertura=time.fromisoformat(item.abertura),
                HorarioDeFechamento=time.fromisoformat(item.fechamento),
            )
        )
    db.commit()
    return itens
