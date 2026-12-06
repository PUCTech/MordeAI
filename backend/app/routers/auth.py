from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import eh_admin, usuario_logado
from app.core.config import settings
from app.core.database import get_db
from app.models.models import Usuario
from app.schemas.schemas import (
    TokenResposta,
    UsuarioLogin,
    UsuarioRegistro,
    UsuarioResposta,
)

router = APIRouter(tags=["Autenticação"])


@router.post("/auth/registro", status_code=201, response_model=UsuarioResposta)
def registro(dados: UsuarioRegistro, db: Session = Depends(get_db)):
    existente = db.scalars(
        select(Usuario).where(Usuario.Login == dados.login)
    ).first()
    if existente:
        raise HTTPException(status_code=409, detail="Login já cadastrado")

    senha_hash = bcrypt.hashpw(dados.senha.encode("utf-8"), bcrypt.gensalt())

    novo = Usuario(
        Login=dados.login,
        Senha=senha_hash.decode("utf-8"),
        Nome=dados.nome,
    )
    db.add(novo)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Login já cadastrado")
    db.refresh(novo)

    return UsuarioResposta(
        id=novo.UsuarioID,
        login=novo.Login,
        nome=novo.Nome,
        isAdmin=eh_admin(novo),
    )


@router.post("/auth/login", response_model=TokenResposta)
def login(dados: UsuarioLogin, db: Session = Depends(get_db)):
    if not settings.JWT_SECRET:
        raise HTTPException(status_code=500, detail="JWT_SECRET não configurado")

    usuario = db.scalars(
        select(Usuario).where(Usuario.Login == dados.login)
    ).first()

    if not usuario or not bcrypt.checkpw(
        dados.senha.encode("utf-8"), usuario.Senha.encode("utf-8")
    ):
        raise HTTPException(status_code=401, detail="Login ou senha inválidos")

    payload = {
        "sub": str(usuario.UsuarioID),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_MINUTOS),
    }
    token = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITMO)

    return TokenResposta(token=token)


@router.get("/usuarios/me", response_model=UsuarioResposta)
def perfil(usuario: Usuario = Depends(usuario_logado)):
    return UsuarioResposta(
        id=usuario.UsuarioID,
        login=usuario.Login,
        nome=usuario.Nome,
        isAdmin=eh_admin(usuario),
    )
