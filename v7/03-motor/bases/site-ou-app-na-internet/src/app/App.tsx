import { Botao } from "../components/Botao";

// A tela de começo da base: cada tela tem a sua marca (data-tela, a mesma de tests/telas.json) e uma ação principal
// (data-acao-principal), que o teste das telas procura com a tecla Tab.
export function App() {
  return (
    <main data-tela="inicio" className="min-h-screen p-8">
      <h1 className="text-2xl font-semibold">Produto</h1>
      <Botao tipo="principal" data-acao-principal className="mt-6">
        Começar
      </Botao>
    </main>
  );
}
