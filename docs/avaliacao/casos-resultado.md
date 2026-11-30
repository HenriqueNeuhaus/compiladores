# Resultado dos casos de teste documentados

> Gerado por `scripts/relatorio_casos.py` em 30/11/2026, Python 3.13.18 (Linux). Casos em [`casos-de-teste.md`](../casos-de-teste.md).

**40 de 40 casos executáveis aprovados (100%)**; 5 casos semânticos previstos verificados só na parte léxica e sintática.

| Categoria | Casos | Aprovados | Parciais (Etapa 5) | Taxa de aprovação |
| --- | --- | --- | --- | --- |
| válido | 13 | 13 | 0 | 100% |
| erro léxico | 8 | 8 | 0 | 100% |
| erro sintático | 12 | 12 | 0 | 100% |
| erro semântico (previsto) | 5 | 0 | 5 | — |
| caso de borda | 7 | 7 | 0 | 100% |

| Caso | Categoria | Descrição | Resultado obtido | Situação |
| --- | --- | --- | --- | --- |
| CT-01 | válido | Atribuição de literal inteiro | 5 tokens, sem erro léxico; AST com 4 nós | aprovado |
| CT-02 | válido | Precedência: multiplicação antes da adição | 9 tokens, sem erro léxico; AST com 8 nós | aprovado |
| CT-03 | válido | Associatividade à esquerda da subtração | 9 tokens, sem erro léxico; AST com 8 nós | aprovado |
| CT-04 | válido | Parênteses mudam a ordem | 11 tokens, sem erro léxico; AST com 8 nós | aprovado |
| CT-05 | válido | Menos unário e resto | 8 tokens, sem erro léxico; AST com 7 nós | aprovado |
| CT-06 | válido | Chamada com vários argumentos | 10 tokens, sem erro léxico; AST com 6 nós | aprovado |
| CT-07 | válido | Chamada sem argumentos | 5 tokens, sem erro léxico; AST com 2 nós | aprovado |
| CT-08 | válido | Condicional if/elif/else | 41 tokens, sem erro léxico; AST com 21 nós | aprovado |
| CT-09 | válido | Blocos aninhados em três níveis | 39 tokens, sem erro léxico; AST com 28 nós | aprovado |
| CT-10 | válido | Comparação com string e literal lógico | 11 tokens, sem erro léxico; AST com 9 nós | aprovado |
| CT-11 | válido | Somente comentários | 1 tokens, sem erro léxico; AST com 1 nós | aprovado |
| CT-12 | válido | Última linha sem quebra de linha | 6 tokens, sem erro léxico; AST com 3 nós | aprovado |
| CT-13 | válido | Acentos em string e comentário | 6 tokens, sem erro léxico; AST com 3 nós | aprovado |
| CT-14 | erro léxico | Caractere não reconhecido | 1 erro(s) léxico(s): caractere_nao_reconhecido; parser não executado | aprovado |
| CT-15 | erro léxico | Identificador com acento | 1 erro(s) léxico(s): identificador_com_caractere_nao_ascii; parser não executado | aprovado |
| CT-16 | erro léxico | String não fechada | 1 erro(s) léxico(s): string_nao_fechada; parser não executado | aprovado |
| CT-17 | erro léxico | Operador fora do subconjunto | 1 erro(s) léxico(s): operador_fora_do_subconjunto; parser não executado | aprovado |
| CT-18 | erro léxico | Parêntese não fechado | 1 erro(s) léxico(s): parentese_nao_fechado; parser não executado | aprovado |
| CT-19 | erro léxico | Recuo que não volta a um nível anterior | 1 erro(s) léxico(s): indentacao_inconsistente; parser não executado | aprovado |
| CT-20 | erro léxico | Tabulação misturada com espaços | 1 erro(s) léxico(s): indentacao_com_tabulacao; parser não executado | aprovado |
| CT-21 | erro léxico | Vários erros léxicos (exemplo da interface) | 5 erro(s) léxico(s): caractere_nao_reconhecido, identificador_com_caractere_nao_ascii, operador_fora_do_subconjunto, string_nao_fechada; parser não executado | aprovado |
| CT-22 | erro sintático | Operando ausente | 6 tokens, sem erro léxico; 1 erro(s) sintático(s): operando_ausente | aprovado |
| CT-23 | erro sintático | Dois-pontos ausente no if | 17 tokens, sem erro léxico; 1 erro(s) sintático(s): dois_pontos_ausente | aprovado |
| CT-24 | erro sintático | else sem if | 10 tokens, sem erro léxico; 1 erro(s) sintático(s): else_sem_if | aprovado |
| CT-25 | erro sintático | Atribuição a literal | 5 tokens, sem erro léxico; 1 erro(s) sintático(s): atribuicao_invalida | aprovado |
| CT-26 | erro sintático | Operadores consecutivos | 8 tokens, sem erro léxico; 1 erro(s) sintático(s): operadores_consecutivos | aprovado |
| CT-27 | erro sintático | Argumento ausente após vírgula | 7 tokens, sem erro léxico; 1 erro(s) sintático(s): argumento_ausente | aprovado |
| CT-28 | erro sintático | Comparação encadeada | 9 tokens, sem erro léxico; 1 erro(s) sintático(s): comparacao_encadeada | aprovado |
| CT-29 | erro sintático | Bloco sem recuo | 9 tokens, sem erro léxico; 1 erro(s) sintático(s): bloco_ausente | aprovado |
| CT-30 | erro sintático | Atribuição usada como condição | 13 tokens, sem erro léxico; 1 erro(s) sintático(s): atribuicao_na_condicao | aprovado |
| CT-31 | erro sintático | Construção fora do subconjunto (for) | 14 tokens, sem erro léxico; 1 erro(s) sintático(s): palavra_fora_do_subconjunto | aprovado |
| CT-32 | erro sintático | Fim do código antes do bloco | 7 tokens, sem erro léxico; 1 erro(s) sintático(s): fim_inesperado | aprovado |
| CT-33 | erro sintático | Vários erros com recuperação (exemplo da interface) | 34 tokens, sem erro léxico; 4 erro(s) sintático(s): atribuicao_invalida, condicao_ausente, dois_pontos_ausente, operando_ausente | aprovado |
| CT-34 | erro semântico (previsto) | Variável usada sem atribuição | 6 tokens, sem erro léxico; AST com 3 nós | parcial (sem semântica) |
| CT-35 | erro semântico (previsto) | Chamada de função não definida | 8 tokens, sem erro léxico; AST com 4 nós | parcial (sem semântica) |
| CT-36 | erro semântico (previsto) | Tipos incompatíveis em operação | 7 tokens, sem erro léxico; AST com 6 nós | parcial (sem semântica) |
| CT-37 | erro semântico (previsto) | Variável definida em apenas um ramo | 18 tokens, sem erro léxico; AST com 11 nós | parcial (sem semântica) |
| CT-38 | erro semântico (previsto) | Divisão por zero literal | 7 tokens, sem erro léxico; AST com 6 nós | parcial (sem semântica) |
| CT-39 | caso de borda | Entrada vazia (API) | HTTP 400, entrada_vazia | aprovado |
| CT-40 | caso de borda | Entrada só com espaços e quebras (API) | HTTP 400, entrada_em_branco | aprovado |
| CT-41 | caso de borda | Entrada acima de 20 000 caracteres (API) | HTTP 413, entrada_muito_grande | aprovado |
| CT-42 | caso de borda | Parênteses aninhados dentro do limite | 55 tokens, sem erro léxico; AST com 4 nós | aprovado |
| CT-43 | caso de borda | Aninhamento excessivo (300 parênteses) | 605 tokens, sem erro léxico; 1 erro(s) sintático(s): aninhamento_excessivo | aprovado |
| CT-44 | caso de borda | Mais de 50 erros sintáticos | 276 tokens, sem erro léxico; 50 erro(s) sintático(s): operando_ausente | aprovado |
| CT-45 | caso de borda | Programa longo (1 500 linhas) | 9001 tokens, sem erro léxico; AST com 7501 nós; passos truncados no limite | aprovado |
