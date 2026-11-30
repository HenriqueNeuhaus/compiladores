# Análise semântica (Etapa 5)

Este documento descreve **o que o analisador semântico verifica e o que ele não verifica**, como a tabela de símbolos é organizada, a estratégia de implementação e as decisões de projeto. A implementação está em [`backend/app/semantico.py`](../backend/app/semantico.py); os testes, em [`backend/tests/test_semantico.py`](../backend/tests/test_semantico.py). Voltar ao [README](../README.md).

## 1. O que a análise semântica faz neste projeto

O scanner reconhece as palavras, o parser reconhece as frases e a análise semântica verifica se o programa **faz sentido**. Exemplo:

```python
x = 10
total = x + 5
print(totl)
```

Os tokens são válidos e a gramática aceita as três linhas, mas `totl` nunca recebeu valor. O analisador aponta:

> Erro semântico na linha 3, coluna 7: o identificador 'totl' foi usado, mas não recebeu valor antes deste ponto (não está no escopo global nem no escopo embutido). Você quis dizer 'total'? Se não, declare a variável antes de usá-la, por exemplo 'totl = 0'.

### Particularidades de Python que mudam as regras

O subconjunto é de **Python**, não de C ou Java. Por isso algumas regras do enunciado foram adaptadas, e a adaptação faz parte do conteúdo didático:

| Regra típica (C/Java) | Em Python | Como o projeto trata |
| --- | --- | --- |
| Declaração antes do uso (`int x;`) | Não há declaração: **a primeira atribuição cria a variável** | A primeira atribuição é registrada como a declaração; usar um nome antes dela é erro |
| Redeclaração no mesmo escopo é erro | Reatribuir é permitido, inclusive com outro tipo | Não é erro; trocar de natureza (número ↔ texto) gera o aviso `MUDANCA_DE_TIPO` |
| Tipo da variável é fixo | Tipagem dinâmica: o tipo é o do valor guardado | O analisador **infere** o tipo de cada expressão e acompanha os tipos possíveis de cada variável |
| Blocos `{ }` criam escopo | `if` e `while` **não** criam escopo | Um só escopo de variáveis (global) mais o escopo embutido; o que importa é se o bloco foi executado |
| Condição deve ser booleana | Qualquer valor serve (veracidade) | Condição não booleana é **aviso**, com a explicação de veracidade |
| Chamada de função declarada pelo usuário | O subconjunto não tem `def` | Só as 11 funções embutidas podem ser chamadas; aridade e tipos dos argumentos são verificados |

## 2. Escopo: regras implementadas

Cada diagnóstico tem um nível. **Erro**: a regra da linguagem é violada; ao executar a linha, o Python lançaria a exceção indicada. **Aviso**: o programa é aceito, mas pode falhar em algum caminho ou provavelmente não faz o que o estudante quer. Avisos não impedem `sucesso: true`.

### Erros (8)

| Regra (`regra`) | O que verifica | Exceção no Python | Exemplo |
| --- | --- | --- | --- |
| `IDENTIFICADOR_NAO_DEFINIDO` | Nome usado sem ter recebido valor antes (nem no global nem no embutido) | `NameError` | `print(y)` |
| `FUNCAO_NAO_DEFINIDA` | Chamada de função que não existe | `NameError` | `soma(1, 2)` |
| `NAO_E_FUNCAO` | Chamada de um nome que guarda um valor, não uma função | `TypeError` | `x = 3` e `x(1)` |
| `NUMERO_DE_ARGUMENTOS` | Quantidade de argumentos fora do mínimo/máximo da função | `TypeError` | `abs()`, `len("a", "b")` |
| `TIPO_DE_ARGUMENTO` | Argumento de tipo que o parâmetro não aceita | `TypeError` | `len(5)`, `max(1, "a")` |
| `TIPOS_INCOMPATIVEIS` | Operador aritmético com operandos incompatíveis | `TypeError` | `"a" - 1`, `"Idade: " + 5` |
| `COMPARACAO_INCOMPATIVEL` | `<`, `<=`, `>`, `>=` entre valores incomparáveis | `TypeError` | `input() > 5` |
| `OPERANDO_UNARIO_INVALIDO` | `+`/`-` unário em algo que não é número | `TypeError` | `-"a"` |

### Avisos (11)

| Regra | O que verifica | Exceção possível | Exemplo |
| --- | --- | --- | --- |
| `VARIAVEL_POSSIVELMENTE_NAO_DEFINIDA` | Variável definida só em alguns caminhos (dentro de um `if` sem `else`, de um ramo, ou depois do uso no corpo de um `while`) | `NameError` | `if a > 0:` / `b = 1` / `print(b)` |
| `TIPOS_POSSIVELMENTE_INCOMPATIVEIS` | Operação que funciona com alguns dos tipos possíveis e falha com outros | `TypeError` | `v` é `int` em um ramo e `str` no outro; `v + 1` |
| `DIVISAO_POR_ZERO` | Divisor literal igual a zero (`/` ou `%`) | `ZeroDivisionError` | `10 / 0` |
| `CONVERSAO_INVALIDA` | `int()`/`float()` de um texto literal que não é número | `ValueError` | `int("abc")` |
| `COMPARACAO_DE_TIPOS_DIFERENTES` | `==`/`!=` entre naturezas diferentes: resultado sempre o mesmo | — | `input() == 5` |
| `CONDICAO_NAO_BOOLEANA` | Condição de `if`/`elif`/`while` que não é `bool` | — | `if x:` com `x` inteiro |
| `CONDICAO_CONSTANTE` | Condição sem variáveis nem chamadas: nunca muda | — | `while True:` (laço infinito: o subconjunto não tem `break`) |
| `LACO_POSSIVELMENTE_INFINITO` | Nenhuma variável da condição do `while` recebe valor no corpo | — | `while i < 10:` sem `i = i + 1` |
| `SOMBREAMENTO_DE_FUNCAO_EMBUTIDA` | Variável global com o nome de uma função embutida | — | `len = 5` |
| `FUNCAO_SEM_PARENTESES` | Nome de função usado como valor, sem chamar | — | `x = input` |
| `MUDANCA_DE_TIPO` | Variável troca de natureza (número ↔ texto ↔ None); `int` → `float` não conta | — | `x = 1` e depois `x = "um"` |
| `USO_DE_VALOR_NONE` | Variável recebe o resultado de uma função sem retorno | — | `r = print("oi")` |

Todas as 19 regras têm testes positivos (a regra não dispara em código correto) e negativos (dispara no código que a viola); o teste `test_todas_as_regras_do_catalogo_sao_testadas` falha se alguma regra nova ficar sem caso de violação.

### Tipos e operações

Tipos inferidos: `int`, `float`, `str`, `bool`, `NoneType` (resultado de `print`), `função` e *desconhecido* (o valor veio de uma expressão com erro). Uma variável pode ter vários tipos possíveis, escritos `int | str`.

| Operação | Aceita | Resultado |
| --- | --- | --- |
| `+` | número com número; texto com texto | `float` se algum for `float`, senão `int`; `str` |
| `-`, `/` | número com número | `/` sempre `float` |
| `*` | número com número; texto com `int`/`bool` (repetição) | número; `str` |
| `%` | número com número; texto à esquerda (formatação, não verificada) | número; `str` |
| `<` `<=` `>` `>=` | número com número; texto com texto | `bool` |
| `==` `!=` | qualquer combinação (aviso se as naturezas diferem) | `bool` |
| `+x`, `-x` | número | `int` ou `float` |

`bool` conta como número, como no Python (`True + 1 == 2`).

### Funções embutidas (escopo `embutido`)

`print(*valores) -> None`, `input(mensagem?) -> str`, `int(valor?) -> int`, `float(valor?) -> float`, `str(valor?) -> str`, `bool(valor?) -> bool`, `abs(numero) -> int | float`, `len(texto) -> int`, `round(numero, casas?) -> int | float`, `max(a, b, ...)` e `min(a, b, ...)` (números ou textos, sem misturar; com um só argumento, um texto).

## 3. Escopo: regras não implementadas (e por quê)

| Fora do escopo | Justificativa |
| --- | --- |
| Funções definidas pelo usuário (`def`, `return`, parâmetros, retorno) | O subconjunto não tem `def` (decisão das Etapas 3 e 4). As regras de chamada (existência, aridade e tipos dos argumentos) foram aplicadas às funções embutidas |
| Escopos locais, `global`/`nonlocal`, fechamentos | Sem `def` não há escopo local; só embutido e global |
| Redeclaração como erro | Não existe em Python; substituída pelo aviso de mudança de tipo |
| Valores calculados (propagação de constantes) | Só literais são examinados: `10 / 0` é detectado, `d = 0` e `10 / d` não. Avaliar valores exigiria interpretar o programa |
| Condições avaliadas (ramos impossíveis) | `if 1 > 2:` é tratado como um ramo que pode executar; só se avisa que a condição é constante |
| Formatação com `%` em textos | `"%d" % x` é aceito sem verificar os marcadores |
| Laço com condição que muda por `input()` | Uma condição com chamada de função é considerada capaz de mudar; não há análise de terminação |
| Operadores lógicos, listas, `for`, classes, `import` | Fora do subconjunto desde a Etapa 4: o parser já os recusa com erro sintático |
| Variável nunca usada | Mostrada na tabela ("nunca usada"), mas não gera aviso: o exemplo mais simples do enunciado (`resultado = 10 + 5 * 2`) teria aviso |
| Conversões implícitas complexas, sobrecarga, genéricos | Não existem no subconjunto |

## 4. Estratégia: percorrimento da AST em uma passada

**Entrada:** a AST da Etapa 4, exatamente o dicionário que a API devolve em `sintatico.ast` (o analisador não a modifica: teste `test_entrada_e_a_ast_do_parser_sem_modificacao`). **Saída:** tabela de símbolos, erros, avisos, o tipo de cada nó e os passos.

O analisador (`AnalisadorSemantico`) tem um método por tipo de nó (`atribuicao`, `condicional`, `repeticao`, `identificador`, `chamada`, `binaria`, `comparacao`, `unaria`) e visita a árvore **na ordem em que o Python executaria o programa**: no `x = expressão`, primeiro o valor e depois o nome (por isso `contador = contador + 1` acusa `contador` não definido); numa chamada, primeiro o nome da função e depois os argumentos.

| Por que essa estratégia | Explicação |
| --- | --- |
| Uma passada basta | Em Python o nome só existe depois da atribuição, e sem `def` não há uso legítimo antes da definição. A ordem de visita é a ordem de definição |
| É a mais didática | Cada método aplica as regras de um tipo de nó; o passo a passo mostra a tabela crescendo na mesma ordem em que o estudante lê o programa |
| Reaproveita a AST | Não há nova gramática nem novo parser; o parser e o scanner não foram alterados |
| Sem dependências | Escrito à mão em Python, sem bibliotecas novas; o Docker não mudou |

### Fluxo de dados: "definida" e "talvez"

O estado em cada ponto do programa diz, para cada variável, se ela está **definida em todos os caminhos** (`sim`) ou **só em alguns** (`talvez`), e os tipos possíveis. Nos desvios:

- **if/elif/else:** cada ramo começa do mesmo estado; no fim, os estados são **juntados**: definida só se todos os ramos a definem; tipos = união. Sem `else`, o caminho "nenhuma condição verdadeira" também entra na junção.
- **while:** o corpo pode executar zero ou muitas vezes, e na segunda volta enxerga as atribuições da primeira. O analisador faz uma **pré-análise silenciosa** do corpo até o estado na entrada do laço parar de mudar (**ponto fixo**, no máximo 10 voltas; na prática 2 ou 3) e só então analisa o corpo de verdade, gerando os diagnósticos. Assim `x = 0` antes e `x = x + 0.5` dentro do laço dão a `x` o tipo `int | float`, e uma variável usada no corpo antes da sua atribuição recebe o aviso de que, na primeira volta, ainda não existe.

### Sem erros em cascata

- Um nome não definido recebe o tipo *desconhecido*; operações com *desconhecido* não geram novos erros (`y = z + "a"` gera só o erro de `z`).
- O mesmo nome não definido gera **um** diagnóstico, com a lista `outras_ocorrencias`.
- Uma expressão com erro de tipo também vira *desconhecido*.
- No máximo 100 erros e 100 avisos; passo a passo limitado a 5 000 passos (`passos_truncados`).

## 5. Tabela de símbolos

**Estrutura.** Dois escopos fixos, na ordem da busca de nomes do Python (regra LEGB reduzida): primeiro `global`, depois `embutido`. Internamente, o escopo global é um dicionário `nome → símbolo` (busca em O(1)) e o estado do fluxo de dados é outro dicionário `nome → (definido, tipos)`. Não há pilha de escopos porque blocos não criam escopo em Python; o teste `test_bloco_nao_cria_escopo` documenta isso.

**Sombreamento.** Uma variável global com o nome de uma função embutida (por exemplo `len = 5`) **sombreia** a função: a busca encontra o global primeiro. O símbolo registra `sombreia: "len (função embutida)"`, há um aviso, e chamar `len(...)` depois disso é o erro `NAO_E_FUNCAO`.

**Atributos de cada símbolo** (campo `tabelaSimbolos` da API):

| Atributo | Significado |
| --- | --- |
| `nome`, `categoria` | `variável` ou `função embutida` |
| `escopo` | `global` ou `embutido` |
| `tipo` | Todos os tipos que a variável recebe no programa (`int`, `int \| str`, `desconhecido`); para funções, a assinatura |
| `linha`, `coluna`, `linha_final`, `coluna_final` | Posição da declaração (primeira atribuição); `null` para funções embutidas |
| `no_id` | Id do nó `IDENTIFICADOR` (papel `alvo`) da declaração na AST |
| `inicializado` | Sempre `true`: em Python a variável nasce com valor |
| `atribuicoes`, `usos` | Listas `{linha, coluna, no_id}` (atribuições também com `tipo`) |
| `usado` | Se há pelo menos um uso |
| `tipos_possiveis`, `tipo_final`, `definido_no_fim` | Tipos em lista; tipo e situação (`sim`/`talvez`) no fim do programa |
| `sombreia` | Função embutida escondida pela variável, ou `null` |

Só aparecem na tabela as funções embutidas efetivamente usadas.

**Exemplo** (exemplo "Tabela de símbolos e escopos" da interface):

```python
# Tabela de símbolos: escopos embutido e global
nome = "Ana"
nota = 8.5
faltas = 2
if nota >= 7:
    situacao = "aprovada"
else:
    situacao = "em recuperação"
tamanho = len(nome)
print(nome, situacao, tamanho, faltas)
```

```
Escopo embutido (funções do Python):
  len: função embutida, len(texto) -> int, 1 chamada
  print: função embutida, print(*valores) -> None, 1 chamada
Escopo global (variáveis do programa):
  nome: str, linha 2, coluna 1, inicializado, 2 usos
  nota: float, linha 3, coluna 1, inicializado, 1 uso
  faltas: int, linha 4, coluna 1, inicializado, 1 uso
  situacao: str, linha 6, coluna 5, inicializado (definida nos dois ramos), 1 uso
  tamanho: int, linha 9, coluna 1, inicializado, 1 uso
```

**Formato de apresentação na interface:** uma tabela por escopo (embutido, depois global) com Nome, Categoria, Tipo, Declaração, número de atribuições e de usos e a Situação (`ok`, `nunca usada`, `definida só em alguns caminhos`, `muda de tipo`, `tipo desconhecido`, `sombreia …`). Ao selecionar um nome: o código ao lado destaca a declaração (verde forte), as outras atribuições (verde) e os usos (azul); o painel mostra as posições, cada uma clicável para selecionar o trecho no editor, e os botões **Ver declaração na AST** e **Explicar este símbolo com IA**.

## 6. Decisão sobre erros léxicos e sintáticos

**A análise semântica não é executada quando há erro léxico ou sintático.** Com erro léxico o parser já não roda (Etapa 4); com erro sintático a AST é `null`, porque o parser descarta trechos na recuperação (modo pânico) e uma AST parcial descreveria outro programa. Exemplo: em `total = y +` o parser acusa o operando ausente; analisar semanticamente o que sobrou geraria um erro sobre `y` que não ajuda o estudante.

A resposta traz `semantico.executado: false` e `semantico.motivo`; a interface mostra o motivo no painel da análise semântica, sem esconder os erros léxicos ou sintáticos. Testes: `test_erro_sintatico_nao_executa_a_semantica`, `test_erro_lexico_nao_executa_sintatica_nem_semantica` (API), `test_fim_no_meio_da_construcao_nao_executa`, `test_erro_lexico_nao_executa` (analisador), CT-52 e CT-53 (casos documentados) e `test_erro_sintatico_nao_executa_a_semantica_e_explica` (interface).

## 7. Tratamento e apresentação dos erros semânticos

Formato de cada diagnóstico:

```json
{
  "tipo": "ERRO_SEMANTICO", "codigo": "identificador_nao_definido",
  "regra": "IDENTIFICADOR_NAO_DEFINIDO", "titulo": "Nome usado antes de receber valor",
  "linha": 3, "coluna": 7, "linha_final": 3, "coluna_final": 10,
  "no_id": 10, "no_tipo": "IDENTIFICADOR",
  "detalhe": "o identificador 'totl' foi usado, mas não recebeu valor antes deste ponto (...)",
  "explicacao": "Em Python uma variável passa a existir quando recebe um valor com '='. (...)",
  "sugestao": "Você quis dizer 'total'? Se não, declare a variável antes de usá-la, por exemplo 'totl = 0'.",
  "excecao_python": "NameError",
  "mensagem": "Erro semântico na linha 3, coluna 7: o identificador 'totl' foi usado, (...) Você quis dizer 'total'? (...)"
}
```

Avisos têm o mesmo formato com `tipo: "AVISO_SEMANTICO"`. O campo `regra` segue o contrato do enunciado; `codigo` (minúsculas) segue o padrão dos erros léxicos e sintáticos.

- **Sugestões automáticas:** nomes parecidos por distância de edição (`totl` → `total`, `prnt` → `print`); "a variável só recebe valor na linha N, mova a atribuição"; conversões (`str(idade)`, `int()`); contador do laço (`i = i + 1`); `else` para definir a variável em todos os ramos.
- **Ligação com a AST:** `no_id` e `no_tipo` apontam o nó que originou o diagnóstico (testado: todo diagnóstico se refere a um nó existente com a mesma posição). Na interface, **Ver nó na AST** seleciona esse nó, que mostra o diagnóstico e o tipo calculado.
- **Sem detalhes internos:** nenhuma mensagem tem rastreamento ou caminho de arquivo; uma falha inesperada vira o erro 500 genérico da API.

## 8. Novidade

Comparado aos trabalhos da [revisão de literatura](revisao-literatura.md#7-atualização-da-etapa-5--análise-semântica-e-novidade), dois trabalhos têm tabela de símbolos (Borela et al., 2025; Golemanov e Golemanova, 2020) e um tem análise semântica (Golemanov e Golemanova, 2020), mas nenhum dos dez **informa** os recursos abaixo. A afirmação é de lacuna nos artigos analisados, não de inexistência em outras ferramentas:

1. **Cada diagnóstico semântico diz qual exceção o Python lançaria** (`NameError`, `TypeError`, `ZeroDivisionError`, `ValueError`) e essa previsão é **validada executando os programas no próprio Python**: em 300 programas aleatórios sem desvios, a exceção e a linha previstas são iguais às da execução real; em 300 programas com `if`/`else` e `while`, sempre que o analisador não prevê exceção, a execução não lança nenhuma. É o mesmo princípio de oráculo das Etapas 3 (`tokenize`) e 4 (`ast`).
2. **Explicação da regra violada + sugestão de correção** em cada erro e aviso, com a diferença entre erro (regra da linguagem) e aviso (código aceito, mas suspeito) e a adaptação das regras de C/Java para Python (blocos sem escopo, atribuição como declaração).
3. **Tabela de símbolos navegável ligada ao código e à AST**, com o passo a passo do analisador mostrando a tabela em cada passo (inclusive o ponto fixo dos laços e a junção dos ramos do `if`).

Pergunta do questionário ligada à novidade (Bloco D, [`plano-de-avaliacao.md`](plano-de-avaliacao.md)): **D9. A explicação da regra semântica violada, com a sugestão de correção e a exceção que o Python lançaria, ajudou você a entender o erro.** (1 a 5).

## 9. Testes

| Suíte | O que verifica | Quantidade |
| --- | --- | --- |
| `backend/tests/test_semantico.py` | Positivos e negativos de cada uma das 19 regras; tabela de símbolos e escopos; sombreamento; blocos sem escopo; laços e ponto fixo; aninhamento; borda (sem instruções, só atribuições, só expressões, fim no meio, erro léxico, 400 variáveis, limite de diagnósticos); campos e mensagens; diagnóstico ↔ nó da AST; símbolo ↔ nó ↔ token; passos; **oráculos com execução real** (600 programas) | 109 |
| `backend/tests/test_api.py` (`TestAnaliseSemanticaPelaApi`) | Contrato, erro semântico com tabela parcial, não execução com erro léxico/sintático, avisos e sucesso, campos das Etapas 3 e 4 preservados, entrada vazia, falha interna como 500 genérico, entrada no limite, log visível, versão | 12 |
| `backend/tests/test_casos_de_teste.py` | CT-34 a CT-38 (antes previstos) e CT-46 a CT-53 | 13 casos semânticos |
| `backend/tests/test_ia.py` | Contexto do assistente para erro semântico e símbolo | 3 novos |
| `frontend/tests/unit/semantico.test.js` | Preparação da tabela, diagnósticos, selos, ocorrências, estados | 10 |
| `tests/e2e/test_interface.py` | Tabela para código válido, cartão do erro, aviso, distinção dos três tipos de erro (texto, ícone e cor), não execução, seleção de símbolo, Mostrar no código, Ver nó na AST, tipo do nó, posições tabela ↔ tokens ↔ AST, passo a passo, desatualizado, limpar, entrada grande, HTML como texto, celular, IA | 19 |

Os comandos e resultados estão em [`testes.md`](testes.md#etapa-5--análise-semântica-30112026).

## 10. Limitações conhecidas

- O analisador é **conservador**: um aviso "possivelmente" pode aparecer em um caminho que nunca acontece (por exemplo, quando a condição do `if` é sempre verdadeira por causa dos valores).
- Valores não são calculados: divisão por uma variável que vale zero não é detectada.
- A formatação `"texto" % valor` não é verificada.
- Um `while` cujo corpo muda a variável da condição sem aproximá-la do fim (por exemplo, `i = i - 1` com `while i < 10`) não é detectado como infinito.

## 11. Relação com a Etapa 6

A Etapa 6 (representação semântica e experiência didática) pode partir do que já existe: o campo `tipos` da resposta já anota o tipo de cada nó de expressão da AST (a base de uma **árvore anotada**), cada símbolo guarda os nós de declaração e de uso (relações entre identificadores) e os passos registram a tabela de símbolos em cada momento. Faltam a visualização da árvore anotada como um todo, a ligação gráfica entre usos e declarações e um modo guiado.
