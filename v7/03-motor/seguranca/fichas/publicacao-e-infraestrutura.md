# Publicação e infraestrutura

**Vale para:** tudo o que vai ao ar ou chega ao usuário: site, servidor, automação, contêiner, nuvem, e o empacotamento de aplicativo, programa ou extensão. **Não se aplica quando:** o código nunca sai da máquina de quem o escreveu. Sem servidor, valem esteira, pacote e conexão.

## Nunca pode faltar
1. Segredo não está no repositório, na imagem, no pacote distribuído, nos registros da esteira nem na parte que roda no usuário.
2. Código de fora (contribuição, cópia de repositório) nunca roda com segredos ou permissão de escrita.
3. Banco, cache, fila, painel e acesso remoto administrativo não ficam abertos à internet.
4. Conexão sempre cifrada com certificado válido, renovação automática e verificação nunca desligada, inclusive da borda até a origem.
5. Produção sem modo de depuração, senhas padrão, conteúdo de exemplo ou erros detalhados.
6. Desenvolvimento e produção separados: contas, chaves, bancos e dados.

## Como construir
- Conexão: protocolo TLS (segurança da camada de transporte) 1.2 ou mais novo; redirecione para HTTPS (versão cifrada da web); envie o cabeçalho de transporte estrito (HSTS), política de conteúdo, bloqueio de adivinhação de tipo e de enquadramento, `Referrer-Policy` e `Permissions-Policy` restritos; sem `X-Powered-By` nem versão no `Server`.
- Rede: só a entrada pública é pública; publique portas internas apenas na própria máquina; restrinja a saída de quem busca endereços vindos do usuário.
- Contêiner: usuário sem administrador, sem modo privilegiado, sem o controle do motor de contêineres montado; imagem mínima com versão fixa; lista do que não entra.
- Infraestrutura descrita em código, revisada antes de aplicar; arquivo de estado cifrado e fora do repositório; proteção contra apagar o banco.
- Nuvem: cada peça com identidade própria, sem curinga; arquivos privados por padrão; links temporários.
- Esteira: permissões declaradas e mínimas; peças de terceiros fixadas por identificador imutável; texto de fora nunca vira comando; credencial de curta duração, nunca guardada pelo checkout (no GitHub, `persist-credentials: false`); aprovação para publicar.
- Entrega: instale pelo arquivo de travamento; publique exatamente o que foi testado; assine pacotes com chave em cofre de chaves, nunca em arquivo; atualização confere assinatura e recusa versão antiga; sem mapas de código-fonte públicos.

## Como provar
Escreva antes da proteção; o teste reprova sem ela e passa com ela.
- Gere a configuração final de produção e confira depuração, portas, usuário, permissões e cabeçalhos.
- Procure um segredo marcador no pacote, nas camadas da imagem e nos registros.
- Suba localmente: erro provocado não mostra detalhes; porta interna recusa conexão de fora.
- Conexão sem cifra é redirecionada; certificado inválido é recusado.
- Atualização adulterada ou mais antiga é rejeitada.

## Erros comuns
- Abrir "só para testar" e esquecer.
- Confiar no bloqueio de rede da máquina quando o motor de contêineres publica a porta por fora dele.
- Apagar o segredo numa camada posterior da imagem: ele continua lá.
- Pré-visualização ligada a recurso de produção: banco, arquivos, fila ou chaves.
- Endereço da origem acessível contornando a proteção da borda.
