"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { TagContagem } from "@/types/restaurante";

type Props = {
  tags: TagContagem[];
  valor: string;
  onChange: (tag: string) => void;
};

// Tags tecnicas genericas que nao representam uma culinaria para o destaque principal
const TAGS_RUIDO = new Set([
  "meal takeaway",
  "meal delivery",
  "point of interest",
  "establishment",
  "food",
  "restaurant",
  "store",
  "delivery",
  "takeout",
  "wholesaler",
]);

// Culinarias principais priorizadas na exibicao inicial
const CULINARIAS_PRINCIPAIS = [
  "pizzaria",
  "pizza",
  "italiana",
  "japonesa",
  "sushi",
  "hamburgueria",
  "hambúrguer",
  "brasileira",
  "churrascaria",
  "cafeteria",
  "café",
  "padaria",
  "doceria",
  "mexicana",
  "chinesa",
  "árabe",
  "saudável",
  "vegetariana",
  "bar",
  "frutos do mar",
  "lanchonete",
];

function normalizarTexto(texto: string): string {
  return texto
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}

export default function FiltroCulinaria({ tags, valor, onChange }: Props) {
  const [aberto, setAberto] = useState(false);
  const [busca, setBusca] = useState("");
  const [mostrarTodas, setMostrarTodas] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!aberto) return;

    const aoClicarFora = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setAberto(false);
      }
    };
    const aoApertar = (e: KeyboardEvent) => {
      if (e.key === "Escape") setAberto(false);
    };

    document.addEventListener("mousedown", aoClicarFora);
    document.addEventListener("keydown", aoApertar);
    inputRef.current?.focus();

    return () => {
      document.removeEventListener("mousedown", aoClicarFora);
      document.removeEventListener("keydown", aoApertar);
    };
  }, [aberto]);

  const tagsUteis = useMemo(
    () => tags.filter((t) => !TAGS_RUIDO.has(t.nome.toLowerCase())),
    [tags]
  );

  const principais = useMemo(() => {
    const escolhidas: TagContagem[] = [];
    const vistas = new Set<string>();

    // Primeiro prioriza tags presentes no catalogo que casam com culinarias populares
    for (const chave of CULINARIAS_PRINCIPAIS) {
      const chaveNorm = normalizarTexto(chave);
      const match = tagsUteis.find((t) => {
        const nomeNorm = normalizarTexto(t.nome);
        return (
          !vistas.has(t.nome.toLowerCase()) &&
          (nomeNorm === chaveNorm || nomeNorm.includes(chaveNorm))
        );
      });
      if (match) {
        vistas.add(match.nome.toLowerCase());
        escolhidas.push(match);
        if (escolhidas.length >= 8) break;
      }
    }

    // Completa ate 8 itens com as mais frequentes do catalogo
    if (escolhidas.length < 8) {
      for (const item of tagsUteis) {
        if (!vistas.has(item.nome.toLowerCase())) {
          vistas.add(item.nome.toLowerCase());
          escolhidas.push(item);
          if (escolhidas.length >= 8) break;
        }
      }
    }

    return escolhidas;
  }, [tagsUteis]);

  const resultadosBusca = useMemo(() => {
    const termo = normalizarTexto(busca);
    if (!termo) return [];
    return tags.filter((t) => normalizarTexto(t.nome).includes(termo));
  }, [busca, tags]);

  const temFiltro = valor !== "Todas";

  function selecionar(tag: string) {
    onChange(tag);
    setAberto(false);
    setBusca("");
    setMostrarTodas(false);
  }

  return (
    <div ref={containerRef} className="relative min-w-0 flex-1 sm:flex-none">
      <div className="flex items-center">
        <button
          type="button"
          onClick={() => setAberto((prev) => !prev)}
          aria-expanded={aberto}
          aria-haspopup="dialog"
          aria-label="Filtrar por culinária"
          className={`flex w-full items-center justify-between gap-2 rounded-full border px-4 py-3 font-semibold transition sm:w-auto sm:min-w-[190px] ${
            temFiltro
              ? "border-vermelho bg-vermelho text-white"
              : "border-borda bg-cartao text-neutral-900 hover:border-vermelho"
          }`}
        >
          <span className="truncate">
            {temFiltro ? valor : "Culinárias"}
          </span>
          <svg
            className={`h-4 w-4 shrink-0 transition-transform ${aberto ? "rotate-180" : ""}`}
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M6 9l6 6 6-6" />
          </svg>
        </button>

        {temFiltro && (
          <button
            type="button"
            onClick={() => selecionar("Todas")}
            aria-label="Limpar filtro de culinária"
            className="ml-1.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-borda bg-cartao text-sm font-bold text-neutral-700 hover:border-vermelho hover:text-vermelho"
          >
            ✕
          </button>
        )}
      </div>

      {aberto && (
        <div
          role="dialog"
          aria-label="Selecionar culinária"
          className="absolute left-0 right-0 z-30 mt-2 w-full min-w-[280px] rounded-3xl border border-borda bg-fundo p-4 shadow-xl sm:right-auto sm:w-80"
        >
          {/* Campo de busca */}
          <div className="relative">
            <svg
              className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-neutral-500"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              aria-hidden="true"
            >
              <circle cx="11" cy="11" r="7" />
              <path d="M21 21l-4.3-4.3" />
            </svg>
            <input
              ref={inputRef}
              type="text"
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
              placeholder="Buscar culinária..."
              aria-label="Buscar culinária"
              className="w-full rounded-2xl border border-borda bg-cartao py-2.5 pl-10 pr-8 text-sm text-neutral-900 outline-none placeholder:text-neutral-500 focus:border-vermelho"
            />
            {busca && (
              <button
                type="button"
                onClick={() => setBusca("")}
                aria-label="Limpar busca de culinária"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-xs font-bold text-neutral-500 hover:text-neutral-900"
              >
                ✕
              </button>
            )}
          </div>

          <div className="mt-3 max-h-72 space-y-3 overflow-y-auto pr-1">
            {busca.trim() ? (
              resultadosBusca.length === 0 ? (
                <p className="py-4 text-center text-sm text-neutral-600">
                  Nenhuma culinária encontrada para &ldquo;{busca.trim()}&rdquo;.
                </p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {resultadosBusca.map((item) => {
                    const ativo = valor.toLowerCase() === item.nome.toLowerCase();
                    return (
                      <button
                        key={item.nome}
                        type="button"
                        onClick={() => selecionar(item.nome)}
                        className={`rounded-full border px-3.5 py-1.5 text-xs font-bold transition ${
                          ativo
                            ? "border-vermelho bg-vermelho text-white"
                            : "border-borda bg-cartao text-neutral-900 hover:border-vermelho"
                        }`}
                      >
                        {item.nome}
                        {item.quantidade > 0 && (
                          <span className="ml-1.5 opacity-70">{item.quantidade}</span>
                        )}
                      </button>
                    );
                  })}
                </div>
              )
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => selecionar("Todas")}
                  className={`w-full rounded-2xl border px-3.5 py-2 text-left text-sm font-bold transition ${
                    !temFiltro
                      ? "border-tinta bg-tinta text-white"
                      : "border-borda bg-cartao text-neutral-900 hover:border-vermelho"
                  }`}
                >
                  Todas as culinárias
                </button>

                {principais.length > 0 && (
                  <div>
                    <p className="mb-2 text-[11px] font-bold uppercase tracking-widest text-neutral-600">
                      Principais
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {principais.map((item) => {
                        const ativo = valor.toLowerCase() === item.nome.toLowerCase();
                        return (
                          <button
                            key={item.nome}
                            type="button"
                            onClick={() => selecionar(item.nome)}
                            className={`rounded-full border px-3 py-1.5 text-xs font-bold transition ${
                              ativo
                                ? "border-vermelho bg-vermelho text-white"
                                : "border-borda bg-cartao text-neutral-900 hover:border-vermelho"
                            }`}
                          >
                            {item.nome}
                            {item.quantidade > 0 && (
                              <span className="ml-1.5 opacity-70">{item.quantidade}</span>
                            )}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}

                {tagsUteis.length > principais.length && (
                  <div className="border-t border-borda pt-2">
                    <button
                      type="button"
                      onClick={() => setMostrarTodas((prev) => !prev)}
                      className="text-xs font-bold text-vermelho hover:underline"
                    >
                      {mostrarTodas
                        ? "Mostrar menos"
                        : `Ver todas (${tagsUteis.length})`}
                    </button>

                    {mostrarTodas && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {tagsUteis.map((item) => {
                          const ativo = valor.toLowerCase() === item.nome.toLowerCase();
                          return (
                            <button
                              key={item.nome}
                              type="button"
                              onClick={() => selecionar(item.nome)}
                              className={`rounded-full border px-3 py-1.5 text-xs font-bold transition ${
                                ativo
                                  ? "border-vermelho bg-vermelho text-white"
                                  : "border-borda bg-cartao text-neutral-900 hover:border-vermelho"
                              }`}
                            >
                              {item.nome}
                              {item.quantidade > 0 && (
                                <span className="ml-1.5 opacity-70">{item.quantidade}</span>
                              )}
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
