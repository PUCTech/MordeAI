import unittest
from unittest.mock import AsyncMock, patch

from sqlalchemy import BigInteger, create_engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.models.models import HorarioDeFuncionamento, Restaurante, Tags
from app.services import google_places
import seed_restaurants


@compiles(BigInteger, "sqlite")
def _compile_bigint_sqlite(element, compiler, **kw):
    return "INTEGER"


class SeedRestaurantsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine)

    def tearDown(self):
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    async def test_search_places_paginated_follows_next_page_token(self):
        responses = [
            {
                "places": [{"id": "p1", "displayName": {"text": "Restaurante 1"}}],
                "nextPageToken": "tok-2",
            },
            {
                "places": [{"id": "p2", "displayName": {"text": "Restaurante 2"}}],
            },
        ]

        with (
            patch.object(google_places.settings, "GOOGLE_MAPS_API_KEY", "fake-key"),
            patch.object(
                google_places,
                "_post_text_search_with_retry",
                new=AsyncMock(side_effect=responses),
            ) as mock_post,
        ):
            result = await google_places.search_places_paginated(
                query="Pinheiros",
                max_pages=3,
                page_delay=0.0,
            )

        self.assertEqual([p["id"] for p in result], ["p1", "p2"])
        self.assertEqual(mock_post.await_count, 2)
        second_call_kwargs = mock_post.await_args_list[1].kwargs
        self.assertEqual(second_call_kwargs["page_token"], "tok-2")

    async def test_seed_deduplicates_and_syncs_to_db(self):
        fake_place_1 = {
            "id": "gp-sp-1",
            "displayName": {"text": "Cantina Paulista"},
            "formattedAddress": "Rua dos Pinheiros, 100 - Sao Paulo",
            "nationalPhoneNumber": "(11) 3000-0001",
            "location": {"latitude": -23.56, "longitude": -46.68},
            "rating": 4.7,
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
        }
        fake_place_2 = {
            "id": "gp-sp-2",
            "displayName": {"text": "Sushi Liberdade"},
            "formattedAddress": "Rua Galvao Bueno, 200 - Sao Paulo",
            "location": {"latitude": -23.55, "longitude": -46.63},
            "rating": 4.8,
            "types": ["japanese_restaurant"],
        }

        async def fake_search(query, **kwargs):
            if "Pinheiros" in query:
                return [fake_place_1]
            return [fake_place_1, fake_place_2]

        with (
            patch.object(seed_restaurants.settings, "GOOGLE_MAPS_API_KEY", "fake-key"),
            patch.object(seed_restaurants.settings, "DATABASE_URL", "sqlite:///:memory:"),
            patch.object(seed_restaurants, "get_sessionmaker", return_value=self.SessionLocal),
            patch.object(seed_restaurants, "search_places_paginated", side_effect=fake_search),
        ):
            summary = await seed_restaurants.seed_sao_paulo_restaurants(
                queries=["Pinheiros", "Liberdade"],
                max_pages=1,
                delay=0.0,
                dry_run=False,
            )

        self.assertEqual(summary["unique_fetched"], 2)
        self.assertEqual(summary["synced_count"], 2)
        self.assertEqual(summary["initial_count"], 0)
        self.assertEqual(summary["final_count"], 2)
        self.assertEqual(summary["failed_queries"], 0)

        db = self.SessionLocal()
        try:
            self.assertEqual(db.query(Restaurante).count(), 2)
            self.assertGreaterEqual(db.query(Tags).count(), 2)
            self.assertEqual(db.query(HorarioDeFuncionamento).count(), 1)
        finally:
            db.close()

    def test_build_search_targets_scopes_and_filters(self):
        targets = seed_restaurants.build_search_targets(scope="capitais")
        self.assertEqual(len(seed_restaurants.BRAZILIAN_CAPITALS), 27)
        self.assertEqual(len(targets), 27 * 3)
        self.assertTrue(all("circle" in t.location_bias for t in targets if t.location_bias))

        curitiba_targets = seed_restaurants.build_search_targets(
            scope="capitais", capital_filter="Curitiba"
        )
        self.assertEqual(len(curitiba_targets), 3)
        self.assertTrue(all("Curitiba PR" in t.query for t in curitiba_targets))

        all_targets = seed_restaurants.build_search_targets(scope="all")
        expected_all = (
            27 * 3
            + 27 * 2
            + len(seed_restaurants.INTERIOR_CITIES) * 2
            + len(seed_restaurants.DEFAULT_SAO_PAULO_QUERIES)
        )
        self.assertEqual(len(all_targets), expected_all)

        mg_state_targets = seed_restaurants.build_search_targets(
            scope="estados", state_filter="MG"
        )
        self.assertEqual(len(mg_state_targets), 10)
        self.assertIsNone(mg_state_targets[0].location_bias)
        self.assertIn("Minas Gerais", mg_state_targets[0].query)

    async def test_skip_existing_skips_known_google_ids(self):
        existing_place = {
            "id": "gp-existing-1",
            "displayName": {"text": "Ja Cadastrado"},
            "formattedAddress": "Rua A, 10",
            "types": ["italian_restaurant"],
        }
        db = self.SessionLocal()
        try:
            google_places.sync_places_with_db([existing_place], db)
        finally:
            db.close()

        async def fake_search(query, **kwargs):
            return [existing_place]

        with (
            patch.object(seed_restaurants.settings, "GOOGLE_MAPS_API_KEY", "fake-key"),
            patch.object(seed_restaurants.settings, "DATABASE_URL", "sqlite:///:memory:"),
            patch.object(seed_restaurants, "get_sessionmaker", return_value=self.SessionLocal),
            patch.object(seed_restaurants, "search_places_paginated", side_effect=fake_search),
        ):
            summary = await seed_restaurants.seed_restaurants(
                targets=[seed_restaurants.SearchTarget("teste", None)],
                skip_existing=True,
                concurrency=2,
            )

        self.assertEqual(summary["unique_fetched"], 0)
        self.assertEqual(summary["synced_count"], 0)
        self.assertEqual(summary["final_count"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
