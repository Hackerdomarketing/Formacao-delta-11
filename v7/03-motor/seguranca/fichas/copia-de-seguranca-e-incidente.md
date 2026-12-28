# Cópia de segurança e incidente

**Vale para:** todo software que guarda dado que faria falta ou fica no ar para outras pessoas, inclusive programa e aplicativo com banco local. **Não se aplica quando:** nada é guardado e nada precisa continuar funcionando, ou o dado se recria por inteiro de uma fonte confiável.

## Nunca pode faltar
1. Cópia automática de tudo que não se recria: banco, arquivos, configuração.
2. Volta testada de verdade, com data, duração e conferência dos dados; no serviço que fica no ar, todo mês, por trabalho agendado.
3. Cópia cifrada, fora do mesmo lugar, que a credencial de produção não apaga.
4. Mudança na estrutura do banco sem parar o produto e com caminho de volta.
5. Aviso automático quando o usuário sofre (erro, lentidão) e quando a cópia falha.
6. Roteiro de incidente escrito: conter, trocar segredos, avisar, registrar, corrigir a causa.

## Como construir
- Defina por serviço quanto pode ficar parado (RTO, objetivo de tempo de recuperação) e quanto dado pode perder (RPO, objetivo de ponto de recuperação).
- Três cópias, dois meios, uma fora. Conta separada, imutável por prazo; quem grava não apaga. Chave guardada fora do que pode ser perdido.
- Banco crítico: recuperação até um instante escolhido.
- Banco local: copie antes de migrar; ofereça exportar e restaurar.
- Mudança em fases: acrescente; escreva nos dois; preencha em lotes repetíveis; troque a leitura; só depois remova. Rode uma vez na publicação, com tempo limite de bloqueio.
- Registros estruturados com identificador do pedido, hora em UTC e tamanho limitado, sem dado pessoal; cada alarme aponta o que fazer.
- Ação de administrador, troca de papel e rajada de recusas de login geram alerta para alguém que lê.
- Recuperação de desastre: passos para perda de região, conta invadida e fornecedor fora, com responsável e comunicação.

## Como provar
Escreva antes da proteção; o teste reprova sem ela e passa com ela.
- Restaure a cópia num ambiente vazio e compare contagens e registros marcadores; meça o tempo.
- Com a credencial de produção, tentar apagar a cópia falha.
- Rode a versão antiga do código contra a estrutura nova, e a nova durante o preenchimento.
- Interrompa a migração no meio e rode de novo.
- Faça a cópia falhar e provoque erros: o aviso chega.
- Ensaie o roteiro, por alguém que não o escreveu.

## Erros comuns
- "O provedor faz cópia", sem saber prazo nem ter restaurado.
- Cópia no mesmo servidor, conta ou credencial.
- Guardar só o banco e esquecer arquivos e chaves.
- Renomear coluna junto com o código novo.
- Confiar no roteiro de desfazer sem testar.
- Alarme demais, que ninguém lê; alarme de máquina ocupada sem alarme de falha ao usuário.
- Apagar o invasor antes de guardar evidências, ou trocar uma chave e esquecer as demais.
