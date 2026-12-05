import asyncio
import json
import logging
import math
import re
from typing import Any
from google import genai
from google.genai import types
from sqlalchemy.orm import Session, joinedload, selectinload
from app.core.config import settings
from app.models.models import Usuario, Restaurante, Review, Visita, Favorito
from app.services.restaurant_search import search_restaurants_in_db

logger = logging.getLogger(__name__)

GEMINI_MODEL_NAME = settings.GEMINI_MODEL_NAME


def _get_gemini_client() -> genai.Client:
    """Instancia o cliente da Google GenAI SDK."""
    if not settings.GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY nao esta configurada no arquivo .env")
    return genai.Client(api_key=settings.GEMINI_API_KEY)


def get_user_gastronomic_profile(usuario_id: int, db: Session) -> dict[str, Any]:
    """
    Busca no banco via SQLAlchemy o historico gastronomico completo do usuario:
    - Perfil e Nome
    - Restaurantes favoritos
    - Reviews feitas (positivas e negativas)
    - Historico de visitas registradas
    """
    usuario = db.query(Usuario).filter(Usuario.UsuarioID == usuario_id).first()
    user_name = usuario.Nome if usuario else "Amigo Gastronomico"

    # 1. Favoritos
    favoritos_query = (
        db.query(Favorito)
        .options(joinedload(Favorito.restaurante).selectinload(Restaurante.tags))
        .filter(Favorito.UsuarioID == usuario_id)
        .all()
    )
    favoritos = []
    for fav in favoritos_query:
        if fav.restaurante:
            tags = [t.NomeTag for t in fav.restaurante.tags if t.NomeTag]
            favoritos.append({"Nome": fav.restaurante.Nome, "Tags": tags})

    # 2. Reviews
    reviews_query = (
        db.query(Review)
        .options(joinedload(Review.restaurante).selectinload(Restaurante.tags))
        .filter(Review.UsuarioID == usuario_id)
        .all()
    )
    reviews_positivas = []
    reviews_negativas = []

    for rev in reviews_query:
        nome_rest = rev.restaurante.Nome if rev.restaurante else "Restaurante"
        tags = [t.NomeTag for t in rev.restaurante.tags] if rev.restaurante else []
        detalhe = {
            "Restaurante": nome_rest,
            "Nota": rev.Nota,
            "Comentario": rev.Comentario,
            "Tags": tags,
        }
        if rev.Nota >= 4:
            reviews_positivas.append(detalhe)
        elif rev.Nota <= 2 and rev.Nota > 0:
            reviews_negativas.append(detalhe)

    # 3. Visitas
    visitas_query = (
        db.query(Visita)
        .options(joinedload(Visita.restaurante))
        .filter(Visita.UsuarioID == usuario_id)
        .all()
    )
    visitas = [
        {
            "Restaurante": vis.restaurante.Nome if vis.restaurante else "Restaurante",
            "DataVisita": str(vis.DataVisita)
        }
        for vis in visitas_query
    ]

    return {
        "usuario": {"UsuarioID": usuario_id, "Nome": user_name},
        "favoritos": favoritos,
        "reviews_positivas": reviews_positivas,
        "reviews_negativas": reviews_negativas,
        "visitas": visitas,
    }


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calcula distancia aproximada em quilometros entre duas coordenadas."""
    raio_terra_km = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lon / 2) ** 2
    )
    return 2 * raio_terra_km * math.asin(math.sqrt(a))


def get_available_restaurants(
    db: Session,
    query_text: str | None = None,
    limit: int = 30,
    latitude: float | None = None,
    longitude: float | None = None,
) -> list[dict[str, Any]]:
    """
    Busca restaurantes cadastrados no banco para o catalogo da IA,
    priorizando correspondencias com a mensagem do usuario (cidade, bairro, nome ou tags)
    e completando com os mais bem avaliados (e mais proximos quando houver coordenadas).
    """
    restaurantes = search_restaurants_in_db(
        db=db,
        query_text=query_text,
        limit=limit,
        require_all_keywords=False,
        fill_with_top_rated=True,
    )
    has_coords = latitude is not None and longitude is not None
    catalog = []
    for r in restaurantes:
        tags = [t.NomeTag for t in r.tags if t.NomeTag]
        item: dict[str, Any] = {
            "RestauranteID": r.RestauranteID,
            "Nome": r.Nome,
            "Endereco": r.Endereço,
            "Telefone": r.Telefone,
            "NotaGoogle": float(r.NotaGoogle) if r.NotaGoogle is not None else None,
            "Tags": tags,
        }
        if has_coords and r.Latitude is not None and r.Longitude is not None:
            item["DistanciaKm"] = round(
                _haversine_km(latitude, longitude, r.Latitude, r.Longitude), 2
            )
        catalog.append(item)

    if has_coords:
        catalog.sort(key=lambda item: item.get("DistanciaKm", float("inf")))

    return catalog


async def generate_chat_recommendation(
    usuario_id: int,
    user_message: str,
    db: Session,
    conversation_history: list[dict[str, str]] | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
) -> dict[str, Any]:
    """
    Gera recomendacao gastronomica inteligente usando Google Gemini e SQLAlchemy,
    contextualizada com o perfil do usuario e opcionalmente com sua localizacao.
    """
    client = _get_gemini_client()

    history_text = " ".join(
        msg.get("content", "")
        for msg in (conversation_history or [])[-2:]
        if msg.get("role") == "user"
    )
    search_context = f"{history_text} {user_message}".strip()

    profile = get_user_gastronomic_profile(usuario_id, db)
    catalog = get_available_restaurants(
        db,
        query_text=search_context,
        limit=30,
        latitude=latitude,
        longitude=longitude,
    )
    user_name = profile["usuario"]["Nome"]
    location_context = (
        f"\n- Localizacao atual do usuario: latitude={latitude}, longitude={longitude}"
        if latitude is not None and longitude is not None
        else ""
    )

    system_instruction = f"""
Voce e o Concierge Gastronomico Inteligente do MordeAI, um diario gastronomico pessoal.
Seu objetivo e ajudar o usuario ({user_name}) exclusivamente com recomendacoes gastronomicas personalizadas, acolhedoras e fundamentadas no que ele ja visitou e gostou.

PERFIL DO USUARIO:
- Nome: {user_name}
- Restaurantes Favoritos: {json.dumps(profile['favoritos'], default=str, ensure_ascii=False)}
- Lugares que visitou e AVALIOU BEM (Nota >= 4): {json.dumps(profile['reviews_positivas'], default=str, ensure_ascii=False)}
- Lugares que NAO gostou muito (Nota <= 2): {json.dumps(profile['reviews_negativas'], default=str, ensure_ascii=False)}
- Total de visitas registradas: {len(profile['visitas'])}{location_context}

RESTAURANTES DISPONIVEIS NO MORDEAI:
{json.dumps(catalog, default=str, ensure_ascii=False)}

REGRA ESTRITA DE ESCOPO (GUARDRAIL):
1. Seu dominio de atuacao e EXCLUSIVAMENTE gastronomia, comida, bebidas, restaurantes, culinaria, experiencias gastronomicas e preferencias de paladar.
2. Se o usuario fizer perguntas fora desse escopo (por exemplo: programacao, politica, esportes gerais, ciencia geral, mecanica, estudos, conselhos gerais, etc.), voce DEVE RECUSAR GENTILMENTE.
3. Ao recusar, explique que voce e o concierge do MordeAI dedicado exclusivamente a experiencias gastronomicas e convide o usuario a escolher algo para comer ou beber. Exemplo de resposta para fora de escopo:
   "Como concierge gastronomico do MordeAI, meu foco e te ajudar com restaurantes, experiencias culinarias e recomendacoes para o seu paladar. Que tal escolhermos um bom lugar para comer hoje?"
4. Quando a pergunta estiver fora do escopo, retorne SEMPRE "recommended_ids": [] no bloco JSON.

DIRETRIZES DE RECOMENDACAO:
1. Conecte sua recomendacao com o historico real dele (ex: "Como voce deu nota 5 para o restaurante X e adorou massas italianas, tenho certeza que vai gostar de...").
2. Evite sugerir tipos de culinaria ou locais que ele avaliou negativamente, a menos que ele peca especificamente.
3. Se ele pedir uma categoria nova que nunca visitou, incentive a nova experiencia citando que e uma otima chance de expandir o diario dele.
4. Se for saudacao ou conversa inicial amigavel (ex: "Ola", "Boa noite"), responda cordialmente como concierge e pergunte que estilo de refeicao ou culinaria ele deseja hoje.
5. Alem do texto conversacional amigavel, retorne SEMPRE um bloco JSON no final da sua resposta, delimitado por ```json ... ``` com o formato:
{{
  "recommended_ids": [id_restaurante_1, id_restaurante_2],
  "reasons": {{
     "id_restaurante_1": "Motivo curto de 1 frase",
     "id_restaurante_2": "Motivo curto de 1 frase"
  }}
}}
Se nenhum restaurante do catalogo se encaixar, for saudacao inicial ou pergunta fora de escopo, retorne recommended_ids vazio: [].
"""

    contents = []

    if conversation_history:
        for msg in conversation_history:
            role = "user" if msg.get("role") == "user" else "model"
            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=msg.get("content", ""))]
                )
            )

    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=user_message)]
        )
    )

    # 4. Chama a API do Gemini com fallback automatico em caso de sobrecarga temporaria (503)
    candidate_models = list(
        dict.fromkeys([
            GEMINI_MODEL_NAME,
            "gemini-3.5-flash",
            "gemini-3.1-flash-lite",
        ])
    )

    response = None
    last_error = None

    for model_name in candidate_models:
        try:
            response = await asyncio.to_thread(
                client.models.generate_content,
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.7,
                ),
            )
            if response and response.text:
                break
        except Exception as e:
            last_error = e
            logger.warning(f"Tentativa com modelo {model_name} falhou: {e}. Tentando proximo...")

    if not response or not response.text:
        raise last_error or RuntimeError("Nenhum modelo Gemini respondeu.")

    full_text = response.text or ""
    reply_text = full_text.strip()
    recommended_ids: list[Any] = []
    reasons: dict[str, Any] = {}

    json_match = re.search(
        r"```(?:json)?\s*(\{.*?\})\s*```",
        full_text,
        re.DOTALL | re.IGNORECASE,
    )
    if json_match:
        try:
            parsed = json.loads(json_match.group(1))
            recommended_ids = parsed.get("recommended_ids") or []
            reasons = parsed.get("reasons") or {}
            reply_text = (
                full_text[: json_match.start()] + full_text[json_match.end() :]
            ).strip()
        except Exception as e:
            logger.warning(f"Nao foi possivel extrair JSON estruturado da resposta do Gemini: {e}")

    catalog_map = {r["RestauranteID"]: r for r in catalog}
    recommended_structured = []
    seen_ids: set[int] = set()

    for raw_rid in recommended_ids:
        try:
            rid = int(raw_rid)
        except (TypeError, ValueError):
            continue
        if rid in seen_ids:
            continue
        rest = catalog_map.get(rid)
        if rest:
            seen_ids.add(rid)
            recommended_structured.append({
                "RestauranteID": rest["RestauranteID"],
                "Nome": rest["Nome"],
                "Endereco": rest.get("Endereco"),
                "NotaGoogle": rest.get("NotaGoogle"),
                "Tags": rest.get("Tags", []),
                "MotivoRecomendacao": reasons.get(str(rid)) or reasons.get(rid),
            })

    return {
        "reply": reply_text,
        "recommended_restaurants": recommended_structured
    }
