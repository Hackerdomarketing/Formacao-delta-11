# Bibliotecas de terceiros — arquivo fundo de auditoria

## O que procurar no código
**Nomes:** grafia parecida com biblioteca popular; separador trocado; versão sem escopo de um pacote com escopo; pacote recente, quase sem uso ou sem repositório; importação de nome que não está no manifesto. Um estudo apontou nomes inexistentes em ao menos 5% das sugestões de modelos comerciais e 21% de modelos abertos.

**Confusão de dependências:** nome interno sem escopo; índice extra somado ao público; configuração de registro ausente no projeto.

**Travas:** cada ecossistema com seu arquivo (`package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`, `bun.lock`, `requirements.txt` com `==` e `--hash`, `poetry.lock`, `uv.lock`, `Cargo.lock`, `go.sum`, `Gemfile.lock`, `composer.lock`, `gradle.lockfile`); vários gerenciadores disputando o mesmo projeto; instalação não congelada na esteira; faixas soltas; dependência por repositório sem revisão; `curl | sh`; ações e imagens por etiqueta móvel; submódulos soltos.
- Instalação congelada é `npm ci`, `pnpm install --frozen-lockfile` ou `pip install --require-hashes`; `--prefer-frozen-lockfile` e `CI=false` desligam a trava (conferido em 26/12/2026; confira na documentação oficial).
- Uma trava só por alvo de montagem; nenhum passo da esteira refaz, apaga ou pula a trava antes de instalar.
- Trava que não se conseguiu ler (por exemplo, `bun.lockb`) entra no relatório como lacuna dita, nunca como "sem falhas".
- Versões e nomes comparados pelas regras de cada linguagem (pré-versão, época, revisão, versão local, forma oficial do nome), nunca como texto simples.

**Instalação:** `preinstall`, `install`, `postinstall`, programas de montagem; liberação geral; segredos presentes durante a instalação; código ofuscado ou bloco codificado aberto na instalação.

**Origem e integridade:**
- Resumo (checksum) baixado do mesmo lugar do arquivo não prova nada; a prova vem de raiz de confiança separada, e a conferência que falha barra.
- Atestado de origem: conferir assinatura, comparar o resumo com o arquivo exato, conferir tipo, construtor, fonte e materiais; recusar ausente, vencido ou repetido.
- Código gerado por ferramenta: refazer aqui e comparar com o guardado, dizer quem controla entrada e gerador; binário e copiado passam pela mesma revisão.

**Publicação:** pacote final diferente do código revisado; esteira que roda contribuição não confiável com segredos; mistura de cache ou artefatos entre execuções confiáveis e não confiáveis.

**Falhas conhecidas:** consultar base pública (por exemplo, OSV, Open Source Vulnerabilities) ou a auditoria do ecossistema com as versões travadas, inclusive indiretas, copiadas e embutidas na imagem base. Para cada aviso: onde o pacote é importado, se o trecho afetado é usado, se dado de parte menos confiável chega lá, se algum controle impede. Enviar à base só pacotes públicos, com autorização; nomes privados não saem.
- A conferência lê o arquivo de trava inteiro, por programa: diretas, indiretas e copiadas; lista preparada à mão só com as diretas não basta. Travas de Swift (`Package.resolved`) e Elixir (`mix.lock`) ainda não são lidas pela conferência automática: confira essas bibliotecas à mão na base pública.
- A própria linguagem ou motor de execução (Node, Python, Go), na versão usada na imagem, também tem falhas e fim de suporte conferidos.
- Auditoria repetida a cada montagem, barrando falha grave (`npm audit --audit-level=high`); `--omit=dev` deixa de fora as ferramentas da montagem, então rodar também sem ele (conferido em 26/12/2026; confira na documentação oficial).
- Dizer, por programa e não só à mão, se a função com falha é chamada pelo produto; sem essa prova, o aviso conta como alcançável.

**Bibliotecas que leem dado hostil:** mensagens de e-mail, XML, HTML e Markdown, YAML e TOML, imagens, compactados, PDF e documentos, expressões regulares, endereços e caminhos, protocolos e fichas assinadas. Procurar:
- limites desligados por padrão (profundidade, quantidade, expansão, tamanho);
- expressão de tempo superlinear;
- lentidão sem expressão regular: laço que relê do começo, texto montado pedaço a pedaço, tabela de chaves que colidem;
- comportamento suposto e não garantido: devolver conteúdo cru, escolher a primeira ou a última chave repetida, seguir referência externa;
- diferença de interpretação: a biblioteca aceita sintaxe mais frouxa que a conferência feita depois ou por outro componente.

**Código da biblioteca que decide limite ou acesso:** abrir a função chamada, na versão travada e com as opções passadas, e anotar o que ela confere e o que deixa para quem chama. Vale para leitoras de dado hostil e para chave de acesso (WebAuthn), SAML, assinatura de XML, OAuth, token (JWT, JOSE), senha (bcrypt, argon2), criptografia e limpeza de página (DOMPurify). No máximo 5 por auditoria (até 3 entre as que leem dado de fora), só pacote público, baixado sem rodar o programa de instalação e com o sim do dono. Sem o código, a dúvida fica anotada com função e versão.

**Manutenção:** sem versão há mais de dois anos em caminho crítico; sem inventário; sem atualização automática nem auditoria periódica.
- Rotina escrita: atualização semanal, correções pequenas agrupadas e integradas depois dos testes, versões grandes revisadas por gente.
- A atualização automática cobre também as ações da esteira (tipo `github-actions`), para o identificador fixado não parar no tempo.
- Login, pagamento e criptografia na versão grande mais recente que já tenha uns seis meses de estabilidade, nem velha sem correção nem nova demais.

## Como atacar com o produto ligado
Somente em cópia local, com dados de teste.
1. Instalar do zero, em ambiente descartável e sem credenciais, no modo congelado e com programas de instalação bloqueados; anotar o que tenta rodar.
2. Comparar o conteúdo do pacote final com o código e o arquivo de trava.
3. Para cada biblioteca leitora, enviar pela entrada real do produto: aninhamento profundo, muitos elementos, expansão por referências, arquivo truncado, chave repetida, referência externa apontando a um servidor marcador local, texto que estressa a expressão regular.
4. Medir tempo, memória, acesso à rede e se o processo sobrevive.
5. Para aviso de falha com caminho alcançável, reproduzir com entrada inofensiva que só deixe marcador.
6. Para biblioteca de login, token ou assinatura: mandar token de outro emissor, sem assinatura ou com algoritmo trocado, e ver se o produto aceita.
7. Mudar a lista sem mudar a trava e ver se a montagem falha; trocar o resumo junto do arquivo e ver se a conferência percebe.

Não publicar pacotes em registros públicos para testar confusão de nomes.

## Alarmes falsos comuns
- Aviso em função que o produto não chama, ou em recurso desligado.
- Falha só em ferramenta de desenvolvimento ou teste, sem entrada não confiável (conferir se ela roda na esteira com segredos).
- Faixa solta no manifesto com arquivo de trava e instalação congelada.
- Biblioteca publicada para outros reutilizarem: a faixa no manifesto é normal.
- Pacote novo ou pequeno, porém legítimo e revisado.
- Limite imposto antes da chamada, em outro arquivo.

Versão móvel ou vulnerável sozinha não prova ataque; mostrar o alcance.

## Só se o produto é distribuído ao público
- Dizer o nível SLSA alcançado e publicar a prova de procedência da construção (por exemplo, `actions/attest-build-provenance`), para quem baixa conferir a origem.

## Gravidade
- **Crítico:** pacote imitador ou malicioso em produção; falha conhecida explorável remotamente que executa código ou expõe dados; esteira que entrega segredos a contribuição não confiável.
- **Alto:** sem arquivo de trava; falha grave em caminho crítico; confusão de dependências possível; leitor sem limite que derruba o serviço para todos; biblioteca de acesso que não confere o que o produto supõe.
- **Médio:** instalação não congelada; faixas soltas; dependência sem revisão fixa; programas de instalação livres onde há segredos; sem auditoria nem atualização; biblioteca abandonada em caminho crítico; trava ilegível relatada como limpa.
- **Baixo:** dependências de desenvolvimento no produto final; sem inventário; lentidão contida por limite.
