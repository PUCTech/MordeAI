"use client";

import { useEffect, useRef, useState } from "react";
import {
  ChatMessage,
  RecommendedRestaurant,
  Restaurante,
  Visita,
} from "@/types/restaurante";
import { ApiError } from "@/services/api";
import { enviarMensagem } from "@/services/chat";
import {
  buscarRestaurante,
  desfavoritarRestaurante,
  favoritarRestaurante,
  listarFavoritos,
  listarVisitas,
} from "@/services/restaurantes";
import RestauranteModal from "@/components/RestauranteModal";

type Mensagem = {
  id: number;
  autor: "usuario" | "ia";
  texto: string;
  recomendados?: RecommendedRestaurant[];
};

const sugestoes = [
  "Onde comer hoje?",
  "Me sugira um lugar parecido com meus favoritos",
  "Quero experimentar uma culinária nova",
];

const boasVindas: Mensagem = {
  id: 0,
  autor: "ia",
  texto:
    "Oi! Eu sou o MordeAI. Me conte o que você está com vontade de comer e eu sugiro a próxima mesa com base no seu histórico.",
};

export default function Chat() {
  const [mensagens, setMensagens] = useState<Mensagem[]>([boasVindas]);
  const [entrada, setEntrada] = useState("");
  const [pensando, setPensando] = useState(false);

  const [favoritos, setFavoritos] = useState<number[]>([]);
  const [visitas, setVisitas] = useState<Visita[]>([]);
  const [modalRestaurante, setModalRestaurante] = useState<Restaurante | null>(null);
  const [erroModal, setErroModal] = useState("");

  const proximoId = useRef(1);
  const fim = useRef<HTMLDivElement>(null);

  useEffect(() => {
    Promise.all([listarFavoritos(), listarVisitas()])
      .then(([favs, vis]) => {
        setFavoritos(favs.map((f) => f.restauranteId));
        setVisitas(vis);
      })
      .catch(() => {
        // Silencioso no chat: favoritos/visitas são enriquecimento opcional
      });
  }, []);

  useEffect(() => {
    fim.current?.scrollIntoView({ behavior: "smooth" });
  }, [mensagens, pensando]);

  async function atualizarVisitas() {
    try {
      const vis = await listarVisitas();
      setVisitas(vis);
    } catch {
      // ignore
    }
  }

  async function alternarFavorito(restauranteId: number) {
    const jaFavorito = favoritos.includes(restauranteId);
    setFavoritos((atual) =>
      jaFavorito ? atual.filter((id) => id !== restauranteId) : [...atual, restauranteId]
    );
    try {
      if (jaFavorito) {
        await desfavoritarRestaurante(restauranteId);
      } else {
        await favoritarRestaurante(restauranteId);
      }
    } catch {
      setFavoritos((atual) =>
        jaFavorito ? [...atual, restauranteId] : atual.filter((id) => id !== restauranteId)
      );
    }
  }

  async function abrirRestaurante(restauranteId: number) {
    setErroModal("");
    try {
      const rest = await buscarRestaurante(restauranteId);
      setModalRestaurante(rest);
    } catch (err) {
      setErroModal(
        err instanceof ApiError
          ? err.message
          : "Não foi possível carregar os detalhes do restaurante."
      );
    }
  }

  async function enviar(texto: string) {
    const limpo = texto.trim();
    if (limpo === "" || pensando) return;

    const history: ChatMessage[] = mensagens
      .filter((m) => m.id !== 0)
      .map((m) => ({
        role: m.autor === "usuario" ? "user" : "assistant",
        content: m.texto,
      }));

    const minha: Mensagem = { id: proximoId.current++, autor: "usuario", texto: limpo };
    setMensagens((atual) => [...atual, minha]);
    setEntrada("");
    setPensando(true);

    try {
      const resposta = await enviarMensagem(limpo, history);
      const daIA: Mensagem = {
        id: proximoId.current++,
        autor: "ia",
        texto: resposta.reply,
        recomendados: resposta.recommended_restaurants,
      };
      setMensagens((atual) => [...atual, daIA]);
    } catch (err) {
      const textoErro =
        err instanceof ApiError
          ? `Não consegui responder agora: ${err.message}`
          : "Não consegui responder agora. Tente de novo em instantes.";
      const daIA: Mensagem = {
        id: proximoId.current++,
        autor: "ia",
        texto: textoErro,
      };
      setMensagens((atual) => [...atual, daIA]);
    } finally {
      setPensando(false);
    }
  }

  const soBoasVindas = mensagens.length === 1;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {/* Área das mensagens (rola) */}
      <div role="log" aria-live="polite" className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-3xl space-y-4 px-6 py-8">
          <div className="mb-6">
            <p className="text-xs font-bold uppercase tracking-widest text-vermelho">
              Seu concierge gastronômico
            </p>
            <h1 className="mt-2 text-4xl font-extrabold tracking-tight sm:text-5xl">
              Para onde vamos hoje?
            </h1>
            <p className="mt-2 text-lg text-neutral-700">
              Pergunte e receba ideias baseadas no seu histórico.
            </p>
          </div>

          {erroModal && (
            <p role="alert" className="rounded-2xl border border-vermelho bg-cartao px-4 py-3 text-sm font-semibold text-vermelho">
              {erroModal}
            </p>
          )}

          {mensagens.map((m) => (
            <Balao
              key={m.id}
              mensagem={m}
              favoritos={favoritos}
              onFavoritar={alternarFavorito}
              onAbrirRestaurante={abrirRestaurante}
            />
          ))}

          {soBoasVindas && (
            <div className="flex flex-wrap gap-2 pl-12">
              {sugestoes.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => enviar(s)}
                  className="rounded-full border border-borda bg-cartao px-4 py-2 text-sm font-semibold hover:border-vermelho"
                >
                  {s}
                </button>
              ))}
            </div>
          )}

          {pensando && (
            <div className="flex items-end gap-3">
              <Avatar />
              <p className="animate-pulse rounded-3xl rounded-bl-md border border-borda bg-cartao px-5 py-3 text-neutral-600">
                Pensando…
              </p>
            </div>
          )}

          <div ref={fim} />
        </div>
      </div>

      {/* Campo de mensagem (fixo embaixo) */}
      <div className="border-t border-borda bg-fundo">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            enviar(entrada);
          }}
          className="mx-auto flex max-w-3xl gap-3 px-6 pt-4"
        >
          <input
            type="text"
            value={entrada}
            onChange={(e) => setEntrada(e.target.value)}
            placeholder="Escreva sua mensagem..."
            aria-label="Mensagem para o MordeAI"
            className="flex-1 rounded-full border border-borda bg-cartao px-5 py-3 text-tinta outline-none placeholder:text-neutral-500 focus:border-vermelho"
          />
          <button
            type="submit"
            disabled={pensando || entrada.trim() === ""}
            className="rounded-full bg-vermelho px-6 py-3 font-bold text-white disabled:opacity-50"
          >
            Enviar →
          </button>
        </form>
        <p className="mx-auto max-w-3xl px-6 pb-4 pt-2 text-center text-xs text-neutral-600">
          O MordeAI pode errar. Confira as informações importantes.
        </p>
      </div>

      {modalRestaurante && (
        <RestauranteModal
          restaurante={modalRestaurante}
          favorito={favoritos.includes(modalRestaurante.id)}
          visitas={visitas}
          onAlternarFavorito={alternarFavorito}
          onVisitasAtualizadas={atualizarVisitas}
          onFechar={() => setModalRestaurante(null)}
        />
      )}
    </div>
  );
}

function Avatar() {
  return (
    <div
      aria-hidden="true"
      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-vermelho text-white"
    >
      ✦
    </div>
  );
}

function Balao({
  mensagem,
  favoritos,
  onFavoritar,
  onAbrirRestaurante,
}: {
  mensagem: Mensagem;
  favoritos: number[];
  onFavoritar: (id: number) => void;
  onAbrirRestaurante: (id: number) => void;
}) {
  const meu = mensagem.autor === "usuario";

  return (
    <div className="space-y-3">
      <div className={`flex items-end gap-3 ${meu ? "justify-end" : ""}`}>
        {!meu && <Avatar />}
        <p
          className={`max-w-[80%] whitespace-pre-wrap break-words rounded-3xl px-5 py-3 ${
            meu
              ? "rounded-br-md bg-vermelho text-white"
              : "rounded-bl-md border border-borda bg-cartao"
          }`}
        >
          {mensagem.texto}
        </p>
      </div>

      {!meu && mensagem.recomendados && mensagem.recomendados.length > 0 && (
        <div className="grid gap-3 pl-12 sm:grid-cols-2">
          {mensagem.recomendados.map((rec) => {
            const fav = favoritos.includes(rec.RestauranteID);
            return (
              <div
                key={rec.RestauranteID}
                className="flex flex-col justify-between rounded-2xl border border-borda bg-cartao p-4"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate text-xs font-bold uppercase tracking-widest text-vermelho">
                        {rec.Tags.slice(0, 2).join(" · ") || "Sugestão"}
                      </p>
                      <h3 className="truncate text-lg font-bold">{rec.Nome}</h3>
                    </div>
                    <button
                      type="button"
                      onClick={() => onFavoritar(rec.RestauranteID)}
                      aria-label={fav ? "Remover dos favoritos" : "Favoritar"}
                      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full border text-base text-vermelho ${
                        fav ? "border-vermelho bg-vermelho/10" : "border-borda bg-fundo"
                      }`}
                    >
                      {fav ? "♥" : "♡"}
                    </button>
                  </div>

                  {rec.Endereco && (
                    <p className="mt-1 truncate text-xs text-neutral-700">{rec.Endereco}</p>
                  )}

                  {rec.MotivoRecomendacao && (
                    <p className="mt-2 text-sm text-neutral-800">
                      {rec.MotivoRecomendacao}
                    </p>
                  )}
                </div>

                <div className="mt-3 flex items-center justify-between border-t border-borda pt-3 text-xs">
                  <span className="font-bold">
                    <span className="text-vermelho">★</span>{" "}
                    {rec.NotaGoogle !== null && rec.NotaGoogle !== undefined
                      ? rec.NotaGoogle.toFixed(1)
                      : "—"}
                  </span>
                  <button
                    type="button"
                    onClick={() => onAbrirRestaurante(rec.RestauranteID)}
                    className="rounded-full bg-tinta px-3.5 py-1.5 font-bold text-white"
                  >
                    Ver detalhes →
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
