// Editorial, no quadro. A marca é a manchete do mapa: o nome da coluna grande, sobre régua grossa. Todo o resto é tinta leve sobre papel:
// título de peso normal com o sublinhado fino, coluna da cor da página, sem sombra, e a Lista como tabela de jornal.
import { legivel, misturar, regua as reguaDaLista } from './pecas.js';

export const receita = ({ S, base }) => {
  const papel = base.area.fundo;
  const tinta = base.titulo.cor;
  const regua = legivel(base.cabecalho.linha, [papel], 3); // a cor da linha do mapa, levada a aparecer no fundo que a pessoa puser
  // Se a pessoa deu fundo ou forma à ideia central, ela deixa de ser manchete; se trocou a caixa, o cartão é o dela. Aí vale a fórmula.
  const manchete = S.root.shape === 'none';
  const semCaixa = S.box.fill === 'underline';
  const grossa = manchete ? Math.min(4, base.cabecalho.espessura + 2) : base.cabecalho.espessura; // 3 px, a régua da ideia central
  return {
    coluna: { fundo: papel, borda: misturar(papel, tinta, 0.1) },
    ...(manchete && {
      cabecalho: { linha: regua, espessura: grossa, ponta: 'none' },
      // 18 px: o nome da fórmula e mais um tanto do título, para a manchete seguir a letra e o tamanho que a pessoa puser. Até 22 cabe na coluna.
      nome: { tamanho: Math.max(base.nome.tamanho, Math.min(22, base.nome.tamanho + base.titulo.tamanho * 0.28)) },
    }),
    titulo: { tamanho: base.titulo.tamanho + 0.5, peso: S.text.weight, altura: 22 / 15 }, // 15 px em linhas de 22: no pixel inteiro
    dados: { tamanho: base.dados.tamanho + 0.5, etiquetaTexto: misturar(papel, tinta, 0.8) }, // 12 px, e a etiqueta em tinta: cinza sobre cinza se apagava
    ...(semCaixa && {
      cartao: { espessura: 1, borda: misturar(papel, tinta, 0.155), sombra: 'none' },
      sinal: { ...base.sinal, previa: { imagem: `linear-gradient(${regua} 0 0) center 78%/calc(100% - 6px) 1px no-repeat` } },
    }),
    lista: {
      regua: reguaDaLista(regua, grossa), // embaixo dos nomes das colunas, a mesma do cabeçalho do quadro
      // Sem caixa, com a régua do começo ao fim do texto (o recuo da linha é 14 de cada lado) e 4 px acima do pé, para não encostar no contorno
      // que o mouse acende. É mais leve que a do cartão, porque atravessa a tela inteira; nunca abaixo de 3:1.
      ...(semCaixa && { fundo: papel, borda: papel, imagem: `linear-gradient(${legivel(misturar(papel, regua, 0.45), [papel], 3)} 0 0) center bottom 4px/calc(100% - 28px) 1px no-repeat` }),
    },
  };
};
