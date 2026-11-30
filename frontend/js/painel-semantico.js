// Painel da análise semântica: tabela de símbolos organizada por escopo,
// código com as ocorrências do símbolo selecionado e os trechos com
// diagnósticos, detalhes do símbolo (atribuições, usos, tipos, nó da AST) e o
// passo a passo do analisador, que mostra a tabela de símbolos em cada passo.
// Também exporta o cartão de diagnóstico usado na área de resultado.

import {
  diagnosticos,
  ocorrenciasDoSimbolo,
  resumoSemantico,
  seloDiagnostico,
  simbolosPorEscopo,
  situacoesDoSimbolo,
  textoDeclaracao,
  textoExcecao,
} from "./semantico.js";

const INTERVALO_REPRODUCAO_MS = 700;

function fabrica(doc) {
  return (tag, props = {}, ...filhos) => {
    const e = doc.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (k === "dataset") Object.assign(e.dataset, v);
      else if (k in e) e[k] = v;
      else e.setAttribute(k, v);
    }
    e.append(...filhos.filter((f) => f !== null && f !== undefined && f !== false));
    return e;
  };
}

/**
 * Cartão didático de um diagnóstico semântico: selo (texto + ícone), mensagem,
 * regra violada explicada, sugestão de correção, exceção do Python e o nó da
 * AST que originou o diagnóstico, com os botões de navegação.
 */
export function criarCartaoDiagnostico(doc, d, { mostrarNoCodigo, verNaAst, explicar } = {}) {
  const criar = fabrica(doc);
  const selo = seloDiagnostico(d);
  const outras = d.outras_ocorrencias || [];
  return criar(
    "li",
    { className: `diagnostico diagnostico-${d.nivel}`, dataset: { regra: d.regra, codigo: d.codigo } },
    // O ícone vem do CSS (::before): o texto do selo é só o rótulo.
    criar("span", { className: `selo-erro ${selo.classe}`, textContent: selo.rotulo }),
    criar("span", { className: "diagnostico-titulo", textContent: ` ${d.titulo}` }),
    // A mensagem completa (d.mensagem) já inclui a sugestão; no cartão a sugestão
    // aparece separada em "Como corrigir", então o parágrafo mostra só o problema.
    criar("p", { className: "diagnostico-mensagem",
      textContent: d.detalhe ? `${selo.rotulo} na linha ${d.linha}, coluna ${d.coluna}: ${d.detalhe}` : d.mensagem }),
    criar(
      "dl",
      { className: "erro-campos" },
      criar("dt", { textContent: "Regra violada" }),
      criar("dd", {}, criar("code", { className: "producao", textContent: d.regra }), ` ${d.explicacao}`),
      d.sugestao ? criar("dt", { textContent: "Como corrigir" }) : null,
      d.sugestao ? criar("dd", { className: "diagnostico-sugestao", textContent: d.sugestao }) : null,
      criar("dt", { textContent: "Em execução" }),
      criar("dd", { textContent: textoExcecao(d) }),
      criar("dt", { textContent: "Nó da AST" }),
      criar("dd", { textContent: `${d.no_tipo} (nó ${d.no_id}), linha ${d.linha}, coluna ${d.coluna}` }),
      outras.length ? criar("dt", { textContent: "Também em" }) : null,
      outras.length ? criar("dd", { textContent: outras.map((o) => `linha ${o.linha}, coluna ${o.coluna}`).join("; ") }) : null,
    ),
    criar(
      "div",
      { className: "acoes-diagnostico" },
      mostrarNoCodigo ? criar("button", {
        type: "button", className: "botao-texto", textContent: "Mostrar no código",
        "aria-label": `Mostrar no código o ${selo.rotulo.toLowerCase()} da linha ${d.linha}, coluna ${d.coluna}`,
        onclick: () => mostrarNoCodigo(d),
      }) : null,
      verNaAst ? criar("button", {
        type: "button", className: "botao-texto botao-ver-ast", textContent: "Ver nó na AST",
        onclick: () => verNaAst(d),
      }) : null,
      explicar ? criar("button", {
        type: "button", className: "botao-texto botao-ia", textContent: "Entender com IA",
        onclick: () => explicar(d),
      }) : null,
    ),
  );
}

export function iniciarPainelSemantico(raiz, { selecionarNoEditor, verNoNaAst, explicarSimbolo } = {}) {
  const doc = raiz.ownerDocument;
  const criar = fabrica(doc);
  const $ = (s) => raiz.querySelector(s);
  const el = {
    painel: $("#analise-semantica"),
    motivo: $("#semantico-motivo"),
    conteudo: $("#semantico-conteudo"),
    desatualizado: $("#aviso-desatualizado-sem"),
    resumo: $("#semantico-resumo"),
    tabela: $("#tabela-simbolos"),
    detalhes: $("#simbolo-detalhes"),
    codigo: $("#sem-codigo"),
    reprodutor: $("#sem-reprodutor"),
    inicio: $("#sem-inicio"),
    anterior: $("#sem-anterior"),
    reproduzir: $("#sem-reproduzir"),
    proximo: $("#sem-proximo"),
    fim: $("#sem-fim"),
    barra: $("#sem-barra"),
    contador: $("#sem-contador"),
    descricao: $("#sem-descricao"),
    tabelaPasso: $("#sem-tabela-passo"),
  };

  let estado = null; // { codigo, linhas, semantico, ast, selecionado, diagnostico, passo }
  let relogio = null;

  // ------------------------------------------------------------------ código
  function desenharCodigo() {
    if (!estado) return;
    const marcas = [];
    for (const d of diagnosticos(estado.semantico)) {
      marcas.push({ ...faixa(d), classe: d.nivel === "erro" ? "trecho-erro-semantico" : "trecho-aviso-semantico" });
    }
    if (estado.selecionado) {
      for (const o of ocorrenciasDoSimbolo(estado.selecionado)) marcas.push({ ...faixa(o), classe: `trecho-${o.papel}` });
    }
    if (estado.diagnostico) marcas.push({ ...faixa(estado.diagnostico), classe: "trecho-selecionado" });
    const passo = estado.mostrandoPasso ? estado.semantico.passos[estado.passo] : null;
    if (passo && passo.linha) marcas.push({ ...faixa(passo), classe: "trecho-token" });

    el.codigo.replaceChildren(
      ...estado.linhas.map((texto, i) => {
        const numero = i + 1;
        const classes = Array.from({ length: Math.max(texto.length, 1) }, () => []);
        for (const m of marcas) {
          if (numero < m.linha || numero > m.linhaF) continue;
          const ini = numero === m.linha ? m.coluna : 1;
          const fim = numero === m.linhaF ? m.colunaF : texto.length;
          for (let c = ini; c <= Math.max(fim, ini); c++) if (classes[c - 1]) classes[c - 1].push(m.classe);
        }
        const conteudo = criar("span", { className: "conteudo" });
        let atual = null;
        const pedacos = [];
        (texto.length ? [...texto] : [""]).forEach((ch, c) => {
          const chave = classes[c].join(" ");
          if (atual && atual.chave === chave) atual.texto += ch;
          else pedacos.push((atual = { chave, texto: ch }));
        });
        for (const p of pedacos) {
          conteudo.append(p.chave ? criar("span", { className: p.chave, textContent: p.texto || " " }) : p.texto);
        }
        return criar("div", { className: "linha-codigo", dataset: { linha: String(numero) } },
          criar("span", { className: "num", textContent: String(numero), "aria-hidden": "true" }), conteudo);
      }),
    );
    const alvo = el.codigo.querySelector(".trecho-selecionado, .trecho-declaracao, .trecho-token");
    if (alvo) rolarDentro(el.codigo, alvo);
  }

  const faixa = (o) => ({
    linha: o.linha,
    coluna: o.coluna,
    linhaF: o.linha_final ?? o.linha,
    colunaF: Math.max(o.coluna_final ?? o.coluna, o.coluna),
  });

  function rolarDentro(container, alvo) {
    const c = container.getBoundingClientRect();
    const a = alvo.getBoundingClientRect();
    if (a.top < c.top) container.scrollTop -= c.top - a.top + 8;
    else if (a.bottom > c.bottom) container.scrollTop += a.bottom - c.bottom + 8;
  }

  // --------------------------------------------------------- tabela de símbolos
  function desenharTabela() {
    const grupos = simbolosPorEscopo(estado.semantico);
    el.tabela.replaceChildren(
      ...grupos.map((g) =>
        criar(
          "section",
          { className: `escopo-simbolos escopo-${g.escopo}`, dataset: { escopo: g.escopo } },
          criar("h4", { textContent: `${g.titulo} — ${g.simbolos.length} ${g.simbolos.length === 1 ? "símbolo" : "símbolos"}` }),
          g.simbolos.length
            ? criar(
                "div",
                { className: "tabela-rolagem tabela-simbolos-rolagem", tabindex: "0", "aria-label": g.titulo },
                criar(
                  "table",
                  { className: "tabela-simbolos" },
                  criar("thead", {}, criar("tr", {},
                    ...["Nome", "Categoria", "Tipo", "Declaração", "Atrib.", "Usos", "Situação"]
                      .map((t) => criar("th", { scope: "col", textContent: t })))),
                  criar("tbody", {}, ...g.simbolos.map((s) =>
                    criar(
                      "tr",
                      { dataset: { simbolo: s.nome, escopo: s.escopo } },
                      criar("td", {}, criar("button", {
                        type: "button", className: "botao-simbolo", textContent: s.nome,
                        "aria-label": `Selecionar o símbolo ${s.nome} (${s.escopo})`,
                        onclick: () => selecionarSimbolo(s.nome, s.escopo),
                      })),
                      criar("td", { textContent: s.categoria }),
                      criar("td", {}, criar("code", { className: "tipo-simbolo", textContent: s.tipo })),
                      criar("td", { textContent: textoDeclaracao(s) }),
                      criar("td", { textContent: String(s.atribuicoes.length) }),
                      criar("td", { textContent: String(s.usos.length) }),
                      criar("td", {}, ...situacoesDoSimbolo(s).map((x) =>
                        criar("span", { className: `situacao ${x.classe}`, textContent: x.texto }))),
                    ))),
                ),
              )
            : criar("p", { className: "dica", textContent: g.escopo === "global"
              ? "Nenhuma variável: o programa não faz atribuições."
              : "Nenhuma função embutida foi usada." }),
        ),
      ),
    );
  }

  function selecionarSimbolo(nome, escopo = null) {
    if (!estado) return;
    const s = estado.semantico.tabelaSimbolos.find((x) => x.nome === nome && (!escopo || x.escopo === escopo));
    if (!s) return;
    estado.selecionado = s;
    estado.diagnostico = null;
    estado.mostrandoPasso = false;
    for (const tr of el.tabela.querySelectorAll("tr[data-simbolo]")) {
      const sim = tr.dataset.simbolo === s.nome && tr.dataset.escopo === s.escopo;
      tr.classList.toggle("selecionado", sim);
      tr.setAttribute("aria-selected", String(sim));
    }
    desenharCodigo();
    mostrarDetalhes(s);
  }

  function linkPosicao(o, rotulo) {
    return criar("button", {
      type: "button", className: "botao-texto botao-posicao", textContent: rotulo,
      onclick: () => selecionarNoEditor && selecionarNoEditor({ ...o, linha_final: o.linha,
        coluna_final: o.coluna + estado.selecionado.nome.length - 1 }),
    });
  }

  function mostrarDetalhes(s) {
    const embutida = s.categoria === "função embutida";
    el.detalhes.replaceChildren(
      criar("h4", {}, criar("code", { textContent: s.nome }), ` — ${s.categoria}, escopo ${s.escopo}`),
      criar(
        "dl",
        { className: "no-propriedades" },
        criar("dt", { textContent: embutida ? "Assinatura" : "Tipo" }),
        criar("dd", {}, criar("code", { textContent: s.tipo })),
        embutida ? criar("dt", { textContent: "O que faz" }) : null,
        embutida ? criar("dd", { textContent: s.descricao }) : null,
        !embutida ? criar("dt", { textContent: "Declaração" }) : null,
        !embutida ? criar("dd", { textContent: `${textoDeclaracao(s)} (primeira atribuição: em Python, atribuir é declarar)` }) : null,
        !embutida ? criar("dt", { textContent: "Tipo no fim" }) : null,
        !embutida ? criar("dd", { textContent: `${s.tipo_final ?? "—"}${s.definido_no_fim === "talvez" ? " (definida só em alguns caminhos)" : ""}` }) : null,
        s.sombreia ? criar("dt", { textContent: "Sombreamento" }) : null,
        s.sombreia ? criar("dd", { textContent: `esconde ${s.sombreia}: na busca de nomes, o escopo global vem antes do embutido.` }) : null,
        !embutida ? criar("dt", { textContent: `Atribuições (${s.atribuicoes.length})` }) : null,
        !embutida ? criar("dd", { className: "lista-posicoes" }, ...s.atribuicoes.map((a) =>
          criar("span", {}, linkPosicao(a, `linha ${a.linha}`), ` → ${a.tipo}`))) : null,
        criar("dt", { textContent: `${embutida ? "Chamadas" : "Usos"} (${s.usos.length})` }),
        criar("dd", { className: "lista-posicoes" }, ...(s.usos.length
          ? s.usos.map((u) => linkPosicao(u, `linha ${u.linha}, col. ${u.coluna}`))
          : [embutida ? "—" : "nenhum: a variável nunca é lida"])),
      ),
      criar(
        "div",
        { className: "acoes-no" },
        !embutida && verNoNaAst ? criar("button", {
          type: "button", className: "botao-texto botao-ver-ast", textContent: "Ver declaração na AST",
          onclick: () => verNoNaAst(s.no_id),
        }) : null,
        explicarSimbolo ? criar("button", {
          type: "button", className: "botao-texto botao-ia", id: "explicar-simbolo", textContent: "Explicar este símbolo com IA",
          onclick: () => explicarSimbolo(s),
        }) : null,
      ),
    );
  }

  // ---------------------------------------------------------------- passo a passo
  function irPara(indice) {
    if (!estado) return;
    const passos = estado.semantico.passos;
    if (!passos.length) return;
    estado.passo = Math.min(Math.max(Number(indice), 0), passos.length - 1);
    estado.mostrandoPasso = true;
    const p = passos[estado.passo];
    el.barra.value = String(estado.passo);
    el.contador.textContent = `Passo ${estado.passo + 1} de ${passos.length}`;
    el.descricao.textContent = p.descricao;
    el.descricao.dataset.tipo = p.tipo;
    el.tabelaPasso.replaceChildren(
      ...(p.simbolos.length
        ? p.simbolos.map((s) => criar("li", { className: `simbolo-passo ${s.definido === "talvez" ? "talvez" : ""} ${p.simbolo === s.nome ? "atual" : ""}`,
            title: s.definido === "talvez" ? "definida só em alguns caminhos" : "definida" },
            criar("code", { textContent: s.nome }), `: ${s.tipo}${s.definido === "talvez" ? " (talvez)" : ""}`))
        : [criar("li", { className: "simbolo-passo vazio", textContent: "escopo global vazio" })]),
    );
    el.inicio.disabled = el.anterior.disabled = estado.passo === 0;
    el.proximo.disabled = el.fim.disabled = estado.passo === passos.length - 1;
    desenharCodigo();
  }

  function pausar() {
    if (relogio) clearInterval(relogio);
    relogio = null;
    el.reproduzir.textContent = "Reproduzir";
    el.reproduzir.setAttribute("aria-pressed", "false");
  }

  function reproduzir() {
    if (!estado) return;
    if (estado.passo >= estado.semantico.passos.length - 1) irPara(0);
    el.reproduzir.textContent = "Pausar";
    el.reproduzir.setAttribute("aria-pressed", "true");
    relogio = setInterval(() => {
      if (!estado || estado.passo >= estado.semantico.passos.length - 1) return pausar();
      irPara(estado.passo + 1);
    }, INTERVALO_REPRODUCAO_MS);
  }

  el.inicio.addEventListener("click", () => { pausar(); irPara(0); });
  el.anterior.addEventListener("click", () => { pausar(); irPara(estado.passo - 1); });
  el.proximo.addEventListener("click", () => { pausar(); irPara(estado.passo + 1); });
  el.fim.addEventListener("click", () => { pausar(); irPara(estado.semantico.passos.length - 1); });
  el.reproduzir.addEventListener("click", () => (relogio ? pausar() : reproduzir()));
  el.barra.addEventListener("input", () => { pausar(); irPara(Number(el.barra.value)); });
  el.reprodutor.addEventListener("keydown", (evento) => {
    if (evento.target === el.barra || !estado) return;
    const acoes = { ArrowLeft: estado.passo - 1, ArrowRight: estado.passo + 1, Home: 0,
      End: estado.semantico.passos.length - 1 };
    if (evento.key in acoes) {
      evento.preventDefault();
      pausar();
      irPara(acoes[evento.key]);
    }
  });

  // ------------------------------------------------------------------ API
  function mostrar(codigo, dados) {
    pausar();
    const sem = dados.semantico;
    el.painel.hidden = false;
    el.desatualizado.hidden = true;
    if (!sem || !sem.executado) {
      el.motivo.hidden = false;
      el.motivo.textContent = sem ? sem.motivo : "A análise semântica não está disponível.";
      el.conteudo.hidden = true;
      estado = null;
      return;
    }
    el.motivo.hidden = true;
    el.conteudo.hidden = false;
    estado = { codigo, linhas: codigo.split("\n"), semantico: sem, selecionado: null, diagnostico: null,
      passo: Math.max(sem.passos.length - 1, 0), mostrandoPasso: false };
    el.resumo.textContent = sem.mensagem;
    el.resumo.title = resumoSemantico(sem);
    el.resumo.dataset.sucesso = String(sem.sucesso);
    desenharTabela();
    el.detalhes.replaceChildren(criar("p", { className: "dica",
      textContent: "Selecione um nome na tabela para ver onde ele é declarado e usado no código." }));
    el.barra.max = String(Math.max(sem.passos.length - 1, 0));
    irPara(estado.passo);
    estado.mostrandoPasso = false;
    desenharCodigo();
    if (sem.passos_truncados) el.descricao.textContent += " (O programa é grande: o passo a passo foi limitado.)";
  }

  function ocultar() {
    pausar();
    estado = null;
    el.painel.hidden = true;
  }

  function marcarDesatualizado() {
    if (!el.painel.hidden) el.desatualizado.hidden = false;
  }

  /** Destaca um diagnóstico no código do painel e leva ao passo em que ele foi registrado. */
  function mostrarDiagnostico(d) {
    if (!estado) return;
    estado.diagnostico = d;
    estado.selecionado = null;
    const chave = d.nivel === "aviso" ? "aviso" : "erro";
    const passo = estado.semantico.passos.findIndex((p) => p.tipo === chave && p[chave] === d.indice);
    if (passo >= 0) {
      irPara(passo);
      estado.mostrandoPasso = false;
    }
    desenharCodigo();
  }

  return { mostrar, ocultar, marcarDesatualizado, selecionarSimbolo, mostrarDiagnostico, irParaPasso: irPara };
}
