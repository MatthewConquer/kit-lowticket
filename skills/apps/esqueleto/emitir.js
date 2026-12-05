// A saida do app: a ficha em PDF e em PNG, escritas no proprio navegador.
//
// Sem servidor e sem biblioteca, por duas razoes. A primeira e que nada do que ela digita sai do
// aparelho: o documento nasce e morre ali, e nenhum nome de cliente passa por nos. A segunda e que
// um PDF de uma pagina com texto e 60 linhas de codigo, e trocar isso por uma dependencia de 300 KB
// seria pagar peso e atualizacao por nada.
//
// Limite consciente: o PDF usa Helvetica com WinAnsiEncoding, que cobre o portugues, o espanhol, o
// frances e o ingles, e nao cobre alfabeto fora do latim 1. Se um dia a casa vender para fora
// disso, aqui entra uma fonte embutida.
"use strict";

var Emitir = (function () {

  function escapar(s) {
    return String(s).replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
  }

  // O texto da ficha: a mesma lista que vai para o PDF e para o PNG, para os dois nunca divergirem.
  function linhas(estado, motor, textos) {
    function t(c, p) { return (textos && textos[c]) || p || c; }
    var m = Motor.resultado(estado);
    var c = Motor.custo(estado);
    var saida = [motor.nome, ""];

    (motor.saida && motor.saida.campos_obrigatorios || []).forEach(function (id) {
      var e = (motor.entradas || []).filter(function (x) { return x.id === id; })[0];
      saida.push((e ? e.rotulo : id) + ": " + String(estado.valores[id]));
    });
    saida.push("");

    saida.push(t("resultado", "Resultado"));
    if (m.valor !== null) {
      saida.push("  " + m.valor.toFixed(2) + " " + m.unidade);
    } else {
      Object.keys(m.por_opcao || {}).forEach(function (l) {
        saida.push("  " + l + " m: " + m.por_opcao[l].toFixed(2) + " " + m.unidade);
      });
    }
    saida.push("");

    saida.push(t("custo", "Custo do material"));
    c.itens.forEach(function (i) {
      saida.push("  " + i.rotulo + "  " + i.quantidade + " " + i.unidade +
                 "  x " + i.preco.toFixed(2) + "  = " + i.subtotal.toFixed(2));
    });
    saida.push("  " + c.texto);
    saida.push("");

    var avisos = Motor.avisos(estado);
    if (avisos.length) {
      saida.push(t("avisos", "Repare nisto"));
      avisos.forEach(function (a) { saida.push("  " + a.texto + " (" + a.fonte + ")"); });
      saida.push("");
    }

    if (m.premissas.length) {
      saida.push(t("premissas", "De onde saiu o numero"));
      m.premissas.forEach(function (p) { saida.push("  " + p.texto + " (" + p.fonte + ")"); });
      saida.push("");
    }

    (motor.nunca || []).forEach(function (n) { saida.push("* " + n); });
    return saida;
  }

  function pdf(lista) {
    var corpo = "BT /F1 10 Tf 40 800 Td 13 TL\n";
    lista.forEach(function (l) { corpo += "(" + escapar(l) + ") Tj T*\n"; });
    corpo += "ET";

    var objetos = [
      "<</Type/Catalog/Pages 2 0 R>>",
      "<</Type/Pages/Kids[3 0 R]/Count 1>>",
      "<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]" +
        "/Resources<</Font<</F1 5 0 R>>>>/Contents 4 0 R>>",
      "<</Length " + corpo.length + ">>stream\n" + corpo + "\nendstream",
      "<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"
    ];

    var texto = "%PDF-1.4\n";
    var posicoes = [];
    objetos.forEach(function (o, i) {
      posicoes.push(texto.length);
      texto += (i + 1) + " 0 obj" + o + "endobj\n";
    });
    var inicioXref = texto.length;
    texto += "xref\n0 " + (objetos.length + 1) + "\n0000000000 65535 f \n";
    posicoes.forEach(function (p) {
      texto += ("0000000000" + p).slice(-10) + " 00000 n \n";
    });
    texto += "trailer<</Size " + (objetos.length + 1) + "/Root 1 0 R>>\nstartxref\n" +
             inicioXref + "\n%%EOF";

    // Latin-1, que e o que o WinAnsiEncoding do PDF espera: UTF-8 aqui sairia com acento quebrado.
    var bytes = new Uint8Array(texto.length);
    for (var i = 0; i < texto.length; i++) bytes[i] = texto.charCodeAt(i) & 0xFF;
    return new Blob([bytes], { type: "application/pdf" });
  }

  function png(lista) {
    var altura = 60 + lista.length * 20;
    var tela = document.createElement("canvas");
    tela.width = 900;
    tela.height = Math.max(400, altura);
    var ct = tela.getContext("2d");
    var estilo = getComputedStyle(document.documentElement);
    ct.fillStyle = estilo.getPropertyValue("--fundo").trim() || "#0F110D";
    ct.fillRect(0, 0, tela.width, tela.height);
    ct.fillStyle = estilo.getPropertyValue("--texto").trim() || "#FFFFFF";
    ct.font = "16px sans-serif";
    lista.forEach(function (l, i) { ct.fillText(l, 30, 40 + i * 20); });
    return tela;
  }

  function baixar(blob, nome) {
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = nome;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  function emitir(estado, motor, textos) {
    if (!Motor.pode(estado, "emissao")) return false;
    var lista = linhas(estado, motor, textos);
    var formatos = (motor.saida && motor.saida.formatos) || ["pdf"];
    var base = (motor.nome || "ficha").toLowerCase().replace(/[^a-z0-9]+/g, "-");
    if (formatos.indexOf("pdf") >= 0) baixar(pdf(lista), base + ".pdf");
    if (formatos.indexOf("png") >= 0) {
      png(lista).toBlob(function (b) { baixar(b, base + ".png"); });
    }
    return true;
  }

  return { emitir: emitir, linhas: linhas, pdf: pdf };
})();

if (typeof module !== "undefined" && module.exports) module.exports = Emitir;
