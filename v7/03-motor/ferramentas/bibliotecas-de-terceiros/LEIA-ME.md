# Bibliotecas de terceiros

Código de outras pessoas que o motor carrega, copiado sem mudar nenhuma linha, com a licença ao lado.

| Pasta | O que é | Versão e origem | Licença | Por que está aqui |
|---|---|---|---|---|
| `tomli/` | o leitor de TOML que virou o `tomllib` do Python 3.11 | 2.5.0, do PyPI (`tomli-2.5.0.tar.gz`, sha256 `264507556cd8b8c8e7c6ee037cdf443a463f03f4c958e57195e3d369711b8ff6`), baixada em 2026-11-20 | MIT (`tomli/LICENSE`) | o `python3` que vem no Mac é o 3.9, sem `tomllib`; as junções do `config.toml` (Kimi, MiniMax, Codex) usam o `tomli` só quando o `tomllib` falta |
