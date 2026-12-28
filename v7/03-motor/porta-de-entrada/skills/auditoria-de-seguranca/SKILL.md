---
name: auditoria-de-seguranca
description: Auditoria de segurança avulsa do produto, fora das camadas. Só o dono aciona.
disable-model-invocation: true
---

# Auditoria de segurança avulsa

Quem segue esta habilidade é o ATLAS. Ela não traz técnica: o método está em `.delta-11/motor/seguranca/` (comece pelo `indice.md`) e os passos, em `.delta-11/motor/modelos/seguranca-por-camada.md`.

1. Abra o quadro `.delta-11/quadro/auditoria-<n>/` (o próximo número livre) com o `quadro.md` em `Situação: aberto`.
2. Diga ao dono, em palavras simples, o custo: quantos agentes leem o código e por quanto tempo. Espere o "sim" dele; sem o "sim", feche o quadro e pare.
3. Siga os passos 2 a 6 da Camada 6 do modelo, na ordem. O pedido sai com `sh esteira auditoria`.
4. Endereço publicado na internet só entra com a autorização escrita do dono para aquele endereço exato. Sem ela, só a pasta.
