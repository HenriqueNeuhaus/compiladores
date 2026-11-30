# Protocolo de avaliação (Etapa 5 / Tarefa 5)

> Define **o que** é avaliado, **com qual instrumento**, **como** os dados são analisados e **em qual artigo** cada decisão se apoia. Substitui, na parte de método, o [plano da Tarefa 4](plano-de-avaliacao.md), que continua valendo para o roteiro de tarefas e o questionário completo. Resultados: [`avaliacao/`](avaliacao/). Voltar ao [README](../README.md).

## 1. Novidade avaliada e perguntas de avaliação

**Novidade do software.** Mostrar a **AST e a árvore de derivação do mesmo programa, ligadas ao código e ao passo a passo do parser** (cada regra aberta, cada token consumido, cada nó construído), com **erros sintáticos que indicam o que era esperado e a regra violada** e separação explícita entre erro léxico e sintático (Tarefa 4, seção 5).

| Pergunta de avaliação | Tipo de evidência | Instrumento |
| --- | --- | --- |
| **QA1.** O software produz os resultados especificados para entradas válidas e inválidas? | Fato observado | Testes funcionais estruturados (CT-01 a CT-45), testes unitários com oráculos `tokenize`/`ast`, testes de interface; cobertura de linhas |
| **QA2.** Qual é a usabilidade percebida do sistema? | Percepção relatada | Questionário, bloco B (B1–B6) |
| **QA3.** Os recursos ajudam a entender as análises léxica e sintática? | Percepção relatada | Questionário completo, bloco C |
| **QA4 (novidade).** A construção da árvore passo a passo, com AST e derivação ligadas ao código, cumpre o papel de ajudar a entender como o parser transforma o programa em árvore? | Percepção relatada + fato observado | **Pergunta D2** (principal) e D1, D3, D4, D5 (bloco D) + pergunta objetiva E1 |

**Perguntas sobre a novidade** (bloco D do questionário, escala de 1 a 5). A pergunta principal é a D2, porque trata do núcleo da novidade, a construção da árvore pelo parser:

> **D2.** "O passo a passo do parser (entrar em regra, consumir token, construir nó) ajudou a entender como a árvore é construída."

As demais cobrem as outras partes da novidade: **D1** (AST e árvore de derivação do mesmo programa), **D3** (nó ligado ao trecho do código), **D4** (mensagem com o esperado e a regra violada) e **D5** (separação entre erro léxico e sintático).

**E1** ("em `r = 2 + 3 * 4`, qual operação fica mais perto da raiz da AST?") é a única medida objetiva. Verifica se o participante leu a árvore corretamente, não se aprendeu.

## 2. Métodos escolhidos e justificativa

| Método | Usado para | Por que | Base na literatura |
| --- | --- | --- | --- |
| Testes funcionais estruturados com casos documentados, taxa de aprovação e cobertura | QA1 | A correção do compilador é pré-requisito: uma visualização bonita de uma árvore errada ensina errado | Sugerido no enunciado; oráculos como referência independente (Tarefa 4, C1–C2) |
| **Questionário Likert por objetivo educacional**, bloco B (usabilidade) | QA2 | Itens de facilidade, intuitividade, clareza, conclusão das tarefas, celular e teclado, escritos a partir dos requisitos de interação do projeto | Facilidade e intuitividade em Likert de 5 pontos (Ortin et al., 2022) |
| **Likert por objetivo educacional**, blocos C e D | QA3, QA4 | Utilidade didática e novidade exigem itens próprios, ligados aos objetivos do projeto | Itens por objetivo e alfa de Cronbach em Ortin et al. (2022); perguntas sobre utilidade para entender ASTs e parsing em Aalvik e Järvi (2019) |
| **Perguntas dedicadas à novidade** (D1–D5, principal D2) | QA4 | Exigência da etapa e única forma de saber se o diferencial é percebido como útil | Enunciado da Tarefa 5 |
| **Pergunta objetiva** (E1) | QA4 | Complementa a percepção com um fato observado simples | — (decisão do projeto) |
| **Perguntas abertas** categorizadas | QA2–QA4 | Explicam as notas e revelam problemas que as escalas não mostram | Perguntas abertas categorizadas em Perháč et al. (2025) e Aalvik e Järvi (2019) |

**Métodos considerados e não usados.**

- **SUS:** escala padronizada de usabilidade geral (Brooke, 1996, citado por Picolo et al., 2025), com versão brasileira validada (Lourenço; Carmona; Lopes, 2022) e referências de interpretação (Picolo et al., 2025). Não foi aplicada por três motivos. (1) O foco desta avaliação é a utilidade didática da novidade, que o SUS não mede; Picolo et al. (2025), com SUS apenas, chegam a conclusões sobre eficiência que o instrumento não sustenta. (2) Em contexto educacional, o SUS mistura a dificuldade da ferramenta com a do conteúdo: Perháč et al. (2025) relatam que um item foi provavelmente lido como esforço para aprender lógica, e precisaram de perguntas abertas e registros de uso para responder às suas perguntas de pesquisa. (3) O questionário já havia sido aplicado à turma. O bloco B cobre a usabilidade com itens ligados às tarefas do roteiro. O SUS fica indicado para uma próxima rodada, para comparar com outras ferramentas.
- **Pré-teste e pós-teste:** exigiriam turma, tempo e grupo de comparação. Ortin et al. (2022) mostram o custo de um desenho confiável (183 estudantes, grupos aleatórios), e Aalvik e Järvi (2019), sem grupo de controle, não chegaram a resultados significativos. Com uma aula de apresentação e menos de 20 colegas, um pré/pós não teria poder para concluir nada.
- **Think-aloud:** rico, mas exige sessões individuais gravadas. Fica como trabalho futuro.
- **Avaliação heurística:** exige especialistas em IHC, que não estavam disponíveis. Os testes de interface já cobrem teclado, toque e telas estreitas.
- **Avaliação das explicações da IA por dois avaliadores** (Leinonen et al., 2023, critério C9 da Tarefa 4): o assistente é opcional e não faz parte da novidade avaliada. **Não executada nesta etapa** (ver limitações).

## 3. Instrumento

| Instrumento | Conteúdo | Link |
| --- | --- | --- |
| Questionário de avaliação (Google Forms; aplicado de 25 a 27/11/2026) | Consentimento; roteiro de tarefas T1–T5; perfil A1–A4; blocos B (usabilidade, 6 itens), C (utilidade, 6 itens) e D (novidade e diferenciais, 8 itens) com escala de 1 a 5 e "não usei / não se aplica"; E1 objetiva; E2–E4 abertas | https://forms.gle/Rew1G5XDrc7Gd8Dw8 |
| Script que cria o formulário e a planilha | Google Apps Script | [`avaliacao/criar-questionario.gs`](avaliacao/criar-questionario.gs) |

O texto completo das perguntas está no [plano de avaliação](plano-de-avaliacao.md#4-formulário-google-forms).

## 4. Participantes, procedimento e privacidade

- **Participantes:** estudantes da turma de Compiladores (Ciência da Computação e Inteligência Artificial), outros estudantes que já cursaram a disciplina e o professor. Amostra de conveniência, participação voluntária, sem relação com nota. Não houve cálculo de tamanho de amostra: participaram os presentes à apresentação que quiseram responder. Como referência, Tullis e Stetson (2004), citados por Picolo et al. (2025), indicam 12 a 14 participantes para resultados razoavelmente confiáveis em questionários de usabilidade.
- **Exposição ao sistema:** apresentação parcial em aula (25/11/2026), com demonstração e uso no notebook do autor ou no celular, seguindo o roteiro T1–T5. O questionário foi respondido logo depois do uso. Perháč et al. (2025) também aplicam o questionário só depois de os estudantes terem exposição suficiente à ferramenta.
- **Privacidade:** formulários anônimos, sem coleta de e-mail, nome ou matrícula; consentimento obrigatório na abertura; dados relatados apenas de forma agregada; carimbo de data e hora descartado na análise. As planilhas brutas **não** são publicadas no repositório. Como em Picolo et al. (2025), trata-se de pesquisa de opinião com participantes não identificados, situação prevista no art. 1º, parágrafo único, da Resolução CNS nº 510/2016, que dispensa registro no sistema CEP/CONEP.

## 5. Análise dos dados

Executada por [`scripts/analisar_avaliacao.py`](../scripts/analisar_avaliacao.py) sobre as respostas exportadas da planilha. O script também calcula o SUS, se ele for aplicado numa próxima rodada.

| Dado | Métricas | Base |
| --- | --- | --- |
| Testes funcionais | Aprovação por categoria de caso (`scripts/relatorio_casos.py`); total de testes aprovados por suíte; cobertura de linhas do backend (`scripts/cobertura.py`) | Enunciado (métricas de cobertura e aprovação) |
| Itens Likert (B, C, D) | n, mediana, moda, média (DP), % de concordância (4–5), distribuição; "não usei" contado à parte; alfa por bloco com pelo menos 5 casos completos | Ortin et al. (2022) |
| E1 | % de acerto | — |
| Abertas | Categorização por tema (ajudou, dificultou, erro relatado); todo erro relatado e confirmado vira caso de teste | Perháč et al. (2025) |

**Separação na apresentação dos resultados:**

- **Fato observado:** o que foi medido diretamente (testes aprovados, cobertura, acertos em E1, número de respostas).
- **Percepção relatada:** o que os participantes declararam (Likert, comentários).
- **Interpretação fundamentada:** o que se conclui disso, sempre com a referência usada para interpretar (por exemplo, a comparação entre percepção e acerto em E1) e sem generalizar além da amostra.

## 6. Ameaças à validade (resumo)

- **Construto:** percepção de utilidade não é aprendizagem; E1 mede leitura da árvore, não compreensão duradoura.
- **Interna:** participantes conhecem o autor (desejabilidade social); parte das respostas é idêntica em todos os itens (aquiescência); o uso foi curto e guiado pelo autor, então a avaliação mistura sistema e apresentação.
- **Externa:** uma turma, uma instituição, amostra pequena e de conveniência.
- **Conclusão:** com poucos casos, médias e alfa são instáveis. Por isso são relatadas as distribuições completas de cada item, e não se faz teste de hipótese.

A discussão completa, com os resultados, está em [`avaliacao/relatorio.md`](avaliacao/relatorio.md#7-limitações-e-ameaças-à-validade).
