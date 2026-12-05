// O calculo do app, inteiro, sem nenhuma linha de tela.
//
// E este arquivo que faz o app ser interpretado em vez de gerado: ele nao sabe o que e saia, tecido
// nem costureira. Tudo isso esta no `motor.json` da oferta, que ele le. O mesmo codigo roda no
// navegador e no `node`, e e isso que permite que os tres Casos escritos no `motor.md` virem teste
// de linha de comando e travem o passo do fluxo: app que nao passa nos proprios casos nao chega ao
// dono.
//
// Regra dura: nada aqui toca em `document`, `window`, `localStorage` ou `alert`. Quem desenha e
// guarda e o `app.js`. Um teste do repo reprova se qualquer um desses nomes aparecer aqui.
//
// O estado e imutavel: `responder` devolve um estado novo e nunca mexe no que recebeu. Sem isso,
// desfazer um toque e comparar dois momentos viram bug de difícil achado.
"use strict";

var A_DEFINIR = "a definir";

function entradaDe(motor, id) {
  var lista = motor.entradas || [];
  for (var i = 0; i < lista.length; i++) if (lista[i].id === id) return lista[i];
  return null;
}

function vazio(estado, id) {
  var v = estado.valores[id];
  if (v === A_DEFINIR || v === "" || v === null || v === undefined) return true;
  return Array.isArray(v) && v.length === 0;
}

function modeloEscolhido(estado) {
  var id = estado.valores.modelo;
  var lista = estado.motor.catalogo || [];
  for (var i = 0; i < lista.length; i++) if (lista[i].id === id) return lista[i];
  return null;
}

// As medidas que o modelo escolhido usa e que ainda nao vieram, cada uma com o texto de ajuda ao
// lado: o BLOQUEIO 4 do motor.md exige que a tela diga QUAL regra precisa de QUAL medida, senao a
// costureira fica olhando um bloqueio sem saber o que medir.
function medidasFaltando(estado) {
  var m = modeloEscolhido(estado);
  if (!m) return [];
  var falta = [];
  var medidas = m.medidas || [];
  for (var i = 0; i < medidas.length; i++) {
    if (!vazio(estado, medidas[i])) continue;
    var e = entradaDe(estado.motor, medidas[i]);
    falta.push(e && e.ajuda ? medidas[i] + ": " + e.ajuda : medidas[i]);
  }
  return falta;
}

// O vocabulario fechado das condicoes. Nao ha avaliacao de expressao: cada `quando` do motor.json e
// um nome desta tabela ou uma forma `verbo:argumento`. Condicao que nao esta aqui levanta erro, em
// vez de virar `false` calado, que esconderia um bloqueio que deveria ter disparado.
var CONDICOES = {
  // Pergunta escondida nao conta: travar a emissao numa pergunta que a costureira nao ve
  // deixaria o app parado sem saida, com a lista do que falta apontando um campo que nao existe
  // na tela dela.
  a_definir: function (estado) {
    var lista = estado.motor.entradas || [];
    for (var i = 0; i < lista.length; i++) {
      if (lista[i].obrigatorio && visivel(estado, lista[i]) && vazio(estado, lista[i].id)) {
        return true;
      }
    }
    return false;
  },
  medida_faltando: function (estado) { return medidasFaltando(estado).length > 0; },
  sem_preco: function (estado) { return itensDoCusto(estado).falta.length > 0; }
};

var FALTA = {
  medida_faltando: medidasFaltando,
  sem_preco: function (estado) { return itensDoCusto(estado).falta; }
};

function numeroDe(estado, id) {
  var v = estado.valores[id];
  if (v === A_DEFINIR || v === "" || v === null || v === undefined) return null;
  var n = Number(v);
  return isFinite(n) ? n : null;
}

function avaliar(quando, estado) {
  if (CONDICOES[quando]) return CONDICOES[quando](estado);
  var partes = String(quando).split(":");
  // "e:<condicao>;<condicao>;..." vale quando TODAS valem. A Arvore tem regras de duas pontas
  // (o preco do ziper so existe no modelo que tem ziper E quando e ela quem compra o aviamento), e
  // sem isto cada regra dessas virava a metade mais forte, deixando pergunta sobrando na tela.
  if (partes[0] === "e") {
    var pedacos = String(quando).slice(2).split(";");
    for (var k = 0; k < pedacos.length; k++) {
      if (!pedacos[k].trim()) throw new Error('condicao vazia dentro de "' + quando + '"');
      if (!avaliar(pedacos[k].trim(), estado)) return false;
    }
    return true;
  }
  if (partes[0] === "sempre") return true;
  if (partes[0] === "vazio") {
    // Pergunta escondida nao esta vazia: ela nao foi feita. Sem isto, um bloqueio `vazio:forro`
    // cobraria o forro numa saia franzida, que e um modelo onde a Arvore fecha o forro, e a
    // costureira leria "falta dizer se a peca leva forro" sem ter onde responder.
    var escondida = entradaDe(estado.motor, partes[1]);
    if (escondida && !visivel(estado, escondida)) return false;
    return vazio(estado, partes[1]);
  }
  if (partes[0] === "igual") return String(estado.valores[partes[1]]) === partes[2];
  if (partes[0] === "um_de") return (partes[2] || "").split(",").indexOf(String(estado.valores[partes[1]])) >= 0;
  // compara duas medidas DELA, sem nenhuma faixa de "normal": o motor.md proibe o sistema dizer se
  // uma medida e normal. So pergunta "confere?" quando as duas existem.
  if (partes[0] === "maior") {
    var a = numeroDe(estado, partes[1]), b = numeroDe(estado, partes[2]);
    return a !== null && b !== null && a > b;
  }
  throw new Error('condicao desconhecida no motor.json: "' + quando + '"');
}

function criar(motor) {
  var valores = {};
  var lista = motor.entradas || [];
  for (var i = 0; i < lista.length; i++) valores[lista[i].id] = A_DEFINIR;
  return { motor: motor, valores: valores };
}

function responder(estado, id, valor) {
  var e = entradaDe(estado.motor, id);
  if (!e) throw new Error('nao existe entrada "' + id + '" neste motor');
  // `a definir` passa sempre: desfazer uma resposta e um movimento legitimo, igual a esvaziar um
  // campo de texto. Sem esta saida a lista nao conseguia voltar para a opcao vazia, porque
  // `a definir` nao esta entre as opcoes da pergunta: o motor recusava, o app engolia o erro e a
  // tela mostrava "ainda nao escolhi" com a resposta velha guardada por dentro.
  if (e.tipo === "opcao" && valor !== A_DEFINIR && (e.opcoes || []).length &&
      e.opcoes.indexOf(valor) < 0) {
    throw new Error('"' + valor + '" nao e uma opcao de ' + id + ": " + e.opcoes.join(", "));
  }
  if (e.tipo === "medida" && valor !== A_DEFINIR && valor !== null && valor !== "") {
    var n = Number(valor);
    if (!isFinite(n) || n <= 0) throw new Error("medida " + id + " precisa ser um numero maior que zero");
    valor = n;
  }
  var valores = {};
  for (var k in estado.valores) if (Object.prototype.hasOwnProperty.call(estado.valores, k)) {
    valores[k] = estado.valores[k];
  }
  valores[id] = valor;
  return { motor: estado.motor, valores: valores };
}

// Os bloqueios ativos que travam `o_que`, e SO esses: as condicoes dos outros nem sao avaliadas.
//
// Nao e economia, e o que impede um ciclo. O custo precisa da metragem; se a metragem perguntasse
// "estou travada?" avaliando TODOS os bloqueios, ela avaliaria o BLOQUEIO 8 (item sem preco), que
// para responder precisa do custo, que precisa da metragem. Olhando so o escopo, a metragem avalia
// apenas os bloqueios que travam metragem, e nenhum deles depende do custo.
function travas(estado, o_que) {
  var saida = [];
  var lista = estado.motor.bloqueios || [];
  for (var i = 0; i < lista.length; i++) {
    var b = lista[i];
    if ((b.trava || []).indexOf(o_que) < 0) continue;
    if (!avaliar(b.quando, estado)) continue;
    var o = { id: b.id, trava: (b.trava || []).slice(), mensagem: b.mensagem,
              resolve_com: b.resolve_com };
    if (FALTA[b.quando]) o.falta = FALTA[b.quando](estado);
    saida.push(o);
  }
  return saida;
}

// Todos os bloqueios ativos, em qualquer escopo: e o que a tela mostra. Cada bloqueio aparece uma
// vez so, mesmo travando duas coisas (o BLOQUEIO 4 trava metragem e emissao).
function bloqueios(estado) {
  var saida = [], vistos = {};
  var escopos = ["emissao", "resultado", "custo"];
  for (var i = 0; i < escopos.length; i++) {
    var lista = travas(estado, escopos[i]);
    for (var j = 0; j < lista.length; j++) {
      if (vistos[lista[j].id]) continue;
      vistos[lista[j].id] = true;
      saida.push(lista[j]);
    }
  }
  saida.sort(function (a, b) { return a.id - b.id; });
  return saida;
}

// `o_que` e "emissao", "metragem" ou "custo". Cada bloqueio diz o que trava, e nao trava o resto:
// o BLOQUEIO 8 (item sem preco) trava so o total do custo, e a ficha sai com o bloco de custo
// dizendo o que falta. Tratar bloqueio como tudo-ou-nada trancaria a costureira fora do proprio
// documento por causa de um preco.
function pode(estado, o_que) {
  return travas(estado, o_que).length === 0;
}


// --- a formula, avaliada sem eval --------------------------------------------------------------
// A formula do motor.json e numero, nome de entrada, os quatro operadores e parenteses. O validador
// do lado do motor (construcao/motor_json.py) recusa qualquer outra coisa antes de o app existir;
// aqui o avaliador tambem so entende isso, para que um motor.json mexido no aparelho da cliente nao
// vire execucao de codigo na maquina dela.

function fatiar(f) {
  var pecas = [], atual = "";
  for (var i = 0; i < f.length; i++) {
    var c = f[i];
    if ("+-*/()".indexOf(c) >= 0) {
      if (atual.trim()) pecas.push(atual.trim());
      pecas.push(c);
      atual = "";
    } else {
      atual += c;
    }
  }
  if (atual.trim()) pecas.push(atual.trim());
  return pecas;
}

function avaliarFormula(formula, valores) {
  var t = fatiar(String(formula)), pos = 0;

  function olhar() { return t[pos]; }
  function pegar() { return t[pos++]; }

  function primario() {
    var p = pegar();
    if (p === "(") {
      var dentro = soma();
      if (pegar() !== ")") throw new Error("parentese sem fechar em: " + formula);
      return dentro;
    }
    if (p === "-") return -primario();
    if (/^[0-9]+(\.[0-9]+)?$/.test(p)) return parseFloat(p);
    if (!Object.prototype.hasOwnProperty.call(valores, p)) {
      throw new Error('a formula usa "' + p + '", que nao e entrada deste motor');
    }
    var n = Number(valores[p]);
    if (!isFinite(n)) throw new Error('a formula usa "' + p + '", que ainda nao tem valor');
    return n;
  }

  function produto() {
    var v = primario();
    while (olhar() === "*" || olhar() === "/") {
      var op = pegar(), d = primario();
      v = op === "*" ? v * d : v / d;
    }
    return v;
  }

  function soma() {
    var v = produto();
    while (olhar() === "+" || olhar() === "-") {
      var op = pegar(), d = produto();
      v = op === "+" ? v + d : v - d;
    }
    return v;
  }

  var r = soma();
  if (pos !== t.length) throw new Error("nao entendi o resto da formula: " + formula);
  return r;
}

// --- a metragem --------------------------------------------------------------------------------

// Sempre para cima, no passo que o motor.json diz (0,10 m no motor de verdade). Arredondar para o
// mais proximo daria metragem a MENOS em metade dos casos, e metragem a menos e o erro que o
// motor.md chama de mais caro: a peca nao sai do tecido comprado.
function arredondar(metros, arred) {
  var passo = (arred && arred.passo_m) || 0.10;
  return Math.ceil((metros - 1e-9) / passo) * passo;
}

// Qual coluna do quadro usar para a largura que ela tem. O quadro brasileiro so traz 0,90 e 1,40;
// 1,15 usa a de 0,90 e 1,50/1,60 usam a de 1,40. A regra geral que produz isso: a maior coluna que
// nao passa da largura real. E sempre o lado que SOBRA tecido, nunca o que falta.
function colunaPara(metragem, largura) {
  var chaves = Object.keys(metragem);
  var alvo = Number(largura);
  var escolhida = null;
  for (var i = 0; i < chaves.length; i++) {
    var n = Number(chaves[i]);
    if (n <= alvo + 1e-9 && (escolhida === null || n > Number(escolhida))) escolhida = chaves[i];
  }
  if (escolhida === null) {
    for (var j = 0; j < chaves.length; j++) {
      if (escolhida === null || Number(chaves[j]) < Number(escolhida)) escolhida = chaves[j];
    }
  }
  return escolhida;
}

// Os ajustes do motor.json: por cento e metro, nesta ordem, e sempre ANTES do arredondamento.
// Arredondar e depois acrescentar daria um numero que nao e multiplo do passo; acrescentar e depois
// arredondar e o que a costureira compra.
function ajustar(estado, metros, premissas) {
  var lista = estado.motor.ajustes || [];
  for (var i = 0; i < lista.length; i++) {
    var a = lista[i];
    if (!avaliar(a.quando, estado)) continue;
    if (typeof a.soma_pct === "number") {
      metros = metros * (1 + a.soma_pct / 100.0);
      premissas.push({ texto: a.id + ": mais " + a.soma_pct + "%", fonte: a.fonte });
    }
    if (typeof a.soma_m === "number") {
      metros = metros + a.soma_m;
      premissas.push({ texto: a.id + ": mais " + a.soma_m.toFixed(2) + " m", fonte: a.fonte });
    }
  }
  return metros;
}

function umaLargura(estado, modelo, largura, premissas) {
  var coluna = colunaPara(modelo.metragem, largura);
  var cm = avaliarFormula(modelo.metragem[coluna], estado.valores);
  var m = arredondar(ajustar(estado, cm / 100.0, premissas), estado.motor.arredondamento);
  premissas.push({
    texto: modelo.rotulo + ", coluna de " + coluna + " m: " + modelo.metragem[coluna] +
           " = " + cm.toFixed(1) + " cm, arredondado para " + m.toFixed(2) + " m",
    fonte: modelo.fonte
  });
  if (Number(coluna) !== Number(largura)) {
    premissas.push({
      texto: "a largura " + largura + " não está no quadro: usei a coluna de " + coluna +
             ", que é o lado que sobra tecido",
      fonte: "T-09"
    });
  }
  return { valor_m: Math.round(m * 100) / 100, coluna: coluna };
}

function unidadeDe(estado) {
  return ((estado.motor.saida || {}).unidade_principal) || "";
}

function vazioDoResultado(estado, premissas, falta) {
  return { valor: null, unidade: unidadeDe(estado), coluna_usada: null, por_opcao: {},
           premissas: premissas || [], falta: falta || [] };
}

// {valor, unidade, coluna_usada, por_opcao, premissas, falta}.
//
// O nome e `resultado`, e nao `metragem`, de proposito: metragem e palavra de tecido, e o esqueleto
// nao pode saber de tecido. O rotulo e a unidade do numero principal saem do `saida` do motor.json.
// (O `catalogo[].metragem`, que e o mapa de formula por largura de rolo, continua com esse nome:
// ele e da familia de ofertas que este esqueleto serve, e o desenho aceitou esse risco por escrito
// na secao 14.)
//
// `valor` vem null quando o resultado esta travado ou quando a escolha ainda e "nao-sei": nesse
// caso `por_opcao` traz um numero por opcao, porque chutar uma e inventar numero.
function resultado(estado) {
  var premissas = [], falta = [];
  var travando = travas(estado, "resultado");
  if (travando.length) {
    for (var i = 0; i < travando.length; i++) {
      falta = falta.concat(travando[i].falta && travando[i].falta.length
                           ? travando[i].falta : [travando[i].mensagem]);
    }
    return vazioDoResultado(estado, premissas, falta);
  }
  var modelo = modeloEscolhido(estado);
  if (!modelo || !modelo.metragem) {
    return vazioDoResultado(estado, premissas, falta);
  }
  var largura = estado.valores.largura;
  if (largura === "nao-sei") {
    var e = entradaDe(estado.motor, "largura");
    var opcoes = ((e && e.opcoes) || []).filter(function (o) { return o !== "nao-sei"; });
    var por = {};
    for (var j = 0; j < opcoes.length; j++) {
      por[opcoes[j]] = umaLargura(estado, modelo, opcoes[j], premissas).valor_m;
    }
    premissas.push({ texto: "a largura do rolo ainda não é conhecida: as larguras aparecem todas",
                     fonte: "T-10" });
    return { valor: null, unidade: unidadeDe(estado), coluna_usada: null,
             por_opcao: por, premissas: premissas, falta: [] };
  }
  var u = umaLargura(estado, modelo, largura, premissas);
  return { valor: u.valor_m, unidade: unidadeDe(estado), coluna_usada: u.coluna,
           por_opcao: {}, premissas: premissas, falta: [] };
}

// --- o custo -----------------------------------------------------------------------------------
//
// O BLOQUEIO 8 do motor.md trava SO o total do custo: a ficha sai, com o bloco de custo dizendo o
// que falta. Um total que omite um item seria um numero falso, e trancar a ficha por causa de um
// preco trancaria a costureira fora do proprio documento. Por isso `custo` devolve total null com a
// lista do que falta, em vez de levantar erro ou chutar zero.
//
// Cada aviamento do catalogo e {id, rotulo, quantidade, unidade, fonte}. O preco de cada item sai
// da entrada `preco_<id>`; `fora_do_custo` e a lista de ids que ela decidiu nao contar.

function precoDe(estado, id) {
  var v = estado.valores["preco_" + id];
  if (v === undefined || v === null || v === A_DEFINIR || v === "") return null;
  var n = Number(v);
  return isFinite(n) && n > 0 ? n : null;
}

function foraDoCusto(estado) {
  var v = estado.valores.fora_do_custo;
  return Array.isArray(v) ? v : [];
}

// {itens, falta}: os itens que entram no total e o que impede o total de sair.
function itensDoCusto(estado) {
  var modelo = modeloEscolhido(estado);
  // Sem modelo escolhido nao ha itens, e "nenhum item" somaria zero. Zero e um total falso: a
  // costureira leria "custo do material: 0,00" numa ficha que ainda nao sabe o que vai ser feito.
  //
  // Mas isto e ESPERA, nao falta. Quem cobra a escolha do modelo e o bloqueio do modelo, que ja
  // esta na tela dizendo o que fazer; o custo repetir a cobranca poria dois blocos vermelhos para
  // uma coisa so, e o segundo falaria de preco quando nenhum preco falta.
  if (!modelo) return { itens: [], falta: [], esperando: true };
  var fora = foraDoCusto(estado);
  var itens = [], falta = [], esperando = false;
  if (fora.indexOf("tecido") < 0) {
    var r = resultado(estado);
    var preco = precoDe(estado, "tecido");
    if (r.valor === null) {
      // o numero esta preso em outro bloqueio, que e quem diz o que falta: aqui so se espera
      esperando = true;
    } else if (preco === null) {
      falta.push("tecido: falta o preço por metro");
    } else {
      itens.push({ id: "tecido", rotulo: "Tecido", quantidade: r.valor, unidade: r.unidade,
                   preco: preco, subtotal: Math.round(r.valor * preco * 100) / 100,
                   fonte: modelo.fonte });
    }
  }
  var av = modelo.aviamentos || [];
  for (var i = 0; i < av.length; i++) {
    var a = av[i];
    if (fora.indexOf(a.id) >= 0) continue;
    var p = precoDe(estado, a.id);
    var q = typeof a.quantidade === "number" ? a.quantidade : null;
    if (q === null) {
      falta.push(a.id + ": falta a quantidade");
    } else if (p === null) {
      falta.push(a.id + ": falta o preço");
    } else {
      itens.push({ id: a.id, rotulo: a.rotulo || a.id, quantidade: q, unidade: a.unidade || "un",
                   preco: p, subtotal: Math.round(q * p * 100) / 100, fonte: a.fonte });
    }
  }
  return { itens: itens, falta: falta, esperando: esperando };
}

// {total, itens, falta, texto}. `total` vem null quando falta alguma coisa, e `texto` e a frase que
// a ficha mostra no lugar do numero.
function custo(estado) {
  var r = itensDoCusto(estado);
  if (r.falta.length) {
    return { total: null, itens: r.itens, falta: r.falta, esperando: false,
             texto: "custo não calculado: falta " + r.falta.join("; ") };
  }
  // Espera nao e erro, e nao sai em vermelho: o bloqueio que segura o numero ja esta na tela com
  // o toque que o resolve. Uma segunda frase sobre custo so assustaria sem dizer nada novo.
  if (r.esperando) {
    return { total: null, itens: r.itens, falta: [], esperando: true,
             texto: "o custo sai junto com o número" };
  }
  var total = 0;
  for (var i = 0; i < r.itens.length; i++) total += r.itens[i].subtotal;
  total = Math.round(total * 100) / 100;
  return { total: total, itens: r.itens, falta: [], esperando: false,
           texto: "custo estimado do material: " + total.toFixed(2) };
}

// --- os avisos ---------------------------------------------------------------------------------
//
// Aviso nao bloqueia: sai na ficha interna, ao lado do numero, e a emissao continua livre. E a
// diferenca entre "isto esta errado" (bloqueio) e "repare nisto" (aviso), e misturar os dois faria
// a costureira parar de ler os dois.
function avisos(estado) {
  var saida = [];
  var lista = estado.motor.avisos || [];
  for (var i = 0; i < lista.length; i++) {
    var a = lista[i];
    if (!avaliar(a.quando, estado)) continue;
    saida.push({ id: a.id, texto: a.texto, fonte: a.fonte });
  }
  return saida;
}

// --- as secoes ---------------------------------------------------------------------------------
//
// Uma secao, uma tela do app. Esta pergunta e sobre o motor, nao sobre a tela, e por isso ela mora
// aqui, onde o node a prova; no `app.js` nenhum caso a alcancaria, porque la so ha DOM.
//
// Sem secao declarada, uma secao sem nome com tudo dentro: o app desenha uma tela so e esconde os
// passos. O validador do `motor.json` ja garantiu que ou todas as entradas declaram, ou nenhuma, e
// que as de uma secao ficam juntas, entao aqui nao ha o que consertar, so o que agrupar.
function secoes(motor) {
  var fora = [], indice = {}, saida = [];
  var lista = (motor && motor.entradas) || [];
  for (var i = 0; i < lista.length; i++) {
    var nome = lista[i].secao || "";
    if (!nome) { fora.push(lista[i]); continue; }
    if (!(nome in indice)) {
      indice[nome] = saida.length;
      saida.push({ nome: nome, entradas: [] });
    }
    saida[indice[nome]].entradas.push(lista[i]);
  }
  // zero telas nao existe: o app desenharia um nada, e o resultado sumiria junto
  if (fora.length || !saida.length) saida.push({ nome: "", entradas: fora });
  return saida;
}

// --- a pergunta que abre e fecha ---------------------------------------------------------------
//
// A Arvore de um motor.md tem uma coluna inteira de "abre / fecha": decote so no vestido, ziper so
// nos modelos que tem, medida so a que o modelo usa. Duas regras cobrem ela:
//
// - a medida aparece quando o modelo escolhido a usa. A lista e o `medidas` do catalogo, a mesma
//   que o BLOQUEIO 4 ja le; duas listas para a mesma coisa sairiam do ar uma da outra na primeira
//   edicao. Sem modelo escolhido, nenhuma medida aparece, que e a ordem da propria Arvore;
// - qualquer outra pergunta pode trazer `mostrar_quando`, uma condicao do mesmo vocabulario dos
//   bloqueios. Sem ela, a pergunta aparece sempre.
//
// O valor de uma pergunta escondida fica guardado: quem escolheu vestido, respondeu o decote e
// voltou para saia acha o decote como deixou, se voltar ao vestido.
function ehMedidaDeAlgumModelo(motor, id) {
  var lista = motor.catalogo || [];
  for (var i = 0; i < lista.length; i++) {
    if ((lista[i].medidas || []).indexOf(id) >= 0) return true;
  }
  return false;
}

// Um `mostrar_quando` pode perguntar por outra entrada, e duas entradas que se escondem uma pela
// outra fariam a conta girar sem fim no navegador. Entao uma pergunta que ja esta sendo avaliada
// conta como visivel, e o ciclo para: o pior caso vira uma pergunta a mais na tela, nunca um
// travamento. O validador do motor.json e quem reclama do ciclo, antes de o app existir.
var emCurso = {};

function visivel(estado, entrada) {
  if (emCurso[entrada.id]) return true;
  if (entrada.mostrar_quando) {
    emCurso[entrada.id] = true;
    var abre;
    try {
      abre = avaliar(entrada.mostrar_quando, estado);
    } finally {
      delete emCurso[entrada.id];
    }
    if (!abre) return false;
  }
  if (entrada.tipo === "medida" && ehMedidaDeAlgumModelo(estado.motor, entrada.id)) {
    var m = modeloEscolhido(estado);
    return !!m && (m.medidas || []).indexOf(entrada.id) >= 0;
  }
  return true;
}

function perguntas(estado) {
  var lista = estado.motor.entradas || [], saida = [];
  for (var i = 0; i < lista.length; i++) if (visivel(estado, lista[i])) saida.push(lista[i]);
  return saida;
}

// As telas como o app as desenha: as secoes sem nenhuma pergunta visivel somem, senao a lateral
// mostraria um passo que abre num cartao vazio.
function telas(estado) {
  var vistas = {}, saida = [];
  perguntas(estado).forEach(function (e) { vistas[e.id] = true; });
  secoes(estado.motor).forEach(function (s) {
    var dentro = s.entradas.filter(function (e) { return vistas[e.id]; });
    if (dentro.length) saida.push({ nome: s.nome, entradas: dentro });
  });
  return saida.length ? saida : [{ nome: "", entradas: [] }];
}

var API = { A_DEFINIR: A_DEFINIR, criar: criar, responder: responder, bloqueios: bloqueios,
            pode: pode, travas: travas, vazio: vazio, modeloEscolhido: modeloEscolhido,
            medidasFaltando: medidasFaltando, resultado: resultado,
            avaliarFormula: avaliarFormula, arredondar: arredondar, custo: custo, avisos: avisos, secoes: secoes,
            visivel: visivel, perguntas: perguntas, telas: telas };

if (typeof module !== "undefined" && module.exports) module.exports = API;
else globalThis.Motor = API;
