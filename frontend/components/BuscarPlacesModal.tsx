"use client";

import { useEffect, useState } from "react";
import { Restaurante } from "@/types/restaurante";
import { ApiError } from "@/services/api";
import { buscarESincronizarPlaces } from "@/services/restaurantes";

type Props = {
  favoritos: number[];
  onAlternarFavorito: (restauranteId: number) => Promise<void> | void;
  onSelecionarRestaurante: (restaurante: Restaurante) => void;
  onSincronizado: () => Promise<void> | void;
  onFechar: () => void;
};

export default function BuscarPlacesModal({
  favoritos,
  onAlternarFavorito,
  onSelecionarRestaurante,
  onSincronizado,
  onFechar,
}: Props) {
  const [query, setQuery] = useState("");
  const [maxResults, setMaxResults] = useState(10);
  const [buscando, setBuscando] = useState(false);
  const [erro, setErro] = useState("");
  const [mensagem, setMensagem] = useState("");
  const [resultados, setResultados] = useState<Restaurante[]>([]);

  useEffect(() => {
    const aoApertar = (e: KeyboardEvent) => {
      if (e.key === "Escape") onFechar();
    };
    document.addEventListener("keydown", aoApertar);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", aoApertar);
      document.body.style.overflow = "";
    };
  }, [onFechar]);

  async function buscar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const termo = query.trim();
    if (!termo) {
      setErro("Digite o nome, culinária ou bairro do restaurante.");
      return;
    }

    setErro("");
    setMensagem("");
    setBuscando(true);

    try {
      const resp = await buscarESincronizarPlaces(termo, maxResults);
      setResultados(resp.restaurants);
      setMensagem(resp.message);
      await onSincronizado();
    } catch (err) {
      if (err instanceof ApiError) {
        setErro(err.message);
      } else {
        setErro("Erro ao buscar restaurantes no Google Places.");
      }
    } finally {
      setBuscando(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={onFechar}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Buscar e importar restaurantes"
        className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl bg-fundo text-neutral-900"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="relative bg-marrom p-5 pr-16 sm:p-8 sm:pr-20">
          <p className="text-xs font-semibold uppercase tracking-widest text-[#E6D5BE]">
            Google Places
          </p>
          <h2 className="text-2xl font-bold text-cartao sm:text-3xl">
            Buscar e importar restaurantes
          </h2>
          <button
            type="button"
            onClick={onFechar}
            aria-label="Fechar"
            className="absolute right-4 top-4 flex h-10 w-10 items-center justify-center rounded-full bg-white/20 text-white sm:right-6 sm:top-6"
          >
            ✕
          </button>
        </div>

        <div className="space-y-5 p-5 sm:p-8">
          <form onSubmit={buscar} className="space-y-3">
            <label htmlFor="places-query" className="block text-sm font-bold">
              O que você procura?
            </label>
            <div className="flex flex-col gap-3 sm:flex-row">
              <input
                id="places-query"
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Ex.: Cantina italiana em Pinheiros"
                autoFocus
                className="flex-1 rounded-2xl border border-borda bg-cartao px-4 py-3 text-tinta outline-none placeholder:text-neutral-500 focus:border-vermelho"
              />
              <select
                aria-label="Quantidade máxima"
                value={maxResults}
                onChange={(e) => setMaxResults(Number(e.target.value))}
                className="rounded-2xl border border-borda bg-cartao px-4 py-3 font-semibold outline-none focus:border-vermelho"
              >
                <option value={5}>Até 5</option>
                <option value={10}>Até 10</option>
                <option value={20}>Até 20</option>
              </select>
            </div>

            {erro && (
              <p role="alert" className="text-sm font-semibold text-vermelho">
                {erro}
              </p>
            )}

            <div className="flex flex-wrap gap-3 pt-1">
              <button
                type="submit"
                disabled={buscando}
                className="rounded-full bg-vermelho px-6 py-3 font-bold text-white disabled:opacity-60"
              >
                {buscando ? "Buscando e sincronizando..." : "Buscar restaurantes"}
              </button>
              <button
                type="button"
                onClick={onFechar}
                className="rounded-full border border-borda bg-cartao px-6 py-3 font-bold"
              >
                Fechar
              </button>
            </div>
          </form>

          {mensagem && (
            <div className="rounded-2xl border border-borda bg-cartao px-4 py-3 text-sm font-semibold">
              {mensagem}
            </div>
          )}

          {resultados.length > 0 && (
            <ul className="space-y-3">
              {resultados.map((r) => {
                const ehFav = favoritos.includes(r.id);
                return (
                  <li
                    key={r.id}
                    className="flex flex-col justify-between gap-3 rounded-2xl border border-borda bg-cartao p-4 sm:flex-row sm:items-center"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-bold uppercase tracking-widest text-vermelho">
                        {r.tags.slice(0, 3).join(" · ") || "Restaurante"}
                      </p>
                      <p className="truncate text-lg font-bold">{r.nome}</p>
                      <p className="truncate text-sm text-neutral-700">{r.endereco}</p>
                      {r.notaGoogle !== null && r.notaGoogle !== undefined && (
                        <p className="mt-1 text-xs font-bold">
                          <span className="text-vermelho">★</span> {r.notaGoogle.toFixed(1)} no Google
                        </p>
                      )}
                    </div>

                    <div className="flex shrink-0 items-center gap-2">
                      <button
                        type="button"
                        onClick={() => onAlternarFavorito(r.id)}
                        aria-label={ehFav ? "Remover dos favoritos" : "Favoritar"}
                        className={`flex h-10 w-10 items-center justify-center rounded-full border text-lg text-vermelho ${
                          ehFav ? "border-vermelho bg-vermelho/10" : "border-borda bg-fundo"
                        }`}
                      >
                        {ehFav ? "♥" : "♡"}
                      </button>
                      <button
                        type="button"
                        onClick={() => onSelecionarRestaurante(r)}
                        className="rounded-full bg-tinta px-4 py-2 text-sm font-bold text-white"
                      >
                        Abrir
                      </button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
