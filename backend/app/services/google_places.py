import logging
from datetime import time
from typing import Any
import httpx
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.models import Restaurante, Tags, HorarioDeFuncionamento

logger = logging.getLogger(__name__)

GOOGLE_PLACES_TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"

FIELD_MASK = (
    "places.id,"
    "places.displayName,"
    "places.formattedAddress,"
    "places.nationalPhoneNumber,"
    "places.location,"
    "places.rating,"
    "places.primaryTypeDisplayName,"
    "places.types,"
    "places.regularOpeningHours"
)

IGNORED_TYPES = {
    "point_of_interest",
    "establishment",
    "food",
    "restaurant",
    "store",
}


async def search_places(query: str, max_results: int = 10) -> list[dict[str, Any]]:
    """Busca restaurantes na Google Places API (New) via Text Search."""
    if not settings.GOOGLE_MAPS_API_KEY:
        raise ValueError("GOOGLE_MAPS_API_KEY nao esta configurada no .env")

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": settings.GOOGLE_MAPS_API_KEY,
        "X-Goog-FieldMask": FIELD_MASK,
    }

    payload = {
        "textQuery": query,
        "languageCode": "pt-BR",
        "maxResultCount": max_results,
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(
            GOOGLE_PLACES_TEXT_SEARCH_URL,
            headers=headers,
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("places", [])


def _parse_time(hour: int | None, minute: int | None) -> time | None:
    if hour is None:
        return None
    return time(hour=hour, minute=minute or 0)


def sync_places_with_db(places: list[dict[str, Any]], db: Session) -> list[Restaurante]:
    """
    Insere ou atualiza os restaurantes no PostgreSQL usando SQLAlchemy:
    1. Tabela Restaurante (baseado no GooglePlaceID)
    2. Tabela Tags
    3. Tabela Horario De Funcionamento
    """
    saved_restaurants = []

    for place in places:
        google_id = place.get("id")
        if not google_id:
            continue

        display_name = place.get("displayName", {}).get("text", "")
        address = place.get("formattedAddress") or "Endereço não informado"
        phone = place.get("nationalPhoneNumber")
        location = place.get("location", {})
        latitude = location.get("latitude")
        longitude = location.get("longitude")
        rating = place.get("rating")

        # 1. Busca se ja existe pelo GooglePlacesID
        restaurante = (
            db.query(Restaurante)
            .filter(Restaurante.GooglePlacesID == google_id)
            .first()
        )

        if not restaurante:
            restaurante = Restaurante(
                GooglePlacesID=google_id,
                Nome=display_name,
                Endereço=address,
                Telefone=phone,
                Latitude=latitude,
                Longitude=longitude,
                NotaGoogle=rating,
            )
            db.add(restaurante)
            db.flush()  # Gera o RestauranteID
        else:
            # Atualiza os dados existentes
            restaurante.Nome = display_name
            restaurante.Endereço = address
            restaurante.Telefone = phone
            restaurante.Latitude = latitude
            restaurante.Longitude = longitude
            restaurante.NotaGoogle = rating
            db.flush()

        saved_restaurants.append(restaurante)

        # 2. Sincroniza Tags
        tags_set = set()
        primary_type_obj = place.get("primaryTypeDisplayName")
        if primary_type_obj and primary_type_obj.get("text"):
            tags_set.add(primary_type_obj["text"].title())

        for t in place.get("types", []):
            if t not in IGNORED_TYPES:
                readable = t.replace("_", " ").title()
                tags_set.add(readable)

        existing_tags = {
            tag.NomeTag.lower()
            for tag in db.query(Tags).filter(Tags.RestauranteID == restaurante.RestauranteID).all()
        }

        for new_tag in tags_set:
            if new_tag.lower() not in existing_tags:
                tag_model = Tags(
                    RestauranteID=restaurante.RestauranteID,
                    NomeTag=new_tag
                )
                db.add(tag_model)

        # 3. Sincroniza Horarios de Funcionamento
        opening_hours = place.get("regularOpeningHours", {})
        periods = opening_hours.get("periods", [])

        if periods:
            # Remove horarios antigos e insere os novos
            db.query(HorarioDeFuncionamento).filter(
                HorarioDeFuncionamento.RestauranteID == restaurante.RestauranteID
            ).delete()

            for period in periods:
                open_info = period.get("open", {})
                close_info = period.get("close", {})
                dia_semana = open_info.get("day")

                if dia_semana is not None:
                    horario_abertura = _parse_time(open_info.get("hour"), open_info.get("minute"))
                    horario_fechamento = _parse_time(close_info.get("hour"), close_info.get("minute"))

                    # Apenas insere se ambos os horarios forem validos (NOT NULL no schema)
                    if horario_abertura and horario_fechamento:
                        horario_model = HorarioDeFuncionamento(
                            RestauranteID=restaurante.RestauranteID,
                            DiaDaSemana=dia_semana,
                            HorarioDeAbertura=horario_abertura,
                            HorarioDeFechamento=horario_fechamento,
                        )
                        db.add(horario_model)

    db.commit()
    return saved_restaurants
