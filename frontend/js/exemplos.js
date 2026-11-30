// Programas de exemplo do subconjunto de Python tratado pelo projeto.
// Cada exemplo indica as construções que pretende demonstrar (análises
// léxica, sintática e, desde a Etapa 5, semântica).

export const EXEMPLOS = [
  {
    id: "atribuicao",
    titulo: "Atribuição e expressões aritméticas",
    construcoes: "Atribuição, números inteiros e decimais, operadores + - * /, parênteses e print",
    codigo: [
      "# Área e média de duas medidas",
      "largura = 8",
      "altura = 3.5",
      "area = largura * altura",
      "media = (largura + altura) / 2",
      "print(area)",
      "print(media)",
      "",
    ].join("\n"),
  },
  {
    id: "condicional",
    titulo: "Estrutura condicional",
    construcoes: "if, elif e else, operadores relacionais, strings e blocos indentados (INDENT/DEDENT)",
    codigo: [
      "nota = 7.5",
      "if nota >= 7:",
      '    print("Aprovado")',
      "elif nota >= 5:",
      '    print("Recuperação")',
      "else:",
      '    print("Reprovado")',
      "",
    ].join("\n"),
  },
  {
    id: "repeticao",
    titulo: "Repetição com blocos aninhados",
    construcoes: "while, if dentro de while, operador %, comparação == e vários níveis de indentação",
    codigo: [
      "contador = 1",
      "soma = 0",
      "while contador <= 5:",
      "    soma = soma + contador",
      "    if soma % 2 == 0:",
      '        print("Soma par:", soma)',
      "    contador = contador + 1",
      "print(soma)",
      "",
    ].join("\n"),
  },
  {
    id: "precedencia",
    titulo: "Precedência e associatividade",
    construcoes:
      "multiplicação antes da adição, subtração associativa à esquerda, parênteses mudando a ordem e menos unário. Compare as três árvores",
    codigo: [
      "# Compare as árvores sintáticas",
      "r1 = 10 + 5 * 2",
      "r2 = 20 - 5 - 3",
      "r3 = (10 + 5) * 2",
      "r4 = -r1 % 3",
      "",
    ].join("\n"),
  },
  {
    id: "tabela-simbolos",
    titulo: "Tabela de símbolos e escopos",
    construcoes:
      "variáveis de tipos diferentes no escopo global, funções embutidas (len, print) no escopo embutido e uma variável definida nos dois ramos do if: em Python, blocos não criam escopo",
    codigo: [
      "# Tabela de símbolos: escopos embutido e global",
      'nome = "Ana"',
      "nota = 8.5",
      "faltas = 2",
      "if nota >= 7:",
      '    situacao = "aprovada"',
      "else:",
      '    situacao = "em recuperação"',
      "tamanho = len(nome)",
      "print(nome, situacao, tamanho, faltas)",
      "",
    ].join("\n"),
  },
  {
    id: "erros-semanticos",
    titulo: "Erros semânticos (vários)",
    construcoes:
      "sintaxe correta, mas significado errado: comparação de texto com número, variável definida só dentro do if, nome sem atribuição, função inexistente e soma de texto com número. Veja a regra violada e a sugestão de cada erro",
    codigo: [
      "# Programa com erros semânticos (a sintaxe está correta)",
      'idade = input("Sua idade: ")',
      "if idade >= 18:",
      '    situacao = "maior de idade"',
      "print(situacao)",
      "total = contador + 1",
      "media = soma(10, 20) / 2",
      'mensagem = "Idade: " + 5',
      "",
    ].join("\n"),
  },
  {
    id: "avisos-semanticos",
    titulo: "Avisos semânticos (código suspeito)",
    construcoes:
      "programa aceito, mas com problemas prováveis: laço while que nunca termina, divisão por zero e variável que esconde uma função embutida",
    codigo: [
      "# Programa válido, mas com avisos semânticos",
      "i = 0",
      "while i < 3:",
      "    print(i)",
      "metade = 10 / 0",
      "len = 5",
      "",
    ].join("\n"),
  },
  {
    id: "erro-sintatico",
    titulo: "Erro sintático (tokens válidos)",
    construcoes:
      "if sem os dois-pontos no fim da linha. Todos os tokens são válidos, então a análise léxica não acusa erro; o problema será detectado pela análise sintática (Etapa 4)",
    codigo: [
      "x = 10",
      "if x > 5",
      '    print("x é maior que 5")',
      "",
    ].join("\n"),
  },
  {
    id: "erros-sintaticos",
    titulo: "Erros sintáticos (vários)",
    construcoes:
      "operador sem operando, ':' ausente, elif sem condição e atribuição a um literal. O parser se recupera e mostra todos os erros",
    codigo: [
      "# Programa com erros sintáticos",
      "total = 10 +",
      "if total > 5",
      '    print("maior", total)',
      "elif:",
      '    print("menor")',
      "5 = total",
      "",
    ].join("\n"),
  },
  {
    id: "erros-lexicos",
    titulo: "Erros léxicos",
    construcoes:
      "identificador com acento, caractere não reconhecido ($), string sem fechar e operador de Python fora do subconjunto (//). O scanner continua depois de cada erro",
    codigo: [
      "# Programa com erros léxicos",
      "preço = 10",
      "total = preço * 2 $ 1",
      'mensagem = "sem fechar',
      "if total >= 20:",
      "    print(total // 2)",
      "",
    ].join("\n"),
  },
];

/** Devolve o exemplo pelo identificador, ou undefined se não existir. */
export function obterExemplo(id) {
  return EXEMPLOS.find((exemplo) => exemplo.id === id);
}
