from fastapi import APIRouter, HTTPException, Query, Depends
from sqlalchemy.orm import Session, selectinload
from app.core.database import get_db
from app.schemas.places import PlacesSearchRequest
from app.services.google_places import search_places, sync_places_with_db
from app.models.models import Restaurante

router = APIRouter(prefix="/places", tags=["Google Places & Restaurantes"])


@router.post("/search-and-sync")
async def search_and_sync_places(request: PlacesSearchRequest, db: Session = Depends(get_db)):
    """
    Busca restaurantes no Google Places e salva/atualiza no PostgreSQL
    usando SQLAlchemy nas tabelas 'Restaurante', 'Tags' e 'HorarioDeFuncionamento'.
    """
    try:
        raw_places = await search_places(query=request.query, max_results=request.max_results)
        if not raw_places:
            return {
                "message": "Nenhum restaurante encontrado para a busca.",
                "imported_count": 0,
                "restaurants": []
            }

        saved = sync_places_with_db(raw_places, db)
        return {
            "message": f"{len(saved)} restaurante(s) sincronizado(s) com sucesso!",
            "imported_count": len(saved),
            "restaurants": [
                {
                    "RestauranteID": r.RestauranteID,
                    "Nome": r.Nome,
                    "Endereco": r.Endereço,
                    "NotaGoogle": float(r.NotaGoogle) if r.NotaGoogle is not None else None,
                    "GooglePlaceID": r.GooglePlaceID,
                    "Tags": [t.NomeTag for t in r.tags]
                }
                for r in saved
            ],
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/restaurants")
def list_restaurants(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """Lista os restaurantes cadastrados no banco via SQLAlchemy."""
    try:
        restaurantes = (
            db.query(Restaurante)
            .options(selectinload(Restaurante.tags), selectinload(Restaurante.horarios))
            .order_by(Restaurante.RestauranteID.asc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return [
            {
                "RestauranteID": r.RestauranteID,
                "Nome": r.Nome,
                "Endereco": r.Endereço,
                "Telefone": r.Telefone,
                "NotaGoogle": float(r.NotaGoogle) if r.NotaGoogle is not None else None,
                "Latitude": r.Latitude,
                "Longitude": r.Longitude,
                "Tags": [t.NomeTag for t in r.tags],
                "Horarios": [
                    {
                        "DiaDaSemana": h.DiaDaSemana,
                        "HorarioDeAbertura": str(h.HorarioDeAbertura) if h.HorarioDeAbertura else None,
                        "HorarioDeFechamento": str(h.HorarioDeFechamento) if h.HorarioDeFechamento else None,
                    }
                    for h in r.horarios
                ]
            }
            for r in restaurantes
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
