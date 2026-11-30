"""Analisa as respostas da avaliação por pares (Tarefa 5).

Entrada: os CSVs exportados das planilhas do Google Forms
(Arquivo > Fazer download > Valores separados por vírgula).

    python scripts/analisar_avaliacao.py --completo respostas-completo.csv \
        --sus respostas-sus.csv --saida docs/avaliacao/resultados

Qualquer um dos dois arquivos pode faltar. Gera:
    <saida>.json  números de todas as análises
    <saida>.md    tabelas em Markdown
    <saida>-*.png gráficos (se o matplotlib estiver instalado)

Não usa nenhum dado de identificação: os formulários são anônimos e o
carimbo de data e hora é descartado.

Métodos (ver docs/protocolo-de-avaliacao.md):
- Itens Likert: n, mediana, moda, média, desvio-padrão, % de concordância
  (4 ou 5) e distribuição; "Não usei / não se aplica" fica fora do cálculo
  e é contado à parte.
- Consistência interna: alfa de Cronbach por bloco, com casos completos,
  calculado só com pelo menos 5 casos completos (com poucos casos é
  apenas indicativo).
- SUS (Brooke, 1996): itens ímpares = resposta - 1; pares = 5 - resposta;
  soma x 2,5. Média, desvio-padrão, mediana, intervalo de confiança de 95%
  (t de Student), média aparada a 10% (como em Perháč et al., 2025),
  comparação com a média de referência 68 e classificação pela tabela de
  adjetivos de Bangor, Kortum e Miller (2008), reproduzida em Picolo et al.
  (2025).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
from collections import Counter
from pathlib import Path

NAO_USEI = "não usei"
NAO_VI = "não vi"

# Tabela de adjetivos (médias) de Bangor et al. (2008), em Picolo et al. (2025, p. 5)
ADJETIVOS = [(85.58, "Excelente"), (72.75, "Boa"), (52.01, "OK"), (39.17, "Ruim"), (25.0, "Pior imaginável")]
REFERENCIA_SUS = 68.0

# Valores críticos t (bicaudal, 95%) para gl = 1..30; acima disso usa 1,96
T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160,
       2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056,
       2.052, 2.048, 2.045, 2.042]

BLOCOS_COMPLETO = {
    "B": "Usabilidade (C10)",
    "C": "Utilidade para aprender (C11)",
    "D": "Diferenciais do software (C12)",
}


def ler_csv(caminho: Path) -> list[dict[str, str]]:
    texto = caminho.read_text(encoding="utf-8-sig")
    leitor = csv.DictReader(texto.splitlines())
    linhas = []
    for linha in leitor:
        linha = {k.strip(): (v or "").strip() for k, v in linha.items() if k}
        if not any(v for k, v in linha.items() if not k.lower().startswith("carimbo")):
            continue
        linhas.append(linha)
    return linhas


def nota(valor: str) -> int | None:
    """'4 — Concordo' -> 4; 'Não usei / não se aplica' -> None; vazio -> None."""
    m = re.match(r"\s*([1-5])\b", valor or "")
    return int(m.group(1)) if m else None


def eh_nao_se_aplica(valor: str) -> bool:
    v = (valor or "").lower()
    return v.startswith(NAO_USEI) or v.startswith(NAO_VI)


def colunas_com_prefixo(cabecalho: list[str], prefixo: str) -> list[str]:
    padrao = re.compile(rf"^{re.escape(prefixo)}\d+\.")
    return [c for c in cabecalho if padrao.match(c)]


def resumo_item(valores: list[str]) -> dict:
    notas = [n for n in (nota(v) for v in valores) if n is not None]
    na = sum(eh_nao_se_aplica(v) for v in valores)
    em_branco = sum(1 for v in valores if not v)
    r = {"n": len(notas), "nao_se_aplica": na, "em_branco": em_branco,
         "distribuicao": {str(k): notas.count(k) for k in range(1, 6)}}
    if notas:
        contagem = Counter(notas)
        maximo = max(contagem.values())
        r.update({
            "media": round(statistics.mean(notas), 2),
            "dp": round(statistics.stdev(notas), 2) if len(notas) > 1 else None,
            "mediana": statistics.median(notas),
            "moda": sorted(k for k, c in contagem.items() if c == maximo),
            "concordancia_pct": round(100 * sum(n >= 4 for n in notas) / len(notas), 1),
            "discordancia_pct": round(100 * sum(n <= 2 for n in notas) / len(notas), 1),
        })
    return r


def cronbach(matriz: list[list[float]]) -> float | None:
    """Alfa de Cronbach; matriz = casos x itens (casos completos)."""
    if len(matriz) < 2 or len(matriz[0]) < 2:
        return None
    k = len(matriz[0])
    variancias = [statistics.variance([linha[j] for linha in matriz]) for j in range(k)]
    total = statistics.variance([sum(linha) for linha in matriz])
    if total == 0:
        return None
    return round(k / (k - 1) * (1 - sum(variancias) / total), 3)


def alfa_do_bloco(linhas: list[dict], colunas: list[str]) -> dict:
    completos = []
    for linha in linhas:
        notas = [nota(linha.get(c, "")) for c in colunas]
        if all(n is not None for n in notas):
            completos.append([float(n) for n in notas])
    r = {"itens": len(colunas), "casos_completos": len(completos), "alfa": None}
    if len(completos) >= 5:
        r["alfa"] = cronbach(completos)
    return r


def media_aparada(valores: list[float], proporcao: float = 0.10) -> float:
    v = sorted(valores)
    corte = int(math.floor(len(v) * proporcao))
    v = v[corte:len(v) - corte] if len(v) - 2 * corte > 0 else v
    return statistics.mean(v)


def adjetivo(pontos: float) -> str:
    for limite, nome in ADJETIVOS:
        if pontos >= limite:
            return nome
    return "Pior imaginável"


def analisar_completo(linhas: list[dict]) -> dict:
    cab = list(linhas[0].keys()) if linhas else []
    r: dict = {"respostas": len(linhas), "perfil": {}, "itens": {}, "blocos": {}, "e1": {}, "abertas": {}}
    for prefixo in ("A1.", "A2.", "A3.", "A4."):
        col = next((c for c in cab if c.startswith(prefixo)), None)
        if col:
            r["perfil"][col] = dict(Counter(l.get(col) or "(em branco)" for l in linhas).most_common())
    for letra, nome in BLOCOS_COMPLETO.items():
        cols = colunas_com_prefixo(cab, letra)
        itens = {c: resumo_item([l.get(c, "") for l in linhas]) for c in cols}
        r["itens"].update(itens)
        medias = [i["media"] for i in itens.values() if "media" in i]
        todas = [n for c in cols for n in (nota(l.get(c, "")) for l in linhas) if n is not None]
        r["blocos"][letra] = {
            "nome": nome,
            "media_das_respostas": round(statistics.mean(todas), 2) if todas else None,
            "mediana_das_respostas": statistics.median(todas) if todas else None,
            "concordancia_pct": round(100 * sum(n >= 4 for n in todas) / len(todas), 1) if todas else None,
            "itens_com_media": len(medias),
            # Itens condicionais (B5, B6, D6, D7) têm muitas ausências; o alfa usa só os demais
            "cronbach": alfa_do_bloco(linhas, [c for c in cols if not re.match(r"^(B5|B6|D6|D7)\.", c)]),
        }
    col_e1 = next((c for c in cab if c.startswith("E1.")), None)
    if col_e1:
        respostas = [l.get(col_e1, "") for l in linhas if l.get(col_e1)]
        acertos = sum(r_.lower().startswith("adição") for r_ in respostas)
        r["e1"] = {"respondidas": len(respostas), "acertos": acertos,
                   "acerto_pct": round(100 * acertos / len(respostas), 1) if respostas else None,
                   "distribuicao": dict(Counter(respostas).most_common())}
    for prefixo in ("E2.", "E3.", "E4."):
        col = next((c for c in cab if c.startswith(prefixo)), None)
        if col:
            r["abertas"][col] = [l[col] for l in linhas if l.get(col)]
    return r


def pontuacao_sus(linha: dict, cols: list[str]) -> float | None:
    notas = [nota(linha.get(c, "")) for c in cols]
    if len(notas) != 10 or any(n is None for n in notas):
        return None
    soma = sum((n - 1) if i % 2 == 0 else (5 - n) for i, n in enumerate(notas))
    return soma * 2.5


def analisar_sus(linhas: list[dict]) -> dict:
    cab = list(linhas[0].keys()) if linhas else []
    cols = sorted(colunas_com_prefixo(cab, "S"), key=lambda c: int(re.match(r"S(\d+)", c).group(1)))
    r: dict = {"respostas": len(linhas), "perfil": {}, "itens": {}, "sus": {}, "novidade": {}, "abertas": []}
    for prefixo in ("P1.", "P2.", "P3."):
        col = next((c for c in cab if c.startswith(prefixo)), None)
        if col:
            r["perfil"][col] = dict(Counter(l.get(col) or "(em branco)" for l in linhas).most_common())
    r["itens"] = {c: resumo_item([l.get(c, "") for l in linhas]) for c in cols}
    pontos = [p for p in (pontuacao_sus(l, cols) for l in linhas) if p is not None]
    if pontos:
        n = len(pontos)
        media = statistics.mean(pontos)
        dp = statistics.stdev(pontos) if n > 1 else 0.0
        t = T95[n - 2] if 2 <= n <= 31 else 1.96
        meia = t * dp / math.sqrt(n) if n > 1 else 0.0
        # alfa com os itens já recodificados (todos no mesmo sentido)
        recod = []
        for l in linhas:
            notas = [nota(l.get(c, "")) for c in cols]
            if len(notas) == 10 and all(x is not None for x in notas):
                recod.append([float((x - 1) if i % 2 == 0 else (5 - x)) for i, x in enumerate(notas)])
        r["sus"] = {
            "n": n, "media": round(media, 2), "dp": round(dp, 2), "mediana": statistics.median(pontos),
            "minimo": min(pontos), "maximo": max(pontos),
            "ic95": [round(media - meia, 2), round(media + meia, 2)],
            "media_aparada_10pct": round(media_aparada(pontos), 2),
            "acima_de_68_pct": round(100 * sum(p >= REFERENCIA_SUS for p in pontos) / n, 1),
            "adjetivo_da_media": adjetivo(media),
            "distribuicao_adjetivos": dict(Counter(adjetivo(p) for p in pontos).most_common()),
            "cronbach": cronbach(recod) if len(recod) >= 5 else None,
            "pontuacoes": sorted(pontos),
        }
        col_p2 = next((c for c in cab if c.startswith("P2.")), None)
        if col_p2:
            grupos: dict[str, list[float]] = {}
            for l in linhas:
                p = pontuacao_sus(l, cols)
                if p is not None:
                    grupos.setdefault(l.get(col_p2) or "(em branco)", []).append(p)
            r["sus"]["por_uso"] = {g: {"n": len(v), "media": round(statistics.mean(v), 2)} for g, v in grupos.items()}
    for prefixo in ("N1.", "N2."):
        col = next((c for c in cab if c.startswith(prefixo)), None)
        if col:
            r["novidade"][col] = resumo_item([l.get(col, "") for l in linhas])
    col_n3 = next((c for c in cab if c.startswith("N3.")), None)
    if col_n3:
        r["abertas"] = [l[col_n3] for l in linhas if l.get(col_n3)]
    return r


def tabela_itens(itens: dict) -> list[str]:
    linhas = ["| Item | n | N/A | Mediana | Moda | Média (DP) | Concordância (4–5) | 1 / 2 / 3 / 4 / 5 |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for nome, i in itens.items():
        curto = nome if len(nome) <= 95 else nome[:92] + "…"
        if i["n"]:
            dp = f" ({i['dp']:.2f})" if i.get("dp") is not None else ""
            moda = "/".join(str(m) for m in i["moda"])
            d = i["distribuicao"]
            linhas.append(f"| {curto} | {i['n']} | {i['nao_se_aplica']} | {i['mediana']} | {moda} | "
                          f"{i['media']:.2f}{dp} | {i['concordancia_pct']:.0f}% | "
                          f"{d['1']} / {d['2']} / {d['3']} / {d['4']} / {d['5']} |")
        else:
            linhas.append(f"| {curto} | 0 | {i['nao_se_aplica']} | — | — | — | — | — |")
    return linhas


def markdown(res: dict) -> str:
    out = ["# Resultados da avaliação por pares", "",
           "> Gerado por `scripts/analisar_avaliacao.py`. Fatos observados (contagens e estatísticas); "
           "a interpretação está no documento da Tarefa 5.", ""]
    c = res.get("completo")
    if c:
        out += [f"## Questionário completo ({c['respostas']} respostas)", ""]
        for col, dist in c["perfil"].items():
            out.append(f"- **{col}** " + "; ".join(f"{k}: {v}" for k, v in dist.items()))
        out.append("")
        for letra, b in c["blocos"].items():
            alfa = b["cronbach"]
            alfa_txt = (f"alfa de Cronbach {alfa['alfa']:.2f} ({alfa['casos_completos']} casos completos, "
                        f"{alfa['itens']} itens)" if alfa["alfa"] is not None
                        else f"alfa não calculado ({alfa['casos_completos']} casos completos)")
            out += [f"### Bloco {letra} — {b['nome']}", "",
                    f"Todas as respostas do bloco: média {b['media_das_respostas']}, mediana "
                    f"{b['mediana_das_respostas']}, concordância {b['concordancia_pct']}%; {alfa_txt}.", ""]
            out += tabela_itens({k: v for k, v in c["itens"].items() if k.startswith(letra)}) + [""]
        if c["e1"]:
            e = c["e1"]
            out += ["### E1 — pergunta objetiva (raiz da AST em `r = 2 + 3 * 4`)", "",
                    f"{e['acertos']} acertos em {e['respondidas']} respostas ({e['acerto_pct']}%). "
                    + "; ".join(f"{k}: {v}" for k, v in e["distribuicao"].items()), ""]
        for col, textos in c["abertas"].items():
            out += [f"### {col}", ""] + [f"- {t}" for t in textos] + [""]
    s = res.get("sus")
    if s:
        out += [f"## Formulário SUS e novidade ({s['respostas']} respostas)", ""]
        for col, dist in s["perfil"].items():
            out.append(f"- **{col}** " + "; ".join(f"{k}: {v}" for k, v in dist.items()))
        out.append("")
        if s["sus"]:
            q = s["sus"]
            alfa = f"{q['cronbach']:.2f}" if q["cronbach"] is not None else "não calculado"
            out += ["### SUS", "",
                    "| Medida | Valor |", "| --- | --- |",
                    f"| Respostas completas | {q['n']} |",
                    f"| Média (DP) | {q['media']:.2f} ({q['dp']:.2f}) |",
                    f"| IC 95% da média | {q['ic95'][0]:.1f} a {q['ic95'][1]:.1f} |",
                    f"| Mediana | {q['mediana']} |",
                    f"| Mínimo – máximo | {q['minimo']} – {q['maximo']} |",
                    f"| Média aparada a 10% | {q['media_aparada_10pct']:.2f} |",
                    f"| Respondentes com SUS ≥ 68 | {q['acima_de_68_pct']}% |",
                    f"| Adjetivo da média (Bangor et al., 2008) | {q['adjetivo_da_media']} |",
                    f"| Alfa de Cronbach (itens recodificados) | {alfa} |", ""]
            if q.get("por_uso"):
                out += ["Por forma de uso: " + "; ".join(f"{g}: n = {v['n']}, média {v['media']}"
                                                         for g, v in q["por_uso"].items()), ""]
            out += tabela_itens(s["itens"]) + [""]
        if s["novidade"]:
            out += ["### Perguntas sobre a novidade", ""] + tabela_itens(s["novidade"]) + [""]
        if s["abertas"]:
            out += ["### N3 — comentários", ""] + [f"- {t}" for t in s["abertas"]] + [""]
    return "\n".join(out)


def graficos(res: dict, prefixo: Path) -> list[str]:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return []
    gerados = []
    cores = ["#b2182b", "#ef8a62", "#d9d9d9", "#67a9cf", "#2166ac"]
    itens = {}
    if res.get("completo"):
        itens.update({k: v for k, v in res["completo"]["itens"].items() if v["n"]})
    if res.get("sus"):
        itens.update({k: v for k, v in res["sus"]["novidade"].items() if v["n"]})
    if itens:
        nomes = [re.match(r"^(\w+)\.", k).group(1) for k in itens]
        fig, ax = plt.subplots(figsize=(7.2, 0.32 * len(itens) + 1.2))
        for i, (k, v) in enumerate(itens.items()):
            d = [v["distribuicao"][str(j)] / v["n"] * 100 for j in range(1, 6)]
            esquerda = -(d[0] + d[1] + d[2] / 2)
            for j in range(5):
                ax.barh(i, d[j], left=esquerda, color=cores[j], edgecolor="white", linewidth=0.6)
                esquerda += d[j]
        ax.axvline(0, color="#555", linewidth=0.8)
        ax.set_yticks(range(len(itens)), [f"{n} (n={v['n']})" for n, v in zip(nomes, itens.values())], fontsize=8)
        ax.invert_yaxis()
        ax.set_xlim(-40, 100)
        ax.set_xticks([-40, -20, 0, 25, 50, 75, 100], ["40%", "20%", "0", "25%", "50%", "75%", "100%"], fontsize=8)
        ax.set_xlabel("← discordância (1–2)   neutro (3) centrado em 0   concordância (4–5) →", fontsize=8)
        from matplotlib.patches import Patch
        ax.legend([Patch(color=c) for c in cores], ["1", "2", "3", "4", "5"], ncol=5, fontsize=7,
                  loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        fig.tight_layout()
        caminho = prefixo.with_name(prefixo.name + "-likert.png")
        fig.savefig(caminho, dpi=200)
        plt.close(fig)
        gerados.append(str(caminho))
    e1 = (res.get("completo") or {}).get("e1")
    if e1 and e1.get("respondidas"):
        ordem = ["Adição (+)", "Multiplicação (*)", "As duas no mesmo nível", "Não sei"]
        dist = e1["distribuicao"]
        rotulos = [o for o in ordem if o in dist] + [k for k in dist if k not in ordem]
        fig, ax = plt.subplots(figsize=(7.2, 1.8))
        cores_e1 = ["#2166ac" if r_.startswith("Adição") else "#bdbdbd" for r_ in rotulos]
        ax.barh(range(len(rotulos)), [dist[r_] for r_ in rotulos], color=cores_e1)
        for i, r_ in enumerate(rotulos):
            ax.text(dist[r_] + 0.08, i, str(dist[r_]), va="center", fontsize=8)
        ax.set_yticks(range(len(rotulos)), [r_ + (" (correta)" if r_.startswith("Adição") else "") for r_ in rotulos], fontsize=8)
        ax.invert_yaxis()
        ax.set_xlabel(f"Respostas (n = {e1['respondidas']})", fontsize=8)
        from matplotlib.ticker import MaxNLocator
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.tick_params(axis="x", labelsize=8)
        for s_ in ("top", "right"):
            ax.spines[s_].set_visible(False)
        fig.tight_layout()
        caminho = prefixo.with_name(prefixo.name + "-e1.png")
        fig.savefig(caminho, dpi=200)
        plt.close(fig)
        gerados.append(str(caminho))
    if res.get("sus") and res["sus"]["sus"]:
        q = res["sus"]["sus"]
        fig, ax = plt.subplots(figsize=(7.2, 2.0))
        ax.scatter(q["pontuacoes"], [0] * q["n"], s=40, color="#2166ac", alpha=0.7, zorder=3)
        ax.errorbar(q["media"], 0.35, xerr=[[q["media"] - q["ic95"][0]], [q["ic95"][1] - q["media"]]],
                    fmt="D", color="#111", capsize=4, zorder=3)
        ax.text(q["media"], 0.55, f"média {q['media']:.1f} (IC 95%)", ha="center", fontsize=8)
        for limite, nome in ADJETIVOS[:-1]:
            ax.axvline(limite, color="#999", linestyle=":", linewidth=0.8)
            ax.text(limite, -0.55, f"{nome}\n{limite:.1f}", ha="center", fontsize=7, color="#555")
        ax.axvline(REFERENCIA_SUS, color="#b2182b", linewidth=0.8)
        ax.text(REFERENCIA_SUS, 0.8, "referência 68", ha="center", fontsize=7, color="#b2182b")
        ax.set_xlim(0, 100)
        ax.set_ylim(-0.9, 1.0)
        ax.set_yticks([])
        ax.set_xlabel("Pontuação SUS por respondente (0–100)", fontsize=8)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        fig.tight_layout()
        caminho = prefixo.with_name(prefixo.name + "-sus.png")
        fig.savefig(caminho, dpi=200)
        plt.close(fig)
        gerados.append(str(caminho))
    return gerados


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--completo", type=Path, help="CSV do questionário completo")
    ap.add_argument("--sus", type=Path, help="CSV do formulário SUS e novidade")
    ap.add_argument("--saida", type=Path, default=Path("docs/avaliacao/resultados"))
    args = ap.parse_args()
    res = {}
    if args.completo:
        res["completo"] = analisar_completo(ler_csv(args.completo))
    if args.sus:
        res["sus"] = analisar_sus(ler_csv(args.sus))
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.with_suffix(".json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    args.saida.with_suffix(".md").write_text(markdown(res), encoding="utf-8")
    for g in graficos(res, args.saida):
        print("gráfico:", g)
    print("resultados:", args.saida.with_suffix(".md"))


if __name__ == "__main__":
    main()
