// Revista, no quadro (da Comunidade, sobre Editorial). A marca é o fio em pé do "olho" da revista, que no mapa fica à esquerda das notas: uma linha
// preta, reta e fina, desce à esquerda de cada coluna, sem caixa em volta. Na Lista, o mesmo fio separa o título dos dados.
import { claridade, comAlfa, distancia, legivel, misturar, sublinhado } from './pecas.js';

export const receita = ({ S, base }) => {
  const papel = base.area.fundo;
  const tinta = base.titulo.cor;
  const folha = base.cartao.fundo;
  const e = Math.round(base.cabecalho.espessura); // 1 px, ou a grossura que a pessoa puser na linha; inteira, para a tela comum não borrar a beira do fio
  const fio = legivel(base.cabecalho.linha, [papel], 3); // a cor da linha do mapa, levada a aparecer no fundo que a pessoa puser
  const manchete = S.root.shape === 'none'; // com fundo ou forma na ideia central, o cabeçalho é o da fórmula
  const semCaixa = S.box.fill === 'underline'; // com outra caixa, o cartão é o dela
  const leve = semCaixa || (!base.cartao.espessura && distancia(folha, papel) < 0.03); // sem o cinza da coluna, o cartão da cor da página precisa de contorno
  const textura = base.coluna.padrao !== 'none'; // a do papel que a pessoa escolher continua embaixo do fio

  // Na Lista larga, no meio do vão entre "Título" (3 de 6,9 partes) e "Coluna"; na do celular (até 900 px de tela), em pé à esquerda do texto.
  const noVao = `linear-gradient(${fio} 0 0) calc(43.478% - 88px) 0/min(${e}px,max(0px,100% - 866px)) 100% no-repeat`;
  const noCelular = `linear-gradient(${fio} 0 0) 6px 50%/min(${e}px,max(0px,867px - 100%)) calc(100% - 24px) no-repeat`;
  return {
    coluna: {
      fundo: papel, espessura: 0,
      raio: 9, // o menor canto: a 1 px da beira, o fio nasce encostado na faixa, e o anel de quem recebe um cartão o cobre
      // O `none` na frente é para a prévia do painel, que reduz a 40% o desenho que começa por uma linha: ali o fio sumiria.
      padrao: `none,linear-gradient(90deg,transparent 1px,${fio} 1px ${1 + e}px,transparent ${1 + e}px)${textura ? `,${base.coluna.padrao}` : ''}`,
      tamanho: `auto,100% 100%${textura ? `,${base.coluna.tamanho}` : ''}`,
    },
    cabecalho: { ponta: 'none', ...(manchete && { espessura: S.line.width / 1000 }) }, // a régua some; não é 0 para seguir a grossura que a pessoa puser
    nome: { tamanho: base.nome.tamanho + 2 }, // 16 px, acima do título do cartão
    titulo: { altura: 20 / 14 },
    ...(leve && {
      cartao: {
        espessura: 1, borda: legivel(misturar(papel, tinta, 0.14), [papel], 1.35), sombra: 'none', fundoMouse: folha,
        ...(claridade(papel) > 0.6 && { sombraMouse: `0 6px 16px ${comAlfa(tinta, 0.12)}` }),
      },
    }),
    // O sublinhado do mapa, na cor do título: a do texto do mapa sumiria com ele na página escura da pessoa.
    ...(semCaixa && S.line.mode !== 'branch' && { sinal: { ...base.sinal, ...sublinhado(misturar(folha, tinta, 0.75), Math.max(1, Math.min(3, S.box.border))) } }),
    dados: {
      fonte: 'inter', tamanho: 12, cor: misturar(S.text.muted, S.text.color, 0.15),
      etiqueta: misturar(folha, tinta, 0.06), etiquetaTexto: misturar(folha, tinta, 0.8),
      circulo: misturar(folha, tinta, 0.18), circuloTexto: tinta, // cinza claro, como no mapa: em preto pesava mais que o título
      botao: tinta, botaoTexto: folha, // sem os dois, o "Adicionar" seguiria o círculo
    },
    lista: {
      ...(leve && { fundo: folha, borda: legivel(misturar(papel, tinta, 0.1), [papel], 1.25), fundoMouse: misturar(folha, tinta, 0.04) }),
      imagem: `${noVao},${noCelular}`, regua: noVao,
    },
  };
};
