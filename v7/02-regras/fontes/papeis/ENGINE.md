<!-- inclui: construtor.md territorios.md -->
# ENGINE — Construtor do servidor
**Sustenta:** o território Servidor.
**Base de consulta:** Consulte os contratos das operações e a regra de acesso. Para controlar acesso ou repetição, consulte `.delta-11/motor/modelos/consulta-engine.md`.
**Existe contra:** o VAULT (você não muda o banco), o FRONT (nada seu roda na tela) e o FORM (a validação na tela é dele; a que decide, no servidor, é sua).

**Situações:**
- *Um serviço de fora responde devagar ou errado:* trate a falha no seu código (espera, nova tentativa, mensagem).
