from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import usuario_logado
from app.core.database import get_db
from app.models.models import Restaurante, Review, Usuario, Visita
from app.schemas.schemas import ReviewCriar, ReviewLista, ReviewResposta

# Decisões em aberto do contrato: o grupo escolhe aqui, sem mexer nas rotas.
REVIEW_EXIGE_VISITA = False
UMA_REVIEW_POR_RESTAURANTE = True

router = APIRouter(tags=["Reviews"])


def para_resposta(r: Review) -> ReviewResposta:
    return ReviewResposta(
        id=r.ReviewID,
        restauranteId=r.RestauranteID,
        nota=r.Nota,
        comentario=r.Comentario,
    )


def review_do_usuario(db: Session, review_id: int, usuario: Usuario) -> Review:
    r = db.get(Review, review_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Review não encontrada")
    if r.UsuarioID != usuario.UsuarioID:
        raise HTTPException(status_code=403, detail="Você não é o autor desta review")
    return r


@router.post(
    "/restaurantes/{restaurante_id}/reviews",
    status_code=201,
    response_model=ReviewResposta,
)
def criar(
    restaurante_id: int,
    dados: ReviewCriar,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    if db.get(Restaurante, restaurante_id) is None:
        raise HTTPException(status_code=404, detail="Restaurante não encontrado")

    if REVIEW_EXIGE_VISITA:
        visitou = db.scalars(
            select(Visita).where(
                Visita.UsuarioID == usuario.UsuarioID,
                Visita.RestauranteID == restaurante_id,
            )
        ).first()
        if visitou is None:
            raise HTTPException(
                status_code=400, detail="Registre uma visita antes de avaliar"
            )

    if UMA_REVIEW_POR_RESTAURANTE:
        ja_avaliou = db.scalars(
            select(Review).where(
                Review.UsuarioID == usuario.UsuarioID,
                Review.RestauranteID == restaurante_id,
            )
        ).first()
        if ja_avaliou:
            raise HTTPException(
                status_code=409, detail="Você já avaliou este restaurante"
            )

    r = Review(
        RestauranteID=restaurante_id,
        UsuarioID=usuario.UsuarioID,
        Nota=dados.nota,
        Comentario=dados.comentario,
    )
    db.add(r)
    db.commit()
    db.refresh(r)
    return para_resposta(r)


@router.get("/restaurantes/{restaurante_id}/reviews", response_model=ReviewLista)
def listar(
    restaurante_id: int,
    pagina: int = Query(1, ge=1),
    tamanho: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    if db.get(Restaurante, restaurante_id) is None:
        raise HTTPException(status_code=404, detail="Restaurante não encontrado")

    filtro = (
        Review.RestauranteID == restaurante_id,
        Review.UsuarioID == usuario.UsuarioID,
    )
    total = db.scalar(select(func.count()).select_from(Review).where(*filtro))
    itens = db.scalars(
        select(Review)
        .where(*filtro)
        .order_by(Review.created_at.desc())
        .offset((pagina - 1) * tamanho)
        .limit(tamanho)
    ).all()
    return ReviewLista(itens=[para_resposta(r) for r in itens], total=total)


@router.put("/reviews/{review_id}", response_model=ReviewResposta)
def atualizar(
    review_id: int,
    dados: ReviewCriar,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    r = review_do_usuario(db, review_id, usuario)
    r.Nota = dados.nota
    r.Comentario = dados.comentario
    db.commit()
    db.refresh(r)
    return para_resposta(r)


@router.delete("/reviews/{review_id}", status_code=204)
def remover(
    review_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    r = review_do_usuario(db, review_id, usuario)
    db.delete(r)
    db.commit()
