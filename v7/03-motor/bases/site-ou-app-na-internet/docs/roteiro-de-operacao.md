# Roteiro de operação

Cada rotina, quem é responsável e o que fazer quando ela falhar:
- Cópia de segurança: `npm run copia-de-seguranca` (quando e quem: pelas regras do produto, na Camada 4).
- Recuperar a cópia: `npm run recuperar-copia` (repõe a mais recente em dados/ e confere; os dados de antes ficam guardados como `<data>-antes-de-recuperar`; outra cópia: `npm run recuperar-copia -- <nome>`).
- Marcar uma versão nova: `npm run marcar-versao`.
- Erro na tela: o relato de erro registra a mensagem, a hora e o endereço; quem recebe o alarme é o dono, pelo canal das regras do produto.
