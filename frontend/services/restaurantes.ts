import {
  Favorito,
  HorarioItem,
  PlacesSearchResponse,
  Restaurante,
  RestauranteLista,
  RestaurantePayload,
  Review,
  ReviewLista,
  TagContagem,
  Visita,
} from "@/types/restaurante";
import { apiFetch } from "@/services/api";

export type FiltrosRestaurante = {
  nome?: string;
  tag?: string;
  abertoAgora?: boolean;
  pagina?: number;
  tamanho?: number;
};

export async function listarRestaurantes(
  filtros: FiltrosRestaurante = {}
): Promise<RestauranteLista> {
  const params = new URLSearchParams();
  if (filtros.nome && filtros.nome.trim() !== "") {
    params.set("nome", filtros.nome.trim());
  }
  if (filtros.tag && filtros.tag !== "Todas") {
    params.set("tag", filtros.tag);
  }
  if (filtros.abertoAgora) {
    params.set("abertoAgora", "true");
  }
  params.set("pagina", String(filtros.pagina ?? 1));
  params.set("tamanho", String(filtros.tamanho ?? 20));

  const query = params.toString();
  return apiFetch<RestauranteLista>(`/restaurantes${query ? `?${query}` : ""}`);
}

export async function listarTags(): Promise<TagContagem[]> {
  return apiFetch<TagContagem[]>("/restaurantes/tags");
}

export async function buscarRestaurante(id: number): Promise<Restaurante> {
  return apiFetch<Restaurante>(`/restaurantes/${id}`);
}

export async function criarRestaurante(
  dados: RestaurantePayload
): Promise<Restaurante> {
  return apiFetch<Restaurante>("/restaurantes", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export async function atualizarRestaurante(
  id: number,
  dados: RestaurantePayload
): Promise<Restaurante> {
  return apiFetch<Restaurante>(`/restaurantes/${id}`, {
    method: "PUT",
    body: JSON.stringify(dados),
  });
}

export async function excluirRestaurante(id: number): Promise<void> {
  return apiFetch<void>(`/restaurantes/${id}`, {
    method: "DELETE",
  });
}

export async function listarHorarios(restauranteId: number): Promise<HorarioItem[]> {
  return apiFetch<HorarioItem[]>(`/restaurantes/${restauranteId}/horarios`);
}

export async function substituirHorarios(
  restauranteId: number,
  itens: HorarioItem[]
): Promise<HorarioItem[]> {
  return apiFetch<HorarioItem[]>(`/restaurantes/${restauranteId}/horarios`, {
    method: "PUT",
    body: JSON.stringify(itens),
  });
}

export async function listarFavoritos(): Promise<Favorito[]> {
  return apiFetch<Favorito[]>("/favoritos");
}

export async function favoritarRestaurante(restauranteId: number): Promise<Favorito> {
  return apiFetch<Favorito>(`/favoritos/${restauranteId}`, {
    method: "PUT",
  });
}

export async function desfavoritarRestaurante(restauranteId: number): Promise<void> {
  return apiFetch<void>(`/favoritos/${restauranteId}`, {
    method: "DELETE",
  });
}

export async function listarVisitas(): Promise<Visita[]> {
  return apiFetch<Visita[]>("/visitas");
}

export async function registrarVisita(
  restauranteId: number,
  dataVisita: string,
  preco?: number | null
): Promise<Visita> {
  const payload: {
    restauranteId: number;
    dataVisita: string;
    preco?: number;
  } = { restauranteId, dataVisita };
  if (preco !== undefined && preco !== null && !Number.isNaN(preco)) {
    payload.preco = preco;
  }
  return apiFetch<Visita>("/visitas", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function removerVisita(visitaId: number): Promise<void> {
  return apiFetch<void>(`/visitas/${visitaId}`, {
    method: "DELETE",
  });
}

export async function listarReviews(
  restauranteId: number,
  pagina = 1,
  tamanho = 20
): Promise<ReviewLista> {
  const params = new URLSearchParams({
    pagina: String(pagina),
    tamanho: String(tamanho),
  });
  return apiFetch<ReviewLista>(
    `/restaurantes/${restauranteId}/reviews?${params.toString()}`
  );
}

export async function criarReview(
  restauranteId: number,
  dados: { nota: number; comentario?: string }
): Promise<Review> {
  return apiFetch<Review>(`/restaurantes/${restauranteId}/reviews`, {
    method: "POST",
    body: JSON.stringify({
      nota: dados.nota,
      comentario: dados.comentario?.trim() || null,
    }),
  });
}

export async function atualizarReview(
  reviewId: number,
  dados: { nota: number; comentario?: string }
): Promise<Review> {
  return apiFetch<Review>(`/reviews/${reviewId}`, {
    method: "PUT",
    body: JSON.stringify({
      nota: dados.nota,
      comentario: dados.comentario?.trim() || null,
    }),
  });
}

export async function removerReview(reviewId: number): Promise<void> {
  return apiFetch<void>(`/reviews/${reviewId}`, {
    method: "DELETE",
  });
}

export async function buscarESincronizarPlaces(
  query: string,
  maxResults = 10
): Promise<PlacesSearchResponse> {
  return apiFetch<PlacesSearchResponse>("/places/search-and-sync", {
    method: "POST",
    body: JSON.stringify({ query, max_results: maxResults }),
  });
}
