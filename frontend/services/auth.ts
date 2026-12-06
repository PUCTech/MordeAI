import { Usuario } from "@/types/restaurante";
import { apiFetch, removerToken, salvarToken } from "@/services/api";

export async function loginUsuario(login: string, senha: string): Promise<string> {
  const data = await apiFetch<{ token: string }>("/auth/login", {
    method: "POST",
    auth: false,
    body: JSON.stringify({ login, senha }),
  });
  salvarToken(data.token);
  return data.token;
}

export async function registrarUsuario(dados: {
  login: string;
  senha: string;
  nome: string;
}): Promise<Usuario> {
  const usuario = await apiFetch<Usuario>("/auth/registro", {
    method: "POST",
    auth: false,
    body: JSON.stringify(dados),
  });
  await loginUsuario(dados.login, dados.senha);
  return usuario;
}

export async function buscarUsuarioLogado(): Promise<Usuario> {
  return apiFetch<Usuario>("/usuarios/me");
}

export function encerrarSessao(): void {
  removerToken();
}
