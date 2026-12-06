"use client";

import { useEffect, useState } from "react";
import { Restaurante, RestaurantePayload } from "@/types/restaurante";
import { ApiError } from "@/services/api";
import { atualizarRestaurante, criarRestaurante } from "@/services/restaurantes";

type Props = {
  culinarias: string[];
  inicial?: Restaurante;
  onSalvo: (restaurante: Restaurante) => Promise<void> | void;
  onFechar: () => void;
};

const campo =
  "w-full rounded-2xl border border-borda bg-cartao px-4 py-3 text-tinta outline-none placeholder:text-neutral-500 focus:border-vermelho";

export default function RestauranteFormModal({
  culinarias,
  inicial,
  onSalvo,
  onFechar,
}: Props) {
  const editando = inicial !== undefined;

  const [nome, setNome] = useState(inicial?.nome ?? "");
  const [endereco, setEndereco] = useState(inicial?.endereco ?? "");
  const [tagsTexto, setTagsTexto] = useState(inicial?.tags.join(", ") ?? "");
  const [telefone, setTelefone] = useState(inicial?.telefone ?? "");
  const [notaGoogle, setNotaGoogle] = useState(
    inicial?.notaGoogle !== null && inicial?.notaGoogle !== undefined
      ? String(inicial.notaGoogle)
      : ""
  );
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState("");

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

  async function enviar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();

    if (nome.trim() === "") {
      setErro("Informe o nome do restaurante.");
      return;
    }
    if (endereco.trim() === "") {
      setErro("Informe o endereço.");
      return;
    }

    const tags = tagsTexto
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);

    if (tags.length === 0) {
      setErro("Informe pelo menos uma tag ou culinária.");
      return;
    }

    const notaVal = notaGoogle.trim() === "" ? null : Number(notaGoogle);
    if (notaVal !== null && (Number.isNaN(notaVal) || notaVal < 0 || notaVal > 5)) {
      setErro("A nota deve estar entre 0 e 5.");
      return;
    }

    const payload: RestaurantePayload = {
      nome: nome.trim(),
      endereco: endereco.trim(),
      tags,
      telefone: telefone.trim() || null,
      notaGoogle: notaVal,
      latitude: inicial?.latitude ?? null,
      longitude: inicial?.longitude ?? null,
      googlePlacesId: inicial?.googlePlacesId ?? null,
    };

    setErro("");
    setSalvando(true);
    try {
      const salvo = editando
        ? await atualizarRestaurante(inicial.id, payload)
        : await criarRestaurante(payload);
      await onSalvo(salvo);
    } catch (err) {
      setErro(
        err instanceof ApiError
          ? err.message
          : "Não foi possível salvar o restaurante."
      );
    } finally {
      setSalvando(false);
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
        aria-label={editando ? "Editar restaurante" : "Cadastrar restaurante"}
        className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl bg-fundo text-neutral-900"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="relative bg-marrom p-5 pr-16 sm:p-8 sm:pr-20">
          <p className="text-xs font-semibold uppercase tracking-widest text-[#E6D5BE]">
            {editando ? "Editar estabelecimento" : "Novo estabelecimento"}
          </p>
          <h2 className="text-2xl font-bold text-cartao sm:text-3xl">
            {editando ? "Editar restaurante" : "Cadastrar restaurante"}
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

        <form onSubmit={enviar} noValidate className="space-y-5 p-5 sm:p-8">
          <div>
            <label htmlFor="rest-nome" className="mb-2 block text-sm font-bold">
              Nome do restaurante
            </label>
            <input
              id="rest-nome"
              type="text"
              value={nome}
              onChange={(e) => setNome(e.target.value)}
              placeholder="Ex.: Cantina da Nonna"
              autoFocus
              className={campo}
            />
          </div>

          <div>
            <label htmlFor="rest-endereco" className="mb-2 block text-sm font-bold">
              Endereço
            </label>
            <input
              id="rest-endereco"
              type="text"
              value={endereco}
              onChange={(e) => setEndereco(e.target.value)}
              placeholder="Rua, número e bairro"
              className={campo}
            />
          </div>

          <div>
            <label htmlFor="rest-tags" className="mb-2 block text-sm font-bold">
              Culinárias / Tags (separadas por vírgula)
            </label>
            <input
              id="rest-tags"
              type="text"
              list="lista-culinarias"
              value={tagsTexto}
              onChange={(e) => setTagsTexto(e.target.value)}
              placeholder="Ex.: Italiana, Massas"
              className={campo}
            />
            <datalist id="lista-culinarias">
              {culinarias.map((c) => (
                <option key={c} value={c} />
              ))}
            </datalist>
          </div>

          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <label htmlFor="rest-telefone" className="mb-2 block text-sm font-bold">
                Telefone (opcional)
              </label>
              <input
                id="rest-telefone"
                type="text"
                value={telefone}
                onChange={(e) => setTelefone(e.target.value)}
                placeholder="(11) 99999-9999"
                className={campo}
              />
            </div>

            <div>
              <label htmlFor="rest-nota" className="mb-2 block text-sm font-bold">
                Nota de referência (0 a 5, opcional)
              </label>
              <input
                id="rest-nota"
                type="number"
                min="0"
                max="5"
                step="0.1"
                value={notaGoogle}
                onChange={(e) => setNotaGoogle(e.target.value)}
                placeholder="4.5"
                className={campo}
              />
            </div>
          </div>

          {erro && (
            <p role="alert" className="text-sm font-semibold text-vermelho">
              {erro}
            </p>
          )}

          <div className="flex flex-wrap gap-3">
            <button
              type="submit"
              disabled={salvando}
              className="rounded-full bg-vermelho px-6 py-3 font-bold text-white disabled:opacity-60"
            >
              {salvando
                ? "Salvando..."
                : editando
                  ? "Salvar alterações"
                  : "Cadastrar restaurante"}
            </button>
            <button
              type="button"
              onClick={onFechar}
              className="rounded-full border border-borda bg-cartao px-6 py-3 font-bold"
            >
              Cancelar
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
