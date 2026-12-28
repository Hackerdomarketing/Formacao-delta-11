#!/usr/bin/env python3
"""Reúne os módulos da janela num script que abre direto do disco, sem servidor."""

from pathlib import Path
import posixpath
import re
import sys


FONTE = Path(__file__).resolve().parent / "fonte"
IMPORTAR = re.compile(r"^import\s+(\{[^}]*\}|\*\s+as\s+\w+)\s+from\s+'([\w./-]+)';[ \t]*(?://[^\n]*)?$", re.M)
EXPORTAR = re.compile(r"^export\s+(async function|function|const)\s+([A-Za-z_$][\w$]*)", re.M)


def juntar(fonte: Path) -> str:
    """Aceita as formas de importação e exportação da fonte local. Uma forma nova pede revisão."""
    modulos = {}
    visitando = set()

    def visitar(modulo):
        if modulo in modulos:
            return
        if modulo in visitando or not (fonte / modulo).resolve().is_relative_to(fonte.resolve()):
            raise ValueError(f"Dependência circular ou fora da fonte: {modulo}")
        # Só a exportação usa esse módulo, que não vem com a janela de leitura.
        if modulo == "lib/zip.js":
            modulos[modulo] = "exports.makeZip = () => { throw new Error('Quadro somente para leitura'); };"
            return
        visitando.add(modulo)
        texto = (fonte / modulo).read_text(encoding="utf-8")

        def importar(m):
            pedido, caminho = m.groups()
            alvo = posixpath.normpath(posixpath.join(posixpath.dirname(modulo), caminho))
            visitar(alvo)
            if pedido.startswith("*"):
                return f"const {pedido.split()[-1]} = __m['{alvo}'];"
            nomes = [n.strip() for n in pedido[1:-1].rstrip().rstrip(",").split(",")]
            if any(not re.fullmatch(r"[\w$]+(?: as [\w$]+)?", nome) for nome in nomes):
                raise ValueError(f"Importação desconhecida em {modulo}")
            campos = ", ".join(nome.replace(" as ", ": ") for nome in nomes)
            return f"const {{ {campos} }} = __m['{alvo}'];"

        texto = IMPORTAR.sub(importar, texto)
        nomes = EXPORTAR.findall(texto)
        texto = EXPORTAR.sub(r"\1 \2", texto)
        texto = texto.replace("new URL('./quadro.css', import.meta.url).href", "'quadro/quadro.css'")
        if re.search(r"^\s*(?:import|export)\b|\bimport\s*[.(]", texto, re.M):
            raise ValueError(f"Importação ou exportação desconhecida em {modulo}")
        modulos[modulo] = texto + "\n" + "".join(
            f"Object.defineProperty(exports,'{nome}',{{enumerable:true,get:()=>{nome}}});\n" for _, nome in nomes
        )
        visitando.remove(modulo)

    visitar("components/telas/quadro.js")
    visitar("lib/quadro-dados.js")
    partes = ["(function(){ 'use strict'; const __m = {};"]
    for mod, corpo in modulos.items():
        partes.append(f"__m['{mod}'] = {{}};\n(function(exports){{\n{corpo}\n}})(__m['{mod}']);")
    partes.append("window.RamificaQuadro = { criar: __m['components/telas/quadro.js'].criar, "
                  "pedirAbertura: __m['lib/quadro-dados.js'].pedirAbertura, "
                  "carregar: __m['lib/quadro-dados.js'].carregar }; })();")
    return "\n".join(partes)


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")
    (FONTE.parent / "quadro-junto.js").write_text(juntar(FONTE), encoding="utf-8")
