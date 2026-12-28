# Dado pessoal

**Vale para:** todo software que guarda, lê, envia ou mede dado de pessoa identificada ou identificável: nome, e-mail, telefone, CPF (Cadastro de Pessoas Físicas), endereço IP (protocolo de internet), identificador de aparelho, histórico. Inclui dado guardado só no aparelho quando sai dele. A lei brasileira é a LGPD (Lei Geral de Proteção de Dados, Lei 13.709/2018). **Não se aplica quando:** o produto não trata nenhum dado de pessoa, nem em registros, medição ou relatório de erro.

## Nunca pode faltar
1. Dado pessoal fica fora dos registros do sistema, relatórios de erro, endereços de página, ferramentas de medição e gravações de tela.
2. Cada dado coletado tem finalidade, base legal (motivo que a lei aceita), prazo de guarda e é o mínimo necessário. O que a pessoa visita, abre ou digita só sai do aparelho quando a função em uso precisa e ele não resolve sozinho.
3. Consentimento, quando for a base: começa negado, é separado por finalidade, fica registrado e se desfaz tão fácil quanto se deu. Nada de medição ou publicidade antes dele.
4. A pessoa consegue ver, corrigir, apagar e levar os próprios dados. Ver, exportar, mudar e apagar seguem só o dono gravado no registro. E-mail ou telefone digitado não prova dono: registro feito sem conta só se liga a uma depois que a pessoa confirma esse contato por código. Teste: conta não confirmada, com contato alheio, não vê nem altera o registro.
5. Dado sensível (saúde, biometria, religião, origem racial, política, sindicato, vida sexual, genética) e dado de criança exigem consentimento específico e destacado ou outra hipótese expressa da lei; o de criança vem do responsável.

## Como construir
- Faça o inventário: dado, onde fica, por quê, base legal, prazo, quem recebe.
- Consentimento: registro com data, versão do texto, finalidade e escolha; caixas desmarcadas; recusar tão visível quanto aceitar.
- Exclusão em cascata: banco, arquivos, índices de busca, filas, memória temporária e fornecedores. O que a lei manda reter fica bloqueado e separado.
- Rotina automática apaga ou anonimiza o vencido.
- Registros: identificador interno, nunca o objeto inteiro; máscara na origem.
- Saúde, documento, dado bancário e token de terceiro: cifrados antes de gravar, chave no serviço de chaves (como cifrar: `segredos-e-chaves`).
- Painel da equipe: o servidor manda CPF, telefone e e-mail mascarados; revelar registra quem e quando.
- Medição: identificador interno aleatório; gravação de tela mascara todo texto e campo, ou fica desligada em área logada e pagamento.
- Cópias para análise ou teste: sem o dado, mascarado ou trocado por código; acesso por papel e auditado. Teste usa dado inventado.
- Aviso de privacidade igual ao que o código faz, com canal de contato.

## Como provar
Escreva antes da proteção; o teste reprova sem ela e passa com ela.
- Cadastre uma pessoa fictícia com valores marcadores, force erros e procure os marcadores em registros, medição e cópias.
- Antes do aceite e após recusar, nenhuma chamada de medição ou publicidade sai.
- Exporte: vem tudo dela e nada de outra pessoa.
- Apague: nenhum depósito ou fornecedor simulado mantém o marcador.
- Adiante o relógio: o dado vencido some.

## Erros comuns
- Chamar de exclusão o que só marca "inativo".
- Tratar dado codificado como anônimo: se dá para religar, continua pessoal.
