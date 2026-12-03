import unittest
from datetime import date
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models.models import (
    Favorito,
    HorarioDeFuncionamento,
    Restaurante,
    Review,
    Tags,
    Usuario,
    Visita,
)
from app.services.ai_service import (
    get_available_restaurants,
    get_user_gastronomic_profile,
)
from app.services.google_places import sync_places_with_db


@compiles(BigInteger, "sqlite")
def _compile_bigint_sqlite(element, compiler, **kw):
    return "INTEGER"


class BackendServicesTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine)

        def override_get_db():
            db = self.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_sync_places_bulk_upsert_and_null_fields(self):
        initial_places = [
            {
                "id": "gp-1",
                "displayName": {"text": "Cantina Alfa"},
                "formattedAddress": "Rua A, 100",
                "rating": 4.3,
                "primaryTypeDisplayName": {"text": "Restaurante Italiano"},
                "types": ["italian_restaurant", "restaurant"],
                "regularOpeningHours": {
                    "periods": [
                        {
                            "open": {"day": 1, "hour": 12, "minute": 0},
                            "close": {"day": 1, "hour": 23, "minute": 0},
                        }
                    ]
                },
            },
            {
                "id": "gp-2",
                "displayName": None,
                "formattedAddress": None,
                "location": None,
                "types": None,
                "regularOpeningHours": None,
            },
        ]

        db = self.SessionLocal()
        try:
            saved = sync_places_with_db(initial_places, db)
            self.assertEqual(len(saved), 2)

            updated_place = {
                "id": "gp-1",
                "displayName": {"text": "Cantina Alfa Atualizada"},
                "formattedAddress": "Rua A, 100",
                "rating": 4.8,
                "primaryTypeDisplayName": {"text": "Restaurante Italiano"},
                "types": ["italian_restaurant", "pizza_restaurant"],
                "regularOpeningHours": {
                    "periods": [
                        {
                            "open": {"day": 5, "hour": 18, "minute": 0},
                            "close": {"day": 5, "hour": 23, "minute": 30},
                        }
                    ]
                },
            }
            sync_places_with_db([updated_place], db)

            r1 = db.query(Restaurante).filter(Restaurante.GooglePlacesID == "gp-1").one()
            self.assertEqual(r1.Nome, "Cantina Alfa Atualizada")
            self.assertAlmostEqual(float(r1.NotaGoogle), 4.8)
            self.assertEqual(
                {t.NomeTag for t in r1.tags},
                {"Restaurante Italiano", "Italian Restaurant", "Pizza Restaurant"},
            )
            self.assertEqual(len(r1.horarios), 1)
            self.assertEqual(r1.horarios[0].DiaDaSemana, 5)
        finally:
            db.close()

    def test_places_endpoints_sync_and_list(self):
        fake_places = [
            {
                "id": "gp-api-1",
                "displayName": {"text": "Bistro Paulista"},
                "formattedAddress": "Av. Paulista, 500",
                "rating": 4.9,
                "types": ["french_restaurant"],
                "regularOpeningHours": {
                    "periods": [
                        {
                            "open": {"day": 2, "hour": 19, "minute": 0},
                            "close": {"day": 2, "hour": 23, "minute": 0},
                        }
                    ]
                },
            }
        ]

        with patch(
            "app.routers.places.search_places",
            new=AsyncMock(return_value=fake_places),
        ):
            sync_resp = self.client.post(
                "/places/search-and-sync",
                json={"query": "bistro paulista", "max_results": 5},
            )
        self.assertEqual(sync_resp.status_code, 200)
        self.assertEqual(sync_resp.json()["imported_count"], 1)

        list_resp = self.client.get("/places/restaurants?limit=10&offset=0")
        self.assertEqual(list_resp.status_code, 200)
        data = list_resp.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["Nome"], "Bistro Paulista")
        self.assertEqual(data[0]["Tags"], ["French Restaurant"])
        self.assertEqual(len(data[0]["Horarios"]), 1)

    def test_ai_service_profile_and_catalog_ordering(self):
        db = self.SessionLocal()
        try:
            user = Usuario(Login="ana@mordeai.com", Senha="hash", Nome="Ana")
            r_low = Restaurante(
                Nome="Lanchonete Simples",
                Endereço="Rua 1",
                GooglePlacesID="gp-low",
                NotaGoogle=3.9,
            )
            r_high = Restaurante(
                Nome="Sushi Top",
                Endereço="Rua 2",
                GooglePlacesID="gp-high",
                NotaGoogle=4.9,
            )
            db.add_all([user, r_low, r_high])
            db.flush()

            db.add(Tags(RestauranteID=r_high.RestauranteID, NomeTag="Japones"))
            db.add(Favorito(UsuarioID=user.UsuarioID, RestauranteID=r_high.RestauranteID))
            db.add(
                Review(
                    UsuarioID=user.UsuarioID,
                    RestauranteID=r_high.RestauranteID,
                    Nota=5,
                    Comentario="Excelente!",
                )
            )
            db.add(
                Visita(
                    UsuarioID=user.UsuarioID,
                    RestauranteID=r_high.RestauranteID,
                    DataVisita=date(2026, 11, 1),
                )
            )
            db.commit()

            profile = get_user_gastronomic_profile(user.UsuarioID, db)
            self.assertEqual(profile["usuario"]["Nome"], "Ana")
            self.assertEqual(len(profile["favoritos"]), 1)
            self.assertEqual(len(profile["reviews_positivas"]), 1)
            self.assertEqual(len(profile["visitas"]), 1)

            catalog = get_available_restaurants(db, limit=10)
            self.assertEqual([c["Nome"] for c in catalog], ["Sushi Top", "Lanchonete Simples"])
            self.assertEqual(catalog[0]["Tags"], ["Japones"])
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
