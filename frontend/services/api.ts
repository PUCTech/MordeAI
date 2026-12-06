const TOKEN_KEY = "mordeai_token";

export const API_URL = (
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
).replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  codigo?: string;
  detalhes: string[];

  constructor(
    status: number,
    message: string,
    codigo?: string,
    detalhes: string[] = []
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.codigo = codigo;
    this.detalhes = detalhes;
  }
}

export function obterToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function salvarToken(token: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(TOKEN_KEY, token);
  } catch {
    // ignore storage errors
  }
}

export function removerToken(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(TOKEN_KEY);
  } catch {
    // ignore storage errors
  }
}

type ApiFetchOptions = RequestInit & {
  auth?: boolean;
};

export async function apiFetch<T>(
  path: string,
  options: ApiFetchOptions = {}
): Promise<T> {
  const { auth = true, headers, body, ...rest } = options;
  const reqHeaders = new Headers(headers);

  if (body !== undefined && !reqHeaders.has("Content-Type")) {
    reqHeaders.set("Content-Type", "application/json");
  }

  if (auth) {
    const token = obterToken();
    if (!token) {
      throw new ApiError(401, "Sessão expirada ou não autenticada.", "NAO_AUTENTICADO");
    }
    reqHeaders.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...rest,
      headers: reqHeaders,
      body,
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      0,
      "Não foi possível conectar ao servidor. Verifique se o backend está online."
    );
  }

  if (!response.ok) {
    let mensagem = "Ocorreu um erro inesperado.";
    let codigo: string | undefined;
    let detalhes: string[] = [];

    try {
      const data = await response.json();
      if (typeof data?.mensagem === "string") {
        mensagem = data.mensagem;
      } else if (typeof data?.detail === "string") {
        mensagem = data.detail;
      }
      if (typeof data?.codigo === "string") {
        codigo = data.codigo;
      }
      if (Array.isArray(data?.detalhes)) {
        detalhes = data.detalhes.map(String);
      }
    } catch {
      mensagem = response.statusText || mensagem;
    }

    if (response.status === 401 && auth) {
      removerToken();
      if (typeof window !== "undefined" && window.location.pathname !== "/entrar") {
        window.location.replace("/entrar");
      }
    }

    throw new ApiError(response.status, mensagem, codigo, detalhes);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const text = await response.text();
  if (!text) {
    return undefined as T;
  }
  return JSON.parse(text) as T;
}
