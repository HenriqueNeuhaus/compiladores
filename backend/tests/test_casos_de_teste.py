"""Executa os casos de teste documentados (CT-01, CT-02, ...).

Os casos ficam em `casos_de_teste.json`, a mesma fonte que gera
`docs/casos-de-teste.md`. Cada caso informa a categoria, a entrada (ou um
gerador para entradas grandes), as análises envolvidas e o resultado esperado.

- O resultado das análises léxica e sintática (ou da validação da API) deve
  ser exatamente o esperado.
- Etapa 5: os casos com campos `semantico_*` também verificam a análise
  semântica (executada ou não, sucesso, regras violadas em ordem, posição do
  primeiro diagnóstico, símbolos da tabela e seus tipos). Os antigos casos
  `previsto_etapa5` (CT-34 a CT-38) passaram a `implementado`.
"""

import json
import unittest
from pathlib import Path

from app import parser, semantico
from app.main import app
from tests.cliente_asgi import ClienteASGI
from tests.test_parser import resumo

ARQUIVO = Path(__file__).with_name("casos_de_teste.json")
CASOS = json.loads(ARQUIVO.read_text(encoding="utf-8"))["casos"]


def entrada_de(caso: dict) -> str:
    if "entrada" in caso:
        return caso["entrada"]
    g = caso["gerador"]
    if g["tipo"] == "repetir":
        return g["texto"] * g["vezes"]
    if g["tipo"] == "aninhar":
        return g["prefixo"] + g["abre"] * g["n"] + g["miolo"] + g["fecha"] * g["n"] + g["sufixo"]
    raise ValueError(f"gerador desconhecido: {g['tipo']}")


class TestCasosDocumentados(unittest.TestCase):
    def test_ids_sequenciais_e_campos(self):
        for i, caso in enumerate(CASOS, start=1):
            self.assertEqual(caso["id"], f"CT-{i:02d}")
            for campo in ("categoria", "titulo", "analise", "resultado_esperado", "esperado", "criterios", "status"):
                self.assertIn(campo, caso, caso["id"])
            self.assertEqual(caso["status"], "implementado")

    def test_todas_as_categorias_presentes(self):
        categorias = {c["categoria"] for c in CASOS}
        self.assertEqual(categorias, {
            "válido", "erro léxico", "erro sintático", "erro semântico", "caso de borda",
        })

    def test_casos_lexicos_e_sintaticos(self):
        for caso in CASOS:
            if caso.get("via") == "api":
                continue
            with self.subTest(caso["id"], titulo=caso["titulo"]):
                esperado = caso["esperado"]
                lexico, sintatico = parser.analisar(entrada_de(caso))
                self.assertEqual(lexico.sucesso, esperado["lexico_sucesso"])
                if "erros_lexicos" in esperado:
                    self.assertEqual([e.codigo for e in lexico.erros], esperado["erros_lexicos"])
                if esperado.get("avisos_lexicos"):
                    self.assertTrue(lexico.avisos)
                self.assertEqual(sintatico["executado"], esperado["sintatico_executado"])
                if not esperado["sintatico_executado"]:
                    self.assertIn("motivo", sintatico)
                    continue
                self.assertEqual(sintatico["sucesso"], esperado["sintatico_sucesso"])
                if "erros_sintaticos" in esperado:
                    self.assertEqual([e["codigo"] for e in sintatico["erros"]], esperado["erros_sintaticos"])
                    self.assertIsNone(sintatico["ast"])
                    for erro in sintatico["erros"]:
                        for campo in ("linha", "coluna", "encontrado", "esperado", "regra", "mensagem"):
                            self.assertIn(campo, erro)
                if "regra" in esperado:
                    self.assertEqual(sintatico["erros"][0]["regra"], esperado["regra"])
                if "ast" in esperado:
                    self.assertEqual(resumo(sintatico["ast"]), esperado["ast"])
                if "passos_truncados" in esperado:
                    self.assertEqual(sintatico["passos_truncados"], esperado["passos_truncados"])

    def test_casos_da_api(self):
        for caso in CASOS:
            if caso.get("via") != "api":
                continue
            with self.subTest(caso["id"], titulo=caso["titulo"]):
                resposta = ClienteASGI(app).post("/api/analisar", json={"codigo": entrada_de(caso)})
                self.assertEqual(resposta.status, caso["esperado"]["http"])
                self.assertEqual(resposta.json()["erro"]["tipo"], caso["esperado"]["tipo"])

    def test_casos_semanticos(self):
        com_semantica = [c for c in CASOS if "semantico_executado" in c["esperado"]]
        self.assertGreaterEqual(len(com_semantica), 13)
        for caso in com_semantica:
            with self.subTest(caso["id"], titulo=caso["titulo"]):
                esperado = caso["esperado"]
                lexico, sintatico = parser.analisar(entrada_de(caso))
                r = semantico.analisar(lexico.sucesso, sintatico)
                self.assertEqual(r["executado"], esperado["semantico_executado"])
                if not r["executado"]:
                    self.assertIn("motivo", r)
                    self.assertEqual((r["erros"], r["tabelaSimbolos"]), ([], []))
                    continue
                self.assertEqual(r["sucesso"], esperado["semantico_sucesso"])
                self.assertEqual([e["regra"] for e in r["erros"]], esperado["erros_semanticos"])
                self.assertEqual([a["regra"] for a in r["avisos"]], esperado["avisos_semanticos"])
                if "posicao_semantica" in esperado:
                    primeiro = min(r["erros"] + r["avisos"], key=lambda d: (d["linha"], d["coluna"]))
                    self.assertEqual([primeiro["linha"], primeiro["coluna"]], esperado["posicao_semantica"])
                if "simbolos" in esperado:
                    self.assertEqual([s["nome"] for s in r["tabelaSimbolos"]], esperado["simbolos"])
                for nome, tipo in esperado.get("tipos_simbolos", {}).items():
                    self.assertEqual(next(s["tipo"] for s in r["tabelaSimbolos"] if s["nome"] == nome), tipo)


if __name__ == "__main__":
    unittest.main()
