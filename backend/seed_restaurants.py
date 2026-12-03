"""
Script de carga inicial (seed) para popular o banco de dados do MordeAI
com restaurantes do Brasil usando a Google Places API (New).

Uso:
    python seed_restaurants.py                                  # Todas as 27 capitais (padrao)
    python seed_restaurants.py --scope estados                  # Populares por estado + polos do interior
    python seed_restaurants.py --scope estados --max-pages 3    # Ate 60 resultados por pesquisa
    python seed_restaurants.py --scope all --min-rating 4.0     # Capitais + estados + SP detalhado (nota >= 4.0)
    python seed_restaurants.py --scope estados --state MG       # Apenas Minas Gerais
    python seed_restaurants.py --capital Curitiba               # Apenas uma capital especifica
    python seed_restaurants.py --dry-run
    python seed_restaurants.py --list-queries
"""

import argparse
import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Sequence

import httpx

from app.core.config import settings
from app.core.database import get_sessionmaker
from app.models.models import Restaurante
from app.services.google_places import (
    SAO_PAULO_LOCATION_BIAS,
    make_location_bias,
    search_places_paginated,
    sync_places_with_db,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("seed_restaurants")


@dataclass(frozen=True)
class CityTarget:
    city: str
    state: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class StateTarget:
    state: str
    name: str


@dataclass(frozen=True)
class SearchTarget:
    query: str
    location_bias: dict[str, Any] | None


BRAZILIAN_CAPITALS: tuple[CityTarget, ...] = (
    CityTarget("Rio Branco", "AC", -9.9754, -67.8249),
    CityTarget("Maceio", "AL", -9.6498, -35.7089),
    CityTarget("Macapa", "AP", 0.0349, -51.0694),
    CityTarget("Manaus", "AM", -3.1190, -60.0217),
    CityTarget("Salvador", "BA", -12.9714, -38.5014),
    CityTarget("Fortaleza", "CE", -3.7172, -38.5433),
    CityTarget("Brasilia", "DF", -15.7975, -47.8919),
    CityTarget("Vitoria", "ES", -20.3155, -40.3128),
    CityTarget("Goiania", "GO", -16.6869, -49.2648),
    CityTarget("Sao Luis", "MA", -2.5307, -44.3068),
    CityTarget("Cuiaba", "MT", -15.6014, -56.0979),
    CityTarget("Campo Grande", "MS", -20.4697, -54.6201),
    CityTarget("Belo Horizonte", "MG", -19.9167, -43.9345),
    CityTarget("Belem", "PA", -1.4558, -48.4902),
    CityTarget("Joao Pessoa", "PB", -7.1195, -34.8450),
    CityTarget("Curitiba", "PR", -25.4284, -49.2733),
    CityTarget("Recife", "PE", -8.0476, -34.8770),
    CityTarget("Teresina", "PI", -5.0892, -42.8019),
    CityTarget("Rio de Janeiro", "RJ", -22.9068, -43.1729),
    CityTarget("Natal", "RN", -5.7945, -35.2110),
    CityTarget("Porto Alegre", "RS", -30.0346, -51.2177),
    CityTarget("Porto Velho", "RO", -8.7612, -63.9004),
    CityTarget("Boa Vista", "RR", 2.8235, -60.6758),
    CityTarget("Florianopolis", "SC", -27.5954, -48.5480),
    CityTarget("Sao Paulo", "SP", -23.5505, -46.6333),
    CityTarget("Aracaju", "SE", -10.9472, -37.0731),
    CityTarget("Palmas", "TO", -10.1840, -48.3336),
)

BRAZILIAN_STATES: tuple[StateTarget, ...] = (
    StateTarget("AC", "Acre"),
    StateTarget("AL", "Alagoas"),
    StateTarget("AP", "Amapa"),
    StateTarget("AM", "Amazonas"),
    StateTarget("BA", "Bahia"),
    StateTarget("CE", "Ceara"),
    StateTarget("DF", "Distrito Federal"),
    StateTarget("ES", "Espirito Santo"),
    StateTarget("GO", "Goias"),
    StateTarget("MA", "Maranhao"),
    StateTarget("MT", "Mato Grosso"),
    StateTarget("MS", "Mato Grosso do Sul"),
    StateTarget("MG", "Minas Gerais"),
    StateTarget("PA", "Para"),
    StateTarget("PB", "Paraiba"),
    StateTarget("PR", "Parana"),
    StateTarget("PE", "Pernambuco"),
    StateTarget("PI", "Piaui"),
    StateTarget("RJ", "Rio de Janeiro"),
    StateTarget("RN", "Rio Grande do Norte"),
    StateTarget("RS", "Rio Grande do Sul"),
    StateTarget("RO", "Rondonia"),
    StateTarget("RR", "Roraima"),
    StateTarget("SC", "Santa Catarina"),
    StateTarget("SP", "Sao Paulo"),
    StateTarget("SE", "Sergipe"),
    StateTarget("TO", "Tocantins"),
)

# Polos gastronomicos, turisticos e cidades do interior por estado
INTERIOR_CITIES: tuple[CityTarget, ...] = (
    # SP
    CityTarget("Campinas", "SP", -22.9099, -47.0626),
    CityTarget("Ribeirao Preto", "SP", -21.1775, -47.8103),
    CityTarget("Santos", "SP", -23.9608, -46.3336),
    CityTarget("Campos do Jordao", "SP", -22.7395, -45.5913),
    CityTarget("Sao Jose dos Campos", "SP", -23.2237, -45.9009),
    CityTarget("Sorocaba", "SP", -23.5015, -47.4526),
    # RJ
    CityTarget("Niteroi", "RJ", -22.8833, -43.1036),
    CityTarget("Armacao dos Buzios", "RJ", -22.7469, -41.8817),
    CityTarget("Petropolis", "RJ", -22.5050, -43.1786),
    CityTarget("Paraty", "RJ", -23.2178, -44.7131),
    # MG
    CityTarget("Uberlandia", "MG", -18.9186, -48.2772),
    CityTarget("Juiz de Fora", "MG", -21.7642, -43.3503),
    CityTarget("Ouro Preto", "MG", -20.3856, -43.5036),
    CityTarget("Tiradentes", "MG", -21.1103, -44.1744),
    # RS
    CityTarget("Gramado", "RS", -29.3746, -50.8764),
    CityTarget("Caxias do Sul", "RS", -29.1678, -51.1794),
    CityTarget("Bento Goncalves", "RS", -29.1662, -51.5165),
    # SC
    CityTarget("Balneario Camboriu", "SC", -26.9906, -48.6348),
    CityTarget("Joinville", "SC", -26.3044, -48.8487),
    CityTarget("Blumenau", "SC", -26.9194, -49.0661),
    # PR
    CityTarget("Londrina", "PR", -23.3045, -51.1696),
    CityTarget("Maringa", "PR", -23.4205, -51.9333),
    CityTarget("Foz do Iguacu", "PR", -25.5163, -54.5854),
    # BA
    CityTarget("Porto Seguro", "BA", -16.4497, -39.0647),
    CityTarget("Ilheus", "BA", -14.7935, -39.0464),
    CityTarget("Feira de Santana", "BA", -12.2664, -38.9663),
    # PE / CE / RN / AL / PB
    CityTarget("Olinda", "PE", -8.0089, -34.8553),
    CityTarget("Porto de Galinhas", "PE", -8.5067, -35.0056),
    CityTarget("Jijoca de Jericoacoara", "CE", -2.7966, -40.5122),
    CityTarget("Praia da Pipa", "RN", -6.2286, -35.0461),
    CityTarget("Maragogi", "AL", -9.0122, -35.2225),
    CityTarget("Campina Grande", "PB", -7.2306, -35.8811),
    # Centro-Oeste / Norte / ES
    CityTarget("Pirenopolis", "GO", -15.8520, -48.9589),
    CityTarget("Vila Velha", "ES", -20.3297, -40.2925),
    CityTarget("Bonito", "MS", -21.1261, -56.4836),
    CityTarget("Santarem", "PA", -2.4431, -54.7083),
)

CAPITAL_QUERY_TEMPLATES: tuple[str, ...] = (
    "melhores restaurantes em {city} {state}",
    "restaurante comida tipica brasileira em {city} {state}",
    "pizzaria hamburgueria restaurante japones em {city} {state}",
)

STATE_POPULAR_QUERY_TEMPLATES: tuple[str, ...] = (
    "restaurantes mais populares em {name}",
    "melhores restaurantes e gastronomia em {name}",
)

INTERIOR_QUERY_TEMPLATES: tuple[str, ...] = (
    "restaurantes mais populares em {city} {state}",
    "melhores restaurantes em {city} {state}",
)

DEFAULT_SAO_PAULO_QUERIES: tuple[str, ...] = (
    # Bairros gastronomicos de Sao Paulo
    "melhores restaurantes em Pinheiros Sao Paulo",
    "restaurantes na Vila Madalena Sao Paulo",
    "restaurantes nos Jardins Sao Paulo",
    "restaurantes no Itaim Bibi Sao Paulo",
    "restaurantes em Moema Sao Paulo",
    "restaurantes na Vila Mariana Sao Paulo",
    "restaurantes em Higienopolis Sao Paulo",
    "restaurantes em Perdizes Sao Paulo",
    "restaurantes na Bela Vista Bixiga Sao Paulo",
    "restaurantes na Liberdade Sao Paulo",
    "restaurantes no Tatuape Sao Paulo",
    "restaurantes em Santana Sao Paulo",
    "restaurantes no Brooklin Sao Paulo",
    "restaurantes na Barra Funda Sao Paulo",
    "restaurantes no Centro Historico Sao Paulo",
    # Culinarias e estilos variados
    "restaurante italiano cantina em Sao Paulo",
    "pizzaria tradicional em Sao Paulo",
    "restaurante japones sushi em Sao Paulo",
    "restaurante coreano em Sao Paulo",
    "restaurante brasileiro comida tipica em Sao Paulo",
    "churrascaria parrilla em Sao Paulo",
    "hamburgueria artesanal em Sao Paulo",
    "restaurante arabe em Sao Paulo",
    "restaurante vegetariano vegano em Sao Paulo",
    "restaurante frutos do mar em Sao Paulo",
    "restaurante mexicano em Sao Paulo",
    "restaurante peruano em Sao Paulo",
    "bistro frances em Sao Paulo",
    "padaria brunch cafe em Sao Paulo",
    "bar boteco petiscos em Sao Paulo",
)


def _matches_state(state_uf: str, state_name: str, state_filter: str | None) -> bool:
    if not state_filter:
        return True
    needle = state_filter.strip().lower()
    return needle == state_uf.lower() or needle in state_name.lower()


def build_search_targets(
    scope: str = "capitais",
    capital_filter: str | None = None,
    state_filter: str | None = None,
) -> list[SearchTarget]:
    """Monta a lista de consultas e seus respectivos locationBias conforme o escopo."""
    targets: list[SearchTarget] = []
    state_names = {s.state: s.name for s in BRAZILIAN_STATES}

    if scope in ("capitais", "all"):
        capitals = BRAZILIAN_CAPITALS
        if capital_filter:
            needle = capital_filter.strip().lower()
            capitals = tuple(
                c
                for c in capitals
                if needle in c.city.lower() or needle == c.state.lower()
            )
        if state_filter:
            capitals = tuple(
                c
                for c in capitals
                if _matches_state(c.state, state_names.get(c.state, ""), state_filter)
            )
        if not capitals and scope == "capitais":
            raise ValueError("Nenhuma capital encontrada para o filtro informado.")

        for cap in capitals:
            bias = make_location_bias(cap.latitude, cap.longitude, radius=30000.0)
            for template in CAPITAL_QUERY_TEMPLATES:
                targets.append(
                    SearchTarget(
                        query=template.format(city=cap.city, state=cap.state),
                        location_bias=bias,
                    )
                )

    if scope in ("estados", "all") and not capital_filter:
        states = tuple(
            s for s in BRAZILIAN_STATES if _matches_state(s.state, s.name, state_filter)
        )
        interior = tuple(
            c
            for c in INTERIOR_CITIES
            if _matches_state(c.state, state_names.get(c.state, ""), state_filter)
        )
        if not states and not interior and scope == "estados":
            raise ValueError(f"Nenhum estado encontrado para o filtro '{state_filter}'.")

        for st in states:
            for template in STATE_POPULAR_QUERY_TEMPLATES:
                targets.append(
                    SearchTarget(
                        query=template.format(name=st.name, state=st.state),
                        location_bias=None,
                    )
                )

        for city in interior:
            bias = make_location_bias(city.latitude, city.longitude, radius=30000.0)
            for template in INTERIOR_QUERY_TEMPLATES:
                targets.append(
                    SearchTarget(
                        query=template.format(city=city.city, state=city.state),
                        location_bias=bias,
                    )
                )

    if scope in ("sp", "all") and not capital_filter and not state_filter:
        for query in DEFAULT_SAO_PAULO_QUERIES:
            targets.append(SearchTarget(query=query, location_bias=SAO_PAULO_LOCATION_BIAS))

    return targets


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Popula o banco de dados com restaurantes populares do Brasil via Google Places."
    )
    parser.add_argument(
        "--scope",
        choices=["capitais", "estados", "sp", "all"],
        default="capitais",
        help=(
            "Escopo do seed: 'capitais' (27 capitais, padrao), 'estados' (populares por estado + "
            "polos do interior), 'sp' (detalhado SP) ou 'all' (tudo)."
        ),
    )
    parser.add_argument(
        "--capital",
        type=str,
        default=None,
        help="Filtra por uma capital especifica (ex: 'Curitiba', 'Salvador').",
    )
    parser.add_argument(
        "--state",
        type=str,
        default=None,
        help="Filtra por estado/UF (ex: 'MG', 'Bahia', 'RS').",
    )
    parser.add_argument(
        "--min-rating",
        type=float,
        default=None,
        help="Nota minima no Google (0.0 a 5.0, ex: 4.0) para priorizar os mais populares.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=1,
        choices=[1, 2, 3],
        help="Paginas por consulta (ate 20 resultados por pagina; padrao: 1).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limite maximo de restaurantes unicos a importar nesta execucao.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Intervalo opcional em segundos entre paginas/ondas na API (padrao: 0.0).",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=10,
        help="Quantidade de consultas executadas em paralelo na API (padrao: 10).",
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Ignora restaurantes cujo GooglePlacesID ja exista no banco (acelera re-execucoes).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Consulta a Google Places API sem gravar no banco de dados.",
    )
    parser.add_argument(
        "--list-queries",
        action="store_true",
        help="Lista as consultas planejadas e encerra sem chamar API ou banco.",
    )
    return parser.parse_args(argv)


async def _fetch_target(
    idx: int,
    total: int,
    target: SearchTarget,
    semaphore: asyncio.Semaphore,
    client: httpx.AsyncClient,
    max_pages: int,
    min_rating: float | None,
    delay: float,
) -> tuple[SearchTarget, list[dict[str, Any]] | None, str | None]:
    async with semaphore:
        logger.info("[%d/%d] Buscando: %s", idx, total, target.query)
        try:
            places = await search_places_paginated(
                query=target.query,
                max_pages=max_pages,
                page_size=20,
                location_bias=target.location_bias,
                included_type="restaurant",
                min_rating=min_rating,
                page_delay=delay,
                client=client,
            )
            return target, places, None
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status in (401, 403):
                logger.error(
                    "Erro de autenticacao/permissao (%d) na Google Places API: %s",
                    status,
                    exc.response.text,
                )
                raise ValueError(
                    f"Google Places API retornou {status}. Verifique sua GOOGLE_MAPS_API_KEY "
                    "e se a 'Places API (New)' esta ativada no Google Cloud."
                ) from exc
            return target, None, f"HTTP {status}: {exc}"
        except Exception as exc:
            return target, None, str(exc)


async def seed_restaurants(
    targets: Sequence[SearchTarget] | None = None,
    max_pages: int = 1,
    limit: int | None = None,
    delay: float = 0.0,
    min_rating: float | None = None,
    concurrency: int = 10,
    skip_existing: bool = False,
    dry_run: bool = False,
) -> dict[str, int]:
    """Executa consultas concorrentes, deduplica por GooglePlacesID e sincroniza em lote no banco."""
    if not settings.GOOGLE_MAPS_API_KEY:
        raise ValueError("GOOGLE_MAPS_API_KEY nao esta configurada no .env")

    if targets is None:
        targets = build_search_targets(scope="capitais")

    concurrency = max(1, concurrency)
    db = None
    initial_count = 0
    seen_ids: set[str] = set()

    if not dry_run:
        if not settings.DATABASE_URL:
            raise ValueError("DATABASE_URL nao esta configurada no .env")
        SessionLocal = get_sessionmaker()
        db = SessionLocal()
        if skip_existing:
            existing_ids = [row[0] for row in db.query(Restaurante.GooglePlacesID).all()]
            initial_count = len(existing_ids)
            seen_ids.update(existing_ids)
        else:
            initial_count = db.query(Restaurante).count()
        logger.info("Total inicial de restaurantes no banco: %d", initial_count)

    total_fetched = 0
    total_synced = 0
    failed_queries = 0
    new_unique_count = 0
    total_targets = len(targets)

    limits = httpx.Limits(
        max_connections=max(20, concurrency * 2),
        max_keepalive_connections=max(10, concurrency),
    )
    semaphore = asyncio.Semaphore(concurrency)

    try:
        async with httpx.AsyncClient(timeout=20.0, limits=limits) as client:
            for wave_start in range(0, total_targets, concurrency):
                if limit is not None and new_unique_count >= limit:
                    logger.info("Limite de %d novos restaurantes atingido. Encerrando buscas.", limit)
                    break

                if wave_start > 0 and delay > 0:
                    await asyncio.sleep(delay)

                wave_targets = targets[wave_start : wave_start + concurrency]
                tasks = [
                    _fetch_target(
                        idx=wave_start + offset + 1,
                        total=total_targets,
                        target=target,
                        semaphore=semaphore,
                        client=client,
                        max_pages=max_pages,
                        min_rating=min_rating,
                        delay=delay,
                    )
                    for offset, target in enumerate(wave_targets)
                ]
                results = await asyncio.gather(*tasks)

                wave_batch: list[dict[str, Any]] = []
                for target, places, error_msg in results:
                    if error_msg is not None or places is None:
                        failed_queries += 1
                        logger.warning("Falha na consulta '%s': %s", target.query, error_msg)
                        continue

                    for place in places:
                        place_id = place.get("id")
                        if not place_id or place_id in seen_ids:
                            continue
                        seen_ids.add(place_id)
                        wave_batch.append(place)
                        new_unique_count += 1
                        if limit is not None and new_unique_count >= limit:
                            break

                total_fetched += len(wave_batch)

                if dry_run:
                    logger.info(
                        "  [dry-run] Onda %d-%d: %d novos restaurantes unicos.",
                        wave_start + 1,
                        wave_start + len(wave_targets),
                        len(wave_batch),
                    )
                    continue

                if wave_batch and db is not None:
                    try:
                        saved = sync_places_with_db(wave_batch, db)
                        total_synced += len(saved)
                        logger.info(
                            "  [OK] Lote %d-%d: %d restaurantes sincronizados em batch.",
                            wave_start + 1,
                            wave_start + len(wave_targets),
                            len(saved),
                        )
                    except Exception as exc:
                        db.rollback()
                        failed_queries += 1
                        logger.error(
                            "  [ERRO] Falha ao sincronizar lote %d-%d: %s",
                            wave_start + 1,
                            wave_start + len(wave_targets),
                            exc,
                        )

        final_count = db.query(Restaurante).count() if db is not None else initial_count
    finally:
        if db is not None:
            db.close()

    return {
        "initial_count": initial_count,
        "final_count": final_count,
        "unique_fetched": total_fetched,
        "synced_count": total_synced,
        "failed_queries": failed_queries,
    }


async def seed_sao_paulo_restaurants(
    queries: Sequence[str] = DEFAULT_SAO_PAULO_QUERIES,
    max_pages: int = 1,
    limit: int | None = None,
    delay: float = 0.0,
    concurrency: int = 10,
    dry_run: bool = False,
) -> dict[str, int]:
    """Wrapper de compatibilidade para rodar apenas as consultas de Sao Paulo."""
    targets = [SearchTarget(query=q, location_bias=SAO_PAULO_LOCATION_BIAS) for q in queries]
    return await seed_restaurants(
        targets=targets,
        max_pages=max_pages,
        limit=limit,
        delay=delay,
        concurrency=concurrency,
        dry_run=dry_run,
    )


async def main() -> None:
    args = parse_args()

    try:
        targets = build_search_targets(
            scope=args.scope,
            capital_filter=args.capital,
            state_filter=args.state,
        )
    except ValueError as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc

    if args.list_queries:
        print(f"Total de consultas configuradas ({len(targets)}) [scope={args.scope}]:")
        for idx, target in enumerate(targets, start=1):
            print(f"  {idx:3d}. {target.query}")
        return

    try:
        summary = await seed_restaurants(
            targets=targets,
            max_pages=args.max_pages,
            limit=args.limit,
            delay=args.delay,
            min_rating=args.min_rating,
            concurrency=args.concurrency,
            skip_existing=args.skip_existing,
            dry_run=args.dry_run,
        )
    except ValueError as exc:
        logger.error("Configuracao invalida: %s", exc)
        raise SystemExit(1) from exc

    print("\n" + "=" * 60)
    print(f"MordeAI - Resumo do Seed de Restaurantes (scope={args.scope})")
    print("=" * 60)
    print(f"Restaurantes unicos obtidos : {summary['unique_fetched']}")
    if not args.dry_run:
        print(f"Restaurantes sincronizados  : {summary['synced_count']}")
        print(f"Total antes / depois        : {summary['initial_count']} -> {summary['final_count']}")
    print(f"Consultas com falha         : {summary['failed_queries']}")


if __name__ == "__main__":
    asyncio.run(main())
