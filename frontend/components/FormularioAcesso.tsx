"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, obterToken, removerToken } from "@/services/api";
import {
  buscarUsuarioLogado,
  loginUsuario,
  registrarUsuario,
} from "@/services/auth";

type Aba = "entrar" | "criar";

export default function FormularioAcesso({
  abaInicial = "entrar",
}: {
  abaInicial?: Aba;
}) {
  const router = useRouter();
  const [aba, setAba] = useState<Aba>(abaInicial);
  const [nome, setNome] = useState("");
  const [login, setLogin] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState("");
  const [carregando, setCarregando] = useState(false);

  const criando = aba === "criar";

  useEffect(() => {
    const token = obterToken();
    if (!token) return;

    let ativo = true;
    buscarUsuarioLogado()
      .then(() => {
        if (ativo) {
          router.replace("/restaurantes");
        }
      })
      .catch(() => {
        removerToken();
      });

    return () => {
      ativo = false;
    };
  }, [router]);

  function trocarAba(nova: Aba) {
    setAba(nova);
    setErro("");
  }

  async function enviar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();

    const loginLimpo = login.trim();
    const nomeLimpo = nome.trim();

    if (criando && nomeLimpo === "") {
      setErro("Diga como podemos te chamar.");
      return;
    }
    if (loginLimpo === "") {
      setErro("Informe seu login ou e-mail.");
      return;
    }
    if (criando && senha.length < 6) {
      setErro("A senha precisa ter pelo menos 6 caracteres.");
      return;
    }
    if (!criando && senha === "") {
      setErro("Informe sua senha.");
      return;
    }

    setErro("");
    setCarregando(true);

    try {
      if (criando) {
        await registrarUsuario({
          login: loginLimpo,
          senha,
          nome: nomeLimpo,
        });
      } else {
        await loginUsuario(loginLimpo, senha);
      }
      router.push("/restaurantes");
    } catch (err) {
      if (err instanceof ApiError) {
        setErro(err.message);
      } else {
        setErro("Não foi possível concluir o acesso. Tente novamente.");
      }
    } finally {
      setCarregando(false);
    }
  }

  return (
    <div>
      <p className="text-xs font-bold uppercase tracking-widest text-vermelho">
        {criando ? "Vamos começar" : "Bem-vindo de volta"}
      </p>
      <h1 className="mt-2 text-4xl font-extrabold tracking-tight">
        {criando ? "Crie sua conta" : "Entre para continuar"}
      </h1>
      <p className="mt-2 text-neutral-700">
        {criando
          ? "É rápido, gratuito e sem complicação."
          : "Suas melhores mesas estão esperando."}
      </p>

      {/* Abas */}
      <div className="mt-8 grid grid-cols-2 rounded-full border border-borda bg-cartao p-1">
        <button
          type="button"
          onClick={() => trocarAba("entrar")}
          aria-pressed={!criando}
          disabled={carregando}
          className={`rounded-full py-3 font-bold ${!criando ? "bg-fundo shadow-sm" : ""}`}
        >
          Entrar
        </button>
        <button
          type="button"
          onClick={() => trocarAba("criar")}
          aria-pressed={criando}
          disabled={carregando}
          className={`rounded-full py-3 font-bold ${criando ? "bg-fundo shadow-sm" : ""}`}
        >
          Criar conta
        </button>
      </div>

      <form onSubmit={enviar} className="mt-6 space-y-5" noValidate>
        {criando && (
          <Campo
            id="nome"
            rotulo="Seu nome"
            placeholder="Como podemos te chamar?"
            valor={nome}
            aoMudar={setNome}
            autoComplete="name"
            desabilitado={carregando}
          />
        )}
        <Campo
          id="login"
          rotulo="E-mail ou login"
          tipo="text"
          placeholder="voce@email.com"
          valor={login}
          aoMudar={setLogin}
          autoComplete="username"
          desabilitado={carregando}
        />
        <Campo
          id="senha"
          rotulo="Senha"
          tipo="password"
          placeholder={criando ? "Mínimo de 6 caracteres" : "Sua senha"}
          valor={senha}
          aoMudar={setSenha}
          autoComplete={criando ? "new-password" : "current-password"}
          desabilitado={carregando}
        />

        {erro && (
          <p role="alert" className="text-sm font-semibold text-vermelho">
            {erro}
          </p>
        )}

        <button
          type="submit"
          disabled={carregando}
          className="w-full rounded-full bg-vermelho px-6 py-4 font-bold text-white disabled:opacity-60"
        >
          {carregando
            ? criando
              ? "Criando conta..."
              : "Entrando..."
            : criando
              ? "Criar minha conta →"
              : "Entrar no MordeAI →"}
        </button>
      </form>

      <p className="mt-6 text-center text-sm text-neutral-700">
        Ao continuar, você concorda em cuidar bem das suas memórias gastronômicas.
      </p>
    </div>
  );
}

function Campo({
  id,
  rotulo,
  tipo = "text",
  placeholder,
  valor,
  aoMudar,
  autoComplete,
  desabilitado = false,
}: {
  id: string;
  rotulo: string;
  tipo?: string;
  placeholder: string;
  valor: string;
  aoMudar: (v: string) => void;
  autoComplete?: string;
  desabilitado?: boolean;
}) {
  return (
    <div>
      <label htmlFor={id} className="mb-2 block text-sm font-bold">
        {rotulo}
      </label>
      <input
        id={id}
        type={tipo}
        value={valor}
        onChange={(e) => aoMudar(e.target.value)}
        placeholder={placeholder}
        autoComplete={autoComplete}
        disabled={desabilitado}
        className="w-full rounded-2xl border border-borda bg-cartao px-4 py-4 text-tinta outline-none placeholder:text-neutral-500 focus:border-vermelho disabled:opacity-60"
      />
    </div>
  );
}
