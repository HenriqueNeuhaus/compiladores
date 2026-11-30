// Painel "Assistente de IA": professor virtual e explicações contextuais
// (token, nó da AST, erro sintático, símbolo e erro semântico) geradas pelo
// Llama 3.2 via backend. A IA só explica: tokens, AST, tabela de símbolos e
// erros continuam vindo do scanner, do parser e do analisador semântico.
//
// Histórico de dúvidas: cada pedido vira um item de uma lista (a mais recente
// em cima), e as respostas anteriores continuam visíveis. Até 3 perguntas
// podem estar pendentes ao mesmo tempo; elas formam uma fila e são enviadas
// ao backend uma de cada vez, para que nenhuma estoure o tempo limite do
// Ollama esperando as outras. As respostas concluídas ficam guardadas no
// navegador (localStorage) e reaparecem ao recarregar a página. A IA não
// recebe o histórico: cada pergunta é respondida de forma independente.

export const PERGUNTAS_SUGERIDAS = [
  "Qual a diferença entre scanner e parser?",
  "O que são símbolos terminais e não terminais?",
  "Qual a diferença entre a AST e a árvore de derivação?",
  "Como a precedência dos operadores aparece na árvore?",
  "Como funciona um parser descendente recursivo?",
  "Por que a gramática evita recursão à esquerda?",
  "O que a análise semântica verifica que o parser não verifica?",
  "O que é a tabela de símbolos e para que serve o escopo?",
];

/** Quantas perguntas podem estar pendentes (na fila ou sendo geradas) ao mesmo tempo. */
export const LIMITE_PENDENTES = 3;
/** Quantas respostas concluídas ficam guardadas no navegador. */
export const LIMITE_HISTORICO = 20;
export const CHAVE_HISTORICO = "compiladores-ia-historico-v1";

/** Lê o histórico salvo; devolve [] se não houver, se estiver corrompido ou se o armazenamento falhar. */
export function lerHistorico(armazenamento) {
  try {
    const dados = JSON.parse(armazenamento?.getItem(CHAVE_HISTORICO) ?? "[]");
    return Array.isArray(dados) ? dados.filter((i) => i && typeof i.rotulo === "string").slice(0, LIMITE_HISTORICO) : [];
  } catch {
    return [];
  }
}

/** Salva o histórico (mais recente primeiro, no máximo LIMITE_HISTORICO itens). Falhas são ignoradas. */
export function salvarHistorico(armazenamento, itens) {
  try {
    armazenamento?.setItem(CHAVE_HISTORICO, JSON.stringify(itens.slice(0, LIMITE_HISTORICO)));
    return true;
  } catch {
    return false;
  }
}

/** "19:40" para hoje, "28/11 19:40" para outros dias. */
export function textoHorario(iso, agora = new Date()) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const dois = (n) => String(n).padStart(2, "0");
  const hora = `${dois(d.getHours())}:${dois(d.getMinutes())}`;
  const mesmoDia = d.toDateString() === agora.toDateString();
  return mesmoDia ? hora : `${dois(d.getDate())}/${dois(d.getMonth() + 1)} ${hora}`;
}

export function iniciarAssistente(raiz, { explicar, consultarStatus, armazenamento = null }) {
  const doc = raiz.ownerDocument;
  const $ = (s) => raiz.querySelector(s);
  const el = {
    painel: $("#assistente-ia"),
    status: $("#ia-status"),
    sugestoes: $("#ia-sugestoes"),
    formulario: $("#ia-formulario"),
    pergunta: $("#ia-pergunta"),
    perguntar: $("#ia-perguntar"),
    cancelar: $("#ia-cancelar"),
    saida: $("#ia-saida"),
    fila: $("#ia-fila"),
    topo: $("#ia-historico-topo"),
    total: $("#ia-total"),
    limpar: $("#ia-limpar-historico"),
    historico: $("#ia-historico"),
  };
  const criar = (tag, props = {}, ...filhos) => {
    const e = doc.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (k === "dataset") Object.assign(e.dataset, v);
      else if (k in e) e[k] = v;
      else e.setAttribute(k, v);
    }
    e.append(...filhos.filter((f) => f !== null && f !== undefined));
    return e;
  };

  let codigoAnalisado = "";
  let proximoId = 1;
  const pendentes = [];          // itens na fila ou sendo gerados, em ordem de chegada
  let salvos = lerHistorico(armazenamento);

  for (const texto of PERGUNTAS_SUGERIDAS) {
    el.sugestoes.append(
      criar("li", {}, criar("button", {
        type: "button",
        className: "chip-pergunta",
        textContent: texto,
        onclick: () => pedir({ tipo: "pergunta", pergunta: texto }, "Pergunta"),
      })),
    );
  }

  el.formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    const texto = el.pergunta.value.trim();
    if (!texto) {
      el.pergunta.focus();
      return;
    }
    if (pedir({ tipo: "pergunta", pergunta: texto }, "Pergunta") !== null) el.pergunta.value = "";
  });
  el.cancelar.addEventListener("click", () => {
    for (const item of [...pendentes]) cancelar(item);
  });
  el.limpar.addEventListener("click", () => {
    salvos = [];
    salvarHistorico(armazenamento, salvos);
    for (const li of [...el.historico.children]) if (!li.dataset.pendente) li.remove();
    atualizarContadores();
  });

  function definirStatus(info) {
    el.status.dataset.disponivel = String(Boolean(info.disponivel));
    el.status.textContent = info.disponivel
      ? `Disponível (modelo ${info.modelo})`
      : `Indisponível. ${info.mensagem ?? ""}`.trim();
  }

  async function atualizarStatus() {
    el.status.dataset.disponivel = "verificando";
    el.status.textContent = "Verificando o assistente…";
    definirStatus(await consultarStatus());
  }

  // ---------------------------------------------------------------- interface
  function atualizarContadores() {
    const n = pendentes.length;
    const cheio = n >= LIMITE_PENDENTES;
    el.perguntar.disabled = cheio;
    for (const b of raiz.querySelectorAll(".botao-ia, .chip-pergunta")) b.disabled = cheio;
    el.cancelar.hidden = n === 0;
    el.cancelar.textContent = n > 1 ? "Cancelar todas" : "Cancelar";
    el.saida.setAttribute("aria-busy", String(n > 0));
    el.fila.hidden = n === 0;
    el.fila.textContent = cheio
      ? `${n} de ${LIMITE_PENDENTES} perguntas pendentes: aguarde uma resposta para fazer outra.`
      : `${n} de ${LIMITE_PENDENTES} perguntas pendentes. Você pode fazer mais ${LIMITE_PENDENTES - n}; elas são respondidas uma de cada vez, na ordem.`;
    const total = el.historico.children.length;
    el.topo.hidden = total === 0;
    el.total.textContent = String(total);
    el.limpar.hidden = salvos.length === 0 && total === pendentes.length;
    pendentes.forEach((item, i) => {
      if (item.estado === "fila") {
        item.situacao.replaceChildren(`Na fila (posição ${i + 1}): será respondida depois da pergunta anterior.`);
      }
    });
  }

  function cabecalho(rotulo, pergunta, quando, salvo) {
    return [
      criar("p", { className: "ia-alvo" }, criar("strong", { textContent: `${rotulo}: ` }), pergunta),
      criar("p", { className: "ia-meta", textContent: `${salvo ? "Do histórico salvo · " : ""}${textoHorario(quando)}` }),
    ];
  }

  function corpoResposta(d) {
    return [
      criar("p", { className: "selo-ia", textContent: `Gerado por IA (${d.modelo}) em ${d.segundos} s` }),
      criar("div", { className: "ia-resposta" },
        ...String(d.resposta).split(/\n{2,}/).map((paragrafo) =>
          // O modelo às vezes usa **negrito** em Markdown: os asteriscos são removidos
          // e o texto é inserido como texto puro (nunca como HTML).
          criar("p", { textContent: paragrafo.replace(/\*\*(.+?)\*\*/g, "$1").trim() }))),
      criar("p", { className: "ia-aviso", textContent: d.aviso }),
      d.contexto ? criar("details", { className: "ia-contexto" },
        criar("summary", { textContent: "Ver os dados do compilador enviados ao modelo" }),
        criar("pre", { textContent: JSON.stringify(d.contexto, null, 2) })) : null,
    ];
  }

  function itemSalvo(registro) {
    return criar("li", { className: "ia-item", dataset: { estado: "salvo" } },
      ...cabecalho(registro.rotulo, registro.pergunta, registro.quando, true),
      ...corpoResposta(registro));
  }

  for (const registro of salvos) el.historico.append(itemSalvo(registro));
  atualizarContadores();

  // ------------------------------------------------------------------- fila
  function cancelar(item) {
    if (item.estado === "gerando") {
      item.controle.abort();     // o resultado "cancelado" chega pelo fluxo normal
      return;
    }
    const i = pendentes.indexOf(item);
    if (i >= 0) pendentes.splice(i, 1);
    concluir(item, { tipo: "erro", mensagem: "Pedido de explicação cancelado." });
  }

  function concluir(item, r) {
    delete item.li.dataset.pendente;
    item.li.setAttribute("aria-busy", "false");
    clearInterval(item.relogio);
    const segundos = Math.round((Date.now() - (item.inicio ?? Date.now())) / 1000);
    if (r.tipo !== "sucesso") {
      item.li.dataset.estado = "erro";
      item.situacao.replaceWith(criar("p", { className: "ia-erro", role: "alert", textContent: r.mensagem }));
      item.cancelarBotao.remove();
      if (r.erro === "ia_indisponivel" || r.erro === "modelo_ausente") definirStatus({ disponivel: false, mensagem: r.mensagem });
    } else {
      const d = r.dados;
      const registro = {
        rotulo: item.rotulo,
        pergunta: item.pergunta ?? d.pergunta,
        resposta: d.resposta,
        modelo: d.modelo,
        segundos,
        aviso: d.aviso,
        contexto: d.contexto_enviado,
        quando: item.quando,
      };
      item.li.dataset.estado = "sucesso";
      item.li.replaceChildren(...cabecalho(registro.rotulo, registro.pergunta, registro.quando, false),
        ...corpoResposta(registro));
      salvos = [registro, ...salvos].slice(0, LIMITE_HISTORICO);
      salvarHistorico(armazenamento, salvos);
    }
    item.resolver(r);
    atualizarContadores();
  }

  async function processar() {
    if (pendentes.some((p) => p.estado === "gerando")) return;
    const item = pendentes.find((p) => p.estado === "fila");
    if (!item) return;
    item.estado = "gerando";
    item.li.dataset.estado = "gerando";
    item.inicio = Date.now();
    item.controle = new AbortController();
    const contador = criar("span", { className: "ia-tempo", textContent: "0 s" });
    item.situacao.replaceChildren(
      criar("span", { className: "ia-girando", "aria-hidden": "true" }),
      " Gerando explicação com o Llama 3.2… No processador isso pode levar um ou dois minutos. ",
      contador);
    item.relogio = setInterval(() => { contador.textContent = `${Math.round((Date.now() - item.inicio) / 1000)} s`; }, 1000);
    atualizarContadores();
    const r = await explicar(item.corpo, { sinal: item.controle.signal });
    const i = pendentes.indexOf(item);
    if (i >= 0) pendentes.splice(i, 1);
    concluir(item, r);
    processar();
  }

  /**
   * Faz um pedido ao assistente: cria um item no histórico e o coloca na fila.
   * pedido: {tipo, referencia?, pergunta?}; rotulo: o que está sendo explicado.
   * Devolve uma promessa com o resultado, ou null se já houver 3 pendentes.
   */
  function pedir(pedido, rotulo) {
    if (pendentes.length >= LIMITE_PENDENTES) {
      atualizarContadores();
      return null;
    }
    const item = {
      id: proximoId++,
      corpo: { codigo: codigoAnalisado, ...pedido },
      rotulo,
      pergunta: pedido.pergunta,
      quando: new Date().toISOString(),
      estado: "fila",
    };
    item.situacao = criar("p", { className: "ia-carregando", role: "status" });
    item.cancelarBotao = criar("button", {
      type: "button", className: "botao-texto ia-cancelar-item", textContent: "Cancelar esta pergunta",
      onclick: () => cancelar(item),
    });
    item.li = criar("li", { className: "ia-item", dataset: { estado: "fila", pendente: "sim", id: String(item.id) },
      "aria-busy": "true" },
      ...cabecalho(rotulo, item.pergunta ?? "explicação didática", item.quando, false),
      item.situacao, item.cancelarBotao);
    el.historico.prepend(item.li);
    const promessa = new Promise((resolver) => { item.resolver = resolver; });
    pendentes.push(item);
    atualizarContadores();
    el.painel.scrollIntoView?.({ block: "nearest" });
    processar();
    return promessa;
  }

  return {
    definirCodigo(codigo) { codigoAnalisado = codigo; },
    explicarToken(indice, lexema) { return pedir({ tipo: "token", referencia: indice }, `Token ${lexema}`); },
    explicarNo(no) { return pedir({ tipo: "no", referencia: no.id }, `Nó ${no.tipo}`); },
    explicarErro(indice, erro) { return pedir({ tipo: "erro", referencia: indice }, `Erro na linha ${erro.linha}`); },
    explicarErroSemantico(indice, d) {
      const rotulo = d.tipo === "AVISO_SEMANTICO" ? "Aviso semântico" : "Erro semântico";
      return pedir({ tipo: "erro_semantico", referencia: indice }, `${rotulo} na linha ${d.linha} (${d.regra})`);
    },
    explicarSimbolo(s) { return pedir({ tipo: "simbolo", referencia: s.nome }, `Símbolo ${s.nome}`); },
    atualizarStatus,
  };
}
