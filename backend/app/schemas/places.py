from pydantic import BaseModel, ConfigDict, Field


class PlacesSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Termo de busca, ex: 'restaurante italiano em Pinheiros'")
    max_results: int = Field(default=10, ge=1, le=20, description="Quantidade máxima de restaurantes")


class RestaurantResponse(BaseModel):
    id: int | None = None
    nome: str
    endereco: str
    telefone: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    notaGoogle: float | None = None
    googlePlacesId: str
    tags: list[str] = []

    model_config = ConfigDict(extra="allow")
