# MordeAI - Diário Gastronômico Inteligente

O **MordeAI** é uma plataforma web criada para amantes da gastronomia organizarem suas experiências em restaurantes e descobrirem novos lugares por meio de recomendações personalizadas impulsionadas por Inteligência Artificial.

> **Acesse a aplicação em produção:** https://mordeaiapp.vercel.app/

---

## O Problema

Quando surge a vontade de comer algo diferente ou conhecer um lugar novo, enfrentamos dois dilemas frequentes:

* **Falta de sugestões direcionadas:** dificuldade em encontrar recomendações que realmente combinem com o paladar, momento ou contexto específico.
* **Perda da memória gastronômica:** esquecimento do nome do lugar, da localização exata, das visitas feitas ou das impressões sobre cada experiência.

---

## A Solução

O **MordeAI** funciona como um diário gastronômico pessoal integrado a um assistente de Inteligência Artificial e à busca de estabelecimentos via Google Places. A plataforma permite cadastrar/importar restaurantes, registrar visitas (com valor gasto), marcar favoritos e escrever avaliações, enquanto a IA analisa esse histórico para sugerir novas opções adequadas para cada momento.

---

## Diferenciais

| Plataformas Tradicionais (ex: Google Maps) | MordeAI |
| :--- | :--- |
| Usadas predominantemente para reclamações ou avaliações pontuais | Foco em construir histórico pessoal de visitas, gastos, favoritos e reviews |
| Recomendações genéricas baseadas na média de desconhecidos | Recomendações personalizadas via IA considerando o histórico individual do usuário |
| Interfaces genéricas com múltiplos tipos de estabelecimentos | Interface especializada e dedicada exclusivamente a restaurantes |

---

## Funcionalidades Implementadas

### Frontend (Next.js App Router)
* **Landing Page (`/`):** apresentação da plataforma e fluxo de acesso.
* **Autenticação (`/entrar` e `/cadastro`):** login e criação de conta com token JWT.
* **Catálogo e Busca (`/restaurantes`):** listagem paginada de restaurantes, busca por nome, filtro por tipo culinário/tags e status de funcionamento, importação via Google Places, marcação de favoritos, registro de visitas e avaliações (reviews), além de criação/edição/remoção para administradores.
* **Perfil Gastronômico (`/perfil`):** visualização consolidada do histórico, favoritos, visitas e avaliações do usuário.
* **Chat com IA (`/chat`):** assistente conversacional que recomenda restaurantes com base no perfil gastronômico do usuário.

### Backend (FastAPI)
* **Health Check:** `GET /`
* **Autenticação e Perfil:** `POST /auth/registro`, `POST /auth/login`, `GET /usuarios/me` (suporte a `IsAdmin` no banco e lista `ADMIN_LOGINS` via variável de ambiente).
* **Restaurantes e Horários:** `GET /restaurantes`, `GET /restaurantes/tags`, `GET /restaurantes/{restaurante_id}`, `GET /restaurantes/{restaurante_id}/horarios` para usuários autenticados; `POST /restaurantes`, `PUT /restaurantes/{restaurante_id}`, `DELETE /restaurantes/{restaurante_id}` e `PUT /restaurantes/{restaurante_id}/horarios` restritos a administradores.
* **Visitas, Favoritos e Reviews:**
  * `POST /visitas`, `GET /visitas`, `DELETE /visitas/{visita_id}` (incluindo `ValorGasto`)
  * `PUT /favoritos/{restaurante_id}`, `DELETE /favoritos/{restaurante_id}`, `GET /favoritos`
  * `POST /restaurantes/{restaurante_id}/reviews`, `GET /restaurantes/{restaurante_id}/reviews`, `PUT /reviews/{review_id}`, `DELETE /reviews/{review_id}`
* **Google Places:** `POST /places/search-and-sync` — busca primeiro no banco local (PostgreSQL) e complementa/sincroniza resultados via Google Places API (New).
* **Assistente de IA & Recomendações:** `POST /chat/recommend`, `GET /chat/profile`, `GET /chat/profile/{usuario_id}` e `POST /recomendacoes`.

---

## Arquitetura e Tecnologias

* **Frontend:** Next.js 16 (App Router), React 19, TypeScript 5, Tailwind CSS 4
* **Backend:** Python 3.12, FastAPI, Pydantic / pydantic-settings, SQLAlchemy 2, HTTPX, PyJWT, bcrypt, Uvicorn
* **Banco de Dados:** PostgreSQL 16 (via SQLAlchemy — compatível com container local ou provedores externos como Supabase, Neon e RDS)
* **Integração de Mapas:** Google Places API (New)
* **Inteligência Artificial:** Google Gemini API (`google-genai`, modelo configurável via `GEMINI_MODEL_NAME`, padrão `gemini-3.8-flash`)
* **Containerização:** Docker e Docker Compose (`db`, `backend` e `frontend`)
* **CI/CD:** GitHub Actions (`.github/workflows/ci.yml` e `.github/workflows/cd.yml`)

---

## Estrutura do Repositório

```text
MordeAI/
├── .github/
│   └── workflows/
│       ├── ci.yml                # Lint, testes unitários, build Next.js, typecheck e validação Docker
│       └── cd.yml                # Publicação de imagens no GHCR e deploy hooks (Render / Vercel)
├── backend/                      # API FastAPI
│   ├── app/
│   │   ├── core/                 # Configurações (.env), autenticação JWT, conexão DB e handlers de erro
│   │   ├── models/               # Modelos ORM SQLAlchemy
│   │   ├── routers/              # Endpoints (auth, restaurantes, visitas, favoritos, review, places, chat)
│   │   ├── schemas/              # Contratos Pydantic de entrada e saída
│   │   ├── services/             # Regras de negócio (Google Places, busca local e IA com Gemini)
│   │   └── main.py               # Inicialização da aplicação FastAPI e CORS
│   ├── tests/                    # Testes unitários e de contrato da API
│   ├── Dockerfile
│   ├── .env.example
│   ├── requirements.txt
│   ├── test_ai_chat.py           # Script manual de validação do chat com Gemini
│   └── test_places_sync.py       # Script manual de validação da sincronização Google Places
├── docs/
│   └── schema.sql                # Schema oficial PostgreSQL (aplicado no init do Docker)
├── frontend/                     # Aplicação Next.js
│   ├── app/                      # Páginas App Router (/, /entrar, /cadastro, /restaurantes, /perfil, /chat)
│   ├── components/               # Componentes de UI, modais, filtros e chat
│   ├── services/                 # Clientes HTTP para a API FastAPI
│   ├── types/                    # Tipagens TypeScript
│   ├── utils/                    # Utilitários de formatação
│   ├── Dockerfile
│   ├── .env.example
│   └── package.json
├── .env.example                  # Variáveis de ambiente para execução via Docker Compose
├── docker-compose.yml            # Orquestração de PostgreSQL, Backend e Frontend
└── README.md
```

---

## Modelo de Dados (PostgreSQL)

O schema oficial está documentado em [`docs/schema.sql`](docs/schema.sql) e é composto pelas seguintes tabelas:

* **`Usuario`:** cadastro, credenciais (`Login`, `Senha` com hash bcrypt), `Nome` e permissão `IsAdmin`.
* **`Restaurante`:** dados do estabelecimento (`Nome`, `Endereço`, `Telefone`, `GooglePlacesID` único, `Latitude`, `Longitude` e `NotaGoogle`).
* **`Tags`:** categorias e tipos culinários vinculados ao restaurante.
* **`HorarioDeFuncionamento`:** dias da semana (`DiaDaSemana`) e horários de abertura e fechamento.
* **`Review`:** notas (`Nota`) e comentários (`Comentario`) registrados pelos usuários.
* **`Visita`:** registro de datas visitadas (`DataVisita`) e gasto opcional (`ValorGasto`).
* **`Favorito`:** marcação única de restaurantes favoritos por usuário (`(UsuarioID, RestauranteID)`).

---

## Como Executar o Projeto

### Pré-requisitos
* **Com Docker:** Docker e Docker Compose instalados.
* **Execução manual:** Python 3.10+ (recomendado 3.12), Node.js 20+ e instância PostgreSQL configurada.
* **Chaves de API:** Google Cloud (Places API New) e Google Gemini API (`GEMINI_API_KEY`).

---

### Opção 1: Via Docker Compose (Recomendado)

1. Na raiz do repositório, crie o arquivo `.env` a partir do modelo:
   ```bash
   cp .env.example .env
   ```
   Preencha `GOOGLE_MAPS_API_KEY`, `GEMINI_API_KEY` e `JWT_SECRET` (e opcionalmente `DATABASE_URL` caso queira apontar para um PostgreSQL externo em vez do container `db`).

2. Suba os serviços (`db`, `backend` e `frontend`):
   ```bash
   docker compose up --build
   ```
   * O PostgreSQL será inicializado automaticamente com [`docs/schema.sql`](docs/schema.sql).
   * **Frontend:** `http://localhost:3000`
   * **Backend API:** `http://localhost:8000`
   * **Swagger (OpenAPI):** `http://localhost:8000/docs`

---

### Opção 2: Execução Local Manual

#### 1. Backend (FastAPI)

1. Acesse o diretório do backend:
   ```bash
   cd backend
   ```

2. Crie e ative o ambiente virtual:
   ```bash
   # Windows (PowerShell)
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1

   # Linux / macOS
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Instale as dependências:
   ```bash
   pip install -r requirements.txt
   ```

4. Crie o arquivo `backend/.env` com base em [`backend/.env.example`](backend/.env.example):
   ```env
   DATABASE_URL=postgresql://usuario:sua_senha@host:5432/postgres
   GOOGLE_MAPS_API_KEY=sua_chave_da_google_places_api_aqui
   GEMINI_API_KEY=sua_chave_gemini_aqui
   GEMINI_MODEL_NAME=gemini-3.8-flash
   JWT_SECRET=sua_chave_jwt_secreta_aqui
   JWT_MINUTOS=60
   CORS_ORIGINS=*
   ADMIN_LOGINS=
   ENVIRONMENT=development
   PORT=8000
   ```

5. Garanta que as tabelas existem no PostgreSQL executando [`docs/schema.sql`](docs/schema.sql) no seu banco e inicie o servidor:
   ```bash
   uvicorn app.main:app --reload
   ```
   A documentação Swagger estará disponível em `http://localhost:8000/docs`.

#### 2. Frontend (Next.js)

1. Acesse o diretório do frontend:
   ```bash
   cd frontend
   ```

2. Crie o arquivo `frontend/.env.local` (ou `.env`) com base em [`frontend/.env.example`](frontend/.env.example):
   ```env
   NEXT_PUBLIC_API_URL=http://localhost:8000
   ```

3. Instale as dependências e inicie o servidor de desenvolvimento:
   ```bash
   npm install
   npm run dev
   ```
   A interface estará disponível em `http://localhost:3000`.

---

## Testes e Qualidade (CI/CD)

### Backend
Dentro de `backend/` (com o ambiente virtual ativo):
```bash
# Lint (mesma verificação do CI)
ruff check --select E4,E7,E9,F app tests

# Testes unitários e de contrato
python -m unittest discover -s tests -v
```

### Frontend
Dentro de `frontend/`:
```bash
npm run lint
npx tsc --noEmit
npm run build
```

O workflow de **CI** ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) executa essas verificações e valida o `docker compose` e o build das imagens em pushes e pull requests para `main`. O workflow de **CD** ([`.github/workflows/cd.yml`](.github/workflows/cd.yml)) publica as imagens no GitHub Container Registry (`ghcr.io`) e aciona os webhooks opcionais de deploy (Render e Vercel) em pushes na `main`.

---

## Padrão de Branches e Contribuição

Para manter o fluxo de trabalho organizado entre os membros da equipe:

* `main`: código estável pronto para demonstração ou produção.
* `feat/<nome-da-funcionalidade>`: novas funcionalidades (ex: `feat/backend-auth`, `feat/frontend-integration`).
* `fix/<descricao-do-bug>`: correções de problemas (ex: `fix/backend-correcoes`, `fix/frontend-ux-permissoes`).
* `chore/<ajuste>`: configurações de build, Docker, CI/CD, scaffolding e documentação (ex: `chore/docker`, `chore/ci-cd`).
