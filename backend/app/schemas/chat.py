from pydantic import BaseModel, Field, field_validator

class ChatMessage(BaseModel):
    role: str = Field(..., description="Papel na conversa: 'user' ou 'assistant'")
    content: str = Field(..., description="Conteudo da mensagem")

class ChatRequest(BaseModel):
    usuario_id: int | None = Field(
        default=None,
        description="Opcional: ID do usuario (quando autenticado via JWT, usa o usuario do token)",
    )
    message: str = Field(..., min_length=1, description="Mensagem ou pergunta atual do usuario")
    history: list[ChatMessage] = Field(default=[], description="Historico de mensagens anteriores da conversa")

class RecommendedRestaurantSummary(BaseModel):
    RestauranteID: int
    Nome: str
    Endereco: str | None = None
    NotaGoogle: float | None = None
    Tags: list[str] = []
    MotivoRecomendacao: str | None = None

class ChatResponse(BaseModel):
    reply: str = Field(..., description="Resposta conversacional do assistente")
    recommended_restaurants: list[RecommendedRestaurantSummary] = Field(
        default=[],
        description="Lista estruturada de restaurantes sugeridos para exibicao em cards no frontend"
    )


class RecomendacaoRequest(BaseModel):
    pergunta: str = Field(..., min_length=1, description="Pergunta ou pedido de recomendacao")
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("pergunta")
    @classmethod
    def _pergunta_nao_vazia(cls, valor: str) -> str:
        limpa = valor.strip()
        if not limpa:
            raise ValueError("A pergunta não pode ser vazia")
        return limpa


class RecomendacaoItem(BaseModel):
    restauranteId: int
    motivo: str
