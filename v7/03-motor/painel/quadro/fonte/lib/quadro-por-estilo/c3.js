// Suíço, no quadro (da Comunidade, sobre Brutalista). A marca são planos chapados: a faixa vermelha da ideia central, de ponta a ponta, com o
// nome grande; a coluna em cinza liso, sem contorno; o cartão branco com o traço do mapa; sombra nenhuma. O vermelho só aparece em área com
// letra por cima: dentro de cartão ou de linha, vermelho é sempre aviso.
import { misturar } from './pecas.js';

export const receita = ({ S, base }) => {
  const vermelho = base.cabecalho.fundo; // vazio se a pessoa tira a cor da ideia central: aí o cabeçalho e a Lista são os da fórmula
  return {
    coluna: { fundo: misturar(base.coluna.fundo, S.text.color, 0.045), espessura: 0 }, // o cinza das listras da caixa de ideia do mapa
    // A faixa da cor da coluna fica nos 4 px de todos: mais grossa, ela tira o nome do meio do vermelho e o campo de renomear a cruza.
    cabecalho: vermelho ? { espessura: 0 } : {},
    nome: { tamanho: Math.min(28, (base.nome.tamanho * 18) / 13) }, // 18 px: "Aguardando cliente" cabe ao lado do aviso de limite (com 20, não); o título do cartão tem 14
    dados: { fonte: 'inter', tamanho: 12, cor: misturar(S.text.color, base.cartao.fundo, 0.46) }, // uma família de letra só
    cartao: { concluido: 0.4, ...(base.cartao.espessura > 0 && S.box.shadow === 'none' && { sombraMouse: `0 0 0 1px ${base.cartao.borda}` }) }, // com o mouse, o traço engrossa 1 px inteiro: meio pixel borra
    lista: vermelho ? { cabecalho: vermelho, cabecalhoTexto: base.cabecalho.texto, cabecalhoRaio: Math.min(12, Math.max(9, base.cartao.raio)) } : {}, // o canto das linhas
  };
};
