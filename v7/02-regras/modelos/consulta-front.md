# Base de consulta — Estrutura da tela

As telas aprovadas já estão no código, vindas da direção escolhida: mantenha-as como estão e troque os dados de exemplo (`dados-de-exemplo.ts`) pelo que é de verdade: na Camada 3 os do coração, na 5 os do resto; até lá, a funcionalidade fica `simulada` no manifesto dela; feita de verdade, passa a `real`. Tela nova entra pelo manifesto, sem editar arquivo comum. Tela nova vem da amostra. A peça que se repete vem das peças comuns da base, não de uma nova.

## Onde guardar o estado

Se a seleção deve sobreviver à atualização da página ou a um link compartilhado, use o endereço da página. Se só interessa àquela parte da tela, mantenha o estado junto dela. Dê ao componente compartilhado os dados e ações de que precisa. Mantenha a regra de negócio no servidor.

## Como organizar a navegação

Use link para ir a outro endereço e botão para agir na tela. Ao reorganizar blocos, percorra o fluxo só com o teclado e compare a ordem do foco com a ordem de leitura. Reutilize o layout das telas que compartilham a mesma navegação.

## O que a estrutura mostra

Dê lugares distintos para carregamento, lista vazia, falha e resultado. Simule a espera e a falha: a estrutura deve conservar a navegação e oferecer saída compreensível.
