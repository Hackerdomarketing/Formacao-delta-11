# O Delta-11 v7 no Windows — o guia do aluno

Este guia leva você do zero até a primeira conversa com o ATLAS num computador com Windows. O Delta-11 v7 roda **direto no
Windows**, sem nenhum Linux por dentro. O programa que abre o seu produto e vira o ATLAS é o **Claude Code**
(no terminal ou no VS Code).

**Onde isto foi provado:** numa máquina Windows do GitHub (Windows Server 2025), em 2026-12-03, com a v7.1.4. Lá passou a
bateria inteira de testes do Delta-11, incluindo a instalação de verdade numa pasta com espaço e acento, a trava, a esteira e o
terminal dos agentes dentro do cercado. Ainda falta a prova num Windows 11 com uma conversa de verdade com o ATLAS. Quem já usa o
Delta-11 v6.4.1 no Windows pode continuar nela: ela está congelada no ramo `v6` da Formação (na pasta da Formação, `git fetch` e
depois `git switch v6`).

---

## O que você precisa antes

| Peça | Versão | Para que serve |
|---|---|---|
| Windows | 11 atualizado (recomendado) | o sistema |
| Git para Windows | qualquer recente | guarda a história do seu produto (cada mudança aprovada vira um registro) |
| Python | 3.9 ou mais nova | o programa em que a trava e o instalador do Delta-11 são escritos |
| Node.js | 22.12 ou mais nova (a 24 é a recomendada) | o programa que roda o "cercado" (explicado abaixo) |
| Claude Code | 2.1.310 ou mais nova | o programa de agentes. |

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
(Tanto faz o Python ficar só para você ou para todos os usuários: se ele ficar dentro da sua pasta de usuário, o instalador do
Delta-11 deixa a conta do cercado ler a pasta do Python, e só ela.)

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

**Se você ainda não tem a pasta da Formação**, baixe-a como o curso ensina e coloque-a em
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

**Deixe o computador ligado e a conversa aberta enquanto uma camada anda.**

---

## Parte 5 — A sua IA: pela assinatura ou pela chave

A IA do Delta-11 é o Claude. Ao entrar no Claude Code, escolha a conta do Claude (a assinatura [o plano mensal que você
assina no site]) ou a conta do Console da Anthropic (a chave da API [uma senha que cobra por uso]). Não precisa de mais nada.

---

## Atualizar

Quando sair uma versão nova da Formação, o próprio Delta-11 avisa: ao abrir a conversa num produto, o ATLAS conta que há versão nova
e pergunta se pode atualizar. Responda **pode**. Ele atualiza todos os projetos com o Delta-11 neste computador sem você digitar nada
(leva vários minutos e continua sozinho, mesmo que a conversa feche). No fim, feche a conversa e abra de novo.

Se preferir fazer à mão, no PowerShell:

```powershell
cd "$HOME\Documents\VSCODE\Formacao-delta-11"
git pull
python -B "$HOME\Documents\VSCODE\Formacao-delta-11\v7\03-motor\ferramentas\instalar.py" --atualizar "$HOME\projetos\meu-produto"
```

O `sincronizar.sh` do v6 **não** atualiza produtos do v7.

As bibliotecas que os produtos usam ficam guardadas uma vez só, numa pasta dentro da sua pasta pessoal chamada
`.delta-11-armazem-de-bibliotecas` (por exemplo `C:\Users\seu-nome\.delta-11-armazem-de-bibliotecas`). Ela se enche sozinha, só com o que
cada produto pede. Se você a apagar, nada quebra: as bibliotecas são baixadas de novo quando um produto precisar (com internet).

---

## O que é diferente do Mac

- **A proteção:** no Mac, o Claude Code traz a caixa de areia dele; no Windows, os agentes trabalham pelas ferramentas do
  Delta-11, dentro do cercado. A trava, os 18 agentes, as regras, a esteira e a Luz são os mesmos.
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
| um teste fala do "Modo de Desenvolvedor" ou do erro 1314 | não precisa ligar nada: o teste que cria um atalho é pulado nesse caso (sem esse modo, o agente também não consegue criar atalhos) |
| um agente diz `EPERM`, "Acesso negado" ou "dubious ownership" ao rodar o Node, o Python ou o git | rode o instalador de novo: ele dá à conta do cercado a leitura das pastas desses programas e do caminho até o produto (nunca a sua pasta de usuário inteira). Se continuar, ponha o produto numa pasta fora da sua pasta de usuário, por exemplo `C:\Projetos` |
| o primeiro comando de um agente demora muitos minutos | rode o instalador de novo (a versão nova tira da lista o que o Windows já fecha sozinho, e o cercado começa depressa). As marcas que ficaram nas pastas de antes não fazem mal e não precisam ser apagadas |
| "não é reconhecido como nome de cmdlet" | o programa daquele comando não foi instalado, ou o PowerShell foi aberto antes da instalação: feche, abra de novo e confira (Parte 1, passo 6) |

O manual técnico do v7 (para quem mantém o Delta-11) é `v7/03-motor/LEIA-ME.md`.
