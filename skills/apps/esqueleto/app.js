// A tela do app: clona os pedaços do template e os preenche. Não cria marcação e não calcula.
//
// Duas regras que este arquivo obedece, e que um teste do repo cobra:
//
// 1. Nenhum número sai daqui. Tudo vem do `motor.js`, que é provado pelos casos do `motor.md` da
//    oferta. Cálculo na tela não passaria por caso nenhum.
// 2. Nenhuma marcação sai daqui. Cada pedaço visível é um `<template data-slot="...">` do template
//    escolhido. Trocar de template é trocar aquela pasta, sem tocar neste arquivo.
//
// Os dados dela ficam no `localStorage` do aparelho e não saem dele. Os dois botões da lateral são
// o que resolve troca de telefone e navegador limpo, sem conta, sem email e sem servidor.
"use strict";

(function () {
  var CHAVE = "lt-app";
  var motor = null, textos = null, estado = null, passo = 0, icones = {};
  var naoGuarda = false;

  // ---- os pedaços do template --------------------------------------------------------------
  function slot(nome) {
    var t = document.querySelector('template[data-slot="' + nome + '"]');
    if (!t || !t.content.firstElementChild) {
      throw new Error('o template nao tem o pedaco "' + nome + '"');
    }
    return t.content.firstElementChild.cloneNode(true);
  }

  function gancho(el, nome) {
    var sel = "[data-" + nome + "]";
    return el.matches && el.matches(sel) ? el : el.querySelector(sel);
  }

  // Preenche um gancho com texto. Texto vazio esconde o gancho, em vez de deixar um espaço morto.
  function por(el, nome, texto) {
    var x = gancho(el, nome);
    if (!x) return null;
    x.textContent = texto === null || texto === undefined ? "" : String(texto);
    x.hidden = !x.textContent;
    return x;
  }

  function casca(nome) { return document.querySelector("[data-slot-" + nome + "]"); }

  function limpar(el) { while (el && el.firstChild) el.removeChild(el.firstChild); }

  function t(chave, padrao) { return (textos && textos[chave]) || padrao || ""; }

  // ---- guardar e devolver -------------------------------------------------------------------
  function guardar() {
    try {
      localStorage.setItem(CHAVE, JSON.stringify({ valores: estado.valores, em: Date.now() }));
    } catch (ex) {
      // Navegador em aba anonima ou com dados do site bloqueados. O app continua funcionando, mas
      // ela precisa saber que nada esta sendo lembrado: senao preenche a ficha inteira no celular,
      // fecha a aba e perde tudo sem nunca ter sido avisada.
      naoGuarda = true;
      var nota = casca("nota-dados");
      if (nota) nota.textContent = t("nao_estou_guardando");
    }
  }

  function carregarGuardado() {
    try {
      var cru = localStorage.getItem(CHAVE);
      return cru ? (JSON.parse(cru).valores || null) : null;
    } catch (ex) { return null; }
  }

  // ---- responder ----------------------------------------------------------------------------
  function responder(id, valor) {
    try {
      estado = Motor.responder(estado, id, valor);
    } catch (ex) {
      // Daqui para baixo e erro NOSSO, nao dela: a tela so manda valor que o motor aceita, e o
      // numero ruim ja foi barrado antes de chegar aqui. Entao isto nao vira recado na tela; vai
      // para o console, onde quem monta o app ve, e a resposta anterior fica como estava.
      if (window.console && console.error) {
        console.error("o app mandou um valor que o motor recusou:", id, valor, ex);
      }
      return;
    }
    guardar();
    desenhar();
  }

  // ---- um controle --------------------------------------------------------------------------
  // Ate 5 opcoes vira pilula, que e 1 toque, e e isso que o motor.md cobra na contagem dos toques.
  // Acima disso vira select, como no wizard do painel: 12 pilulas na tela sao uma parede.
  function pedacoDe(e) {
    if (e.tipo !== "opcao") return "campo-" + e.tipo;
    if (e.estilo === "pilula") return "campo-opcao";
    if (e.estilo === "lista") return "campo-selecao";
    return (e.opcoes || []).length > 5 ? "campo-selecao" : "campo-opcao";
  }

  function controle(e) {
    var caixa = slot(pedacoDe(e));
    por(caixa, "rotulo", e.rotulo);
    por(caixa, "ajuda", e.ajuda);
    por(caixa, "fonte", e.fonte);
    var valor = estado.valores[e.id];
    var respondido = valor !== Motor.A_DEFINIR && valor !== "" && valor !== null &&
                     valor !== undefined;

    if (e.tipo === "opcao" && caixa.querySelector("[data-campo]")) {
      // caiu no select: muita opcao vira parede de pilula
      var sel = gancho(caixa, "campo");
      // A lista SEMPRE abre com uma opcao vazia escrita. Sem ela o navegador mostra a primeira
      // opcao da lista como se fosse a resposta: a tela dizia "saia-reta" enquanto o motor tinha
      // `a definir`, e o app cobrava uma resposta que a pessoa ja via na tela.
      var vazia = slot("opcao-select");
      vazia.value = "";
      vazia.textContent = t("escolha_vazia");
      vazia.selected = !respondido;
      sel.appendChild(vazia);
      (e.opcoes || []).forEach(function (o) {
        var op = slot("opcao-select");
        op.value = String(o);
        op.textContent = String(o);
        if (valor === o) op.selected = true;
        sel.appendChild(op);
      });
      // Voltar para a opcao vazia e desfazer a resposta, igual a esvaziar um campo de texto.
      sel.onchange = function () {
        responder(e.id, sel.value === "" ? Motor.A_DEFINIR : sel.value);
      };
      return caixa;
    }

    if (e.tipo === "opcao") {
      var onde = gancho(caixa, "opcoes");
      (e.opcoes || []).forEach(function (o) {
        var b = slot("opcao");
        var alvo = gancho(b, "valor") || b;
        alvo.textContent = String(o);
        if (valor === o) alvo.classList.add("lt-opcao-escolhida");
        alvo.setAttribute("aria-pressed", String(valor === o));
        alvo.onclick = function () { responder(e.id, o); };
        onde.appendChild(b);
      });
      return caixa;
    }

    if (e.tipo === "lista") {
      var marcadas = Array.isArray(valor) ? valor : [];
      var lista = gancho(caixa, "opcoes");
      (e.opcoes || []).forEach(function (o) {
        var linha = slot("marcavel");
        var c = gancho(linha, "campo");
        var rot = gancho(linha, "valor");
        if (rot) rot.textContent = String(o);
        c.checked = marcadas.indexOf(o) >= 0;
        c.onchange = function () {
          var novas = marcadas.filter(function (x) { return x !== o; });
          if (c.checked) novas = novas.concat([o]);
          responder(e.id, novas);
        };
        lista.appendChild(linha);
      });
      return caixa;
    }

    var campo = gancho(caixa, "campo");
    var erro = gancho(caixa, "erro");
    if (respondido) campo.value = valor;
    if (e.tipo === "medida") por(caixa, "unidade", e.unidade || "cm");
    campo.onchange = function () {
      var v = campo.value;
      if (erro) { erro.textContent = ""; erro.hidden = true; }
      if (v === "") return responder(e.id, Motor.A_DEFINIR);
      if (e.tipo === "medida" || e.tipo === "preco") {
        // O motor recusa medida que nao seja maior que zero, e recusaria com uma excecao. Antes
        // ela morria numa nota de rodape do lado dos botoes de dados: quem digitou "0" na cintura
        // nao via recado nenhum, o campo ficava com o zero escrito e o motor ficava sem resposta.
        // Entao o numero ruim nem chega ao motor: o recado sai AQUI, embaixo do campo.
        var n = Number(v);
        var ruim = !isFinite(n) || (e.tipo === "medida" ? n <= 0 : n < 0);
        if (ruim) {
          if (erro) {
            erro.textContent = t(e.tipo === "medida" ? "medida_invalida" : "preco_invalido");
            erro.hidden = false;
          }
          return;
        }
        return responder(e.id, n);
      }
      responder(e.id, v);
    };
    return caixa;
  }

  // ---- as telas ------------------------------------------------------------------------------
  // Uma seção do motor, uma tela. Quem corta é o `Motor.telas`, provado pelo node; aqui só se
  // desenha o que ele devolveu, e o nome do passo vem de lá, da mesma fonte de onde vem toda
  // palavra visível do motor.

  // O icone de cada passo: o nome vem do textos.json e o caminho do icones.json do template.
  function iconeDoGrupo(i) {
    var nomes = (textos && textos.icones) || [];
    var chave = nomes[i];
    return chave && icones[chave] ? icones[chave] : null;
  }

  function nomeDaTela(gs, i) { return (gs[i] || {}).nome || ""; }

  // ---- desenhar -----------------------------------------------------------------------------
  function desenharPassos(gs) {
    // Uma seção só é uma tela só: a lateral de passos e a barra sairiam dizendo "Passo 1 de 1",
    // que é informação nenhuma ocupando a lateral inteira. Então elas não aparecem, e a pessoa vê
    // um rolo único com o resultado ao lado, visível enquanto ela digita.
    var umaTela = gs.length < 2;
    // esconde a LATERAL inteira, nao so os passos dentro dela: ela nao guarda mais nada, entao o
    // que sobraria e uma faixa escura vazia do lado das perguntas
    var lado = casca("lateral"), moldura = casca("bloco-barra");
    if (lado) lado.hidden = umaTela;
    // Sem lateral a logo encostada na esquerda fica orfa: nao ha coluna nenhuma embaixo dela para
    // se alinhar, e ela parece empurrada para o canto. Com uma tela so ela vai para o meio da
    // barra, com a instrucao embaixo. No telefone isso vale sempre, porque la a lateral nunca
    // aparece, e quem cuida disso e a media query do extra.css.
    var topo = casca("topo");
    if (topo) topo.classList.toggle("lt-topo-centrado", umaTela);
    if (moldura) moldura.hidden = umaTela;
    if (umaTela) return;

    var nav = casca("passos");
    limpar(nav);
    gs.forEach(function (_, i) {
      var b = slot("passo");
      var alvo = gancho(b, "passo") || b;
      var nome = gancho(b, "nome");
      if (nome) nome.textContent = nomeDaTela(gs, i);
      else alvo.textContent = nomeDaTela(gs, i);
      var lugar = gancho(b, "icone-aqui");
      var caminho = iconeDoGrupo(i);
      if (lugar && caminho) {
        var svg = slot("icone");
        gancho(svg, "caminho").setAttribute("d", caminho);
        lugar.appendChild(svg);
      }
      if (i === passo) alvo.classList.add("lt-passo-atual");
      alvo.setAttribute("aria-current", String(i === passo));
      alvo.onclick = function () { passo = i; desenhar(); };
      nav.appendChild(b);
    });

    var barra = casca("barra");
    limpar(barra);
    gs.forEach(function (_, i) {
      var p = slot("barra-passo");
      var alvo = gancho(p, "feito") || p;
      if (i <= passo) alvo.classList.add("lt-barra-feita");
      barra.appendChild(p);
    });

    casca("passo-de").textContent = t("passo_de", "Passo") + " " + (passo + 1) + " " +
                                    t("de", "de") + " " + gs.length;
    casca("passo-nome").textContent = nomeDaTela(gs, passo);
  }

  function desenharResultado() {
    var travas = Motor.bloqueios(estado);
    var r = Motor.resultado(estado);
    var c = Motor.custo(estado);
    var avisos = Motor.avisos(estado);

    var ondeTravas = casca("travas");
    limpar(ondeTravas);
    travas.forEach(function (b) {
      var linha = slot("trava");
      por(linha, "texto", b.mensagem);
      por(linha, "resolve", b.resolve_com);
      var falta = gancho(linha, "falta");
      if (falta) {
        (b.falta || []).forEach(function (f) {
          var li = slot("linha-falta");
          por(li, "texto", f);
          falta.appendChild(li);
        });
      }
      ondeTravas.appendChild(linha);
    });

    casca("rotulo-resultado").textContent =
      (motor.saida && motor.saida.rotulo_principal) || t("resultado", "Resultado");
    var numero = casca("numero");
    var porOpcao = casca("por-opcao");
    limpar(porOpcao);
    var temUm = r.valor !== null;
    numero.textContent = temUm ? r.valor.toFixed(2) + " " + r.unidade : "";
    numero.hidden = !temUm;
    var opcoes = Object.keys(r.por_opcao || {});
    opcoes.forEach(function (o) {
      var l = slot("linha-opcao");
      por(l, "rotulo", o);
      por(l, "valor", r.por_opcao[o].toFixed(2) + " " + r.unidade);
      porOpcao.appendChild(l);
    });
    var semNumero = casca("sem-numero");
    semNumero.textContent = t("sem_numero", "");
    semNumero.hidden = temUm || opcoes.length > 0;

    casca("rotulo-custo").textContent = t("custo", "Custo");
    var itens = casca("itens-custo");
    limpar(itens);
    c.itens.forEach(function (i) {
      var l = slot("item-custo");
      por(l, "rotulo", i.rotulo + " (" + i.quantidade + " " + i.unidade + ")");
      por(l, "valor", i.subtotal.toFixed(2));
      itens.appendChild(l);
    });
    casca("texto-custo").textContent = c.texto;

    var ondeAvisos = casca("avisos");
    limpar(ondeAvisos);
    avisos.forEach(function (a) {
      var p = slot("aviso");
      por(p, "texto", a.texto + " (" + a.fonte + ")");
      ondeAvisos.appendChild(p);
    });

    var ondePremissas = casca("premissas");
    limpar(ondePremissas);
    (r.premissas || []).forEach(function (p) {
      var l = slot("premissa");
      por(l, "texto", p.texto + " (" + p.fonte + ")");
      ondePremissas.appendChild(l);
    });

    // ---- o resumo da barra do telefone ------------------------------------------------
    // Ela ve esta linha o tempo todo enquanto responde, entao ela carrega o que importa agora: o
    // numero quando ja ha numero, e senao o primeiro bloqueio, que e o proximo passo dela.
    var resumoRotulo = casca("resumo-rotulo");
    var resumoValor = casca("resumo-valor");
    if (resumoRotulo && resumoValor) {
      if (temUm) {
        resumoRotulo.textContent = casca("rotulo-resultado").textContent;
        resumoValor.textContent = numero.textContent;
      } else {
        resumoRotulo.textContent =
          t("falta", "") + (travas.length > 1 ? " (" + travas.length + ")" : "");
        resumoValor.textContent = travas.length ? travas[0].mensagem : t("sem_numero", "");
      }
    }

    var b = casca("emitir");
    b.textContent = t("emitir", "Emitir");
    b.disabled = !Motor.pode(estado, "emissao");
    b.onclick = function () { Emitir.emitir(estado, motor, textos); };
  }

  function desenhar() {
    var gs = Motor.telas(estado);
    if (passo >= gs.length) passo = Math.max(0, gs.length - 1);
    desenharPassos(gs);

    var onde = casca("perguntas");
    limpar(onde);
    var cartao = slot("grupo");
    por(cartao, "titulo", nomeDaTela(gs, passo));
    var campos = gancho(cartao, "campos");
    // campo curto entra de dois em dois, como no wizard do painel; campo largo ocupa a linha
    var curto = { medida: 1, preco: 1, data: 1 };
    var fila = ((gs[passo] || {}).entradas || []).slice();
    while (fila.length) {
      var e = fila.shift();
      if (curto[e.tipo] && fila.length && curto[fila[0].tipo]) {
        var par = slot("par");
        par.appendChild(controle(e));
        par.appendChild(controle(fila.shift()));
        campos.appendChild(par);
      } else {
        campos.appendChild(controle(e));
      }
    }
    onde.appendChild(cartao);

    desenharResultado();
  }

  // ---- o começo -----------------------------------------------------------------------------
  function pegar(nome, obrigatorio) {
    return fetch(nome).then(function (r) {
      if (!r.ok) throw new Error("nao achei " + nome);
      return r.json();
    }).catch(function (ex) {
      if (obrigatorio) throw ex;
      return {};
    });
  }

  function comecar() {
    Promise.all([pegar("motor.json", true), pegar("textos.json", false),
                 pegar("tema.json", false), pegar("icones.json", false)])
      .then(function (r) {
        motor = r[0];
        textos = r[1];
        icones = (r[3] || {}).icones || {};
        var tema = r[2] || {};
        Object.keys(tema).forEach(function (k) {
          document.documentElement.style.setProperty("--" + k, tema[k]);
        });

        document.title = motor.nome;
        casca("titulo").textContent = motor.nome;
        // O subtitulo diz ONDE o resultado sai, e isso muda com a tela: ao lado no
        // computador, na barra de baixo no telefone. Dizer "ao lado" para quem abriu no celular
        // e o app mentindo na primeira linha que ela le.
        var largo = window.matchMedia("(min-width: 1024px)");
        var porSubtitulo = function () {
          casca("subtitulo").textContent = largo.matches
            ? t("subtitulo", "")
            : t("subtitulo_celular", t("subtitulo", ""));
        };
        porSubtitulo();
        if (largo.addEventListener) largo.addEventListener("change", porSubtitulo);
        casca("rotulo-passos").textContent = t("rotulo_passos", "Passos");
        casca("nunca").textContent = (motor.nunca || []).join(" ");
        if (!naoGuarda) casca("nota-dados").textContent = t("nota_dados", "");
        // A logo de uma oferta e um wordmark: ela ja e o nome do app desenhado. Entao, quando
        // ela existe, o titulo ao lado sai da vista (nao do documento: ele continua sendo o <h1>
        // e o que um leitor de tela anuncia, e o nome vai junto no alt da imagem). Sem logo, o
        // nome escrito e o que identifica o app, e fica visivel.
        var logo = casca("logo");
        var tituloVisivel = !(logo && tema.logo);
        if (logo && tema.logo) {
          logo.src = tema.logo;
          logo.alt = motor.nome;
        } else if (logo) {
          logo.hidden = true;
        }
        casca("titulo").classList.toggle("lt-so-leitor", !tituloVisivel);

        estado = Motor.criar(motor);
        var guardados = carregarGuardado();
        if (guardados) {
          Object.keys(estado.valores).forEach(function (id) {
            if (Object.prototype.hasOwnProperty.call(guardados, id)) {
              estado.valores[id] = guardados[id];
            }
          });
        }

        var abrir = casca("abrir-resultado");
        if (abrir) {
          casca("abrir-rotulo").textContent = t("ver_resultado");
          abrir.onclick = function () {
            var painel = casca("resultado");
            var estavaAberto = painel.hasAttribute("data-aberto");
            if (estavaAberto) painel.removeAttribute("data-aberto");
            else painel.setAttribute("data-aberto", "");
            casca("abrir-rotulo").textContent =
              estavaAberto ? t("ver_resultado") : t("fechar");
          };
        }

        desenhar();
      })
      .catch(function (ex) {
        // O caso real disto e o lead abrir o index.html direto do arquivo baixado: o navegador
        // bloqueia a leitura do motor.json e nada carrega. A frase crua da excecao ("nao achei
        // motor.json") nao diz a ela o que fazer, e e a unica coisa que ela veria na tela. O
        // recado ja esta escrito na marcacao, porque neste caso o textos.json tambem nao chegou.
        if (window.console && console.error) console.error(ex);
        var aviso = casca("falhou");
        if (aviso) {
          if (textos && textos.falhou_carregar) aviso.textContent = textos.falhou_carregar;
          aviso.hidden = false;
        }
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", comecar);
  } else {
    comecar();
  }
})();
