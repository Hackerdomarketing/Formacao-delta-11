// O esqueleto: guarda o espaço da peça final enquanto ela carrega, para a tela não pular quando os dados chegam.
import { juntarClasses } from "./juntar-classes";

export function Esqueleto({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      data-esqueleto=""
      className={juntarClasses("animate-pulse rounded-medio bg-linha", className)}
    />
  );
}
