from pydantic import BaseModel, Field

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
