import { Restaurante } from "@/types/restaurante";
import { formatarDataCurta } from "@/utils/formatar";

type Props = {
  restaurante: Restaurante;
  favorito: boolean;
  qtdVisitas?: number;
  ultimaVisita?: string;
  onFavoritar: () => void;
  onAbrir: () => void;
};

export default function RestauranteCard({
  restaurante,
  favorito,
  qtdVisitas = 0,
  ultimaVisita,
  onFavoritar,
  onAbrir,
}: Props) {
  const tagPrincipal = restaurante.tags[0] ?? "Restaurante";

  return (
    <div
      onClick={onAbrir}
      className="cursor-pointer rounded-3xl border border-borda bg-cartao p-4 text-neutral-900 transition hover:shadow-md sm:p-6"
    >
      {/* PARTE DE CIMA */}
      <div className="flex items-start gap-4">
        {/* Quadradinho com a inicial */}
        <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-vermelho text-xl font-bold text-white">
          {restaurante.nome[0] ?? "R"}
        </div>

        {/* Culinária, nome e endereço */}
        <div className="min-w-0 flex-1">
          <p className="truncate text-xs font-bold uppercase tracking-widest text-vermelho">
            {tagPrincipal}
          </p>
          <h2 className="truncate text-xl font-bold">{restaurante.nome}</h2>
          <p className="truncate text-sm text-neutral-700">{restaurante.endereco}</p>
        </div>

        {/* Coração */}
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onFavoritar();
          }}
          aria-label={favorito ? "Remover dos favoritos" : "Adicionar aos favoritos"}
          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full border text-lg text-vermelho ${
            favorito ? "border-vermelho bg-vermelho/10" : "border-borda"
          }`}
        >
          {favorito ? "♥" : "♡"}
        </button>
      </div>

      <hr className="my-4 border-borda" />

      {/* RODAPÉ */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <span className="font-bold">
          <span className="text-vermelho">★</span>{" "}
          {restaurante.notaGoogle !== null && restaurante.notaGoogle !== undefined
            ? restaurante.notaGoogle.toFixed(1)
            : "—"}
        </span>
        <span className="text-neutral-700">
          {qtdVisitas > 0
            ? `${qtdVisitas} ${qtdVisitas === 1 ? "visita" : "visitas"} · ${formatarDataCurta(ultimaVisita)}`
            : "Sem visitas ainda"}
        </span>
        {restaurante.tags.length > 1 && (
          <span className="rounded-full border border-borda bg-fundo px-2.5 py-0.5 text-xs font-semibold text-neutral-700">
            +{restaurante.tags.length - 1}
          </span>
        )}
      </div>
    </div>
  );
}
