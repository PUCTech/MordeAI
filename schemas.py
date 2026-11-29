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


class RestauranteResposta(BaseModel):
    id: int
    nome: str
    endereco: str
    telefone: str | None = None
    notaGoogle: float | None = None
    googlePlacesId: str
    tags: list[str]


class RestauranteLista(BaseModel):
    itens: list[RestauranteResposta]
    total: int