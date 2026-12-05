from datetime import date
from pydantic import BaseModel, Field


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
    latitude: float | None = None
    longitude: float | None = None
    notaGoogle: float | None = None
    googlePlacesId: str
    tags: list[str]


class RestauranteLista(BaseModel):
    itens: list[RestauranteResposta]
    total: int


class VisitaCriar(BaseModel):
    restauranteId: int
    dataVisita: date


class VisitaResposta(BaseModel):
    id: int
    restauranteId: int
    dataVisita: date


class FavoritoResposta(BaseModel):
    restauranteId: int


class HorarioItem(BaseModel):
    diaDaSemana: int = Field(ge=1, le=7)
    abertura: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    fechamento: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class ReviewCriar(BaseModel):
    nota: int = Field(ge=1, le=5)
    comentario: str | None = None


class ReviewResposta(BaseModel):
    id: int
    restauranteId: int
    nota: int
    comentario: str | None = None


class ReviewLista(BaseModel):
    itens: list[ReviewResposta]
    total: int
