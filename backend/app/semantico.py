"""Analisador semântico do subconjunto de Python (Etapa 5).

Estratégia: percorrimento da AST (tree walk) em uma passada, escrito à mão.
O analisador recebe a AST produzida pelo parser da Etapa 4 (o mesmo dicionário
que a API devolve em `sintatico.ast`), visita os nós na ordem em que o Python
os executaria e mantém como estado a tabela de símbolos.

Por que uma passada basta: em Python um nome só passa a existir quando recebe
um valor (a atribuição é a declaração), e o subconjunto não tem `def`, de modo
que não há uso legítimo antes da definição. A exceção é o laço `while`: na
segunda volta, o corpo enxerga as atribuições feitas na primeira. Para isso o
corpo é pré-analisado em silêncio até que o estado na entrada do laço pare de
mudar (ponto fixo) e só então é analisado de verdade, gerando os diagnósticos.

Escopos (regra LEGB do Python, reduzida ao subconjunto):
- `embutido`: funções que já existem sem declaração (print, input, int...);
- `global`: as variáveis do programa.
Blocos de `if`/`while` NÃO criam escopo em Python (ao contrário de C e Java):
uma variável atribuída dentro do bloco continua visível depois dele.

Fluxo de dados: para cada variável o analisador sabe, em cada ponto do
programa, se ela está definida em todos os caminhos ("sim") ou só em alguns
("talvez") e quais tipos ela pode ter (por exemplo {int, str} depois de um if
que atribui um número em um ramo e um texto no outro).

Diagnósticos: erros (o Python certamente lançaria uma exceção se a linha fosse
executada, ou a regra da linguagem é violada) e avisos (o programa é válido,
mas pode falhar em algum caminho ou provavelmente não faz o que o estudante
pretendia). Cada diagnóstico traz a regra violada explicada em linguagem
acessível, a exceção que o Python lançaria e uma sugestão de correção.
"""

from __future__ import annotations

from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Tipos
# ---------------------------------------------------------------------------

INT, FLOAT, STR, BOOL, NONE, FUNCAO, DESCONHECIDO = (
    "int", "float", "str", "bool", "NoneType", "função", "?",
)
NUMERICOS = frozenset({INT, FLOAT, BOOL})
ORDEM_TIPOS = [INT, FLOAT, BOOL, STR, NONE, FUNCAO, DESCONHECIDO]

NOME_TIPO = {
    INT: "int (número inteiro)",
    FLOAT: "float (número real)",
    STR: "str (texto)",
    BOOL: "bool (lógico)",
    NONE: "NoneType (o valor None, \"nenhum valor\")",
    FUNCAO: "função",
    DESCONHECIDO: "desconhecido",
}

LITERAIS = {
    "LITERAL_INTEIRO": INT,
    "LITERAL_REAL": FLOAT,
    "LITERAL_STRING": STR,
    "LITERAL_LOGICO": BOOL,
}

BINARIOS = {"ADICAO", "SUBTRACAO", "MULTIPLICACAO", "DIVISAO", "RESTO"}

LIMITE_DIAGNOSTICOS = 100
LIMITE_PASSOS = 5000
LIMITE_ITERACOES_LACO = 10


def texto_tipo(tipos) -> str:
    """{int, str} -> 'int | str'."""
    tipos = set(tipos)
    if not tipos:
        return DESCONHECIDO
    if tipos == {DESCONHECIDO}:
        return "desconhecido"
    tipos.discard(DESCONHECIDO)
    return " | ".join(t for t in ORDEM_TIPOS if t in tipos)


def categoria(tipo: str) -> str:
    return "número" if tipo in NUMERICOS else tipo


def promover(*tipos: str) -> str:
    """int + float -> float; bool se comporta como int em contas."""
    return FLOAT if FLOAT in tipos else INT


# ---------------------------------------------------------------------------
# Catálogo de regras semânticas
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Regra:
    nivel: str          # "erro" ou "aviso"
    regra: str          # nome da regra em maiúsculas (campo "regra" do contrato)
    titulo: str
    explicacao: str     # a regra da linguagem, em linguagem acessível
    excecao: str | None  # exceção que o Python lançaria ao executar a linha


REGRAS: dict[str, Regra] = {
    # ----- erros -----
    "identificador_nao_definido": Regra(
        "erro", "IDENTIFICADOR_NAO_DEFINIDO", "Nome usado antes de receber valor",
        "Em Python uma variável passa a existir quando recebe um valor com '='. A regra da "
        "linguagem exige que todo nome usado em uma expressão já tenha recebido valor antes "
        "(no escopo global) ou seja uma função embutida.",
        "NameError"),
    "funcao_nao_definida": Regra(
        "erro", "FUNCAO_NAO_DEFINIDA", "Chamada de função que não existe",
        "Só é possível chamar funções que existem. Como o subconjunto não tem 'def', as únicas "
        "funções disponíveis são as embutidas do Python: print, input, int, float, str, bool, "
        "abs, len, round, max e min.",
        "NameError"),
    "nao_e_funcao": Regra(
        "erro", "NAO_E_FUNCAO", "Chamada de algo que não é função",
        "Só funções podem ser chamadas com parênteses. Um nome que guarda um número, um texto "
        "ou um valor lógico não pode ser chamado.",
        "TypeError"),
    "numero_de_argumentos": Regra(
        "erro", "NUMERO_DE_ARGUMENTOS", "Quantidade errada de argumentos",
        "Cada função aceita uma quantidade definida de argumentos. A chamada deve passar ao "
        "menos o mínimo e no máximo o limite de argumentos da função.",
        "TypeError"),
    "tipo_de_argumento": Regra(
        "erro", "TIPO_DE_ARGUMENTO", "Argumento de tipo incompatível",
        "Cada parâmetro de uma função aceita só alguns tipos: len() precisa de um texto, abs() "
        "de um número, e assim por diante. O tipo do argumento deve ser compatível com o "
        "parâmetro.",
        "TypeError"),
    "operandos_incompativeis": Regra(
        "erro", "TIPOS_INCOMPATIVEIS", "Operação entre tipos incompatíveis",
        "Os operandos de um operador aritmético devem ter tipos compatíveis: números entre si; "
        "'+' também junta dois textos; '*' também repete um texto um número inteiro de vezes. "
        "Python não converte texto em número (nem o contrário) automaticamente.",
        "TypeError"),
    "comparacao_incompativel": Regra(
        "erro", "COMPARACAO_INCOMPATIVEL", "Comparação de ordem entre tipos incomparáveis",
        "Os operadores <, <=, > e >= só comparam valores da mesma natureza: números com números "
        "ou textos com textos (ordem alfabética). Não existe 'maior' entre um número e um texto.",
        "TypeError"),
    "operando_unario_invalido": Regra(
        "erro", "OPERANDO_UNARIO_INVALIDO", "Sinal aplicado a um valor que não é número",
        "Os sinais unários + e - só se aplicam a números.",
        "TypeError"),
    # ----- avisos -----
    "possivelmente_nao_definida": Regra(
        "aviso", "VARIAVEL_POSSIVELMENTE_NAO_DEFINIDA", "Variável definida só em alguns caminhos",
        "A variável recebe valor dentro de um bloco (if, elif, else ou while) que pode não ser "
        "executado. Se o programa seguir um caminho que não passa pela atribuição, o nome "
        "ainda não existirá quando for usado. Em Python, blocos não criam escopo: o nome é "
        "visível depois do bloco, mas só existe se o bloco tiver sido executado.",
        "NameError"),
    "tipos_possivelmente_incompativeis": Regra(
        "aviso", "TIPOS_POSSIVELMENTE_INCOMPATIVEIS", "Operação que falha em alguns caminhos",
        "Uma variável pode chegar a este ponto com tipos diferentes, dependendo do caminho "
        "seguido. A operação funciona com alguns desses tipos e falha com outros.",
        "TypeError"),
    "divisao_por_zero": Regra(
        "aviso", "DIVISAO_POR_ZERO", "Divisão por zero",
        "Dividir (ou calcular o resto) por zero não tem resultado definido. A expressão está "
        "bem tipada (é uma conta entre números), por isso é um aviso: o problema está no valor, "
        "e o Python só o descobre quando executa a linha.",
        "ZeroDivisionError"),
    "conversao_invalida": Regra(
        "aviso", "CONVERSAO_INVALIDA", "Texto que não pode ser convertido em número",
        "int() e float() aceitam um texto apenas se ele tiver a forma de um número (por "
        "exemplo \"42\" ou \"3.5\"). O tipo está certo, mas o valor não pode ser convertido.",
        "ValueError"),
    "comparacao_de_tipos_diferentes": Regra(
        "aviso", "COMPARACAO_DE_TIPOS_DIFERENTES", "Igualdade entre tipos diferentes",
        "Comparar com == ou != valores de naturezas diferentes (um número e um texto, por "
        "exemplo) é permitido, mas o resultado é sempre o mesmo: '5' == 5 é False. Em geral "
        "isso indica que faltou converter um dos valores.",
        None),
    "condicao_nao_booleana": Regra(
        "aviso", "CONDICAO_NAO_BOOLEANA", "Condição que não é True/False",
        "A condição de um if ou while deveria ser um valor lógico (bool), como o resultado de "
        "uma comparação. Python aceita outros tipos usando a 'veracidade': 0, 0.0, \"\" e None "
        "valem False; qualquer outro número ou texto vale True.",
        None),
    "condicao_constante": Regra(
        "aviso", "CONDICAO_CONSTANTE", "Condição que nunca muda",
        "A condição não usa nenhuma variável nem chamada de função, então tem sempre o mesmo "
        "valor: o bloco sempre executa ou nunca executa.",
        None),
    "laco_possivelmente_infinito": Regra(
        "aviso", "LACO_POSSIVELMENTE_INFINITO", "Laço que pode não terminar",
        "Para um while terminar, alguma variável da condição precisa mudar dentro do corpo do "
        "laço. Como o subconjunto não tem 'break', se nenhuma delas recebe valor no corpo, a "
        "condição nunca muda e o laço repete para sempre (ou não executa nenhuma vez).",
        None),
    "sombreamento_de_funcao_embutida": Regra(
        "aviso", "SOMBREAMENTO_DE_FUNCAO_EMBUTIDA", "Variável com o nome de uma função embutida",
        "Pela regra de busca de nomes do Python (do escopo mais interno para o mais externo: "
        "global antes do embutido), uma variável global com o nome de uma função embutida "
        "esconde (sombreia) essa função no resto do programa.",
        None),
    "funcao_sem_parenteses": Regra(
        "aviso", "FUNCAO_SEM_PARENTESES", "Função usada sem ser chamada",
        "O nome de uma função sem parênteses é a própria função, não o resultado dela. Para "
        "executá-la é preciso escrever os parênteses: print(x), input().",
        None),
    "mudanca_de_tipo": Regra(
        "aviso", "MUDANCA_DE_TIPO", "Variável muda de tipo",
        "Python permite que a mesma variável guarde valores de tipos diferentes ao longo do "
        "programa (tipagem dinâmica), mas trocar um número por um texto, por exemplo, costuma "
        "causar erros nas operações seguintes. Inteiro para real não é considerado mudança.",
        None),
    "uso_de_valor_none": Regra(
        "aviso", "USO_DE_VALOR_NONE", "Variável recebe None",
        "Algumas funções, como print(), executam uma ação e não devolvem resultado: a chamada "
        "vale None. Guardar esse valor em uma variável quase sempre é um engano.",
        None),
}


# ---------------------------------------------------------------------------
# Funções embutidas (escopo "embutido")
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Embutida:
    nome: str
    assinatura: str
    descricao: str
    minimo: int
    maximo: int | None


EMBUTIDAS = {e.nome: e for e in [
    Embutida("print", "print(*valores) -> None", "mostra valores na tela; não devolve resultado", 0, None),
    Embutida("input", "input(mensagem?) -> str", "lê uma linha digitada; devolve sempre texto", 0, 1),
    Embutida("int", "int(valor?) -> int", "converte um número ou texto numérico em inteiro", 0, 1),
    Embutida("float", "float(valor?) -> float", "converte um número ou texto numérico em real", 0, 1),
    Embutida("str", "str(valor?) -> str", "converte qualquer valor em texto", 0, 1),
    Embutida("bool", "bool(valor?) -> bool", "converte qualquer valor em True ou False", 0, 1),
    Embutida("abs", "abs(numero) -> int | float", "valor absoluto de um número", 1, 1),
    Embutida("len", "len(texto) -> int", "quantidade de caracteres de um texto", 1, 1),
    Embutida("round", "round(numero, casas?) -> int | float", "arredonda um número", 1, 2),
    Embutida("max", "max(a, b, ...) -> int | float | str", "o maior entre os valores", 1, None),
    Embutida("min", "min(a, b, ...) -> int | float | str", "o menor entre os valores", 1, None),
]}


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def distancia(a: str, b: str) -> int:
    """Distância de edição (Levenshtein), usada para sugerir nomes parecidos."""
    anterior = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        atual = [i]
        for j, cb in enumerate(b, 1):
            atual.append(min(anterior[j] + 1, atual[j - 1] + 1, anterior[j - 1] + (ca != cb)))
        anterior = atual
    return anterior[-1]


def parecidos(nome: str, candidatos) -> list[str]:
    """Nomes parecidos (erros de digitação): distância 1 para nomes curtos, 2 para longos."""
    limite = 1 if len(nome) <= 4 else 2
    achados = sorted(
        (distancia(nome.lower(), c.lower()), c) for c in set(candidatos) if c != nome
    )
    return [c for d, c in achados if d <= limite][:3]


def plural(n: int, singular: str, plural_: str) -> str:
    return f"{n} {singular if n == 1 else plural_}"


def lista_texto(itens: list[str], conector: str = "ou") -> str:
    itens = [f"'{i}'" for i in itens]
    if len(itens) <= 1:
        return "".join(itens)
    return ", ".join(itens[:-1]) + f" {conector} " + itens[-1]


@dataclass
class Variavel:
    definido: str          # "sim" (em todos os caminhos) ou "talvez"
    tipos: frozenset


Estado = dict  # nome -> Variavel


def mesclar(a: Estado, b: Estado) -> Estado:
    """Junta os estados de dois caminhos (por exemplo, os ramos de um if)."""
    resultado: Estado = {}
    for nome in a.keys() | b.keys():
        va, vb = a.get(nome), b.get(nome)
        if va and vb:
            definido = "sim" if va.definido == vb.definido == "sim" else "talvez"
            resultado[nome] = Variavel(definido, va.tipos | vb.tipos)
        else:
            v = va or vb
            resultado[nome] = Variavel("talvez", v.tipos)
    return resultado


def copiar(estado: Estado) -> Estado:
    return dict(estado)


def nomes_usados(no: dict) -> set[str]:
    if no["tipo"] == "IDENTIFICADOR":
        return {no["atributos"]["nome"]}
    return set().union(*(nomes_usados(f) for f in no["filhos"])) if no["filhos"] else set()


def tem_chamada(no: dict) -> bool:
    return no["tipo"] == "CHAMADA_FUNCAO" or any(tem_chamada(f) for f in no["filhos"])


def nomes_atribuidos(no: dict) -> set[str]:
    nomes = {no["atributos"]["nome"]} if no["tipo"] == "ATRIBUICAO" else set()
    for f in no["filhos"]:
        nomes |= nomes_atribuidos(f)
    return nomes


def eh_zero(no: dict) -> bool:
    if no["tipo"] in ("LITERAL_INTEIRO", "LITERAL_REAL"):
        return float(no["atributos"]["valor"]) == 0
    if no["tipo"] == "LITERAL_LOGICO":
        return no["atributos"]["valor"] == "False"
    if no["tipo"] == "OPERACAO_UNARIA":
        return eh_zero(no["filhos"][0])
    return False


def valor_string(no: dict) -> str | None:
    """Conteúdo de um literal de texto, sem as aspas (escapes simples)."""
    if no["tipo"] != "LITERAL_STRING":
        return None
    bruto = no["atributos"]["valor"][1:-1]
    return bruto.replace("\\\\", "\\").replace("\\'", "'").replace('\\"', '"')


def converte_para(texto: str, alvo: str) -> bool:
    try:
        (int if alvo == INT else float)(texto)
        return True
    except ValueError:
        return False


# ---------------------------------------------------------------------------
# Regras de tipos dos operadores
# ---------------------------------------------------------------------------

def tipo_binario(operador: str, a: str, b: str) -> str | None:
    """Tipo do resultado de 'a operador b', ou None se o Python lançaria TypeError."""
    if a in NUMERICOS and b in NUMERICOS:
        return FLOAT if operador == "/" else promover(a, b)
    if operador == "+" and a == STR and b == STR:
        return STR
    if operador == "*" and {a, b} <= {STR, INT, BOOL} and STR in (a, b) and (a != b):
        return STR
    if operador == "%" and a == STR:
        return STR  # formatação de texto: "%d pontos" % 10
    return None


def tipo_unario(a: str) -> str | None:
    if a in NUMERICOS:
        return FLOAT if a == FLOAT else INT
    return None


def comparaveis_ordem(a: str, b: str) -> bool:
    return (a in NUMERICOS and b in NUMERICOS) or (a == STR and b == STR)


# ---------------------------------------------------------------------------
# Analisador
# ---------------------------------------------------------------------------

class AnalisadorSemantico:
    def __init__(self, ast: dict):
        self.ast = ast
        self.relatar = True       # False durante a pré-análise silenciosa dos laços
        self.erros: list[dict] = []
        self.avisos: list[dict] = []
        self.passos: list[dict] = []
        self.passos_truncados = False
        self.tipos_nos: dict[int, str] = {}
        self.simbolos: dict[str, dict] = {}     # variáveis do escopo global
        self.embutidas_usadas: dict[str, dict] = {}
        self.ja_relatado: set[tuple] = set()    # evita erros repetidos (em cascata)
        self.ocorrencias: dict[tuple, dict] = {}
        self.estado: Estado = {}
        # Todas as atribuições do programa (para sugerir "a variável só recebe valor
        # na linha N" e nomes parecidos).
        self.atribuicoes_no_programa: dict[str, list[dict]] = {}
        self._coletar_atribuicoes(ast)

    # ------------------------------------------------------------------ util
    def _coletar_atribuicoes(self, no: dict) -> None:
        if no["tipo"] == "ATRIBUICAO":
            self.atribuicoes_no_programa.setdefault(no["atributos"]["nome"], []).append(no["filhos"][0])
        for f in no["filhos"]:
            self._coletar_atribuicoes(f)

    def _snapshot(self) -> list[dict]:
        return [
            {"nome": n, "tipo": texto_tipo(v.tipos), "definido": v.definido}
            for n, v in sorted(self.estado.items(), key=lambda kv: self.simbolos.get(kv[0], {}).get("ordem", 0))
        ]

    def passo(self, tipo: str, no: dict | None, descricao: str, **extras) -> None:
        if not self.relatar:
            return
        if len(self.passos) >= LIMITE_PASSOS:
            self.passos_truncados = True
            return
        registro = {"indice": len(self.passos), "tipo": tipo, "descricao": descricao,
                    "no": no["id"] if no else None}
        if no:
            registro.update({k: no[k] for k in ("linha", "coluna", "linha_final", "coluna_final")})
        registro["simbolos"] = self._snapshot()
        registro.update(extras)
        self.passos.append(registro)

    def anotar(self, no: dict, tipos) -> frozenset:
        tipos = frozenset(tipos)
        if self.relatar:
            self.tipos_nos[no["id"]] = texto_tipo(tipos)
        return tipos

    def diagnostico(self, codigo: str, no: dict, detalhe: str, sugestao: str | None,
                    faixa: tuple[int, int, int, int] | None = None, chave=None) -> None:
        """Registra um erro ou aviso semântico (só na análise definitiva)."""
        if not self.relatar:
            return
        regra = REGRAS[codigo]
        if chave is not None:
            chave = (codigo, chave)
            if chave in self.ja_relatado:
                existente = self.ocorrencias[chave]
                existente.setdefault("outras_ocorrencias", []).append(
                    {"linha": no["linha"], "coluna": no["coluna"], "no_id": no["id"]})
                return
        lista = self.erros if regra.nivel == "erro" else self.avisos
        if len(lista) >= LIMITE_DIAGNOSTICOS:
            return
        linha, coluna, linha_f, coluna_f = faixa or (
            no["linha"], no["coluna"], no["linha_final"], no["coluna_final"])
        rotulo = "Erro semântico" if regra.nivel == "erro" else "Aviso semântico"
        mensagem = f"{rotulo} na linha {linha}, coluna {coluna}: {detalhe}"
        if sugestao:
            mensagem += f" {sugestao}"
        item = {
            "tipo": "ERRO_SEMANTICO" if regra.nivel == "erro" else "AVISO_SEMANTICO",
            "codigo": codigo,
            "regra": regra.regra,
            "titulo": regra.titulo,
            "linha": linha,
            "coluna": coluna,
            "linha_final": linha_f,
            "coluna_final": coluna_f,
            "no_id": no["id"],
            "no_tipo": no["tipo"],
            "detalhe": detalhe,
            "explicacao": regra.explicacao,
            "sugestao": sugestao,
            "excecao_python": regra.excecao,
            "mensagem": mensagem,
        }
        lista.append(item)
        if chave is not None:
            self.ja_relatado.add(chave)
            self.ocorrencias[chave] = item
        indice = len(lista) - 1
        self.passo("erro" if regra.nivel == "erro" else "aviso", no,
                   f"{rotulo} ({regra.regra}): {detalhe}",
                   **({"erro": indice} if regra.nivel == "erro" else {"aviso": indice}))

    # -------------------------------------------------------- tabela de símbolos
    def registrar_atribuicao(self, alvo: dict, tipos: frozenset) -> None:
        if not self.relatar:
            return
        nome = alvo["atributos"]["nome"]
        simbolo = self.simbolos.get(nome)
        registro = {"linha": alvo["linha"], "coluna": alvo["coluna"], "no_id": alvo["id"],
                    "tipo": texto_tipo(tipos)}
        if simbolo is None:
            self.simbolos[nome] = {
                "nome": nome,
                "categoria": "variável",
                "escopo": "global",
                "linha": alvo["linha"],
                "coluna": alvo["coluna"],
                "linha_final": alvo["linha_final"],
                "coluna_final": alvo["coluna_final"],
                "no_id": alvo["id"],
                "inicializado": True,
                "_tipos": set(tipos),
                "atribuicoes": [registro],
                "usos": [],
                "sombreia": f"{nome} (função embutida)" if nome in EMBUTIDAS else None,
                "ordem": len(self.simbolos),
            }
        else:
            simbolo["_tipos"] |= set(tipos)
            simbolo["atribuicoes"].append(registro)

    def registrar_uso(self, no: dict, nome: str, embutida: bool = False) -> None:
        if not self.relatar:
            return
        uso = {"linha": no["linha"], "coluna": no["coluna"], "no_id": no["id"]}
        if embutida:
            e = EMBUTIDAS[nome]
            simbolo = self.embutidas_usadas.setdefault(nome, {
                "nome": nome, "categoria": "função embutida", "escopo": "embutido",
                "tipo": e.assinatura, "linha": None, "coluna": None, "no_id": None,
                "inicializado": True, "descricao": e.descricao, "atribuicoes": [], "usos": [],
                "sombreia": None,
            })
            simbolo["usos"].append(uso)
        elif nome in self.simbolos:
            self.simbolos[nome]["usos"].append(uso)

    # --------------------------------------------------------------- instruções
    def analisar(self) -> dict:
        self.passo("inicio", self.ast,
                   "Começa a análise semântica pela raiz da AST. A tabela de símbolos tem dois "
                   "escopos: 'embutido' (funções do Python, como print) e 'global' (vazio até a "
                   "primeira atribuição).")
        self.bloco(self.ast["filhos"])
        self.passo("fim", self.ast, self.resumo_final())
        return self.resultado()

    def bloco(self, instrucoes: list[dict]) -> None:
        for instrucao in instrucoes:
            self.instrucao(instrucao)

    def instrucao(self, no: dict) -> None:
        tipo = no["tipo"]
        if tipo == "ATRIBUICAO":
            self.atribuicao(no)
        elif tipo == "CHAMADA_FUNCAO":
            self.expressao(no)
        elif tipo == "CONDICIONAL":
            self.condicional(no)
        elif tipo == "REPETICAO":
            self.repeticao(no)
        elif tipo == "BLOCO":
            self.bloco(no["filhos"])

    def atribuicao(self, no: dict) -> None:
        alvo, valor = no["filhos"]
        nome = alvo["atributos"]["nome"]
        self.passo("visitar", no, f"Atribuição a '{nome}' (linha {no['linha']}): primeiro avalia o "
                                  "valor à direita do '=', depois associa o resultado ao nome.")
        tipos = self.expressao(valor)
        self.anotar(alvo, tipos)
        anterior = self.estado.get(nome)

        if nome in EMBUTIDAS and nome not in self.simbolos and anterior is None:
            self.diagnostico(
                "sombreamento_de_funcao_embutida", alvo,
                f"a variável '{nome}' tem o mesmo nome da função embutida {nome}(). A partir "
                f"daqui, '{nome}' é a variável, e a função {nome}() fica escondida.",
                f"Escolha outro nome, por exemplo '{nome}_valor' ou 'meu_{nome}'.",
                chave=nome)
        if tipos == {NONE}:
            self.diagnostico(
                "uso_de_valor_none", valor,
                f"'{nome}' recebe o resultado de uma função que não devolve valor, então "
                f"'{nome}' vale None.",
                "Se a intenção era mostrar e guardar o valor, guarde-o primeiro e depois chame "
                f"print({nome}).")
        if anterior is not None and DESCONHECIDO not in tipos and DESCONHECIDO not in anterior.tipos:
            antes = {categoria(t) for t in anterior.tipos}
            agora = {categoria(t) for t in tipos}
            if not antes & agora:
                self.diagnostico(
                    "mudanca_de_tipo", alvo,
                    f"'{nome}' guardava {texto_tipo(anterior.tipos)} e agora recebe "
                    f"{texto_tipo(tipos)}.",
                    "Se forem informações diferentes, use outro nome de variável; se for a "
                    "mesma informação, converta o valor (int(), float() ou str()).")

        primeira = nome not in self.simbolos
        self.registrar_atribuicao(alvo, tipos)
        self.estado[nome] = Variavel("sim", tipos)
        if primeira:
            descricao = (f"Registra '{nome}' no escopo global com tipo {texto_tipo(tipos)}. Em "
                         "Python, a primeira atribuição é a declaração da variável.")
        else:
            descricao = (f"'{nome}' já está na tabela de símbolos: atualiza o tipo atual para "
                         f"{texto_tipo(tipos)} (Python permite reatribuir).")
        self.passo("definir", alvo, descricao, simbolo=nome)

    def condicao(self, no_cond: dict, construcao: str) -> None:
        tipos = self.expressao(no_cond)
        if DESCONHECIDO in tipos:
            return
        if not (nomes_usados(no_cond) or tem_chamada(no_cond)):
            if construcao == "while":
                detalhe = ("a condição do while não usa variáveis nem funções, então nunca muda: "
                           "o laço repete para sempre ou não executa nenhuma vez.")
            else:
                detalhe = (f"a condição do {construcao} não usa variáveis nem funções, então tem "
                           "sempre o mesmo valor.")
            self.diagnostico("condicao_constante", no_cond, detalhe,
                             "Use na condição uma variável que muda durante o programa.")
        elif tipos != {BOOL}:
            if tipos == {STR}:
                extra = "um texto vale True quando não está vazio."
            elif NONE in tipos:
                extra = "None sempre vale False."
            else:
                extra = "um número vale True quando é diferente de zero."
            self.diagnostico(
                "condicao_nao_booleana", no_cond,
                f"a condição do {construcao} deve ser do tipo bool, mas foi encontrada uma "
                f"expressão do tipo {texto_tipo(tipos)}. Python a aceita usando a veracidade: "
                f"{extra}",
                "Para deixar a intenção clara, escreva uma comparação, por exemplo "
                "'x != 0' ou 'nome != \"\"'.")

    def condicional(self, no: dict) -> None:
        cond, entao, *resto = no["filhos"]
        self.passo("visitar", no, f"if da linha {no['linha']}: verifica a condição e analisa cada "
                                  "ramo a partir do mesmo estado. Blocos não criam escopo em Python.")
        self.condicao(cond, "if")
        inicio = copiar(self.estado)
        finais = []
        self.passo("ramo", entao, "Analisa o bloco 'então' do if.")
        self.bloco(entao["filhos"])
        finais.append(self.estado)
        tem_else = False
        for parte in resto:
            self.estado = copiar(inicio)
            if parte["tipo"] == "SENAO_SE":
                cond_elif, bloco_elif = parte["filhos"]
                self.passo("ramo", parte, f"Analisa o elif da linha {parte['linha']}.")
                self.condicao(cond_elif, "elif")
                self.bloco(bloco_elif["filhos"])
            else:
                tem_else = True
                self.passo("ramo", parte, "Analisa o bloco 'senão' (else).")
                self.bloco(parte["filhos"])
            finais.append(self.estado)
        if not tem_else:
            finais.append(inicio)  # caminho em que nenhuma condição é verdadeira
        estado = finais[0]
        for outro in finais[1:]:
            estado = mesclar(estado, outro)
        self.estado = estado
        talvez = sorted(n for n, v in estado.items() if v.definido == "talvez" and n not in inicio)
        descricao = "Junta os ramos do if: uma variável fica 'definida' só se todos os caminhos a definem."
        if talvez:
            descricao += f" Definidas só em alguns caminhos: {', '.join(talvez)}."
        self.passo("juntar", no, descricao)

    def repeticao(self, no: dict) -> None:
        cond, corpo = no["filhos"]
        self.passo("visitar", no, f"while da linha {no['linha']}: o corpo pode executar zero ou "
                                  "várias vezes; na segunda volta ele enxerga as atribuições da primeira.")
        # 1) Pré-análise silenciosa até o estado na entrada do laço parar de mudar.
        entrada = copiar(self.estado)
        cabeca = entrada
        relatar_antes = self.relatar
        self.relatar = False
        iteracoes = 0
        for iteracoes in range(1, LIMITE_ITERACOES_LACO + 1):
            self.estado = copiar(cabeca)
            self.expressao(cond)
            self.bloco(corpo["filhos"])
            nova = mesclar(entrada, self.estado)
            if nova == cabeca:
                break
            cabeca = nova
        self.relatar = relatar_antes
        self.passo("laco", no, f"Pré-análise do laço: o estado na entrada do while estabilizou "
                               f"depois de {plural(iteracoes, 'volta', 'voltas')} (ponto fixo). "
                               "Agora o corpo é analisado com esse estado.")
        # 2) Análise definitiva, gerando diagnósticos.
        self.estado = copiar(cabeca)
        self.condicao(cond, "while")
        usados = nomes_usados(cond)
        if usados and not tem_chamada(cond) and not (usados & nomes_atribuidos(corpo)):
            self.diagnostico(
                "laco_possivelmente_infinito", cond,
                f"nenhuma variável da condição do while ({lista_texto(sorted(usados), 'e')}) "
                "recebe valor dentro do corpo do laço, então a condição nunca muda.",
                f"Atualize {lista_texto(sorted(usados))} dentro do laço, por exemplo "
                f"'{sorted(usados)[0]} = {sorted(usados)[0]} + 1'.")
        self.passo("ramo", corpo, "Analisa o corpo do while.")
        self.bloco(corpo["filhos"])
        # Ao sair, a condição foi avaliada no estado da entrada do laço (ponto fixo).
        self.estado = cabeca
        self.passo("juntar", no, "Fim do while: como o corpo pode não ter executado, o que foi "
                                 "atribuído só dentro dele passa a 'definido em alguns caminhos'.")

    # --------------------------------------------------------------- expressões
    def expressao(self, no: dict) -> frozenset:
        tipo = no["tipo"]
        if tipo in LITERAIS:
            return self.anotar(no, {LITERAIS[tipo]})
        if tipo == "IDENTIFICADOR":
            return self.identificador(no)
        if tipo == "CHAMADA_FUNCAO":
            return self.chamada(no)
        if tipo == "OPERACAO_UNARIA":
            return self.unaria(no)
        if tipo == "COMPARACAO":
            return self.comparacao(no)
        if tipo in BINARIOS:
            return self.binaria(no)
        return self.anotar(no, {DESCONHECIDO})

    def identificador(self, no: dict) -> frozenset:
        nome = no["atributos"]["nome"]
        variavel = self.estado.get(nome)
        if variavel is not None:
            self.registrar_uso(no, nome)
            if variavel.definido == "talvez":
                todas = self.atribuicoes_no_programa.get(nome, [])
                antes = sorted({a["linha"] for a in todas
                                if (a["linha"], a["coluna"]) < (no["linha"], no["coluna"])})
                if antes:
                    linhas = ", ".join(map(str, antes))
                    detalhe = (f"'{nome}' só recebe valor em alguns caminhos do programa (atribuição "
                               f"na {'linha' if len(antes) == 1 else 'linhas'} {linhas}, dentro de um "
                               f"bloco que pode não ser executado). Se esse bloco não executar, '{nome}' "
                               "não existirá aqui.")
                    sugestao = (f"Dê um valor inicial a '{nome}' antes do bloco (por exemplo, "
                                f"'{nome} = 0') ou atribua um valor em todos os ramos (inclua um else).")
                else:
                    depois = min(a["linha"] for a in todas)
                    detalhe = (f"'{nome}' é usada antes de receber valor no corpo do laço (a atribuição "
                               f"está na linha {depois}, mais adiante). Na primeira volta do while, "
                               f"'{nome}' ainda não existe; só a partir da segunda volta ela tem valor.")
                    sugestao = (f"Dê um valor inicial a '{nome}' antes do while ou mova a atribuição "
                                "para antes deste uso.")
                self.diagnostico("possivelmente_nao_definida", no, detalhe, sugestao,
                                 chave=(nome, "talvez"))
            self.passo("usar", no, f"Procura '{nome}': encontrado no escopo global, tipo "
                                   f"{texto_tipo(variavel.tipos)}"
                                   f"{' (definido só em alguns caminhos)' if variavel.definido == 'talvez' else ''}.",
                       simbolo=nome)
            return self.anotar(no, variavel.tipos)
        if nome in EMBUTIDAS:
            self.registrar_uso(no, nome, embutida=True)
            self.diagnostico(
                "funcao_sem_parenteses", no,
                f"'{nome}' é uma função embutida e foi usada sem parênteses: o valor aqui é a "
                "própria função, não o resultado dela.",
                f"Para chamar a função, escreva {nome}(...).")
            self.passo("usar", no, f"Procura '{nome}': não está no escopo global; encontrado no "
                                   "escopo embutido (é uma função).", simbolo=nome)
            return self.anotar(no, {FUNCAO})
        # Não definido em lugar nenhum.
        depois = [a for a in self.atribuicoes_no_programa.get(nome, [])
                  if (a["linha"], a["coluna"]) > (no["linha"], no["coluna"])]
        candidatos = set(self.estado) | set(EMBUTIDAS)
        sugeridos = parecidos(nome, candidatos)
        if depois:
            sugestao = (f"'{nome}' só recebe valor na linha {depois[0]['linha']}, depois deste uso. "
                        f"Mova a atribuição para antes da linha {no['linha']}.")
        elif sugeridos:
            sugestao = f"Você quis dizer {lista_texto(sugeridos)}? Se não, declare a variável antes de usá-la, por exemplo '{nome} = 0'."
        else:
            sugestao = f"Declare a variável antes de usá-la, atribuindo um valor, por exemplo '{nome} = 0'."
        self.diagnostico(
            "identificador_nao_definido", no,
            f"o identificador '{nome}' foi usado, mas não recebeu valor antes deste ponto "
            "(não está no escopo global nem no escopo embutido).",
            sugestao, chave=nome)
        self.passo("usar", no, f"Procura '{nome}' no escopo global e depois no embutido: não encontrado.",
                   simbolo=nome)
        return self.anotar(no, {DESCONHECIDO})

    def chamada(self, no: dict) -> frozenset:
        nome = no["atributos"]["nome"]
        faixa = (no["linha"], no["coluna"], no["linha"], no["coluna"] + len(nome) - 1)
        argumentos = no["filhos"]
        variavel = self.estado.get(nome)
        # Como no Python, o nome da função é resolvido antes dos argumentos.
        if variavel is not None:
            self.registrar_uso(no, nome)
            if not (FUNCAO in variavel.tipos or DESCONHECIDO in variavel.tipos):
                sombra = (f" A variável '{nome}' (linha {self.simbolos[nome]['linha']}) esconde a "
                          f"função embutida {nome}()." if nome in EMBUTIDAS and nome in self.simbolos else "")
                self.diagnostico(
                    "nao_e_funcao", no,
                    f"'{nome}' guarda um valor do tipo {texto_tipo(variavel.tipos)}, e não uma "
                    f"função, por isso não pode ser chamado com parênteses.{sombra}",
                    f"Renomeie a variável '{nome}' para não esconder a função."
                    if sombra else f"Se queria usar o valor, escreva só '{nome}', sem parênteses.",
                    faixa=faixa)
            for a in argumentos:
                self.expressao(a)
            return self.anotar(no, {DESCONHECIDO})

        embutida = EMBUTIDAS.get(nome)
        if embutida is None:
            sugeridos = parecidos(nome, set(EMBUTIDAS))
            sugestao = (f"Você quis dizer {lista_texto([s + '()' for s in sugeridos])}?" if sugeridos
                        else f"Funções disponíveis: {', '.join(sorted(EMBUTIDAS))}.")
            self.diagnostico(
                "funcao_nao_definida", no,
                f"a função '{nome}' foi chamada, mas não existe: ela não é uma função embutida e o "
                "subconjunto não permite definir funções (def).",
                sugestao, faixa=faixa, chave=nome)
            self.passo("usar", no, f"Procura a função '{nome}': não está no escopo global nem no embutido.")
            for a in argumentos:
                self.expressao(a)
            return self.anotar(no, {DESCONHECIDO})

        tipos_args = [self.expressao(a) for a in argumentos]
        self.registrar_uso(no, nome, embutida=True)
        n = len(argumentos)
        if n < embutida.minimo or (embutida.maximo is not None and n > embutida.maximo):
            if embutida.maximo is None:
                esperado = f"pelo menos {plural(embutida.minimo, 'argumento', 'argumentos')}"
            elif embutida.minimo == embutida.maximo:
                esperado = plural(embutida.minimo, "argumento", "argumentos")
            else:
                esperado = f"de {embutida.minimo} a {plural(embutida.maximo, 'argumento', 'argumentos')}"
            self.diagnostico(
                "numero_de_argumentos", no,
                f"a função {nome}() recebe {esperado}, mas foi chamada com "
                f"{plural(n, 'argumento', 'argumentos')}. Forma correta: {embutida.assinatura}.",
                f"Ajuste a chamada para {esperado}.", faixa=faixa)
            return self.anotar(no, {DESCONHECIDO})
        resultado = self.verificar_embutida(no, embutida, argumentos, tipos_args)
        self.passo("verificar", no, f"Chamada de {nome}() (escopo embutido, {embutida.assinatura}): "
                                    f"{plural(n, 'argumento', 'argumentos')}, resultado do tipo "
                                    f"{texto_tipo(resultado)}.", simbolo=nome)
        return self.anotar(no, resultado)

    def verificar_argumento(self, no_chamada: dict, nome: str, arg: dict, tipos: frozenset,
                            aceitos: frozenset, descricao: str) -> bool:
        concretos = tipos - {DESCONHECIDO}
        if not concretos:
            return True
        ruins = concretos - aceitos
        if not ruins:
            return True
        if ruins == concretos:
            self.diagnostico(
                "tipo_de_argumento", arg,
                f"{nome}() espera {descricao}, mas recebeu um valor do tipo {texto_tipo(tipos)}.",
                self.sugestao_conversao(arg, aceitos))
            return False
        self.diagnostico(
            "tipos_possivelmente_incompativeis", arg,
            f"o argumento de {nome}() pode ser {texto_tipo(tipos)}, dependendo do caminho; "
            f"{nome}() espera {descricao} e falharia com {texto_tipo(ruins)}.",
            "Garanta que a variável tenha o mesmo tipo em todos os caminhos.")
        return True

    @staticmethod
    def sugestao_conversao(arg: dict, aceitos: frozenset) -> str:
        trecho = arg["atributos"].get("nome") or arg["atributos"].get("valor") or "valor"
        if STR in aceitos and not (aceitos & NUMERICOS):
            return f"Converta para texto com str({trecho})."
        if aceitos & NUMERICOS:
            return f"Converta para número com int({trecho}) ou float({trecho})."
        return "Use um valor do tipo esperado."

    def verificar_embutida(self, no: dict, e: Embutida, args: list[dict], tipos: list[frozenset]) -> frozenset:
        nome = e.nome
        conversiveis = frozenset({INT, FLOAT, STR, BOOL})
        if nome == "print":
            return frozenset({NONE})
        if nome == "input":
            return frozenset({STR})
        if nome in ("str", "bool"):
            return frozenset({STR if nome == "str" else BOOL})
        if nome in ("int", "float"):
            alvo = INT if nome == "int" else FLOAT
            if args:
                self.verificar_argumento(no, nome, args[0], tipos[0], conversiveis,
                                         "um número, um texto numérico ou um bool")
                texto = valor_string(args[0])
                if texto is not None and not converte_para(texto.strip(), alvo):
                    self.diagnostico(
                        "conversao_invalida", args[0],
                        f"o texto {args[0]['atributos']['valor']} não tem a forma de um número "
                        f"{'inteiro' if alvo == INT else 'real'}, então {nome}() não consegue convertê-lo.",
                        "Use um texto só com dígitos, como \"42\"" + (" ou \"3.5\"." if alvo == FLOAT else
                                                                     "; para \"3.5\" use float()."))
            return frozenset({alvo})
        if nome == "abs":
            ok = self.verificar_argumento(no, nome, args[0], tipos[0], NUMERICOS, "um número")
            if not ok:
                return frozenset({DESCONHECIDO})
            return frozenset({FLOAT if t == FLOAT else INT for t in tipos[0] & NUMERICOS} or {DESCONHECIDO})
        if nome == "len":
            ok = self.verificar_argumento(no, nome, args[0], tipos[0], frozenset({STR}), "um texto (str)")
            return frozenset({INT} if ok else {DESCONHECIDO})
        if nome == "round":
            ok = self.verificar_argumento(no, nome, args[0], tipos[0], NUMERICOS, "um número")
            if len(args) == 2:
                ok = self.verificar_argumento(no, nome, args[1], tipos[1], frozenset({INT, BOOL}),
                                              "um número inteiro de casas decimais") and ok
            if not ok:
                return frozenset({DESCONHECIDO})
            if len(args) == 1:
                return frozenset({INT})
            return frozenset({FLOAT if t == FLOAT else INT for t in tipos[0] & NUMERICOS} or {DESCONHECIDO})
        if nome in ("max", "min"):
            if len(args) == 1:
                ok = self.verificar_argumento(no, nome, args[0], tipos[0], frozenset({STR}),
                                              "um texto (com um único argumento, ele percorre os caracteres)")
                return frozenset({STR} if ok else {DESCONHECIDO})
            concretos = [t - {DESCONHECIDO} for t in tipos]
            if any(not c for c in concretos):
                return frozenset({DESCONHECIDO})
            todos = set().union(*concretos)
            if todos <= NUMERICOS:
                return frozenset({FLOAT} if FLOAT in todos else {INT})
            if todos == {STR}:
                return frozenset({STR})
            self.diagnostico(
                "tipo_de_argumento", no,
                f"{nome}() precisa comparar os argumentos entre si, mas eles misturam tipos "
                f"({', '.join(texto_tipo(t) for t in tipos)}): números e textos não são comparáveis.",
                "Passe só números ou só textos; converta com int(), float() ou str().")
            return frozenset({DESCONHECIDO})
        return frozenset({DESCONHECIDO})

    def unaria(self, no: dict) -> frozenset:
        operador = no["atributos"]["operador"]
        tipos = self.expressao(no["filhos"][0])
        concretos = tipos - {DESCONHECIDO}
        if not concretos:
            return self.anotar(no, {DESCONHECIDO})
        resultados = {r for t in concretos if (r := tipo_unario(t))}
        ruins = {t for t in concretos if tipo_unario(t) is None}
        if ruins and not resultados:
            self.diagnostico(
                "operando_unario_invalido", no,
                f"o sinal '{operador}' foi aplicado a um valor do tipo {texto_tipo(tipos)}, mas só "
                "se aplica a números.",
                "Converta o valor para número com int() ou float().")
            return self.anotar(no, {DESCONHECIDO})
        if ruins:
            self.diagnostico(
                "tipos_possivelmente_incompativeis", no,
                f"o sinal '{operador}' é aplicado a um valor que pode ser {texto_tipo(tipos)}; "
                f"falharia com {texto_tipo(ruins)}.",
                "Garanta que a variável seja sempre um número.")
        return self.anotar(no, resultados)

    def binaria(self, no: dict) -> frozenset:
        operador = no["atributos"]["operador"]
        esquerda, direita = no["filhos"]
        te = self.expressao(esquerda)
        td = self.expressao(direita)
        ce, cd = te - {DESCONHECIDO}, td - {DESCONHECIDO}
        if not ce or not cd:
            return self.anotar(no, {DESCONHECIDO})   # erro já relatado: evita cascata
        resultados, falhas = set(), []
        for a in sorted(ce):
            for b in sorted(cd):
                r = tipo_binario(operador, a, b)
                if r is None:
                    falhas.append((a, b))
                else:
                    resultados.add(r)
        if falhas and not resultados:
            self.diagnostico(
                "operandos_incompativeis", no,
                f"o operador '{operador}' não pode ser aplicado a {texto_tipo(te)} e "
                f"{texto_tipo(td)}. {self.explicar_operador(operador, te, td)}",
                self.sugerir_operacao(operador, te, td, esquerda, direita))
            return self.anotar(no, {DESCONHECIDO})
        if falhas:
            pares = ", ".join(f"{a} {operador} {b}" for a, b in falhas[:3])
            self.diagnostico(
                "tipos_possivelmente_incompativeis", no,
                f"dependendo do caminho, os operandos de '{operador}' podem ser {texto_tipo(te)} e "
                f"{texto_tipo(td)}; a operação funciona para alguns tipos, mas falha em {pares}.",
                "Garanta que as variáveis tenham o mesmo tipo em todos os caminhos (inicialize-as "
                "antes do if com o tipo certo).")
        if operador in ("/", "%") and eh_zero(direita) and resultados - {STR}:
            self.diagnostico(
                "divisao_por_zero", no,
                f"o divisor de '{operador}' é zero; ao executar esta linha o Python interromperia o "
                "programa.",
                "Verifique o divisor antes de dividir, por exemplo com 'if divisor != 0:'.")
        self.passo("verificar", no, f"Verifica {no['tipo']}: {texto_tipo(te)} {operador} "
                                    f"{texto_tipo(td)} → {texto_tipo(resultados)}.")
        return self.anotar(no, resultados)

    @staticmethod
    def explicar_operador(operador: str, te: frozenset, td: frozenset) -> str:
        tipos = (te | td) - {DESCONHECIDO}
        if NONE in tipos:
            return "Um dos valores é None (por exemplo, o resultado de print()), que não participa de contas."
        if FUNCAO in tipos:
            return "Um dos valores é uma função; faltaram os parênteses da chamada?"
        if operador == "+":
            return "'+' soma números ou junta dois textos, mas não mistura texto e número."
        if operador == "*":
            return "'*' multiplica números ou repete um texto um número inteiro de vezes."
        return f"'{operador}' só funciona entre números."

    @staticmethod
    def sugerir_operacao(operador: str, te: frozenset, td: frozenset, esq: dict, dir_: dict) -> str:
        nome = lambda n: n["atributos"].get("nome") or n["atributos"].get("valor") or "valor"
        if operador == "+" and STR in te | td and (te | td) & NUMERICOS:
            numerico = dir_ if STR in te else esq
            return (f"Para juntar como texto use str({nome(numerico)}); para somar, converta o texto "
                    "com int() ou float().")
        if STR in te | td:
            return "Converta o texto para número com int() ou float() antes da conta."
        return "Use valores numéricos nos dois lados do operador."

    def comparacao(self, no: dict) -> frozenset:
        operador = no["atributos"]["operador"]
        esquerda, direita = no["filhos"]
        te = self.expressao(esquerda)
        td = self.expressao(direita)
        ce, cd = te - {DESCONHECIDO}, td - {DESCONHECIDO}
        if not ce or not cd:
            return self.anotar(no, {BOOL})
        if operador in ("==", "!="):
            if not any(categoria(a) == categoria(b) for a in ce for b in cd):
                sempre = "False" if operador == "==" else "True"
                self.diagnostico(
                    "comparacao_de_tipos_diferentes", no,
                    f"'{operador}' compara {texto_tipo(te)} com {texto_tipo(td)}: valores de tipos "
                    f"diferentes nunca são iguais, então o resultado é sempre {sempre}.",
                    "Converta um dos lados (por exemplo, int(texto) ou str(numero)) para comparar "
                    "valores do mesmo tipo.")
        else:
            falhas = [(a, b) for a in sorted(ce) for b in sorted(cd) if not comparaveis_ordem(a, b)]
            validos = len(ce) * len(cd) - len(falhas)
            if falhas and not validos:
                self.diagnostico(
                    "comparacao_incompativel", no,
                    f"o operador '{operador}' não compara {texto_tipo(te)} com {texto_tipo(td)}. "
                    "Ordem (maior/menor) só existe entre números ou entre textos.",
                    "Converta o texto para número com int() ou float() antes de comparar.")
            elif falhas:
                self.diagnostico(
                    "tipos_possivelmente_incompativeis", no,
                    f"dependendo do caminho, '{operador}' compara {texto_tipo(te)} com "
                    f"{texto_tipo(td)}; falharia em {', '.join(f'{a} {operador} {b}' for a, b in falhas[:3])}.",
                    "Garanta que as variáveis tenham o mesmo tipo em todos os caminhos.")
        self.passo("verificar", no, f"Verifica COMPARACAO: {texto_tipo(te)} {operador} "
                                    f"{texto_tipo(td)} → bool.")
        return self.anotar(no, {BOOL})

    # --------------------------------------------------------------- resultado
    def tabela(self) -> list[dict]:
        tabela = []
        for nome, e in sorted(self.embutidas_usadas.items()):
            tabela.append({**e, "usado": True})
        for s in sorted(self.simbolos.values(), key=lambda s: s["ordem"]):
            tipos = s["_tipos"] - {DESCONHECIDO} or s["_tipos"]
            final = self.estado.get(s["nome"])
            item = {k: v for k, v in s.items() if not k.startswith("_") and k != "ordem"}
            item.update({
                "tipo": texto_tipo(tipos),
                "tipos_possiveis": [t for t in ORDEM_TIPOS if t in tipos],
                "tipo_final": texto_tipo(final.tipos) if final else None,
                "definido_no_fim": final.definido if final else None,
                "usado": bool(s["usos"]),
            })
            tabela.append(item)
        return tabela

    def resumo_final(self) -> str:
        return (f"Fim da análise semântica: {plural(len(self.simbolos), 'variável', 'variáveis')} no "
                f"escopo global, {plural(len(self.erros), 'erro', 'erros')} e "
                f"{plural(len(self.avisos), 'aviso', 'avisos')}.")

    def resultado(self) -> dict:
        tabela = self.tabela()
        return {
            "executado": True,
            "sucesso": not self.erros,
            "mensagem": mensagem_semantica(len(self.erros), len(self.avisos), len(self.simbolos)),
            "tabelaSimbolos": tabela,
            "escopos": [
                {"nome": "embutido", "descricao": "Funções do Python disponíveis sem declaração.",
                 "simbolos": [s["nome"] for s in tabela if s["escopo"] == "embutido"]},
                {"nome": "global", "descricao": "Variáveis criadas por atribuição no programa. "
                                                 "Blocos if/while não criam escopo novo.",
                 "simbolos": [s["nome"] for s in tabela if s["escopo"] == "global"]},
            ],
            "erros": self.erros,
            "avisos": self.avisos,
            "tipos": {str(k): v for k, v in self.tipos_nos.items()},
            "passos": self.passos,
            "passos_truncados": self.passos_truncados,
        }


# ---------------------------------------------------------------------------
# API do módulo
# ---------------------------------------------------------------------------

def mensagem_semantica(erros: int, avisos: int, simbolos: int) -> str:
    base = f"tabela de símbolos com {plural(simbolos, 'variável', 'variáveis')}"
    texto_avisos = f" e {plural(avisos, 'aviso semântico', 'avisos semânticos')}" if avisos else ""
    if erros:
        return (f"Análise semântica concluída com {plural(erros, 'erro semântico', 'erros semânticos')}"
                f"{texto_avisos}; {base}.")
    return f"Análise semântica concluída sem erros{texto_avisos}; {base}."


def catalogo_regras() -> dict:
    return {codigo: {"nivel": r.nivel, "regra": r.regra, "titulo": r.titulo,
                     "explicacao": r.explicacao, "excecao_python": r.excecao}
            for codigo, r in REGRAS.items()}


def analisar_ast(ast: dict) -> dict:
    """Executa a análise semântica sobre uma AST válida (dicionário do parser)."""
    resultado = AnalisadorSemantico(ast).analisar()
    resultado["regras"] = catalogo_regras()
    resultado["embutidas"] = [{"nome": e.nome, "assinatura": e.assinatura, "descricao": e.descricao}
                              for e in EMBUTIDAS.values()]
    return resultado


def nao_executado(motivo: str) -> dict:
    return {
        "executado": False,
        "sucesso": False,
        "mensagem": None,
        "tabelaSimbolos": [],
        "escopos": [],
        "erros": [],
        "avisos": [],
        "tipos": {},
        "passos": [],
        "passos_truncados": False,
        "regras": catalogo_regras(),
        "embutidas": [],
        "motivo": motivo,
    }


def analisar(lexico_sucesso: bool, sintatico: dict) -> dict:
    """Decide se a análise semântica roda (decisão de projeto) e a executa.

    Com erro léxico ou sintático a análise semântica NÃO é executada: a AST não
    existe (o parser devolve ast = null) ou estaria incompleta, e os diagnósticos
    seriam sobre um programa que o estudante não escreveu.
    """
    if not lexico_sucesso:
        return nao_executado(
            "A análise semântica não foi executada porque o código tem erros léxicos. Ela "
            "precisa da AST, que só existe quando as análises léxica e sintática terminam sem erros.")
    if not sintatico.get("sucesso") or sintatico.get("ast") is None:
        n = len(sintatico.get("erros", []))
        return nao_executado(
            f"A análise semântica não foi executada porque o código tem "
            f"{plural(n, 'erro sintático', 'erros sintáticos')}. Sem uma AST completa, ela "
            "apontaria problemas em um programa diferente do que foi escrito. Corrija a sintaxe primeiro.")
    return analisar_ast(sintatico["ast"])
