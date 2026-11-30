"""Testes de interface e de ponta a ponta (Playwright + unittest).

Abrem a aplicação em um navegador real (Chromium) e simulam o uso pelo
estudante. A URL vem da variável BASE_URL:
- sem Docker:  python tests/e2e/servidor_local.py e BASE_URL=http://localhost:8090
- no Docker:   o serviço de testes usa BASE_URL=http://frontend (Nginx + backend)

Falhas de comunicação e erros do servidor são simulados interceptando a
requisição no navegador (page.route), sem alterar o backend.
"""

import json
import os
import re
import sys
import unittest
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8090").rstrip("/")

# Lê os exemplos diretamente do módulo do frontend, para não duplicar dados.
RAIZ = Path(__file__).resolve().parents[2]
ARQUIVO_EXEMPLOS = RAIZ / "frontend" / "js" / "exemplos.js"

MSG_VAZIA = "Informe um código-fonte antes de solicitar a análise."
MSG_BRANCO = (
    "O código informado contém apenas espaços ou quebras de linha. "
    "Escreva um programa ou escolha um exemplo."
)
MSG_COMUNICACAO = (
    "Não foi possível comunicar com o servidor. Verifique a conexão e tente novamente."
)
MSG_INESPERADO = "Ocorreu um erro inesperado ao processar a solicitação. Tente novamente."


def setUpModule():
    global _pw, _navegador
    _pw = sync_playwright().start()
    _navegador = _pw.chromium.launch()


def tearDownModule():
    _navegador.close()
    _pw.stop()


class BaseInterface(unittest.TestCase):
    def setUp(self):
        self.contexto = _navegador.new_context(viewport={"width": 1280, "height": 900})
        self.pagina = self.contexto.new_page()
        self.erros_js = []
        self.pagina.on("pageerror", lambda e: self.erros_js.append(str(e)))
        self.requisicoes = []
        self.pagina.on(
            "request",
            lambda r: self.requisicoes.append(r) if r.url.endswith("/api/analisar") else None,
        )
        self.pagina.goto(BASE_URL + "/")
        self.codigo = self.pagina.locator("#codigo")
        self.botao = self.pagina.locator("#analisar")
        self.resultado = self.pagina.locator("#resultado")
        self.mensagem = self.pagina.locator("#mensagem")

    def tearDown(self):
        self.contexto.close()
        self.assertEqual(self.erros_js, [], "a página gerou erros de JavaScript")

    def preencher(self, texto):
        self.codigo.fill(texto)

    def analisar_e_esperar(self, estado):
        self.botao.click()
        expect(self.resultado).to_have_attribute("data-estado", estado)


class TestTelaPrincipal(BaseInterface):
    def test_identificacao_do_sistema_e_da_linguagem(self):
        expect(self.pagina).to_have_title("Visualizador de Compiladores — Python")
        expect(self.pagina.locator("h1")).to_have_text("Visualizador de Compiladores")
        expect(self.pagina.locator("#linguagem")).to_contain_text("Python")

    def test_elementos_obrigatorios_visiveis(self):
        for seletor in ("#codigo", "#analisar", "#resultado", "#exemplo", "#limpar"):
            expect(self.pagina.locator(seletor)).to_be_visible()
        expect(self.botao).to_have_text("Analisar código")
        expect(self.codigo).to_have_attribute("aria-label", "Código-fonte em Python")

    def test_area_de_codigo_monoespacada(self):
        fonte = self.codigo.evaluate("e => getComputedStyle(e).fontFamily")
        self.assertRegex(fonte.lower(), "mono|consolas|courier")

    def test_estado_inicial_do_resultado(self):
        expect(self.resultado).to_have_attribute("data-estado", "vazio")
        # Etapa 3: o estado vazio virou um pequeno tutorial "Como usar".
        expect(self.resultado).to_contain_text("Como usar")
        expect(self.resultado.locator(".como-usar li")).to_have_count(4)
        expect(self.pagina.locator("#analise-lexica")).to_be_hidden()

    def test_fase_de_tokens_disponivel_e_arvore_em_breve(self):
        # Etapa 5: a fase atual passou de "Árvore sintática" para "Semântica",
        # e todas as fases estão disponíveis (antes: Semântica "em breve").
        expect(self.pagina.locator(".fase.atual")).to_contain_text("Semântica")
        expect(self.pagina.locator(".fase.atual")).to_contain_text("disponível")
        for i in range(4):
            expect(self.pagina.locator(".fase").nth(i)).to_contain_text("disponível")
        expect(self.pagina.locator(".fase", has_text="em breve")).to_have_count(0)

    def test_sem_rolagem_horizontal_em_tela_de_celular(self):
        self.pagina.set_viewport_size({"width": 360, "height": 780})
        largura = self.pagina.evaluate("document.documentElement.scrollWidth")
        self.assertLessEqual(largura, 360)


class TestEdicaoDoCodigo(BaseInterface):
    def test_digitar_editar_e_preservar_o_conteudo(self):
        self.codigo.click()
        self.pagina.keyboard.type("x = 1\nprint(x)")
        self.pagina.keyboard.press("Backspace")
        self.pagina.keyboard.type(")")
        expect(self.codigo).to_have_value("x = 1\nprint(x)")
        self.pagina.locator("h1").click()  # perder o foco não apaga o texto
        expect(self.codigo).to_have_value("x = 1\nprint(x)")

    def test_tab_insere_quatro_espacos(self):
        self.codigo.click()
        self.pagina.keyboard.type("if x:\n")
        self.pagina.keyboard.press("Tab")
        self.pagina.keyboard.type("y = 1")
        expect(self.codigo).to_have_value("if x:\n    y = 1")

    def test_contador_de_linhas_e_caracteres(self):
        self.preencher("a = 1\nb = 2")
        expect(self.pagina.locator("#contador")).to_have_text("2 linhas, 11 caracteres")
        expect(self.pagina.locator("#numeros-linha")).to_have_text("1\n2")

    def test_limpar_esvazia_o_editor_e_o_resultado(self):
        self.preencher("x = 1")
        self.analisar_e_esperar("analise_ok")
        self.pagina.locator("#limpar").click()
        expect(self.codigo).to_have_value("")
        expect(self.codigo).to_be_focused()
        expect(self.resultado).to_have_attribute("data-estado", "vazio")


class TestExemplos(BaseInterface):
    def exemplos(self):
        """Lê id e código de cada exemplo a partir do próprio módulo JS."""
        return self.pagina.evaluate(
            "async () => (await import('/js/exemplos.js')).EXEMPLOS"
            ".map(e => ({id: e.id, titulo: e.titulo, codigo: e.codigo}))"
        )

    def test_ha_pelo_menos_tres_exemplos_no_seletor(self):
        opcoes = self.pagina.locator("#exemplo option:not([value=''])")
        self.assertGreaterEqual(opcoes.count(), 3)

    def test_cada_exemplo_carrega_o_codigo_correspondente(self):
        for exemplo in self.exemplos():
            with self.subTest(exemplo=exemplo["id"]):
                self.pagina.select_option("#exemplo", exemplo["id"])
                expect(self.codigo).to_have_value(exemplo["codigo"])
                expect(self.pagina.locator("#descricao-exemplo")).to_contain_text("Demonstra:")

    def test_novo_exemplo_substitui_o_conteudo_anterior(self):
        self.preencher("texto digitado antes")
        a, b = self.exemplos()[0], self.exemplos()[1]
        self.pagina.select_option("#exemplo", a["id"])
        self.pagina.select_option("#exemplo", b["id"])
        expect(self.codigo).to_have_value(b["codigo"])

    def test_exemplo_pode_ser_editado_e_o_texto_editado_e_enviado(self):
        exemplo = self.exemplos()[0]
        self.pagina.select_option("#exemplo", exemplo["id"])
        self.codigo.press("End")
        self.codigo.press("Control+End")
        self.pagina.keyboard.type("total = 1\n")
        with self.pagina.expect_request("**/api/analisar") as info:
            self.botao.click()
        enviado = json.loads(info.value.post_data)["codigo"]
        self.assertEqual(enviado, exemplo["codigo"] + "total = 1\n")
        expect(self.resultado).to_have_attribute("data-estado", "analise_ok")

    def test_cada_exemplo_tem_o_resultado_lexico_esperado(self):
        # Só o exemplo "erros-lexicos" tem erros léxicos; o de erro sintático
        # tem só tokens válidos e agora é recusado pelo parser (Etapa 4).
        resultado_esperado = {"erros-lexicos": "lexico_erros", "erro-sintatico": "sintatico_erros",
                              "erros-sintaticos": "sintatico_erros",
                              # Etapa 5: exemplos semânticos
                              "erros-semanticos": "semantico_erros", "avisos-semanticos": "semantico_avisos"}
        for exemplo in self.exemplos():
            with self.subTest(exemplo=exemplo["id"]):
                self.pagina.select_option("#exemplo", exemplo["id"])
                esperado = resultado_esperado.get(exemplo["id"], "analise_ok")
                self.analisar_e_esperar(esperado)


class TestEnvioEComunicacao(BaseInterface):
    def test_envio_valido_mostra_a_resposta_do_backend(self):
        self.preencher("x = 10\nprint(x)")
        with self.pagina.expect_response("**/api/analisar") as info:
            self.botao.click()
        self.assertEqual(info.value.status, 200)
        expect(self.resultado).to_have_attribute("data-estado", "analise_ok")
        # Etapa 4: a mensagem resume as análises léxica e sintática; a Etapa 5
        # acrescenta o resumo da análise semântica no fim.
        expect(self.mensagem).to_have_text(
            "Análises léxica e sintática concluídas sem erros: 10 tokens reconhecidos e AST com 6 nós. "
            "Análise semântica concluída sem erros; tabela de símbolos com 1 variável.")
        expect(self.pagina.locator("#total-tokens")).to_have_text("10")
        expect(self.codigo).to_have_value("x = 10\nprint(x)")  # código preservado

    def test_requisicao_segue_o_contrato_json(self):
        self.preencher("x = 1")
        with self.pagina.expect_request("**/api/analisar") as info:
            self.botao.click()
        req = info.value
        self.assertEqual(req.method, "POST")
        self.assertIn("application/json", req.headers["content-type"])
        self.assertEqual(json.loads(req.post_data), {"codigo": "x = 1"})

    def test_caracteres_especiais_chegam_intactos_e_nao_viram_html(self):
        codigo = 'msg = "<b>ação</b> & ✓"\n# <script>alert(1)</script>'
        self.preencher(codigo)
        with self.pagina.expect_request("**/api/analisar") as info:
            self.botao.click()
        self.assertEqual(json.loads(info.value.post_data)["codigo"], codigo)
        expect(self.resultado).to_have_attribute("data-estado", "analise_ok")
        self.assertEqual(self.pagina.locator("#resultado b, #resultado script").count(), 0)

    def test_codigo_com_erro_sintatico_nao_tem_erro_lexico(self):
        # Etapa 4: o código continua sem erro léxico, mas o parser o recusa.
        self.preencher('if x > 5\n    print("x")')
        self.analisar_e_esperar("sintatico_erros")
        expect(self.pagina.locator("#lista-erros")).to_have_count(0)
        expect(self.pagina.locator("#lista-erros-sintaticos li")).to_have_count(1)

    def test_botao_fica_desabilitado_durante_o_envio(self):
        def atrasar(rota):
            self.pagina.wait_for_timeout(600)
            rota.continue_()

        self.pagina.route("**/api/analisar", atrasar)
        self.preencher("x = 1")
        self.botao.click()
        expect(self.botao).to_be_disabled()
        expect(self.botao).to_have_text("Analisando…")
        expect(self.resultado).to_have_attribute("data-estado", "analise_ok")
        expect(self.botao).to_be_enabled()
        expect(self.botao).to_have_text("Analisar código")


class TestValidacoesEMensagens(BaseInterface):
    def test_entrada_vazia_mostra_mensagem_e_nao_envia(self):
        self.analisar_e_esperar("entrada")
        expect(self.mensagem).to_have_text(MSG_VAZIA)
        self.assertEqual(self.requisicoes, [])

    def test_apenas_espacos_mostra_orientacao_e_nao_envia(self):
        self.preencher("   \n\t  \n")
        self.analisar_e_esperar("entrada")
        expect(self.mensagem).to_have_text(MSG_BRANCO)
        self.assertEqual(self.requisicoes, [])

    def test_falha_de_rede_mostra_mensagem_de_comunicacao(self):
        self.pagina.route("**/api/analisar", lambda rota: rota.abort("connectionrefused"))
        self.preencher("x = 1")
        self.analisar_e_esperar("comunicacao")
        expect(self.mensagem).to_have_text(MSG_COMUNICACAO)
        expect(self.botao).to_be_enabled()  # interface não fica travada
        expect(self.codigo).to_have_value("x = 1")

    def test_servidor_indisponivel_502_mostra_mensagem_de_comunicacao(self):
        self.pagina.route(
            "**/api/analisar",
            lambda rota: rota.fulfill(status=502, content_type="text/html", body="<h1>502 Bad Gateway</h1>"),
        )
        self.preencher("x = 1")
        self.analisar_e_esperar("comunicacao")
        expect(self.mensagem).to_have_text(MSG_COMUNICACAO)

    def test_erro_500_mostra_mensagem_generica_sem_detalhes(self):
        corpo = {"recebido": False, "erro": {"tipo": "erro_interno", "mensagem": "Traceback /srv/segredo"}}
        self.pagina.route(
            "**/api/analisar",
            lambda rota: rota.fulfill(status=500, content_type="application/json", body=json.dumps(corpo)),
        )
        self.preencher("x = 1")
        self.analisar_e_esperar("inesperado")
        expect(self.mensagem).to_have_text(MSG_INESPERADO)
        expect(self.resultado).not_to_contain_text("segredo")

    def test_erro_de_entrada_do_backend_mostra_a_mensagem_do_servidor(self):
        # Garante que a validação do backend é exibida mesmo se a do navegador deixar passar.
        corpo = {"recebido": False, "erro": {"tipo": "campo_ausente", "mensagem": "Mensagem vinda do backend."}}
        self.pagina.route(
            "**/api/analisar",
            lambda rota: rota.fulfill(status=422, content_type="application/json", body=json.dumps(corpo)),
        )
        self.preencher("x = 1")
        self.analisar_e_esperar("entrada")
        expect(self.mensagem).to_have_text("Mensagem vinda do backend.")

    def test_depois_de_um_erro_um_novo_envio_funciona(self):
        self.analisar_e_esperar("entrada")
        self.preencher("x = 1")
        self.analisar_e_esperar("analise_ok")


PROGRAMA_BLOCO = "x = 1\nif x >= 1:\n    print(x)\n"


class TestTabelaDeTokens(BaseInterface):
    def test_tabela_tem_colunas_e_uma_linha_por_token(self):
        self.preencher(PROGRAMA_BLOCO)
        self.analisar_e_esperar("analise_ok")
        cabecalho = self.pagina.locator("#tabela-tokens th")
        expect(cabecalho).to_have_text(["#", "Tipo", "Lexema", "Linha", "Coluna"])
        linhas = self.pagina.locator("#tabela-tokens tbody tr")
        # x = 1 ↵ if x >= 1 : ↵ INDENT print ( x ) ↵ DEDENT FIM
        expect(linhas).to_have_count(18)
        expect(linhas.nth(4).locator("td")).to_have_text(["5", "PALAVRA_RESERVADA", "if", "2", "1"])
        expect(linhas.nth(10).locator("td")).to_have_text(["11", "INDENT", "4 espaços", "3", "1"])
        expect(linhas.nth(17).locator("td")).to_have_text(["18", "FIM_DE_ARQUIVO", "(fim)", "4", "1"])
        # Regressão: o rótulo INDENT herdava a cor transparente do destaque do código.
        cor = linhas.nth(10).locator(".tipo").evaluate("e => getComputedStyle(e).color")
        self.assertNotEqual(cor, "rgba(0, 0, 0, 0)")

    def test_contagem_por_categoria(self):
        self.preencher(PROGRAMA_BLOCO)
        self.analisar_e_esperar("analise_ok")
        chip = self.pagina.locator('#contagem [data-tipo="IDENTIFICADOR"]')
        expect(chip).to_contain_text("Identificador")
        expect(chip.locator(".chip-qtd")).to_have_text("4")

    def test_lexema_com_html_e_exibido_como_texto(self):
        self.preencher('s = "<img src=x onerror=alert(1)>"')
        self.analisar_e_esperar("analise_ok")
        expect(self.pagina.locator("#tabela-tokens tbody")).to_contain_text("<img src=x onerror=alert(1)>")
        self.assertEqual(self.pagina.locator("#analise-lexica img").count(), 0)


class TestCodigoDestacado(BaseInterface):
    def test_cada_categoria_recebe_sua_cor(self):
        self.preencher('if nota >= 7:\n    print("ok")  # fim\n')
        # Etapa 5: 'nota' nunca recebe valor, então há um erro semântico; o
        # teste trata só das cores léxicas, que continuam iguais.
        self.analisar_e_esperar("semantico_erros")
        area = self.pagina.locator("#codigo-destacado")
        for texto, classe in [("if", "cat-palavra"), ("nota", "cat-identificador"), (">=", "cat-operador"),
                              ("7", "cat-numero"), ('"ok"', "cat-string"), ("# fim", "cat-comentario")]:
            with self.subTest(texto=texto):
                expect(area.locator(f".{classe}", has_text=texto).first).to_be_visible()
        expect(area.locator(".marcador-nova-linha")).to_have_count(2)
        expect(area.locator(".marcador-dedent")).to_have_count(1)
        cores = {area.locator(f".{c}").first.evaluate("e => getComputedStyle(e).backgroundColor")
                 for c in ("cat-palavra", "cat-identificador", "cat-numero", "cat-string")}
        self.assertEqual(len(cores), 4, "categorias diferentes devem ter cores diferentes")

    def test_operadores_compostos_sem_ligaduras(self):
        # Regressão (validação no Docker): com a fonte JetBrains Mono carregada,
        # ">=" aparecia como um único símbolo "≥" no editor, no código e na tabela.
        self.preencher("x = a >= 1\ny = b != 2\n")
        self.analisar_e_esperar("semantico_erros")  # Etapa 5: 'a' e 'b' sem atribuição
        for seletor in ("#codigo", "#codigo-destacado .cat-operador", "#tabela-tokens .lexema code",
                        "#explicacao code"):
            with self.subTest(seletor=seletor):
                estilo = self.pagina.locator(seletor).first.evaluate(
                    "e => [getComputedStyle(e).fontVariantLigatures, getComputedStyle(e).fontFeatureSettings]")
                self.assertEqual(estilo[0], "none")
                self.assertIn('"calt" 0', estilo[1])

    def test_texto_do_codigo_destacado_e_igual_ao_do_editor(self):
        self.preencher(PROGRAMA_BLOCO)
        self.analisar_e_esperar("analise_ok")
        linhas = self.pagina.locator("#codigo-destacado .linha-codigo:not(.linha-fim) .conteudo")
        textos = linhas.evaluate_all(
            "ls => ls.map(l => [...l.children].filter(s => !s.classList.contains('marcador'))"
            ".map(s => s.textContent).join(''))")
        self.assertEqual(textos, PROGRAMA_BLOCO.split("\n"))


class TestErrosLexicosNaInterface(BaseInterface):
    def test_varios_erros_sao_listados_com_linha_e_coluna(self):
        self.preencher('a = 1 $ 2\nb = "aberta\nc = a // 2\n')
        self.analisar_e_esperar("lexico_erros")
        expect(self.pagina.locator("#resultado-titulo")).to_have_text("Erros léxicos encontrados")
        expect(self.mensagem).to_contain_text("3 erros léxicos encontrados")
        itens = self.pagina.locator("#lista-erros li p")
        expect(itens).to_have_count(3)
        expect(itens.nth(0)).to_have_text(
            "Erro léxico na linha 1, coluna 7: caractere não reconhecido '$'. "
            "Verifique se ele faz parte do subconjunto suportado.")
        expect(itens.nth(1)).to_contain_text("linha 2, coluna 5")
        expect(itens.nth(2)).to_contain_text("'//'")
        # Os trechos válidos continuam na tabela (o scanner não para no primeiro erro).
        expect(self.pagina.locator("#tabela-tokens tbody")).to_contain_text("IDENTIFICADOR")
        expect(self.pagina.locator("#codigo-destacado .cat-erro")).to_have_count(3)
        self.assertNotIn("Traceback", self.resultado.inner_text())

    def test_mostrar_no_codigo_seleciona_o_trecho_no_editor(self):
        self.preencher("x = 1\ny = 2 $ 3\n")
        self.analisar_e_esperar("lexico_erros")
        self.pagina.locator("#lista-erros button").click()
        expect(self.codigo).to_be_focused()
        selecao = self.codigo.evaluate("e => e.value.slice(e.selectionStart, e.selectionEnd)")
        self.assertEqual(selecao, "$")
        expect(self.pagina.locator("#passo-descricao")).to_contain_text("'$'")

    def test_palavra_fora_do_subconjunto_gera_aviso(self):
        self.preencher("for x:\n    y = 1\n")
        # Etapa 4: o aviso léxico continua e o parser recusa o 'for'.
        self.analisar_e_esperar("sintatico_erros")
        expect(self.pagina.locator("#lista-avisos li")).to_have_count(1)
        expect(self.pagina.locator("#lista-avisos")).to_contain_text("for")


class TestPassoAPasso(BaseInterface):
    def setUp(self):
        super().setUp()
        self.preencher(PROGRAMA_BLOCO)
        self.analisar_e_esperar("analise_ok")
        self.contador = self.pagina.locator("#passo-contador")
        self.descricao = self.pagina.locator("#passo-descricao")

    def test_comeca_no_ultimo_passo_e_navega_pelos_botoes(self):
        total = self.pagina.locator("#passo-barra").get_attribute("max")
        expect(self.contador).to_have_text(f"Passo {int(total) + 1} de {int(total) + 1}")
        expect(self.pagina.locator("#passo-proximo")).to_be_disabled()
        self.pagina.locator("#passo-inicio").click()
        expect(self.contador).to_contain_text("Passo 1 de")
        expect(self.descricao).to_contain_text("'x'")
        expect(self.descricao).to_contain_text("IDENTIFICADOR")
        expect(self.pagina.locator("#passo-anterior")).to_be_disabled()
        self.pagina.locator("#passo-proximo").click()
        expect(self.contador).to_contain_text("Passo 2 de")
        expect(self.descricao).to_contain_text("'='")

    def test_tokens_futuros_ficam_esmaecidos_e_o_atual_destacado(self):
        self.pagina.locator("#passo-inicio").click()
        atual = self.pagina.locator("#codigo-destacado .seg.atual")
        expect(atual).to_have_count(1)
        expect(atual).to_have_text("x")
        self.assertGreater(self.pagina.locator("#codigo-destacado .seg.futuro").count(), 10)
        expect(self.pagina.locator("#tabela-tokens tr.atual td").nth(2)).to_have_text("x")

    def test_pilha_de_indentacao_acompanha_os_blocos(self):
        self.pagina.locator('#tabela-tokens tbody tr:nth-child(11) button').click()  # INDENT
        expect(self.pagina.locator("#pilha li")).to_have_text(["0", "4"])
        expect(self.descricao).to_contain_text("INDENT")
        self.pagina.locator("#passo-fim").click()
        expect(self.pagina.locator("#pilha li")).to_have_text(["0"])

    def test_clicar_em_um_token_do_codigo_vai_ao_passo(self):
        self.pagina.locator("#codigo-destacado .cat-palavra", has_text="if").click()
        expect(self.descricao).to_contain_text("'if'")
        expect(self.descricao).to_contain_text("PALAVRA_RESERVADA")

    def test_teclado_e_reproducao_automatica(self):
        self.pagina.locator("#passo-inicio").click()
        self.pagina.locator("#passo-reproduzir").focus()
        self.pagina.keyboard.press("ArrowRight")
        expect(self.contador).to_contain_text("Passo 2 de")
        self.pagina.locator("#passo-reproduzir").click()
        expect(self.pagina.locator("#passo-reproduzir")).to_have_attribute("aria-pressed", "true")
        expect(self.contador).to_contain_text("Passo 4 de", timeout=5000)
        self.pagina.locator("#passo-reproduzir").click()
        expect(self.pagina.locator("#passo-reproduzir")).to_have_text("Reproduzir")

    def test_editar_o_codigo_avisa_que_a_analise_esta_desatualizada(self):
        expect(self.pagina.locator("#aviso-desatualizado")).to_be_hidden()
        self.codigo.press("End")
        self.pagina.keyboard.type(" ")
        expect(self.pagina.locator("#aviso-desatualizado")).to_be_visible()
        self.analisar_e_esperar("analise_ok")
        expect(self.pagina.locator("#aviso-desatualizado")).to_be_hidden()

    def test_limpar_esconde_a_analise(self):
        self.pagina.locator("#limpar").click()
        expect(self.pagina.locator("#analise-lexica")).to_be_hidden()


class TestCelular(BaseInterface):
    def test_analise_completa_sem_rolagem_horizontal_e_com_toque(self):
        contexto = _navegador.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        pagina = contexto.new_page()
        try:
            pagina.goto(BASE_URL + "/")
            pagina.select_option("#exemplo", "erros-lexicos")
            pagina.locator("#analisar").tap()
            expect(pagina.locator("#resultado")).to_have_attribute("data-estado", "lexico_erros")
            self.assertLessEqual(pagina.evaluate("document.documentElement.scrollWidth"), 390)
            pagina.locator("#passo-inicio").tap()
            expect(pagina.locator("#passo-contador")).to_contain_text("Passo 1 de")
            for seletor in ("#passo-inicio", "#passo-anterior", "#passo-proximo", "#passo-fim"):
                caixa = pagina.locator(seletor).bounding_box()
                self.assertGreaterEqual(caixa["height"], 40, f"{seletor} pequeno demais para toque")
        finally:
            contexto.close()


# ---------------------------------------------------------------------------
# Etapa 4: análise sintática e AST
# ---------------------------------------------------------------------------

PROGRAMA_PRECEDENCIA = "resultado = 10 + 5 * 2\n"


class TestArvoreSintatica(BaseInterface):
    def setUp(self):
        super().setUp()
        self.arvore = self.pagina.locator("#arvore")

    def no(self, tipo):
        return self.arvore.locator(f'[role="treeitem"][data-tipo="{tipo}"]')

    def test_arvore_exibida_para_codigo_valido_com_precedencia(self):
        self.preencher(PROGRAMA_PRECEDENCIA)
        self.analisar_e_esperar("analise_ok")
        expect(self.pagina.locator("#analise-sintatica")).to_be_visible()
        expect(self.arvore.locator('[role="treeitem"]')).to_have_count(8)
        # A multiplicação fica dentro (abaixo) da adição: é calculada primeiro.
        adicao = self.no("ADICAO")
        expect(adicao.locator('[data-tipo="MULTIPLICACAO"]')).to_have_count(1)
        expect(adicao.locator(":scope > .no-linha")).to_contain_text("valor")
        texto = self.pagina.locator("#arvore-texto")
        self.assertIn("└── ADICAO: + (valor)", texto.text_content())
        self.assertIn("    └── MULTIPLICACAO: * (direita)", texto.text_content())

    def test_parenteses_e_associatividade_mudam_a_arvore(self):
        self.preencher("a = (10 + 5) * 2\nb = 20 - 5 - 3\n")
        self.analisar_e_esperar("analise_ok")
        expect(self.no("MULTIPLICACAO").locator('[data-tipo="ADICAO"]')).to_have_count(1)
        subtracoes = self.no("SUBTRACAO")
        expect(subtracoes).to_have_count(2)
        # (20 - 5) - 3: a primeira subtração contém a segunda, à esquerda.
        expect(subtracoes.first.locator('[data-tipo="SUBTRACAO"] .no-papel').first).to_have_text("esquerda")

    def test_selecionar_no_destaca_o_trecho_e_mostra_a_regra(self):
        self.preencher(PROGRAMA_PRECEDENCIA)
        self.analisar_e_esperar("analise_ok")
        self.no("MULTIPLICACAO").locator(":scope > .no-linha").click()
        expect(self.no("MULTIPLICACAO")).to_have_attribute("aria-selected", "true")
        expect(self.pagina.locator("#sint-codigo .trecho-selecionado")).to_have_text("5 * 2")
        detalhes = self.pagina.locator("#no-detalhes")
        expect(detalhes).to_contain_text('termo = fator { ( "*" | "/" | "%" ) fator } ;')
        expect(detalhes).to_contain_text("linha 1, colunas 18–22")
        expect(detalhes.locator(".tokens-do-no li")).to_have_text(["5", "*", "2"])
        detalhes.get_by_role("button", name="Selecionar no editor").click()
        selecao = self.codigo.evaluate("e => e.value.slice(e.selectionStart, e.selectionEnd)")
        self.assertEqual(selecao, "5 * 2")

    def test_posicoes_da_arvore_coincidem_com_a_tabela_de_tokens(self):
        self.preencher(PROGRAMA_PRECEDENCIA)
        self.analisar_e_esperar("analise_ok")
        for valor, coluna in (("10", "13"), ("5", "18"), ("2", "22")):
            with self.subTest(valor=valor):
                linha_tabela = self.pagina.locator("#tabela-tokens tbody tr").filter(
                    has=self.pagina.locator(".lexema code", has_text=valor))
                expect(linha_tabela.locator("td").nth(4)).to_have_text(coluna)
                self.arvore.locator('[data-tipo="LITERAL_INTEIRO"]', has_text=valor).first.click()
                # "coluna 18" (um caractere) ou "colunas 13–14" (dois ou mais)
                expect(self.pagina.locator("#no-detalhes")).to_contain_text(
                    re.compile(rf"colunas? {coluna}(?!\d)"))

    def test_expandir_recolher_e_teclado(self):
        self.preencher(PROGRAMA_PRECEDENCIA)
        self.analisar_e_esperar("analise_ok")
        self.pagina.locator("#recolher-tudo").click()
        expect(self.arvore.locator('[role="treeitem"]:visible')).to_have_count(2)  # PROGRAMA e ATRIBUICAO
        self.pagina.locator("#expandir-tudo").click()
        expect(self.arvore.locator('[role="treeitem"]:visible')).to_have_count(8)
        raiz = self.arvore.locator('[role="treeitem"]').first
        raiz.focus()
        self.pagina.keyboard.press("ArrowDown")
        expect(self.no("ATRIBUICAO")).to_be_focused()
        self.pagina.keyboard.press("ArrowLeft")
        expect(self.no("ATRIBUICAO")).to_have_attribute("aria-expanded", "false")
        self.pagina.keyboard.press("ArrowRight")
        expect(self.no("ATRIBUICAO")).to_have_attribute("aria-expanded", "true")

    def test_filtro_por_tipo(self):
        self.preencher(PROGRAMA_PRECEDENCIA)
        self.analisar_e_esperar("analise_ok")
        self.pagina.select_option("#filtro-tipo", "LITERAL_INTEIRO")
        expect(self.arvore.locator(".no-linha.filtrado")).to_have_count(3)
        expect(self.pagina.locator("#filtro-info")).to_have_text("3 nó(s) LITERAL_INTEIRO destacado(s).")
        self.pagina.select_option("#filtro-tipo", "")
        expect(self.arvore.locator(".no-linha.filtrado")).to_have_count(0)

    def test_exportar_ast_em_json(self):
        self.preencher(PROGRAMA_PRECEDENCIA)
        self.analisar_e_esperar("analise_ok")
        with self.pagina.expect_download() as info:
            self.pagina.locator("#exportar-json").click()
        download = info.value
        self.assertEqual(download.suggested_filename, "ast.json")
        dados = json.loads(Path(download.path()).read_text(encoding="utf-8"))
        self.assertEqual(dados["codigo"], PROGRAMA_PRECEDENCIA)
        self.assertEqual(dados["ast"]["filhos"][0]["filhos"][1]["tipo"], "ADICAO")

    def test_arvore_de_derivacao_tem_regras_e_todos_os_tokens(self):
        self.preencher("x = 1\n")
        self.analisar_e_esperar("analise_ok")
        self.pagina.locator("#ver-derivacao").click()
        expect(self.pagina.locator("#ver-derivacao")).to_have_attribute("aria-pressed", "true")
        regras = self.arvore.locator(".deriv-regra")
        expect(regras).to_have_text(["programa", "instrucao", "atribuicao", "expressao", "comparacao",
                                     "soma", "termo", "fator", "primario"])
        terminais = self.arvore.locator(".deriv-terminal")
        expect(terminais).to_have_count(5)  # x, =, 1, NOVA_LINHA, FIM_DE_ARQUIVO
        expect(self.pagina.locator("#filtro-tipo")).to_be_disabled()
        self.pagina.locator("#ver-ast").click()
        expect(self.arvore.locator('[role="treeitem"]')).to_have_count(4)

    def test_explicacao_sobre_analise_sintatica_e_ast(self):
        self.preencher("x = 1\n")
        self.analisar_e_esperar("analise_ok")
        self.pagina.locator("#explicacao-ast summary").click()
        expect(self.pagina.locator("#explicacao-ast")).to_contain_text("descendente recursivo")
        expect(self.pagina.locator("#explicacao-ast")).to_contain_text("árvore de derivação")

    def test_legenda_usa_forma_alem_da_cor(self):
        self.preencher(PROGRAMA_PRECEDENCIA)
        self.analisar_e_esperar("analise_ok")
        expect(self.pagina.locator("#legenda-nos li")).to_have_count(6)
        rotulo = self.no("ADICAO").get_attribute("aria-label")
        self.assertIn("operação", rotulo)


class TestPassoAPassoDoParser(BaseInterface):
    def setUp(self):
        super().setUp()
        self.preencher(PROGRAMA_PRECEDENCIA)
        self.analisar_e_esperar("analise_ok")
        self.descricao = self.pagina.locator("#sint-descricao")
        self.pilha = self.pagina.locator("#sint-pilha li")

    def test_primeiro_passo_entra_na_regra_inicial(self):
        self.pagina.locator("#sint-inicio").click()
        expect(self.pagina.locator("#sint-contador")).to_contain_text("Passo 1 de")
        expect(self.descricao).to_contain_text("Aplica a regra programa")
        expect(self.pilha).to_have_text(["programa"])
        expect(self.pagina.locator("#sint-tokens li.atual")).to_have_text("resultado")

    def test_pilha_de_regras_desce_ate_o_primario(self):
        self.pagina.locator("#sint-inicio").click()
        while "primario" not in (self.pilha.last.text_content() or ""):
            self.pagina.locator("#sint-proximo").click()
        expect(self.pilha).to_have_text(["programa", "instrucao", "atribuicao", "expressao", "comparacao",
                                         "soma", "termo", "fator", "primario"])
        expect(self.pagina.locator("#sint-tokens li.atual")).to_have_text("10")

    def test_nos_ainda_nao_construidos_ficam_esmaecidos(self):
        self.pagina.locator("#sint-inicio").click()
        expect(self.pagina.locator("#arvore .no-linha.futuro")).to_have_count(8)
        self.pagina.locator("#sint-fim").click()
        expect(self.pagina.locator("#arvore .no-linha.futuro")).to_have_count(0)

    def test_teclado_no_reprodutor_do_parser(self):
        self.pagina.locator("#sint-inicio").click()
        self.pagina.locator("#sint-reproduzir").focus()
        self.pagina.keyboard.press("ArrowRight")
        expect(self.pagina.locator("#sint-contador")).to_contain_text("Passo 2 de")
        self.pagina.keyboard.press("End")
        expect(self.pagina.locator("#sint-proximo")).to_be_disabled()


class TestErrosSintaticosNaInterface(BaseInterface):
    def test_erro_sintatico_com_encontrado_esperado_regra_e_localizacao(self):
        self.preencher("x = 1\nif x > 5\n    print(x)\n")
        self.analisar_e_esperar("sintatico_erros")
        expect(self.pagina.locator("#resultado-titulo")).to_have_text("Erros sintáticos encontrados")
        erro = self.pagina.locator("#lista-erros-sintaticos li")
        expect(erro).to_have_count(1)
        expect(erro.locator(".selo-erro")).to_have_text("Erro sintático")
        expect(erro.locator("p")).to_contain_text("Erro sintático na linha 2, coluna 9: era esperado ':'")
        expect(erro.locator(".erro-campos dd").nth(0)).to_have_text("fim da linha")
        expect(erro.locator(".erro-campos dd").nth(1)).to_have_text("':'")
        expect(erro.locator(".producao")).to_contain_text('condicional = "if" expressao ":" bloco')
        self.assertNotIn("Traceback", self.resultado.inner_text())
        # Sem AST: a interface explica por quê e marca o local no código.
        expect(self.pagina.locator("#arvore-aviso")).to_contain_text("A AST não foi construída")
        expect(self.pagina.locator("#sint-codigo .trecho-erro")).to_have_count(1)
        expect(self.pagina.locator("#exportar-json")).to_be_disabled()

    def test_mostrar_no_codigo_leva_ao_passo_do_erro(self):
        self.preencher("x = 5 + * 2\n")
        self.analisar_e_esperar("sintatico_erros")
        self.pagina.locator("#lista-erros-sintaticos button", has_text="Mostrar no código").click()
        expect(self.pagina.locator("#sint-descricao")).to_contain_text("dois operadores seguidos")
        selecao = self.codigo.evaluate("e => e.value.slice(e.selectionStart, e.selectionEnd)")
        self.assertEqual(selecao, "*")

    def test_varios_erros_sao_acumulados(self):
        self.preencher("a = 1 +\nb = 2\nelse:\n    c = 3\nd = (1 2)\n")
        self.analisar_e_esperar("sintatico_erros")
        codigos = self.pagina.locator("#lista-erros-sintaticos li").evaluate_all(
            "ls => ls.map(l => l.dataset.codigo)")
        self.assertEqual(codigos, ["operando_ausente", "else_sem_if", "parentese_nao_fechado"])

    def test_erro_lexico_e_sintatico_sao_distinguidos(self):
        self.preencher("x = 1 $ 2\n")
        self.analisar_e_esperar("lexico_erros")
        expect(self.pagina.locator("#lista-erros h4")).to_have_text("Erros léxicos (1)")
        expect(self.pagina.locator("#lista-erros-sintaticos")).to_have_count(0)
        expect(self.mensagem).to_contain_text("A análise sintática não foi executada.")
        motivo = self.pagina.locator("#sintatico-motivo")
        expect(motivo).to_be_visible()
        expect(motivo).to_contain_text("não foi executada porque o código tem 1 erro léxico")
        expect(self.pagina.locator("#sintatico-conteudo")).to_be_hidden()
        # A análise léxica continua sendo exibida normalmente.
        expect(self.pagina.locator("#analise-lexica")).to_be_visible()

    def test_entrada_grande_e_estranha_nao_quebra_a_interface(self):
        codigo = "x = " + "(" * 250 + "1" + ")" * 250 + "\n" + "y = 1 + 2 * 3\n" * 300
        self.preencher(codigo)
        self.analisar_e_esperar("sintatico_erros")
        expect(self.pagina.locator("#lista-erros-sintaticos li").first).to_contain_text("aninhadas demais")
        self.preencher("y = 1 + 2 * 3\n" * 400)
        self.analisar_e_esperar("analise_ok")
        expect(self.pagina.locator("#arvore")).to_be_visible()

    def test_editar_codigo_marca_a_arvore_como_desatualizada(self):
        self.preencher("x = 1\n")
        self.analisar_e_esperar("analise_ok")
        self.codigo.press("End")
        self.pagina.keyboard.type(" ")
        expect(self.pagina.locator("#aviso-desatualizado-sint")).to_be_visible()


class TestCelularSintatico(BaseInterface):
    def test_arvore_no_celular_sem_rolagem_horizontal_da_pagina(self):
        contexto = _navegador.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        pagina = contexto.new_page()
        try:
            pagina.goto(BASE_URL + "/")
            pagina.select_option("#exemplo", "repeticao")
            pagina.locator("#analisar").tap()
            expect(pagina.locator("#resultado")).to_have_attribute("data-estado", "analise_ok")
            pagina.locator('#arvore [data-tipo="REPETICAO"] > .no-linha').tap()
            expect(pagina.locator("#no-detalhes")).to_contain_text("repeticao")
            self.assertLessEqual(pagina.evaluate("document.documentElement.scrollWidth"), 390)
        finally:
            contexto.close()


# ---------------------------------------------------------------------------
# Etapa 4 (diferencial): assistente de IA. As respostas do Ollama são
# simuladas interceptando /api/ia/* no navegador; o backend real e o modelo
# são testados em backend/tests/test_ia.py e em scripts/testar-ia.ps1.
# ---------------------------------------------------------------------------

RESPOSTA_IA = {
    "recebido": True, "gerado_por_ia": True, "modelo": "llama3.2", "tipo": "no",
    "pergunta": "Explique este nó.",
    "resposta": "A **multiplicação** fica abaixo da adição.\n\nPor isso é calculada primeiro. <b>sem html</b>",
    "contexto_enviado": {"no": {"tipo": "MULTIPLICACAO"}},
    "aviso": "Explicação gerada por IA (Llama 3.2 via Ollama). Ela pode conter erros: "
             "o resultado oficial é o do scanner e do parser.",
}

PERGUNTAS_CHIPS = [
    "Qual a diferença entre scanner e parser?",
    "O que são símbolos terminais e não terminais?",
    "Qual a diferença entre a AST e a árvore de derivação?",
]


class TestAssistenteIA(BaseInterface):
    def simular(self, resposta=None, status=200, disponivel=True):
        self.pedidos_ia = []

        def explicar(rota):
            self.pedidos_ia.append(json.loads(rota.request.post_data))
            rota.fulfill(status=status, json=resposta if resposta is not None else RESPOSTA_IA)

        self.pagina.route("**/api/ia/status", lambda r: r.fulfill(json={
            "disponivel": disponivel, "modelo": "llama3.2", "modelo_instalado": disponivel,
            "mensagem": None if disponivel else "Modelo ausente."}))
        self.pagina.route("**/api/ia/explicar", explicar)
        self.pagina.reload()

    def test_explicar_no_envia_a_referencia_e_mostra_a_resposta_identificada_como_ia(self):
        self.simular()
        expect(self.pagina.locator("#ia-status")).to_have_text("Disponível (modelo llama3.2)")
        self.preencher("resultado = 10 + 5 * 2\n")
        self.analisar_e_esperar("analise_ok")
        no = self.pagina.locator('#arvore [data-tipo="MULTIPLICACAO"]')
        no.locator(":scope > .no-linha").click()
        id_no = int(no.get_attribute("data-id"))
        self.pagina.get_by_role("button", name="Explicar este nó com IA").click()
        expect(self.pagina.locator(".selo-ia")).to_contain_text("Gerado por IA (llama3.2)")
        self.assertEqual(self.pedidos_ia, [{"codigo": "resultado = 10 + 5 * 2\n", "tipo": "no", "referencia": id_no}])
        resposta = self.pagina.locator(".ia-item").first.locator(".ia-resposta p")
        expect(resposta).to_have_text(["A multiplicação fica abaixo da adição.",
                                       "Por isso é calculada primeiro. <b>sem html</b>"])
        self.assertEqual(self.pagina.locator(".ia-resposta b").count(), 0)
        expect(self.pagina.locator(".ia-aviso")).to_contain_text("pode conter erros")
        self.pagina.locator(".ia-contexto summary").click()
        expect(self.pagina.locator(".ia-contexto pre")).to_contain_text("MULTIPLICACAO")

    def test_entender_erro_sintatico_com_ia(self):
        self.simular()
        self.preencher("x = 1\nif x > 5\n    print(x)\n")
        self.analisar_e_esperar("sintatico_erros")
        self.pagina.get_by_role("button", name="Entender erro com IA").click()
        expect(self.pagina.locator(".ia-item").first.locator(".ia-alvo")).to_contain_text("Erro na linha 2")
        expect(self.pagina.locator(".ia-item").first.locator(".ia-resposta")).to_be_visible()
        self.assertEqual(self.pedidos_ia[0]["tipo"], "erro")
        self.assertEqual(self.pedidos_ia[0]["referencia"], 0)

    def test_explicar_token_do_passo_a_passo(self):
        self.simular()
        self.preencher("resultado = 10\n")
        self.analisar_e_esperar("analise_ok")
        self.pagina.locator("#passo-inicio").click()
        self.pagina.locator("#explicar-token").click()
        expect(self.pagina.locator(".ia-item").first.locator(".ia-alvo")).to_contain_text("Token resultado")
        self.assertEqual(self.pedidos_ia[0], {"codigo": "resultado = 10\n", "tipo": "token", "referencia": 0})

    def test_professor_virtual_pergunta_sugerida_e_livre(self):
        self.simular()
        self.pagina.locator(".chip-pergunta", has_text="Qual a diferença entre scanner e parser?").click()
        expect(self.pagina.locator(".ia-item").first.locator(".ia-resposta")).to_be_visible()
        self.assertEqual(self.pedidos_ia[0]["tipo"], "pergunta")
        self.assertEqual(self.pedidos_ia[0]["pergunta"], "Qual a diferença entre scanner e parser?")
        self.pagina.locator("#ia-perguntar").click()  # pergunta vazia não é enviada
        self.assertEqual(len(self.pedidos_ia), 1)
        self.pagina.locator("#ia-pergunta").fill("O que é um não terminal?")
        self.pagina.locator("#ia-pergunta").press("Enter")
        # Histórico: a nova pergunta entra em cima e a anterior continua visível.
        expect(self.pagina.locator(".ia-item").first.locator(".ia-alvo")).to_contain_text("O que é um não terminal?")
        expect(self.pagina.locator(".ia-item")).to_have_count(2)
        expect(self.pagina.locator("#ia-pergunta")).to_have_value("")
        self.assertEqual(len(self.pedidos_ia), 2)

    def test_ia_indisponivel_mostra_mensagem_e_a_analise_continua(self):
        erro = {"recebido": False, "erro": {"tipo": "ia_indisponivel",
                                            "mensagem": "O assistente de IA está indisponível."}}
        self.simular(resposta=erro, status=503, disponivel=False)
        expect(self.pagina.locator("#ia-status")).to_contain_text("Indisponível")
        self.preencher("x = 1\n")
        self.analisar_e_esperar("analise_ok")
        self.pagina.locator(".chip-pergunta").first.click()
        expect(self.pagina.locator(".ia-erro")).to_have_text("O assistente de IA está indisponível.")
        expect(self.pagina.locator("#arvore")).to_be_visible()

    def test_carregando_e_cancelar(self):
        # Atualizado no histórico de dúvidas: os botões só ficam desativados com
        # 3 perguntas pendentes (antes, com 1), e cada pergunta tem seu Cancelar.
        self.pagina.route("**/api/ia/explicar", lambda rota: None)  # nunca responde
        self.pagina.reload()
        self.pagina.locator(".chip-pergunta").first.click()
        expect(self.pagina.locator(".ia-carregando")).to_contain_text("Gerando explicação")
        expect(self.pagina.locator("#ia-saida")).to_have_attribute("aria-busy", "true")
        expect(self.pagina.locator(".chip-pergunta").first).to_be_enabled()
        self.pagina.locator("#ia-cancelar").click()
        expect(self.pagina.locator(".ia-erro")).to_have_text("Pedido de explicação cancelado.")
        expect(self.pagina.locator("#ia-saida")).to_have_attribute("aria-busy", "false")
        expect(self.pagina.locator(".chip-pergunta").first).to_be_enabled()

    def test_status_real_sem_ollama_nao_quebra_a_pagina(self):
        # Sem simulação: o backend real responde (disponível ou não) e a
        # página continua funcionando.
        expect(self.pagina.locator("#ia-status")).not_to_have_text("Verificando o assistente…", timeout=10000)
        self.preencher("x = 10 + 5 * 2\n")
        self.analisar_e_esperar("analise_ok")

    def test_navegador_so_conversa_com_o_backend(self):
        urls = []
        self.pagina.on("request", lambda r: urls.append(r.url))
        self.simular()
        self.pagina.locator(".chip-pergunta").first.click()
        expect(self.pagina.locator(".ia-item").first.locator(".ia-resposta")).to_be_visible()
        self.assertFalse([u for u in urls if "11434" in u or "ollama" in u])
        self.assertTrue(any(u.endswith("/api/ia/explicar") for u in urls))


# ---------------------------------------------------------------------------
# Etapa 5: análise semântica e tabela de símbolos
# ---------------------------------------------------------------------------

PROGRAMA_SEMANTICO = "x = 10\ntotal = x + 5\nprint(totl)\n"


class TestAnaliseSemanticaNaInterface(BaseInterface):
    def painel(self):
        return self.pagina.locator("#analise-semantica")

    def test_tabela_de_simbolos_para_codigo_valido(self):
        self.pagina.select_option("#exemplo", "tabela-simbolos")
        self.analisar_e_esperar("analise_ok")
        expect(self.painel()).to_be_visible()
        expect(self.pagina.locator("#semantico-resumo")).to_contain_text("sem erros")
        embutido = self.pagina.locator('.escopo-simbolos[data-escopo="embutido"]')
        globais = self.pagina.locator('.escopo-simbolos[data-escopo="global"]')
        expect(embutido.locator("tbody tr")).to_have_count(2)            # len e print
        expect(globais.locator("tbody tr")).to_have_count(5)
        linha = globais.locator('tr[data-simbolo="situacao"]')
        expect(linha).to_contain_text("str")
        expect(linha).to_contain_text("linha 6, coluna 5")              # declarada dentro do if
        expect(globais.locator('tr[data-simbolo="nota"]')).to_contain_text("float")
        expect(embutido.locator('tr[data-simbolo="len"]')).to_contain_text("len(texto) -> int")
        # Sem diagnósticos semânticos na área de resultado.
        expect(self.pagina.locator("#lista-erros-semanticos")).to_have_count(0)

    def test_erro_semantico_com_mensagem_localizacao_regra_e_sugestao(self):
        self.preencher(PROGRAMA_SEMANTICO)
        self.analisar_e_esperar("semantico_erros")
        expect(self.pagina.locator("#resultado-titulo")).to_have_text("Erros semânticos encontrados")
        cartao = self.pagina.locator("#lista-erros-semanticos li")
        expect(cartao).to_have_count(1)
        expect(cartao.locator(".selo-erro")).to_have_text("Erro semântico")
        expect(cartao.locator(".diagnostico-mensagem")).to_have_text(
            "Erro semântico na linha 3, coluna 7: o identificador 'totl' foi usado, mas não recebeu "
            "valor antes deste ponto (não está no escopo global nem no escopo embutido).")
        expect(cartao.locator(".producao")).to_have_text("IDENTIFICADOR_NAO_DEFINIDO")
        expect(cartao).to_contain_text("já tenha recebido valor")  # a regra explicada
        expect(cartao.locator(".diagnostico-sugestao")).to_contain_text("Você quis dizer 'total'?")
        expect(cartao).to_contain_text("NameError")
        expect(cartao).to_contain_text("IDENTIFICADOR (nó")
        self.assertNotIn("Traceback", self.resultado.inner_text())
        # O trecho aparece sublinhado no código do painel semântico.
        expect(self.pagina.locator("#sem-codigo .trecho-erro-semantico")).to_have_text("totl")

    def test_aviso_semantico_tem_selo_proprio_e_nao_e_erro(self):
        self.pagina.select_option("#exemplo", "avisos-semanticos")
        self.analisar_e_esperar("semantico_avisos")
        avisos = self.pagina.locator("#lista-avisos-semanticos li")
        expect(avisos).to_have_count(3)
        expect(avisos.first.locator(".selo-erro")).to_have_text("Aviso semântico")
        expect(self.pagina.locator("#lista-avisos-semanticos")).to_contain_text("LACO_POSSIVELMENTE_INFINITO")
        expect(self.pagina.locator("#lista-erros-semanticos")).to_have_count(0)

    def test_tres_tipos_de_erro_sao_distinguidos_por_texto_icone_e_cor(self):
        selos = {}
        for codigo, estado, seletor in [
            ("x = 1 $ 2\n", "lexico_erros", "#lista-erros .selo-erro"),
            ("x = 1 +\n", "sintatico_erros", "#lista-erros-sintaticos .selo-erro"),
            ("print(y)\n", "semantico_erros", "#lista-erros-semanticos .selo-erro"),
        ]:
            self.preencher(codigo)
            self.analisar_e_esperar(estado)
            selo = self.pagina.locator(seletor).first
            selos[estado] = (
                selo.inner_text(),
                selo.evaluate("e => getComputedStyle(e, '::before').content"),
                selo.evaluate("e => getComputedStyle(e).backgroundColor"),
            )
        self.assertEqual([s[0] for s in selos.values()], ["Erro léxico", "Erro sintático", "Erro semântico"])
        self.assertEqual(len({s[1] for s in selos.values()}), 3, "ícones diferentes")
        self.assertEqual(len({s[2] for s in selos.values()}), 3, "cores diferentes")

    def test_erro_sintatico_nao_executa_a_semantica_e_explica(self):
        self.preencher("total = x +\n")
        self.analisar_e_esperar("sintatico_erros")
        motivo = self.pagina.locator("#semantico-motivo")
        expect(motivo).to_be_visible()
        expect(motivo).to_contain_text("não foi executada porque o código tem 1 erro sintático")
        expect(self.pagina.locator("#semantico-conteudo")).to_be_hidden()
        expect(self.pagina.locator("#lista-erros-semanticos")).to_have_count(0)

    def test_erro_lexico_nao_executa_a_semantica(self):
        self.preencher("x = 1 $ y\n")
        self.analisar_e_esperar("lexico_erros")
        expect(self.pagina.locator("#semantico-motivo")).to_contain_text("erros léxicos")
        expect(self.pagina.locator("#sintatico-motivo")).to_be_visible()

    def test_selecionar_simbolo_destaca_declaracao_e_usos(self):
        self.preencher("x = 1\nx = x + 2\nprint(x)\n")
        self.analisar_e_esperar("analise_ok")
        self.pagina.locator('#tabela-simbolos button', has_text="x").click()
        codigo = self.pagina.locator("#sem-codigo")
        expect(codigo.locator(".trecho-declaracao")).to_have_count(1)
        expect(codigo.locator(".trecho-atribuicao")).to_have_count(1)
        expect(codigo.locator(".trecho-uso")).to_have_count(2)
        detalhes = self.pagina.locator("#simbolo-detalhes")
        expect(detalhes).to_contain_text("Atribuições (2)")
        expect(detalhes).to_contain_text("Usos (2)")
        expect(self.pagina.locator('tr[data-simbolo="x"]')).to_have_class(re.compile("selecionado"))
        # Clicar em um uso seleciona o nome no editor.
        detalhes.get_by_role("button", name="linha 3, col. 7").click()
        selecao = self.codigo.evaluate("e => e.value.slice(e.selectionStart, e.selectionEnd)")
        self.assertEqual(selecao, "x")

    def test_mostrar_no_codigo_e_ver_no_na_ast(self):
        self.preencher(PROGRAMA_SEMANTICO)
        self.analisar_e_esperar("semantico_erros")
        cartao = self.pagina.locator("#lista-erros-semanticos li")
        cartao.get_by_role("button", name=re.compile("Mostrar no código")).click()
        selecao = self.codigo.evaluate("e => e.value.slice(e.selectionStart, e.selectionEnd)")
        self.assertEqual(selecao, "totl")
        expect(self.pagina.locator("#sem-descricao")).to_contain_text("IDENTIFICADOR_NAO_DEFINIDO")
        cartao.get_by_role("button", name="Ver nó na AST").click()
        selecionado = self.pagina.locator('#arvore [aria-selected="true"]')
        expect(selecionado).to_have_attribute("data-tipo", "IDENTIFICADOR")
        detalhes = self.pagina.locator("#no-detalhes")
        expect(detalhes).to_contain_text("linha 3, colunas 7–10")
        expect(detalhes).to_contain_text("IDENTIFICADOR_NAO_DEFINIDO")   # diagnóstico do nó

    def test_no_da_ast_mostra_o_tipo_calculado(self):
        self.preencher("r = 10 + 2.5 * 2\n")
        self.analisar_e_esperar("analise_ok")
        self.pagina.locator('#arvore [data-tipo="ADICAO"] > .no-linha').click()
        expect(self.pagina.locator("#no-detalhes .no-tipo-semantico")).to_have_text("float")

    def test_posicoes_da_tabela_de_simbolos_coincidem_com_tokens_e_ast(self):
        self.preencher("a = 1\nif a > 0:\n    bb = a * 2\nelse:\n    bb = 0\nprint(bb)\n")
        self.analisar_e_esperar("analise_ok")
        resposta = self.pagina.evaluate(
            "async () => (await fetch('/api/analisar', {method: 'POST', headers: {'Content-Type': 'application/json'},"
            " body: JSON.stringify({codigo: document.querySelector('#codigo').value})})).json()")
        tokens = {(t["linha"], t["coluna"]): t for t in resposta["tokens"]}
        for s in resposta["semantico"]["tabelaSimbolos"]:
            if s["escopo"] != "global":
                continue
            linha_tabela = self.pagina.locator(f'.escopo-global tr[data-simbolo="{s["nome"]}"]')
            expect(linha_tabela).to_contain_text(f'linha {s["linha"]}, coluna {s["coluna"]}')
            self.assertEqual(tokens[(s["linha"], s["coluna"])]["lexema"], s["nome"])
            # O nó da declaração na árvore tem a mesma posição.
            self.pagina.locator(f'.escopo-global tr[data-simbolo="{s["nome"]}"] button').click()
            self.pagina.get_by_role("button", name="Ver declaração na AST").click()
            expect(self.pagina.locator("#no-detalhes")).to_contain_text(
                f'linha {s["linha"]}, colunas {s["coluna"]}–{s["coluna"] + len(s["nome"]) - 1}'
                if len(s["nome"]) > 1 else f'linha {s["linha"]}, coluna {s["coluna"]}')

    def test_passo_a_passo_semantico_mostra_a_tabela_em_cada_passo(self):
        self.preencher("x = 1\ny = x + 1\n")
        self.analisar_e_esperar("analise_ok")
        self.pagina.locator("#sem-inicio").click()
        expect(self.pagina.locator("#sem-contador")).to_contain_text("Passo 1 de")
        expect(self.pagina.locator("#sem-descricao")).to_contain_text("raiz da AST")
        expect(self.pagina.locator("#sem-tabela-passo")).to_contain_text("escopo global vazio")
        for _ in range(4):
            self.pagina.locator("#sem-proximo").click()
        expect(self.pagina.locator("#sem-tabela-passo li")).to_have_count(1)
        self.pagina.locator("#sem-reprodutor").press("End")
        expect(self.pagina.locator("#sem-tabela-passo li")).to_have_count(2)
        expect(self.pagina.locator("#sem-descricao")).to_contain_text("Fim da análise semântica")

    def test_editar_codigo_marca_a_semantica_como_desatualizada(self):
        self.preencher("x = 1\n")
        self.analisar_e_esperar("analise_ok")
        self.codigo.press("End")
        self.pagina.keyboard.type(" ")
        expect(self.pagina.locator("#aviso-desatualizado-sem")).to_be_visible()

    def test_limpar_esconde_a_semantica(self):
        self.preencher("x = 1\n")
        self.analisar_e_esperar("analise_ok")
        self.pagina.locator("#limpar").click()
        expect(self.painel()).to_be_hidden()

    def test_entrada_grande_nao_quebra_a_tabela(self):
        self.preencher("".join(f"v{i} = {i}\n" for i in range(300)) + "print(v1 + nada)\n")
        self.analisar_e_esperar("semantico_erros")
        expect(self.pagina.locator('.escopo-global tbody tr')).to_have_count(300)
        expect(self.pagina.locator("#lista-erros-semanticos li")).to_have_count(1)

    def test_html_no_codigo_aparece_como_texto_na_tabela(self):
        self.preencher('x = "<b>oi</b>"\nprint(x)\n')
        self.analisar_e_esperar("analise_ok")
        expect(self.pagina.locator("#sem-codigo b")).to_have_count(0)
        expect(self.pagina.locator("#sem-codigo")).to_contain_text("<b>oi</b>")

    def test_explicacao_sobre_analise_semantica(self):
        self.preencher("x = 1\n")
        self.analisar_e_esperar("analise_ok")
        explicacao = self.pagina.locator("#explicacao-semantica")
        explicacao.locator("summary").click()
        expect(explicacao).to_contain_text("tabela de símbolos")
        expect(explicacao).to_contain_text("blocos de if e while não criam escopo")


class TestSemanticaCelular(BaseInterface):
    def test_tabela_de_simbolos_no_celular_sem_rolagem_horizontal(self):
        contexto = _navegador.new_context(viewport={"width": 360, "height": 780}, has_touch=True, is_mobile=True)
        pagina = contexto.new_page()
        try:
            pagina.goto(BASE_URL + "/")
            pagina.select_option("#exemplo", "erros-semanticos")
            pagina.locator("#analisar").tap()
            expect(pagina.locator("#resultado")).to_have_attribute("data-estado", "semantico_erros")
            pagina.locator('#tabela-simbolos button', has_text="idade").tap()
            expect(pagina.locator("#simbolo-detalhes")).to_contain_text("idade")
            self.assertLessEqual(pagina.evaluate("document.documentElement.scrollWidth"), 360)
        finally:
            contexto.close()


class TestAssistenteIASemantico(BaseInterface):
    simular = TestAssistenteIA.simular  # mesmo Ollama simulado da Etapa 4

    def test_entender_erro_com_ia_semantico(self):
        self.simular()
        self.preencher("print(y)\nz = 1 / 0\n")
        self.analisar_e_esperar("semantico_erros")
        self.pagina.locator("#lista-avisos-semanticos").get_by_role("button", name="Entender com IA").click()
        expect(self.pagina.locator(".ia-item").first.locator(".ia-alvo")).to_contain_text("Aviso semântico na linha 2")
        expect(self.pagina.locator(".ia-item").first.locator(".ia-resposta")).to_be_visible()
        # Avisos vêm depois dos erros na referência enviada ao backend.
        self.assertEqual(self.pedidos_ia[0], {"codigo": "print(y)\nz = 1 / 0\n", "tipo": "erro_semantico", "referencia": 1})

    def test_explicar_simbolo_com_ia_semantico(self):
        self.simular()
        self.preencher("x = 1\nprint(x)\n")
        self.analisar_e_esperar("analise_ok")
        self.pagina.locator('#tabela-simbolos button', has_text="x").click()
        self.pagina.locator("#explicar-simbolo").click()
        expect(self.pagina.locator(".ia-item").first.locator(".ia-alvo")).to_contain_text("Símbolo x")
        self.assertEqual(self.pedidos_ia[0]["tipo"], "simbolo")
        self.assertEqual(self.pedidos_ia[0]["referencia"], "x")


class TestHistoricoDeDuvidasIA(BaseInterface):
    """Histórico de dúvidas: até 3 perguntas pendentes ao mesmo tempo, enviadas
    uma de cada vez, e respostas anteriores visíveis e salvas no navegador."""

    def segurar(self):
        """Ollama simulado que só responde quando o teste libera."""
        self.pedidos_ia, self.rotas = [], []

        def explicar(rota):
            self.pedidos_ia.append(json.loads(rota.request.post_data))
            self.rotas.append(rota)

        self.pagina.route("**/api/ia/status", lambda r: r.fulfill(json={
            "disponivel": True, "modelo": "llama3.2", "modelo_instalado": True, "mensagem": None}))
        self.pagina.route("**/api/ia/explicar", explicar)
        self.pagina.reload()

    def responder(self, i, texto):
        self.rotas[i].fulfill(json={**RESPOSTA_IA, "resposta": texto})

    def chip(self, n):
        return self.pagina.locator(".chip-pergunta").nth(n)

    def test_ate_tres_perguntas_pendentes_e_a_quarta_espera(self):
        self.segurar()
        self.chip(0).click()
        self.preencher("x = 1\n")
        self.analisar_e_esperar("analise_ok")
        self.pagina.locator("#ia-pergunta").fill("O que é um token?")
        self.pagina.locator("#ia-pergunta").press("Enter")
        self.chip(1).click()
        expect(self.pagina.locator('.ia-item[data-pendente="sim"]')).to_have_count(3)
        expect(self.pagina.locator("#ia-fila")).to_contain_text("3 de 3 perguntas pendentes")
        expect(self.chip(2)).to_be_disabled()
        expect(self.pagina.locator("#ia-perguntar")).to_be_disabled()
        # Fila: só a primeira foi enviada ao backend; as outras esperam a vez.
        self.assertEqual(len(self.pedidos_ia), 1)
        expect(self.pagina.locator('.ia-item[data-estado="fila"]')).to_have_count(2)
        expect(self.pagina.locator('.ia-item[data-estado="fila"]').first).to_contain_text("posição 3")

    def test_respostas_chegam_em_ordem_e_ficam_no_historico(self):
        self.segurar()
        self.chip(0).click()
        self.chip(1).click()
        self.chip(2).click()
        self.responder(0, "Resposta um.")
        expect(self.pagina.locator('.ia-item[data-estado="sucesso"]')).to_have_count(1)
        self.pagina.wait_for_function("() => document.querySelectorAll('.ia-item[data-estado=gerando]').length === 1")
        self.assertEqual(len(self.pedidos_ia), 2)
        expect(self.chip(3)).to_be_enabled()   # voltou a ter vaga
        self.responder(1, "Resposta dois.")
        self.pagina.wait_for_function("() => document.querySelectorAll('.ia-item[data-estado=sucesso]').length === 2")
        self.responder(2, "Resposta três.")
        expect(self.pagina.locator('.ia-item[data-estado="sucesso"]')).to_have_count(3)
        # Mais recente em cima; as três respostas continuam visíveis.
        expect(self.pagina.locator(".ia-item .ia-resposta")).to_have_text(
            ["Resposta três.", "Resposta dois.", "Resposta um."])
        self.assertEqual([p["pergunta"] for p in self.pedidos_ia], PERGUNTAS_CHIPS[:3])
        expect(self.pagina.locator("#ia-total")).to_have_text("3")
        expect(self.pagina.locator("#ia-fila")).to_be_hidden()
        expect(self.pagina.locator("#ia-saida")).to_have_attribute("aria-busy", "false")

    def test_cancelar_uma_pergunta_da_fila(self):
        self.segurar()
        self.chip(0).click()
        self.chip(1).click()
        segunda = self.pagina.locator('.ia-item[data-estado="fila"]')
        segunda.get_by_role("button", name="Cancelar esta pergunta").click()
        expect(self.pagina.locator('.ia-item[data-estado="erro"] .ia-erro')).to_have_text("Pedido de explicação cancelado.")
        self.responder(0, "Só a primeira.")
        expect(self.pagina.locator('.ia-item[data-estado="sucesso"]')).to_have_count(1)
        self.assertEqual(len(self.pedidos_ia), 1)   # a cancelada nunca foi enviada

    def test_historico_salvo_reaparece_ao_recarregar_e_pode_ser_limpo(self):
        self.segurar()
        self.chip(0).click()
        self.responder(0, "Resposta guardada.")
        expect(self.pagina.locator('.ia-item[data-estado="sucesso"]')).to_have_count(1)
        self.pagina.reload()
        salvo = self.pagina.locator('.ia-item[data-estado="salvo"]')
        expect(salvo).to_have_count(1)
        expect(salvo).to_contain_text("Do histórico salvo")
        expect(salvo.locator(".ia-resposta")).to_have_text("Resposta guardada.")
        expect(salvo.locator(".selo-ia")).to_contain_text("Gerado por IA (llama3.2)")
        self.pagina.locator("#ia-limpar-historico").click()
        expect(self.pagina.locator(".ia-item")).to_have_count(0)
        expect(self.pagina.locator("#ia-historico-topo")).to_be_hidden()
        self.pagina.reload()
        expect(self.pagina.locator(".ia-item")).to_have_count(0)

    def test_historico_corrompido_no_navegador_nao_quebra(self):
        self.pagina.evaluate("localStorage.setItem('compiladores-ia-historico-v1', '{quebrado')")
        self.pagina.reload()
        expect(self.pagina.locator(".ia-item")).to_have_count(0)
        expect(self.pagina.locator("#ia-status")).not_to_have_text("Verificando o assistente…", timeout=10000)

    def test_resposta_com_html_no_historico_salvo_continua_texto(self):
        self.segurar()
        self.chip(0).click()
        self.responder(0, "<img src=x onerror=alert(1)> texto")
        expect(self.pagina.locator('.ia-item[data-estado="sucesso"]')).to_have_count(1)
        self.pagina.reload()
        expect(self.pagina.locator(".ia-item .ia-resposta")).to_contain_text("<img src=x")
        self.assertEqual(self.pagina.locator(".ia-item img").count(), 0)


class TestApiPeloMesmoEndereco(unittest.TestCase):
    """A API responde pelo mesmo endereço da interface (proxy do frontend)."""

    def setUp(self):
        self.req = _pw.request.new_context(base_url=BASE_URL)

    def tearDown(self):
        self.req.dispose()

    def test_health(self):
        r = self.req.get("/api/health")
        self.assertEqual(r.status, 200)
        self.assertEqual(r.json()["status"], "ok")

    def test_hello_da_etapa_1(self):
        r = self.req.get("/api/hello")
        self.assertEqual(r.json(), {"message": "Hello, World!"})

    def test_backend_valida_mesmo_sem_o_navegador(self):
        r = self.req.post("/api/analisar", data=json.dumps({"codigo": "  "}),
                          headers={"content-type": "application/json"})
        self.assertEqual(r.status, 400)
        self.assertEqual(r.json()["erro"]["tipo"], "entrada_em_branco")

    def test_json_invalido(self):
        r = self.req.post("/api/analisar", data="isto não é json",
                          headers={"content-type": "application/json"})
        self.assertEqual(r.status, 400)
        self.assertEqual(r.json()["erro"]["tipo"], "json_invalido")


if __name__ == "__main__":
    print(f"Testando {BASE_URL}", file=sys.stderr)
    unittest.main(verbosity=2)
