// Junta as classes do Tailwind de uma peça, pulando as vazias.
export function juntarClasses(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}
