export type Usuario = {
  id: number;
  login: string;
  nome: string;
  isAdmin?: boolean;
};

export type TagContagem = {
  nome: string;
  quantidade: number;
};

export type Restaurante = {
  id: number;
  nome: string;
  endereco: string;
  telefone?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  notaGoogle?: number | null;
  googlePlacesId: string;
  tags: string[];
};

export type RestaurantePayload = {
  nome: string;
  endereco: string;
  tags: string[];
  telefone?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  notaGoogle?: number | null;
  googlePlacesId?: string | null;
};

export type RestauranteLista = {
  itens: Restaurante[];
  total: number;
};

export type HorarioItem = {
  diaDaSemana: number; // 1 = segunda ... 7 = domingo
  abertura: string; // "HH:mm"
  fechamento: string; // "HH:mm"
};

export type Visita = {
  id: number;
  restauranteId: number;
  dataVisita: string; // "YYYY-MM-DD"
  preco?: number | null;
};

export type Favorito = {
  restauranteId: number;
};

export type Review = {
  id: number;
  restauranteId: number;
  nota: number;
  comentario?: string | null;
};

export type ReviewLista = {
  itens: Review[];
  total: number;
};

export type PlacesSearchResponse = {
  message: string;
  source: string;
  imported_count: number;
  restaurants: Restaurante[];
};

export type ChatMessage = {
  role: "user" | "assistant";
  content: string;
};

export type RecommendedRestaurant = {
  RestauranteID: number;
  Nome: string;
  Endereco?: string | null;
  NotaGoogle?: number | null;
  Tags: string[];
  MotivoRecomendacao?: string | null;
};

export type ChatResponse = {
  reply: string;
  recommended_restaurants: RecommendedRestaurant[];
};

export type PerfilGastronomico = {
  usuario: {
    UsuarioID: number;
    Nome: string;
  };
  favoritos: Array<{
    Nome: string;
    Tags: string[];
  }>;
  reviews_positivas: Array<{
    Restaurante: string;
    Nota: number;
    Comentario?: string | null;
    Tags: string[];
  }>;
  reviews_negativas: Array<{
    Restaurante: string;
    Nota: number;
    Comentario?: string | null;
    Tags: string[];
  }>;
  visitas: Array<{
    Restaurante: string;
    DataVisita: string;
  }>;
};
