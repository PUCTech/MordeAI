from datetime import datetime, time
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.auth import usuario_admin, usuario_logado
from app.core.database import get_db
from app.models.models import HorarioDeFuncionamento, Restaurante, Tags, Usuario
from app.schemas.schemas import (
    HorarioItem,
    RestauranteAtualizar,
    RestauranteCriar,
    RestauranteLista,
    RestauranteResposta,
    TagContagem,
)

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
    r = db.scalars(
        select(Restaurante)
        .options(selectinload(Restaurante.tags))
        .where(Restaurante.RestauranteID == restaurante_id)
    ).first()
    if r is None:
        raise HTTPException(status_code=404, detail="Restaurante não encontrado")
    return r


# Apenas administradores podem cadastrar manualmente, editar ou excluir restaurantes e horarios.
# Usuarios comuns adicionam restaurantes apenas pela busca/sincronizacao do catalogo (/places/search-and-sync).
@router.post("", status_code=201, response_model=RestauranteResposta)
def criar(
    dados: RestauranteCriar,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_admin),
):
    google_places_id = (dados.googlePlacesId or "").strip() or f"manual-{uuid4()}"
    if dados.googlePlacesId and dados.googlePlacesId.strip():
        existente = db.scalars(
            select(Restaurante).where(Restaurante.GooglePlacesID == google_places_id)
        ).first()
        if existente is not None:
            raise HTTPException(
                status_code=409, detail="Restaurante com este googlePlacesId já existe"
            )

    r = Restaurante(
        Nome=dados.nome,
        Endereço=dados.endereco,
        Telefone=dados.telefone,
        Latitude=dados.latitude,
        Longitude=dados.longitude,
        NotaGoogle=dados.notaGoogle,
        GooglePlacesID=google_places_id,
        tags=[Tags(NomeTag=tag) for tag in dados.tags],
    )
    db.add(r)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Restaurante com este googlePlacesId já existe"
        )
    return para_resposta(buscar_ou_404(db, r.RestauranteID))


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
        dia_anterior = 7 if dia == 1 else dia - 1
        hora = agora.time().replace(second=0, microsecond=0)

        no_mesmo_dia = and_(
            HorarioDeFuncionamento.DiaDaSemana == dia,
            HorarioDeFuncionamento.HorarioDeAbertura <= HorarioDeFuncionamento.HorarioDeFechamento,
            HorarioDeFuncionamento.HorarioDeAbertura <= hora,
            hora < HorarioDeFuncionamento.HorarioDeFechamento,
        )
        vira_meia_noite_hoje = and_(
            HorarioDeFuncionamento.DiaDaSemana == dia,
            HorarioDeFuncionamento.HorarioDeAbertura > HorarioDeFuncionamento.HorarioDeFechamento,
            hora >= HorarioDeFuncionamento.HorarioDeAbertura,
        )
        vira_meia_noite_ontem = and_(
            HorarioDeFuncionamento.DiaDaSemana == dia_anterior,
            HorarioDeFuncionamento.HorarioDeAbertura > HorarioDeFuncionamento.HorarioDeFechamento,
            hora < HorarioDeFuncionamento.HorarioDeFechamento,
        )
        abertos = select(HorarioDeFuncionamento.RestauranteID).where(
            or_(no_mesmo_dia, vira_meia_noite_hoje, vira_meia_noite_ontem)
        )
        consulta = consulta.where(Restaurante.RestauranteID.in_(abertos))

    total = db.scalar(select(func.count()).select_from(consulta.subquery()))
    itens = db.scalars(
        consulta.options(selectinload(Restaurante.tags))
        .order_by(Restaurante.RestauranteID)
        .offset((pagina - 1) * tamanho)
        .limit(tamanho)
    ).all()

    return RestauranteLista(itens=[para_resposta(r) for r in itens], total=total)


@router.get("/tags", response_model=list[TagContagem])
def listar_tags(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    """Lista todas as tags do catalogo ordenadas por frequencia e nome."""
    linhas = db.execute(
        select(Tags.NomeTag, func.count(func.distinct(Tags.RestauranteID)).label("qtd"))
        .group_by(Tags.NomeTag)
        .order_by(func.count(func.distinct(Tags.RestauranteID)).desc(), Tags.NomeTag.asc())
    ).all()
    return [TagContagem(nome=nome, quantidade=qtd) for nome, qtd in linhas if nome]


@router.get("/{restaurante_id}", response_model=RestauranteResposta)
def detalhe(
    restaurante_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    return para_resposta(buscar_ou_404(db, restaurante_id))


@router.put("/{restaurante_id}", response_model=RestauranteResposta)
def atualizar(
    restaurante_id: int,
    dados: RestauranteAtualizar,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_admin),
):
    r = buscar_ou_404(db, restaurante_id)

    novo_google_id = (dados.googlePlacesId or "").strip()
    if novo_google_id and novo_google_id != r.GooglePlacesID:
        conflito = db.scalars(
            select(Restaurante).where(
                Restaurante.GooglePlacesID == novo_google_id,
                Restaurante.RestauranteID != restaurante_id,
            )
        ).first()
        if conflito is not None:
            raise HTTPException(
                status_code=409, detail="Restaurante com este googlePlacesId já existe"
            )
        r.GooglePlacesID = novo_google_id

    r.Nome = dados.nome
    r.Endereço = dados.endereco
    r.Telefone = dados.telefone
    r.Latitude = dados.latitude
    r.Longitude = dados.longitude
    r.NotaGoogle = dados.notaGoogle
    r.tags = [Tags(NomeTag=tag) for tag in dados.tags]

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Restaurante com este googlePlacesId já existe"
        )
    return para_resposta(buscar_ou_404(db, restaurante_id))


@router.delete("/{restaurante_id}", status_code=204)
def remover(
    restaurante_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_admin),
):
    r = buscar_ou_404(db, restaurante_id)
    db.delete(r)
    db.commit()
    return Response(status_code=204)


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
    usuario: Usuario = Depends(usuario_admin),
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
