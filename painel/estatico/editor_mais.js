/* Os controles que o motor ganhou em 18/11/2026 e que a tela nao expunha: enquadramento, velocidade
   e cor por bloco, keyframe de sobreposicao, legenda fina, corte por palavra e desfazer parcial.

   Mora separado do editor.js por tamanho, e so por isso: a previa continua desenhada la, num lugar
   so, e este arquivo fala com ela pelos dois ganchos que ela oferece (`extraProps`, que acrescenta
   controles ao painel de propriedades, e `pintar`, que desenha por cima do quadro).

   DUAS REGRAS GOVERNAM TUDO AQUI.

   1. NEUTRO E INDISTINGUIVEL DE AUSENTE. Abrir um painel e nao mexer em nada nao grava campo nenhum:
      cada controle so age quando o valor MUDA, e um valor que volta ao neutro APAGA o campo. Nao e
      capricho: a assinatura de um bloco leva os tres campos de imagem, e e por ela que o render
      decide o que reaproveitar e que a previa decide se o proxy daquele bloco ainda vale. Gravar
      "modo caber" em 13 blocos por causa de um painel aberto custaria o render inteiro outra vez
      (261 s e 268 s medidos ao vivo) e os 47 proxies (88 s so os blocos, 275 s com os takes).

   2. A MUDANCA QUE O NAVEGADOR FAZ NO DOCUMENTO E A OPERACAO QUE ELE ANOTA SAO A MESMA COISA. O
      salvar manda a foto E a lista de operacoes, e o motor so grava o registro (de onde sai o
      desfazer parcial) se reaplicar a lista sobre a versao anterior reproduzir a foto. Entao cada
      controle daqui faz no documento exatamente o que o `edicao_operar.aplicar` faria: normaliza do
      mesmo jeito, apaga o campo no neutro, e nao toca em `t` nem em `dur`. */
(function () {
  var API = window.LT_ED;
  if (!API) { return; }
  var D = API.D, doc = API.doc, leitura = API.leitura;
  var $ = function (id) { return document.getElementById(id); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); };
  var faixas = D.faixas || {}, tarjas = D.tarjas || {};
  var alinhamento = D.alinhamento || [], palavras = D.palavras || [];
  var camadas = (D.camadas || []).map(function (c) { return JSON.parse(JSON.stringify(c)); });
  var ajustes = JSON.parse(JSON.stringify(D.ajustes || []));
  var acoes = document.querySelector('.ed-acoes');
  var tkt = acoes ? acoes.dataset.ticket : '';
  var pasta = acoes ? acoes.dataset.pasta : '';
  var trava = leitura ? ' disabled' : '';
  var r3 = function (v) { return Math.round(parseFloat(v) * 1000) / 1000; };

  function pedir(campos) {
    if (!API.postar) { return Promise.resolve({ ok: false, erro: 'a tela ainda está carregando' }); }
    return API.postar(Object.assign({ id: tkt, pasta: pasta, _json: '1' }, campos));
  }
  function dizer(r, bom) {
    if (r.ok) { API.estadoTexto(esc(r.aviso || bom || 'pronto')); } else {
      API.recusar(r.erro, true);
      API.estadoTexto('nada foi gravado: ' + esc(r.erro), true);
    }
    return r.ok;
  }

  /* ================= 1, 2 e 3: enquadramento, velocidade e cor do bloco ================= */
  /* qual dos tres paineis esta aberto. Cada mexida redesenha o painel de propriedades inteiro (e o
     mesmo `props` do editor.js), e sem lembrar disto o painel FECHAVA a cada valor mudado: o
     operador abria Cor, mexia no brilho e tinha de abrir de novo para mexer no contraste. Visto na
     tela em 18/11/2026. */
  var abertos = { enquadramento: false, velocidade: false, cor: false };
  var ENQ = { modo: 'caber', foco: [0.5, 0.5], ampliacao: 1 };
  var CORP = faixas.cor_padrao || { brilho: 0, contraste: 1, saturacao: 1, temperatura: 6500 };

  function normEnq(v) {
    var out = { modo: v.modo || 'caber', foco: [r3(v.foco[0]), r3(v.foco[1])], ampliacao: r3(v.ampliacao) };
    var neutro = out.modo === ENQ.modo && out.foco[0] === 0.5 && out.foco[1] === 0.5 && out.ampliacao === 1;
    return neutro ? null : out;
  }
  function normCor(v) {
    var out = {}, neutro = true;
    Object.keys(CORP).forEach(function (k) {
      out[k] = k === 'temperatura' ? Math.round(parseFloat(v[k])) : r3(v[k]);
      if (out[k] !== CORP[k]) { neutro = false; }
    });
    return neutro ? null : out;
  }
  function valorDe(c, campo) {
    if (campo === 'enquadramento') { return c.enquadramento ? JSON.parse(JSON.stringify(c.enquadramento)) : JSON.parse(JSON.stringify(ENQ)); }
    if (campo === 'velocidade') { return c.velocidade || 1; }
    return Object.assign({}, CORP, c.cor || {});
  }
  function gravarCampo(c, campo, valor, op, outroMaterial) {
    /* o neutro APAGA o campo, do mesmo jeito que o `edicao_operar._definir`: voltar o enquadramento
       para `caber` devolve o bloco a assinatura que ele tinha, e o clipe do cache volta a servir */
    if (valor === null) { delete c[campo]; } else { c[campo] = valor; }
    /* QUAL DOS DOIS PROXIES A PREVIA PRECISA, e os dois casos sao diferentes. Medido na tela em
       18/11/2026, no c10 do criativo de teste (take IMG_3942.MOV, 1920x1080):

         o `_proxy/clip_10.mp4` tem 270x480, ou seja o bloco JA COMPOSTO em 9:16, com a tarja preta
         embutida nos pixels. Entao enquadrar por cima dele seria mentira: `encher` ampliaria a
         imagem COM as tarjas. Enquadramento precisa do material cru, o proxy do take;
         a velocidade tambem precisa dele, porque em 2x o bloco percorre o dobro de material e o
         clip_10.mp4 so tem o que coube na duracao;
         a cor, nao: ela multiplica os pixels que estiverem ali, e o clip ja composto serve.

       Invalidar os tres cegamente deixava o quadro PRETO quando o proxy do take nao existia, e nao
       invalidar nenhum mostrava o enquadramento aplicado sobre a tarja. Os dois foram vistos na
       tela, nesta ordem, e e por isso que esta decisao e por operacao. */
    if (outroMaterial) {
      c._refeito = true;
      API.validade[c.id] = false;
    }
    API.anotar(op);
    API.props(c.id);
    API.acordar();
  }

  function controlesDeImagem(c) {
    var enq = valorDe(c, 'enquadramento'), cor = valorDe(c, 'cor'), vel = valorDe(c, 'velocidade');
    var modos = (faixas.modos || ['caber', 'encher']).map(function (m) {
      return '<option value="' + m + '"' + (m === enq.modo ? ' selected' : '') + '>' + m + '</option>';
    }).join('');
    var cf = faixas.cor || {};
    var linhas = Object.keys(CORP).map(function (k) {
      var fx = cf[k] || [0, 2];
      var passo = k === 'temperatura' ? 100 : 0.05;
      return '<label>' + k + '<input type="number" class="edCor" data-k="' + k + '" step="' + passo +
        '" min="' + fx[0] + '" max="' + fx[1] + '" value="' + cor[k] + '"' + trava + '></label>';
    }).join('');
    var tarja = tarjas[c.id] ? '<div class="ed-tarja">⚠ <span>' + esc(tarjas[c.id]) + '</span></div>' : '';
    var vf = faixas.velocidade || [0.1, 10];
    var af = faixas.ampliacao || [1, 4];
    return '<details class="ed-fino" data-painel="enquadramento"' + (abertos.enquadramento ? ' open' : '') + '><summary><b>Enquadramento</b>' +
      (tarjas[c.id] ? ' ⚠' : (c.enquadramento ? ' ●' : '')) + '</summary>' + tarja +
      '<div class="ed-linha"><label>modo<select id="edEnqModo"' + trava + '>' + modos + '</select></label>' +
      '<label>foco x<input type="number" id="edEnqFx" step="0.05" min="0" max="1" value="' + enq.foco[0] + '"' + trava + '></label>' +
      '<label>foco y<input type="number" id="edEnqFy" step="0.05" min="0" max="1" value="' + enq.foco[1] + '"' + trava + '></label>' +
      '<label>ampliação<input type="number" id="edEnqZ" step="0.05" min="' + af[0] + '" max="' + af[1] + '" value="' + enq.ampliacao + '"' + trava + '></label></div>' +
      '<p class="pq"><code>caber</code> é o de hoje e põe tarja; <code>encher</code> recorta e preenche. ' +
      'O foco é relativo (0 a 1) e escolhe que parte da imagem sobra na tela.</p>' +
      '</details><details class="ed-fino" data-painel="velocidade"' + (abertos.velocidade ? ' open' : '') + '><summary><b>Velocidade</b>' +
      (c.velocidade ? ' ' + c.velocidade + '×' : '') + '</summary>' +
      '<div class="ed-linha"><label>fator<input type="number" id="edVel" step="0.05" min="' + vf[0] +
      '" max="' + vf[1] + '" value="' + vel + '"' + trava + '></label>' +
      '<span class="pq" id="edVelConta"></span></div>' +
      '<p class="pq">A duração do bloco no programa <b>não muda</b>: a borda dele é uma palavra. ' +
      'Em 0,5× ele mostra metade do material esticado nos mesmos segundos.</p>' +
      '</details><details class="ed-fino" data-painel="cor"' + (abertos.cor ? ' open' : '') + '><summary><b>Cor</b>' + (c.cor ? ' ●' : '') + '</summary>' +
      '<div class="ed-linha">' + linhas + '</div>' +
      '<div class="ed-linha"><button type="button" id="edCorZero"' + trava + '>neutralizar</button>' +
      '<span class="pq">brilho −1 a 1, contraste e saturação 0 a 3, temperatura em K</span></div>' +
      '<p class="ed-aprox">Na prévia a cor é aproximada (o canvas não tem filtro de temperatura): ' +
      'a verdade é a do render, que usa estes mesmos números.</p></details>';
  }

  function contaDaVelocidade(c, vel) {
    var o = c.origem || {};
    var gasto = (c.dur || 0) * (vel || 1);
    return 'come ' + gasto.toFixed(2) + ' s de take a partir de ' + (c.fonte_de || 0).toFixed(2) +
      ' s; o take tem ' + (o.dur_fonte || 0).toFixed(2) + ' s';
  }
  function cabeNoTake(c, vel) {
    /* a MESMA conta do `edicao_operar._cabe_no_take`, feita aqui para a recusa acender no instante
       em que o operador mexe no numero, e nao quatro minutos de render depois */
    var o = c.origem || {}, total = o.dur_fonte || 0;
    var gasto = (c.dur || 0) * (vel || 1);
    if (total && (c.fonte_de || 0) + gasto > total + 0.05) {
      return 'não cabe no take: em ' + vel + '× o bloco de ' + (c.dur || 0).toFixed(2) + ' s ' +
        contaDaVelocidade(c, vel) + '. A duração do bloco não muda com a velocidade: a borda dele é uma palavra.';
    }
    return '';
  }

  function ligarImagem(c) {
    document.querySelectorAll('#edPropsCorpo details[data-painel]').forEach(function (d) {
      d.addEventListener('toggle', function () { abertos[d.dataset.painel] = d.open; });
    });
    function lerEnq() {
      return { modo: $('edEnqModo').value, foco: [$('edEnqFx').value, $('edEnqFy').value], ampliacao: $('edEnqZ').value };
    }
    ['edEnqModo', 'edEnqFx', 'edEnqFy', 'edEnqZ'].forEach(function (id) {
      var el = $(id);
      if (!el) { return; }
      el.addEventListener('change', function () {
        var antes = JSON.stringify(c.enquadramento || null);
        var novo;
        try { novo = normEnq(lerEnq()); } catch (ex) { return; }
        if (JSON.stringify(novo) === antes) { return; }   // nada mudou: nada se grava
        var v = novo || JSON.parse(JSON.stringify(ENQ));
        gravarCampo(c, 'enquadramento', novo,
          { op: 'enquadrar', clipe: c.id, modo: v.modo, foco: v.foco, ampliacao: v.ampliacao }, true);
      });
    });
    var vel = $('edVel');
    if (vel) {
      $('edVelConta').textContent = contaDaVelocidade(c, c.velocidade || 1);
      vel.addEventListener('change', function () {
        var v = r3(vel.value);
        if (!(v > 0)) { vel.value = c.velocidade || 1; return; }
        if (v === (c.velocidade || 1)) { return; }
        var ruim = cabeNoTake(c, v);
        if (ruim) { API.recusar(ruim); vel.value = c.velocidade || 1; return; }
        gravarCampo(c, 'velocidade', v === 1 ? null : v,
          { op: 'definir_velocidade', clipe: c.id, velocidade: v }, true);
      });
    }
    function mexerCor(k, valor) {
      var atual = valorDe(c, 'cor');
      var pedido = Object.assign({}, atual);
      pedido[k] = valor;
      var novo = normCor(pedido);
      if (JSON.stringify(novo) === JSON.stringify(c.cor || null)) { return; }
      // o `corrigir_cor` acumula: a operacao fala SO do ajuste que mudou
      var so = {};
      so[k] = novo ? novo[k] : CORP[k];
      gravarCampo(c, 'cor', novo, { op: 'corrigir_cor', clipe: c.id, cor: so });
    }
    document.querySelectorAll('#edPropsCorpo .edCor').forEach(function (el) {
      el.addEventListener('change', function () { mexerCor(el.dataset.k, el.value); });
    });
    var zero = $('edCorZero');
    if (zero) {
      zero.addEventListener('click', function () {
        if (!c.cor) { return; }
        gravarCampo(c, 'cor', null, { op: 'corrigir_cor', clipe: c.id, cor: JSON.parse(JSON.stringify(CORP)) });
      });
    }
  }

  /* ================= 6: a legenda fina, palavra por palavra ================= */
  var palSel = null;
  function ajusteDe(i) {
    return ajustes.filter(function (a) { return a.palavra_grafia === i; })[0] || null;
  }
  function controlesDeLegenda(it) {
    var pr = it.palavras || [0, 0];
    var ws = alinhamento.slice(pr[0], pr[1]);
    if (!ws.length) { return '<div class="ed-fino"><b>Legenda fina</b><p class="pq">este bloco não traz as palavras da grafia: o alinhamento com a copy.txt não foi lido</p></div>'; }
    var botoes = ws.map(function (w, k) {
      var i = pr[0] + k, a = ajusteDe(i);
      return '<button type="button" class="edPal' + (i === palSel ? ' sel' : '') + '" data-i="' + i + '">' +
        esc(w.texto) + (a ? ' ●' : '') + '</button>';
    }).join('');
    var corpo = '';
    if (palSel !== null && palSel >= pr[0] && palSel < pr[1]) {
      var w = alinhamento[palSel] || {}, a = ajusteDe(palSel) || {};
      corpo = '<div class="ed-linha"><label>cor<input type="text" id="edAjCor" placeholder="#FF2200" value="' + esc(a.cor || '') + '"' + trava + '></label>' +
        '<label>tamanho %<input type="number" id="edAjTam" step="5" min="10" max="400" value="' + esc(a.tamanho || '') + '"' + trava + '></label>' +
        '<label>negrito<select id="edAjNeg"' + trava + '><option value="">não</option><option value="1"' + (a.negrito ? ' selected' : '') + '>sim</option></select></label></div>' +
        '<p class="pq">âncora: palavra <b>' + (w.i_tr === null || w.i_tr === undefined ? '—' : w.i_tr) +
        '</b> da transcrição, grafia <b>' + esc(w.ouvido || w.texto) + '</b>' +
        (w.ouvido && w.ouvido !== w.texto ? ' (a copy escreve “' + esc(w.texto) + '”: a âncora é o que o transcritor ouviu)' : '') +
        (w.i_tr === null || w.i_tr === undefined ? ' (o transcritor não ouviu esta palavra: não há onde ancorar)' : '') + '</p>' +
        '<div class="ed-linha"><button type="button" id="edAjOk" class="pr"' + trava + '>gravar o ajuste</button>' +
        (ajusteDe(palSel) ? '<button type="button" id="edAjTirar"' + trava + '>tirar</button>' : '') + '</div>';
    }
    return '<div class="ed-fino"><b>Legenda fina</b>' +
      '<p class="pq">O estilo vale para o bloco inteiro; aqui é a exceção de UMA palavra, ancorada no ' +
      'par (palavra da transcrição, grafia). Clique na palavra:</p>' +
      '<div class="ed-pal" id="edPalavras">' + botoes + '</div>' + corpo +
      '<p class="ed-aprox">O ajuste vai para o <code>legenda_ajustes.json</code> do criativo, no ' +
      'formato do <code>--ajustes</code>. O passo de legenda ainda não passa esse arquivo ao ' +
      'gerador: até lá o ajuste fica gravado e não aparece no vídeo.</p></div>';
  }
  function ligarLegenda() {
    document.querySelectorAll('#edPalavras .edPal').forEach(function (b) {
      b.addEventListener('click', function () {
        palSel = parseInt(b.dataset.i, 10);
        API.props(API.tl.getSelection()[0]);
      });
    });
    var ok = $('edAjOk');
    if (ok) {
      ok.addEventListener('click', function () {
        var novo = { palavra_grafia: palSel };
        if ($('edAjCor').value.trim()) { novo.cor = $('edAjCor').value.trim(); }
        if ($('edAjTam').value) { novo.tamanho = parseInt($('edAjTam').value, 10); }
        if ($('edAjNeg').value) { novo.negrito = true; }
        var fora = ajustes.filter(function (a) { return a.palavra_grafia !== palSel; });
        salvarAjustes(fora.concat([novo]));
      });
    }
    var tirar = $('edAjTirar');
    if (tirar) {
      tirar.addEventListener('click', function () {
        salvarAjustes(ajustes.filter(function (a) { return a.palavra_grafia !== palSel; }));
      });
    }
  }
  function salvarAjustes(lista) {
    pedir({ acao: 'edicao_ajustes', ajustes: JSON.stringify(lista) }).then(function (r) {
      if (dizer(r)) { ajustes = (r.dados && r.dados.ajustes) || lista; API.props(API.tl.getSelection()[0]); }
    });
  }

  /* ================= o gancho do painel de propriedades ================= */
  API.extraProps = function (id, box, c) {
    if (c) {
      box.insertAdjacentHTML('beforeend', controlesDeImagem(c));
      ligarImagem(c);
      return;
    }
    var it = API.itens.get(id);
    if (it && it.group === 'l1') {
      box.insertAdjacentHTML('beforeend', controlesDeLegenda(it));
      ligarLegenda();
    }
  };

  /* ================= 5: keyframe de sobreposicao ================= */
  var camSel = camadas.length ? 0 : -1;
  function valorEm(pontos, eixo, t, padrao) {
    var ps = pontos.filter(function (p) { return p[eixo] !== undefined && p[eixo] !== null; })
      .sort(function (a, b) { return a.t - b.t; });
    if (!ps.length) { return padrao; }
    if (t <= ps[0].t) { return ps[0][eixo]; }
    if (t >= ps[ps.length - 1].t) { return ps[ps.length - 1][eixo]; }
    for (var i = 0; i < ps.length - 1; i++) {
      if (t >= ps[i].t && t <= ps[i + 1].t) {
        var d = ps[i + 1].t - ps[i].t;
        return d <= 0 ? ps[i][eixo] : ps[i][eixo] + (ps[i + 1][eixo] - ps[i][eixo]) * (t - ps[i].t) / d;
      }
    }
    return padrao;
  }
  /* A previa NAO tem a imagem da camada (ela nasce no passo de render, no _render/formato), entao o
     que ela consegue mostrar e ONDE a camada esta naquele instante: um retangulo com o nome do tipo,
     no centro interpolado e no tamanho multiplicado pela escala. Fingir a camada seria pior que
     dizer o que falta. */
  API.pintar = function (ctx, t, tela) {
    camadas.forEach(function (cm, k) {
      if (!cm.movimento || !cm.movimento.length) { return; }
      if (t < cm.de || (cm.ate !== null && t > cm.ate)) { return; }
      var x = valorEm(cm.movimento, 'x', t, 0.5);
      var y = valorEm(cm.movimento, 'y', t, 0.5);
      var e = valorEm(cm.movimento, 'escala', t, 1);
      var w = tela.width * 0.3 * e, h = tela.height * 0.18 * e;
      ctx.save();
      ctx.strokeStyle = k === camSel ? '#C59BFF' : 'rgba(197,155,255,.45)';
      ctx.lineWidth = 3;
      ctx.setLineDash([9, 6]);
      ctx.strokeRect(x * tela.width - w / 2, y * tela.height - h / 2, w, h);
      ctx.setLineDash([]);
      ctx.fillStyle = '#C59BFF';
      ctx.font = '600 22px system-ui';
      ctx.textAlign = 'center';
      ctx.fillText(cm.tipo, x * tela.width, y * tela.height - h / 2 - 8);
      ctx.restore();
    });
  };
  function pontosHtml(cm) {
    if (!cm.movimento.length) { return '<p class="pq">nenhum ponto: a camada fica parada onde o formato a põe</p>'; }
    return cm.movimento.map(function (p, i) {
      return '<div class="ed-linha"><label>t (s)<input type="number" class="edPt" data-i="' + i +
        '" data-k="t" step="0.05" min="' + cm.de + '"' + (cm.ate === null ? '' : ' max="' + cm.ate + '"') +
        ' value="' + p.t + '"' + trava + '></label>' +
        ['x', 'y', 'escala'].map(function (eixo) {
          return '<label>' + eixo + '<input type="number" class="edPt" data-i="' + i + '" data-k="' + eixo +
            '" step="0.05" value="' + (p[eixo] === undefined ? '' : p[eixo]) + '"' + trava + '></label>';
        }).join('') +
        '<button type="button" class="edPtFora" data-i="' + i + '"' + trava + '>tirar</button></div>';
    }).join('');
  }
  function pintarCamadas() {
    var caixa = $('edAba-elementos');
    if (!caixa) { return; }
    if (!camadas.length) {
      caixa.innerHTML = '<div class="ed-take vazia">' + esc(D.sem_camadas || 'nenhuma camada de sobreposição neste criativo') + '</div>';
      return;
    }
    var cm = camadas[camSel];
    caixa.innerHTML = '<div class="ed-take">' + camadas.map(function (c, k) {
      return '<button type="button" class="edCam' + (k === camSel ? ' on' : '') + '" data-k="' + k + '">' +
        esc(c.tipo) + ' · ' + c.de.toFixed(1) + '–' + (c.ate === null ? 'fim' : c.ate.toFixed(1)) + ' s' +
        (c.movimento.length ? ' (' + c.movimento.length + ')' : '') + '</button>';
    }).join(' ') + '</div>' +
      '<div class="ed-fino"><b>Movimento de ' + esc(cm.tipo) + '</b>' +
      '<p class="pq">Pontos no tempo do vídeo, com interpolação linear entre eles. <code>x</code> e ' +
      '<code>y</code> são a fração da tela onde fica o <b>centro</b> da camada; <code>escala</code> ' +
      'multiplica o tamanho de hoje. A janela desta camada é ' + cm.de.toFixed(2) + ' s a ' +
      (cm.ate === null ? 'o fim' : cm.ate.toFixed(2) + ' s') + ': ponto fora dela é recusado.</p>' +
      pontosHtml(cm) +
      '<div class="ed-linha"><button type="button" id="edPtNovo"' + trava + '>ponto no instante atual</button>' +
      '<button type="button" id="edMovOk" class="pr"' + trava + '>gravar o movimento</button></div>' +
      '<p class="ed-aprox">A prévia não tem a imagem da camada (ela nasce no passo de render): o ' +
      'retângulo pontilhado mostra onde ela está naquele instante.</p></div>';
    document.querySelectorAll('#edAba-elementos .edCam').forEach(function (b) {
      b.addEventListener('click', function () { camSel = parseInt(b.dataset.k, 10); pintarCamadas(); API.acordar(); });
    });
    document.querySelectorAll('#edAba-elementos .edPt').forEach(function (el) {
      el.addEventListener('change', function () {
        var p = cm.movimento[parseInt(el.dataset.i, 10)];
        if (el.value === '') { delete p[el.dataset.k]; } else { p[el.dataset.k] = parseFloat(el.value); }
        pintarCamadas();
        API.acordar();
      });
    });
    document.querySelectorAll('#edAba-elementos .edPtFora').forEach(function (b) {
      b.addEventListener('click', function () {
        cm.movimento.splice(parseInt(b.dataset.i, 10), 1);
        pintarCamadas();
        API.acordar();
      });
    });
    var novo = $('edPtNovo');
    if (novo) {
      novo.addEventListener('click', function () {
        var t = Math.max(cm.de, Math.min(cm.ate === null ? API.agora() : cm.ate, API.agora()));
        cm.movimento.push({ t: Math.round(t * 1000) / 1000, x: 0.5, y: 0.5 });
        cm.movimento.sort(function (a, b) { return a.t - b.t; });
        pintarCamadas();
        API.acordar();
      });
    }
    var ok = $('edMovOk');
    if (ok) {
      ok.addEventListener('click', function () {
        var m = {};
        camadas.forEach(function (c) { if (c.movimento.length) { m['' + c.indice] = c.movimento; } });
        // a camada sem ponto entra como lista vazia, para apagar o movimento que ela tinha no disco
        camadas.forEach(function (c) { if (!c.movimento.length) { m['' + c.indice] = []; } });
        pedir({ acao: 'edicao_movimentos', movimentos: JSON.stringify(m) }).then(function (r) { dizer(r); });
      });
    }
  }

  /* ================= 4: o corte por palavra ================= */
  var ultimo = null;
  function nums() {
    var de = parseFloat($('edCorteDe').value), ate = parseFloat($('edCorteAte').value);
    var pde = parseInt($('edCortePde').value, 10), pate = parseInt($('edCortePate').value, 10);
    if (pde > 0 && pate > 0) { return { de_palavra: pde, ate_palavra: pate }; }
    if (de >= 0 && ate > de) { return { de: de, ate: ate }; }
    return null;
  }
  function verOCorte() {
    var iv = nums();
    if (!iv) { API.recusar('marque o intervalo: início e fim em segundos, ou os dois números de palavra'); return; }
    pedir({ acao: 'edicao_corte_previa', intervalos: JSON.stringify([iv]) }).then(function (r) {
      if (!r.ok) { ultimo = null; $('edCortePrevia').classList.remove('on'); dizer(r); return; }
      var p = r.dados;
      ultimo = p;
      $('edCorteConta').textContent = p.palavras.length + ' palavra(s) saem, ' + p.removido_s.toFixed(2) +
        ' s menos; a narração vai de ' + p.palavras_antes + ' para ' + p.palavras_depois + ' palavras' +
        (p.blocos.length ? '; encurta ' + p.blocos.join(', ') : '');
      $('edCorteFrase').textContent = '“' + p.texto + '”';
      $('edCorteLista').innerHTML = p.palavras.map(function (w) {
        return '<button type="button" disabled>' + w.i + ' ' + esc(w.texto) + '</button>';
      }).join('');
      $('edCortePrevia').classList.add('on');
      $('edCortePde').value = p.intervalos[0].de_palavra;
      $('edCortePate').value = p.intervalos[0].ate_palavra;
      API.estadoTexto('nada foi cortado ainda: confira as palavras e confirme');
    });
  }
  function ligarCorte() {
    if (!$('edCorte')) { return; }
    $('edCorteIni').addEventListener('click', function () { $('edCorteDe').value = API.agora().toFixed(2); $('edCortePde').value = ''; });
    $('edCorteFim').addEventListener('click', function () { $('edCorteAte').value = API.agora().toFixed(2); $('edCortePate').value = ''; });
    $('edCorteVer').addEventListener('click', verOCorte);
    $('edCorteOk').addEventListener('click', function () {
      if (!ultimo) { verOCorte(); return; }
      if (!window.confirm('Remover estas palavras da narração?\n\n' + ultimo.texto)) { return; }
      pedir({ acao: 'edicao_cortar', intervalos: JSON.stringify(ultimo.intervalos) }).then(function (r) {
        if (!dizer(r)) { return; }
        var d = r.dados || {};
        $('edCortePrevia').classList.remove('on');
        $('edCopyAviso').innerHTML = '<b>' + esc(d.aviso || '') + '</b>';
        $('edCopy').classList.add('on');
        API.estadoTexto(esc(r.aviso || '') + ' · <a href="javascript:location.reload()">recarregar a tela no eixo novo</a>');
      });
    });
    $('edCopyOk').addEventListener('click', function () {
      pedir({ acao: 'edicao_copy', copy: $('edCopyTexto').value }).then(function (r) { dizer(r); });
    });
  }

  /* ================= 7: desfazer uma operacao ================= */
  function ligarHistorico() {
    document.querySelectorAll('#edHistorico button[data-op]').forEach(function (b) {
      b.addEventListener('click', function () {
        var refazer = b.dataset.refazer === '1';
        b.disabled = true;
        API.estadoTexto('<span class="gira"></span> ' + (refazer ? 'refazendo' : 'desfazendo') + ' a operação ' + esc(b.dataset.op) + '...');
        pedir({ acao: refazer ? 'edicao_refazer' : 'edicao_desfazer', op: b.dataset.op }).then(function (r) {
          if (!dizer(r)) { b.disabled = false; return; }
          API.estadoTexto(esc(r.aviso || '') + ' · <a href="javascript:location.reload()">recarregar</a>');
        });
      });
    });
  }

  /* este arquivo carrega DEPOIS do editor.js, entao a API ja esta inteira aqui: nada de esperar */
  pintarCamadas();
  ligarCorte();
  ligarHistorico();
})();
