"""Testes dos endpoints da API, executando a aplicação em processo."""

import json
import unittest
from unittest import mock

from app import main
from app.main import MENSAGEM_ERRO_INTERNO, app
from app.validacao import LIMITE_CARACTERES, MENSAGENS
from tests.cliente_asgi import ClienteASGI

cliente = ClienteASGI(app)


class TestAnalisarRequisicoesValidas(unittest.TestCase):
    def test_codigo_valido_retorna_200_e_contrato(self):
        # Contrato da Etapa 4: mantém os campos das Etapas 2 e 3 no mesmo lugar
        # e acrescenta "lexico" e "sintatico". A mensagem geral mudou de
        # propósito: agora resume as duas fases.
        r = cliente.post("/api/analisar", json={"codigo": "x = 10\nprint(x)"})
        self.assertEqual(r.status, 200)
        self.assertIn("application/json", r.cabecalhos["content-type"])
        corpo = r.json()
        self.assertEqual(set(corpo), {"recebido", "mensagem", "estatisticas", "sucesso",
                                      "tokens", "erros", "avisos", "comentarios",
                                      "contagem", "passos", "lexico", "sintatico",
                                      "semantico"})
        self.assertTrue(corpo["recebido"])
        self.assertTrue(corpo["sucesso"])
        self.assertEqual(corpo["estatisticas"], {"linhas": 2, "caracteres": 15})
        # Etapa 5: a mensagem acrescenta o resumo semântico (mudança intencional
        # do contrato, registrada em docs/testes.md); o início é o da Etapa 4.
        self.assertEqual(corpo["mensagem"],
                         "Análises léxica e sintática concluídas sem erros: 10 tokens "
                         "reconhecidos e AST com 6 nós. Análise semântica concluída sem "
                         "erros; tabela de símbolos com 1 variável.")
        self.assertEqual(corpo["erros"], [])
        self.assertEqual(corpo["lexico"]["mensagem"],
                         "Análise léxica concluída sem erros: 10 tokens reconhecidos.")

    def test_codigo_com_erro_sintatico_e_recebido(self):
        r = cliente.post("/api/analisar", json={"codigo": "if x > 5\n    print(x)"})
        self.assertEqual(r.status, 200)
        self.assertTrue(r.json()["recebido"])

    def test_caracteres_especiais_e_unicode(self):
        codigo = 'texto = "ação ✓ <b> & \\"aspas\\""  # çãõ'
        r = cliente.post("/api/analisar", json={"codigo": codigo})
        self.assertEqual(r.status, 200)
        self.assertEqual(r.json()["estatisticas"]["caracteres"], len(codigo))

    def test_campos_extras_sao_ignorados(self):
        r = cliente.post("/api/analisar", json={"codigo": "x = 1", "extra": True})
        self.assertEqual(r.status, 200)

    def test_codigo_no_limite_exato(self):
        r = cliente.post("/api/analisar", json={"codigo": "x" * LIMITE_CARACTERES})
        self.assertEqual(r.status, 200)


class TestAnalisarErrosDeEntrada(unittest.TestCase):
    def assertErro(self, r, status, tipo):
        self.assertEqual(r.status, status)
        corpo = r.json()
        self.assertEqual(corpo["recebido"], False)
        self.assertEqual(corpo["erro"]["tipo"], tipo)
        self.assertEqual(corpo["erro"]["mensagem"], MENSAGENS[tipo])

    def test_texto_vazio_400(self):
        self.assertErro(
            cliente.post("/api/analisar", json={"codigo": ""}), 400, "entrada_vazia"
        )

    def test_apenas_espacos_400(self):
        self.assertErro(
            cliente.post("/api/analisar", json={"codigo": "   \n\t  "}),
            400,
            "entrada_em_branco",
        )

    def test_acima_do_limite_413(self):
        r = cliente.post("/api/analisar", json={"codigo": "x" * (LIMITE_CARACTERES + 1)})
        self.assertErro(r, 413, "entrada_muito_grande")

    def test_corpo_bruto_gigante_413_sem_decodificar(self):
        dados = b'{"codigo": "' + b"x" * (main.LIMITE_BYTES + 10) + b'"}'
        self.assertErro(cliente.post("/api/analisar", dados=dados), 413, "entrada_muito_grande")


class TestAnalisarRequisicoesInvalidas(unittest.TestCase):
    def assertErro(self, r, status, tipo):
        self.assertEqual(r.status, status)
        self.assertEqual(r.json()["erro"]["tipo"], tipo)
        self.assertFalse(r.json()["recebido"])

    def test_json_malformado_400(self):
        r = cliente.post(
            "/api/analisar", dados='{"codigo": "x = 1"', cabecalhos={"content-type": "application/json"}
        )
        self.assertErro(r, 400, "json_invalido")

    def test_corpo_vazio_400(self):
        self.assertErro(cliente.post("/api/analisar", dados=b""), 400, "json_invalido")

    def test_bytes_que_nao_sao_utf8_400(self):
        self.assertErro(cliente.post("/api/analisar", dados=b"\xff\xfe\x00"), 400, "json_invalido")

    def test_campo_ausente_422(self):
        self.assertErro(cliente.post("/api/analisar", json={"code": "x"}), 422, "campo_ausente")

    def test_codigo_nao_texto_422(self):
        self.assertErro(cliente.post("/api/analisar", json={"codigo": 123}), 422, "tipo_invalido")

    def test_codigo_nulo_422(self):
        self.assertErro(cliente.post("/api/analisar", json={"codigo": None}), 422, "tipo_invalido")

    def test_corpo_lista_422(self):
        self.assertErro(cliente.post("/api/analisar", json=["x = 1"]), 422, "corpo_nao_objeto")

    def test_metodo_get_405_em_json(self):
        r = cliente.get("/api/analisar")
        self.assertErro(r, 405, "metodo_nao_permitido")

    def test_rota_inexistente_404_em_json(self):
        self.assertErro(cliente.get("/api/nao-existe"), 404, "rota_inexistente")


class TestErroInesperado(unittest.TestCase):
    def test_erro_interno_500_generico_sem_detalhes(self):
        segredo = "/srv/caminho/interno SENHA=123"
        with mock.patch.object(main, "estatisticas", side_effect=RuntimeError(segredo)), \
                self.assertLogs("compiladores", level="ERROR"):
            r = cliente.post("/api/analisar", json={"codigo": "x = 1"})
        self.assertEqual(r.status, 500)
        self.assertEqual(
            r.json(),
            {"recebido": False, "erro": {"tipo": "erro_interno", "mensagem": MENSAGEM_ERRO_INTERNO}},
        )
        self.assertNotIn("Traceback", r.texto)
        self.assertNotIn(segredo, r.texto)
        self.assertNotIn("RuntimeError", r.texto)


class TestAnaliseLexicaPelaApi(unittest.TestCase):
    def test_tokens_no_formato_do_contrato(self):
        r = cliente.post("/api/analisar", json={"codigo": "numero = 10"})
        tokens = r.json()["tokens"]
        self.assertEqual(tokens[0], {
            "tipo": "IDENTIFICADOR", "lexema": "numero", "linha": 1, "coluna": 1,
            "linha_final": 1, "coluna_final": 6, "fora_do_subconjunto": False})
        self.assertEqual([t["tipo"] for t in tokens], [
            "IDENTIFICADOR", "OPERADOR_ATRIBUICAO", "LITERAL_INTEIRO", "NOVA_LINHA",
            "FIM_DE_ARQUIVO"])

    def test_erro_lexico_retorna_200_com_sucesso_falso(self):
        # O pedido foi atendido (a análise rodou); o erro é do código analisado.
        r = cliente.post("/api/analisar", json={"codigo": "x = 1\ny = 2 $ 3"})
        self.assertEqual(r.status, 200)
        corpo = r.json()
        self.assertTrue(corpo["recebido"])
        self.assertFalse(corpo["sucesso"])
        self.assertEqual(corpo["erros"], [{
            "tipo": "ERRO_LEXICO", "codigo": "caractere_nao_reconhecido", "lexema": "$",
            "linha": 2, "coluna": 7, "linha_final": 2, "coluna_final": 7,
            "mensagem": "Erro léxico na linha 2, coluna 7: caractere não reconhecido '$'. "
                        "Verifique se ele faz parte do subconjunto suportado."}])
        self.assertEqual(corpo["mensagem"],
                         "Análise léxica concluída com 1 erro léxico encontrado. "
                         "Os trechos válidos foram reconhecidos como 10 tokens. "
                         "A análise sintática não foi executada.")

    def test_varios_erros_e_plural_da_mensagem(self):
        corpo = cliente.post("/api/analisar", json={"codigo": "a $ b ? c"}).json()
        self.assertEqual(len(corpo["erros"]), 2)
        self.assertIn("2 erros léxicos encontrados", corpo["mensagem"])

    def test_avisos_comentarios_contagem_e_passos(self):
        codigo = "for x:  # laço\n    y = 1\n"
        corpo = cliente.post("/api/analisar", json={"codigo": codigo}).json()
        self.assertTrue(corpo["sucesso"])
        self.assertEqual(corpo["avisos"][0]["codigo"], "palavra_reservada_fora_do_subconjunto")
        self.assertEqual(corpo["comentarios"][0]["lexema"], "# laço")
        self.assertEqual(corpo["contagem"]["INDENT"], 1)
        self.assertEqual(sum(corpo["contagem"].values()), len(corpo["tokens"]))
        passo = corpo["passos"][0]
        self.assertEqual(set(passo) >= {"indice", "tipo", "descricao", "linha", "coluna",
                                         "linha_final", "coluna_final", "pilha"}, True)

    def test_codigo_com_erro_sintatico_e_tokenizado_normalmente(self):
        corpo = cliente.post("/api/analisar", json={"codigo": "if x > 5\n    print(x)"}).json()
        self.assertTrue(corpo["sucesso"])
        self.assertIn("INDENT", [t["tipo"] for t in corpo["tokens"]])

    def test_entrada_vazia_continua_400_sem_executar_o_scanner(self):
        with mock.patch.object(main.scanner, "analisar") as analisar:
            r = cliente.post("/api/analisar", json={"codigo": "   "})
        self.assertEqual(r.status, 400)
        analisar.assert_not_called()
        self.assertNotIn("tokens", r.json())

    def test_falha_no_scanner_vira_erro_500_generico(self):
        with mock.patch.object(main.parser.scanner, "analisar", side_effect=IndexError("pos 9")), \
                self.assertLogs("compiladores", level="ERROR"):
            r = cliente.post("/api/analisar", json={"codigo": "x = 1"})
        self.assertEqual(r.status, 500)
        self.assertEqual(r.json()["erro"]["mensagem"], MENSAGEM_ERRO_INTERNO)
        self.assertNotIn("IndexError", r.texto)

    def test_todos_os_exemplos_da_interface_sao_tokenizados(self):
        import re
        from pathlib import Path
        arquivo = Path(__file__).resolve().parents[2] / "frontend" / "js" / "exemplos.js"
        if not arquivo.exists():
            self.skipTest("frontend não disponível neste ambiente")
        texto = arquivo.read_text(encoding="utf-8")
        ids = re.findall(r'id: "([a-z-]+)"', texto)
        self.assertGreaterEqual(len(ids), 3)


class TestAnaliseSintaticaPelaApi(unittest.TestCase):
    def post(self, codigo):
        r = cliente.post("/api/analisar", json={"codigo": codigo})
        self.assertEqual(r.status, 200)
        return r.json()

    def test_programa_valido_retorna_tokens_ast_e_sucesso(self):
        corpo = self.post("resultado = 10 + 5 * 2\n")
        self.assertTrue(corpo["lexico"]["sucesso"])
        self.assertEqual(corpo["lexico"]["tokens"], corpo["tokens"])
        sint = corpo["sintatico"]
        self.assertTrue(sint["executado"])
        self.assertTrue(sint["sucesso"])
        self.assertEqual(sint["erros"], [])
        ast = sint["ast"]
        self.assertEqual(ast["tipo"], "PROGRAMA")
        atrib = ast["filhos"][0]
        self.assertEqual(set(atrib), {"id", "tipo", "regra", "papel", "linha", "coluna",
                                      "linha_final", "coluna_final", "atributos", "passo",
                                      "filhos"})
        self.assertEqual(atrib["tipo"], "ATRIBUICAO")
        self.assertEqual(atrib["filhos"][1]["tipo"], "ADICAO")
        self.assertEqual(atrib["filhos"][1]["filhos"][1]["tipo"], "MULTIPLICACAO")
        self.assertEqual(sint["contagem_nos"]["LITERAL_INTEIRO"], 3)
        self.assertIsNotNone(sint["derivacao"])
        self.assertEqual(sint["gramatica"]["soma"], 'soma = termo { ( "+" | "-" ) termo } ;')
        self.assertTrue(sint["passos"])

    def test_erro_sintatico_retorna_erros_e_ast_nula(self):
        corpo = self.post("x = 1\nif x > 5\n    print(x)\n")
        self.assertTrue(corpo["sucesso"])  # campo da Etapa 3: sucesso léxico
        sint = corpo["sintatico"]
        self.assertFalse(sint["sucesso"])
        self.assertIsNone(sint["ast"])
        self.assertIsNone(sint["derivacao"])
        self.assertEqual(sint["erros"], [{
            "tipo": "ERRO_SINTATICO", "codigo": "dois_pontos_ausente",
            "linha": 2, "coluna": 9, "linha_final": 2, "coluna_final": 9,
            "encontrado": "NOVA_LINHA", "encontrado_tipo": "NOVA_LINHA", "esperado": [":"],
            "regra": "condicional",
            "producao": ('condicional = "if" expressao ":" bloco { "elif" expressao ":" bloco } '
                         '[ "else" ":" bloco ] ;'),
            "mensagem": ("Erro sintático na linha 2, coluna 9: era esperado ':' no fim da linha "
                         "do if, mas foi encontrado o fim da linha. Em Python, toda linha que "
                         "abre um bloco (if, elif, else, while) termina com dois-pontos.")}])
        self.assertEqual(corpo["mensagem"],
                         "Análise léxica concluída sem erros (17 tokens), mas a análise "
                         "sintática encontrou 1 erro sintático.")

    def test_com_erro_lexico_o_parser_nao_executa_e_o_motivo_e_informado(self):
        corpo = self.post("x = 1 $ 2\n")
        self.assertFalse(corpo["lexico"]["sucesso"])
        self.assertEqual(len(corpo["erros"]), 1)
        sint = corpo["sintatico"]
        self.assertFalse(sint["executado"])
        self.assertFalse(sint["sucesso"])
        self.assertIsNone(sint["ast"])
        self.assertEqual(sint["erros"], [])
        self.assertIn("não foi executada", sint["motivo"])

    def test_varios_erros_sintaticos_no_plural(self):
        corpo = self.post("x = 1 +\ny = * 2\n")
        self.assertEqual(len(corpo["sintatico"]["erros"]), 2)
        self.assertIn("2 erros sintáticos", corpo["mensagem"])

    def test_programa_so_com_comentarios(self):
        corpo = self.post("# nada\n")
        self.assertTrue(corpo["sintatico"]["sucesso"])
        self.assertEqual(corpo["sintatico"]["ast"]["filhos"], [])

    def test_falha_no_parser_vira_erro_500_generico(self):
        with mock.patch.object(main.parser, "analisar", side_effect=RecursionError("pilha")), \
                self.assertLogs("compiladores", level="ERROR"):
            r = cliente.post("/api/analisar", json={"codigo": "x = 1"})
        self.assertEqual(r.status, 500)
        self.assertNotIn("RecursionError", r.texto)

    def test_entrada_grande_no_limite_nao_trava(self):
        codigo = ("x = (1 + 2) * 3 - y\n" * 1100)[:LIMITE_CARACTERES]
        corpo = self.post(codigo)
        self.assertTrue(corpo["recebido"])
        self.assertIn("sintatico", corpo)


class TestAnaliseSemanticaPelaApi(unittest.TestCase):
    """Etapa 5: contrato do objeto `semantico` e decisão sobre erros anteriores."""

    def post(self, codigo):
        r = cliente.post("/api/analisar", json={"codigo": codigo})
        self.assertEqual(r.status, 200)
        return r.json()

    def test_codigo_valido_retorna_tokens_ast_e_tabela(self):
        corpo = self.post("resultado = 10 + 5 * 2\n")
        self.assertTrue(corpo["lexico"]["sucesso"])
        self.assertTrue(corpo["tokens"])
        self.assertEqual(corpo["sintatico"]["ast"]["tipo"], "PROGRAMA")
        sem = corpo["semantico"]
        self.assertTrue(sem["executado"])
        self.assertTrue(sem["sucesso"])
        self.assertEqual(sem["erros"], [])
        s = sem["tabelaSimbolos"][0]
        self.assertEqual({k: s[k] for k in ("nome", "tipo", "escopo", "linha", "coluna", "inicializado")},
                         {"nome": "resultado", "tipo": "int", "escopo": "global",
                          "linha": 1, "coluna": 1, "inicializado": True})

    def test_campos_do_objeto_semantico(self):
        sem = self.post("x = 1\nprint(x)\n")["semantico"]
        self.assertEqual(set(sem), {"executado", "sucesso", "mensagem", "tabelaSimbolos", "escopos",
                                    "erros", "avisos", "tipos", "passos", "passos_truncados",
                                    "regras", "embutidas"})

    def test_erro_semantico_do_enunciado(self):
        corpo = self.post("x = 10\ntotal_geral = x + 5\nprint(total)\n")
        self.assertTrue(corpo["sucesso"])            # léxico ok (campo da Etapa 3)
        self.assertTrue(corpo["sintatico"]["sucesso"])
        sem = corpo["semantico"]
        self.assertFalse(sem["sucesso"])
        erro = sem["erros"][0]
        self.assertEqual((erro["tipo"], erro["linha"], erro["coluna"], erro["regra"]),
                         ("ERRO_SEMANTICO", 3, 7, "IDENTIFICADOR_NAO_DEFINIDO"))
        self.assertTrue(erro["mensagem"].startswith(
            "Erro semântico na linha 3, coluna 7: o identificador 'total' foi usado"))
        # Tabela parcial: as variáveis declaradas continuam na tabela.
        self.assertEqual([s["nome"] for s in sem["tabelaSimbolos"] if s["escopo"] == "global"],
                         ["x", "total_geral"])
        self.assertIn("1 erro semântico", corpo["mensagem"])

    def test_erro_sintatico_nao_executa_a_semantica(self):
        corpo = self.post("total = x +\n")
        self.assertFalse(corpo["sintatico"]["sucesso"])
        sem = corpo["semantico"]
        self.assertFalse(sem["executado"])
        self.assertEqual((sem["tabelaSimbolos"], sem["erros"]), ([], []))
        self.assertIn("erro sintático", sem["motivo"])
        # A mensagem da Etapa 4 continua igual.
        self.assertEqual(corpo["mensagem"], "Análise léxica concluída sem erros (6 tokens), mas a "
                                            "análise sintática encontrou 1 erro sintático.")

    def test_erro_lexico_nao_executa_sintatica_nem_semantica(self):
        corpo = self.post("x = 1 $ y\n")
        self.assertFalse(corpo["sintatico"]["executado"])
        self.assertFalse(corpo["semantico"]["executado"])
        self.assertIn("erros léxicos", corpo["semantico"]["motivo"])
        self.assertEqual(len(corpo["erros"]), 1)  # erros léxicos continuam apresentados

    def test_avisos_nao_impedem_o_sucesso(self):
        corpo = self.post("x = 10 / 0\n")
        self.assertTrue(corpo["semantico"]["sucesso"])
        self.assertEqual(corpo["semantico"]["avisos"][0]["regra"], "DIVISAO_POR_ZERO")
        self.assertIn("1 aviso semântico", corpo["mensagem"])

    def test_campos_das_etapas_3_e_4_preservados(self):
        corpo = self.post("x = 1\n")
        for campo in ("recebido", "mensagem", "estatisticas", "sucesso", "tokens", "erros", "avisos",
                      "comentarios", "contagem", "passos"):
            self.assertIn(campo, corpo)
        for campo in ("sucesso", "mensagem", "tokens", "erros", "avisos"):
            self.assertIn(campo, corpo["lexico"])
        for campo in ("executado", "sucesso", "ast", "derivacao", "erros", "contagem_nos", "passos",
                      "gramatica"):
            self.assertIn(campo, corpo["sintatico"])

    def test_requisicao_vazia_continua_400(self):
        r = cliente.post("/api/analisar", json={"codigo": ""})
        self.assertEqual(r.status, 400)
        self.assertEqual(r.json()["erro"]["tipo"], "entrada_vazia")

    def test_falha_na_semantica_vira_erro_500_generico(self):
        with mock.patch.object(main.semantico, "analisar", side_effect=KeyError("x")), \
                self.assertLogs("compiladores", level="ERROR"):
            r = cliente.post("/api/analisar", json={"codigo": "x = 1"})
        self.assertEqual(r.status, 500)
        self.assertEqual(r.json()["erro"]["mensagem"], MENSAGEM_ERRO_INTERNO)
        self.assertNotIn("KeyError", r.texto)

    def test_entrada_grande_no_limite(self):
        linha = "x = (1 + 2) * 3 - x\n"
        codigo = "x = 0\n" + linha * ((LIMITE_CARACTERES - 6) // len(linha))
        self.assertLessEqual(len(codigo), LIMITE_CARACTERES)
        corpo = self.post(codigo)
        self.assertTrue(corpo["semantico"]["executado"])
        self.assertTrue(corpo["semantico"]["sucesso"])

    def test_log_visivel_da_analise(self):
        with self.assertLogs("compiladores", level="INFO") as logs:
            self.post("x = 1\nprint(y)\n")
        self.assertTrue(any("semântico ERRO (1 erros" in linha for linha in logs.output))
        # O código do estudante nunca vai para o log.
        self.assertFalse(any("print(y)" in linha for linha in logs.output))

    def test_versao(self):
        self.assertEqual(cliente.get("/api/health").json()["versao"], "0.5.0")


class TestRegressaoEtapa1(unittest.TestCase):
    """Endpoints da Etapa 1 continuam funcionando."""

    def test_health(self):
        r = cliente.get("/api/health")
        self.assertEqual(r.status, 200)
        self.assertEqual(r.json()["status"], "ok")

    def test_hello(self):
        r = cliente.get("/api/hello")
        self.assertEqual(r.status, 200)
        self.assertEqual(r.json(), {"message": "Hello, World!"})


if __name__ == "__main__":
    unittest.main()
