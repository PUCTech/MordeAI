import logging
import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.auth import usuario_logado
from app.core.database import get_db
from app.models.models import Restaurante, Usuario
from app.routers.restaurantes import para_resposta
from app.schemas.places import PlacesSearchRequest
from app.services.google_places import search_places, sync_places_with_db
from app.services.restaurant_search import search_restaurants_in_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/places", tags=["Google Places & Restaurantes"])


def _serialize_restaurante(r: Restaurante) -> dict:
    """Serializa no mesmo contrato de RestauranteResposta usado em restaurantes."""
    return para_resposta(r).model_dump()


@router.post("/search-and-sync")
async def search_and_sync_places(
    request: PlacesSearchRequest,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_logado),
):
    """
    Busca restaurantes primeiro no banco de dados local (PostgreSQL);
    se nao atingir `max_results`, consulta a Google Places API, sincroniza no banco
    e retorna os resultados combinados no formato compativel com `backend-auth`.
    """
    try:
        db_matches = search_restaurants_in_db(
            db=db,
            query_text=request.query,
            limit=request.max_results,
            require_all_keywords=True,
            fill_with_top_rated=False,
        )

        if len(db_matches) >= request.max_results:
            return {
                "message": f"{len(db_matches)} restaurante(s) encontrado(s) no banco de dados!",
                "source": "database",
                "imported_count": 0,
                "restaurants": [_serialize_restaurante(r) for r in db_matches],
            }

        raw_places = []
        try:
            raw_places = await search_places(query=request.query, max_results=request.max_results)
        except ValueError as ve:
            if not db_matches:
                raise HTTPException(status_code=400, detail=str(ve)) from ve
            logger.warning("Google Places indisponivel (%s); retornando resultados locais.", ve)
        except httpx.HTTPError as he:
            if not db_matches:
                raise HTTPException(
                    status_code=502,
                    detail=f"Falha ao consultar Google Places API: {he}",
                ) from he
            logger.warning(
                "Erro na Google Places API (%s); retornando %d resultado(s) do banco.",
                he,
                len(db_matches),
            )

        saved = sync_places_with_db(raw_places, db) if raw_places else []
        if saved:
            saved_ids = [r.RestauranteID for r in saved]
            saved = db.scalars(
                select(Restaurante)
                .options(selectinload(Restaurante.tags))
                .where(Restaurante.RestauranteID.in_(saved_ids))
            ).all()

        combined: dict[int, Restaurante] = {r.RestauranteID: r for r in db_matches}
        for r in saved:
            combined[r.RestauranteID] = r

        results = list(combined.values())[: request.max_results]
        if not results:
            return {
                "message": "Nenhum restaurante encontrado para a busca.",
                "source": "google_places",
                "imported_count": 0,
                "restaurants": [],
            }

        source = (
            "database+google_places"
            if db_matches and saved
            else ("google_places" if saved else "database")
        )
        return {
            "message": f"{len(results)} restaurante(s) encontrado(s) ({len(saved)} sincronizado(s) via Google Places).",
            "source": source,
            "imported_count": len(saved),
            "restaurants": [_serialize_restaurante(r) for r in results],
        }
    except HTTPException:
        raise
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
