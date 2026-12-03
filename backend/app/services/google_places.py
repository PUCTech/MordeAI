import asyncio
import logging
from datetime import time
from typing import Any
import httpx
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.models import Restaurante, Tags, HorarioDeFuncionamento

logger = logging.getLogger(__name__)

GOOGLE_PLACES_TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"

def make_location_bias(
    latitude: float,
    longitude: float,
    radius: float = 30000.0,
) -> dict[str, Any]:
    """Cria um payload locationBias circular para a Google Places API (New)."""
    return {
        "circle": {
            "center": {"latitude": latitude, "longitude": longitude},
            "radius": radius,
        }
    }


SAO_PAULO_LOCATION_BIAS: dict[str, Any] = make_location_bias(-23.5505, -46.6333)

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

PAGINATED_FIELD_MASK = f"{FIELD_MASK},nextPageToken"

IGNORED_TYPES = {
    "point_of_interest",
    "establishment",
    "food",
    "restaurant",
    "store",
}


async def _post_text_search(
    client: httpx.AsyncClient,
    query: str,
    max_results: int = 20,
    page_token: str | None = None,
    location_bias: dict[str, Any] | None = None,
    included_type: str | None = None,
    min_rating: float | None = None,
    field_mask: str = FIELD_MASK,
) -> dict[str, Any]:
    """Executa uma requisicao Text Search na Google Places API (New)."""
    if not settings.GOOGLE_MAPS_API_KEY:
        raise ValueError("GOOGLE_MAPS_API_KEY nao esta configurada no .env")

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": settings.GOOGLE_MAPS_API_KEY,
        "X-Goog-FieldMask": field_mask,
    }

    payload: dict[str, Any] = {
        "textQuery": query,
        "languageCode": "pt-BR",
        "maxResultCount": min(max_results, 20),
    }
    if page_token:
        payload["pageToken"] = page_token
    if location_bias:
        payload["locationBias"] = location_bias
    if included_type:
        payload["includedType"] = included_type
    if min_rating is not None:
        payload["minRating"] = min_rating

    response = await client.post(
        GOOGLE_PLACES_TEXT_SEARCH_URL,
        headers=headers,
        json=payload,
    )
    response.raise_for_status()
    return response.json()


async def _post_text_search_with_retry(
    client: httpx.AsyncClient,
    query: str,
    max_results: int = 20,
    page_token: str | None = None,
    location_bias: dict[str, Any] | None = None,
    included_type: str | None = None,
    min_rating: float | None = None,
    field_mask: str = FIELD_MASK,
    max_retries: int = 2,
) -> dict[str, Any]:
    """Executa Text Search com retry exponencial breve em 429/5xx ou timeout."""
    for attempt in range(max_retries + 1):
        try:
            return await _post_text_search(
                client=client,
                query=query,
                max_results=max_results,
                page_token=page_token,
                location_bias=location_bias,
                included_type=included_type,
                min_rating=min_rating,
                field_mask=field_mask,
            )
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status in (429, 500, 502, 503, 504) and attempt < max_retries:
                await asyncio.sleep(0.5 * (2**attempt))
                continue
            raise
        except (httpx.TimeoutException, httpx.NetworkError):
            if attempt < max_retries:
                await asyncio.sleep(0.5 * (2**attempt))
                continue
            raise
    return {}


async def search_places(
    query: str,
    max_results: int = 10,
    location_bias: dict[str, Any] | None = None,
    included_type: str | None = None,
    min_rating: float | None = None,
    client: httpx.AsyncClient | None = None,
) -> list[dict[str, Any]]:
    """Busca restaurantes na Google Places API (New) via Text Search."""
    if client is not None:
        data = await _post_text_search_with_retry(
            client=client,
            query=query,
            max_results=max_results,
            location_bias=location_bias,
            included_type=included_type,
            min_rating=min_rating,
        )
        return data.get("places", [])

    async with httpx.AsyncClient(timeout=15.0) as owned_client:
        data = await _post_text_search_with_retry(
            client=owned_client,
            query=query,
            max_results=max_results,
            location_bias=location_bias,
            included_type=included_type,
            min_rating=min_rating,
        )
        return data.get("places", [])


async def search_places_paginated(
    query: str,
    max_pages: int = 2,
    page_size: int = 20,
    location_bias: dict[str, Any] | None = None,
    included_type: str | None = "restaurant",
    min_rating: float | None = None,
    page_delay: float = 0.0,
    client: httpx.AsyncClient | None = None,
) -> list[dict[str, Any]]:
    """
    Busca restaurantes com suporte a paginacao (nextPageToken) na Google Places API (New).
    A API retorna no maximo 20 itens por pagina e ate 60 itens por consulta (3 paginas).
    """

    async def _run(http_client: httpx.AsyncClient) -> list[dict[str, Any]]:
        all_places: list[dict[str, Any]] = []
        page_token: str | None = None

        for page in range(max_pages):
            if page > 0 and page_delay > 0:
                await asyncio.sleep(page_delay)

            data = await _post_text_search_with_retry(
                client=http_client,
                query=query,
                max_results=page_size,
                page_token=page_token,
                location_bias=location_bias,
                included_type=included_type,
                min_rating=min_rating,
                field_mask=PAGINATED_FIELD_MASK,
            )
            places = data.get("places", [])
            all_places.extend(places)

            page_token = data.get("nextPageToken")
            if not page_token or not places:
                break

        return all_places

    if client is not None:
        return await _run(client)

    async with httpx.AsyncClient(timeout=15.0) as owned_client:
        return await _run(owned_client)


def _parse_time(hour: int | None, minute: int | None) -> time | None:
    if hour is None:
        return None
    return time(hour=hour, minute=minute or 0)


def _extract_tags(place: dict[str, Any]) -> list[str]:
    seen_lower: set[str] = set()
    result: list[str] = []

    primary_type_obj = place.get("primaryTypeDisplayName") or {}
    if primary_type_obj.get("text"):
        candidate = primary_type_obj["text"].title()
        if candidate.lower() not in seen_lower:
            seen_lower.add(candidate.lower())
            result.append(candidate)

    for t in place.get("types") or []:
        if t not in IGNORED_TYPES:
            readable = t.replace("_", " ").title()
            if readable.lower() not in seen_lower:
                seen_lower.add(readable.lower())
                result.append(readable)

    return result


def sync_places_with_db(places: list[dict[str, Any]], db: Session) -> list[Restaurante]:
    """
    Insere ou atualiza os restaurantes em lote no PostgreSQL usando SQLAlchemy:
    1. Tabela Restaurante (baseado no GooglePlacesID)
    2. Tabela Tags
    3. Tabela HorarioDeFuncionamento
    """
    deduped_places: dict[str, dict[str, Any]] = {}
    for place in places:
        google_id = place.get("id")
        if google_id:
            deduped_places[google_id] = place

    if not deduped_places:
        return []

    google_ids = list(deduped_places.keys())
    existing_rows = (
        db.query(Restaurante)
        .filter(Restaurante.GooglePlacesID.in_(google_ids))
        .all()
    )
    existing_map = {row.GooglePlacesID: row for row in existing_rows}

    saved_restaurants: list[Restaurante] = []
    new_restaurants: list[Restaurante] = []
    existing_ids: list[int] = []
    place_by_google_id: dict[str, dict[str, Any]] = {}

    for google_id, place in deduped_places.items():
        display_name = (place.get("displayName") or {}).get("text", "")
        address = place.get("formattedAddress") or "Endereço não informado"
        phone = place.get("nationalPhoneNumber")
        location = place.get("location") or {}
        latitude = location.get("latitude")
        longitude = location.get("longitude")
        rating = place.get("rating")

        restaurante = existing_map.get(google_id)
        if restaurante is None:
            restaurante = Restaurante(
                GooglePlacesID=google_id,
                Nome=display_name,
                Endereço=address,
                Telefone=phone,
                Latitude=latitude,
                Longitude=longitude,
                NotaGoogle=rating,
            )
            new_restaurants.append(restaurante)
        else:
            restaurante.Nome = display_name
            restaurante.Endereço = address
            restaurante.Telefone = phone
            restaurante.Latitude = latitude
            restaurante.Longitude = longitude
            restaurante.NotaGoogle = rating
            existing_ids.append(restaurante.RestauranteID)

        saved_restaurants.append(restaurante)
        place_by_google_id[google_id] = place

    if new_restaurants:
        db.add_all(new_restaurants)
    db.flush()  # Gera RestauranteID em lote para todos os novos restaurantes

    # 2. Sincroniza Tags em lote
    existing_tags_by_rest: dict[int, set[str]] = {}
    if existing_ids:
        existing_tag_rows = (
            db.query(Tags.RestauranteID, Tags.NomeTag)
            .filter(Tags.RestauranteID.in_(existing_ids))
            .all()
        )
        for rest_id, nome_tag in existing_tag_rows:
            existing_tags_by_rest.setdefault(rest_id, set()).add(nome_tag.lower())

    tags_to_add: list[Tags] = []
    for restaurante in saved_restaurants:
        place = place_by_google_id[restaurante.GooglePlacesID]
        known_tags = existing_tags_by_rest.get(restaurante.RestauranteID, set())
        for new_tag in _extract_tags(place):
            if new_tag.lower() not in known_tags:
                tags_to_add.append(
                    Tags(RestauranteID=restaurante.RestauranteID, NomeTag=new_tag)
                )

    if tags_to_add:
        db.add_all(tags_to_add)

    # 3. Sincroniza Horarios de Funcionamento em lote
    existing_ids_set = set(existing_ids)
    existing_ids_to_replace_hours: list[int] = []
    horarios_to_add: list[HorarioDeFuncionamento] = []

    for restaurante in saved_restaurants:
        place = place_by_google_id[restaurante.GooglePlacesID]
        periods = (place.get("regularOpeningHours") or {}).get("periods") or []
        if not periods:
            continue

        if restaurante.RestauranteID in existing_ids_set:
            existing_ids_to_replace_hours.append(restaurante.RestauranteID)

        for period in periods:
            open_info = period.get("open") or {}
            close_info = period.get("close") or {}
            dia_semana = open_info.get("day")

            if dia_semana is not None:
                horario_abertura = _parse_time(open_info.get("hour"), open_info.get("minute"))
                horario_fechamento = _parse_time(close_info.get("hour"), close_info.get("minute"))
                if horario_abertura is not None and horario_fechamento is not None:
                    horarios_to_add.append(
                        HorarioDeFuncionamento(
                            RestauranteID=restaurante.RestauranteID,
                            DiaDaSemana=dia_semana,
                            HorarioDeAbertura=horario_abertura,
                            HorarioDeFechamento=horario_fechamento,
                        )
                    )

    if existing_ids_to_replace_hours:
        db.query(HorarioDeFuncionamento).filter(
            HorarioDeFuncionamento.RestauranteID.in_(existing_ids_to_replace_hours)
        ).delete(synchronize_session=False)

    if horarios_to_add:
        db.add_all(horarios_to_add)

    db.commit()
    return saved_restaurants
