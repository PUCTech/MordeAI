import os
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from errors import registrar_handlers
from routers import auth as auth_router, restaurantes as restaurantes_router, visitas as visitas_router, favoritos as favoritos_router, review as reviews_router



load_dotenv()

app = FastAPI(title="MordeAI")


# CORS: quais endereços de front podem chamar a API
origens = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origens,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

registrar_handlers(app)

app.include_router(auth_router.router)
app.include_router(restaurantes_router.router)
app.include_router(visitas_router.router)
app.include_router(favoritos_router.router)
app.include_router(reviews_router.router)

@app.get("/")
def raiz():
    return {"status": "ok"}

