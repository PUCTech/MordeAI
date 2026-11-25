from pydantic import BaseModel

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