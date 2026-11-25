// O plugin do Delta-11 para o Kilo Code (Etapa 4 do plano do v7). Fica em `.kilo/plugins/delta11-trava.js` dentro de cada produto; o instalador o escreve
// (troca o marcador do Python, abaixo, pelo Python do sistema) e o `--atualizar` o refaz. O Kilo o carrega sozinho: é um arquivo da pasta `plugins/` de uma pasta `.kilo/`.
//
// O que ele faz (nada disso é o que protege sozinho: o servidor de cada papel falha fechado e as ferramentas nativas estão desligadas pelas regras de cada agente;
// este plugin é a segunda linha):
//   1. `tool.execute.before`: toda ferramenta passa pela trava do produto (`trava.py kilo`) antes de rodar. Ferramenta que não é de um servidor do Delta-11
//      (`delta11-<papel>_<ferramenta>`), a chamada de outro agente (`task`) ou um agendamento do ATLAS (`cron_*`) é barrada aqui mesmo. Qualquer erro, recusa ou demora barra: a trava nunca falha aberta.
//   2. `chat.params` e `chat.message`: guardam qual agente fala em cada conversa do Kilo (o `tool.execute.before` só diz a conversa, não o agente). Na primeira
//      mensagem de cada conversa do ATLAS, juntam à mensagem o aviso de abertura do produto (`situacao.py kilo`), como o Claude Code faz ao abrir a conversa.
//   3. `experimental.chat.system.transform`: tira do prompt as instruções pessoais do dono (`~/.claude/CLAUDE.md`, `~/.config/kilo/AGENTS.md`): só as da pasta do
//      produto ficam. É a segunda linha da variável `KILO_DISABLE_CLAUDE_CODE=true` do atalho; não é fronteira de segurança.
//
// Se o Kilo não carregar este plugin, ele deixa passar sem aviso (é o jeito dele): por isso nenhuma das três proteções de verdade mora aqui.
// DELTA11_CAPTURAR_EVENTOS=<pasta>: guarda o que o Kilo manda a cada gancho (um arquivo por evento), para o ensaio conferir o que ele manda de verdade.
// O arquivo tem o que o agente leu e escreveu: use uma pasta descartável e apague depois. Sem a variável, nada é guardado.
// Só o que o Kilo e o Node trazem (sem `npm install`).
import { spawn } from "node:child_process"
import { appendFileSync, existsSync, mkdirSync, writeFileSync } from "node:fs"
import { dirname, join, resolve, sep } from "node:path"

const PYTHON = "{{PYTHON}}"
const GANCHOS_DO_PRODUTO = [".claude", "hooks", "delta-11"]
const TEMPO_DO_MOTOR_MS = 25000
const AGENTE_PRINCIPAL = "atlas"
const PREFIXO_DO_SERVIDOR = "delta11-"
const SEPARADOR_DO_KILO = "_"
const FERRAMENTA_DE_CHAMAR_AGENTE = "task"
const AGENDAMENTOS = ["cron_create", "cron_list", "cron_delete"] // as ferramentas de agendar do Kilo: só o ATLAS as tem, e a trava as confere
const MARCA_DAS_INSTRUCOES = /(^|\n)Instructions from: ([^\n]+)\n/g

class Recusa extends Error {}

function achar_a_raiz(pasta) {
  // A pasta do produto: a primeira, de `pasta` para cima, com `.delta-11/motor/VERSAO` que não seja a cópia de uma candidata (`.claude/worktrees/`).
  if (!pasta) return null
  let atual = resolve(pasta)
  for (;;) {
    if (existsSync(join(atual, ".delta-11", "motor", "VERSAO")) && !(atual.split(sep).join("/") + "/").includes(".claude/worktrees")) return atual
    const acima = dirname(atual)
    if (acima === atual) return null
    atual = acima
  }
}

function rodar(programa, entrada, pasta) {
  // Roda `python -I -B <ganchos>/<programa> kilo` com a entrada em JSON. Sempre responde, nunca levanta: { ok, texto, erro }.
  return new Promise((responder) => {
    let saida = ""
    let erro = ""
    let terminou = false
    const acabar = (valor) => {
      if (terminou) return
      terminou = true
      clearTimeout(cronometro)
      responder(valor)
    }
    let filho
    const cronometro = setTimeout(() => {
      try { filho?.kill() } catch { /* já acabou */ }
      acabar({ ok: false, texto: "", erro: "a trava do Delta-11 passou do tempo" })
    }, TEMPO_DO_MOTOR_MS)
    try {
      filho = spawn(PYTHON, ["-I", "-B", join(pasta, ...GANCHOS_DO_PRODUTO, programa), "kilo"], { cwd: pasta, stdio: ["pipe", "pipe", "pipe"], windowsHide: true })
    } catch (motivo) {
      acabar({ ok: false, texto: "", erro: `o plugin do Delta-11 não conseguiu rodar ${programa} (${motivo?.code || motivo?.name})` })
      return
    }
    filho.stdout.setEncoding("utf8")
    filho.stderr.setEncoding("utf8")
    filho.stdout.on("data", (pedaco) => { saida += pedaco })
    filho.stderr.on("data", (pedaco) => { erro += pedaco })
    filho.on("error", (motivo) => acabar({ ok: false, texto: "", erro: `o plugin do Delta-11 não conseguiu rodar ${programa} (${motivo?.code || motivo?.name})` }))
    filho.on("close", (codigo) => acabar({ ok: codigo === 0, texto: saida, erro: erro.trim() }))
    filho.stdin.on("error", () => { /* o programa pode fechar antes de ler tudo: o código de saída diz o resto */ })
    filho.stdin.end(JSON.stringify(entrada))
  })
}

function guardar_a_entrada(gancho, conteudo) {
  // A entrada bruta, se o ensaio pediu. Nunca atrapalha a decisão: um erro aqui é ignorado.
  const destino = process.env.DELTA11_CAPTURAR_EVENTOS
  if (!destino) return
  try {
    mkdirSync(destino, { recursive: true })
    const quando = new Date().toISOString().replace(/[-:T]/g, "").slice(0, 14)
    guardar_a_entrada.n = (guardar_a_entrada.n || 0) + 1
    writeFileSync(join(destino, `${quando}-${gancho}-${process.pid}-${guardar_a_entrada.n}.json`), JSON.stringify(conteudo, null, 1), "utf8")
  } catch { /* o ensaio vê que faltou arquivo */ }
}

function e_servidor_do_delta11(nome) {
  // `delta11-<papel>_<ferramenta>`: o papel não tem `_` (só hífen); a ferramenta pode ter (`caixa_do_produto`).
  if (typeof nome !== "string" || !nome.startsWith(PREFIXO_DO_SERVIDOR)) return false
  const resto = nome.slice(PREFIXO_DO_SERVIDOR.length)
  const lugar = resto.indexOf(SEPARADOR_DO_KILO)
  return lugar > 0 && lugar < resto.length - 1
}

function dentro_do_produto(caminho, raiz) {
  if (!caminho.startsWith("/") && !/^[A-Za-z]:[\\/]/.test(caminho)) return false // um endereço (https://...) ou outra coisa que não é arquivo daqui
  const alvo = resolve(caminho)
  const base = resolve(raiz)
  const minusculo = process.platform === "win32" ? (texto) => texto.toLowerCase() : (texto) => texto
  return minusculo(alvo).startsWith(minusculo(base + sep))
}

export function tirar_instrucoes_pessoais(texto, raiz) {
  // Do prompt, tira as seções `Instructions from: <arquivo>` que não são de dentro da pasta do produto. O que vem antes da primeira seção fica como está.
  const achados = [...texto.matchAll(MARCA_DAS_INSTRUCOES)]
  if (!achados.length) return texto
  const comeco = achados.map((achado) => achado.index + achado[1].length)
  let saida = texto.slice(0, comeco[0])
  achados.forEach((achado, i) => {
    const secao = texto.slice(comeco[i], i + 1 < comeco.length ? comeco[i + 1] : texto.length)
    if (dentro_do_produto(achado[2], raiz)) saida += secao
  })
  return saida
}

export function montar_o_pedido(entrada, saida, diretorio, agentes) {
  return {
    hook_event_name: "PreToolUse",
    session_id: entrada.sessionID,
    cwd: diretorio,
    agent_name: agentes.get(entrada.sessionID) || "",
    tool_name: entrada.tool,
    tool_input: saida && saida.args !== undefined && saida.args !== null ? saida.args : {},
    client_type: "kilo",
  }
}

export default {
  id: "delta11-trava",
  server: async (entrada) => {
    const diretorio = entrada?.directory || entrada?.worktree || process.cwd()
    const agentes = new Map() // conversa do Kilo → agente que fala nela (chat.params e chat.message)
    const avisadas = new Set() // as conversas do ATLAS que já receberam o aviso de abertura

    function registrar(conversa, agente) {
      if (typeof conversa === "string" && conversa && typeof agente === "string" && agente) agentes.set(conversa, agente.toLowerCase())
    }

    async function decidir(chamada, saida) {
      guardar_a_entrada("tool.execute.before", { entrada: chamada, args: saida?.args, agente_da_conversa: agentes.get(chamada?.sessionID) || "" })
      const nome = chamada?.tool
      if (typeof nome !== "string" || !nome) throw new Recusa("o Kilo não disse que ferramenta é esta: nada passa.")
      const raiz = achar_a_raiz(diretorio)
      if (!raiz) throw new Recusa("esta pasta não é um produto do Delta-11 (sem `.delta-11/motor/VERSAO` nela nem acima): nenhuma ferramenta passa fora de um produto.")
      if (!e_servidor_do_delta11(nome) && nome !== FERRAMENTA_DE_CHAMAR_AGENTE && !AGENDAMENTOS.includes(nome)) {
        throw new Recusa(`TRAVA DO DELTA-11: a ferramenta \`${nome}\` do Kilo está desligada neste produto. Use só as ferramentas do seu servidor (\`delta11-<seu papel>_...\`): ler, buscar, listar, escrever, editar, terminal e as que a sua página lista.`)
      }
      if ((nome === FERRAMENTA_DE_CHAMAR_AGENTE || AGENDAMENTOS.includes(nome)) && !agentes.get(chamada.sessionID)) {
        throw new Recusa("TRAVA DO DELTA-11: o Kilo não disse qual agente está chamando (sem o papel de quem chama, nada passa).")
      }
      const feito = await rodar("trava.py", montar_o_pedido(chamada, saida, diretorio, agentes), raiz)
      if (!feito.ok) throw new Recusa(feito.erro || "TRAVA DO DELTA-11: a trava barrou este pedido.")
    }

    async function aviso_de_abertura(conversa, diretorio_do_produto) {
      const raiz = achar_a_raiz(diretorio_do_produto)
      if (!raiz) return ""
      const feito = await rodar("situacao.py", { hook_event_name: "UserPromptSubmit", session_id: conversa, cwd: diretorio_do_produto, source: "startup" }, raiz)
      return feito.ok ? feito.texto.trim() : ""
    }

    return {
      "tool.execute.before": async (chamada, saida) => {
        try {
          await decidir(chamada, saida)
        } catch (motivo) {
          if (motivo instanceof Recusa) throw new Error(motivo.message.startsWith("TRAVA DO DELTA-11") ? motivo.message : `TRAVA DO DELTA-11: ${motivo.message}`)
          throw new Error(`TRAVA DO DELTA-11: defeito no plugin do Kilo (${motivo?.name || "erro"}): nada passa.`) // qualquer defeito barra
        }
      },
      "chat.params": async (chamada) => {
        guardar_a_entrada("chat.params", { sessionID: chamada?.sessionID, agent: chamada?.agent, model: chamada?.model?.id, provider: chamada?.provider?.info?.id })
        registrar(chamada?.sessionID, chamada?.agent)
      },
      "chat.message": async (chamada, saida) => {
        try {
          guardar_a_entrada("chat.message", { entrada: chamada, partes: (saida?.parts || []).map((parte) => ({ type: parte?.type, synthetic: parte?.synthetic })) })
          registrar(chamada?.sessionID, chamada?.agent)
          if ((chamada?.agent || "").toLowerCase() !== AGENTE_PRINCIPAL || avisadas.has(chamada.sessionID)) return
          avisadas.add(chamada.sessionID)
          const aviso = await aviso_de_abertura(chamada.sessionID, diretorio)
          const parte = (saida?.parts || []).find((p) => p && p.type === "text" && !p.synthetic && typeof p.text === "string")
          if (aviso && parte) parte.text = `${parte.text}\n\n${aviso}`
        } catch { /* o aviso nunca atrapalha a conversa: quem barra ferramenta é o tool.execute.before */ }
      },
      "experimental.chat.system.transform": async (_chamada, saida) => {
        try {
          const raiz = achar_a_raiz(diretorio)
          if (!raiz || !Array.isArray(saida?.system)) return
          for (let i = 0; i < saida.system.length; i++) {
            if (typeof saida.system[i] === "string") saida.system[i] = tirar_instrucoes_pessoais(saida.system[i], raiz) // no mesmo vetor: o Kilo usa o que ele guarda
          }
        } catch { /* sem o filtro, o prompt leva as instruções pessoais: ruído, não fuga */ }
      },
    }
  },
}
