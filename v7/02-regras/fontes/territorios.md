# Territórios

| Território | Responsável | Inclui |
|---|---|---|
| Dados | VAULT | o banco na estrutura combinada: tabelas, campos, migrações com caminho de volta, quem lê cada dado, backup e recuperação |
| Servidor | ENGINE | rotas, lógica de negócio, login e sessão, quem cria, muda ou apaga cada coisa, integrações com serviços de fora |
| Estrutura da tela | FRONT | o código das telas, da navegação e das peças que se repetem, fiel à Experiência; os textos fixos |
| Experiência e aparência | PIXEL | a Experiência do produto (quais telas existem, o que fica onde, os estados, o comportamento, o sistema visual) e, no código, cor, tipografia, espaçamento, tamanho, movimento e temas (inclusive nos formulários e na mensagem de erro) |
| Formulários | FORM | campos, o que cada um aceita, o texto das mensagens de erro, o envio e a resposta ao envio |
| Leis do produto | BACK | os comandos da esteira, dependências e montagem, cada serviço de fora testado e anotado em `docs/ferramentas-e-contas.md`, publicação com volta atrás, os ciclos do produto, alarmes, canal de avisos, contador de intervenções e de padrões de uso, a estrutura do cofre |
| Contratos, pulsos e provas | SHIELD | testes de contrato entre as partes, o pulso de cada lei do produto (o teste que provoca o que ela trava), teste de ponta a ponta do coração e de cada funcionalidade, e a prova de que o produto roda sozinho |

- A estrutura combinada muda quando entra uma tabela, relação ou parte que ela não prevê; um campo novo numa tabela que existe não a muda.
- Duas partes precisam da mesma coisa: o responsável pelo território dela faz; a outra recebe um brief que depende disso.
- **Tela só depois do desenho:** nenhuma tela entra no código antes de estar na direção escolhida; quem recebe um brief de tela sem ela avisa o CRONOS.
- Com territórios declarados, peça ao CRONOS um endereço antes de entregar um arquivo novo fora deles. O BACK mantém os arquivos antigos sem endereço.
- Segredos só moram no cofre, preenchido pelo ATLAS; a estrutura do cofre (BACK) os leva, pelo nome, aos lugares onde o produto roda (inclusive o `.env` que ela gera aqui); o código os chama pelo nome.
- O SCOUT é o único que corrige em qualquer território, e só um erro em produção.
- **Exceção, as candidatas do coração (Camada 3):** vários agentes do mesmo território, cada um na sua cópia isolada, com a linha dentro dela; as que não forem escolhidas são descartadas sem entrar.
- **Fundamentos:** construir a segurança é do dono do território; auditar é do INSPETOR e do DESTRUIDOR; privacidade dos dados e o registro de quem fez o quê, do VAULT e do ENGINE (6); desempenho, do ENGINE (4); acessibilidade, do FRONT, do PIXEL e do FORM (o mínimo no coração; completa na 5).
