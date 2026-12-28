# Envio de arquivos

**Vale para:** todo software que recebe, abre, converte, guarda ou entrega arquivo de terceiros: site, servidor, aplicativo, extensão, programa de computador ou terminal. **Não se aplica quando:** o produto só lê arquivos que ele criou e que ninguém altera.

## Nunca pode faltar
1. Tipo decidido no lado confiável pelos bytes iniciais (magic bytes), dentro de lista fechada de aceitos.
2. Nome enviado nunca vira caminho nem chave de armazenamento; o programa gera um nome aleatório.
3. Arquivo guardado fora da pasta servida ou executada, sem permissão de execução, privado por padrão.
4. Limites de tamanho, quantidade, dimensões e duração aplicados durante a leitura.
5. Arquivo compactado, inclusive documento de escritório compactado por dentro (planilha, texto formatado), só é aberto conferindo cada item e com teto total (contra travessia de diretório e bomba de compactação).
6. Só baixa ou vê arquivo quem tem direito, conferido antes de entregar.

## Como construir
- Uma única decisão de tipo vale para aceitar, guardar e servir. Recusar conteúdo ambíguo.
- Regravar imagens: remove conteúdo escondido e localização. Recusar imagem vetorial com script (SVG) ou convertê-la em imagem comum, sem rede nem referências externas.
- Entregar com tipo definido pelo programa, `X-Content-Type-Options: nosniff`, como anexo quando não for imagem segura, e de domínio separado (web).
- Armazenamento de objetos: balde privado, endereço assinado com validade curta (baixar: até 15 minutos; enviar: até 1 hora), pasta por usuário, origens restritas. Se o provedor não limitar tamanho no envio, conferir depois e apagar.
- Processar mídia e documentos em processo isolado: sem rede, sem segredos, sem privilégio, com teto de tempo, memória e processador, e sem repetição infinita.
- Teto vale para a memória usada ao processar: conte o expandido durante a leitura e pare antes; texto e células podem ocupar várias vezes mais.
- Conversor de vídeo: fixar o formato de entrada e os protocolos; recusar listas de reprodução.
- Vídeo pago: endereço assinado por usuário, curto, renovado a cada vídeo; em HLS, assinar cada pedaço.
- Pacotes compactados (não os documentos do item 5): preferir recusar. Se aceitar, resolver o destino de cada item em modo estrito (falhou: recusa), recusar caminho absoluto, `..` e ligações; contar bytes reais, itens e razão de expansão; não extrair compactado aninhado.
- Recusar documentos com macro; neutralizar PDF ativo; antivírus, nunca sozinho, quando outros usuários baixam.

## Como provar
Teste antes: reprova sem a proteção, passa com ela.
- Script renomeado para `foto.jpg` é recusado.
- Nome `../../x`, `.htaccess` ou nome reservado não altera o destino.
- Arquivo acima do limite é interrompido durante o envio.
- Imagem pequena em bytes e enorme em pixels: recusada.
- Planilha pequena que cresce acima do teto na memória é interrompida.
- Compactado com item `../fora`, ligação simbólica, cadeia de ligações com nomes longos ou expansão acima do teto é recusado e não deixa sobras.
- Imagem com localização sai sem ela.
- Usuário B não obtém o arquivo do usuário A.
- Endereço vencido é negado.
