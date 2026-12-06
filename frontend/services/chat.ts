import {
  ChatMessage,
  ChatResponse,
  PerfilGastronomico,
} from "@/types/restaurante";
import { apiFetch } from "@/services/api";

export async function enviarMensagem(
  message: string,
  history: ChatMessage[] = []
): Promise<ChatResponse> {
  return apiFetch<ChatResponse>("/chat/recommend", {
    method: "POST",
    body: JSON.stringify({ message, history }),
  });
}

export async function buscarPerfilGastronomico(): Promise<PerfilGastronomico> {
  return apiFetch<PerfilGastronomico>("/chat/profile");
}
