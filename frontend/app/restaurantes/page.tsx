import AuthGuard from "@/components/AuthGuard";
import Cabecalho from "@/components/Cabecalho";
import ListaRestaurantes from "@/components/ListaRestaurantes";

export const metadata = { title: "Restaurantes — MordeAI" };

export default function RestaurantesPage() {
  return (
    <AuthGuard>
      <Cabecalho modo="usuario" ativo="restaurantes" />

      <main className="mx-auto max-w-6xl px-4 pb-28 pt-6 sm:px-6 sm:py-10">
        <ListaRestaurantes />
      </main>
    </AuthGuard>
  );
}
