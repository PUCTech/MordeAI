import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.models import Restaurante, Tags, Usuario


@compiles(BigInteger, "sqlite")
def _compile_bigint_sqlite(element, compiler, **kw):
    return "INTEGER"


class UnifiedAuthAndCrudTests(unittest.TestCase):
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
            r = Restaurante(
                Nome="Cantina Unificada",
                Endereço="Rua das Flores, 123",
                GooglePlacesID="gp-unified-1",
                NotaGoogle=4.7,
            )
            db.add(r)
            db.flush()
            db.add(Tags(RestauranteID=r.RestauranteID, NomeTag="Italiana"))
            db.commit()
            db.refresh(r)
            self.restaurante_id = r.RestauranteID
        finally:
            db.close()

    def tearDown(self):
        app.dependency_overrides.clear()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_auth_and_crud_flow(self):
        with patch.object(settings, "JWT_SECRET", "test-secret-with-at-least-32-bytes-key"):
            # Registro
            reg = self.client.post(
                "/auth/registro",
                json={"login": "user@mordeai.com", "senha": "123", "nome": "User"},
            )
            self.assertEqual(reg.status_code, 201)
            self.assertEqual(reg.json()["login"], "user@mordeai.com")

            # Login
            login = self.client.post(
                "/auth/login",
                json={"login": "user@mordeai.com", "senha": "123"},
            )
            self.assertEqual(login.status_code, 200)
            token = login.json()["token"]
            headers = {"Authorization": f"Bearer {token}"}

            # Perfil
            me = self.client.get("/usuarios/me", headers=headers)
            self.assertEqual(me.status_code, 200)
            self.assertEqual(me.json()["nome"], "User")
            self.assertFalse(me.json()["isAdmin"])

            # Restaurantes
            lista = self.client.get("/restaurantes?tag=italiana", headers=headers)
            self.assertEqual(lista.status_code, 200)
            self.assertEqual(lista.json()["total"], 1)
            self.assertEqual(lista.json()["itens"][0]["nome"], "Cantina Unificada")

            # Horarios: usuario comum bloqueado (403); admin permitido (200)
            horarios_comum = self.client.put(
                f"/restaurantes/{self.restaurante_id}/horarios",
                json=[{"diaDaSemana": 1, "abertura": "11:00", "fechamento": "22:00"}],
                headers=headers,
            )
            self.assertEqual(horarios_comum.status_code, 403)

            db = self.SessionLocal()
            try:
                user_db = db.query(Usuario).filter(Usuario.Login == "user@mordeai.com").one()
                user_db.IsAdmin = True
                db.commit()
            finally:
                db.close()

            me_admin = self.client.get("/usuarios/me", headers=headers)
            self.assertTrue(me_admin.json()["isAdmin"])

            horarios = self.client.put(
                f"/restaurantes/{self.restaurante_id}/horarios",
                json=[{"diaDaSemana": 1, "abertura": "11:00", "fechamento": "22:00"}],
                headers=headers,
            )
            self.assertEqual(horarios.status_code, 200)

            # Visitas
            visita = self.client.post(
                "/visitas",
                json={"restauranteId": self.restaurante_id, "dataVisita": "2026-12-01"},
                headers=headers,
            )
            self.assertEqual(visita.status_code, 201)

            # Favoritos
            fav = self.client.put(f"/favoritos/{self.restaurante_id}", headers=headers)
            self.assertEqual(fav.status_code, 200)
            self.assertEqual(len(self.client.get("/favoritos", headers=headers).json()), 1)

            # Reviews
            rev = self.client.post(
                f"/restaurantes/{self.restaurante_id}/reviews",
                json={"nota": 5, "comentario": "Excelente!"},
                headers=headers,
            )
            self.assertEqual(rev.status_code, 201)
            rev_id = rev.json()["id"]

            upd = self.client.put(
                f"/reviews/{rev_id}",
                json={"nota": 4, "comentario": "Muito bom"},
                headers=headers,
            )
            self.assertEqual(upd.status_code, 200)
            self.assertEqual(upd.json()["nota"], 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
