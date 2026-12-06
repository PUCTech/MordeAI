from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import ensure_schema_updates
from app.core.errors import registrar_handlers
from app.routers import (
    auth,
    chat,
    favoritos,
    places,
    restaurantes,
    review,
    visitas,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.DATABASE_URL:
        ensure_schema_updates()
    yield


app = FastAPI(
    title="MordeAI API",
    description="Backend inteligente para diario gastronomico com Google Places e IA",
    version="1.0.0",
    lifespan=lifespan,
)

# Configuracao de CORS para permitir requisicoes do front-end Next.js
origens = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origens,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

registrar_handlers(app)

# Rotas
app.include_router(auth.router)
app.include_router(restaurantes.router)
app.include_router(visitas.router)
app.include_router(favoritos.router)
app.include_router(review.router)
app.include_router(places.router)
app.include_router(chat.router)
app.include_router(chat.recomendacoes_router)


@app.get("/")
def health_check():
    return {
        "status": "online",
        "app": "MordeAI Backend",
        "version": "1.0.0",
    }
