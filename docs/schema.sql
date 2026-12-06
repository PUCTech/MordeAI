-- Schema oficial do MordeAI (PostgreSQL / Supabase)

CREATE TABLE IF NOT EXISTS public."Usuario" (
  "UsuarioID" bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  "Login" character varying NOT NULL UNIQUE,
  "Senha" character varying NOT NULL,
  "Nome" character varying NOT NULL,
  "IsAdmin" boolean NOT NULL DEFAULT false,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT "Usuario_pkey" PRIMARY KEY ("UsuarioID")
);

CREATE TABLE IF NOT EXISTS public."Restaurante" (
  "RestauranteID" bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  "Nome" character varying NOT NULL,
  "Endereço" character varying NOT NULL,
  "Telefone" character varying,
  "GooglePlacesID" character varying NOT NULL UNIQUE,
  "Latitude" double precision,
  "Longitude" double precision,
  "NotaGoogle" numeric,
  created_at timestamp without time zone DEFAULT now(),
  CONSTRAINT "Restaurante_pkey" PRIMARY KEY ("RestauranteID")
);

CREATE TABLE IF NOT EXISTS public."Visita" (
  "VisitaID" bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  "RestauranteID" bigint NOT NULL,
  "UsuarioID" bigint NOT NULL,
  "DataVisita" date NOT NULL,
  "ValorGasto" numeric(10, 2),
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT "Visita_pkey" PRIMARY KEY ("VisitaID"),
  CONSTRAINT "Visita_UsuarioID_fkey" FOREIGN KEY ("UsuarioID") REFERENCES public."Usuario"("UsuarioID"),
  CONSTRAINT "Visita_RestauranteID_fkey" FOREIGN KEY ("RestauranteID") REFERENCES public."Restaurante"("RestauranteID")
);

CREATE TABLE IF NOT EXISTS public."Review" (
  "ReviewID" bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  "RestauranteID" bigint NOT NULL,
  "UsuarioID" bigint NOT NULL,
  "Nota" smallint NOT NULL,
  "Comentario" text,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone DEFAULT now(),
  CONSTRAINT "Review_pkey" PRIMARY KEY ("ReviewID"),
  CONSTRAINT "Review_RestauranteID_fkey" FOREIGN KEY ("RestauranteID") REFERENCES public."Restaurante"("RestauranteID"),
  CONSTRAINT "Review_UsuarioID_fkey" FOREIGN KEY ("UsuarioID") REFERENCES public."Usuario"("UsuarioID")
);

CREATE TABLE IF NOT EXISTS public."Favorito" (
  "FavoritoID" bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  "RestauranteID" bigint NOT NULL,
  "UsuarioID" bigint NOT NULL,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT "Favorito_pkey" PRIMARY KEY ("FavoritoID"),
  CONSTRAINT "Favorito_RestauranteID_fkey" FOREIGN KEY ("RestauranteID") REFERENCES public."Restaurante"("RestauranteID"),
  CONSTRAINT "Favorito_UsuarioID_fkey" FOREIGN KEY ("UsuarioID") REFERENCES public."Usuario"("UsuarioID"),
  CONSTRAINT "Favorito_UsuarioID_RestauranteID_key" UNIQUE ("UsuarioID", "RestauranteID")
);

CREATE TABLE IF NOT EXISTS public."HorarioDeFuncionamento" (
  "HorarioDeFuncionamentoID" bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  "RestauranteID" bigint NOT NULL,
  "DiaDaSemana" smallint NOT NULL,
  "HorarioDeAbertura" time without time zone NOT NULL,
  "HorarioDeFechamento" time without time zone NOT NULL,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT "HorarioDeFuncionamento_pkey" PRIMARY KEY ("HorarioDeFuncionamentoID"),
  CONSTRAINT "HorarioDeFuncionamento_RestauranteID_fkey" FOREIGN KEY ("RestauranteID") REFERENCES public."Restaurante"("RestauranteID")
);

CREATE TABLE IF NOT EXISTS public."Tags" (
  "TagsID" bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  "RestauranteID" bigint NOT NULL,
  "NomeTag" character varying NOT NULL,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT "Tags_pkey" PRIMARY KEY ("TagsID"),
  CONSTRAINT "Tags_RestauranteID_fkey" FOREIGN KEY ("RestauranteID") REFERENCES public."Restaurante"("RestauranteID")
);

-- Ajustes idempotentes para bancos ja provisionados
ALTER TABLE IF EXISTS public."Visita"
  ADD COLUMN IF NOT EXISTS "ValorGasto" numeric(10, 2);

ALTER TABLE IF EXISTS public."Usuario"
  ADD COLUMN IF NOT EXISTS "IsAdmin" boolean NOT NULL DEFAULT false;

ALTER TABLE IF EXISTS public."Usuario"
  DROP CONSTRAINT IF EXISTS "Usuario_Nome_key";

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM pg_constraint
    WHERE conname = 'Favorito_UsuarioID_RestauranteID_key'
  ) THEN
    ALTER TABLE public."Favorito"
      ADD CONSTRAINT "Favorito_UsuarioID_RestauranteID_key" UNIQUE ("UsuarioID", "RestauranteID");
  END IF;
END $$;
