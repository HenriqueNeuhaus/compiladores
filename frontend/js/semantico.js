// Funções de apresentação da análise semântica, sem acesso ao DOM.
// Transformam o objeto `semantico` devolvido pelo backend (tabela de símbolos,
// erros, avisos e passos) em listas e rótulos prontos para a interface.

/** Rótulos de cada fase: texto + ícone, para não depender só da cor. */
export const FASES_ERRO = {
  lexico: { rotulo: "Erro léxico", icone: "✕", classe: "selo-lexico" },
  sintatico: { rotulo: "Erro sintático", icone: "⌁", classe: "selo-sintatico" },
  semantico: { rotulo: "Erro semântico", icone: "⊘", classe: "selo-semantico" },
  aviso_semantico: { rotulo: "Aviso semântico", icone: "⚠", classe: "selo-aviso-semantico" },
};

export const NOMES_ESCOPO = {
  embutido: "Escopo embutido (funções do Python)",
  global: "Escopo global (variáveis do programa)",
};

/** Todos os diagnósticos (erros primeiro, depois avisos), com o nível e o índice original. */
export function diagnosticos(semantico) {
  if (!semantico || !semantico.executado) return [];
  return [
    ...semantico.erros.map((d, i) => ({ ...d, nivel: "erro", indice: i, referencia: i })),
    ...semantico.avisos.map((d, i) => ({ ...d, nivel: "aviso", indice: i, referencia: semantico.erros.length + i })),
  ];
}

/** Selo (rótulo, ícone e classe) de um diagnóstico semântico. */
export function seloDiagnostico(d) {
  return d.nivel === "aviso" || d.tipo === "AVISO_SEMANTICO" ? FASES_ERRO.aviso_semantico : FASES_ERRO.semantico;
}

/** Frase sobre o que aconteceria ao executar a linha no Python. */
export function textoExcecao(d) {
  if (!d.excecao_python) return "Não impede a execução, mas indica um provável engano.";
  return `Ao executar esta linha, o Python interromperia o programa com ${d.excecao_python}.`;
}

/** Símbolos agrupados por escopo, na ordem embutido → global. */
export function simbolosPorEscopo(semantico) {
  const grupos = [];
  if (!semantico || !semantico.executado) return grupos;
  for (const escopo of ["embutido", "global"]) {
    const simbolos = semantico.tabelaSimbolos.filter((s) => s.escopo === escopo);
    grupos.push({ escopo, titulo: NOMES_ESCOPO[escopo], simbolos });
  }
  return grupos;
}

/** "linha 3, coluna 5" ou "— (já existe no Python)" para funções embutidas. */
export function textoDeclaracao(simbolo) {
  if (simbolo.linha === null || simbolo.linha === undefined) return "— (já existe no Python)";
  return `linha ${simbolo.linha}, coluna ${simbolo.coluna}`;
}

/** Situações que merecem destaque na linha da tabela. */
export function situacoesDoSimbolo(simbolo) {
  const itens = [];
  if (simbolo.categoria === "função embutida") {
    itens.push({ texto: `${simbolo.usos.length} chamada(s)`, classe: "situacao-neutra" });
    return itens;
  }
  if (!simbolo.usado) itens.push({ texto: "nunca usada", classe: "situacao-aviso" });
  if (simbolo.definido_no_fim === "talvez") itens.push({ texto: "definida só em alguns caminhos", classe: "situacao-aviso" });
  if (simbolo.tipos_possiveis && simbolo.tipos_possiveis.length > 1) {
    itens.push({ texto: "muda de tipo", classe: "situacao-aviso" });
  }
  if (simbolo.tipo === "desconhecido") itens.push({ texto: "tipo desconhecido (erro no valor)", classe: "situacao-erro" });
  if (simbolo.sombreia) itens.push({ texto: `sombreia ${simbolo.sombreia}`, classe: "situacao-aviso" });
  if (!itens.length) itens.push({ texto: "ok", classe: "situacao-ok" });
  return itens;
}

/**
 * Trechos do código ligados a um símbolo: declaração, outras atribuições e usos.
 * Cada trecho tem linha, coluna, coluna final e o papel ("declaracao",
 * "atribuicao" ou "uso"), para destacar no código com estilos diferentes.
 */
export function ocorrenciasDoSimbolo(simbolo) {
  const largura = simbolo.nome.length;
  const trecho = (o, papel) => ({ linha: o.linha, coluna: o.coluna, linha_final: o.linha,
    coluna_final: o.coluna + largura - 1, papel, no_id: o.no_id });
  const lista = [];
  simbolo.atribuicoes.forEach((a, i) => lista.push(trecho(a, i === 0 ? "declaracao" : "atribuicao")));
  for (const u of simbolo.usos) lista.push(trecho(u, "uso"));
  return lista.sort((a, b) => a.linha - b.linha || a.coluna - b.coluna);
}

/** Texto curto com a contagem de diagnósticos, para o cabeçalho do painel. */
export function resumoSemantico(semantico) {
  if (!semantico || !semantico.executado) return "não executada";
  const e = semantico.erros.length;
  const a = semantico.avisos.length;
  const partes = [e === 1 ? "1 erro" : `${e} erros`, a === 1 ? "1 aviso" : `${a} avisos`];
  const variaveis = semantico.tabelaSimbolos.filter((s) => s.escopo === "global").length;
  partes.push(variaveis === 1 ? "1 variável" : `${variaveis} variáveis`);
  return partes.join(", ");
}

/** Tipo inferido de um nó da AST (ou null se a análise não anotou o nó). */
export function tipoDoNo(semantico, id) {
  if (!semantico || !semantico.executado || !semantico.tipos) return null;
  const tipo = semantico.tipos[String(id)];
  return tipo === undefined ? null : tipo;
}

/** Estado da área de resultado depois das três análises. */
export function estadoDoResultado(dados) {
  if (!dados.sucesso) return "lexico_erros";
  const sint = dados.sintatico;
  if (!sint || !sint.executado) return "lexico_ok";
  if (!sint.sucesso) return "sintatico_erros";
  const sem = dados.semantico;
  if (!sem || !sem.executado) return "analise_ok";
  if (!sem.sucesso) return "semantico_erros";
  return sem.avisos.length ? "semantico_avisos" : "analise_ok";
}
