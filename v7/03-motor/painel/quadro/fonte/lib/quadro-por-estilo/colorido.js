// Colorido, no quadro. A marca é o galho do mapa: embaixo do nome da coluna fica o nó redondo e vazado, como embaixo de cada caixa
// do mapa, e dele desce o galho até o primeiro cartão. Não há linha deitada: com o nó, ela parece um controle de volume. O resto fica claro
// e quieto, para a cor ser só do traço. Na Lista, metade do mesmo nó entra pela beira de cada linha, e os nomes das colunas têm embaixo uma
// régua na cor da ideia central, de onde os galhos saem.
import { avivar, comAlfa, ler, misturar, regua, viveza } from './pecas.js';

export const receita = ({ S, cor, base }) => {
  const papel = base.cartao.fundo;
  const cinza = misturar(S.text.color, papel, 0.35);
  // Com a linha de uma cor só (ajuste da pessoa), o galho é o dela.
  const galho = S.line.mode === 'branch' ? cor : base.cabecalho.linha;
  // O traço do mapa, no nó e no galho.
  const px = Math.min(3, Math.max(1.5, base.cabecalho.espessura));
  const no = 6 + 2 * px; // o miolo, vazado, tem 6 px; o contorno soma por fora
  // Na prévia do painel o cabeçalho tem 20 px de altura, e não 44, e encolhe a 40%: ali o nó é menor (miolo de 4 px) e desce mais, para
  // não encostar no risco que faz as vezes do nome. As contas saem do tamanho do cabeçalho; no quadro dão 6 px e -1 px.
  const miolo = 'clamp(4px,100% - 120px,6px)';
  const desce = 'clamp(-3px,100% - 23px,-1px)';
  // O tracejado (ajuste da pessoa) cabe no galho com um vão só.
  const descida = S.line.dash ? `repeating-linear-gradient(${galho} 0 3px,transparent 3px 5px)` : galho;
  // A coluna recolhida (42 px por dentro) não tem cartão para o galho chegar: fica um traço de 26 px embaixo do número. Nas abertas, a conta dá zero.
  const naRecolhida = `linear-gradient(${galho} 0 0) center bottom/max(0px,calc(68px - 100%)) ${px / 2}px no-repeat`;
  // Sem forma, em círculo ou transparente, a ideia central não dá cor para a régua.
  const raiz = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;
  // Se a pessoa dá uma cor viva à ideia central, a fórmula enche o cabeçalho com ela: aí o galho sobraria por cima, e vale o da fórmula.
  const cheio = !!base.cabecalho.fundo;
  return {
    area: { texto: cinza },
    coluna: { fundo: '#f6f6f7', borda: '#e4e4e7', secundario: cinza },
    cabecalho: cheio ? {} : {
      espessura: S.line.width / 1000, // some com a divisória, também quando a pessoa muda a grossura da linha
      sinal: {
        imagem: naRecolhida,
        // A esquerda do nó é a do nome e dos títulos (21). Ele passa 1 px do cabeçalho, e o galho vai do pé dele ao cartão.
        antes: { margem: `auto auto ${desce} calc(24px - ${miolo}/2)`, largura: miolo, altura: 'clamp(4px,100% - 20px,6px)', borda: `${px}px solid ${galho}`, raio: '99px' },
        depois: { margem: `auto auto -8px ${21 + (no - px) / 2}px`, largura: `${px}px`, altura: '8px', fundo: descida },
      },
    },
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 15) / 13) }, // acima do título, como a ideia central no mapa
    cartao: { fundoMouse: misturar(papel, cor, 0.06), sombraMouse: `0 4px 12px ${comAlfa(cor, 0.24)}` },
    dados: { tamanho: 12, cor: cinza, ...(viveza(papel) < 0.05 && { etiqueta: comAlfa(cor, 0.12) }) }, // no cartão cheio de cor, ela sumiria
    lista: {
      imagem: `radial-gradient(circle at 0 50%,transparent 2.7px,${galho} 3.3px ${2.7 + px}px,transparent ${3.3 + px}px)`,
      ...(raiz && { regua: regua(avivar(S.root.bg, [base.area.fundo], 3), 2) }),
    },
  };
};
