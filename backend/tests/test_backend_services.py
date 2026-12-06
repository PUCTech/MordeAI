import unittest
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
import jwt
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.models import (
    Favorito,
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


def _make_jwt(user_id: int, secret: str = "test-secret-with-at-least-32-bytes-key") -> str:
    payload = {
        "sub": str(user_id),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=30),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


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

        db = self.SessionLocal()
        try:
            self.user = Usuario(Login="ana@mordeai.com", Senha="hash", Nome="Ana")
            self.other_user = Usuario(Login="bob@mordeai.com", Senha="hash", Nome="Bob")
            db.add_all([self.user, self.other_user])
            db.commit()
            db.refresh(self.user)
            db.refresh(self.other_user)
        finally:
            db.close()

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
                            "open": {"day": 0, "hour": 18, "minute": 0},
                            "close": {"day": 0, "hour": 23, "minute": 30},
                        },
                        {
                            "open": {"day": 5, "hour": 18, "minute": 0},
                            "close": {"day": 5, "hour": 23, "minute": 30},
                        },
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
            self.assertEqual(len(r1.horarios), 2)
            self.assertEqual({h.DiaDaSemana for h in r1.horarios}, {5, 7})
        finally:
            db.close()

    def test_search_and_sync_requires_jwt_and_checks_db_before_google(self):
        # Sem token -> 401
        unauth = self.client.post(
            "/places/search-and-sync",
            json={"query": "pizza em Curitiba", "max_results": 2},
        )
        self.assertEqual(unauth.status_code, 401)

        # Rota antiga /places/restaurants removida (prioridade para backend-auth /restaurantes)
        with patch.object(settings, "JWT_SECRET", "test-secret-with-at-least-32-bytes-key"):
            token = _make_jwt(self.user.UsuarioID)
            headers = {"Authorization": f"Bearer {token}"}

            legacy_list = self.client.get("/places/restaurants", headers=headers)
            self.assertEqual(legacy_list.status_code, 404)

            # 1) Quando o banco ainda nao tem resultados suficientes, consulta Google Places
            fake_places = [
                {
                    "id": "gp-cwb-1",
                    "displayName": {"text": "Pizzaria Curitiba"},
                    "formattedAddress": "Av. Batel, 100 - Curitiba, PR",
                    "rating": 4.8,
                    "types": ["pizza_restaurant"],
                },
                {
                    "id": "gp-cwb-2",
                    "displayName": {"text": "Forno Curitiba"},
                    "formattedAddress": "Rua XV, 200 - Curitiba, PR",
                    "rating": 4.7,
                    "types": ["pizza_restaurant"],
                },
            ]
            with patch(
                "app.routers.places.search_places",
                new=AsyncMock(return_value=fake_places),
            ) as mock_google:
                resp1 = self.client.post(
                    "/places/search-and-sync",
                    json={"query": "pizza em Curitiba", "max_results": 2},
                    headers=headers,
                )

            self.assertEqual(resp1.status_code, 200)
            body1 = resp1.json()
            self.assertEqual(body1["source"], "google_places")
            self.assertEqual(body1["imported_count"], 2)
            self.assertEqual(mock_google.await_count, 1)
            self.assertEqual(body1["restaurants"][0]["nome"], "Pizzaria Curitiba")
            self.assertIn("googlePlacesId", body1["restaurants"][0])

            # 2) Na segunda busca igual, o banco ja satisfaz max_results=2 -> nao chama Google!
            with patch(
                "app.routers.places.search_places",
                new=AsyncMock(side_effect=AssertionError("Nao deveria chamar Google Places")),
            ):
                resp2 = self.client.post(
                    "/places/search-and-sync",
                    json={"query": "pizza em Curitiba", "max_results": 2},
                    headers=headers,
                )

            self.assertEqual(resp2.status_code, 200)
            body2 = resp2.json()
            self.assertEqual(body2["source"], "database")
            self.assertEqual(body2["imported_count"], 0)
            self.assertEqual(len(body2["restaurants"]), 2)

            # 3) Se max_results=5 e Google falhar com HTTPError, retorna os 2 do banco (fallback gracioso)
            with patch(
                "app.routers.places.search_places",
                new=AsyncMock(side_effect=httpx.ConnectError("timeout")),
            ):
                resp3 = self.client.post(
                    "/places/search-and-sync",
                    json={"query": "pizza em Curitiba", "max_results": 5},
                    headers=headers,
                )
            self.assertEqual(resp3.status_code, 200)
            self.assertEqual(resp3.json()["source"], "database")
            self.assertEqual(len(resp3.json()["restaurants"]), 2)

            # 4) Se banco estiver vazio e Google falhar com HTTPError -> 502
            with patch(
                "app.routers.places.search_places",
                new=AsyncMock(side_effect=httpx.ConnectError("timeout")),
            ):
                resp4 = self.client.post(
                    "/places/search-and-sync",
                    json={"query": "culinaria inexistente Manaus", "max_results": 5},
                    headers=headers,
                )
            self.assertEqual(resp4.status_code, 502)

    def test_ai_catalog_filters_by_query_beyond_global_top_30(self):
        db = self.SessionLocal()
        try:
            # Insere 35 restaurantes nota 5.0 em Sao Paulo (que encheriam um top 30 global)
            sp_restaurantes = [
                Restaurante(
                    Nome=f"SP Top {i}",
                    Endereço="Av. Paulista - Sao Paulo",
                    GooglePlacesID=f"gp-sp-{i}",
                    NotaGoogle=5.0,
                )
                for i in range(35)
            ]
            cwb_pizza = Restaurante(
                Nome="Pizzaria Batel",
                Endereço="Rua Batel, 50 - Curitiba, PR",
                GooglePlacesID="gp-cwb-pizza",
                NotaGoogle=4.4,
            )
            db.add_all([*sp_restaurantes, cwb_pizza])
            db.flush()
            db.add(Tags(RestauranteID=cwb_pizza.RestauranteID, NomeTag="Pizza"))
            db.commit()

            catalog = get_available_restaurants(
                db, query_text="Quero comer uma pizza boa em Curitiba", limit=30
            )
            self.assertEqual(len(catalog), 30)
            self.assertEqual(catalog[0]["Nome"], "Pizzaria Batel")
        finally:
            db.close()

    def test_chat_endpoints_use_jwt_and_block_cross_user_access(self):
        db = self.SessionLocal()
        try:
            r_high = Restaurante(
                Nome="Sushi Top",
                Endereço="Rua 2 - Sao Paulo",
                GooglePlacesID="gp-high",
                NotaGoogle=4.9,
            )
            db.add(r_high)
            db.flush()
            db.add(Tags(RestauranteID=r_high.RestauranteID, NomeTag="Japones"))
            db.add(Favorito(UsuarioID=self.user.UsuarioID, RestauranteID=r_high.RestauranteID))
            db.add(
                Review(
                    UsuarioID=self.user.UsuarioID,
                    RestauranteID=r_high.RestauranteID,
                    Nota=5,
                    Comentario="Excelente!",
                )
            )
            db.add(
                Visita(
                    UsuarioID=self.user.UsuarioID,
                    RestauranteID=r_high.RestauranteID,
                    DataVisita=date(2026, 11, 1),
                )
            )
            db.commit()

            profile = get_user_gastronomic_profile(self.user.UsuarioID, db)
            self.assertEqual(profile["usuario"]["Nome"], "Ana")
            self.assertEqual(len(profile["favoritos"]), 1)
            self.assertEqual(len(profile["reviews_positivas"]), 1)
            self.assertEqual(len(profile["visitas"]), 1)
        finally:
            db.close()

        # Sem token -> 401
        self.assertEqual(self.client.get("/chat/profile").status_code, 401)
        self.assertEqual(
            self.client.post("/chat/recommend", json={"message": "Oi"}).status_code,
            401,
        )

        with patch.object(settings, "JWT_SECRET", "test-secret-with-at-least-32-bytes-key"):
            headers = {"Authorization": f"Bearer {_make_jwt(self.user.UsuarioID)}"}

            # Perfil do usuario autenticado
            prof_resp = self.client.get("/chat/profile", headers=headers)
            self.assertEqual(prof_resp.status_code, 200)
            self.assertEqual(prof_resp.json()["usuario"]["Nome"], "Ana")

            # Acesso ao perfil de outro usuario -> 403
            forbidden_prof = self.client.get(
                f"/chat/profile/{self.other_user.UsuarioID}",
                headers=headers,
            )
            self.assertEqual(forbidden_prof.status_code, 403)

            # Impersonacao no body -> 403
            forbidden_chat = self.client.post(
                "/chat/recommend",
                json={"usuario_id": self.other_user.UsuarioID, "message": "Oi"},
                headers=headers,
            )
            self.assertEqual(forbidden_chat.status_code, 403)

            # Mensagem vazia -> 422
            empty_chat = self.client.post(
                "/chat/recommend",
                json={"message": ""},
                headers=headers,
            )
            self.assertEqual(empty_chat.status_code, 422)

            # Chat autenticado com JSON em maiusculo, IDs como string e duplicados
            fake_ai_client = SimpleNamespace(
                models=SimpleNamespace(
                    generate_content=lambda **kwargs: SimpleNamespace(
                        text='Recomendo o Sushi Top!\n```JSON\n{"recommended_ids": ["1", "1"], "reasons": {"1": "Favorito"}}\n```'
                    )
                )
            )
            with (
                patch.object(settings, "GEMINI_API_KEY", "fake-gemini"),
                patch("app.services.ai_service._get_gemini_client", return_value=fake_ai_client),
            ):
                chat_resp = self.client.post(
                    "/chat/recommend",
                    json={"message": "Quero japones"},
                    headers=headers,
                )

            self.assertEqual(chat_resp.status_code, 200)
            self.assertEqual(chat_resp.json()["reply"], "Recomendo o Sushi Top!")
            self.assertEqual(len(chat_resp.json()["recommended_restaurants"]), 1)
            self.assertEqual(chat_resp.json()["recommended_restaurants"][0]["Nome"], "Sushi Top")

            # Contrato POST /recomendacoes -> [{restauranteId, motivo}]
            self.assertEqual(
                self.client.post("/recomendacoes", json={"pergunta": "Quero japones"}).status_code,
                401,
            )
            with (
                patch.object(settings, "GEMINI_API_KEY", "fake-gemini"),
                patch("app.services.ai_service._get_gemini_client", return_value=fake_ai_client),
            ):
                rec_resp = self.client.post(
                    "/recomendacoes",
                    json={
                        "pergunta": "Quero japones perto de mim",
                        "latitude": -23.5505,
                        "longitude": -46.6333,
                    },
                    headers=headers,
                )
            self.assertEqual(rec_resp.status_code, 200)
            self.assertEqual(
                rec_resp.json(),
                [{"restauranteId": 1, "motivo": "Favorito"}],
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
