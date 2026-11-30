import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./app/App";
import { ligarRelatoDeErro } from "./lib/relato-de-erro";
import "./app/estilo.css";

ligarRelatoDeErro();

const raiz = document.getElementById("raiz");
if (!raiz) throw new Error("A página não tem o elemento #raiz.");
createRoot(raiz).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
