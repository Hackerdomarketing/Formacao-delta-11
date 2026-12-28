# Aplicativo e programa local

**Vale para:** aplicativo de celular, programa de computador ou terminal, extensão de navegador, automação local e código nativo. **Não se aplica quando:** o produto é só servidor ou página no navegador.

## Nunca pode faltar

1. Nenhum segredo de serviço embutido no programa: o que o usuário recebe pode ser lido.
2. Segredo do usuário só no cofre do sistema (keychain, keystore); se falhar, não gravar em texto puro.
3. Arquivo, argumento, endereço e mensagem de outro processo são hostis.
4. Comando do sistema montado como lista de argumentos, sem interpretador (shell), com `--` antes de valor externo; sem suporte a `--`, recuse valor que comece como opção.
5. Quem pede por comunicação entre processos (IPC) é conferido pela credencial que o sistema fornece, operação por operação; nome, caminho ou identificador declarado não provam nada.
6. Atualização e extensão carregada só com assinatura conferida sobre os mesmos bytes usados; versão mais antiga é recusada.
7. Permissão mínima: pedir só o que cada função usa (permissões do aparelho, sites no manifesto da extensão, componente exposto). Curinga amplo é falha.
8. Tráfego sempre cifrado, sem exceção geral na rede.

## Como construir

- Ao serviço só vai o dado que a função em uso precisa e o aparelho não resolve sozinho; o que a pessoa visita, abre ou digita não sai por conveniência.
- Arquivo temporário criado pelo sistema, nome imprevisível, permissão só do dono. Abra uma vez, confira dono e tipo no descritor aberto, sem seguir atalho (symlink).
- Pasta exportada ou empacotada: só arquivo comum, sem seguir atalho. Em planilha exportada, texto de fora nunca vira fórmula.
- Endereço próprio (deep link) nunca muda estado nem conclui login sem sessão e vínculo de uso único.
- Tela web embutida: navegação em lista fechada, ponte mínima, isolamento ligado; confira a origem em cada chamada.
- Porta local: só na própria máquina, com `Host` conferido e prova de identidade.
- Ao sair ou trocar de conta, apague cache, banco local, notificações e dados da tela embutida; tokens fora de cópias de segurança.
- Código nativo: confira tamanho antes de alocar e copiar; um único responsável por liberar.
- Texto externo nunca é formato de impressão. Biblioteca só de pasta que outros não gravam.

## Como provar

Teste antes: reprova sem a proteção, passa com ela.

- Arquivo com nome `; comando` ou `--opcao`: texto ou recusa.
- Entrada truncada, enorme, com tamanho mentiroso ou caminho `../`: recusada.
- Link próprio forjado, repetido ou vencido: sem efeito.
- Outro processo chama a operação protegida: recusado.
- Atualização adulterada: não instala.
- Pacote: só permissões usadas, sem exceção de tráfego.
- Atalho para fora na pasta exportada: não entra.
- Rede observada: só sai dado da função.
- Pacote final sem segredos; cofre indisponível: nada em texto puro.

## Erros comuns

- Biometria que só devolve "sim", sem liberar chave, ou que vale após novo dedo cadastrado.
- Dado sensível em notificação, área de transferência ou captura de tela.
