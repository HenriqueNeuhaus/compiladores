# Resultados e análise da avaliação (Tarefa 5)

> Segue o [protocolo de avaliação](../protocolo-de-avaliacao.md). Os números vêm de [`resultados.md`](resultados.md) (questionário) e [`casos-resultado.md`](casos-resultado.md) (casos de teste), gerados pelos scripts do repositório. Cada seção separa **fatos observados**, **percepções relatadas** e **interpretações fundamentadas**. Voltar ao [README](../../README.md).

## 1. Testes funcionais (QA1)

**Execução.** Em 30/11/2026, no Linux (Python 3.13, Node.js 22, Playwright com Chromium), com os mesmos comandos dos contêineres de teste. A execução no Docker do Windows foi registrada em 18/11/2026 para a versão anterior da suíte (358 testes, todos aprovados).

| Suíte | Comando | Testes | Aprovados | Falhas | Ignorados |
| --- | --- | --- | --- | --- | --- |
| Backend: validação, API, scanner, parser, assistente de IA (Ollama simulado), casos documentados | `python -m unittest discover -s tests -t .` | 212 | 211 | 0 | 1 (semântica, Etapa 5) |
| Frontend (unitários) | `node --test "tests/unit/*.test.js"` | 74 | 74 | 0 | 0 |
| Interface ponta a ponta | `python -m unittest tests.e2e.test_interface` | 77 | 77 | 0 | 0 |
| **Total** | | **363** | **362** | **0** | **1** |

**Casos de teste documentados** (CT-01 a CT-45, entradas válidas e inválidas, `scripts/relatorio_casos.py`):

| Categoria | Casos | Aprovados | Parciais (sem semântica) | Taxa de aprovação |
| --- | --- | --- | --- | --- |
| Programas válidos | 13 | 13 | 0 | 100% |
| Erros léxicos | 8 | 8 | 0 | 100% |
| Erros sintáticos | 12 | 12 | 0 | 100% |
| Erros semânticos previstos | 5 | — | 5 | não aplicável (Etapa 5) |
| Casos de borda | 7 | 7 | 0 | 100% |
| **Total executável** | **40** | **40** | 5 | **100%** |

**Cobertura de linhas do backend** (`scripts/cobertura.py`, rastreamento com a biblioteca padrão):

| Módulo | Linhas executadas / executáveis | Cobertura |
| --- | --- | --- |
| `scanner.py` | 478 / 481 | 99,4% |
| `parser.py` | 723 / 748 | 96,7% |
| `main.py` (API) | 111 / 114 | 97,4% |
| `validacao.py` | 38 / 38 | 100% |
| `ia.py` | 199 / 207 | 96,1% |
| **Total sem `demo_ia.py`** | **1 550 / 1 589** | **97,5%** |

O `demo_ia.py` (72 linhas, 0%) é a demonstração de linha de comando usada só pelo `scripts/testar-ia.*` com o modelo real. Com ele, o total é 93,3%.

**Fatos observados.** Todos os casos executáveis e todos os testes passaram, e a cobertura do backend é alta. Os oráculos `tokenize` e `ast` concordaram com o scanner e o parser em 300 programas aleatórios cada.

**Interpretação.** Para o subconjunto especificado, há evidência forte de que os tokens, as árvores e os erros mostrados ao estudante estão corretos. Isso é pré-requisito para a avaliação didática: as respostas abaixo não estão contaminadas por resultados errados. A cobertura alta não garante ausência de defeitos. As linhas não cobertas são tratamentos de falhas internas improváveis. Nenhum participante relatou resultado errado (E4 sem respostas).

## 2. Participantes e dados (fatos observados)

- **10 respostas** ao questionário, de 25/11 a 27/11/2026: 9 estudantes que cursam Compiladores (Ciência da Computação) e o professor (Inteligência Artificial). Ninguém que já tinha cursado a disciplina respondeu.
- **Dispositivo:** 8 só no computador, 1 só no celular, 1 nos dois. **Python:** 3 com familiaridade básica, 6 intermediária, 1 avançada.
- **Dados ausentes:** 1 resposta em branco (B4, professor); respostas "não usei" concentradas nos itens condicionais (B5 celular: 3; B6 teclado: 2; D6–D7 assistente de IA: 1 cada) e em B4 (1).
- **Padrão de resposta:** 4 dos 10 participantes deram **a mesma nota a todos os 20 itens** (três com 5 em tudo e um com 4 em tudo). Um quinto deu 4 em 17 itens e 3 nos outros 3.
- **Abertas:** só o professor respondeu, uma vez em E2 e uma em E3. E4 (resultado errado) não teve respostas.

## 3. Percepções relatadas (QA2, QA3, QA4)

Escala de 1 (discordo totalmente) a 5 (concordo totalmente); "concordância" = notas 4 ou 5. Tabelas completas, com distribuição de cada item, em [`resultados.md`](resultados.md).

![Distribuição das respostas por item](resultados-likert.png)

*Figura 1 — Distribuição das respostas por item (barras à direita do zero: concordância; à esquerda: discordância; o neutro fica dividido ao meio).*

| Bloco | Respostas | Mediana | Média | Concordância | Alfa de Cronbach (casos completos) |
| --- | --- | --- | --- | --- | --- |
| B — Usabilidade (QA2) | 53 | 4 | 4,38 | 88,7% | 0,91 (8 casos, 4 itens) |
| C — Utilidade para aprender (QA3) | 60 | 5 | 4,48 | 93,3% | 0,90 (10 casos, 6 itens) |
| D — Novidade e diferenciais (QA4) | 78 | 5 | 4,49 | 92,3% | 0,85 (10 casos, 6 itens) |

**Pergunta principal da novidade, D2** ("O passo a passo do parser … ajudou a entender como a árvore é construída"): **mediana 5, média 4,50 (DP 0,71), 9 de 10 concordaram** (6 com nota 5, 3 com nota 4, 1 neutro).

| Parte da novidade | Item | Mediana | Média (DP) | Concordância |
| --- | --- | --- | --- | --- |
| Construção da árvore pelo parser | **D2** | 5 | 4,50 (0,71) | 90% |
| AST e árvore de derivação do mesmo programa | D1 | 5 | 4,50 (0,71) | 90% |
| Nó ligado ao trecho do código | D3 | 4,5 | 4,50 (0,53) | 100% |
| Erro com o esperado e a regra violada | D4 | 5 | 4,70 (0,48) | 100% |
| Separação entre erro léxico e sintático | D5 | 5 | 4,50 (0,71) | 90% |

Outros itens que se destacam:

- **Notas mais altas:** C2, ver `INDENT`/`DEDENT` (média 4,70; 100% de concordância), e D4.
- **Únicas discordâncias (nota 2):** C5 ("usaria para estudar"), C6 ("gostaria de ter usado no início") e D7 (clareza do aviso sobre erros da IA), uma resposta cada, todas do mesmo participante.
- **Nota mais baixa do bloco B:** B5 (celular), com 7 respostas e 2 neutras.

O único comentário aberto, do professor, diz que as cores e a seleção de um nó com o trecho destacado ajudaram a responder a T2 (E2). Ele sugere "uma nova representação de árvore sem ser por níveis de indentação" (E3).

## 4. Fato observado na novidade: a pergunta objetiva E1

![Respostas à E1](resultados-e1.png)

*Figura 2 — "Em `r = 2 + 3 * 4`, qual operação fica mais perto da raiz da AST?" A resposta correta é a adição.*

**Só 3 dos 10 participantes acertaram** (adição). Dois responderam multiplicação, dois "as duas no mesmo nível" e três "não sei". Dos 7 que não acertaram, **6 concordaram com D2** (o passo a passo ajudou a entender como a árvore é construída). Entre os 3 que acertaram estão o professor e dois participantes que deram nota 5 a todos os itens.

## 5. Interpretações fundamentadas

1. **A novidade foi percebida como útil, com consistência.** Todas as partes da novidade (D1–D5) tiveram mediana de 4,5 ou 5 e concordância de 90% ou mais, com alfa de 0,85 no bloco D. É a resposta à QA4 no plano da **percepção**. Recorte: 10 pessoas de uma turma, depois de um uso curto e guiado.

2. **A percepção não foi acompanhada pela leitura correta da árvore.** A diferença entre 90% de concordância em D2 e 30% de acerto em E1 é o resultado mais importante desta avaliação. É exatamente a distância entre percepção relatada e fato observado que o protocolo pretendia expor. Aalvik e Järvi (2019) também encontraram percepção favorável sem efeito significativo no desempenho, e Perháč et al. (2025) registraram que os estudantes valorizavam a ferramenta, mas consideravam o papel e caneta mais eficaz para aprender. Três explicações, não excludentes, são plausíveis e não podem ser separadas com estes dados:
   - **(a) a representação da árvore:** a árvore é exibida como lista recuada, e a profundidade (o que fica "mais perto da raiz") é menos visível que num desenho de nós e arestas. O comentário do professor aponta nessa direção.
   - **(b) a confusão entre ordem de avaliação e posição na árvore:** a multiplicação é calculada primeiro, e por isso fica **mais longe** da raiz. Escolher "multiplicação" é um erro conceitual conhecido, não necessariamente um problema da ferramenta.
   - **(c) exposição e redação:** o uso foi curto, os três "não sei" podem não ter feito a T2, e a expressão "mais perto da raiz" pode ter sido lida de formas diferentes.

3. **Usabilidade.** O bloco B foi bem avaliado (mediana 4, 89% de concordância). O item mais fraco foi o uso no celular (B5), com poucas respostas: só 2 participantes usaram celular, mas 7 responderam o item, o que sugere que parte avaliou o que viu na apresentação.

4. **As notas estão infladas por respostas uniformes.** Sem os 4 participantes que deram a mesma nota a tudo, a média geral cai de 4,46 para 4,24 e a concordância, de 92% para 86%. O alfa do bloco D cai de 0,85 para 0,69, e o do B, de 0,91 para 0,77. As conclusões qualitativas se mantêm, mas os valores absolutos devem ser lidos como teto, não como estimativa.

## 6. Consequências para o software

| Achado | Ação proposta | Situação |
| --- | --- | --- |
| E1 baixo; sugestão do professor (E3) | Acrescentar uma **visualização gráfica da árvore** (nós e arestas), alternável com a lista atual, e indicar o **nível** de cada nó na lista | Proposta para a próxima versão |
| Confusão entre "avaliado primeiro" e "perto da raiz" | Texto explicativo no exemplo de precedência: "a operação feita primeiro fica mais funda na árvore" | Proposta |
| Itens condicionais respondidos por quem não usou | Em uma nova rodada, perguntar antes se usou o recurso e só então mostrar o item (seção condicional do Forms) | Proposta |
| Avaliação baseada só em percepção | Repetir E1 com mais itens objetivos (por exemplo, identificar a regra violada num erro), antes e depois do uso | Proposta (pré/pós simples) |

## 7. Limitações e ameaças à validade

**Validade de construto.**

- O questionário mede **percepção**, não aprendizagem.
- E1 é um único item objetivo, com redação que pode ter sido mal interpretada; não mede compreensão duradoura.
- Os itens do bloco D foram escritos pelo autor da ferramenta e descrevem os recursos de forma positiva ("ajudou a…"), o que favorece concordância.
- O instrumento não foi validado previamente. O alfa de Cronbach alto, com 8 a 10 casos e respostas uniformes, não é prova de confiabilidade.

**Validade interna.**

- Os participantes conhecem o autor, e a avaliação aconteceu na apresentação dele (desejabilidade social).
- 4 de 10 deram a mesma nota a todos os itens (aquiescência ou pressa).
- O uso foi curto e guiado, então a avaliação mistura sistema e apresentação.
- Itens condicionais (celular, IA) foram respondidos por mais pessoas do que as que declararam ter usado o recurso.
- A planilha foi recebida como PDF e transcrita por script a partir das posições das células. A transcrição foi conferida linha a linha (10 respostas × 20 itens, 1 célula em branco), mas é um passo a mais em que poderia haver erro.

**Validade externa.**

- 10 participantes de uma única turma e instituição, amostra de conveniência, só 1 do curso de IA e nenhum que já tenha cursado a disciplina.
- Os resultados não se generalizam para outras turmas nem para uso autônomo, sem o autor por perto.

**Validade de conclusão.**

- Com n = 10, as médias têm grande incerteza (um participante muda uma porcentagem em 10 pontos). Por isso não se fez teste de hipótese, e as comparações entre itens são descritivas.

**Escopo.**

- A análise semântica (Etapa 5 do software) ainda não está implementada, e os 5 casos semânticos foram verificados só até a análise sintática.
- A avaliação das explicações da IA por dois avaliadores (critério C9 da Tarefa 4, método de Leinonen et al., 2023) não foi feita. D6 indica só a percepção de quem usou.
- Não houve pré-teste e pós-teste nem grupo de comparação; nenhuma afirmação sobre ganho de aprendizagem é feita.
- Os testes funcionais desta versão rodaram no Linux; a última execução no Docker do Windows é da versão anterior da suíte.
