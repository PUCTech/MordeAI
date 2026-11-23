import bcrypt
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from database import get_db
from models import Usuario
import os
import jwt
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv

app = FastAPI()

load_dotenv()

JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITMO = "HS256"
JWT_MINUTOS = 60

class UsuarioRegistro(BaseModel):
    login: str
    senha: str
    nome: str


class UsuarioResposta(BaseModel):
    id: int
    login: str
    nome: str


class UsuarioLogin(BaseModel):
    login: str
    senha: str


class TokenResposta(BaseModel):
    token: str


@app.post("/auth/registro", status_code=201, response_model=UsuarioResposta)
def registro(dados: UsuarioRegistro, db: Session = Depends(get_db)):
    # 1. Verifica se o login ja existe
    existente = db.scalars(
        select(Usuario).where(Usuario.Login == dados.login)
    ).first()
    if existente:
        raise HTTPException(status_code=409, detail="Login já cadastrado")

    # 2. Gerar o hash da senha
    senha_hash = bcrypt.hashpw(dados.senha.encode("utf-8"), bcrypt.gensalt())

    # 3. Gravar no banco
    novo = Usuario(
        Login=dados.login,
        Senha=senha_hash.decode("utf-8"),
        Nome=dados.nome,
    )
    db.add(novo)
    db.commit()
    db.refresh(novo)

    # 4. Devolver sem a senha
    return UsuarioResposta(id=novo.UsuarioID, login=novo.Login, nome=novo.Nome)

@app.post("/auth/login", response_model=TokenResposta)
def login(dados: UsuarioLogin, db: Session = Depends(get_db)):
    # 1. Buscar o usuário pelo login
    usuario = db.scalars(
        select(Usuario).where(Usuario.Login == dados.login)
    ).first()

    # 2. Conferir a senha (mesma resposta para "não existe" e "senha errada")
    if not usuario or not bcrypt.checkpw(
        dados.senha.encode("utf-8"), usuario.Senha.encode("utf-8")
    ):
        raise HTTPException(status_code=401, detail="Login ou senha inválidos")

    # 3. Gerar o token
    payload = {
        "sub": str(usuario.UsuarioID),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=JWT_MINUTOS),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITMO)

    # 4. Devolver o token
    return TokenResposta(token=token)