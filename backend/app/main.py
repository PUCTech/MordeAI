from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import places, chat

app = FastAPI(
    title="MordeAI API",
    description="Backend inteligente para diario gastronomico com Google Places e IA",
    version="1.0.0",
)

# Configuracao de CORS para permitir requisicoes do front-end Next.js
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Em producao, especificar os dominios permitidos
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rotas
app.include_router(places.router)
app.include_router(chat.router)

@app.get("/")
def health_check():
    return {
        "status": "online",
        "app": "MordeAI Backend",
        "version": "1.0.0"
    }

