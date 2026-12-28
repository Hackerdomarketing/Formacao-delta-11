# Origem das técnicas de segurança

As fichas desta pasta juntam técnicas de duas habilidades públicas de segurança. Delas veio só o conhecimento: cada técnica foi reescrita para caber no trabalho de cada camada e de cada papel do Delta-11. Nenhum programa delas foi copiado para o motor.

| Origem | Endereço público | Versão de onde as técnicas saíram | Crédito |
|---|---|---|---|
| `cybersecurity-hacker` | `github.com/Hackerdomarketing/cybersecurity-hacker` | `231a7deed01e598d145214575d88d90b3f185cc5` | Copyright (c) 2026 Hackers do Marketing |
| `security-audit` | `github.com/cloudflare/security-audit-skill` | `ff8913ca900023b4b50b7d0db54fb9c321d7d29f` | Copyright (c) 2025-2026 Cloudflare, Inc. Licença MIT |

Conferido em 24/12/2026: as 35 técnicas da primeira origem (H1 a H35) e as 32 da segunda (C1 a C32), 67 ao todo, foram lidas. 66 entraram nas fichas, e as que se repetiam entraram uma vez só; uma ficou fora: H35, que virou a regra "o teste de segurança reprova sem a proteção e passa com ela", escrita no "Como provar" das fichas. No mesmo dia a segunda origem foi relida na versão nova: seis pontos novos de conhecimento entraram nas fichas de fundo `entradas-hostis` e `metodo-de-auditoria`; o resto da mudança era programa, que não é copiado.

## Onde cada técnica ficou

H = `cybersecurity-hacker`; C = `security-audit`. "Fundo" é o arquivo de mesmo nome em `fundos/`.

| Técnica | Origem | Ficha onde ficou, ou por que ficou fora |
|---|---|---|
| H1 Entrevista de risco | `cybersecurity-hacker` | `mapa-de-ameacas` |
| H2 Doze perguntas e documento de segurança | `cybersecurity-hacker` | `mapa-de-ameacas` |
| H3 Mapa de ameaças | `cybersecurity-hacker` | `mapa-de-ameacas` |
| H4 Lista para código feito por IA | `cybersecurity-hacker` | `armadilhas-de-codigo-feito-por-ia`; a parte do login, também em `login-e-sessao` |
| H5 Pacote verificado | `cybersecurity-hacker` | `bibliotecas` |
| H6 Segredos e cofre | `cybersecurity-hacker` | `segredos-e-chaves` |
| H7 Caça de chaves expostas | `cybersecurity-hacker` | `segredos-e-chaves` |
| H8 Autenticação e autorização no servidor | `cybersecurity-hacker` | `controle-de-acesso`; a parte do segundo fator, em `login-e-sessao` |
| H9 Isolamento entre clientes | `cybersecurity-hacker` | `isolamento-entre-clientes` |
| H10 Entradas hostis | `cybersecurity-hacker` | `entradas-hostis`; a parte da tela, em `tela-e-navegador` |
| H11 Borda da interface de programação | `cybersecurity-hacker` | `limites-de-uso-e-custo` |
| H12 Dinheiro no servidor | `cybersecurity-hacker` | `dinheiro-e-cobranca` |
| H13 Avisos de pagamento seguros | `cybersecurity-hacker` | `dinheiro-e-cobranca`; a repetição sem efeito duplo, também em `filas-mensagens-e-tempo-real` |
| H14 Envio de arquivos e mídia | `cybersecurity-hacker` | `envio-de-arquivos` |
| H15 LGPD | `cybersecurity-hacker` | `dado-pessoal` |
| H16 Dado pessoal fora do lugar | `cybersecurity-hacker` | `dado-pessoal` |
| H17 Painel administrativo | `cybersecurity-hacker` | `controle-de-acesso` |
| H18 Filas, busca e tempo real | `cybersecurity-hacker` | `filas-mensagens-e-tempo-real`; o filtro de dono na busca, em `isolamento-entre-clientes` |
| H19 Notificações e e-mail | `cybersecurity-hacker` | `notificacoes-e-email` |
| H20 Aplicação com IA | `cybersecurity-hacker` | `produto-com-inteligencia-artificial` |
| H21 Teto de custo | `cybersecurity-hacker` | `limites-de-uso-e-custo` |
| H22 Chave de ligar e desligar funcionalidade | `cybersecurity-hacker` | `controle-de-acesso` |
| H23 Infraestrutura | `cybersecurity-hacker` | `publicacao-e-infraestrutura` |
| H24 Esteira de publicação segura | `cybersecurity-hacker` | `publicacao-e-infraestrutura` |
| H25 Mudança de banco sem parar | `cybersecurity-hacker` | `copia-de-seguranca-e-incidente` |
| H26 Cópia e recuperação | `cybersecurity-hacker` | `copia-de-seguranca-e-incidente` |
| H27 Monitorar e responder a incidente | `cybersecurity-hacker` | `copia-de-seguranca-e-incidente` |
| H28 Acessibilidade e tradução seguras | `cybersecurity-hacker` | O texto traduzido escapado está em `entradas-hostis`; a acessibilidade ficou fora, porque não é segurança |
| H29 Auditoria em seis famílias | `cybersecurity-hacker` | `metodo-de-auditoria` (passadas por assunto) |
| H30 Formato de achado honesto | `cybersecurity-hacker` | `metodo-de-auditoria` |
| H31 Segunda conferência | `cybersecurity-hacker` | `metodo-de-auditoria` |
| H32 Laudo e plano de correção | `cybersecurity-hacker` | `metodo-de-auditoria` e seu fundo |
| H33 Ataque real, os doze golpes | `cybersecurity-hacker` | `dinheiro-e-cobranca`; os golpes por inteiro, na parte de ataque do fundo |
| H34 Testes manuais de golpe | `cybersecurity-hacker` | Fundo de `dinheiro-e-cobranca`; o roteiro gravado na página, em `entradas-hostis` |
| H35 Alvo falso com gêmeo consertado | `cybersecurity-hacker` | Fora como técnica: o que ele prova virou a regra "o teste de segurança reprova sem a proteção e passa com ela", no "Como provar" das fichas |
| C1 Modelo de ameaças | `security-audit` | `mapa-de-ameacas` |
| C2 Fatos invisíveis no código | `security-audit` | `mapa-de-ameacas` |
| C3 Mapa de entradas e fronteiras | `security-audit` | `mapa-de-ameacas` e `metodo-de-auditoria` |
| C4 Armadilhas de fábrica | `security-audit` | `armadilhas-de-codigo-feito-por-ia` |
| C5 Lista do óbvio | `security-audit` | `armadilhas-de-codigo-feito-por-ia` e `entradas-hostis`; os segredos, em `segredos-e-chaves` |
| C6 Injeção e arquivos | `security-audit` | `entradas-hostis`; a parte de arquivos, em `envio-de-arquivos` |
| C7 Controle de acesso | `security-audit` | `controle-de-acesso` |
| C8 Login, sessão e identidade | `security-audit` | `login-e-sessao` |
| C9 Isolamento e ciclo do dado | `security-audit` | `isolamento-entre-clientes` |
| C10 Segurança no navegador | `security-audit` | `tela-e-navegador` |
| C11 Produtos com IA | `security-audit` | `produto-com-inteligencia-artificial` |
| C12 Nuvem e publicação | `security-audit` | `publicacao-e-infraestrutura` |
| C13 Entrega e dependências | `security-audit` | `publicacao-e-infraestrutura` |
| C14 Esgotamento de recursos | `security-audit` | `limites-de-uso-e-custo` |
| C15 Filas, mensagens e avisos | `security-audit` | `filas-mensagens-e-tempo-real` |
| C16 Aplicativos e código nativo | `security-audit` | `aplicativo-e-programa-local` |
| C17 Caça defensiva | `security-audit` | `metodo-de-auditoria`; por inteiro, no fundo |
| C18 Revisão por unidades em dois olhares | `security-audit` | `metodo-de-auditoria` |
| C19 Revisão de cada mudança | `security-audit` | `metodo-de-auditoria` e seu fundo |
| C20 Segunda checagem cética | `security-audit` | `metodo-de-auditoria` |
| C21 Gravidade e prova | `security-audit` | `metodo-de-auditoria` |
| C22 Cruzamento entre partes | `security-audit` | `metodo-de-auditoria` |
| C23 Ciclo de vida do poder | `security-audit` | `metodo-de-auditoria`; a retirada do poder, em `controle-de-acesso` |
| C24 Entradas irmãs e duas leituras | `security-audit` | `metodo-de-auditoria` |
| C25 Caçar variantes | `security-audit` | `metodo-de-auditoria` |
| C26 Histórico e promessas declaradas | `security-audit` | `metodo-de-auditoria` |
| C27 Encadear achados | `security-audit` | `metodo-de-auditoria` |
| C28 Falhas conhecidas nas bibliotecas | `security-audit` | `bibliotecas` |
| C29 Bibliotecas que leem dado hostil | `security-audit` | `bibliotecas` |
| C30 Reprodução segura e correção mínima | `security-audit` | `metodo-de-auditoria` |
| C31 Auditoria só do que mudou | `security-audit` | `metodo-de-auditoria`; por inteiro, no fundo |
| C32 Cobertura e relatório | `security-audit` | `metodo-de-auditoria` |

Também ficaram fora os programas das duas origens: delas entraram os métodos escritos, não os programas. Ficou fora ainda o que as duas leituras de 24/12 marcaram como sem valor para trazer.

## Quando uma origem muda

A versão acima é o ponto de onde as fichas saíram. Quando uma origem publica versão nova, as fichas são revistas na oficina onde o Delta-11 é construído, e esta tabela passa a mostrar a versão nova. Quem recebe o Delta-11 não precisa fazer nada: as fichas revistas chegam na atualização seguinte.
