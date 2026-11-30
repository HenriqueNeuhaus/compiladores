import { test } from "node:test";
import assert from "node:assert/strict";
import {
  CHAVE_HISTORICO,
  LIMITE_HISTORICO,
  LIMITE_PENDENTES,
  lerHistorico,
  salvarHistorico,
  textoHorario,
} from "../../js/assistente-ia.js";

function armazenamentoFalso() {
  const dados = new Map();
  return {
    getItem: (k) => (dados.has(k) ? dados.get(k) : null),
    setItem: (k, v) => dados.set(k, String(v)),
    dados,
  };
}

const registro = (n) => ({ rotulo: "Pergunta", pergunta: `p${n}`, resposta: `r${n}`, modelo: "llama3.2",
  segundos: n, aviso: "pode conter erros", quando: "2026-11-30T22:40:00.000Z" });

test("o limite de perguntas pendentes é 3", () => {
  assert.equal(LIMITE_PENDENTES, 3);
});

test("salvar e ler o histórico preserva a ordem (mais recente primeiro)", () => {
  const a = armazenamentoFalso();
  assert.equal(salvarHistorico(a, [registro(2), registro(1)]), true);
  assert.deepEqual(lerHistorico(a).map((r) => r.pergunta), ["p2", "p1"]);
});

test("o histórico guarda no máximo LIMITE_HISTORICO respostas", () => {
  const a = armazenamentoFalso();
  salvarHistorico(a, Array.from({ length: LIMITE_HISTORICO + 5 }, (_, i) => registro(i)));
  assert.equal(JSON.parse(a.dados.get(CHAVE_HISTORICO)).length, LIMITE_HISTORICO);
  assert.equal(lerHistorico(a).length, LIMITE_HISTORICO);
});

test("histórico ausente, corrompido ou inválido vira lista vazia", () => {
  assert.deepEqual(lerHistorico(armazenamentoFalso()), []);
  assert.deepEqual(lerHistorico(null), []);
  const a = armazenamentoFalso();
  a.setItem(CHAVE_HISTORICO, "{não é json");
  assert.deepEqual(lerHistorico(a), []);
  a.setItem(CHAVE_HISTORICO, JSON.stringify({ x: 1 }));
  assert.deepEqual(lerHistorico(a), []);
  a.setItem(CHAVE_HISTORICO, JSON.stringify([null, 3, { rotulo: 1 }, registro(1)]));
  assert.deepEqual(lerHistorico(a).map((r) => r.pergunta), ["p1"]);
});

test("falha do armazenamento (cota cheia, modo privado) não quebra", () => {
  const quebrado = { getItem() { throw new Error("bloqueado"); }, setItem() { throw new Error("cota"); } };
  assert.deepEqual(lerHistorico(quebrado), []);
  assert.equal(salvarHistorico(quebrado, [registro(1)]), false);
});

test("textoHorario mostra só a hora hoje e a data em outros dias", () => {
  const agora = new Date(2026, 10, 30, 20, 0);
  assert.equal(textoHorario(new Date(2026, 10, 30, 19, 5).toISOString(), agora), "19:05");
  assert.equal(textoHorario(new Date(2026, 10, 28, 9, 30).toISOString(), agora), "28/11 09:30");
  assert.equal(textoHorario("inválido", agora), "");
});
