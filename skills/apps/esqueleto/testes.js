// Roda os casos de um app contra o motor.js da mesma pasta.
//
//     node testes.js <pasta do app>
//
// Sai 0 se todos os casos baterem, 1 se algum nao bater. E este codigo de saida que faz o passo
// `provar-app` do fluxo reprovar: app que nao passa nos proprios casos nao chega ao dono.
//
// Os casos ficam em `testes/casos.json` (os da oferta, gerados dos Casos 1 a 3 do motor.md) ou, na
// pasta do proprio esqueleto, em `casos-do-esqueleto.json`. A forma e a mesma:
//
//     {"motores": {"<chave>": <motor.json>}, "casos": [...]}     ou
//     {"motor": "../motor.json", "casos": [...]}
//
// Cada caso: {nome, motor, passos: [[id, valor], ...], espera: {...}}. O `espera` diz so o que
// aquele caso prova; o que ele nao cita nao e conferido.
"use strict";

const fs = require("fs");
const path = require("path");

const pasta = path.resolve(process.argv[2] || ".");
const Motor = require(path.join(pasta, "motor.js"));

// O emitir.js usa o Motor por nome global, como no navegador. A parte dele que monta o texto da
// ficha nao toca na tela, e e essa que os casos conferem: o PDF e o PNG so embrulham este texto.
globalThis.Motor = Motor;
let Emitir = null;
try {
  Emitir = require(path.join(pasta, "emitir.js"));
} catch (ex) {
  Emitir = null;
}

function lerCasos() {
  for (const rel of [path.join("testes", "casos.json"), "casos-do-esqueleto.json"]) {
    const p = path.join(pasta, rel);
    if (fs.existsSync(p)) return { arquivo: p, dados: JSON.parse(fs.readFileSync(p, "utf8")) };
  }
  console.error("nao achei testes/casos.json nem casos-do-esqueleto.json em " + pasta);
  process.exit(2);
}

function motorDo(caso, dados, arquivo) {
  if (dados.motores && caso.motor && dados.motores[caso.motor]) return dados.motores[caso.motor];
  const ref = caso.motor || dados.motor;
  if (typeof ref === "string") {
    return JSON.parse(fs.readFileSync(path.resolve(path.dirname(arquivo), ref), "utf8"));
  }
  if (ref && typeof ref === "object") return ref;
  throw new Error("o caso " + JSON.stringify(caso.nome) + " nao diz qual motor usar");
}

// Cada conferencia devolve null quando bate, ou a frase do que nao bateu.
const CONFERE = {
  bloqueios(valor, ctx) {
    const achados = Motor.bloqueios(ctx.estado).map((b) => b.id).sort((a, b) => a - b);
    const esperado = valor.slice().sort((a, b) => a - b);
    return JSON.stringify(achados) === JSON.stringify(esperado)
      ? null
      : "bloqueios: esperado " + JSON.stringify(esperado) + ", obtido " + JSON.stringify(achados);
  },
  pode_emitir: (v, ctx) => pode(v, ctx, "emissao"),
  pode_resultado: (v, ctx) => pode(v, ctx, "resultado"),
  pode_custo: (v, ctx) => pode(v, ctx, "custo"),
  mensagem_contem(valor, ctx) {
    const todas = Motor.bloqueios(ctx.estado).map((b) => b.mensagem).join(" | ");
    return todas.indexOf(valor) >= 0
      ? null
      : "mensagem_contem: nenhuma mensagem tem " + JSON.stringify(valor) + " (tinha: " + todas + ")";
  },
  falta_contem(valor, ctx) {
    const todas = Motor.bloqueios(ctx.estado).map((b) => (b.falta || []).join(",")).join(" | ");
    return todas.indexOf(valor) >= 0
      ? null
      : "falta_contem: nenhum bloqueio aponta " + JSON.stringify(valor) + " (tinha: " + todas + ")";
  },
  falta_vazio(valor, ctx) {
    const todas = Motor.bloqueios(ctx.estado).reduce((n, b) => n + (b.falta || []).length, 0);
    return (todas === 0) === valor ? null : "falta_vazio: havia " + todas + " item(ns) em falta";
  },
  imutavel(valor, ctx) {
    return ctx.mudouOEstadoAnterior
      ? "imutavel: responder() mudou o estado que recebeu"
      : null;
  },
  resultado_valor(valor, ctx) {
    const m = Motor.resultado(ctx.estado);
    return m.valor === valor
      ? null
      : "resultado_valor: esperado " + valor + ", obtido " + m.valor;
  },
  coluna_usada(valor, ctx) {
    const m = Motor.resultado(ctx.estado);
    return m.coluna_usada === valor
      ? null
      : "coluna_usada: esperado " + valor + ", obtido " + m.coluna_usada;
  },
  por_opcao(valor, ctx) {
    const m = Motor.resultado(ctx.estado);
    const achadas = Object.keys(m.por_opcao || {});
    return JSON.stringify(achadas) === JSON.stringify(valor)
      ? null
      : "por_opcao: esperado " + JSON.stringify(valor) + ", obtido " + JSON.stringify(achadas);
  },
  premissa_contem(valor, ctx) {
    const m = Motor.resultado(ctx.estado);
    const todas = (m.premissas || []).map((p) => p.texto + " (" + p.fonte + ")").join(" | ");
    return todas.indexOf(valor) >= 0
      ? null
      : "premissa_contem: nenhuma premissa tem " + JSON.stringify(valor) + " (tinha: " + todas + ")";
  },
  custo_total(valor, ctx) {
    const c = Motor.custo(ctx.estado);
    return c.total === valor ? null : "custo_total: esperado " + valor + ", obtido " + c.total;
  },
  custo_itens(valor, ctx) {
    const c = Motor.custo(ctx.estado);
    const ids = (c.itens || []).map((i) => i.id);
    return JSON.stringify(ids) === JSON.stringify(valor)
      ? null
      : "custo_itens: esperado " + JSON.stringify(valor) + ", obtido " + JSON.stringify(ids);
  },
  custo_texto_contem(valor, ctx) {
    const c = Motor.custo(ctx.estado);
    return (c.texto || "").indexOf(valor) >= 0
      ? null
      : "custo_texto_contem: " + JSON.stringify(valor) + " nao esta em " + JSON.stringify(c.texto);
  },
  aviso_contem(valor, ctx) {
    const todos = Motor.avisos(ctx.estado).map((a) => a.texto).join(" | ");
    return todos.indexOf(valor) >= 0
      ? null
      : "aviso_contem: nenhum aviso tem " + JSON.stringify(valor) + " (tinha: " + todos + ")";
  },
  aviso_nao_contem(valor, ctx) {
    const todos = Motor.avisos(ctx.estado).map((a) => a.texto).join(" | ");
    return todos.indexOf(valor) < 0
      ? null
      : "aviso_nao_contem: havia aviso com " + JSON.stringify(valor);
  },
  aviso_fonte_contem(valor, ctx) {
    const todas = Motor.avisos(ctx.estado).map((a) => a.fonte).join(" | ");
    return todas.indexOf(valor) >= 0
      ? null
      : "aviso_fonte_contem: nenhuma fonte tem " + JSON.stringify(valor) + " (tinha: " + todas + ")";
  },
  ficha_contem(valor, ctx) {
    if (!Emitir) return "ficha_contem: nao achei o emitir.js nesta pasta";
    const texto = Emitir.linhas(ctx.estado, ctx.estado.motor, {}).join(" | ");
    return texto.indexOf(valor) >= 0
      ? null
      : "ficha_contem: a ficha nao tem " + JSON.stringify(valor);
  },
  erro_contem(valor, ctx) {
    const e = ctx.erros.join(" | ");
    return e.indexOf(valor) >= 0
      ? null
      : "erro_contem: nenhum erro tem " + JSON.stringify(valor) + " (tinha: " + (e || "nenhum") + ")";
  },
};

function pode(valor, ctx, oque) {
  const r = Motor.pode(ctx.estado, oque);
  return r === valor ? null : "pode_" + oque + ": esperado " + valor + ", obtido " + r;
}

function rodar() {
  const { arquivo, dados } = lerCasos();
  let bons = 0;
  const ruins = [];
  for (const caso of dados.casos) {
    const motor = motorDo(caso, dados, arquivo);
    let estado = Motor.criar(motor);
    const erros = [];
    let mudouOEstadoAnterior = false;
    for (const [id, valor] of caso.passos || []) {
      // o estado novo pode (e deve) ser diferente; o que nao pode e o ANTERIOR ter mudado
      const anterior = estado;
      const antes = JSON.stringify(anterior);
      try {
        estado = Motor.responder(anterior, id, valor);
      } catch (ex) {
        erros.push(String(ex.message || ex));
      }
      if (JSON.stringify(anterior) !== antes) mudouOEstadoAnterior = true;
    }
    const ctx = { estado, erros, mudouOEstadoAnterior };
    const falhas = [];
    for (const chave of Object.keys(caso.espera || {})) {
      if (!CONFERE[chave]) {
        falhas.push("espera." + chave + ": nao sei conferir isso");
        continue;
      }
      const f = CONFERE[chave](caso.espera[chave], ctx);
      if (f) falhas.push(f);
    }
    if (falhas.length) {
      ruins.push({ nome: caso.nome, falhas });
      console.log("FALHOU  " + caso.nome);
      falhas.forEach((f) => console.log("        " + f));
    } else {
      bons += 1;
      console.log("ok      " + caso.nome);
    }
  }
  console.log(bons + "/" + dados.casos.length + " casos");
  process.exit(ruins.length ? 1 : 0);
}

rodar();
