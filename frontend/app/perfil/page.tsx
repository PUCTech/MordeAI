import AuthGuard from "@/components/AuthGuard";
import Cabecalho from "@/components/Cabecalho";
import PerfilGastronomicoView from "@/components/PerfilGastronomicoView";

export const metadata = { title: "Meu perfil gastronômico — MordeAI" };

export default function PerfilPage() {
  return (
    <AuthGuard>
      <Cabecalho modo="usuario" ativo="perfil" />
      <main className="mx-auto max-w-6xl px-4 pb-20 pt-6 sm:px-6 sm:py-10">
        <PerfilGastronomicoView />
      </main>
    </AuthGuard>
  );
}
