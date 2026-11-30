import asyncio
import sys
from app.core.config import settings
from app.core.database import get_sessionmaker
from app.services.google_places import search_places, sync_places_with_db
from app.models.models import Restaurante

async def main():
    query = sys.argv[1] if len(sys.argv) > 1 else "restaurantes italianos em Pinheiros Sao Paulo"
    
    print("=" * 60)
    print("MordeAI - Teste de Sincronizacao Google Places -> SQLAlchemy")
    print("=" * 60)
    print(f"Termo de busca: '{query}'")
    
    # 1. Validacao de chaves
    if not settings.GOOGLE_MAPS_API_KEY:
        print("\n[ERRO] 'GOOGLE_MAPS_API_KEY' nao esta definida no arquivo .env!")
        return
        
    if not settings.DATABASE_URL:
        print("\n[ERRO] 'DATABASE_URL' nao esta definida no arquivo .env!")
        return

    # 2. Teste de conexao com o PostgreSQL via SQLAlchemy
    print("\n[1/3] Conectando ao PostgreSQL via SQLAlchemy...")
    try:
        SessionLocal = get_sessionmaker()
        db = SessionLocal()
        count = db.query(Restaurante).count()
        print(f"  [OK] Conexao bem sucedida! Total de restaurantes no banco: {count}")
    except Exception as e:
        print(f"  [ERRO] Falha na conexao com o banco: {e}")
        return

    # 3. Busca no Google Places
    print("\n[2/3] Consultando a Google Places API...")
    try:
        places = await search_places(query=query, max_results=3)
        print(f"  [OK] {len(places)} restaurantes encontrados no Google Places.")
        for i, p in enumerate(places, 1):
            name = p.get("displayName", {}).get("text", "Sem nome")
            addr = p.get("formattedAddress", "Sem endereco")
            print(f"    {i}. {name} ({addr})")
    except Exception as e:
        print(f"  [ERRO] Falha ao buscar no Google Places: {e}")
        db.close()
        return

    # 4. Sincronizacao no Banco com SQLAlchemy
    print("\n[3/3] Sincronizando com as tabelas (Restaurante, Tags, Horario De Funcionamento)...")
    try:
        saved = sync_places_with_db(places, db)
        print(f"  [OK] {len(saved)} restaurantes sincronizados com sucesso via SQLAlchemy!")
    except Exception as e:
        print(f"  [ERRO] Falha ao salvar no banco: {e}")
    finally:
        db.close()

    print("\n[SUCESSO] Teste concluido com sucesso!")

if __name__ == "__main__":
    asyncio.run(main())
