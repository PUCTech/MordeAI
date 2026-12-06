from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    BigInteger,
    SmallInteger,
    String,
    Text,
    Float,
    Numeric,
    DateTime,
    Date,
    Time,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.core.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Usuario(Base):
    __tablename__ = "Usuario"

    UsuarioID = Column(BigInteger, primary_key=True, autoincrement=True)
    Login = Column(String, unique=True, nullable=False)
    Senha = Column(String, nullable=False)
    Nome = Column(String, nullable=False)
    IsAdmin = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    @property
    def CreatedAt(self):
        return self.created_at

    @CreatedAt.setter
    def CreatedAt(self, val):
        self.created_at = val

    # Relacionamentos
    reviews = relationship("Review", back_populates="usuario", cascade="all, delete-orphan")
    visitas = relationship("Visita", back_populates="usuario", cascade="all, delete-orphan")
    favoritos = relationship("Favorito", back_populates="usuario", cascade="all, delete-orphan")


class Restaurante(Base):
    __tablename__ = "Restaurante"

    RestauranteID = Column(BigInteger, primary_key=True, autoincrement=True)
    Nome = Column(String, nullable=False)
    Endereço = Column("Endereço", String, nullable=False)
    Telefone = Column(String, nullable=True)
    GooglePlacesID = Column(String, unique=True, nullable=False, index=True)
    Latitude = Column(Float, nullable=True)
    Longitude = Column(Float, nullable=True)
    NotaGoogle = Column(Numeric, nullable=True)
    created_at = Column(DateTime, default=_utc_now_naive)

    @property
    def Endereco(self):
        return self.Endereço

    @Endereco.setter
    def Endereco(self, val):
        self.Endereço = val

    @property
    def GooglePlaceID(self):
        return self.GooglePlacesID

    @GooglePlaceID.setter
    def GooglePlaceID(self, val):
        self.GooglePlacesID = val

    @property
    def CreatedAt(self):
        return self.created_at

    @CreatedAt.setter
    def CreatedAt(self, val):
        self.created_at = val

    # Relacionamentos
    tags = relationship("Tags", back_populates="restaurante", cascade="all, delete-orphan")
    horarios = relationship("HorarioDeFuncionamento", back_populates="restaurante", cascade="all, delete-orphan")
    reviews = relationship("Review", back_populates="restaurante", cascade="all, delete-orphan")
    visitas = relationship("Visita", back_populates="restaurante", cascade="all, delete-orphan")
    favoritos = relationship("Favorito", back_populates="restaurante", cascade="all, delete-orphan")


class Tags(Base):
    __tablename__ = "Tags"

    TagsID = Column(BigInteger, primary_key=True, autoincrement=True)
    RestauranteID = Column(BigInteger, ForeignKey("Restaurante.RestauranteID"), nullable=False)
    NomeTag = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now)

    @property
    def CreatedAt(self):
        return self.created_at

    @property
    def UpdatedAt(self):
        return self.updated_at

    restaurante = relationship("Restaurante", back_populates="tags")


class HorarioDeFuncionamento(Base):
    __tablename__ = "HorarioDeFuncionamento"

    HorarioDeFuncionamentoID = Column(BigInteger, primary_key=True, autoincrement=True)
    RestauranteID = Column(BigInteger, ForeignKey("Restaurante.RestauranteID"), nullable=False)
    DiaDaSemana = Column(SmallInteger, nullable=False)
    HorarioDeAbertura = Column(Time, nullable=False)
    HorarioDeFechamento = Column(Time, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now)

    @property
    def CreatedAt(self):
        return self.created_at

    @property
    def UpdatedAt(self):
        return self.updated_at

    restaurante = relationship("Restaurante", back_populates="horarios")


class Review(Base):
    __tablename__ = "Review"

    ReviewID = Column(BigInteger, primary_key=True, autoincrement=True)
    RestauranteID = Column(BigInteger, ForeignKey("Restaurante.RestauranteID"), nullable=False)
    UsuarioID = Column(BigInteger, ForeignKey("Usuario.UsuarioID"), nullable=False)
    Nota = Column(SmallInteger, nullable=False)
    Comentario = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now)

    @property
    def CreatedAt(self):
        return self.created_at

    @property
    def UpdatedAt(self):
        return self.updated_at

    restaurante = relationship("Restaurante", back_populates="reviews")
    usuario = relationship("Usuario", back_populates="reviews")


class Visita(Base):
    __tablename__ = "Visita"

    VisitaID = Column(BigInteger, primary_key=True, autoincrement=True)
    RestauranteID = Column(BigInteger, ForeignKey("Restaurante.RestauranteID"), nullable=False)
    UsuarioID = Column(BigInteger, ForeignKey("Usuario.UsuarioID"), nullable=False)
    DataVisita = Column(Date, nullable=False)
    ValorGasto = Column(Numeric(10, 2), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    @property
    def CreatedAt(self):
        return self.created_at

    restaurante = relationship("Restaurante", back_populates="visitas")
    usuario = relationship("Usuario", back_populates="visitas")


class Favorito(Base):
    __tablename__ = "Favorito"
    __table_args__ = (
        UniqueConstraint(
            "UsuarioID",
            "RestauranteID",
            name="Favorito_UsuarioID_RestauranteID_key",
        ),
    )

    FavoritoID = Column(BigInteger, primary_key=True, autoincrement=True)
    RestauranteID = Column(BigInteger, ForeignKey("Restaurante.RestauranteID"), nullable=False)
    UsuarioID = Column(BigInteger, ForeignKey("Usuario.UsuarioID"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    @property
    def CreatedAt(self):
        return self.created_at

    restaurante = relationship("Restaurante", back_populates="favoritos")
    usuario = relationship("Usuario", back_populates="favoritos")


Tag = Tags
Horario = HorarioDeFuncionamento
