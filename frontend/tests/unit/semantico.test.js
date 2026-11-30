import { test } from "node:test";
import assert from "node:assert/strict";
import {
  diagnosticos,
  estadoDoResultado,
  FASES_ERRO,
  ocorrenciasDoSimbolo,
  resumoSemantico,
  seloDiagnostico,
  simbolosPorEscopo,
  situacoesDoSimbolo,
  textoDeclaracao,
  textoExcecao,
  tipoDoNo,
} from "../../js/semantico.js";

// Objeto `semantico` no formato devolvido pelo backend para
// "x = 1\nprint(x + y)\nz = 10 / 0\n" (campos encurtados).
function semanticoExemplo() {
  return {
    executado: true,
    sucesso: false,
    mensagem: "Análise semântica concluída com 1 erro semântico e 1 aviso semântico; tabela de símbolos com 2 variáveis.",
    tabelaSimbolos: [
      { nome: "print", categoria: "função embutida", escopo: "embutido", tipo: "print(*valores) -> None",
        linha: null, coluna: null, no_id: null, atribuicoes: [], usos: [{ linha: 2, coluna: 1, no_id: 3 }],
        descricao: "mostra valores", usado: true, sombreia: null },
      { nome: "x", categoria: "variável", escopo: "global", tipo: "int", tipos_possiveis: ["int"], linha: 1, coluna: 1,
        no_id: 2, atribuicoes: [{ linha: 1, coluna: 1, no_id: 2, tipo: "int" }],
        usos: [{ linha: 2, coluna: 7, no_id: 5 }], usado: true, sombreia: null, definido_no_fim: "sim", tipo_final: "int" },
      { nome: "z", categoria: "variável", escopo: "global", tipo: "float", tipos_possiveis: ["float"], linha: 3, coluna: 1,
        no_id: 8, atribuicoes: [{ linha: 3, coluna: 1, no_id: 8, tipo: "float" }], usos: [], usado: false,
        sombreia: null, definido_no_fim: "sim", tipo_final: "float" },
    ],
    erros: [{ tipo: "ERRO_SEMANTICO", regra: "IDENTIFICADOR_NAO_DEFINIDO", linha: 2, coluna: 11, no_id: 6,
      excecao_python: "NameError", mensagem: "Erro semântico na linha 2, coluna 11: ..." }],
    avisos: [{ tipo: "AVISO_SEMANTICO", regra: "DIVISAO_POR_ZERO", linha: 3, coluna: 5, no_id: 9,
      excecao_python: "ZeroDivisionError", mensagem: "Aviso semântico na linha 3, coluna 5: ..." }],
    tipos: { 2: "int", 4: "?", 9: "float" },
    passos: [],
  };
}

test("diagnosticos junta erros e avisos com nível, índice e referência para a IA", () => {
  const ds = diagnosticos(semanticoExemplo());
  assert.deepEqual(ds.map((d) => [d.nivel, d.indice, d.referencia, d.regra]), [
    ["erro", 0, 0, "IDENTIFICADOR_NAO_DEFINIDO"],
    ["aviso", 0, 1, "DIVISAO_POR_ZERO"],
  ]);
  assert.deepEqual(diagnosticos({ executado: false }), []);
  assert.deepEqual(diagnosticos(undefined), []);
});

test("cada fase tem rótulo, ícone e classe próprios (não só cor)", () => {
  const rotulos = Object.values(FASES_ERRO).map((f) => f.rotulo);
  assert.deepEqual(rotulos, ["Erro léxico", "Erro sintático", "Erro semântico", "Aviso semântico"]);
  assert.equal(new Set(Object.values(FASES_ERRO).map((f) => f.icone)).size, 4);
  const [erro, aviso] = diagnosticos(semanticoExemplo());
  assert.equal(seloDiagnostico(erro).rotulo, "Erro semântico");
  assert.equal(seloDiagnostico(aviso).rotulo, "Aviso semântico");
});

test("textoExcecao explica o que o Python faria", () => {
  assert.match(textoExcecao({ excecao_python: "NameError" }), /NameError/);
  assert.match(textoExcecao({ excecao_python: null }), /Não impede a execução/);
});

test("simbolosPorEscopo agrupa embutido antes de global", () => {
  const grupos = simbolosPorEscopo(semanticoExemplo());
  assert.deepEqual(grupos.map((g) => [g.escopo, g.simbolos.map((s) => s.nome)]), [
    ["embutido", ["print"]],
    ["global", ["x", "z"]],
  ]);
  assert.match(grupos[1].titulo, /Escopo global/);
  assert.deepEqual(simbolosPorEscopo({ executado: false }), []);
});

test("textoDeclaracao distingue variável e função embutida", () => {
  const [print, x] = semanticoExemplo().tabelaSimbolos;
  assert.equal(textoDeclaracao(x), "linha 1, coluna 1");
  assert.match(textoDeclaracao(print), /já existe no Python/);
});

test("situacoesDoSimbolo aponta variável não usada, caminhos, tipos e sombreamento", () => {
  const [print, x, z] = semanticoExemplo().tabelaSimbolos;
  assert.deepEqual(situacoesDoSimbolo(x).map((s) => s.texto), ["ok"]);
  assert.deepEqual(situacoesDoSimbolo(z).map((s) => s.texto), ["nunca usada"]);
  assert.deepEqual(situacoesDoSimbolo(print).map((s) => s.texto), ["1 chamada(s)"]);
  const v = { ...x, definido_no_fim: "talvez", tipos_possiveis: ["int", "str"], sombreia: "len (função embutida)" };
  assert.deepEqual(situacoesDoSimbolo(v).map((s) => s.texto),
    ["definida só em alguns caminhos", "muda de tipo", "sombreia len (função embutida)"]);
  assert.deepEqual(situacoesDoSimbolo({ ...x, tipo: "desconhecido" }).map((s) => s.classe), ["situacao-erro"]);
});

test("ocorrenciasDoSimbolo marca declaração, atribuições e usos com a largura do nome", () => {
  const s = { nome: "total", atribuicoes: [{ linha: 1, coluna: 1, no_id: 1 }, { linha: 3, coluna: 5, no_id: 9 }],
    usos: [{ linha: 2, coluna: 7, no_id: 4 }] };
  assert.deepEqual(ocorrenciasDoSimbolo(s).map((o) => [o.papel, o.linha, o.coluna, o.coluna_final]), [
    ["declaracao", 1, 1, 5],
    ["uso", 2, 7, 11],
    ["atribuicao", 3, 5, 9],
  ]);
});

test("resumoSemantico conta erros, avisos e variáveis", () => {
  assert.equal(resumoSemantico(semanticoExemplo()), "1 erro, 1 aviso, 2 variáveis");
  assert.equal(resumoSemantico({ executado: false }), "não executada");
});

test("tipoDoNo lê o tipo anotado pela análise semântica", () => {
  const sem = semanticoExemplo();
  assert.equal(tipoDoNo(sem, 2), "int");
  assert.equal(tipoDoNo(sem, 99), null);
  assert.equal(tipoDoNo({ executado: false }, 2), null);
});

test("estadoDoResultado distingue as três fases", () => {
  const base = { sucesso: true, sintatico: { executado: true, sucesso: true } };
  assert.equal(estadoDoResultado({ sucesso: false, sintatico: { executado: false } }), "lexico_erros");
  assert.equal(estadoDoResultado({ sucesso: true }), "lexico_ok");
  assert.equal(estadoDoResultado({ sucesso: true, sintatico: { executado: true, sucesso: false } }), "sintatico_erros");
  assert.equal(estadoDoResultado({ ...base, semantico: { executado: true, sucesso: false, avisos: [] } }), "semantico_erros");
  assert.equal(estadoDoResultado({ ...base, semantico: { executado: true, sucesso: true, avisos: [{}] } }), "semantico_avisos");
  assert.equal(estadoDoResultado({ ...base, semantico: { executado: true, sucesso: true, avisos: [] } }), "analise_ok");
  assert.equal(estadoDoResultado(base), "analise_ok"); // backend sem semântica (compatibilidade)
});
