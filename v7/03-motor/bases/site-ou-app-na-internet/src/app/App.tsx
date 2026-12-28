import { BrowserRouter, Route, Routes } from "react-router";
import type { Pessoa } from "../chaves/chaves";
import { type Funcionalidade, funcionalidades, telasVisiveis } from "./funcionalidades";
import { TelaNaoEncontrada } from "./TelaNaoEncontrada";

// As rotas do produto, montadas pelos manifestos das funcionalidades: cada tela visível ganha o endereço que o
// manifesto dela declara. Produto com login passa a pessoa que entrou, para a chave por pessoa ou grupo.
export function Rotas({ lista = funcionalidades, pessoa }: { lista?: Funcionalidade[]; pessoa?: Pessoa }) {
  return (
    <Routes>
      {telasVisiveis(lista, pessoa).map(({ caminho, Componente }) => (
        <Route key={caminho} path={caminho} element={<Componente />} />
      ))}
      <Route path="*" element={<TelaNaoEncontrada />} />
    </Routes>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <Rotas />
    </BrowserRouter>
  );
}
