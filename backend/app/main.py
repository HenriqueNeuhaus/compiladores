"""API do visualizador educacional de compiladores (subconjunto de Python).

Etapa 5: a API recebe o código-fonte, valida a entrada, executa a análise
léxica (scanner), a sintática (parser, se não houver erro léxico) e a
semântica (se a AST foi construída), devolvendo tokens, AST, tabela de
símbolos, erros léxicos, sintáticos e semânticos e o passo a passo das três
fases. Os campos das Etapas 3 e 4 continuam no mesmo lugar.

Endpoints:
- GET  /api/health   -> verificação de saúde usada pelo Docker Compose;
- GET  /api/hello    -> mensagem da Etapa 1, mantida por compatibilidade;
- POST /api/analisar -> recebe {"codigo": "..."} e devolve o resultado das
                        análises léxica, sintática e semântica em JSON;
- POST /api/ia/explicar -> explicação didática gerada pelo Ollama (opcional).
"""

import json
import logging
import os
import time

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from starlette.concurrency import run_in_threadpool

from . import ia, parser, scanner, semantico
from .validacao import LIMITE_CARACTERES, ErroValidacao, estatisticas, validar_corpo

logger = logging.getLogger("compiladores")
# Logs visíveis (Etapa 5): uma linha por análise no console do backend
# (docker compose logs -f backend), com o resultado de cada fase e o tempo.
# Nunca registra o código do estudante, só contagens. Nível: LOG_NIVEL.
if not logger.handlers:
    _saida = logging.StreamHandler()
    _saida.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    logger.addHandler(_saida)
    if logger.level == logging.NOTSET:  # os testes já definem o nível antes
        logger.setLevel(os.environ.get("LOG_NIVEL", "INFO").upper())
    logger.propagate = False

VERSAO = "0.5.0"

# Limite do corpo bruto da requisição, em bytes. Um caractere UTF-8 ocupa até
# 4 bytes; a folga cobre as aspas e o nome do campo no JSON.
LIMITE_BYTES = LIMITE_CARACTERES * 4 + 1024

def mensagem_lexica(resultado: scanner.ResultadoLexico) -> str:
    """Resumo da análise léxica para a área de resultados."""
    total = len(resultado.tokens)
    if resultado.sucesso:
        return f"Análise léxica concluída sem erros: {total} tokens reconhecidos."
    erros = len(resultado.erros)
    plural = "erro léxico encontrado" if erros == 1 else "erros léxicos encontrados"
    return (f"Análise léxica concluída com {erros} {plural}. "
            f"Os trechos válidos foram reconhecidos como {total} tokens.")


def contar_nos(no: dict | None) -> int:
    if no is None:
        return 0
    return 1 + sum(contar_nos(f) for f in no["filhos"])


def mensagem_geral(lexico: scanner.ResultadoLexico, sintatico: dict,
                   semantica: dict | None = None) -> str:
    """Resumo das três fases para a área de resultados."""
    if not lexico.sucesso:
        return mensagem_lexica(lexico) + " A análise sintática não foi executada."
    total = len(lexico.tokens)
    if sintatico["sucesso"]:
        texto = (f"Análises léxica e sintática concluídas sem erros: {total} tokens "
                 f"reconhecidos e AST com {contar_nos(sintatico['ast'])} nós.")
        if semantica and semantica.get("executado"):
            texto += " " + semantica["mensagem"]
        return texto
    erros = len(sintatico["erros"])
    plural = "erro sintático" if erros == 1 else "erros sintáticos"
    return (f"Análise léxica concluída sem erros ({total} tokens), mas a análise "
            f"sintática encontrou {erros} {plural}.")


MENSAGEM_ERRO_INTERNO = (
    "Ocorreu um erro inesperado ao processar a solicitação. Tente novamente."
)


def resposta_erro(tipo: str, mensagem: str, status: int) -> JSONResponse:
    """Formato único para todas as respostas de erro da API."""
    return JSONResponse(
        {"recebido": False, "erro": {"tipo": tipo, "mensagem": mensagem}},
        status_code=status,
    )


async def health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "versao": VERSAO})


async def hello(request: Request) -> JSONResponse:
    return JSONResponse({"message": "Hello, World!"})


async def analisar(request: Request) -> JSONResponse:
    corpo_bruto = await request.body()
    if len(corpo_bruto) > LIMITE_BYTES:
        erro = ErroValidacao("entrada_muito_grande", 413)
        return resposta_erro(erro.tipo, erro.mensagem, erro.status)

    try:
        corpo = json.loads(corpo_bruto.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        erro = ErroValidacao("json_invalido", 400)
        return resposta_erro(erro.tipo, erro.mensagem, erro.status)

    try:
        codigo = validar_corpo(corpo)
    except ErroValidacao as erro:
        return resposta_erro(erro.tipo, erro.mensagem, erro.status)

    inicio = time.perf_counter()
    lexico, sintatico = parser.analisar(codigo)
    # Etapa 5: só roda com a AST completa (sem erro léxico nem sintático).
    dados_semanticos = semantico.analisar(lexico.sucesso, sintatico)
    dados_lexicos = lexico.como_dict()
    logger.info(
        "analisar: %d linhas | léxico %s (%d tokens, %d erros) | sintático %s | "
        "semântico %s | %.1f ms",
        estatisticas(codigo)["linhas"], "ok" if lexico.sucesso else "ERRO", len(lexico.tokens),
        len(lexico.erros),
        ("não executado" if not sintatico["executado"] else
         "ok" if sintatico["sucesso"] else f"ERRO ({len(sintatico['erros'])} erros)"),
        ("não executado" if not dados_semanticos["executado"] else
         f"{'ok' if dados_semanticos['sucesso'] else 'ERRO'} ({len(dados_semanticos['erros'])} erros, "
         f"{len(dados_semanticos['avisos'])} avisos, {len(dados_semanticos['tabelaSimbolos'])} símbolos)"),
        (time.perf_counter() - inicio) * 1000,
    )
    logger.debug("semântico: regras violadas = %s",
                 [d["regra"] for d in dados_semanticos["erros"] + dados_semanticos["avisos"]])
    return JSONResponse(
        {
            "recebido": True,
            "mensagem": mensagem_geral(lexico, sintatico, dados_semanticos),
            "estatisticas": estatisticas(codigo),
            # Campos da Etapa 3, mantidos no mesmo lugar por compatibilidade.
            **dados_lexicos,
            # Etapa 4: resultado agrupado por fase.
            "lexico": {
                "sucesso": lexico.sucesso,
                "mensagem": mensagem_lexica(lexico),
                "tokens": dados_lexicos["tokens"],
                "erros": dados_lexicos["erros"],
                "avisos": dados_lexicos["avisos"],
            },
            "sintatico": sintatico,
            # Etapa 5: tabela de símbolos, erros e avisos semânticos.
            "semantico": dados_semanticos,
        }
    )


async def ia_status(request: Request) -> JSONResponse:
    """Informa se o assistente de IA (Ollama) está disponível. Nunca falha:
    a interface usa a resposta só para avisar o estudante."""
    return JSONResponse(await run_in_threadpool(ia.status))


async def ia_explicar(request: Request) -> JSONResponse:
    corpo_bruto = await request.body()
    if len(corpo_bruto) > LIMITE_BYTES:
        erro = ErroValidacao("entrada_muito_grande", 413)
        return resposta_erro(erro.tipo, erro.mensagem, erro.status)
    try:
        corpo = json.loads(corpo_bruto.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        erro = ErroValidacao("json_invalido", 400)
        return resposta_erro(erro.tipo, erro.mensagem, erro.status)
    try:
        # A chamada ao modelo é bloqueante e pode demorar: roda fora do laço
        # de eventos para não travar as análises de outros estudantes.
        resultado = await run_in_threadpool(ia.explicar, corpo)
    except ia.ErroIA as erro:
        if erro.status >= 500:
            logger.warning("Assistente de IA: %s", erro.tipo)
        return resposta_erro(erro.tipo, erro.mensagem, erro.status)
    return JSONResponse({"recebido": True, **resultado})


async def erro_http(request: Request, exc: HTTPException) -> JSONResponse:
    """Rotas inexistentes (404) e métodos não permitidos (405) em JSON."""
    tipos = {
        404: ("rota_inexistente", "O recurso solicitado não existe."),
        405: ("metodo_nao_permitido", "Método HTTP não permitido para este recurso."),
    }
    tipo, mensagem = tipos.get(
        exc.status_code, ("erro_http", "A requisição não pôde ser atendida.")
    )
    return resposta_erro(tipo, mensagem, exc.status_code)


async def erro_inesperado(request: Request, exc: Exception) -> JSONResponse:
    """Erro não previsto: registra no log do servidor e devolve mensagem genérica,
    sem expor rastreamento, caminhos internos ou variáveis de ambiente."""
    logger.exception("Erro inesperado em %s %s", request.method, request.url.path)
    return resposta_erro("erro_interno", MENSAGEM_ERRO_INTERNO, 500)


rotas = [
    Route("/api/health", health, methods=["GET"]),
    Route("/api/hello", hello, methods=["GET"]),
    Route("/api/analisar", analisar, methods=["POST"]),
    Route("/api/ia/status", ia_status, methods=["GET"]),
    Route("/api/ia/explicar", ia_explicar, methods=["POST"]),
]

app = Starlette(
    routes=rotas,
    exception_handlers={HTTPException: erro_http, Exception: erro_inesperado},
)
