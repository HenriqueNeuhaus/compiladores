"""Testes do analisador semântico e da tabela de símbolos (Etapa 5).

Organização:
- uma classe por regra semântica, com casos POSITIVOS (programa válido, a
  regra não dispara) e NEGATIVOS (programa que viola a regra);
- escopos (embutido e global), sombreamento e blocos que não criam escopo;
- construções aninhadas, laços (ponto fixo) e caminhos alternativos;
- casos de borda (programa sem instruções, só atribuições, só expressões,
  fim no meio de uma construção);
- coerência das mensagens e dos campos (linha, coluna, regra, nó da AST);
- integração com o parser e consistência com a AST e com os tokens;
- oráculo: os programas são EXECUTADOS pelo próprio Python, e a exceção que
  ele lança (ou a ausência dela) é comparada com o que o analisador previu.
  Isso evita testes que só confirmam o comportamento atual do código.
"""

import random
import unittest

from app import parser, semantico


def sem(codigo: str) -> dict:
    lexico, sintatico = parser.analisar(codigo)
    assert lexico.sucesso, [e.mensagem for e in lexico.erros]
    assert sintatico["sucesso"], [e["mensagem"] for e in sintatico["erros"]]
    resultado = semantico.analisar(lexico.sucesso, sintatico)
    resultado["_ast"] = sintatico["ast"]
    return resultado


def regras(resultado: dict) -> list[str]:
    return [d["regra"] for d in resultado["erros"] + resultado["avisos"]]


def regras_erro(resultado: dict) -> list[str]:
    return [d["regra"] for d in resultado["erros"]]


def regras_aviso(resultado: dict) -> list[str]:
    return [d["regra"] for d in resultado["avisos"]]


def simbolo(resultado: dict, nome: str) -> dict:
    return next(s for s in resultado["tabelaSimbolos"] if s["nome"] == nome)


def nos(no: dict):
    yield no
    for f in no["filhos"]:
        yield from nos(f)


class BaseSemantica(unittest.TestCase):
    def assertSemErros(self, codigo: str) -> dict:
        r = sem(codigo)
        self.assertTrue(r["sucesso"], [e["mensagem"] for e in r["erros"]])
        self.assertEqual(r["erros"], [])
        return r

    def assertLimpo(self, codigo: str) -> dict:
        """Sem erros e sem avisos."""
        r = self.assertSemErros(codigo)
        self.assertEqual(r["avisos"], [], [a["mensagem"] for a in r["avisos"]])
        return r

    def assertErro(self, codigo: str, regra: str, linha: int | None = None, coluna: int | None = None) -> dict:
        r = sem(codigo)
        self.assertFalse(r["sucesso"])
        achados = [e for e in r["erros"] if e["regra"] == regra]
        self.assertTrue(achados, f"esperado {regra}, obtido {regras(r)}")
        if linha is not None:
            self.assertEqual(achados[0]["linha"], linha)
        if coluna is not None:
            self.assertEqual(achados[0]["coluna"], coluna)
        return achados[0]

    def assertAviso(self, codigo: str, regra: str, linha: int | None = None) -> dict:
        r = sem(codigo)
        achados = [a for a in r["avisos"] if a["regra"] == regra]
        self.assertTrue(achados, f"esperado aviso {regra}, obtido {regras(r)}")
        if linha is not None:
            self.assertEqual(achados[0]["linha"], linha)
        return achados[0]

    def assertSemRegra(self, codigo: str, regra: str) -> dict:
        r = sem(codigo)
        self.assertNotIn(regra, regras(r))
        return r


# ---------------------------------------------------------------------------
# Regras de erro
# ---------------------------------------------------------------------------

class TestIdentificadorNaoDefinido(BaseSemantica):
    def test_positivo_declarado_antes_do_uso(self):
        self.assertLimpo("x = 10\ny = x + 5\nprint(y)\n")

    def test_exemplo_do_enunciado(self):
        e = self.assertErro("x = 10\ntotal = x + 5\nprint(totl)\n", "IDENTIFICADOR_NAO_DEFINIDO", 3, 7)
        self.assertIn("'totl'", e["mensagem"])
        self.assertIn("Você quis dizer 'total'?", e["sugestao"])
        self.assertEqual(e["excecao_python"], "NameError")

    def test_mensagem_no_formato_didatico(self):
        e = self.assertErro("int_x = 1\nprint(total)\n", "IDENTIFICADOR_NAO_DEFINIDO")
        self.assertTrue(e["mensagem"].startswith("Erro semântico na linha 2, coluna 7: o identificador 'total' foi usado"))
        self.assertIn("Declare a variável antes de usá-la", e["mensagem"])

    def test_uso_antes_da_atribuicao_sugere_mover(self):
        e = self.assertErro("print(n)\nn = 5\n", "IDENTIFICADOR_NAO_DEFINIDO", 1, 7)
        self.assertIn("só recebe valor na linha 2", e["sugestao"])

    def test_variavel_usada_na_propria_atribuicao(self):
        self.assertErro("contador = contador + 1\n", "IDENTIFICADOR_NAO_DEFINIDO", 1, 12)

    def test_sem_erro_em_cascata_para_o_mesmo_nome(self):
        r = sem("print(z)\nprint(z + 1)\ny = z * 2\n")
        self.assertEqual(regras_erro(r), ["IDENTIFICADOR_NAO_DEFINIDO"])
        self.assertEqual(len(r["erros"][0]["outras_ocorrencias"]), 2)

    def test_sem_erro_de_tipo_derivado_de_nome_nao_definido(self):
        # 'z' não existe: não deve haver também um erro de tipo em 'z + "a"'.
        r = sem('y = z + "a"\nw = -z\nif z > 1:\n    print(1)\n')
        self.assertEqual(regras_erro(r), ["IDENTIFICADOR_NAO_DEFINIDO"])

    def test_nomes_diferentes_geram_erros_diferentes(self):
        r = sem("print(a, b)\n")
        self.assertEqual(regras_erro(r), ["IDENTIFICADOR_NAO_DEFINIDO"] * 2)


class TestFuncaoNaoDefinida(BaseSemantica):
    def test_positivo_funcoes_embutidas(self):
        self.assertLimpo('n = int(input("n: "))\nprint(abs(n), len("abc"), str(n), float(n))\n')

    def test_funcao_inexistente(self):
        e = self.assertErro("soma(1, 2)\n", "FUNCAO_NAO_DEFINIDA", 1, 1)
        self.assertEqual(e["coluna_final"], 4)  # só o nome é destacado
        self.assertIn("print", e["sugestao"])

    def test_erro_de_digitacao_sugere_a_funcao(self):
        e = self.assertErro('prnt("oi")\n', "FUNCAO_NAO_DEFINIDA")
        self.assertIn("'print()'", e["sugestao"])

    def test_argumentos_da_funcao_inexistente_sao_analisados(self):
        # O nome da função é resolvido antes dos argumentos, como no Python.
        r = sem("soma(x, 2)\n")
        self.assertEqual(regras_erro(r), ["FUNCAO_NAO_DEFINIDA", "IDENTIFICADOR_NAO_DEFINIDO"])


class TestNaoEFuncao(BaseSemantica):
    def test_positivo(self):
        self.assertLimpo("x = 3\nprint(x)\n")

    def test_chamar_variavel(self):
        e = self.assertErro("x = 3\nx(1)\n", "NAO_E_FUNCAO", 2, 1)
        self.assertEqual(e["excecao_python"], "TypeError")

    def test_chamar_funcao_embutida_sombreada(self):
        e = self.assertErro("print = 5\nprint(print)\n", "NAO_E_FUNCAO", 2)
        self.assertIn("esconde a função embutida print()", e["mensagem"])


class TestNumeroDeArgumentos(BaseSemantica):
    def test_positivo_quantidades_validas(self):
        self.assertLimpo('a = input()\nb = input("x")\nc = round(2.5)\nd = round(2.567, 2)\n'
                         'e = max(1, 2, 3)\nf = min("abc")\nprint()\nprint(a, b, c, d, e, f)\n')

    def test_poucos_argumentos(self):
        e = self.assertErro("n = abs()\n", "NUMERO_DE_ARGUMENTOS", 1, 5)
        self.assertIn("recebe 1 argumento, mas foi chamada com 0 argumentos", e["mensagem"])

    def test_argumentos_demais(self):
        e = self.assertErro('n = len("a", "b")\n', "NUMERO_DE_ARGUMENTOS")
        self.assertIn("2 argumentos", e["mensagem"])
        self.assertErro('t = input("a", "b")\n', "NUMERO_DE_ARGUMENTOS")
        self.assertErro("r = round(1, 2, 3)\n", "NUMERO_DE_ARGUMENTOS")

    def test_max_sem_argumentos(self):
        e = self.assertErro("m = max()\n", "NUMERO_DE_ARGUMENTOS")
        self.assertIn("pelo menos 1 argumento", e["mensagem"])


class TestTipoDeArgumento(BaseSemantica):
    def test_positivo(self):
        self.assertLimpo('n = len("texto")\nm = abs(-2.5)\nk = max(1, 2.5)\nj = min("a", "b")\nprint(n, m, k, j)\n')

    def test_len_de_numero(self):
        e = self.assertErro("n = len(5)\n", "TIPO_DE_ARGUMENTO", 1, 9)
        self.assertIn("str(5)", e["sugestao"])

    def test_abs_de_texto(self):
        self.assertErro('n = abs("3")\n', "TIPO_DE_ARGUMENTO")

    def test_max_misturando_tipos(self):
        self.assertErro('m = max(1, "a")\n', "TIPO_DE_ARGUMENTO")

    def test_min_com_um_numero(self):
        self.assertErro("m = min(5)\n", "TIPO_DE_ARGUMENTO")

    def test_round_com_casas_reais(self):
        self.assertErro("r = round(2.5, 1.0)\n", "TIPO_DE_ARGUMENTO")

    def test_int_de_none(self):
        self.assertErro('n = int(print("x"))\n', "TIPO_DE_ARGUMENTO")


class TestOperandosIncompativeis(BaseSemantica):
    def test_positivo_operacoes_validas(self):
        r = self.assertLimpo('a = 1 + 2.5\nb = "x" + "y"\nc = "ab" * 3\nd = 3 * "ab"\ne = True + 1\n'
                             'f = 7 % 2\ng = 7 / 2\nh = "%d itens" % 3\nprint(a, b, c, d, e, f, g, h)\n')
        self.assertEqual(simbolo(r, "a")["tipo"], "float")
        self.assertEqual(simbolo(r, "c")["tipo"], "str")
        self.assertEqual(simbolo(r, "e")["tipo"], "int")
        self.assertEqual(simbolo(r, "g")["tipo"], "float")

    def test_texto_menos_numero(self):
        e = self.assertErro('x = "a" - 1\n', "TIPOS_INCOMPATIVEIS", 1, 5)
        self.assertIn("'-'", e["mensagem"])
        self.assertEqual(e["no_tipo"], "SUBTRACAO")

    def test_texto_mais_numero_sugere_conversao(self):
        e = self.assertErro('idade = 20\nm = "Idade: " + idade\n', "TIPOS_INCOMPATIVEIS", 2, 5)
        self.assertIn("str(idade)", e["sugestao"])

    def test_texto_menos_texto(self):
        # Achado da verificação por mutação: só '+' junta textos.
        for op in ("-", "/", "*"):
            with self.subTest(op=op):
                self.assertErro(f'x = "a" {op} "b"\n', "TIPOS_INCOMPATIVEIS")

    def test_texto_vezes_real(self):
        self.assertErro('x = "ab" * 2.0\n', "TIPOS_INCOMPATIVEIS")

    def test_none_em_conta(self):
        e = self.assertErro('r = print("a")\ns = r + 1\n', "TIPOS_INCOMPATIVEIS", 2)
        self.assertIn("None", e["mensagem"])

    def test_tipo_propagado_por_variaveis(self):
        self.assertErro('nome = input()\ndobro = nome * 2.5\n', "TIPOS_INCOMPATIVEIS", 2)

    def test_sem_cascata_depois_do_erro(self):
        r = sem('x = "a" - 1\ny = x * 2\nz = y + "b"\n')
        self.assertEqual(regras_erro(r), ["TIPOS_INCOMPATIVEIS"])


class TestComparacaoIncompativel(BaseSemantica):
    def test_positivo(self):
        self.assertLimpo('a = 1 < 2.5\nb = "a" < "b"\nc = True >= 0\nprint(a, b, c)\n')

    def test_texto_maior_que_numero(self):
        e = self.assertErro('x = input()\nif x > 5:\n    print(x)\n', "COMPARACAO_INCOMPATIVEL", 2, 4)
        self.assertIn("int()", e["sugestao"])


class TestOperandoUnarioInvalido(BaseSemantica):
    def test_positivo(self):
        self.assertLimpo("a = 2\nb = -a\nc = +2.5\nd = -True\nprint(b, c, d)\n")

    def test_sinal_em_texto(self):
        self.assertErro('t = "a"\nn = -t\n', "OPERANDO_UNARIO_INVALIDO", 2, 5)


# ---------------------------------------------------------------------------
# Regras de aviso
# ---------------------------------------------------------------------------

class TestPossivelmenteNaoDefinida(BaseSemantica):
    def test_positivo_definida_em_todos_os_ramos(self):
        r = self.assertLimpo("x = 5\nif x > 0:\n    y = 1\nelse:\n    y = 2\nprint(y)\n")
        self.assertEqual(simbolo(r, "y")["definido_no_fim"], "sim")

    def test_positivo_definida_em_if_elif_else(self):
        self.assertLimpo("x = 5\nif x > 0:\n    y = 1\nelif x < 0:\n    y = 2\nelse:\n    y = 3\nprint(y)\n")

    def test_ramo_sem_else(self):
        a = self.assertAviso("x = 5\nif x > 0:\n    b = 1\nprint(b)\n", "VARIAVEL_POSSIVELMENTE_NAO_DEFINIDA", 4)
        self.assertIn("linha 3", a["mensagem"])
        self.assertEqual(a["excecao_python"], "NameError")

    def test_falta_em_um_dos_ramos(self):
        self.assertAviso("x = 5\nif x > 0:\n    y = 1\nelif x < 0:\n    y = 2\nprint(y)\n",
                         "VARIAVEL_POSSIVELMENTE_NAO_DEFINIDA", 6)

    def test_definida_so_dentro_do_while(self):
        self.assertAviso("i = 0\nwhile i < 3:\n    ultimo = i\n    i = i + 1\nprint(ultimo)\n",
                         "VARIAVEL_POSSIVELMENTE_NAO_DEFINIDA", 5)

    def test_uso_antes_da_atribuicao_no_corpo_do_laco(self):
        a = self.assertAviso("i = 0\nwhile i < 3:\n    print(z)\n    z = i\n    i = i + 1\n",
                             "VARIAVEL_POSSIVELMENTE_NAO_DEFINIDA", 3)
        self.assertIn("primeira volta", a["mensagem"])

    def test_caso_ct37(self):
        r = sem("if a > 0:\n    b = 1\nprint(b)\n")
        self.assertEqual(regras_erro(r), ["IDENTIFICADOR_NAO_DEFINIDO"])
        self.assertIn("VARIAVEL_POSSIVELMENTE_NAO_DEFINIDA", regras_aviso(r))

    def test_uso_dentro_do_mesmo_bloco_e_valido(self):
        self.assertLimpo("x = 5\nif x > 0:\n    y = 1\n    print(y)\n")


class TestTiposPossivelmenteIncompativeis(BaseSemantica):
    def test_positivo_mesmo_tipo_nos_dois_ramos(self):
        self.assertLimpo('x = 5\nif x > 0:\n    v = 1\nelse:\n    v = 2.5\nw = v + 1\nprint(w)\n')

    def test_tipos_diferentes_nos_ramos(self):
        a = self.assertAviso('x = 5\nif x > 0:\n    v = 1\nelse:\n    v = "a"\nw = v + 1\nprint(w)\n',
                             "TIPOS_POSSIVELMENTE_INCOMPATIVEIS", 6)
        self.assertIn("str + int", a["mensagem"])

    def test_tabela_mostra_os_tipos_possiveis(self):
        r = sem('x = 5\nif x > 0:\n    v = 1\nelse:\n    v = "a"\nprint(v)\n')
        self.assertEqual(simbolo(r, "v")["tipo"], "int | str")
        self.assertEqual(simbolo(r, "v")["tipos_possiveis"], ["int", "str"])

    def test_tipo_muda_dentro_do_laco(self):
        # Na segunda volta 'x' já é float: o ponto fixo descobre isso.
        r = sem("x = 0\ni = 0\nwhile i < 3:\n    x = x + 0.5\n    i = i + 1\nprint(x)\n")
        self.assertEqual(r["erros"], [])
        self.assertEqual(simbolo(r, "x")["tipo_final"], "int | float")


class TestDivisaoPorZero(BaseSemantica):
    def test_positivo(self):
        self.assertSemRegra("x = 10 / 2\ny = 7 % 3\n", "DIVISAO_POR_ZERO")

    def test_divisao_por_zero_literal(self):
        a = self.assertAviso("x = 10 / 0\n", "DIVISAO_POR_ZERO", 1)
        self.assertEqual(a["excecao_python"], "ZeroDivisionError")
        self.assertEqual(a["tipo"], "AVISO_SEMANTICO")

    def test_resto_por_zero_real_e_negativo(self):
        self.assertAviso("x = 5 % 0.0\n", "DIVISAO_POR_ZERO")
        self.assertAviso("x = 5 / -0\n", "DIVISAO_POR_ZERO")

    def test_e_aviso_e_nao_erro(self):
        self.assertTrue(sem("x = 10 / 0\n")["sucesso"])


class TestConversaoInvalida(BaseSemantica):
    def test_positivo(self):
        self.assertSemRegra('a = int("42")\nb = float("3.5")\nc = int(" 7 ")\n', "CONVERSAO_INVALIDA")

    def test_texto_nao_numerico(self):
        a = self.assertAviso('n = int("abc")\n', "CONVERSAO_INVALIDA")
        self.assertEqual(a["excecao_python"], "ValueError")

    def test_real_em_int(self):
        a = self.assertAviso('n = int("3.5")\n', "CONVERSAO_INVALIDA")
        self.assertIn("float()", a["sugestao"])


class TestComparacaoDeTiposDiferentes(BaseSemantica):
    def test_positivo(self):
        self.assertSemRegra('a = 1 == 1.0\nb = "a" != "b"\nc = True == 1\n', "COMPARACAO_DE_TIPOS_DIFERENTES")

    def test_texto_igual_a_numero(self):
        a = self.assertAviso('x = input()\nif x == 5:\n    print(x)\n', "COMPARACAO_DE_TIPOS_DIFERENTES", 2)
        self.assertIn("sempre False", a["mensagem"])

    def test_diferente_e_sempre_verdadeiro(self):
        a = self.assertAviso('x = "5" != 5\n', "COMPARACAO_DE_TIPOS_DIFERENTES")
        self.assertIn("sempre True", a["mensagem"])


class TestCondicoes(BaseSemantica):
    def test_positivo_condicao_booleana(self):
        self.assertLimpo("x = 1\nif x > 0:\n    print(x)\nwhile x < 5:\n    x = x + 1\n")

    def test_condicao_inteira(self):
        a = self.assertAviso("x = 1\nif x:\n    print(x)\n", "CONDICAO_NAO_BOOLEANA", 2)
        self.assertIn("deve ser do tipo bool, mas foi encontrada uma expressão do tipo int", a["mensagem"])

    def test_condicao_texto(self):
        a = self.assertAviso('n = input()\nwhile n:\n    n = input()\n', "CONDICAO_NAO_BOOLEANA", 2)
        self.assertIn("texto", a["mensagem"])

    def test_condicao_constante_no_if(self):
        self.assertAviso("if 1 > 0:\n    print(1)\n", "CONDICAO_CONSTANTE", 1)

    def test_while_true_e_laco_infinito(self):
        a = self.assertAviso("while True:\n    print(1)\n", "CONDICAO_CONSTANTE", 1)
        self.assertIn("repete para sempre", a["mensagem"])

    def test_variavel_bool_e_aceita(self):
        self.assertLimpo("ativo = True\nwhile ativo:\n    ativo = False\n")


class TestLacoPossivelmenteInfinito(BaseSemantica):
    def test_positivo_variavel_atualizada(self):
        self.assertSemRegra("i = 0\nwhile i < 3:\n    i = i + 1\n", "LACO_POSSIVELMENTE_INFINITO")

    def test_positivo_atualizada_em_bloco_aninhado(self):
        self.assertSemRegra("i = 0\nwhile i < 3:\n    if i > 1:\n        print(i)\n    i = i + 1\n",
                            "LACO_POSSIVELMENTE_INFINITO")

    def test_positivo_condicao_com_chamada(self):
        self.assertSemRegra('n = "s"\nwhile input() != "fim":\n    print(n)\n', "LACO_POSSIVELMENTE_INFINITO")

    def test_contador_esquecido(self):
        a = self.assertAviso("i = 0\nwhile i < 10:\n    print(i)\n", "LACO_POSSIVELMENTE_INFINITO", 2)
        self.assertIn("i = i + 1", a["sugestao"])


class TestSombreamento(BaseSemantica):
    def test_positivo(self):
        self.assertSemRegra("valor = 1\n", "SOMBREAMENTO_DE_FUNCAO_EMBUTIDA")

    def test_variavel_com_nome_de_funcao(self):
        a = self.assertAviso("len = 3\nprint(len)\n", "SOMBREAMENTO_DE_FUNCAO_EMBUTIDA", 1)
        r = sem("len = 3\nprint(len)\n")
        self.assertEqual(simbolo(r, "len")["escopo"], "global")
        self.assertEqual(simbolo(r, "len")["sombreia"], "len (função embutida)")
        self.assertIn("esconde", a["explicacao"])

    def test_aviso_so_na_primeira_atribuicao(self):
        r = sem("str = 1\nstr = 2\n")
        self.assertEqual(regras_aviso(r).count("SOMBREAMENTO_DE_FUNCAO_EMBUTIDA"), 1)


class TestOutrosAvisos(BaseSemantica):
    def test_funcao_sem_parenteses(self):
        a = self.assertAviso("x = input\n", "FUNCAO_SEM_PARENTESES")
        self.assertIn("input(...)", a["sugestao"])

    def test_mudanca_de_tipo(self):
        a = self.assertAviso('x = 1\nx = "um"\n', "MUDANCA_DE_TIPO", 2)
        self.assertIn("guardava int e agora recebe str", a["mensagem"])

    def test_inteiro_para_real_nao_e_mudanca(self):
        self.assertSemRegra("media = 0\nmedia = 7 / 2\n", "MUDANCA_DE_TIPO")

    def test_uso_de_valor_none(self):
        self.assertAviso('r = print("oi")\n', "USO_DE_VALOR_NONE", 1)


# ---------------------------------------------------------------------------
# Tabela de símbolos e escopos
# ---------------------------------------------------------------------------

class TestTabelaDeSimbolos(BaseSemantica):
    def test_atributos_minimos_do_contrato(self):
        r = sem("resultado = 10 + 5 * 2\n")
        self.assertEqual(r["tabelaSimbolos"], [{
            "nome": "resultado", "categoria": "variável", "escopo": "global",
            "linha": 1, "coluna": 1, "linha_final": 1, "coluna_final": 9,
            "no_id": 2, "inicializado": True,
            "atribuicoes": [{"linha": 1, "coluna": 1, "no_id": 2, "tipo": "int"}],
            "usos": [], "sombreia": None, "tipo": "int", "tipos_possiveis": ["int"],
            "tipo_final": "int", "definido_no_fim": "sim", "usado": False,
        }])

    def test_escopos_embutido_e_global(self):
        r = sem("x = 1\nprint(x)\n")
        self.assertEqual([e["nome"] for e in r["escopos"]], ["embutido", "global"])
        self.assertEqual(r["escopos"][0]["simbolos"], ["print"])
        self.assertEqual(r["escopos"][1]["simbolos"], ["x"])
        p = simbolo(r, "print")
        self.assertEqual((p["categoria"], p["escopo"], p["linha"]), ("função embutida", "embutido", None))
        self.assertEqual(p["tipo"], "print(*valores) -> None")

    def test_usos_e_atribuicoes_registrados(self):
        r = sem("x = 1\nx = x + 1\nprint(x)\n")
        s = simbolo(r, "x")
        self.assertEqual([(a["linha"], a["coluna"]) for a in s["atribuicoes"]], [(1, 1), (2, 1)])
        self.assertEqual([(u["linha"], u["coluna"]) for u in s["usos"]], [(2, 5), (3, 7)])
        self.assertTrue(s["usado"])

    def test_bloco_nao_cria_escopo(self):
        # Diferente de C/Java: 'y' continua visível depois do if.
        r = self.assertLimpo("x = 1\nif x > 0:\n    y = 2\nelse:\n    y = 3\nprint(y)\n")
        self.assertEqual(simbolo(r, "y")["escopo"], "global")
        self.assertEqual(len(r["escopos"]), 2)

    def test_ordem_de_declaracao(self):
        r = sem("b = 1\na = 2\nc = a + b\n")
        self.assertEqual([s["nome"] for s in r["tabelaSimbolos"]], ["b", "a", "c"])

    def test_nome_nao_definido_nao_entra_na_tabela(self):
        r = sem("print(y)\n")
        self.assertNotIn("y", [s["nome"] for s in r["tabelaSimbolos"]])

    def test_tipos_anotados_nos_nos_da_ast(self):
        r = sem('x = 1 + 2.5\ns = "a" * 2\n')
        tipos = {no["tipo"]: r["tipos"][str(no["id"])] for no in nos(r["_ast"]) if str(no["id"]) in r["tipos"]}
        self.assertEqual(tipos["ADICAO"], "float")
        self.assertEqual(tipos["MULTIPLICACAO"], "str")
        self.assertEqual(tipos["LITERAL_INTEIRO"], "int")


class TestPassoAPasso(BaseSemantica):
    def test_passos_comecam_e_terminam(self):
        r = sem("x = 1\nprint(x)\n")
        self.assertEqual(r["passos"][0]["tipo"], "inicio")
        self.assertEqual(r["passos"][-1]["tipo"], "fim")
        self.assertEqual([p["indice"] for p in r["passos"]], list(range(len(r["passos"]))))

    def test_passo_de_definicao_mostra_a_tabela_naquele_momento(self):
        r = sem("x = 1\ny = 2\n")
        definicoes = [p for p in r["passos"] if p["tipo"] == "definir"]
        self.assertEqual([[s["nome"] for s in p["simbolos"]] for p in definicoes], [["x"], ["x", "y"]])

    def test_passo_de_erro_aponta_o_erro(self):
        r = sem("print(z)\n")
        passo = next(p for p in r["passos"] if p["tipo"] == "erro")
        self.assertEqual(passo["erro"], 0)
        self.assertEqual((passo["linha"], passo["coluna"]), (1, 7))

    def test_laco_registra_o_ponto_fixo(self):
        r = sem("i = 0\nwhile i < 3:\n    i = i + 1\n")
        self.assertTrue(any(p["tipo"] == "laco" and "ponto fixo" in p["descricao"] for p in r["passos"]))


# ---------------------------------------------------------------------------
# Construções aninhadas e casos de borda
# ---------------------------------------------------------------------------

class TestAninhamentoEBorda(BaseSemantica):
    def test_construcoes_aninhadas_validas(self):
        self.assertLimpo(
            "total = 0\ni = 1\nwhile i <= 10:\n    if i % 2 == 0:\n        if i > 5:\n"
            "            total = total + i * 2\n        else:\n            total = total + i\n"
            "    i = i + 1\nprint(total)\n")

    def test_erro_dentro_de_bloco_aninhado(self):
        self.assertErro("i = 0\nwhile i < 3:\n    if i > 1:\n        print(nada)\n    i = i + 1\n",
                        "IDENTIFICADOR_NAO_DEFINIDO", 4, 15)

    def test_programa_sem_instrucoes(self):
        lexico, sintatico = parser.analisar("# só um comentário\n")
        r = semantico.analisar(lexico.sucesso, sintatico)
        self.assertTrue(r["executado"])
        self.assertTrue(r["sucesso"])
        self.assertEqual(r["tabelaSimbolos"], [])

    def test_apenas_declaracoes(self):
        r = sem("a = 1\nb = 2.5\nc = \"x\"\nd = True\n")
        self.assertEqual([(s["nome"], s["tipo"]) for s in r["tabelaSimbolos"]],
                         [("a", "int"), ("b", "float"), ("c", "str"), ("d", "bool")])

    def test_apenas_expressoes(self):
        r = self.assertLimpo("print(1 + 2 * 3)\nprint(\"a\" + \"b\")\n")
        self.assertEqual([s["nome"] for s in r["tabelaSimbolos"]], ["print"])

    def test_fim_no_meio_da_construcao_nao_executa(self):
        lexico, sintatico = parser.analisar("while x < 3:\n")
        r = semantico.analisar(lexico.sucesso, sintatico)
        self.assertFalse(r["executado"])
        self.assertIn("erro sintático", r["motivo"])

    def test_erro_lexico_nao_executa(self):
        lexico, sintatico = parser.analisar("x = 1 $ 2\n")
        r = semantico.analisar(lexico.sucesso, sintatico)
        self.assertFalse(r["executado"])
        self.assertIn("erros léxicos", r["motivo"])
        self.assertEqual((r["tabelaSimbolos"], r["erros"]), ([], []))

    def test_programa_grande(self):
        codigo = "".join(f"v{i} = {i}\n" for i in range(400)) + "print(v399 + v0)\n"
        r = self.assertLimpo(codigo)
        self.assertEqual(len([s for s in r["tabelaSimbolos"] if s["escopo"] == "global"]), 400)

    def test_lacos_aninhados_convergem(self):
        r = sem("i = 0\nwhile i < 3:\n    j = 0\n    while j < 3:\n        x = i * j\n        j = j + 1\n"
                "    i = i + 1\nprint(x)\n")
        self.assertIn("VARIAVEL_POSSIVELMENTE_NAO_DEFINIDA", regras_aviso(r))
        self.assertEqual(r["erros"], [])

    def test_limite_de_diagnosticos(self):
        codigo = "".join(f'x{i} = "a" - {i}\n' for i in range(150))
        r = sem(codigo)
        self.assertEqual(len(r["erros"]), semantico.LIMITE_DIAGNOSTICOS)


# ---------------------------------------------------------------------------
# Coerência dos campos e integração com o parser, a AST e os tokens
# ---------------------------------------------------------------------------

PROGRAMAS_COM_DIAGNOSTICOS = [
    "print(z)\n",
    'x = "a" - 1\n',
    "x = 1\nx(2)\n",
    "n = len(5)\n",
    "n = abs()\n",
    'x = input()\nif x > 5:\n    print(x)\n',
    'n = -"a"\n',
    "soma(1)\n",
    "if 1 > 0:\n    b = 1\nprint(b)\n",
    "x = 10 / 0\n",
    'n = int("abc")\n',
    'a = "5" == 5\n',
    "x = 1\nif x:\n    print(x)\n",
    "i = 0\nwhile i < 3:\n    print(i)\n",
    "print = 1\n",
    "x = input\n",
    'x = 1\nx = "a"\n',
    'r = print("a")\n',
    'x = 5\nif x > 0:\n    v = 1\nelse:\n    v = "a"\nw = v + 1\n',
]


class TestCoerencia(BaseSemantica):
    def test_todas_as_regras_do_catalogo_sao_testadas(self):
        disparadas = set()
        for codigo in PROGRAMAS_COM_DIAGNOSTICOS:
            disparadas |= set(regras(sem(codigo)))
        self.assertEqual(disparadas, {r.regra for r in semantico.REGRAS.values()})

    def test_campos_de_cada_diagnostico(self):
        for codigo in PROGRAMAS_COM_DIAGNOSTICOS:
            r = sem(codigo)
            for d in r["erros"] + r["avisos"]:
                with self.subTest(codigo=codigo, regra=d["regra"]):
                    for campo in ("tipo", "codigo", "regra", "titulo", "linha", "coluna", "linha_final",
                                  "coluna_final", "no_id", "no_tipo", "mensagem", "explicacao",
                                  "sugestao", "excecao_python"):
                        self.assertIn(campo, d)
                    regra = semantico.REGRAS[d["codigo"]]
                    self.assertEqual(d["regra"], regra.regra)
                    self.assertEqual(d["tipo"], "ERRO_SEMANTICO" if regra.nivel == "erro" else "AVISO_SEMANTICO")
                    rotulo = "Erro semântico" if regra.nivel == "erro" else "Aviso semântico"
                    self.assertTrue(d["mensagem"].startswith(f"{rotulo} na linha {d['linha']}, coluna {d['coluna']}: "))
                    self.assertTrue(d["explicacao"])
                    self.assertTrue(d["sugestao"])
                    # Nunca expõe detalhes internos.
                    self.assertNotIn("Traceback", d["mensagem"])
                    self.assertNotIn("semantico.py", d["mensagem"])

    def test_diagnosticos_referem_nos_existentes_da_ast(self):
        for codigo in PROGRAMAS_COM_DIAGNOSTICOS:
            r = sem(codigo)
            por_id = {no["id"]: no for no in nos(r["_ast"])}
            for d in r["erros"] + r["avisos"]:
                with self.subTest(codigo=codigo, regra=d["regra"]):
                    no = por_id[d["no_id"]]
                    self.assertEqual(no["tipo"], d["no_tipo"])
                    self.assertEqual((no["linha"], no["coluna"]), (d["linha"], d["coluna"]))

    def test_simbolos_correspondem_aos_nos_de_atribuicao_e_aos_tokens(self):
        codigo = "x = 1\nif x > 0:\n    total = x * 2\nelse:\n    total = 0\nprint(total)\n"
        lexico, sintatico = parser.analisar(codigo)
        r = semantico.analisar(lexico.sucesso, sintatico)
        por_id = {no["id"]: no for no in nos(sintatico["ast"])}
        alvos = {no["atributos"]["nome"] for no in nos(sintatico["ast"]) if no["tipo"] == "ATRIBUICAO"}
        globais = [s for s in r["tabelaSimbolos"] if s["escopo"] == "global"]
        self.assertEqual({s["nome"] for s in globais}, alvos)
        tokens = {(t.linha, t.coluna): t for t in lexico.tokens}
        for s in globais:
            no = por_id[s["no_id"]]
            self.assertEqual((no["tipo"], no["papel"], no["atributos"]["nome"]), ("IDENTIFICADOR", "alvo", s["nome"]))
            self.assertEqual((no["linha"], no["coluna"]), (s["linha"], s["coluna"]))
            token = tokens[(s["linha"], s["coluna"])]
            self.assertEqual((token.tipo, token.lexema), ("IDENTIFICADOR", s["nome"]))
            for uso in s["usos"] + s["atribuicoes"]:
                self.assertEqual(tokens[(uso["linha"], uso["coluna"])].lexema, s["nome"])

    def test_sucesso_ignora_avisos(self):
        r = sem("x = 10 / 0\n")
        self.assertTrue(r["sucesso"])
        self.assertTrue(r["avisos"])

    def test_catalogo_de_regras_na_resposta(self):
        r = sem("x = 1\n")
        self.assertEqual(set(r["regras"]), set(semantico.REGRAS))
        self.assertEqual(len(r["embutidas"]), len(semantico.EMBUTIDAS))


# ---------------------------------------------------------------------------
# Oráculo: execução real pelo Python
# ---------------------------------------------------------------------------

def executar(codigo: str) -> tuple[str | None, int | None]:
    """Executa o programa com o Python e devolve (exceção, linha) ou (None, None).
    print não mostra nada e input devolve sempre "7"."""
    import sys
    ambiente = {"__builtins__": __builtins__, "print": lambda *a: None, "input": lambda *a: "7"}
    try:
        exec(compile(codigo, "<programa>", "exec"), ambiente)
    except Exception as exc:  # noqa: BLE001 - o tipo da exceção é o resultado
        tb = sys.exc_info()[2]
        linha = None
        while tb is not None:
            if tb.tb_frame.f_code.co_filename == "<programa>":
                linha = tb.tb_lineno
            tb = tb.tb_next
        return type(exc).__name__, linha
    return None, None


def programa_linear(rng: random.Random) -> str:
    """Programa sem desvios (o oráculo só é exato quando todo caminho é executado)."""
    variaveis: list[str] = []
    candidatas = ["a", "b", "c", "n", "t", "x"]

    def valor(prof: int = 0) -> str:
        escolha = rng.random()
        if prof > 2 or escolha < 0.35:
            return rng.choice(['3', '0', '2.5', '"ab"', '"7"', 'True', 'False', '"x"'])
        if escolha < 0.55:
            # às vezes um nome ainda não definido
            return rng.choice(variaveis + ["z"] if variaveis else ["z", "1"])
        if escolha < 0.85:
            op = rng.choice(["+", "-", "*", "/", "%", "<", "==", "!="])
            direita = rng.choice(['2', '0', '1.5']) if op in "/%" else valor(prof + 1)
            esquerda = valor(prof + 1)
            if op == "%":
                # Com texto à esquerda, '%' é formatação de texto, que o analisador
                # não verifica (limitação documentada em docs/semantica.md).
                esquerda = rng.choice(["4", "7.5", "True"])
            return f"({esquerda} {op} {direita})"
        if escolha < 0.92:
            return f"-{valor(prof + 1)}"
        funcao = rng.choice(["len", "abs", "int", "float", "str", "max", "min", "round", "input", "bool"])
        if funcao in ("max", "min"):
            return f"{funcao}({valor(prof + 1)}, {valor(prof + 1)})"
        if funcao == "input":
            return "input()"
        return f"{funcao}({valor(prof + 1)})"

    linhas = []
    for _ in range(rng.randint(1, 6)):
        if rng.random() < 0.2:
            linhas.append(f"print({valor()})")
        else:
            nome = rng.choice(candidatas)
            linhas.append(f"{nome} = {valor()}")
            if nome not in variaveis:
                variaveis.append(nome)
    return "\n".join(linhas) + "\n"


class TestOraculoExecucao(unittest.TestCase):
    """O analisador prevê a exceção que o Python lançaria. Em programas sem
    desvios, a previsão deve coincidir exatamente com a execução real."""

    def prever(self, codigo: str):
        r = sem(codigo)
        candidatos = [d for d in r["erros"] + r["avisos"] if d["excecao_python"]]
        if not candidatos:
            return r, None, None
        linha = min(d["linha"] for d in candidatos)
        return r, linha, {d["excecao_python"] for d in candidatos if d["linha"] == linha}

    def comparar(self, codigo: str):
        r, linha_prevista, excecoes = self.prever(codigo)
        excecao, linha = executar(codigo)
        if excecao is None:
            self.assertEqual(r["erros"], [], f"o Python executou sem erro:\n{codigo}")
            self.assertIsNone(linha_prevista, f"previsto {excecoes} mas executou:\n{codigo}")
        else:
            self.assertEqual(linha_prevista, linha, f"Python: {excecao} na linha {linha}\n{codigo}")
            self.assertIn(excecao, excecoes, codigo)

    def test_programas_de_referencia(self):
        for codigo in [
            "x = 10\ntotal = x + 5\nprint(totl)\n",
            'x = "a" - 1\n',
            'idade = 20\nm = "Idade: " + idade\n',
            "x = 1\nx(2)\n",
            "n = len(5)\n",
            'n = int("abc")\n',
            "x = 10 / 0\n",
            "soma(1, 2)\n",
            'r = print("a")\ns = r + 1\n',
            'm = max(1, "a")\n',
            "a = 3\nb = a * 2.5\nprint(b)\n",
        ]:
            with self.subTest(codigo=codigo):
                self.comparar(codigo)

    def test_300_programas_aleatorios(self):
        rng = random.Random(2026)
        for _ in range(300):
            codigo = programa_linear(rng)
            with self.subTest(codigo=codigo):
                self.comparar(codigo)


def programa_com_desvios(rng: random.Random) -> str:
    """Programa com if/elif/else aninhados e um while com contador (sempre termina)."""
    def bloco(recuo: str, prof: int) -> list[str]:
        linhas = []
        for _ in range(rng.randint(1, 3)):
            r = rng.random()
            if r < 0.25 and prof < 2:
                linhas.append(f"{recuo}if {rng.choice(['a', 'b', 'k'])} {rng.choice(['<', '>', '=='])} {rng.randint(0, 3)}:")
                linhas += bloco(recuo + "    ", prof + 1)
                if rng.random() < 0.5:
                    linhas.append(f"{recuo}else:")
                    linhas += bloco(recuo + "    ", prof + 1)
            elif r < 0.35 and prof < 2:
                linhas.append(f"{recuo}k = 0")
                linhas.append(f"{recuo}while k < 2:")
                linhas += bloco(recuo + "    ", prof + 1)
                linhas.append(f"{recuo}    k = k + 1")
            else:
                nome = rng.choice(["a", "b", "c", "s"])
                valor = rng.choice(["1", "2.5", '"t"', "a + 1", "b * 2", "c", "s + s", "len(s)", "a < b"])
                linhas.append(f"{recuo}{nome} = {valor}")
        return linhas

    inicio = rng.choice(["a = 1\n", "a = 1\nb = 2\n", "", 'a = 1\nb = 2\nc = 3\ns = "x"\n',
                         'a = 0\nb = 1.5\nc = 2\ns = "ab"\n'])
    return inicio + "\n".join(bloco("", 0)) + "\nprint(a, b, c)\n"


class TestOraculoCaminhos(unittest.TestCase):
    """Com desvios, o analisador não sabe qual caminho será seguido; mas, se ele
    não prevê nenhuma exceção (nem como erro nem como aviso), o Python também
    não pode lançar nenhuma: a análise é conservadora (segura)."""

    def test_300_programas_com_desvios(self):
        rng = random.Random(5)
        verificados = 0
        for _ in range(300):
            codigo = programa_com_desvios(rng)
            r = sem(codigo)
            previstas = [d for d in r["erros"] + r["avisos"] if d["excecao_python"]]
            excecao, linha = executar(codigo)
            with self.subTest(codigo=codigo):
                if not previstas:
                    verificados += 1
                    self.assertIsNone(excecao, f"Python lançou {excecao} na linha {linha}")
                if excecao is not None:
                    # Erros repetidos do mesmo nome são agrupados em um só
                    # diagnóstico (sem cascata), com as outras ocorrências.
                    linhas = {d["linha"] for d in previstas}
                    linhas |= {o["linha"] for d in previstas for o in d.get("outras_ocorrencias", [])}
                    self.assertIn(linha, linhas)
        self.assertGreater(verificados, 20)


class TestIntegracaoComParser(unittest.TestCase):
    def test_entrada_e_a_ast_do_parser_sem_modificacao(self):
        import copy
        lexico, sintatico = parser.analisar("x = 1\nprint(x + 2)\n")
        antes = copy.deepcopy(sintatico)
        semantico.analisar(lexico.sucesso, sintatico)
        self.assertEqual(sintatico, antes)

    def test_exemplo_professor_com_erro_semantico(self):
        r = sem("x = 10\ntotal = x + 5\ny = total\n")
        self.assertTrue(r["sucesso"])
        r = sem("x = 10\ntotal2 = x + 5\nprint(total)\n")
        self.assertFalse(r["sucesso"])


if __name__ == "__main__":
    unittest.main()
