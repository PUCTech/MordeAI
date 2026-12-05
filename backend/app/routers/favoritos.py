from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import usuario_logado
from app.core.database import get_db
from app.models.models import Favorito, Restaurante, Usuario
from app.schemas.schemas import FavoritoResposta

router = APIRouter(prefix="/favoritos", tags=["Favoritos"])


@router.put("/{restaurante_id}", response_model=FavoritoResposta)
def favoritar(
    restaurante_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    if db.get(Restaurante, restaurante_id) is None:
        raise HTTPException(status_code=404, detail="Restaurante não encontrado")
    existente = db.scalars(
        select(Favorito).where(
            Favorito.UsuarioID == usuario.UsuarioID,
            Favorito.RestauranteID == restaurante_id,
        )
    ).first()
    if existente is None:  # idempotente: favoritar de novo não duplica
        db.add(Favorito(UsuarioID=usuario.UsuarioID, RestauranteID=restaurante_id))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
    return FavoritoResposta(restauranteId=restaurante_id)


@router.delete("/{restaurante_id}", status_code=204)
def desfavoritar(
    restaurante_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    if db.get(Restaurante, restaurante_id) is None:
        raise HTTPException(status_code=404, detail="Restaurante não encontrado")
    existente = db.scalars(
        select(Favorito).where(
            Favorito.UsuarioID == usuario.UsuarioID,
            Favorito.RestauranteID == restaurante_id,
        )
    ).first()
    if existente:
        db.delete(existente)
        db.commit()
    return Response(status_code=204)


@router.get("", response_model=list[FavoritoResposta])
def listar(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    favoritos = db.scalars(
        select(Favorito).where(Favorito.UsuarioID == usuario.UsuarioID)
    ).all()
    return [FavoritoResposta(restauranteId=f.RestauranteID) for f in favoritos]
