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
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

app = FastAPI()

load_dotenv()

JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITMO = "HS256"
JWT_MINUTOS = 60
bearer = HTTPBearer(auto_error=False)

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

def usuario_logado(
    credenciais: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Usuario:
    erro = HTTPException(status_code=401, detail="Token ausente ou inválido")

    # 1. Veio um token?
    if credenciais is None:
        raise erro

    # 2. O token é válido (assinatura e validade)?
    try:
        payload = jwt.decode(
            credenciais.credentials, JWT_SECRET, algorithms=[JWT_ALGORITMO]
        )
    except jwt.InvalidTokenError:
        raise erro

    # 3. O usuário do token ainda existe?
    usuario = db.get(Usuario, int(payload["sub"]))
    if usuario is None:
        raise erro

    return usuario

CODIGOS_ERRO = {
    400: "REQUISICAO_INVALIDA",
    401: "NAO_AUTENTICADO",
    403: "ACESSO_NEGADO",
    404: "NAO_ENCONTRADO",
    409: "CONFLITO",
    500: "ERRO_INTERNO",
}

@app.exception_handler(StarletteHTTPException)
async def tratar_http_exception(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "codigo": CODIGOS_ERRO.get(exc.status_code, "ERRO"),
            "mensagem": str(exc.detail),
            "detalhes": [],
        },
    )

@app.exception_handler(RequestValidationError)
async def tratar_validacao(request: Request, exc: RequestValidationError):
    detalhes = [
        f"{'.'.join(str(p) for p in e['loc'] if p != 'body')}: {e['msg']}"
        for e in exc.errors()
    ]
    return JSONResponse(
        status_code=400,
        content={
            "codigo": CODIGOS_ERRO[400],
            "mensagem": "Dados inválidos",
            "detalhes": detalhes,
        },
    )

@app.exception_handler(Exception)
async def tratar_erro_inesperado(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "codigo": CODIGOS_ERRO[500],
            "mensagem": "Erro interno do servidor",
            "detalhes": [],
        },
    )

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

@app.get("/usuarios/me", response_model=UsuarioResposta)
def perfil(usuario: Usuario = Depends(usuario_logado)):
    return UsuarioResposta(id=usuario.UsuarioID, login=usuario.Login, nome=usuario.Nome)