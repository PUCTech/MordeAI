from sqlalchemy import BigInteger, String, DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from datetime import datetime


class Base(DeclarativeBase):
    pass


class Usuario(Base):
    __tablename__ = "Usuario"

    UsuarioID: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    Login: Mapped[str] = mapped_column(String)
    Senha: Mapped[str] = mapped_column(String)
    Nome: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())