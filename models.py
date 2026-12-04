from datetime import datetime, date, time
from sqlalchemy import BigInteger, String, DateTime, Date, Time, SmallInteger, Float, Numeric, ForeignKey, func, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from decimal import Decimal


class Base(DeclarativeBase):
    pass


class Usuario(Base):
    __tablename__ = "Usuario"

    UsuarioID: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    Login: Mapped[str] = mapped_column(String)
    Senha: Mapped[str] = mapped_column(String)
    Nome: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class Restaurante(Base):
    __tablename__ = "Restaurante"

    RestauranteID: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    Nome: Mapped[str] = mapped_column(String)
    Endereco: Mapped[str] = mapped_column("Endereço", String)
    Telefone: Mapped[str | None] = mapped_column(String, nullable=True)
    GooglePlacesID: Mapped[str] = mapped_column(String)
    Latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    Longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    NotaGoogle: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    tags: Mapped[list["Tag"]] = relationship(
        back_populates="restaurante", cascade="all, delete-orphan"
    )


class Tag(Base):
    __tablename__ = "Tags"

    TagsID: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    RestauranteID: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("Restaurante.RestauranteID")
    )
    NomeTag: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    restaurante: Mapped["Restaurante"] = relationship(back_populates="tags")

class Visita(Base):
    __tablename__ = "Visita"

    VisitaID: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    RestauranteID: Mapped[int] = mapped_column(BigInteger, ForeignKey("Restaurante.RestauranteID"))
    UsuarioID: Mapped[int] = mapped_column(BigInteger, ForeignKey("Usuario.UsuarioID"))
    DataVisita: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class Favorito(Base):
    __tablename__ = "Favorito"

    FavoritoID: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    RestauranteID: Mapped[int] = mapped_column(BigInteger, ForeignKey("Restaurante.RestauranteID"))
    UsuarioID: Mapped[int] = mapped_column(BigInteger, ForeignKey("Usuario.UsuarioID"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class Horario(Base):
    __tablename__ = "HorarioDeFuncionamento"

    HorarioDeFuncionamentoID: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    RestauranteID: Mapped[int] = mapped_column(BigInteger, ForeignKey("Restaurante.RestauranteID"))
    DiaDaSemana: Mapped[int] = mapped_column(SmallInteger)
    HorarioDeAbertura: Mapped[time] = mapped_column(Time)
    HorarioDeFechamento: Mapped[time] = mapped_column(Time)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class Review(Base):
    __tablename__ = "Review"

    ReviewID: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    RestauranteID: Mapped[int] = mapped_column(BigInteger, ForeignKey("Restaurante.RestauranteID"))
    UsuarioID: Mapped[int] = mapped_column(BigInteger, ForeignKey("Usuario.UsuarioID"))
    Nota: Mapped[int] = mapped_column(SmallInteger)
    Comentario: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
