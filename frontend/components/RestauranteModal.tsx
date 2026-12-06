"use client";

import { useEffect, useState } from "react";
import { HorarioItem, Restaurante, Review, Visita } from "@/types/restaurante";
import { ApiError } from "@/services/api";
import {
  atualizarReview,
  buscarRestaurante,
  criarReview,
  excluirRestaurante,
  listarHorarios,
  listarReviews,
  registrarVisita,
  removerReview,
  removerVisita,
  substituirHorarios,
} from "@/services/restaurantes";
import { formatarDataCurta, formatarMoeda } from "@/utils/formatar";
import { useUsuarioLogado } from "@/components/AuthGuard";

type Props = {
  restaurante: Restaurante;
  favorito: boolean;
  visitas: Visita[];
  onAlternarFavorito: (restauranteId: number) => Promise<void> | void;
  onVisitasAtualizadas: () => Promise<void> | void;
  onEditarRestaurante?: (restaurante: Restaurante) => void;
  onRestauranteExcluido?: (restauranteId: number) => Promise<void> | void;
  onFechar: () => void;
};

type Aba = "visitas" | "reviews" | "horarios";

const DIAS_SEMANA: Record<number, string> = {
  1: "Segunda-feira",
  2: "Terça-feira",
  3: "Quarta-feira",
  4: "Quinta-feira",
  5: "Sexta-feira",
  6: "Sábado",
  7: "Domingo",
};

function hojeISO(): string {
  const d = new Date();
  const mes = String(d.getMonth() + 1).padStart(2, "0");
  const dia = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${mes}-${dia}`;
}

export default function RestauranteModal({
  restaurante: restauranteInicial,
  favorito,
  visitas,
  onAlternarFavorito,
  onVisitasAtualizadas,
  onEditarRestaurante,
  onRestauranteExcluido,
  onFechar,
}: Props) {
  const usuario = useUsuarioLogado();
  const ehAdmin = Boolean(usuario?.isAdmin);

  const [aba, setAba] = useState<Aba>("visitas");
  const [detalhe, setDetalhe] = useState<Restaurante>(restauranteInicial);
  const [erroGeral, setErroGeral] = useState("");
  const [confirmandoExclusao, setConfirmandoExclusao] = useState(false);
  const [excluindo, setExcluindo] = useState(false);

  // Visitas
  const [dataVisita, setDataVisita] = useState(hojeISO);
  const [precoVisita, setPrecoVisita] = useState("");
  const [salvandoVisita, setSalvandoVisita] = useState(false);

  // Reviews
  const [reviews, setReviews] = useState<Review[]>([]);
  const [totalReviews, setTotalReviews] = useState(0);
  const [carregandoReviews, setCarregandoReviews] = useState(true);
  const [nota, setNota] = useState<number>(5);
  const [comentario, setComentario] = useState("");
  const [editandoReviewId, setEditandoReviewId] = useState<number | null>(null);
  const [salvandoReview, setSalvandoReview] = useState(false);

  // Horários
  const [horarios, setHorarios] = useState<HorarioItem[]>([]);
  const [carregandoHorarios, setCarregandoHorarios] = useState(true);
  const [editandoHorarios, setEditandoHorarios] = useState(false);
  const [horariosForm, setHorariosForm] = useState<HorarioItem[]>([]);
  const [salvandoHorarios, setSalvandoHorarios] = useState(false);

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

  useEffect(() => {
    let ativo = true;

    Promise.all([
      buscarRestaurante(restauranteInicial.id),
      listarReviews(restauranteInicial.id, 1, 20),
      listarHorarios(restauranteInicial.id),
    ])
      .then(([det, revs, hors]) => {
        if (!ativo) return;
        setDetalhe(det);
        setReviews(revs.itens);
        setTotalReviews(revs.total);
        setHorarios(hors);
        setErroGeral("");
      })
      .catch((err) => {
        if (!ativo) return;
        if (err instanceof ApiError) {
          setErroGeral(err.message);
        }
      })
      .finally(() => {
        if (ativo) {
          setCarregandoReviews(false);
          setCarregandoHorarios(false);
        }
      });

    return () => {
      ativo = false;
    };
  }, [restauranteInicial.id]);

  const visitasDoRestaurante = visitas.filter(
    (v) => v.restauranteId === detalhe.id
  );
  const minhaReview = reviews[0] ?? null;

  async function handleRegistrarVisita(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!dataVisita) {
      setErroGeral("Informe a data da visita.");
      return;
    }

    const precoNum = precoVisita.trim() === "" ? null : Number(precoVisita);
    if (precoNum !== null && (Number.isNaN(precoNum) || precoNum < 0)) {
      setErroGeral("O valor gasto precisa ser positivo.");
      return;
    }

    setErroGeral("");
    setSalvandoVisita(true);
    try {
      await registrarVisita(detalhe.id, dataVisita, precoNum);
      setPrecoVisita("");
      await onVisitasAtualizadas();
    } catch (err) {
      setErroGeral(err instanceof ApiError ? err.message : "Erro ao registrar visita.");
    } finally {
      setSalvandoVisita(false);
    }
  }

  async function handleExcluirRestaurante() {
    setErroGeral("");
    setExcluindo(true);
    try {
      await excluirRestaurante(detalhe.id);
      if (onRestauranteExcluido) {
        await onRestauranteExcluido(detalhe.id);
      } else {
        onFechar();
      }
    } catch (err) {
      setErroGeral(
        err instanceof ApiError ? err.message : "Erro ao excluir restaurante."
      );
      setConfirmandoExclusao(false);
    } finally {
      setExcluindo(false);
    }
  }

  async function handleRemoverVisita(visitaId: number) {
    setErroGeral("");
    try {
      await removerVisita(visitaId);
      await onVisitasAtualizadas();
    } catch (err) {
      setErroGeral(err instanceof ApiError ? err.message : "Erro ao remover visita.");
    }
  }

  async function handleSalvarReview(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setErroGeral("");
    setSalvandoReview(true);

    try {
      if (editandoReviewId !== null) {
        await atualizarReview(editandoReviewId, { nota, comentario });
        setEditandoReviewId(null);
      } else {
        await criarReview(detalhe.id, { nota, comentario });
      }
      setComentario("");
      setNota(5);
      const revs = await listarReviews(detalhe.id, 1, 20);
      setReviews(revs.itens);
      setTotalReviews(revs.total);
    } catch (err) {
      setErroGeral(err instanceof ApiError ? err.message : "Erro ao salvar avaliação.");
    } finally {
      setSalvandoReview(false);
    }
  }

  function iniciarEdicaoReview(review: Review) {
    setEditandoReviewId(review.id);
    setNota(review.nota);
    setComentario(review.comentario ?? "");
  }

  async function handleExcluirReview(reviewId: number) {
    setErroGeral("");
    try {
      await removerReview(reviewId);
      if (editandoReviewId === reviewId) {
        setEditandoReviewId(null);
        setComentario("");
        setNota(5);
      }
      const revs = await listarReviews(detalhe.id, 1, 20);
      setReviews(revs.itens);
      setTotalReviews(revs.total);
    } catch (err) {
      setErroGeral(err instanceof ApiError ? err.message : "Erro ao excluir avaliação.");
    }
  }

  function abrirEditorHorarios() {
    if (!ehAdmin) return;
    setHorariosForm(
      horarios.length > 0
        ? horarios.map((h) => ({ ...h }))
        : [{ diaDaSemana: 1, abertura: "11:30", fechamento: "22:00" }]
    );
    setEditandoHorarios(true);
  }

  async function handleSalvarHorarios(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    for (const item of horariosForm) {
      if (!item.abertura || !item.fechamento || item.abertura >= item.fechamento) {
        setErroGeral("Em cada horário, a abertura deve ser anterior ao fechamento.");
        return;
      }
    }

    setErroGeral("");
    setSalvandoHorarios(true);
    try {
      const atualizados = await substituirHorarios(detalhe.id, horariosForm);
      setHorarios(atualizados);
      setEditandoHorarios(false);
    } catch (err) {
      setErroGeral(
        err instanceof ApiError ? err.message : "Erro ao salvar horários."
      );
    } finally {
      setSalvandoHorarios(false);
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
        aria-label={detalhe.nome}
        className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl bg-fundo text-neutral-900"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Cabeçalho marrom */}
        <div className="relative flex items-center gap-3 bg-marrom p-5 pr-16 sm:gap-4 sm:p-8 sm:pr-20">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-vermelho text-xl font-bold text-white sm:h-16 sm:w-16 sm:text-2xl">
            {detalhe.nome[0] ?? "R"}
          </div>
          <div className="min-w-0">
            <p className="truncate text-xs font-semibold uppercase tracking-widest text-[#E6D5BE]">
              {detalhe.tags.join(" · ") || "Restaurante"}
            </p>
            <h2 className="text-2xl font-bold text-cartao sm:text-3xl">{detalhe.nome}</h2>
          </div>
          <button
            type="button"
            onClick={onFechar}
            aria-label="Fechar"
            className="absolute right-4 top-4 flex h-10 w-10 items-center justify-center rounded-full bg-white/20 text-white sm:right-6 sm:top-6"
          >
            ✕
          </button>
        </div>

        <div className="space-y-5 p-5 sm:space-y-6 sm:p-8">
          {/* Três caixinhas */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <Caixa titulo="Nota Google">
              <span className="text-2xl font-bold">
                <span className="text-vermelho">★</span>{" "}
                {detalhe.notaGoogle !== null && detalhe.notaGoogle !== undefined
                  ? detalhe.notaGoogle.toFixed(1)
                  : "—"}
              </span>
              <span className="text-sm text-neutral-500"> / 5</span>
            </Caixa>

            <Caixa titulo="Visitas">
              <span className="text-xl font-bold">
                {visitasDoRestaurante.length}{" "}
                <span className="text-sm font-normal text-neutral-600">
                  {visitasDoRestaurante.length === 1 ? "registro" : "registros"}
                </span>
              </span>
            </Caixa>

            <Caixa titulo="Favorito" className="col-span-2 sm:col-span-1">
              <button
                type="button"
                onClick={() => onAlternarFavorito(detalhe.id)}
                className="flex items-center gap-2 font-semibold hover:text-vermelho"
              >
                <span className="text-lg text-vermelho">{favorito ? "♥" : "♡"}</span>
                <span>{favorito ? "Nos favoritos" : "Favoritar"}</span>
              </button>
            </Caixa>
          </div>

          {/* Endereço e Telefone */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Campo titulo="Endereço" valor={detalhe.endereco} />
            <Campo titulo="Telefone" valor={detalhe.telefone || "Não informado"} />
          </div>

          {erroGeral && (
            <p role="alert" className="rounded-2xl border border-vermelho bg-cartao px-4 py-3 text-sm font-semibold text-vermelho">
              {erroGeral}
            </p>
          )}

          {/* Abas internas */}
          <div className="grid grid-cols-3 rounded-full border border-borda bg-cartao p-1">
            <button
              type="button"
              onClick={() => setAba("visitas")}
              className={`rounded-full py-2 text-sm font-bold ${
                aba === "visitas" ? "bg-fundo shadow-sm" : ""
              }`}
            >
              Visitas ({visitasDoRestaurante.length})
            </button>
            <button
              type="button"
              onClick={() => setAba("reviews")}
              className={`rounded-full py-2 text-sm font-bold ${
                aba === "reviews" ? "bg-fundo shadow-sm" : ""
              }`}
            >
              Reviews ({totalReviews})
            </button>
            <button
              type="button"
              onClick={() => setAba("horarios")}
              className={`rounded-full py-2 text-sm font-bold ${
                aba === "horarios" ? "bg-fundo shadow-sm" : ""
              }`}
            >
              Horários
            </button>
          </div>

          {/* Conteúdo: VISITAS */}
          {aba === "visitas" && (
            <div className="space-y-4">
              <form
                onSubmit={handleRegistrarVisita}
                className="flex flex-col gap-3 rounded-2xl border border-borda bg-cartao p-4 sm:flex-row sm:items-end"
              >
                <div className="flex-1">
                  <label htmlFor="data-visita" className="mb-1 block text-xs font-bold uppercase tracking-widest text-neutral-700">
                    Data da visita
                  </label>
                  <input
                    id="data-visita"
                    type="date"
                    value={dataVisita}
                    onChange={(e) => setDataVisita(e.target.value)}
                    className="w-full rounded-xl border border-borda bg-fundo px-3 py-2 outline-none focus:border-vermelho"
                  />
                </div>
                <div className="sm:w-36">
                  <label htmlFor="preco-visita" className="mb-1 block text-xs font-bold uppercase tracking-widest text-neutral-700">
                    Gasto (R$)
                  </label>
                  <input
                    id="preco-visita"
                    type="number"
                    min="0"
                    step="0.01"
                    value={precoVisita}
                    onChange={(e) => setPrecoVisita(e.target.value)}
                    placeholder="Opcional"
                    className="w-full rounded-xl border border-borda bg-fundo px-3 py-2 outline-none focus:border-vermelho"
                  />
                </div>
                <button
                  type="submit"
                  disabled={salvandoVisita}
                  className="rounded-full bg-vermelho px-5 py-2.5 text-sm font-bold text-white disabled:opacity-60"
                >
                  {salvandoVisita ? "Salvando..." : "+ Registrar"}
                </button>
              </form>

              {visitasDoRestaurante.length === 0 ? (
                <p className="py-4 text-center text-sm text-neutral-600">
                  Você ainda não registrou visitas neste restaurante.
                </p>
              ) : (
                <ul className="space-y-2">
                  {visitasDoRestaurante.map((v) => (
                    <li
                      key={v.id}
                      className="flex items-center justify-between gap-2 rounded-2xl border border-borda bg-cartao px-4 py-3"
                    >
                      <div>
                        <span className="font-semibold">
                          Visita em {formatarDataCurta(v.dataVisita)}
                        </span>
                        {v.preco !== null && v.preco !== undefined && (
                          <span className="ml-2 text-sm font-bold text-marrom">
                            · {formatarMoeda(Number(v.preco))}
                          </span>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={() => handleRemoverVisita(v.id)}
                        className="text-sm font-semibold text-vermelho hover:underline"
                      >
                        Remover
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {/* Conteúdo: REVIEWS */}
          {aba === "reviews" && (
            <div className="space-y-4">
              {carregandoReviews ? (
                <p className="text-sm text-neutral-600">Carregando avaliações...</p>
              ) : (
                <>
                  {(!minhaReview || editandoReviewId !== null) && (
                    <form
                      onSubmit={handleSalvarReview}
                      className="space-y-3 rounded-2xl border border-borda bg-cartao p-4"
                    >
                      <p className="text-xs font-bold uppercase tracking-widest text-vermelho">
                        {editandoReviewId !== null ? "Editar sua avaliação" : "Deixar sua avaliação"}
                      </p>

                      <div role="group" aria-label="Nota de 1 a 5" className="flex gap-1">
                        {[1, 2, 3, 4, 5].map((n) => (
                          <button
                            key={n}
                            type="button"
                            onClick={() => setNota(n)}
                            aria-label={`${n} estrelas`}
                            className="text-3xl leading-none text-vermelho"
                          >
                            {n <= nota ? "★" : "☆"}
                          </button>
                        ))}
                      </div>

                      <textarea
                        rows={3}
                        value={comentario}
                        onChange={(e) => setComentario(e.target.value)}
                        placeholder="Como foi a experiência? O que você pediu?"
                        className="w-full rounded-xl border border-borda bg-fundo px-3 py-2 outline-none focus:border-vermelho"
                      />

                      <div className="flex flex-wrap gap-2">
                        <button
                          type="submit"
                          disabled={salvandoReview}
                          className="rounded-full bg-vermelho px-5 py-2 text-sm font-bold text-white disabled:opacity-60"
                        >
                          {salvandoReview
                            ? "Salvando..."
                            : editandoReviewId !== null
                              ? "Salvar alterações"
                              : "Publicar review"}
                        </button>
                        {editandoReviewId !== null && (
                          <button
                            type="button"
                            onClick={() => {
                              setEditandoReviewId(null);
                              setComentario("");
                              setNota(5);
                            }}
                            className="rounded-full border border-borda bg-fundo px-4 py-2 text-sm font-bold"
                          >
                            Cancelar
                          </button>
                        )}
                      </div>
                    </form>
                  )}

                  {reviews.length === 0 ? (
                    <p className="py-4 text-center text-sm text-neutral-600">
                      Você ainda não avaliou este restaurante.
                    </p>
                  ) : (
                    <ul className="space-y-3">
                      {reviews.map((rev) => (
                        <li
                          key={rev.id}
                          className="rounded-2xl border border-borda bg-cartao p-4"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-bold text-vermelho">
                              {"★".repeat(rev.nota)}
                              {"☆".repeat(Math.max(0, 5 - rev.nota))}
                            </span>
                            <div className="flex gap-3 text-sm font-semibold">
                              <button
                                type="button"
                                onClick={() => iniciarEdicaoReview(rev)}
                                className="hover:text-vermelho"
                              >
                                Editar
                              </button>
                              <button
                                type="button"
                                onClick={() => handleExcluirReview(rev.id)}
                                className="text-vermelho hover:underline"
                              >
                                Excluir
                              </button>
                            </div>
                          </div>
                          <p className="mt-2 whitespace-pre-wrap text-sm text-neutral-800">
                            {rev.comentario || "Sem comentário."}
                          </p>
                        </li>
                      ))}
                    </ul>
                  )}
                </>
              )}
            </div>
          )}

          {/* Conteúdo: HORÁRIOS */}
          {aba === "horarios" && (
            <div className="space-y-4">
              {carregandoHorarios ? (
                <p className="text-sm text-neutral-600">Carregando horários...</p>
              ) : editandoHorarios ? (
                <form onSubmit={handleSalvarHorarios} className="space-y-3">
                  {horariosForm.map((item, idx) => (
                    <div
                      key={idx}
                      className="grid grid-cols-1 gap-2 rounded-2xl border border-borda bg-cartao p-3 sm:grid-cols-[1.5fr_1fr_1fr_auto] sm:items-center"
                    >
                      <select
                        aria-label="Dia da semana"
                        value={item.diaDaSemana}
                        onChange={(e) => {
                          const dia = Number(e.target.value);
                          setHorariosForm((prev) =>
                            prev.map((h, i) => (i === idx ? { ...h, diaDaSemana: dia } : h))
                          );
                        }}
                        className="rounded-xl border border-borda bg-fundo px-3 py-2 text-sm font-semibold"
                      >
                        {Object.entries(DIAS_SEMANA).map(([num, label]) => (
                          <option key={num} value={num}>
                            {label}
                          </option>
                        ))}
                      </select>

                      <input
                        type="time"
                        aria-label="Abertura"
                        value={item.abertura}
                        onChange={(e) => {
                          const val = e.target.value;
                          setHorariosForm((prev) =>
                            prev.map((h, i) => (i === idx ? { ...h, abertura: val } : h))
                          );
                        }}
                        className="rounded-xl border border-borda bg-fundo px-3 py-2 text-sm"
                      />

                      <input
                        type="time"
                        aria-label="Fechamento"
                        value={item.fechamento}
                        onChange={(e) => {
                          const val = e.target.value;
                          setHorariosForm((prev) =>
                            prev.map((h, i) => (i === idx ? { ...h, fechamento: val } : h))
                          );
                        }}
                        className="rounded-xl border border-borda bg-fundo px-3 py-2 text-sm"
                      />

                      <button
                        type="button"
                        onClick={() =>
                          setHorariosForm((prev) => prev.filter((_, i) => i !== idx))
                        }
                        className="px-2 py-1 text-sm font-semibold text-vermelho hover:underline"
                      >
                        Remover
                      </button>
                    </div>
                  ))}

                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        setHorariosForm((prev) => [
                          ...prev,
                          { diaDaSemana: 1, abertura: "11:30", fechamento: "22:00" },
                        ])
                      }
                      className="rounded-full border border-borda bg-cartao px-4 py-2 text-sm font-bold"
                    >
                      + Adicionar horário
                    </button>
                    <button
                      type="submit"
                      disabled={salvandoHorarios}
                      className="rounded-full bg-vermelho px-5 py-2 text-sm font-bold text-white disabled:opacity-60"
                    >
                      {salvandoHorarios ? "Salvando..." : "Salvar horários"}
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditandoHorarios(false)}
                      className="rounded-full border border-borda px-4 py-2 text-sm font-bold"
                    >
                      Cancelar
                    </button>
                  </div>
                </form>
              ) : (
                <>
                  {horarios.length === 0 ? (
                    <p className="py-4 text-center text-sm text-neutral-600">
                      Nenhum horário de funcionamento cadastrado.
                    </p>
                  ) : (
                    <ul className="space-y-2">
                      {horarios.map((h, idx) => (
                        <li
                          key={`${h.diaDaSemana}-${h.abertura}-${idx}`}
                          className="flex items-center justify-between rounded-2xl border border-borda bg-cartao px-4 py-3 text-sm"
                        >
                          <span className="font-bold">
                            {DIAS_SEMANA[h.diaDaSemana] ?? `Dia ${h.diaDaSemana}`}
                          </span>
                          <span>
                            {h.abertura} – {h.fechamento}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}

                  {ehAdmin && (
                    <button
                      type="button"
                      onClick={abrirEditorHorarios}
                      className="rounded-full border border-borda bg-cartao px-5 py-2.5 text-sm font-bold hover:border-vermelho"
                    >
                      Editar horários
                    </button>
                  )}
                </>
              )}
            </div>
          )}

          {ehAdmin && confirmandoExclusao ? (
            <div role="alert" className="rounded-2xl border border-vermelho bg-cartao p-4">
              <p className="font-bold">Excluir {detalhe.nome}?</p>
              <p className="mt-1 text-sm text-neutral-700">
                Essa ação removerá o restaurante e não pode ser desfeita.
              </p>
              <div className="mt-3 flex flex-wrap gap-3">
                <button
                  type="button"
                  disabled={excluindo}
                  onClick={handleExcluirRestaurante}
                  className="rounded-full bg-vermelho px-5 py-2 text-sm font-bold text-white disabled:opacity-60"
                >
                  {excluindo ? "Excluindo..." : "Sim, excluir"}
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmandoExclusao(false)}
                  className="rounded-full border border-borda px-5 py-2 text-sm font-bold"
                >
                  Cancelar
                </button>
              </div>
            </div>
          ) : (
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <button
                type="button"
                onClick={onFechar}
                className="rounded-full bg-tinta px-6 py-3 font-semibold text-white"
              >
                Voltar aos restaurantes
              </button>
              {ehAdmin && onEditarRestaurante && (
                <button
                  type="button"
                  onClick={() => onEditarRestaurante(detalhe)}
                  className="rounded-full border border-borda bg-cartao px-5 py-3 font-semibold hover:border-vermelho"
                >
                  Editar
                </button>
              )}
              {ehAdmin && onRestauranteExcluido && (
                <button
                  type="button"
                  onClick={() => setConfirmandoExclusao(true)}
                  className="px-3 py-3 font-semibold text-vermelho hover:underline"
                >
                  Excluir
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function Caixa({
  titulo,
  children,
  className = "",
}: {
  titulo: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`rounded-2xl border border-borda bg-cartao p-3 sm:p-4 ${className}`}>
      <p className="mb-1 text-xs font-bold uppercase tracking-widest text-neutral-600">
        {titulo}
      </p>
      {children}
    </div>
  );
}

function Campo({ titulo, valor }: { titulo: string; valor: string }) {
  return (
    <div>
      <p className="mb-1 text-xs font-bold uppercase tracking-widest text-vermelho">
        {titulo}
      </p>
      <p className="text-base font-bold sm:text-lg">{valor}</p>
    </div>
  );
}
