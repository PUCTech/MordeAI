import os
import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from database import get_db
from models import Usuario

load_dotenv()

JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITMO = "HS256"
JWT_MINUTOS = 60

bearer = HTTPBearer(auto_error=False)


def usuario_logado(
    credenciais: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Usuario:
    erro = HTTPException(status_code=401, detail="Token ausente ou inválido")

    # 1. Veio um token?
    if credenciais is None:
        raise erro

    # 2. O token é válido (assinatura e validade)?
    try:
        payload = jwt.decode(
            credenciais.credentials, JWT_SECRET, algorithms=[JWT_ALGORITMO]
        )
    except jwt.InvalidTokenError:
        raise erro

    # 3. O usuário do token ainda existe?
    usuario = db.get(Usuario, int(payload["sub"]))
    if usuario is None:
        raise erro

    return usuario