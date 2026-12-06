"use client";

import { createContext, useContext, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Usuario } from "@/types/restaurante";
import { obterToken, removerToken } from "@/services/api";
import { buscarUsuarioLogado } from "@/services/auth";

const AuthContext = createContext<Usuario | null>(null);

export function useUsuarioLogado(): Usuario | null {
  return useContext(AuthContext);
}

export default function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [verificado, setVerificado] = useState(false);

  useEffect(() => {
    let ativo = true;

    async function verificarSessao() {
      const token = obterToken();
      if (!token) {
        if (ativo) {
          router.replace("/entrar");
        }
        return;
      }

      try {
        const me = await buscarUsuarioLogado();
        if (ativo) {
          setUsuario(me);
          setVerificado(true);
        }
      } catch {
        removerToken();
        if (ativo) {
          router.replace("/entrar");
        }
      }
    }

    verificarSessao();

    return () => {
      ativo = false;
    };
  }, [router]);

  if (!verificado || !usuario) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-fundo px-6 text-center">
        <div className="flex h-12 w-12 animate-pulse items-center justify-center rounded-2xl bg-vermelho text-xl font-bold text-white">
          ✦
        </div>
        <p className="mt-4 text-sm font-semibold text-neutral-700">
          Verificando sua sessão...
        </p>
      </div>
    );
  }

  return <AuthContext.Provider value={usuario}>{children}</AuthContext.Provider>;
}
