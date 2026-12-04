import bcrypt
import jwt
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import JWT_SECRET, JWT_ALGORITMO, JWT_MINUTOS, usuario_logado
from database import get_db
from models import Usuario
from schemas import UsuarioRegistro, UsuarioResposta, UsuarioLogin, TokenResposta
from sqlalchemy.exc import IntegrityError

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
        raise HTTPException(status_code=409, detail="Login ou nome já cadastrado")
    db.refresh(novo)

    return UsuarioResposta(id=novo.UsuarioID, login=novo.Login, nome=novo.Nome)


@router.post("/auth/login", response_model=TokenResposta)
def login(dados: UsuarioLogin, db: Session = Depends(get_db)):
    usuario = db.scalars(
        select(Usuario).where(Usuario.Login == dados.login)
    ).first()

    if not usuario or not bcrypt.checkpw(
        dados.senha.encode("utf-8"), usuario.Senha.encode("utf-8")
    ):
        raise HTTPException(status_code=401, detail="Login ou senha inválidos")

    payload = {
        "sub": str(usuario.UsuarioID),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=JWT_MINUTOS),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITMO)

    return TokenResposta(token=token)


@router.get("/usuarios/me", response_model=UsuarioResposta)
def perfil(usuario: Usuario = Depends(usuario_logado)):
    return UsuarioResposta(id=usuario.UsuarioID, login=usuario.Login, nome=usuario.Nome)