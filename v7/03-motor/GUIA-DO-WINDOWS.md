# O Delta-11 v7 no Windows — o guia do aluno

Este guia leva você do zero até a primeira conversa com o ATLAS num computador com Windows. O Delta-11 v7 roda **direto no
Windows**, sem nenhum Linux por dentro. Qualquer um destes programas abre o seu produto e vira o ATLAS: o **Claude Code**
(no terminal ou no VS Code), o **Codex**, o **Kimi Code** e o **Kilo Code**. O **MiniMax** também entra direto, sem o Claude Code:
pelo Codex, com o MiniMax como cérebro (Parte 4).

**Onde isto foi provado:** numa máquina Windows do GitHub (Windows Server 2025), em 2026-11-20. Lá passaram os 15 grupos
de testes do Delta-11, incluindo a instalação de verdade, a trava e a esteira. Quem já usa o Delta-11 v6.4.1 no Windows continua nele sem mudar nada: o v7
é outro sistema, na pasta `v7/`, e os dois não se misturam.

---

## O que você precisa antes

| Peça | Versão | Para que serve |
|---|---|---|
| Windows | 11 atualizado (recomendado) | o sistema |
| Git para Windows | qualquer recente | guarda a história do seu produto (cada mudança aprovada vira um registro) |
| Python | 3.9 ou mais nova | o programa em que a trava e o instalador do Delta-11 são escritos |
| Node.js | 22.12 ou mais nova (a 24 é a recomendada) | o programa que roda o "cercado" (explicado abaixo) |
| Claude Code | 2.1.310 ou mais nova | o programa de agentes. Também valem o Codex 0.170.0+, o Kimi Code 2.6.3+ e o Kilo Code 7.8.27+ |

**O cercado** [um programa da Anthropic que prende os agentes numa área do computador: eles trabalham na pasta do produto
e não conseguem mexer nas suas senhas, nos seus arquivos pessoais nem na proteção do próprio Delta-11 — como um canteiro de
obra cercado, onde a equipe trabalha à vontade dentro e não sai para a rua]. O instalador do Delta-11 o instala para você,
perguntando antes.

---

## Parte 1 — Instalar os programas (uma vez só)

**Passo 1: abrir o PowerShell.**
Aperte a tecla com o símbolo do Windows (no canto de baixo, à esquerda do teclado), digite `PowerShell` e aperte Enter.
Abre uma janela escura com uma linha que começa com `PS C:\Users\` e o seu nome. É nela que você vai digitar os comandos
deste guia. Para colar um comando nela, clique com o botão direito do mouse dentro da janela.

**Passo 2: instalar o Git para Windows.**
No navegador, entre em `git-scm.com/downloads/win` e clique no primeiro link de download. Abra o arquivo baixado e vá
clicando em **Next** (Avançar) até o fim, sem mudar nada. No fim, clique em **Finish**.

**Passo 3: instalar o Python.**
Entre em `python.org/downloads` e clique no botão amarelo **Download Python**. Abra o arquivo baixado.
**Antes de clicar em instalar, marque a caixinha "Add python.exe to PATH"**, na parte de baixo da janela. Depois clique em
**Install Now** e espere a barra verde terminar.

**Passo 4: instalar o Node.js.**
Entre em `nodejs.org` e clique no botão verde da versão marcada **LTS**. Abra o arquivo baixado e vá clicando em **Next**
até o fim.

**Passo 5: instalar o Claude Code.**
**Feche o PowerShell e abra de novo** (assim ele enxerga o que você acabou de instalar). Cole e aperte Enter:

```powershell
irm https://claude.ai/install.ps1 | iex
```

Aparecem algumas linhas de texto e, no fim, uma frase dizendo que o Claude Code foi instalado. Não precisa ser
administrador. (Este é o comando oficial: https://code.claude.com/docs/en/setup.)

**Passo 6: conferir.** Feche e abra o PowerShell mais uma vez e digite, um de cada vez:

```powershell
git --version
python --version
node --version
claude --version
```

Cada um responde com um número de versão. Se algum responder "não é reconhecido", o programa dele não foi instalado:
volte ao passo daquele programa.

---

## Parte 2 — Ter a Formação no computador

**Se você ainda não tem a pasta da Formação**, baixe-a como o curso ensina (é a mesma pasta do v6.4.1) e coloque-a em
`Documentos\VSCODE`, com o nome `Formacao-delta-11`.

**Se você já tem**, só traga a versão nova:

```powershell
cd "$HOME\Documents\VSCODE\Formacao-delta-11"
git pull
```

Se a sua pasta da Formação estiver em outro lugar, troque o caminho nos comandos deste guia.

---

## Parte 3 — Criar o seu produto

Escolha uma pasta só para o produto (ela pode ainda não existir). Neste exemplo, `projetos\meu-produto` dentro da sua pasta
pessoal. Cole no PowerShell:

```powershell
python -B "$HOME\Documents\VSCODE\Formacao-delta-11\v7\03-motor\ferramentas\instalar.py" "$HOME\projetos\meu-produto"
```

O instalador confere o computador antes de mexer em qualquer coisa, e pode fazer duas perguntas. Responda digitando `s` e
apertando Enter:

1. **"O Delta-11 precisa instalar o cercado da Anthropic… Posso instalar?"** Ele instala o cercado (leva um ou dois minutos).
2. **"O Windows vai pedir a sua senha de dono do computador uma vez…"** Só aparece se o Windows precisar criar a conta do
   cercado (a área onde os agentes trabalham, sem acesso às suas senhas). Depois do `s`, **o Windows abre uma janela
   perguntando se você permite a alteração**: clique em **Sim** e, se ele pedir, digite a senha com que você entra no
   computador. Isso acontece uma vez só por computador.

Depois, o instalador faz um **teste de verdade do cercado**: tenta, de dentro dele, mexer em lugares proibidos, e só segue se
o cercado segurar. No fim aparece uma linha começando com **`OK — Delta-11 v7 instalado em`**, seguida de alguns **avisos**
(leia; eles dizem o que falta fazer para cada programa).

---

## Parte 4 — Abrir o produto e conversar com o ATLAS

Escolha **um** programa (pode usar outros depois, no mesmo produto).

**Com o Claude Code, no VS Code:** abra o VS Code, clique em **File** (Arquivo) → **Open Folder** (Abrir Pasta) e escolha a
pasta do produto. Abra o painel do Claude (o ícone do Claude na barra da esquerda). Na primeira vez ele pergunta se você
confia na pasta: aceite. Quem responde é o ATLAS.

**Com o Claude Code, no terminal:**

```powershell
cd "$HOME\projetos\meu-produto"
claude
```

Na primeira vez ele pergunta se você confia na pasta: escolha a opção de confiar. O ATLAS se apresenta.

**Com o Codex** (0.170.0 ou mais nova): siga os passos que o instalador mostrou para o Codex (ele diz como confiar na pasta
do produto) e abra o `codex` dentro da pasta. Ele entra pela sua assinatura do ChatGPT ou pela chave da OpenAI (Parte 5).

**Com o Kimi Code** (2.6.3 ou mais nova): o Delta-11 usa uma "casa" própria para o Kimi, separada das suas configurações
pessoais. Na primeira vez, entre no Kimi nessa casa, de um destes dois jeitos:
- **pela assinatura** (o plano de membro do Kimi Code): o navegador abre na página de login.

  ```powershell
  $env:KIMI_CODE_HOME = "$HOME\.delta-11\kimi"; kimi login
  ```

- **pela chave da API** (a plataforma da Moonshot, paga por uso): abra o atalho `.\delta11-kimi.cmd`, digite `/login` e escolha
  "Kimi Platform (API key · platform.kimi.ai)". Cole a chave quando ele pedir. Ela fica guardada na casa do Kimi, fora do produto.

Depois, sempre abra o produto pelo atalho da pasta: `.\delta11-kimi.cmd`. Abrir o `kimi` solto abre **sem** a trava do
Delta-11.

**Com o Kilo Code** (7.8.27 ou mais nova): abra pelo atalho da pasta, `.\delta11-kilo.cmd`. Na primeira vez, digite `/connect`,
escolha a IA que vai usar e cole a chave dela (a chave fica na casa do Kilo, nunca no produto).

**Com o MiniMax direto, sem o Claude Code** (pelo Codex 0.170.0 ou mais nova, com o MiniMax como cérebro): o Delta-11 usa uma
"casa" própria do Codex para o MiniMax, separada do seu Codex normal. Precisa de três coisas:
1. A IA do produto ser o MiniMax: `--ia minimax-assinatura` (a assinatura) ou `--ia minimax-api` (a chave paga por uso) no
   comando da Parte 3, ou a troca de IA da Parte 5.
2. A chave do MiniMax no arquivo de chaves do Delta-11 (Parte 5).
3. Abrir pelo atalho da pasta: `.\delta11-minimax.cmd`. Na primeira vez, responda que confia na pasta e digite `/hooks` para
   aprovar os vigias que aparecem como novos (a casa do MiniMax guarda isso à parte do seu Codex normal).

Abrir o `codex` solto abre com a sua configuração pessoal, **sem** o MiniMax.

Ao abrir, o Codex mostra um aviso em inglês, "Model metadata for `MiniMax-M3.1-Flash` not found". Ele está dizendo que não
conhece a ficha do modelo do MiniMax e vai usar valores padrão. É esperado: pode seguir.

**Deixe o computador ligado e a conversa aberta enquanto uma camada anda.**

---

## Parte 5 — Escolha a sua IA: pela assinatura ou pela chave

Toda IA entra no Delta-11 de **dois jeitos**. Escolha o que combina com o que você já paga:
- **Pela assinatura** [o plano mensal que você assina no site da empresa]: o uso sai da cota do plano.
- **Pela chave da API** [uma senha da empresa da IA que cobra por uso, do saldo que você põe lá].

**Quando o próprio programa guarda o login, é só entrar nele.** Cada programa já oferece os dois jeitos no login dele:
- **Claude Code:** ao entrar, escolha a conta do Claude (a assinatura) ou a conta do Console da Anthropic (a chave da API).
  Esse é o padrão do Delta-11: não precisa de mais nada.
- **Codex:** `codex login` (a assinatura do ChatGPT) ou `codex login --with-api-key` (a chave da OpenAI; cole quando ele pedir).
- **Kimi Code:** `kimi login` (a assinatura) ou o `/login` de dentro do programa, opção "Kimi Platform" (a chave). Veja a Parte 4.

**Quando a IA de uma empresa roda dentro do Claude Code** (ou o MiniMax pelo atalho `delta11-minimax`, Parte 4), o Delta-11
entrega a chave dela. Ponha `--ia` e o perfil no
fim do comando da Parte 3 (por exemplo, `--ia minimax-assinatura`):

| IA | Pela assinatura | Pela chave da API |
|---|---|---|
| **MiniMax** | `--ia minimax-assinatura`: a chave do plano (começa com `sk-cp-`), com o nome `ASSINATURA_MINIMAX` | `--ia minimax-api`: a chave paga por uso (começa com `sk-api-`), com o nome `API_MINIMAX` |
| **Kimi** | `--ia kimi-assinatura`: a chave de membro do Kimi Code, com o nome `ASSINATURA_KIMI` | `--ia kimi-api`: a chave da plataforma da Moonshot, com o nome `API_KIMI_K` |
| **GLM** (Z.ai) | `--ia glm-assinatura`: a chave do GLM Coding Plan, com o nome `API_GLM` | (a documentação da Z.ai não mostra um jeito de a chave paga por uso entrar no Claude Code) |
| **DeepSeek** | (a DeepSeek não vende assinatura) | `--ia deepseek-api`, com o nome `API_DEEPSEEK` |
| **Outra IA** | — | `--ia gateway`, com o endereço e os modelos dela (o instalador explica) e o nome `API_GATEWAY` |

**Onde se cria a chave do plano:** no site da empresa, na área do plano. No MiniMax, em platform.minimax.io (M Plan →
criar a chave). No Kimi, no Console do Kimi Code ("Create API Key"). No GLM, em "Personal Coding Plan". A chave do plano é
diferente da chave paga por uso: uma não serve no lugar da outra.

**Onde a chave fica: o arquivo de chaves do Delta-11.** É um arquivo como o `.env` dos projetos, mas **fora** dos produtos,
na pasta do Delta-11 do seu computador: `%USERPROFILE%\.delta-11\chaves-das-ias.env`. Uma linha por chave, com o nome da tabela:

```
ASSINATURA_MINIMAX=sk-cp-...
```

Os agentes não conseguem ler essa pasta: a trava do Delta-11 a esconde deles. Para não abrir o arquivo à mão, você também
pode colar este comando (troque `ASSINATURA_MINIMAX` pelo nome da tabela). Ele pede a chave **sem mostrar o que você
digita**: cole e aperte Enter, mesmo sem ver nada aparecer.

```powershell
python -B "$HOME\Documents\VSCODE\Formacao-delta-11\v7\03-motor\ferramentas\chave-do-cofre.py" --guardar ASSINATURA_MINIMAX
```

**Trocar a IA de um produto que já existe:**

```powershell
python -B "$HOME\Documents\VSCODE\Formacao-delta-11\v7\03-motor\ferramentas\trocar-ia.py" "$HOME\projetos\meu-produto" minimax-assinatura
```

Depois, feche e abra a conversa do Claude na pasta (no terminal ou no VS Code: os dois leem a mesma escolha).

**Bom saber:**
- Com outra IA, a qualidade do trabalho é a da IA escolhida. O Delta-11 garante a trava, a esteira e o processo.
- Com outra IA no Claude Code, os conectores do claude.ai (os serviços ligados à sua conta do Claude) não carregam.
- O MiniMax diz que o plano dele é para uso individual e interativo, e uma camada longa trabalhando sozinha fica no limite
  dessa frase. Para uso em produção [um serviço rodando para clientes], ele recomenda a chave paga por uso.
- Os nomes antigos dos perfis (`minimax`, `kimi`, `glm`, `deepseek`) continuam valendo nos produtos criados antes.

---

## Atualizar

Quando sair uma versão nova da Formação:

```powershell
cd "$HOME\Documents\VSCODE\Formacao-delta-11"
git pull
python -B "$HOME\Documents\VSCODE\Formacao-delta-11\v7\03-motor\ferramentas\instalar.py" --atualizar "$HOME\projetos\meu-produto"
```

O `sincronizar.sh` do v6 **não** atualiza produtos do v7.

---

## O que é diferente do Mac

- **A proteção:** no Mac, o Claude Code traz a caixa de areia dele; no Windows, os agentes trabalham pelas ferramentas do
  Delta-11, dentro do cercado. A trava, os 16 agentes, as regras, a esteira e a Luz são os mesmos.
- **O ATLAS mexendo nos outros programas do computador** (computer use) é só do Mac. No Windows ele vê o que você cola na
  conversa, os arquivos de `referencias/`, pesquisa na internet e, com o navegador ligado (`/chrome` no Claude Code, ou
  `@browser` no VS Code), olha sites com você.
- **Um dono por computador:** a conta do cercado é uma só por computador. Se outro usuário do Windows já usa o Delta-11, o
  instalador avisa.

---

## Quando algo dá errado

As conferências do Windows (o Node, o Claude Code e o cercado) vêm antes de tudo: se uma delas não passa, o instalador para
**antes** de mexer na pasta. Ele diz o motivo numa linha que começa com `ERRO:` e termina com "Nada foi instalado."

| A mensagem diz | O que fazer |
|---|---|
| falta o Node.js, ou o Node.js é velho | instale a versão LTS em `nodejs.org` (Parte 1, passo 4), feche e abra o PowerShell e rode o instalador de novo |
| o Claude Code é velho | rode de novo o comando do passo 5 da Parte 1 |
| sem o cercado (ou sem a autorização do dono) o Delta-11 não instala | rode de novo e responda `s` às perguntas; na janela do Windows, clique em **Sim** |
| o cercado deste computador não segurou o teste de verdade | o Delta-11 não instala com um cercado que não funciona. Atualize o Windows (Configurações → Windows Update), reinicie e tente de novo |
| não achei a chave do … (entrada …), ou "Falta a chave do MiniMax" | a linha com esse nome falta no arquivo de chaves: ponha-a (Parte 5) e rode de novo |
| A IA deste produto não é o MiniMax, e o atalho delta11-minimax só abre com ele | troque a IA do produto para `minimax-assinatura` ou `minimax-api` (Parte 5, "Trocar a IA") e abra o atalho de novo |
| O Codex deste computador é antigo demais | atualize-o: `npm install -g @openai/codex@latest`, feche e abra o PowerShell e abra o atalho de novo |
| "não é reconhecido como nome de cmdlet" | o programa daquele comando não foi instalado, ou o PowerShell foi aberto antes da instalação: feche, abra de novo e confira (Parte 1, passo 6) |

O manual técnico do v7 (para quem mantém o Delta-11) é `v7/03-motor/LEIA-ME.md`.
