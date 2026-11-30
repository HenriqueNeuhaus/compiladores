import logging

# Os logs visíveis do backend (uma linha por análise) poluiriam a saída dos
# testes; aqui só aparecem avisos e erros.
logging.getLogger("compiladores").setLevel(logging.WARNING)
