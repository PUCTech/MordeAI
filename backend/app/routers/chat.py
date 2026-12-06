import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.auth import usuario_logado
from app.core.database import get_db
from app.models.models import Usuario
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    RecomendacaoItem,
    RecomendacaoRequest,
)
from app.services.ai_service import generate_chat_recommendation, get_user_gastronomic_profile

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["Assistente de IA & Recomendacoes"])
recomendacoes_router = APIRouter(tags=["Assistente de IA & Recomendacoes"])


@router.post("/recommend", response_model=ChatResponse)
async def chat_recommendation(
    request: ChatRequest,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    """
    Endpoint principal do Concierge MordeAI:
    Recebe a pergunta do usuario autenticado e o historico de conversa,
    cruza com os dados relacionais do SQLAlchemy (favoritos, visitas, reviews),
    e devolve uma recomendacao personalizada gerada pelo Google Gemini.
    """
    if request.usuario_id is not None and request.usuario_id != usuario.UsuarioID:
        raise HTTPException(
            status_code=403,
            detail="Usuario do corpo da requisicao diverge do token autenticado.",
        )

    try:
        history_dicts = [
            {"role": msg.role, "content": msg.content}
            for msg in request.history
        ]

        result = await generate_chat_recommendation(
            usuario_id=usuario.UsuarioID,
            user_message=request.message,
            db=db,
            conversation_history=history_dicts,
        )
        return ChatResponse(
            reply=result["reply"],
            recommended_restaurants=result["recommended_restaurants"],
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception:
        logger.exception("Erro ao processar recomendacao com IA")
        raise HTTPException(
            status_code=500,
            detail="Não foi possível processar a recomendação com a IA no momento.",
        )


@router.get("/profile")
def current_user_gastronomic_profile(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    """Retorna o perfil gastronomico do usuario autenticado via JWT."""
    try:
        return get_user_gastronomic_profile(usuario.UsuarioID, db)
    except Exception:
        logger.exception("Erro ao buscar perfil gastronomico do usuario %s", usuario.UsuarioID)
        raise HTTPException(
            status_code=500,
            detail="Não foi possível carregar seu perfil gastronômico no momento.",
        )


@router.get("/profile/{usuario_id}")
def user_gastronomic_profile(
    usuario_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    """Retorna o perfil gastronomico do usuario autenticado (compatibilidade)."""
    if usuario_id != usuario.UsuarioID:
        raise HTTPException(status_code=403, detail="Acesso negado ao perfil de outro usuario.")
    try:
        return get_user_gastronomic_profile(usuario.UsuarioID, db)
    except Exception:
        logger.exception("Erro ao buscar perfil gastronomico do usuario %s", usuario.UsuarioID)
        raise HTTPException(
            status_code=500,
            detail="Não foi possível carregar seu perfil gastronômico no momento.",
        )


@recomendacoes_router.post("/recomendacoes", response_model=list[RecomendacaoItem])
async def recomendar(
    request: RecomendacaoRequest,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    """Endpoint do contrato de API: recebe pergunta e coordenadas opcionais e retorna [{restauranteId, motivo}]."""
    try:
        result = await generate_chat_recommendation(
            usuario_id=usuario.UsuarioID,
            user_message=request.pergunta,
            db=db,
            latitude=request.latitude,
            longitude=request.longitude,
        )
        return [
            RecomendacaoItem(
                restauranteId=item["RestauranteID"],
                motivo=item.get("MotivoRecomendacao")
                or result.get("reply")
                or "Recomendado para o seu perfil",
            )
            for item in result["recommended_restaurants"]
        ]
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception:
        logger.exception("Erro ao processar recomendacao com IA")
        raise HTTPException(
            status_code=500,
            detail="Não foi possível processar a recomendação com a IA no momento.",
        )
