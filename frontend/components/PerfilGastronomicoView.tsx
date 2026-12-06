"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { PerfilGastronomico } from "@/types/restaurante";
import { ApiError } from "@/services/api";
import { buscarPerfilGastronomico } from "@/services/chat";
import { useUsuarioLogado } from "@/components/AuthGuard";
import { formatarDataCurta } from "@/utils/formatar";

export default function PerfilGastronomicoView() {
  const usuario = useUsuarioLogado();
  const [perfil, setPerfil] = useState<PerfilGastronomico | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState("");

  useEffect(() => {
    let ativo = true;
    buscarPerfilGastronomico()
      .then((dados) => {
        if (ativo) {
          setPerfil(dados);
        }
      })
      .catch((err) => {
        if (ativo) {
          setErro(
            err instanceof ApiError
              ? err.message
              : "Não foi possível carregar seu perfil gastronômico."
          );
        }
      })
      .finally(() => {
        if (ativo) {
          setCarregando(false);
        }
      });

    return () => {
      ativo = false;
    };
  }, []);

  if (carregando) {
    return (
      <p className="py-12 text-center text-neutral-600">
        Carregando seu perfil gastronômico...
      </p>
    );
  }

  if (erro || !perfil) {
    return (
      <div className="rounded-3xl border border-vermelho bg-cartao p-6 text-center">
        <p className="font-semibold text-vermelho">
          {erro || "Perfil indisponível no momento."}
        </p>
      </div>
    );
  }

  // Agrega as tags mais frequentes entre favoritos e avaliações positivas
  const contagemTags = new Map<string, number>();
  for (const fav of perfil.favoritos) {
    for (const tag of fav.Tags) {
      contagemTags.set(tag, (contagemTags.get(tag) ?? 0) + 2);
    }
  }
  for (const rev of perfil.reviews_positivas) {
    for (const tag of rev.Tags) {
      contagemTags.set(tag, (contagemTags.get(tag) ?? 0) + 1);
    }
  }
  const topTags = Array.from(contagemTags.entries())
    .sort((a, b) => b[1] - a[1])
    .slice(0, 8)
    .map(([tag]) => tag);

  return (
    <div className="space-y-8">
      {/* Cabeçalho do perfil */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-xs font-bold uppercase tracking-widest text-vermelho">
            Seu perfil gastronômico
          </p>
          <h1 className="mt-2 text-4xl font-extrabold tracking-tight sm:text-5xl">
            Olá, {perfil.usuario.Nome}.
          </h1>
          {usuario && (
            <p className="mt-2 text-sm text-neutral-700">
              Conectado como <span className="font-semibold">{usuario.login}</span>
            </p>
          )}
        </div>

        <div className="flex flex-wrap gap-3">
          <Link
            href="/restaurantes"
            className="rounded-full border border-borda bg-cartao px-5 py-3 text-sm font-bold hover:border-vermelho"
          >
            Explorar restaurantes
          </Link>
          <Link
            href="/chat"
            className="rounded-full bg-vermelho px-5 py-3 text-sm font-bold text-white"
          >
            ✦ Pedir sugestão à IA
          </Link>
        </div>
      </div>

      {/* Resumo numérico */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 sm:gap-4">
        <MetricCard titulo="Favoritos" valor={perfil.favoritos.length} destaque />
        <MetricCard titulo="Visitas" valor={perfil.visitas.length} />
        <MetricCard titulo="Bem avaliados" valor={perfil.reviews_positivas.length} />
        <MetricCard titulo="Menos curtidos" valor={perfil.reviews_negativas.length} />
      </div>

      {/* Culinárias preferidas */}
      <section className="rounded-3xl border border-borda bg-cartao p-6">
        <p className="text-xs font-bold uppercase tracking-widest text-vermelho">
          Paladar em destaque
        </p>
        <h2 className="mt-1 text-2xl font-bold">Culinárias e estilos favoritos</h2>
        {topTags.length === 0 ? (
          <p className="mt-3 text-sm text-neutral-700">
            Favorite restaurantes ou publique avaliações positivas para construir seu perfil de sabores.
          </p>
        ) : (
          <div className="mt-4 flex flex-wrap gap-2">
            {topTags.map((tag) => (
              <span
                key={tag}
                className="rounded-full border border-borda bg-fundo px-4 py-2 text-sm font-bold"
              >
                {tag}
              </span>
            ))}
          </div>
        )}
      </section>

      {/* Favoritos e Visitas */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-3xl border border-borda bg-cartao p-6">
          <p className="text-xs font-bold uppercase tracking-widest text-vermelho">
            Coração cheio
          </p>
          <h2 className="mt-1 text-2xl font-bold">Restaurantes favoritos</h2>
          {perfil.favoritos.length === 0 ? (
            <p className="mt-3 text-sm text-neutral-700">
              Você ainda não favoritou nenhum restaurante.
            </p>
          ) : (
            <ul className="mt-4 space-y-3">
              {perfil.favoritos.map((fav, idx) => (
                <li
                  key={`${fav.Nome}-${idx}`}
                  className="rounded-2xl border border-borda bg-fundo p-4"
                >
                  <p className="font-bold">{fav.Nome}</p>
                  {fav.Tags.length > 0 && (
                    <p className="mt-1 text-xs font-semibold uppercase tracking-wider text-vermelho">
                      {fav.Tags.join(" · ")}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-3xl border border-borda bg-cartao p-6">
          <p className="text-xs font-bold uppercase tracking-widest text-vermelho">
            Linha do tempo
          </p>
          <h2 className="mt-1 text-2xl font-bold">Histórico de visitas</h2>
          {perfil.visitas.length === 0 ? (
            <p className="mt-3 text-sm text-neutral-700">
              Nenhuma visita registrada até agora.
            </p>
          ) : (
            <ul className="mt-4 space-y-3">
              {perfil.visitas.map((v, idx) => (
                <li
                  key={`${v.Restaurante}-${v.DataVisita}-${idx}`}
                  className="flex items-center justify-between gap-2 rounded-2xl border border-borda bg-fundo p-4"
                >
                  <span className="font-bold">{v.Restaurante}</span>
                  <span className="text-sm text-neutral-700">
                    {formatarDataCurta(v.DataVisita)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* Avaliações */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-3xl border border-borda bg-cartao p-6">
          <p className="text-xs font-bold uppercase tracking-widest text-vermelho">
            Nota 4 ou 5
          </p>
          <h2 className="mt-1 text-2xl font-bold">Experiências que você amou</h2>
          {perfil.reviews_positivas.length === 0 ? (
            <p className="mt-3 text-sm text-neutral-700">
              Ainda não há avaliações positivas registradas.
            </p>
          ) : (
            <ul className="mt-4 space-y-3">
              {perfil.reviews_positivas.map((rev, idx) => (
                <li
                  key={`${rev.Restaurante}-${idx}`}
                  className="rounded-2xl border border-borda bg-fundo p-4"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-bold">{rev.Restaurante}</p>
                    <span className="font-bold text-vermelho">★ {rev.Nota}</span>
                  </div>
                  {rev.Comentario && (
                    <p className="mt-2 text-sm text-neutral-700">{rev.Comentario}</p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-3xl border border-borda bg-cartao p-6">
          <p className="text-xs font-bold uppercase tracking-widest text-neutral-600">
            Nota 1 ou 2
          </p>
          <h2 className="mt-1 text-2xl font-bold">Lugares para evitar</h2>
          {perfil.reviews_negativas.length === 0 ? (
            <p className="mt-3 text-sm text-neutral-700">
              Nenhuma avaliação negativa registrada.
            </p>
          ) : (
            <ul className="mt-4 space-y-3">
              {perfil.reviews_negativas.map((rev, idx) => (
                <li
                  key={`${rev.Restaurante}-${idx}`}
                  className="rounded-2xl border border-borda bg-fundo p-4"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-bold">{rev.Restaurante}</p>
                    <span className="font-bold text-neutral-700">★ {rev.Nota}</span>
                  </div>
                  {rev.Comentario && (
                    <p className="mt-2 text-sm text-neutral-700">{rev.Comentario}</p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}

function MetricCard({
  titulo,
  valor,
  destaque = false,
}: {
  titulo: string;
  valor: number;
  destaque?: boolean;
}) {
  return (
    <div
      className={`rounded-3xl border p-4 sm:p-5 ${
        destaque
          ? "border-marrom bg-marrom text-cartao"
          : "border-borda bg-cartao text-tinta"
      }`}
    >
      <p className="text-xs font-bold uppercase tracking-widest opacity-70">{titulo}</p>
      <p className="mt-2 text-3xl font-extrabold">{valor}</p>
    </div>
  );
}
