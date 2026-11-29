from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from auth import usuario_logado
from database import get_db
from models import Restaurante, Tag, Usuario
from schemas import RestauranteResposta, RestauranteLista

router = APIRouter(prefix="/restaurantes", tags=["Restaurantes"])


def para_resposta(r: Restaurante) -> RestauranteResposta:
    return RestauranteResposta(
        id=r.RestauranteID,
        nome=r.Nome,
        endereco=r.Endereco,
        telefone=r.Telefone,
        latitude=r.Latitude,
        longitude=r.Longitude,
        notaGoogle=float(r.NotaGoogle) if r.NotaGoogle is not None else None,
        googlePlacesId=r.GooglePlacesID,
        tags=[t.NomeTag for t in r.tags],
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
):
    consulta = select(Restaurante)
    if nome:
        consulta = consulta.where(Restaurante.Nome.ilike(f"%{nome}%"))
    if tag:
        consulta = consulta.where(
            Restaurante.tags.any(func.lower(Tag.NomeTag) == tag.lower())
        )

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