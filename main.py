import bcrypt
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import Usuario

app = FastAPI()


class UsuarioRegistro(BaseModel):
    login: str
    senha: str
    nome: str


class UsuarioResposta(BaseModel):
    id: int
    login: str
    nome: str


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