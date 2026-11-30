# Camada 2 do Delta-11 v7 — Regras (o container)

> Plano de construção desta camada, para quem mantém o Delta-11. Não é regra: as regras que valem estão só em `fontes/` (e nas páginas montadas a partir delas).

**Lê:** `v7/01-estado-camada-1.md` (selo da Camada 1) e a Luz.
**Fruto desta camada:** coesão — um agente novo, lendo só a página do papel dele, sabe o que faz, o que não faz e contra qual colega existe; cada regra está escrita em um lugar só.

## Inimigos desta camada (escritos antes de começar)
- **De fase (o maior risco):** reescrever a v6 inteira em formato novo. Sinal: regras longas, lista de NUNCAs, cópia de protocolos antigos. Defesa: regra curta, sem lista de NUNCAs e sem copiar protocolo antigo.
- **De dependência:** a Luz pede "o humano só em 3 momentos"; se alguma regra criar outro ponto de chamada, rachou a Camada 1.
- **De contexto:** escrever pensando no Claude que constrói, e não no agente que vai ler. Defesa: cada papel lê só a página dele, montada para ser legível sem o resto (tamanho: `pagina_papel_max`).
- **De continuidade:** "já está bom, vamos para o coração". Defesa: o selo só sai depois do teste do agente novo e do Destruidor.

## Entregáveis (a versão 1 está em `registro/versao-1/`)
1. `fontes/` — cada regra num lugar só: o núcleo comum, os valores (únicos números), as camadas, as travas, o funcionamento, o dono e as decisões, a carga de cada papel, os territórios, o bloco comum dos Construtores, as leis do processo, os princípios, e uma fonte por papel (`fontes/papeis/`).
1b. `modelos/` — o que vai no brief de quem o usa: o teste do fruto de cada camada, as leis do produto, o modelo da Luz e o guia dos tipos de software.
2. `paginas/` — a página de cada papel, montada por `ferramentas/gerar-paginas.py`; nunca editada à mão.
3. `ferramentas/conferir-regras.py` — o vigia; `ferramentas/testar-vigia.py` — o pulso dele; `ferramentas/ganchos/pre-commit` — roda os dois a cada commit.

## Teste do fruto (selo mecânico desta camada)
- **Agente novo (cold start):** lê só a página do seu papel em `paginas/` e responde às 4 perguntas de fronteira — (1) o que você faz? (2) o que você não faz? (3) contra qual colega você existe? (4) para quem vai o seu resultado? — e às situações do teste. Tem que bater com o texto, sem buscar nada fora da página. As situações e as respostas esperadas são escritas pelo Destruidor (nunca por quem construiu), num arquivo que só o Selador abre; o Selador as aplica a agentes novos.
- **Destruidor:** lê todas as fontes e procura: regra em dois lugares; contradição; caso que as regras não cobrem; ponto extra de chamada ao dono; nome de projeto; regra que é texto mas devia ser lei; e tenta burlar o vigia.
- **Vigia:** `conferir-regras.py` dá OK e `testar-vigia.py` dá PULSO OK.
- Achou algo → corrige dentro da camada → testa de novo. Só então o Selador independente e o arquivo de estado da Camada 2.
