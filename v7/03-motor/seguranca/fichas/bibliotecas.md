# Bibliotecas de terceiros

**Vale para:** todo software que instala, copia ou baixa código de terceiros: bibliotecas, ferramentas de montagem, ações da esteira automática, imagens de contêiner, extensões. **Não se aplica quando:** o produto usa só o que vem com a linguagem.

## Nunca pode faltar
1. Nome conferido na loja oficial de bibliotecas antes de instalar: assistentes inventam nomes e golpistas os registram (slopsquatting), ou imitam o verdadeiro (typosquatting).
2. Versão travada e arquivo de trava (lockfile) no histórico; a montagem instala exatamente o que ele diz e falha se divergir.
3. Falhas conhecidas consultadas em base pública para todas as versões travadas, inclusive indiretas, e para a própria linguagem; identificador de falha nunca é citado de memória.
4. Programa que roda ao instalar fica bloqueado e é autorizado um a um, pelo nome.
5. Biblioteca que lê dado hostil (imagem, documento, compactado, formato de dados) é superfície de ataque: limites conferidos.

## Como construir
- Antes de acrescentar: perguntar se é necessária. Conferir nome exato, autor, idade, uso, manutenção, repositório e licença.
- Pacote interno usa escopo próprio ligado a um único registro; não misturar índice público e privado para o mesmo nome (confusão de dependências).
- Nada de versão `latest` ou curinga. Dependência vinda de repositório ou endereço fica presa a uma revisão exata; ferramenta baixada, ação da esteira e imagem, ao resumo criptográfico (digest).
- Resumo baixado do mesmo lugar do arquivo não prova nada: conferir contra fonte separada; nada de `curl ... | sh`.
- Não rodar instalação não revisada onde houver credenciais.
- Separar dependências de desenvolvimento das de produção.
- Instalar só em modo congelado (`npm ci`, `pnpm install --frozen-lockfile`, `pip install --require-hashes`); auditar a cada montagem e barrar falha grave.
- Atualização: ler o que muda, atualizar, testar. Evitar correção automática forçada.
- Na biblioteca que lê dado hostil: desligar recursos desnecessários (entidades externas, criação de objetos), limitar tamanho, profundidade, quantidade, expansão e tempo antes da chamada.
- Manter inventário dos componentes (SBOM, lista de materiais de software), inclusive código copiado para dentro do projeto.

## Como provar
Escrever a conferência antes da proteção; ela reprova sem ela e passa com ela.
- Montagem falha quando manifesto e arquivo de trava divergem.
- Verificação falha diante de versão solta ou de trava ausente.
- Consulta à base pública reprova versão com falha grave conhecida; sem rede, o resultado é "não verificado", nunca "limpo".
- Pacote de teste local com programa de instalação não executa sem autorização.
- Arquivo hostil (muito aninhado, muito expandido) é recusado dentro do limite de tempo e memória.

## Erros comuns
- Instalar o nome sugerido sem conferir.
- Liberar todos os programas de instalação para destravar.
- Esquecer componentes copiados, imagem base e ações da esteira.
- Supor que a biblioteca valida, limita ou rejeita algo sem conferir.
- Tratar todo alerta como falha, ou ignorar todos: mostrar se o código alcança o trecho vulnerável.
