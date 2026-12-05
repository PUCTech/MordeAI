import asyncio
import sys
from app.core.config import settings
from app.core.database import get_sessionmaker
from app.services.ai_service import generate_chat_recommendation, get_user_gastronomic_profile

async def main():
    usuario_id = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 1
    pergunta = (
        sys.argv[2]
        if len(sys.argv) > 2
        else "O que voce me recomenda comer hoje? Quero algo gostoso baseado no meu historico."
    )

    print("=" * 60)
    print("MordeAI - Teste de Chat de Recomendacao com Gemini AI + SQLAlchemy")
    print("=" * 60)
    print(f"UsuarioID: {usuario_id}")
    print(f"Pergunta: '{pergunta}'")

    # 1. Validacao de credenciais
    if not settings.GEMINI_API_KEY:
        print("\n[ERRO] 'GEMINI_API_KEY' nao esta definida no arquivo .env!")
        return

    if not settings.DATABASE_URL:
        print("\n[ERRO] 'DATABASE_URL' nao esta definida no arquivo .env!")
        return

    # 2. Conectar com SQLAlchemy
    SessionLocal = get_sessionmaker()
    db = SessionLocal()

    # 3. Carregar perfil do usuario
    print("\n[1/3] Carregando perfil gastronomico do usuario...")
    try:
        profile = get_user_gastronomic_profile(usuario_id, db)
        user_name = profile["usuario"].get("Nome", "Usuario")
        print(f"  [OK] Perfil carregado para: {user_name}")
        print(f"       - Favoritos: {len(profile['favoritos'])}")
        print(f"       - Reviews positivas (>=4 estrelas): {len(profile['reviews_positivas'])}")
        print(f"       - Reviews negativas (<=2 estrelas): {len(profile['reviews_negativas'])}")
        print(f"       - Total de visitas: {len(profile['visitas'])}")
    except Exception as e:
        print(f"  [ERRO] Falha ao carregar perfil: {e}")
        db.close()
        return

    # 4. Gerar recomendacao com Gemini
    print("\n[2/3] Enviando contexto para a Gemini API...")
    try:
        result = await generate_chat_recommendation(
            usuario_id=usuario_id,
            user_message=pergunta,
            db=db
        )
        print("  [OK] Resposta recebida da IA com sucesso!")
    except Exception as e:
        print(f"  [ERRO] Falha na chamada da Gemini API: {e}")
        db.close()
        return
    finally:
        db.close()

    # 5. Exibir resultado
    print("\n[3/3] Resposta do Concierge MordeAI:")
    print("-" * 60)
    print(result["reply"])
    print("-" * 60)

    recommended = result.get("recommended_restaurants", [])
    if recommended:
        print(f"\nRestaurantes recomendados estruturados ({len(recommended)}):")
        for idx, r in enumerate(recommended, 1):
            nome = r.get("Nome", "Sem nome")
            nota = r.get("NotaGoogle") or "N/A"
            motivo = r.get("MotivoRecomendacao") or "Sugerido pelo perfil"
            tags = ", ".join(r.get("Tags", []))
            print(f"  {idx}. {nome} (Nota Google: {nota})")
            print(f"     Tags: [{tags}]")
            print(f"     Motivo: {motivo}")
    else:
        print("\nNenhum card de restaurante especifico sugerido para esta consulta.")

    print("\n[SUCESSO] Teste de IA com SQLAlchemy concluido!")

if __name__ == "__main__":
    asyncio.run(main())
