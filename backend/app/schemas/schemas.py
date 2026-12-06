from datetime import date
from pydantic import BaseModel, Field, field_validator


class UsuarioRegistro(BaseModel):
    login: str
    senha: str
    nome: str


class UsuarioResposta(BaseModel):
    id: int
    login: str
    nome: str
    isAdmin: bool = False


class UsuarioLogin(BaseModel):
    login: str
    senha: str


class TokenResposta(BaseModel):
    token: str


class RestaurantePayload(BaseModel):
    nome: str = Field(min_length=1)
    endereco: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    telefone: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    notaGoogle: float | None = Field(default=None, ge=0, le=5)
    googlePlacesId: str | None = None

    @field_validator("nome", "endereco")
    @classmethod
    def _nao_vazio(cls, valor: str) -> str:
        limpo = valor.strip()
        if not limpo:
            raise ValueError("Campo obrigatório não pode ser vazio")
        return limpo

    @field_validator("tags")
    @classmethod
    def _normalizar_tags(cls, tags: list[str]) -> list[str]:
        resultado: list[str] = []
        vistas: set[str] = set()
        for tag in tags:
            limpa = tag.strip()
            if limpa and limpa.lower() not in vistas:
                vistas.add(limpa.lower())
                resultado.append(limpa)
        return resultado


class RestauranteCriar(RestaurantePayload):
    pass


class RestauranteAtualizar(RestaurantePayload):
    pass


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


class TagContagem(BaseModel):
    nome: str
    quantidade: int


class RestauranteLista(BaseModel):
    itens: list[RestauranteResposta]
    total: int


class VisitaCriar(BaseModel):
    restauranteId: int
    dataVisita: date
    preco: float | None = Field(default=None, ge=0)


class VisitaResposta(BaseModel):
    id: int
    restauranteId: int
    dataVisita: date
    preco: float | None = None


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
