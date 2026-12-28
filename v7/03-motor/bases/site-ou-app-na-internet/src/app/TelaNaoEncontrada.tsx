// O que aparece quando o endereço não leva a nenhuma tela (endereço errado, ou funcionalidade desligada).
export function TelaNaoEncontrada() {
  return (
    <main className="min-h-screen p-8">
      <h1 className="text-2xl font-semibold">Página não encontrada</h1>
      <p className="mt-2">Este endereço não leva a nenhuma tela.</p>
      <a href="/" className="mt-6 inline-block underline">
        Voltar ao começo
      </a>
    </main>
  );
}
