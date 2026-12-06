import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models.models import Usuario

bearer = HTTPBearer(auto_error=False)


def usuario_logado(
    credenciais: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Usuario:
    """Valida o token JWT Bearer e retorna o usuario autenticado."""
    erro = HTTPException(status_code=401, detail="Token ausente ou inválido")

    if credenciais is None or not settings.JWT_SECRET:
        raise erro

    try:
        payload = jwt.decode(
            credenciais.credentials,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITMO],
        )
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise erro

    usuario = db.get(Usuario, user_id)
    if usuario is None:
        raise erro

    return usuario


def eh_admin(usuario: Usuario) -> bool:
    """Retorna True se o usuario possui permissao de administrador."""
    return bool(getattr(usuario, "IsAdmin", False)) or (
        usuario.Login.strip().lower() in settings.admin_logins_set
    )


def usuario_admin(usuario: Usuario = Depends(usuario_logado)) -> Usuario:
    """Garante que o usuario autenticado e administrador."""
    if not eh_admin(usuario):
        raise HTTPException(
            status_code=403,
            detail="Apenas administradores podem gerenciar restaurantes e horários",
        )
    return usuario
