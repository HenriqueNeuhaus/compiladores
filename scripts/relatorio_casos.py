"""Executa os casos de teste documentados (CT-01 a CT-53) e gera um relatório
com o resultado obtido de cada caso e as taxas de aprovação por categoria.

Uso (na raiz do repositório):
    python scripts/relatorio_casos.py                     # escreve docs/avaliacao/casos-resultado.md
    docker compose --profile testes run --rm testes-backend python /app/../scripts/relatorio_casos.py

Os critérios de aprovação são os mesmos de backend/tests/test_casos_de_teste.py.
Etapa 5: os casos com campos `semantico_*` também verificam a análise
semântica (antes, os casos 'previsto_etapa5' contavam como "parcial").
"""

import datetime
import json
import platform
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "backend"))

from app import parser, semantico  # noqa: E402
from app.main import app  # noqa: E402
from tests.cliente_asgi import ClienteASGI  # noqa: E402
from tests.test_casos_de_teste import CASOS, entrada_de  # noqa: E402
from tests.test_parser import resumo  # noqa: E402


def verificar(caso: dict) -> tuple[bool, str]:
    esperado = caso["esperado"]
    if caso.get("via") == "api":
        r = ClienteASGI(app).post("/api/analisar", json={"codigo": entrada_de(caso)})
        tipo = r.json().get("erro", {}).get("tipo")
        obtido = f"HTTP {r.status}, {tipo}"
        return r.status == esperado["http"] and tipo == esperado["tipo"], obtido
    lexico, sint = parser.analisar(entrada_de(caso))
    partes, ok = [], True
    if lexico.sucesso:
        partes.append(f"{len(lexico.tokens)} tokens, sem erro léxico")
    else:
        cods = [e.codigo for e in lexico.erros]
        partes.append(f"{len(cods)} erro(s) léxico(s): {', '.join(sorted(set(cods)))}")
    ok &= lexico.sucesso == esperado["lexico_sucesso"]
    if "erros_lexicos" in esperado:
        ok &= [e.codigo for e in lexico.erros] == esperado["erros_lexicos"]
    ok &= sint["executado"] == esperado["sintatico_executado"]
    if not sint["executado"]:
        partes.append("parser não executado")
        ok &= "motivo" in sint
        return verificar_semantica(caso, lexico, sint, partes, ok)
    if sint["sucesso"]:
        n = sint["contagem_nos"]
        partes.append(f"AST com {sum(n.values()) if isinstance(n, dict) else n} nós")
    else:
        cods = [e["codigo"] for e in sint["erros"]]
        resumo_cods = ", ".join(sorted(set(cods)))
        partes.append(f"{len(cods)} erro(s) sintático(s): {resumo_cods}")
    ok &= sint["sucesso"] == esperado["sintatico_sucesso"]
    if "erros_sintaticos" in esperado:
        ok &= [e["codigo"] for e in sint["erros"]] == esperado["erros_sintaticos"]
    if "regra" in esperado:
        ok &= sint["erros"][0]["regra"] == esperado["regra"]
    if "ast" in esperado:
        ok &= resumo(sint["ast"]) == esperado["ast"]
    if "passos_truncados" in esperado:
        ok &= sint["passos_truncados"] == esperado["passos_truncados"]
        if sint["passos_truncados"]:
            partes.append("passos truncados no limite")
    return verificar_semantica(caso, lexico, sint, partes, ok)


def verificar_semantica(caso: dict, lexico, sint: dict, partes: list, ok: bool) -> tuple[bool, str]:
    esperado = caso["esperado"]
    if "semantico_executado" not in esperado:
        return ok, "; ".join(partes)
    r = semantico.analisar(lexico.sucesso, sint)
    ok &= r["executado"] == esperado["semantico_executado"]
    if not r["executado"]:
        partes.append("semântica não executada")
        return ok, "; ".join(partes)
    regras_e = [e["regra"] for e in r["erros"]]
    regras_a = [a["regra"] for a in r["avisos"]]
    partes.append(f"semântica: {len(regras_e)} erro(s){' ' + ', '.join(regras_e) if regras_e else ''}, "
                  f"{len(regras_a)} aviso(s){' ' + ', '.join(regras_a) if regras_a else ''}, "
                  f"{len(r['tabelaSimbolos'])} símbolo(s)")
    ok &= r["sucesso"] == esperado["semantico_sucesso"]
    ok &= regras_e == esperado["erros_semanticos"] and regras_a == esperado["avisos_semanticos"]
    if "simbolos" in esperado:
        ok &= [s["nome"] for s in r["tabelaSimbolos"]] == esperado["simbolos"]
    return ok, "; ".join(partes)


def main() -> None:
    linhas = []
    por_categoria = defaultdict(lambda: [0, 0, 0])  # aprovados, total, parciais
    for caso in CASOS:
        aprovado, obtido = verificar(caso)
        parcial = caso["status"] != "implementado"
        situacao = ("parcial" if parcial and aprovado
                    else "aprovado" if aprovado else "REPROVADO")
        c = por_categoria[caso["categoria"]]
        c[1] += 1
        c[0] += aprovado and not parcial
        c[2] += parcial
        linhas.append(f"| {caso['id']} | {caso['categoria']} | {caso['titulo']} | {obtido} | {situacao} |")
    total = sum(c[1] for c in por_categoria.values())
    aprov = sum(c[0] for c in por_categoria.values())
    parciais = sum(c[2] for c in por_categoria.values())
    texto = [
        "# Resultado dos casos de teste documentados",
        "",
        f"> Gerado por `scripts/relatorio_casos.py` em {datetime.date.today():%d/%m/%Y}, "
        f"Python {platform.python_version()} ({platform.system()}). Casos em "
        "[`casos-de-teste.md`](../casos-de-teste.md).",
        "",
        f"**{aprov} de {total - parciais} casos executáveis aprovados ({100 * aprov / (total - parciais):.0f}%)**"
        + (f"; {parciais} casos parciais." if parciais else ". Desde a Etapa 5 não há casos parciais: "
           "os erros semânticos antes previstos são verificados."),
        "",
        "| Categoria | Casos | Aprovados | Parciais | Taxa de aprovação |",
        "| --- | --- | --- | --- | --- |",
    ]
    for cat, (a, t, p) in por_categoria.items():
        taxa = f"{100 * a / (t - p):.0f}%" if t - p else "—"
        texto.append(f"| {cat} | {t} | {a} | {p} | {taxa} |")
    texto += ["", "| Caso | Categoria | Descrição | Resultado obtido | Situação |",
              "| --- | --- | --- | --- | --- |"] + linhas + [""]
    destino = RAIZ / "docs" / "avaliacao" / "casos-resultado.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(texto), encoding="utf-8")
    resumo_json = {cat: {"aprovados": a, "total": t, "parciais": p} for cat, (a, t, p) in por_categoria.items()}
    (destino.with_suffix(".json")).write_text(json.dumps(resumo_json, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(texto[:16]))


if __name__ == "__main__":
    main()
