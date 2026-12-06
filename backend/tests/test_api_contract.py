import unittest
from datetime import datetime, time
from unittest.mock import patch
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine, event
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.models import HorarioDeFuncionamento, Restaurante, Tags, Usuario
from app.services.ai_service import get_available_restaurants


@compiles(BigInteger, "sqlite")
def _compile_bigint_sqlite(element, compiler, **kw):
    return "INTEGER"


class ApiContractTests(unittest.TestCase):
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

    def _register_and_login(
        self,
        login: str,
        nome: str,
        senha: str = "segredo123",
        is_admin: bool = False,
    ) -> dict[str, str]:
        reg = self.client.post(
            "/auth/registro",
            json={"login": login, "senha": senha, "nome": nome},
        )
        self.assertEqual(reg.status_code, 201)
        self.assertNotIn("senha", reg.json())
        self.assertFalse(reg.json()["isAdmin"])

        if is_admin:
            db = self.SessionLocal()
            try:
                user = db.query(Usuario).filter(Usuario.Login == login).one()
                user.IsAdmin = True
                db.commit()
            finally:
                db.close()

        resp = self.client.post("/auth/login", json={"login": login, "senha": senha})
        self.assertEqual(resp.status_code, 200)
        return {"Authorization": f"Bearer {resp.json()['token']}"}

    def test_auth_errors_and_jwt_secret_check(self):
        # Login sem JWT_SECRET configurado -> 500 padronizado
        with patch.object(settings, "JWT_SECRET", ""):
            self.client.post(
                "/auth/registro",
                json={"login": "a@mordeai.com", "senha": "123", "nome": "Ana"},
            )
            resp = self.client.post(
                "/auth/login",
                json={"login": "a@mordeai.com", "senha": "123"},
            )
            self.assertEqual(resp.status_code, 500)
            self.assertEqual(resp.json()["codigo"], "ERRO_INTERNO")

        with patch.object(settings, "JWT_SECRET", "test-secret-with-at-least-32-bytes-key"):
            # Login duplicado -> 409
            dup_login = self.client.post(
                "/auth/registro",
                json={"login": "a@mordeai.com", "senha": "123", "nome": "Outra Ana"},
            )
            self.assertEqual(dup_login.status_code, 409)
            self.assertEqual(dup_login.json()["codigo"], "CONFLITO")

            # Nome duplicado com login diferente -> permitido (201)
            dup_nome = self.client.post(
                "/auth/registro",
                json={"login": "b@mordeai.com", "senha": "123", "nome": "Ana"},
            )
            self.assertEqual(dup_nome.status_code, 201)
            self.assertEqual(dup_nome.json()["nome"], "Ana")

            # Senha errada -> 401
            bad_login = self.client.post(
                "/auth/login",
                json={"login": "a@mordeai.com", "senha": "errada"},
            )
            self.assertEqual(bad_login.status_code, 401)
            self.assertEqual(bad_login.json()["codigo"], "NAO_AUTENTICADO")

            # /usuarios/me sem token -> 401
            self.assertEqual(self.client.get("/usuarios/me").status_code, 401)

    def test_restaurantes_crud_and_no_n_plus_one_tags(self):
        with patch.object(settings, "JWT_SECRET", "test-secret-with-at-least-32-bytes-key"):
            user_headers = self._register_and_login("comum@mordeai.com", "ComumUser")
            headers = self._register_and_login("crud@mordeai.com", "CrudUser", is_admin=True)

            # POST sem token -> 401
            self.assertEqual(
                self.client.post(
                    "/restaurantes",
                    json={"nome": "X", "endereco": "Rua Y", "tags": ["Bar"]},
                ).status_code,
                401,
            )

            # POST por usuario comum -> 403
            self.assertEqual(
                self.client.post(
                    "/restaurantes",
                    json={"nome": "X", "endereco": "Rua Y", "tags": ["Bar"]},
                    headers=user_headers,
                ).status_code,
                403,
            )

            # POST valido sem googlePlacesId (gera manual-...)
            criado = self.client.post(
                "/restaurantes",
                json={
                    "nome": "  Trattoria Bella  ",
                    "endereco": "Rua Augusta, 500",
                    "tags": ["Italiana", "italiana", " Massas "],
                    "latitude": -23.55,
                    "longitude": -46.66,
                },
                headers=headers,
            )
            self.assertEqual(criado.status_code, 201)
            body = criado.json()
            self.assertEqual(body["nome"], "Trattoria Bella")
            self.assertEqual(body["tags"], ["Italiana", "Massas"])
            self.assertEqual(body["latitude"], -23.55)
            self.assertEqual(body["longitude"], -46.66)
            self.assertTrue(body["googlePlacesId"].startswith("manual-"))
            rest_id = body["id"]

            # Criar mais restaurantes para checar N+1 e paginacao
            for idx in range(5):
                r = self.client.post(
                    "/restaurantes",
                    json={
                        "nome": f"Bistro {idx}",
                        "endereco": f"Rua {idx}",
                        "tags": ["Francesa", "Vinhos"],
                    },
                    headers=headers,
                )
                self.assertEqual(r.status_code, 201)

            # Contar queries SQL em GET /restaurantes (count + select restaurantes + selectinload tags = 3)
            queries: list[str] = []

            def count_queries(conn, cursor, statement, parameters, context, executemany):
                queries.append(statement)

            event.listen(self.engine, "before_cursor_execute", count_queries)
            try:
                lista = self.client.get("/restaurantes?pagina=1&tamanho=10", headers=headers)
            finally:
                event.remove(self.engine, "before_cursor_execute", count_queries)

            self.assertEqual(lista.status_code, 200)
            self.assertEqual(lista.json()["total"], 6)
            self.assertEqual(len(lista.json()["itens"]), 6)
            # Sem N+1: 4 queries fixas (Usuario do JWT, COUNT, SELECT Restaurante, SELECT Tags IN (...))
            self.assertLessEqual(len(queries), 4)

            # Usuario comum nao pode editar nem excluir restaurantes -> 403
            self.assertEqual(
                self.client.put(
                    f"/restaurantes/{rest_id}",
                    json={"nome": "Hack", "endereco": "Rua Hack", "tags": ["Bar"]},
                    headers=user_headers,
                ).status_code,
                403,
            )
            self.assertEqual(
                self.client.delete(f"/restaurantes/{rest_id}", headers=user_headers).status_code,
                403,
            )

            # GET /restaurantes/tags retorna contagem ordenada por frequencia
            tags_resp = self.client.get("/restaurantes/tags", headers=user_headers)
            self.assertEqual(tags_resp.status_code, 200)
            tags_body = tags_resp.json()
            self.assertEqual(tags_body[0]["nome"], "Francesa")
            self.assertEqual(tags_body[0]["quantidade"], 5)

            # PUT atualiza campos e substitui tags (admin)
            atualizado = self.client.put(
                f"/restaurantes/{rest_id}",
                json={
                    "nome": "Trattoria Nova",
                    "endereco": "Av. Paulista, 1000",
                    "tags": ["Pizza"],
                    "latitude": -23.56,
                    "longitude": -46.65,
                },
                headers=headers,
            )
            self.assertEqual(atualizado.status_code, 200)
            self.assertEqual(atualizado.json()["nome"], "Trattoria Nova")
            self.assertEqual(atualizado.json()["tags"], ["Pizza"])
            self.assertEqual(atualizado.json()["googlePlacesId"], body["googlePlacesId"])

            # GET detalhe
            detalhe = self.client.get(f"/restaurantes/{rest_id}", headers=headers)
            self.assertEqual(detalhe.status_code, 200)
            self.assertEqual(detalhe.json()["endereco"], "Av. Paulista, 1000")

            # DELETE remove restaurante
            removido = self.client.delete(f"/restaurantes/{rest_id}", headers=headers)
            self.assertEqual(removido.status_code, 204)
            self.assertEqual(
                self.client.get(f"/restaurantes/{rest_id}", headers=headers).status_code,
                404,
            )

    def test_aberto_agora_filter_including_overnight(self):
        fuso = ZoneInfo("America/Sao_Paulo")
        # Quarta-feira 01:00 (dia=3, dia_anterior=2)
        agora_fake = datetime(2026, 12, 2, 1, 0, tzinfo=fuso)

        db = self.SessionLocal()
        try:
            r_aberto_ontem = Restaurante(
                Nome="Bar da Madrugada",
                Endereço="Rua 1",
                GooglePlacesID="gp-madrugada",
            )
            r_fechado_hoje_madrugada = Restaurante(
                Nome="Bar So Quarta Noite",
                Endereço="Rua 2",
                GooglePlacesID="gp-quarta-noite",
            )
            r_aberto_diurno = Restaurante(
                Nome="Padaria 24h Parcial",
                Endereço="Rua 3",
                GooglePlacesID="gp-diurno",
            )
            db.add_all([r_aberto_ontem, r_fechado_hoje_madrugada, r_aberto_diurno])
            db.flush()
            # Terca (2) 20:00 -> 03:00 (aberto na quarta 01:00)
            db.add(
                HorarioDeFuncionamento(
                    RestauranteID=r_aberto_ontem.RestauranteID,
                    DiaDaSemana=2,
                    HorarioDeAbertura=time(20, 0),
                    HorarioDeFechamento=time(3, 0),
                )
            )
            # Quarta (3) 20:00 -> 03:00 (NAO aberto na quarta 01:00)
            db.add(
                HorarioDeFuncionamento(
                    RestauranteID=r_fechado_hoje_madrugada.RestauranteID,
                    DiaDaSemana=3,
                    HorarioDeAbertura=time(20, 0),
                    HorarioDeFechamento=time(3, 0),
                )
            )
            # Quarta (3) 00:00 -> 02:00 (aberto na quarta 01:00)
            db.add(
                HorarioDeFuncionamento(
                    RestauranteID=r_aberto_diurno.RestauranteID,
                    DiaDaSemana=3,
                    HorarioDeAbertura=time(0, 0),
                    HorarioDeFechamento=time(2, 0),
                )
            )
            db.commit()
        finally:
            db.close()

        with patch.object(settings, "JWT_SECRET", "test-secret-with-at-least-32-bytes-key"):
            headers = self._register_and_login("hor@mordeai.com", "HorUser")

            with patch("app.routers.restaurantes.datetime") as mock_dt:
                mock_dt.now.return_value = agora_fake
                resp = self.client.get("/restaurantes?abertoAgora=true", headers=headers)

            self.assertEqual(resp.status_code, 200)
            nomes = {item["nome"] for item in resp.json()["itens"]}
            self.assertEqual(resp.json()["total"], 2)
            self.assertEqual(nomes, {"Bar da Madrugada", "Padaria 24h Parcial"})

    def test_favoritos_visitas_reviews_and_horarios_contract(self):
        with patch.object(settings, "JWT_SECRET", "test-secret-with-at-least-32-bytes-key"):
            h_ana = self._register_and_login("ana@mordeai.com", "Ana", is_admin=True)
            h_bob = self._register_and_login("bob@mordeai.com", "Bob")

            rest = self.client.post(
                "/restaurantes",
                json={"nome": "Casa do Pao", "endereco": "Rua X", "tags": ["Padaria"]},
                headers=h_ana,
            ).json()
            rid = rest["id"]

            # Favoritos: PUT idempotente, DELETE 404 para restaurante inexistente, 204 para existente
            self.assertEqual(
                self.client.put("/favoritos/99999", headers=h_ana).status_code,
                404,
            )
            self.assertEqual(
                self.client.delete("/favoritos/99999", headers=h_ana).status_code,
                404,
            )
            self.assertEqual(
                self.client.put(f"/favoritos/{rid}", headers=h_ana).status_code,
                200,
            )
            self.assertEqual(
                self.client.put(f"/favoritos/{rid}", headers=h_ana).status_code,
                200,
            )
            self.assertEqual(len(self.client.get("/favoritos", headers=h_ana).json()), 1)
            self.assertEqual(
                self.client.delete(f"/favoritos/{rid}", headers=h_ana).status_code,
                204,
            )
            self.assertEqual(len(self.client.get("/favoritos", headers=h_ana).json()), 0)

            # Horarios: usuario comum -> 403; abertura >= fechamento (admin) -> 400
            self.assertEqual(
                self.client.put(
                    f"/restaurantes/{rid}/horarios",
                    json=[{"diaDaSemana": 1, "abertura": "10:00", "fechamento": "18:00"}],
                    headers=h_bob,
                ).status_code,
                403,
            )
            bad_hor = self.client.put(
                f"/restaurantes/{rid}/horarios",
                json=[{"diaDaSemana": 1, "abertura": "18:00", "fechamento": "18:00"}],
                headers=h_ana,
            )
            self.assertEqual(bad_hor.status_code, 400)
            self.assertEqual(bad_hor.json()["codigo"], "REQUISICAO_INVALIDA")

            # Visitas: preco opcional e isolamento de dono (403)
            vis_ana = self.client.post(
                "/visitas",
                json={"restauranteId": rid, "dataVisita": "2026-12-02", "preco": 75.5},
                headers=h_ana,
            )
            self.assertEqual(vis_ana.status_code, 201)
            self.assertEqual(vis_ana.json()["preco"], 75.5)
            vis_id = vis_ana.json()["id"]

            self.assertEqual(self.client.get("/visitas", headers=h_bob).json(), [])
            self.assertEqual(
                self.client.delete(f"/visitas/{vis_id}", headers=h_bob).status_code,
                403,
            )
            self.assertEqual(
                self.client.delete(f"/visitas/{vis_id}", headers=h_ana).status_code,
                204,
            )

            # Reviews: 1 por usuario por restaurante (409), privada, e 403 para outro usuario
            rev_ana = self.client.post(
                f"/restaurantes/{rid}/reviews",
                json={"nota": 5, "comentario": "Otimo"},
                headers=h_ana,
            )
            self.assertEqual(rev_ana.status_code, 201)
            rev_id = rev_ana.json()["id"]

            dup_rev = self.client.post(
                f"/restaurantes/{rid}/reviews",
                json={"nota": 4, "comentario": "De novo"},
                headers=h_ana,
            )
            self.assertEqual(dup_rev.status_code, 409)

            self.assertEqual(
                self.client.get(f"/restaurantes/{rid}/reviews", headers=h_bob).json()["total"],
                0,
            )
            self.assertEqual(
                self.client.put(
                    f"/reviews/{rev_id}",
                    json={"nota": 1, "comentario": "Hack"},
                    headers=h_bob,
                ).status_code,
                403,
            )
            self.assertEqual(
                self.client.delete(f"/reviews/{rev_id}", headers=h_bob).status_code,
                403,
            )
            self.assertEqual(
                self.client.delete(f"/reviews/{rev_id}", headers=h_ana).status_code,
                204,
            )

    def test_ai_catalog_orders_by_distance_when_coordinates_provided(self):
        db = self.SessionLocal()
        try:
            longe = Restaurante(
                Nome="Restaurante Longe",
                Endereço="Av. Atlantica - Rio de Janeiro",
                GooglePlacesID="gp-rio",
                Latitude=-22.9711,
                Longitude=-43.1822,
                NotaGoogle=5.0,
            )
            perto = Restaurante(
                Nome="Restaurante Perto",
                Endereço="Av. Paulista - Sao Paulo",
                GooglePlacesID="gp-sp",
                Latitude=-23.5614,
                Longitude=-46.6559,
                NotaGoogle=4.2,
            )
            db.add_all([longe, perto])
            db.flush()
            db.add_all([Tags(RestauranteID=longe.RestauranteID, NomeTag="Geral"), Tags(RestauranteID=perto.RestauranteID, NomeTag="Geral")])
            db.commit()

            catalog = get_available_restaurants(
                db,
                query_text="comida",
                limit=10,
                latitude=-23.56,
                longitude=-46.65,
            )
            self.assertEqual(catalog[0]["Nome"], "Restaurante Perto")
            self.assertIn("DistanciaKm", catalog[0])
            self.assertLess(catalog[0]["DistanciaKm"], catalog[1]["DistanciaKm"])
        finally:
            db.close()

    def test_unhandled_500_preserves_cors_and_hides_internal_details(self):
        client_no_raise = TestClient(app, raise_server_exceptions=False)
        with patch.object(settings, "JWT_SECRET", "test-secret-with-at-least-32-bytes-key"):
            headers = self._register_and_login("cors@mordeai.com", "CorsUser")
            headers["Origin"] = "https://mordeaiapp.vercel.app"

            with patch(
                "app.routers.chat.get_user_gastronomic_profile",
                side_effect=RuntimeError("psycopg.errors.UndefinedColumn: secret sql"),
            ):
                resp = client_no_raise.get("/chat/profile", headers=headers)

            self.assertEqual(resp.status_code, 500)
            self.assertEqual(
                resp.headers.get("access-control-allow-origin"),
                "https://mordeaiapp.vercel.app",
            )
            self.assertNotIn("UndefinedColumn", resp.text)
            self.assertNotIn("secret sql", resp.text)

            # Excecao nao tratada dentro de rota (ex.: GET /visitas) tambem precisa manter CORS
            with patch(
                "app.routers.visitas.select",
                side_effect=RuntimeError("column Visita.ValorGasto does not exist"),
            ):
                resp_visita = client_no_raise.get("/visitas", headers=headers)
            self.assertEqual(resp_visita.status_code, 500)
            self.assertEqual(
                resp_visita.headers.get("access-control-allow-origin"),
                "https://mordeaiapp.vercel.app",
            )
            self.assertNotIn("ValorGasto", resp_visita.text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
