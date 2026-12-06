"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { encerrarSessao } from "@/services/auth";
import { useUsuarioLogado } from "@/components/AuthGuard";

type Props = {
  modo: "visitante" | "usuario";
  ativo?: "restaurantes" | "perfil" | "chat";
  nomeUsuario?: string;
};

// No celular aparece só o ícone; de telas médias para cima, o logo completo
function Logo() {
  return (
    <>
      <Image
        src="/logo-icone.png"
        alt="MordeAI"
        width={48}
        height={48}
        className="h-10 w-auto sm:hidden"
      />
      <Image
        src="/logo.png"
        alt="MordeAI"
        width={188}
        height={55}
        className="hidden h-12 w-auto sm:block"
      />
    </>
  );
}

export default function Cabecalho({ modo, ativo, nomeUsuario }: Props) {
  const router = useRouter();
  const usuarioContext = useUsuarioLogado();
  const nomeExibido = nomeUsuario ?? usuarioContext?.nome;
  const logado = modo === "usuario";

  function sair() {
    encerrarSessao();
    router.push("/entrar");
  }

  return (
    <header className={logado ? "border-b border-borda" : ""}>
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-2 px-4 py-4 sm:grid sm:grid-cols-[1fr_auto_1fr] sm:gap-3 sm:px-6 sm:py-6">
        {/* Esquerda: logo */}
        <Link
          href={logado ? "/restaurantes" : "/"}
          aria-label="MordeAI, página inicial"
          className="justify-self-start"
        >
          <Logo />
        </Link>

        {logado ? (
          <>
            {/* Centro: Restaurantes + Perfil + IA */}
            <nav className="flex items-center gap-1.5 sm:gap-2">
              <Link
                href="/restaurantes"
                aria-current={ativo === "restaurantes" ? "page" : undefined}
                className={`rounded-full px-3 py-2 text-xs font-bold sm:px-5 sm:py-3 sm:text-base ${
                  ativo === "restaurantes"
                    ? "bg-tinta text-white"
                    : "hover:text-vermelho"
                }`}
              >
                <span className="sm:hidden">Diário</span>
                <span className="hidden sm:inline">Restaurantes</span>
              </Link>
              <Link
                href="/perfil"
                aria-current={ativo === "perfil" ? "page" : undefined}
                className={`rounded-full px-3 py-2 text-xs font-bold sm:px-5 sm:py-3 sm:text-base ${
                  ativo === "perfil" ? "bg-tinta text-white" : "hover:text-vermelho"
                }`}
              >
                <span className="sm:hidden">Perfil</span>
                <span className="hidden sm:inline">Meu perfil</span>
              </Link>
              <Link
                href="/chat"
                aria-current={ativo === "chat" ? "page" : undefined}
                className={`rounded-full px-3 py-2 text-xs font-bold text-white sm:px-5 sm:py-3 sm:text-base ${
                  ativo === "chat" ? "bg-tinta" : "bg-vermelho"
                }`}
              >
                <span className="sm:hidden">✦ IA</span>
                <span className="hidden sm:inline">✦ Falar com a IA</span>
              </Link>
            </nav>

            {/* Direita: Usuário + Sair */}
            <div className="flex items-center gap-3 sm:justify-self-end">
              {nomeExibido && (
                <span className="hidden max-w-[140px] truncate text-sm font-medium text-neutral-700 md:inline">
                  {nomeExibido}
                </span>
              )}
              <button
                type="button"
                onClick={sair}
                className="text-sm font-semibold hover:text-vermelho sm:text-base"
              >
                Sair
              </button>
            </div>
          </>
        ) : (
          <>
            <nav className="hidden sm:block">
              <a href="#como-funciona" className="font-semibold hover:text-vermelho">
                Como funciona
              </a>
            </nav>
            <Link
              href="/entrar"
              className="rounded-full bg-tinta px-5 py-2.5 text-sm font-bold text-white sm:justify-self-end sm:px-6 sm:py-3 sm:text-base"
            >
              Entrar
            </Link>
          </>
        )}
      </div>
    </header>
  );
}
