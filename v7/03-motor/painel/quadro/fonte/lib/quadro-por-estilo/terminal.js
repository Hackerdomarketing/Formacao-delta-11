// Retrô terminal, no quadro. A marca é a tela de fósforo verde: a ideia central do mapa em bloco cheio e solto no cabeçalho e o tracejado
// mecânico nos cartões. O traço contínuo é o que organiza: a borda da coluna e, na Lista, a régua embaixo dos nomes das colunas. Sem halo, luz nem brilho: tudo é traço.
import { claridade, contraste, legivel, ler, misturar, regua, viveza } from './pecas.js';

export const receita = ({ S, base }) => {
  const { fundo } = base.cartao;
  const chao = base.area.fundo;
  const texto = base.titulo.cor; // o verde do mapa, já legível no cartão
  const contorno = base.cartao.espessura ? base.cartao.borda : texto;
  const fio = S.line.mode === 'branch' ? S.text.color : base.cabecalho.linha; // a linha do mapa, na cor que a pessoa der a ela
  // A ideia central sem caixa, em círculo ou transparente (ajuste da pessoa) não dá um bloco: aí vale a fórmula.
  const emBloco = !['none', 'circle'].includes(S.root.shape) && ler(S.root.bg)?.[3] > 0;

  // Com o mouse, o fundo do cartão anda para o verde até onde os dados ainda se leem. Na caixa colorida pela pessoa, vai para longe do texto.
  const dados = misturar(texto, fundo, 0.3);
  const passo = [0.12, 0.09, 0.06].find((p) => contraste(dados, misturar(fundo, texto, p)) >= 4.5);
  const aceso = passo && viveza(fundo) < 0.05 ? misturar(fundo, texto, passo) : misturar(fundo, claridade(texto) > claridade(fundo) ? '#000000' : '#ffffff', 0.15);

  return {
    area: { texto: misturar(S.text.color, chao, 0.3) }, // a força dos dados, também no que fica fora do cartão
    // Contínuo é estrutura, como as ligações do mapa; tracejado é cartão. Fraco, para não disputar com ele.
    coluna: { borda: misturar(chao, fio, 0.4), secundario: misturar(S.text.color, base.coluna.fundo, 0.3) },
    // Canto 9, o dos cartões logo embaixo. Maior, se a pessoa arredondar a ideia central.
    cabecalho: emBloco ? { fundo: S.root.bg, texto: S.root.fg, margem: 9, raio: Math.max(9, base.cabecalho.raio) } : {},
    nome: { tamanho: base.nome.tamanho * 1.2 }, // 15 px, a medida da ideia central; acompanha o ajuste da pessoa
    // O contorno fica um quarto mais fraco que o título: numa coluna cheia, doze linhas tracejadas na mesma força brigariam com os textos.
    // O contorno que a pessoa pinta de outra cor não se confunde com o título e fica inteiro.
    // Com o mouse, o tracejado se fecha em traço contínuo, na força cheia.
    cartao: { ...(base.cartao.espessura && [S.text.color, S.line.color].includes(S.box.borderColor) && { borda: misturar(contorno, fundo, 0.25) }), fundoMouse: aceso, tracoMouse: 'solid', sombraMouse: `0 0 0 1px ${contorno}` },
    titulo: { peso: S.text.weight },
    // O círculo fica um passo atrás do verde cheio, que é do bloco, do título e do "Adicionar".
    dados: {
      fonte: 'jet', cor: dados, etiquetaTexto: misturar(texto, fundo, 0.26),
      circulo: misturar(texto, fundo, 0.2), circuloTexto: fundo, ...(emBloco && { botao: S.root.bg, botaoTexto: S.root.fg }),
    },
    // Onze contornos de ponta a ponta na força do título tremeriam: baixam à metade, e a força vai para a régua.
    lista: {
      ...(base.cartao.espessura && { borda: misturar(contorno, base.lista.fundo, 0.5) }),
      regua: regua(legivel(fio, [chao], 3), base.cabecalho.espessura),
    },
  };
};
