from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import usuario_logado
from app.core.database import get_db
from app.models.models import Restaurante, Usuario, Visita
from app.schemas.schemas import VisitaCriar, VisitaResposta

router = APIRouter(prefix="/visitas", tags=["Visitas"])


def para_resposta(v: Visita) -> VisitaResposta:
    return VisitaResposta(
        id=v.VisitaID,
        restauranteId=v.RestauranteID,
        dataVisita=v.DataVisita,
        preco=float(v.ValorGasto) if v.ValorGasto is not None else None,
    )


@router.post("", status_code=201, response_model=VisitaResposta)
def criar(
    dados: VisitaCriar,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    if db.get(Restaurante, dados.restauranteId) is None:
        raise HTTPException(status_code=404, detail="Restaurante não encontrado")
    v = Visita(
        RestauranteID=dados.restauranteId,
        UsuarioID=usuario.UsuarioID,
        DataVisita=dados.dataVisita,
        ValorGasto=dados.preco,
    )
    db.add(v)
    db.commit()
    db.refresh(v)
    return para_resposta(v)


@router.get("", response_model=list[VisitaResposta])
def listar(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    visitas = db.scalars(
        select(Visita)
        .where(Visita.UsuarioID == usuario.UsuarioID)
        .order_by(Visita.DataVisita.desc())
    ).all()
    return [para_resposta(v) for v in visitas]


@router.delete("/{visita_id}", status_code=204)
def remover(
    visita_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    v = db.get(Visita, visita_id)
    if v is None:
        raise HTTPException(status_code=404, detail="Visita não encontrada")
    if v.UsuarioID != usuario.UsuarioID:
        raise HTTPException(status_code=403, detail="Você não é o dono desta visita")
    db.delete(v)
    db.commit()
