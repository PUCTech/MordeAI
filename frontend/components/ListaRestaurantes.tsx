"use client";

import { useCallback, useEffect, useState } from "react";
import { Restaurante, TagContagem, Visita } from "@/types/restaurante";
import { ApiError } from "@/services/api";
import {
  desfavoritarRestaurante,
  favoritarRestaurante,
  listarFavoritos,
  listarRestaurantes,
  listarTags,
  listarVisitas,
} from "@/services/restaurantes";
import { useUsuarioLogado } from "@/components/AuthGuard";
import FiltroCulinaria from "@/components/FiltroCulinaria";
import RestauranteCard from "@/components/RestauranteCard";
import RestauranteModal from "@/components/RestauranteModal";
import RestauranteFormModal from "@/components/RestauranteFormModal";
import BuscarPlacesModal from "@/components/BuscarPlacesModal";

const TAMANHO_PAGINA = 20;

function mesclarTagsContagem(
  atuais: TagContagem[],
  itens: Restaurante[]
): TagContagem[] {
  if (atuais.length > 0) return atuais;
  const mapa = new Map<string, number>();
  for (const r of itens) {
    for (const tag of r.tags) {
      mapa.set(tag, (mapa.get(tag) ?? 0) + 1);
    }
  }
  return Array.from(mapa.entries())
    .map(([nome, quantidade]) => ({ nome, quantidade }))
    .sort((a, b) => b.quantidade - a.quantidade || a.nome.localeCompare(b.nome, "pt-BR"));
}

export default function ListaRestaurantes() {
  const usuario = useUsuarioLogado();
  const ehAdmin = Boolean(usuario?.isAdmin);

  const [restaurantes, setRestaurantes] = useState<Restaurante[]>([]);
  const [total, setTotal] = useState(0);
  const [pagina, setPagina] = useState(1);
  const [tagsDisponiveis, setTagsDisponiveis] = useState<TagContagem[]>([]);

  const [busca, setBusca] = useState("");
  const [buscaAplicada, setBuscaAplicada] = useState("");
  const [filtroTag, setFiltroTag] = useState("Todas");
  const [abertoAgora, setAbertoAgora] = useState(false);
  const [soFavoritos, setSoFavoritos] = useState(false);

  const [favoritos, setFavoritos] = useState<number[]>([]);
  const [visitas, setVisitas] = useState<Visita[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [carregandoMais, setCarregandoMais] = useState(false);
  const [erro, setErro] = useState("");

  const [selecionado, setSelecionado] = useState<Restaurante | null>(null);
  const [editando, setEditando] = useState<Restaurante | null>(null);
  const [cadastrando, setCadastrando] = useState(false);
  const [abrindoPlaces, setAbrindoPlaces] = useState(false);

  // Debounce simples da busca textual
  useEffect(() => {
    const timer = setTimeout(() => {
      setBuscaAplicada(busca);
      setPagina(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [busca]);

  const carregarFavoritosEVisitas = useCallback(async () => {
    try {
      const [favs, vis] = await Promise.all([listarFavoritos(), listarVisitas()]);
      setFavoritos(favs.map((f) => f.restauranteId));
      setVisitas(vis);
    } catch (err) {
      if (err instanceof ApiError) {
        setErro(err.message);
      }
    }
  }, []);

  const carregarTags = useCallback(async () => {
    try {
      const tags = await listarTags();
      setTagsDisponiveis(tags);
    } catch {
      // Fallback para tags dos restaurantes carregados caso /restaurantes/tags nao esteja disponivel
    }
  }, []);

  const carregarRestaurantes = useCallback(
    async (paginaAlvo: number, anexar: boolean) => {
      try {
        const resp = await listarRestaurantes({
          nome: buscaAplicada,
          tag: filtroTag,
          abertoAgora,
          pagina: paginaAlvo,
          tamanho: TAMANHO_PAGINA,
        });

        setTotal(resp.total);
        setRestaurantes((prev) => {
          const lista = anexar ? [...prev, ...resp.itens] : resp.itens;
          setTagsDisponiveis((prevTags) => mesclarTagsContagem(prevTags, lista));
          return lista;
        });
        setErro("");
      } catch (err) {
        setErro(
          err instanceof ApiError
            ? err.message
            : "Não foi possível carregar os restaurantes."
        );
      } finally {
        setCarregando(false);
        setCarregandoMais(false);
      }
    },
    [buscaAplicada, filtroTag, abertoAgora]
  );

  useEffect(() => {
    let ativo = true;
    Promise.all([listarFavoritos(), listarVisitas()])
      .then(([favs, vis]) => {
        if (!ativo) return;
        setFavoritos(favs.map((f) => f.restauranteId));
        setVisitas(vis);
      })
      .catch((err) => {
        if (!ativo) return;
        if (err instanceof ApiError) {
          setErro(err.message);
        }
      });

    listarTags()
      .then((tags) => {
        if (ativo) setTagsDisponiveis(tags);
      })
      .catch(() => {
        // Fallback para tags dos restaurantes carregados
      });

    return () => {
      ativo = false;
    };
  }, []);

  useEffect(() => {
    let ativo = true;
    listarRestaurantes({
      nome: buscaAplicada,
      tag: filtroTag,
      abertoAgora,
      pagina: 1,
      tamanho: TAMANHO_PAGINA,
    })
      .then((resp) => {
        if (!ativo) return;
        setTotal(resp.total);
        setRestaurantes(resp.itens);
        setTagsDisponiveis((prevTags) => mesclarTagsContagem(prevTags, resp.itens));
        setErro("");
      })
      .catch((err) => {
        if (!ativo) return;
        setErro(
          err instanceof ApiError
            ? err.message
            : "Não foi possível carregar os restaurantes."
        );
      })
      .finally(() => {
        if (ativo) {
          setCarregando(false);
          setCarregandoMais(false);
        }
      });
    return () => {
      ativo = false;
    };
  }, [buscaAplicada, filtroTag, abertoAgora]);

  async function carregarMais() {
    const proxima = pagina + 1;
    setPagina(proxima);
    setCarregandoMais(true);
    await carregarRestaurantes(proxima, true);
  }

  async function alternarFavorito(restauranteId: number) {
    const jaFavorito = favoritos.includes(restauranteId);
    setErro("");

    // Atualização otimista
    setFavoritos((atual) =>
      jaFavorito ? atual.filter((id) => id !== restauranteId) : [...atual, restauranteId]
    );

    try {
      if (jaFavorito) {
        await desfavoritarRestaurante(restauranteId);
      } else {
        await favoritarRestaurante(restauranteId);
      }
    } catch (err) {
      // Reverte em caso de erro
      setFavoritos((atual) =>
        jaFavorito ? [...atual, restauranteId] : atual.filter((id) => id !== restauranteId)
      );
      setErro(
        err instanceof ApiError ? err.message : "Não foi possível atualizar favorito."
      );
    }
  }

  const visiveis = soFavoritos
    ? restaurantes.filter((r) => favoritos.includes(r.id))
    : restaurantes;

  const comNota = restaurantes.filter(
    (r) => r.notaGoogle !== null && r.notaGoogle !== undefined
  );
  const notaMedia =
    comNota.length > 0
      ? comNota.reduce((soma, r) => soma + Number(r.notaGoogle ?? 0), 0) / comNota.length
      : undefined;

  return (
    <>
      {/* Título + botão de busca */}
      <div className="mb-6 flex flex-col gap-4 sm:mb-8 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-xs font-bold uppercase tracking-widest text-vermelho">
            Seu mapa de sabores
          </p>
          <h1 className="mt-2 text-4xl font-extrabold tracking-tight sm:text-5xl">
            Restaurantes.
          </h1>
          <p className="mt-2 hidden text-lg text-neutral-700 sm:block">
            Explore lugares, registre visitas, avalie e salve seus favoritos.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {ehAdmin && (
            <button
              type="button"
              onClick={() => setCadastrando(true)}
              className="rounded-full border border-borda bg-cartao px-5 py-3 text-sm font-bold hover:border-vermelho sm:py-4 sm:text-base"
            >
              + Cadastrar
            </button>
          )}
          <button
            type="button"
            onClick={() => setAbrindoPlaces(true)}
            aria-label="Buscar restaurante"
            className="fixed bottom-6 right-6 z-40 flex h-14 w-14 items-center justify-center rounded-full bg-vermelho text-3xl font-bold leading-none text-white shadow-lg sm:static sm:h-auto sm:w-auto sm:px-6 sm:py-4 sm:text-base sm:shadow-none"
          >
            <span aria-hidden="true">+</span>
            <span className="hidden sm:ml-2 sm:inline">Buscar restaurante</span>
          </button>
        </div>
      </div>

      {/* Cards de resumo */}
      <div className="mb-6 grid grid-cols-2 gap-3 sm:mb-8 sm:grid-cols-3 sm:gap-4">
        <Resumo
          titulo="Restaurantes"
          valor={String(total)}
          legenda="disponíveis no MordeAI"
        />
        <Resumo
          titulo="Nota média"
          valor={notaMedia !== undefined ? notaMedia.toFixed(1) : "—"}
          legenda="avaliação Google"
          destaque
        />
        <Resumo
          titulo="Minhas visitas"
          valor={String(visitas.length)}
          legenda={`${favoritos.length} ${favoritos.length === 1 ? "favorito" : "favoritos"}`}
          className="col-span-2 sm:col-span-1"
        />
      </div>

      {/* Barra de filtros */}
      <div className="mb-6 flex flex-wrap gap-3 border-b border-borda pb-6">
        <div className="relative w-full sm:w-auto sm:flex-1">
          <svg
            className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-neutral-600"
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
            type="text"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            placeholder="Buscar restaurante por nome..."
            className="w-full rounded-full border border-borda bg-cartao py-3 pl-11 pr-4 text-neutral-900 outline-none placeholder:text-neutral-500 focus:border-vermelho"
          />
        </div>

        <FiltroCulinaria
          tags={tagsDisponiveis}
          valor={filtroTag}
          onChange={(tag) => {
            setFiltroTag(tag);
            setPagina(1);
          }}
        />

        <button
          type="button"
          onClick={() => {
            setAbertoAgora((prev) => !prev);
            setPagina(1);
          }}
          aria-pressed={abertoAgora}
          className={`rounded-full border px-5 py-3 font-semibold ${
            abertoAgora
              ? "border-tinta bg-tinta text-white"
              : "border-borda bg-cartao text-neutral-900"
          }`}
        >
          Aberto agora
        </button>

        <button
          type="button"
          onClick={() => setSoFavoritos((prev) => !prev)}
          aria-pressed={soFavoritos}
          className={`rounded-full border px-5 py-3 font-semibold ${
            soFavoritos
              ? "border-vermelho bg-vermelho text-white"
              : "border-borda bg-cartao text-neutral-900"
          }`}
        >
          {soFavoritos ? "♥" : "♡"} Favoritos
        </button>
      </div>

      {erro && (
        <div
          role="alert"
          className="mb-6 rounded-2xl border border-vermelho bg-cartao px-4 py-3 text-sm font-semibold text-vermelho"
        >
          {erro}
        </div>
      )}

      {/* Lista */}
      {carregando ? (
        <p className="py-12 text-center text-neutral-600">Carregando restaurantes...</p>
      ) : visiveis.length === 0 ? (
        <div className="py-12 text-center">
          <p className="text-neutral-600">Nenhum restaurante encontrado.</p>
          <button
            type="button"
            onClick={() => setAbrindoPlaces(true)}
            className="mt-4 rounded-full bg-vermelho px-6 py-3 text-sm font-bold text-white"
          >
            Buscar restaurante
          </button>
        </div>
      ) : (
        <>
          <div className="grid gap-3 sm:gap-4 md:grid-cols-2">
            {visiveis.map((r) => {
              const visitasRest = visitas.filter((v) => v.restauranteId === r.id);
              return (
                <RestauranteCard
                  key={r.id}
                  restaurante={r}
                  favorito={favoritos.includes(r.id)}
                  qtdVisitas={visitasRest.length}
                  ultimaVisita={visitasRest[0]?.dataVisita}
                  onFavoritar={() => alternarFavorito(r.id)}
                  onAbrir={() => setSelecionado(r)}
                />
              );
            })}
          </div>

          {!soFavoritos && restaurantes.length < total && (
            <div className="mt-8 flex flex-col items-center gap-2">
              <p className="text-sm text-neutral-600">
                Mostrando {restaurantes.length} de {total} restaurantes
              </p>
              <button
                type="button"
                onClick={carregarMais}
                disabled={carregandoMais}
                className="rounded-full border border-borda bg-cartao px-6 py-3 font-bold hover:border-vermelho disabled:opacity-60"
              >
                {carregandoMais ? "Carregando..." : "Carregar mais"}
              </button>
            </div>
          )}
        </>
      )}

      {/* Detalhes + Visitas + Reviews + Horários */}
      {selecionado && (
        <RestauranteModal
          restaurante={selecionado}
          favorito={favoritos.includes(selecionado.id)}
          visitas={visitas}
          onAlternarFavorito={alternarFavorito}
          onVisitasAtualizadas={carregarFavoritosEVisitas}
          onEditarRestaurante={
            ehAdmin
              ? (rest) => {
                  setEditando(rest);
                  setSelecionado(null);
                }
              : undefined
          }
          onRestauranteExcluido={
            ehAdmin
              ? async (id) => {
                  setSelecionado(null);
                  setFavoritos((prev) => prev.filter((f) => f !== id));
                  await Promise.all([
                    carregarRestaurantes(1, false),
                    carregarFavoritosEVisitas(),
                    carregarTags(),
                  ]);
                }
              : undefined
          }
          onFechar={() => setSelecionado(null)}
        />
      )}

      {/* Cadastro / Edição manual (somente admin) */}
      {ehAdmin && (cadastrando || editando) && (
        <RestauranteFormModal
          culinarias={tagsDisponiveis.map((t) => t.nome)}
          inicial={editando ?? undefined}
          onSalvo={async (salvo) => {
            const estavaEditando = editando !== null;
            setCadastrando(false);
            setEditando(null);
            await Promise.all([carregarRestaurantes(1, false), carregarTags()]);
            if (estavaEditando) {
              setSelecionado(salvo);
            }
          }}
          onFechar={() => {
            setCadastrando(false);
            setEditando(null);
          }}
        />
      )}

      {/* Busca / Importação de restaurantes */}
      {abrindoPlaces && (
        <BuscarPlacesModal
          favoritos={favoritos}
          onAlternarFavorito={alternarFavorito}
          onSelecionarRestaurante={(rest) => {
            setAbrindoPlaces(false);
            setSelecionado(rest);
          }}
          onSincronizado={async () => {
            await Promise.all([carregarRestaurantes(1, false), carregarTags()]);
          }}
          onFechar={() => setAbrindoPlaces(false)}
        />
      )}
    </>
  );
}

function Resumo({
  titulo,
  valor,
  legenda,
  destaque = false,
  className = "",
}: {
  titulo: string;
  valor: string;
  legenda: string;
  destaque?: boolean;
  className?: string;
}) {
  return (
    <div
      className={`rounded-3xl border p-4 sm:p-6 ${
        destaque
          ? "border-marrom bg-marrom text-cartao"
          : "border-borda bg-cartao text-tinta"
      } ${className}`}
    >
      <p className="text-xs font-bold uppercase tracking-widest opacity-70">{titulo}</p>
      <p className="mt-3 text-3xl font-extrabold sm:mt-6 sm:text-4xl">{valor}</p>
      <p className="mt-1 text-xs opacity-70 sm:text-sm">{legenda}</p>
    </div>
  );
}
