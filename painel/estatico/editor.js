/* O editor de criativos no navegador do operador. O servidor so manda o documento e os proxies:
   decodificar, desenhar e compor e trabalho da maquina dele.

   Tres regras aqui nao sao de gosto, sao a fisica do motor (ver painel/editor.py):
   - a borda de um bloco e uma palavra, entao redimensionar nao existe: a vis-timeline vem com
     updateTime=false e qualquer tentativa de pegar a borda acende a linha de recusa;
   - arrastar troca o CONTEUDO entre duas posicoes e nunca a janela de tempo;
   - a trilha de audio e a espinha: um bloco so, com a forma de onda, e nao se mexe.  */
(function () {
  var D = window.LT_TIMELINE;
  if (!D || !window.vis) { return; }
  var doc = D.doc, base = D.base || '';
  var leitura = !!D.leitura;
  /* {id do clipe: o proxy dele ainda corresponde ao conteudo}. Vem calculado do
     servidor (painel/editor.py), comparando a assinatura do clipe com a que o
     _proxy/_indice.json registrou. Ausencia e 'nao sei', e 'nao sei' e invalido: a
     previa cai para o proxy do take com o deslocamento certo, que e correto e so mais
     lento, em vez de mostrar com confianca um quadro que nao e mais o daquele bloco. */
  var validade = D.validade || {};
  /* A LISTA DE OPERACOES que este navegador fez desde a versao anterior, no formato que o
     `edicao_operar.aplicar` entende. Ela vai no POST do salvar junto da foto do documento: a foto
     continua sendo a verdade, e a lista e o que permite desfazer UMA operacao depois (o
     `edicao_historico` so grava o registro se reaplicar a lista sobre a versao anterior reproduzir
     a foto). Salvar sem ela encerra o historico dali para a frente, que e como o editor salvava
     ate 18/11/2026. */
  var ops = [];
  function anotar(lista) {
    (Array.isArray(lista) ? lista : [lista]).forEach(function (op) { if (op) { ops.push(op); } });
    mudou();
  }
  function opsDaTroca(de, para) {
    var cs = video.clipes || [];
    var i = -1, j = -1;
    cs.forEach(function (c, k) { if (c.id === de) { i = k; } if (c.id === para) { j = k; } });
    if (i < 0 || j < 0 || i === j) { return []; }
    var a = Math.min(i, j), b = Math.max(i, j);
    if (b - a === 1) { return [{ op: 'reordenar', de: b, para: a }]; }
    return [{ op: 'reordenar', de: b, para: a }, { op: 'reordenar', de: a + 1, para: b }];
  }
  /* o que o editor_mais.js usa: os controles novos moram la para este arquivo nao crescer sem fim,
     e a previa continua desenhada aqui, num lugar so */
  var API = window.LT_ED = {
    D: D, doc: doc, base: base, leitura: leitura, validade: validade, ops: ops,
    anotar: anotar, extraProps: null, pintar: null
  };

  var video = (doc.trilhas || []).filter(function (t) { return t.tipo === 'video'; })[0] || { clipes: [] };
  var legenda = (doc.trilhas || []).filter(function (t) { return t.tipo === 'legenda'; })[0] || { blocos: [] };
  var total = (doc.programa || {}).duracao || 0;
  var $ = function (id) { return document.getElementById(id); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); };
  var mmss = function (s) { s = Math.max(0, s || 0); var m = Math.floor(s / 60); var r = Math.floor(s % 60); return (m < 10 ? '0' : '') + m + ':' + (r < 10 ? '0' : '') + r; };

  /* ---- a forma de onda da espinha, do onda.json que o agente B gera ---- */
  var ondaDados = null;
  function desenharOnda() {
    if (!ondaDados) { return; }
    document.querySelectorAll('#edTl .ed-onda').forEach(function (cv) {
      if (cv.dataset.ok) { return; }
      cv.dataset.ok = '1';
      var c2 = cv.getContext('2d'), w = cv.width, h = cv.height;
      c2.clearRect(0, 0, w, h);
      c2.fillStyle = '#c59bff';
      for (var x = 0; x < w; x++) {
        var a = ondaDados[Math.floor(x / w * ondaDados.length)] || 0;
        var alt = Math.max(1, Math.abs(a) * h);
        c2.fillRect(x, (h - alt) / 2, 1, alt);
      }
    });
  }
  if (base) {
    fetch(base + '_proxy/onda.json', { cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (onda) {
        var v = onda && (onda.amplitudes || onda.amp || onda);
        if (v && v.length) { ondaDados = v; desenharOnda(); }
      }).catch(function () {});
  }

  /* ---- a linha do tempo ---- */
  var itens = new vis.DataSet(D.itens);
  var grupos = new vis.DataSet(D.grupos);
  var op = D.opcoes;
  /* O template devolve NO do DOM, nao string: a vis-timeline 7 protege contra XSS inserindo
     string como texto, e a miniatura saia escrita como codigo dentro do bloco. */
  op.template = function (item) {
    var d = document.createElement('div');
    d.className = 'ed-chip';
    if (item.className && item.className.indexOf('ed-espinha') >= 0) {
      var cv = document.createElement('canvas');
      cv.className = 'ed-onda';
      cv.width = 1200;
      cv.height = 26;
      d.appendChild(cv);
      // sem o onda.json a faixa fica um retangulo liso e ninguem sabe o que ela e: o rotulo
      // flutua por cima da forma de onda e diz, nas duas situacoes, por que ela nao se divide
      var rot = document.createElement('span');
      rot.className = 'rot';
      rot.textContent = item.content;
      d.appendChild(rot);
      desenharOnda();
      return d;
    }
    if (item.group === 'v1') {
      if (base && item.quadro) {
        var im = document.createElement('img');
        im.src = base + item.quadro;
        im.alt = '';
        im.onerror = function () { im.style.display = 'none'; };
        d.appendChild(im);
      }
      var cid = document.createElement('span');
      cid.className = 'cid';
      cid.textContent = item.id;
      d.appendChild(cid);
      if (item.descartado) {
        var ma = document.createElement('span');
        ma.className = 'mau';
        ma.textContent = '⚠';
        ma.title = 'take descartado: ' + item.descartado;
        d.appendChild(ma);
      }
      var nm = document.createElement('span');
      nm.textContent = item.arquivo;
      d.appendChild(nm);
      d.draggable = !leitura;
      d.dataset.id = item.id;
      return d;
    }
    d.textContent = item.content;
    return d;
  };
  var tl = new vis.Timeline($('edTl'), itens, grupos, op);
  tl.addCustomTime(0, 'ph');

  /* ---- a recusa de redimensionar ----
     Com updateTime=false a vis nem desenha a alca da borda, entao nao ha evento dela para ouvir:
     quem explica e este mousedown na faixa de 10 px junto da borda, que e exatamente onde a mao
     do operador vai primeiro. */
  var recusaTimer = null;
  /* `fixo` fica para a recusa do SALVAR. A de redimensionar some em 7 s porque ela responde a
     um gesto que acabou de acontecer, com a mao ainda no bloco; a do salvar responde a um
     clique que o operador deu e pode ter saido para outra aba esperando o render de 4 minutos.
     Sumir sozinha ali e deixa-lo voltar para uma tela que nao diz que nada foi gravado. */
  function recusar(msg, fixo) {
    var box = $('edRecusa');
    box.querySelector('span').textContent = msg || D.recusa;
    box.hidden = false;
    clearTimeout(recusaTimer);
    if (fixo) { return; }
    recusaTimer = setTimeout(function () { box.hidden = true; box.querySelector('span').textContent = D.recusa; }, 7000);
  }
  $('edTl').addEventListener('mousedown', function (ev) {
    var it = ev.target.closest ? ev.target.closest('.vis-item') : null;
    if (!it) { return; }
    var r = it.getBoundingClientRect();
    if (ev.clientX - r.left <= 10 || r.right - ev.clientX <= 10) { recusar(D.recusa); }
  }, true);

  /* ---- arrastar reordena, trocando o conteudo ----
     Os quatro ouvintes deste container ficam na fase de CAPTURA (o `true` no fim). A vis-timeline
     trata os eventos de arrastar por dentro e chama stopPropagation: na fase de borbulha o drop
     nunca chegava aqui e a reordenacao simplesmente nao acontecia, sem erro nenhum no console. */
  function clipe(id) { return (video.clipes || []).filter(function (c) { return c.id === id; })[0]; }
  function trocar(de, para) {
    var a = clipe(de), b = clipe(para);
    if (!a || !b || a === b) { return; }
    /* a troca e registrada como as DUAS operacoes de `reordenar` que a reproduzem (o motor MOVE uma
       posicao, a tela TROCA duas), senao a reaplicacao daria outra ordem e o registro da versao
       sairia descartado, matando o desfazer parcial na primeira reordenacao. */
    anotar(opsDaTroca(de, para));
    /* o recorte, a velocidade e a cor viajam COM o take, como no `edicao_operar.aplicar`: o
       enquadramento que salva um take horizontal pertence ao material, nao a posicao */
    ['origem', 'fonte_de', 'proxy', 'assinatura', 'enquadramento', 'velocidade', 'cor'].forEach(function (k) {
      var x = a[k], y = b[k];
      if (y === undefined) { delete a[k]; } else { a[k] = y; }
      if (x === undefined) { delete b[k]; } else { b[k] = x; }
    });
    a._refeito = b._refeito = true;    // o clip_NN.mp4 destas duas posicoes virou mentira ate o render
    validade[a.id] = validade[b.id] = false;
    mudou();

    (video.clipes || []).forEach(function (c) {
      itens.update({ id: c.id, arquivo: c.origem.arquivo, leitura: c.origem.leitura || '',
        descartado: c.origem.descartado || '', fonte_de: c.fonte_de, dur_fonte: c.origem.dur_fonte,
        proxy: c.proxy || '', assinatura: c.assinatura || '', content: c.id + ' · ' + c.origem.arquivo,
        className: 'ed-item ed-clipe' + (c.origem.descartado ? ' ed-descartado' : '') });
    });
    atual = -1;                        // o bloco corrente mudou de arquivo: a previa recarrega
    acordar();
    if (selecao) { props(selecao); }
  }
  var arrastado = null;
  $('edTl').addEventListener('dragstart', function (ev) {
    var ch = ev.target.closest ? ev.target.closest('.ed-chip[draggable="true"]') : null;
    if (!ch) { return; }
    arrastado = ch.dataset.id;
    ev.dataTransfer.effectAllowed = 'move';
    try { ev.dataTransfer.setData('text/plain', arrastado); } catch (e) {}
  }, true);
  $('edTl').addEventListener('dragover', function (ev) {
    var ch = ev.target.closest ? ev.target.closest('.ed-chip[draggable="true"]') : null;
    if (ch && arrastado) { ev.preventDefault(); }
  }, true);
  $('edTl').addEventListener('drop', function (ev) {
    var ch = ev.target.closest ? ev.target.closest('.ed-chip[draggable="true"]') : null;
    if (!ch || !arrastado) { return; }
    ev.preventDefault();
    trocar(arrastado, ch.dataset.id);
    arrastado = null;
  }, true);

  /* ---- as propriedades do selecionado ---- */
  var selecao = null;
  function props(id) {
    var box = $('edPropsCorpo'), c = clipe(id);
    if (!c) {
      var it = itens.get(id);
      box.innerHTML = it ? '<dl><dt>bloco</dt><dd>' + esc(it.id) + '</dd><dt>trilha</dt><dd>' + esc(it.group) +
        '</dd><dt>texto</dt><dd>' + esc(it.content) + '</dd></dl>' +
        (it.group === 'a1' ? '<div class="travado">A narração é o eixo do tempo e não se divide: ' +
          'por isso ela aparece como espinha, travada.</div>' : '') : '<p class="vazio">nada selecionado</p>';
      if (API.extraProps) { API.extraProps(id, box, null); }
      return;
    }
    var o = c.origem || {};
    var mau = o.descartado ? '<div class="ed-mau"><span><b>take descartado:</b> ' + esc(o.descartado) + '</span></div>' : '';
    var lt = o.leitura ? '<div class="lt"><b>escrito no take:</b> ' + esc(o.leitura) + '</div>'
      : '<div class="lt vazia">sem leitura: o passo ler-takes não leu texto neste take</div>';
    /* `mostra` primeiro e em tamanho de leitura: e por ele que o operador escolhe o take */
    var mostra = o.mostra ? '<div class="mostra">' + esc(o.mostra) + '</div>'
      : '<div class="mostra vazia">o inventario nao descreve o que este take mostra</div>';
    var maxde = Math.max(0, (o.dur_fonte || 0) - (c.dur || 0));
    box.innerHTML = mostra + mau + '<dl><dt>bloco</dt><dd>' + esc(c.id) + '</dd>' +
      '<dt>take</dt><dd>' + esc(o.arquivo) + '</dd>' +
      '<dt>tamanho</dt><dd>' + (o.largura || 0) + '×' + (o.altura || 0) + ' · ' + (o.dur_fonte || 0) + ' s</dd>' +
      '<dt>no programa</dt><dd>' + (c.t || 0) + ' s → ' + ((c.t || 0) + (c.dur || 0)).toFixed(2) + ' s</dd>' +
      '<dt>duração</dt><dd>' + (c.dur || 0) + ' s (palavras ' + c.palavra_de + '–' + c.palavra_ate + ')</dd></dl>' +
      '<div class="travado">A duração não se edita: a borda deste bloco é a palavra ' +
      (c.palavra_ate - 1) + ' da narração (índice na grafia da copy).</div>' +
      '<label style="font-size:12px;color:var(--mu2)">ponto de entrada no take (0 a ' + maxde.toFixed(2) + ' s)' +
      '<input type="number" id="edFonteDe" step="0.05" min="0" max="' + maxde.toFixed(2) + '" value="' + (c.fonte_de || 0) + '"' +
      (leitura ? ' disabled' : '') + '></label>' + lt + mau;
    if (API.extraProps) { API.extraProps(id, box, c); }
    var inp = $('edFonteDe');
    if (inp) {
      inp.addEventListener('change', function () {
        var novo = parseFloat(inp.value);
        if (!(novo >= 0) || novo + (c.dur || 0) > (o.dur_fonte || 0) + 0.05) {
          recusar(D.recusa_janela);
          inp.value = c.fonte_de;
          return;
        }
        c.fonte_de = Math.round(novo * 100) / 100;
        anotar({ op: 'deslizar_janela', clipe: c.id, fonte_de: c.fonte_de });
        c._refeito = true;
        validade[c.id] = false;
        mudou();
        itens.update({ id: c.id, fonte_de: c.fonte_de });
        atual = -1;
        acordar();
      });
    }
  }
  tl.on('select', function (p) { selecao = (p.items || [])[0] || null; props(selecao); });

  /* ---- a previa: o proxy do bloco corrente num canvas, com a legenda por cima ---- */
  var tela = $('edTela'), ctx = tela.getContext('2d');
  var aud = $('edAudio'), fonte = $('edFonte'), atual = -1, srcAtual = '', tocando = false, manual = 0, marca = 0;
  var temAudio = !!(aud && aud.getAttribute('src'));
  $('edTotal').textContent = mmss(total);

  function agora() {
    if (temAudio) { return aud.currentTime; }
    if (!tocando) { return manual; }
    return Math.min(total, manual + (performance.now() - marca) / 1000);
  }
  /* O clip_NN.mp4 JA e o bloco cortado: dentro dele o tempo comeca no zero, e nao no `fonte_de`
     do take. Quando o conteudo troca de posicao ou a janela desliza, esse arquivo deixa de valer
     (o render ainda nao refez) e a previa passa a ler o proxy do take inteiro, onde o tempo e o
     do take e o `fonte_de` volta a contar. */
  function origemDoBloco(c) {
    if (!base) { return null; }
    if (c.proxy && !c._refeito && validade[c.id]) { return { src: base + c.proxy, base0: 0 }; }
    /* o caminho do proxy do take vem do SERVIDOR (painel/editor.py): o nome do arquivo passa pelo
       slug do criativos.py, que tira acento e baixa a caixa, e monta-lo aqui errava em todo take
       com maiuscula no nome (IMG_3942.MOV virava take-IMG_3942.mp4, e no disco esta
       take-img-3942.mp4). Dava 404 e quadro preto. */
    var tp = (D.takes_proxy || {})[c.id];
    if (!tp) { return null; }
    return { src: base + tp, base0: (c.fonte_de || 0) };
  }
  function indice(t) {
    var cs = video.clipes || [];
    for (var i = 0; i < cs.length; i++) { if (t >= cs[i].t && t < cs[i].t + cs[i].dur) { return i; } }
    return cs.length ? cs.length - 1 : -1;
  }
  function legendaDe(t) {
    var bs = legenda.blocos || [];
    for (var i = 0; i < bs.length; i++) { if (t >= bs[i].t && t < bs[i].t + bs[i].dur) { return bs[i].texto; } }
    return '';
  }
  var capas = {};
  function capa(c, i) {
    // o quadro de capa e da POSICAO (quadros/NN.jpg e o primeiro quadro do clip_NN): depois de
    // uma troca ele mostra o take antigo, entao some junto com o proxy do bloco
    if (!base || c._refeito || !validade[c.id]) { return null; }
    if (!capas[c.id]) {
      var im = new Image();
      im.src = base + '_proxy/quadros/' + String(i + 1).padStart(2, '0') + '.jpg';
      im.onload = function () { pendente = true; };
      capas[c.id] = im;
    }
    return capas[c.id];
  }
  /* A CAIXA DO QUADRO, com o enquadramento do bloco. Ate 18/11/2026 esta conta SEMPRE cobria
     (k = max) e o render com o modo `caber` poe tarja: a previa mostrava um take horizontal
     recortado e o video saia com faixa preta em cima e embaixo. Agora `caber` e contain (k = min) e
     `encher` e cover (k = max), com a ampliacao multiplicando e o foco escolhendo que parte da
     imagem sobra na tela. Assim a tarja aparece NA PREVIA, que e justamente o defeito que o modo
     `encher` conserta: ela precisa estar visivel para alguem querer consertar. */
  function caixa(c, w, h) {
    var enq = (c && c.enquadramento) || null;
    var modo = (enq && enq.modo) || 'caber';
    var z = (enq && enq.ampliacao) || 1;
    var f = (enq && enq.foco) || [0.5, 0.5];
    var k = (modo === 'encher' ? Math.max(tela.width / w, tela.height / h)
                               : Math.min(tela.width / w, tela.height / h)) * z;
    var lw = w * k, lh = h * k;
    var sx = lw - tela.width, sy = lh - tela.height;
    return [sx > 0 ? -sx * f[0] : (tela.width - lw) / 2,
            sy > 0 ? -sy * f[1] : (tela.height - lh) / 2, lw, lh];
  }
  /* ONDE ESTA A IMAGEM DE VERDADE DENTRO DO PROXY. Medido no criativo de teste em 18/11/2026: o
     `_proxy/clip_10.mp4` E o `_proxy/take-img-3942.mp4` tem os dois 270x480, ou seja TODO proxy ja
     vem composto em 9:16, mesmo o do take, cujo material e 1920x1080. A tarja preta esta nos
     pixels. Sem desfazer isso, mudar para `encher` ampliaria a imagem COM as tarjas e a previa
     mentiria exatamente no caso que o modo existe para resolver.
     Desfazer e aritmetica: sabemos o tamanho do material (`origem.largura/altura`, do inventario) e
     o do proxy, entao sabemos o retangulo que o material ocupa la dentro, e e esse retangulo que
     vai para o `drawImage` com rect de origem. Quando os dois tem a mesma proporcao (o caso comum,
     take ja vertical) o retangulo e o quadro inteiro e nada muda. */
  function conteudo(c, w, h) {
    var o = (c && c.origem) || {};
    var lf = o.largura || 0, af = o.altura || 0;
    if (!lf || !af || !w || !h) { return [0, 0, w, h]; }
    var pf = lf / af, pp = w / h;
    if (Math.abs(pf - pp) < 0.01) { return [0, 0, w, h]; }
    if (pf > pp) { var ah = w / pf; return [0, (h - ah) / 2, w, ah]; }
    var aw = h * pf;
    return [(w - aw) / 2, 0, aw, h];
  }
  function cobrir(w, h) {
    var k = Math.max(tela.width / w, tela.height / h);
    return [(tela.width - w * k) / 2, (tela.height - h * k) / 2, w * k, h * k];
  }
  /* A COR na previa e uma APROXIMACAO, e a tela diz isso ao operador: brilho, contraste e saturacao
     saem do filtro do canvas (os mesmos nomes do CSS) e a temperatura entra como um veu quente ou
     frio por cima do quadro, porque o canvas nao tem filtro de temperatura. A verdade e a do
     render, que monta a cadeia do ffmpeg a partir dos mesmos numeros. */
  function filtroDeCor(cor) {
    if (!cor) { return ''; }
    var f = [];
    if (cor.brilho) { f.push('brightness(' + (1 + cor.brilho) + ')'); }
    if (cor.contraste && cor.contraste !== 1) { f.push('contrast(' + cor.contraste + ')'); }
    if (cor.saturacao && cor.saturacao !== 1) { f.push('saturate(' + cor.saturacao + ')'); }
    return f.join(' ');
  }
  function veuDeTemperatura(cor, box) {
    var k = cor && cor.temperatura;
    if (!k || k === 6500) { return; }
    ctx.save();
    ctx.globalAlpha = Math.min(0.32, Math.abs(k - 6500) / 6500 * 0.5);
    ctx.globalCompositeOperation = 'overlay';
    ctx.fillStyle = k < 6500 ? '#ffb46b' : '#7fc4ff';
    ctx.fillRect(box[0], box[1], box[2], box[3]);
    ctx.restore();
  }
  /* O laco DORME quando a previa esta parada. Nao e economia de bateria: com um
     requestAnimationFrame eterno o compositor nunca da um quadro estavel, e a captura de tela da
     pagina chegou a estourar o tempo limite esperando por um. Quem acorda o laco e quem muda
     alguma coisa: tocar, arrastar o playhead, o proxy que terminou de decodificar. */
  var pendente = true, agendado = false;
  /* `error` entra junto dos tres de sucesso, e nao e detalhe: o quadro que explica a falta ("o
     proxy do take ainda nao existe") so e desenhado no laco, e sem acordar no erro o laco ja tinha
     dormido quando o <video> desistiu. Visto na tela em 18/11/2026, com o canvas mostrando so a
     legenda sobre preto e nenhuma explicacao. */
  ['loadeddata', 'seeked', 'canplay', 'error'].forEach(function (ev) {
    fonte.addEventListener(ev, acordar);
  });
  function acordar() {
    pendente = true;
    if (!agendado) { agendado = true; requestAnimationFrame(laco); }
  }
  function laco() {
    agendado = false;
    desenhar();
    if (tocando || pendente) { agendado = true; requestAnimationFrame(laco); }
  }
  function desenhar() {
    var t = agora(), i = indice(t), c = (video.clipes || [])[i];
    pendente = false;
    ctx.fillStyle = '#000';
    ctx.fillRect(0, 0, tela.width, tela.height);
    var o = c ? origemDoBloco(c) : null;
    if (o && o.src) {
      if (i !== atual || srcAtual !== o.src) {
        atual = i;
        srcAtual = o.src;      // comparar com fonte.src nao serve: o navegador guarda o absoluto
        fonte.src = o.src;
      }
      /* a velocidade multiplica o quanto se anda DENTRO do take, nao a duracao do bloco: em 2x o
         bloco de 2 s percorre 4 s de material nos mesmos 2 s de programa */
      var alvo = o.base0 + (t - c.t) * (c.velocidade || 1);
      /* enquanto o proxy do bloco novo nao decodifica, o quadro de capa segura a imagem: sem isso
         cada pulo na linha do tempo pisca preto por meio segundo */
      if (fonte.readyState < 2) {
        var cp = capa(c, i);
        if (cp && cp.complete && cp.naturalWidth) {
          var fc = conteudo(c, cp.naturalWidth, cp.naturalHeight);
          var bx = caixa(c, fc[2], fc[3]);
          ctx.drawImage(cp, fc[0], fc[1], fc[2], fc[3], bx[0], bx[1], bx[2], bx[3]);
        }
      }
      if (fonte.readyState >= 2) {
        if (Math.abs(fonte.currentTime - alvo) > 0.12) { try { fonte.currentTime = alvo; } catch (e) {} }
        if (tocando && fonte.paused) { fonte.play().catch(function () {}); }
        if (!tocando && !fonte.paused) { fonte.pause(); }
        var fr = conteudo(c, fonte.videoWidth || 1080, fonte.videoHeight || 1920);
        var box = caixa(c, fr[2], fr[3]);
        ctx.filter = filtroDeCor(c.cor) || 'none';
        ctx.drawImage(fonte, fr[0], fr[1], fr[2], fr[3], box[0], box[1], box[2], box[3]);
        ctx.filter = 'none';
        veuDeTemperatura(c.cor, box);
      }
    }
    if (!o || !o.src || fonte.error) {
      ctx.fillStyle = '#6b6885';
      ctx.font = '600 26px system-ui';
      ctx.textAlign = 'center';
      /* a mensagem diz o que FAZER. Com o enquadramento ou a velocidade mexidos, a previa pede o
         proxy do TAKE (o do bloco ja vem composto, com a tarja nos pixels), e num criativo que
         nunca regerou as previas esse arquivo nao existe: sem dizer isso, a tela so apaga */
      var falta = o && o.src && o.src.indexOf('_proxy/take-') >= 0;
      ctx.fillText(falta ? 'o proxy do take ainda nao existe' : (o && o.src ? 'proxy deste bloco nao abriu' : 'sem proxy deste bloco'),
                   tela.width / 2, tela.height / 2 - (falta ? 18 : 0));
      if (falta) {
        ctx.font = '500 20px system-ui';
        ctx.fillText('clique em Regerar previa: o enquadramento e a', tela.width / 2, tela.height / 2 + 16);
        ctx.fillText('velocidade precisam do material cru do take', tela.width / 2, tela.height / 2 + 42);
      }
    }
    var txt = legendaDe(t);
    if (txt) {
      ctx.textAlign = 'center';
      ctx.font = '800 44px Montserrat, system-ui';
      ctx.lineWidth = 10;
      ctx.strokeStyle = 'rgba(0,0,0,.85)';
      ctx.fillStyle = '#fff';
      var linhas = [], p = txt.split(' '), l = '';
      p.forEach(function (w) {
        var tentativa = l ? l + ' ' + w : w;
        if (ctx.measureText(tentativa).width > tela.width * 0.86 && l) { linhas.push(l); l = w; } else { l = tentativa; }
      });
      if (l) { linhas.push(l); }
      var y = tela.height * 0.76 - (linhas.length - 1) * 26;
      linhas.forEach(function (ln) { ctx.strokeText(ln, tela.width / 2, y); ctx.fillText(ln, tela.width / 2, y); y += 52; });
    }
    /* as camadas de sobreposicao nao estao no proxy: o que a previa consegue mostrar e ONDE a
       camada esta naquele instante (ver o editor_mais.js) */
    if (API.pintar) { API.pintar(ctx, t, tela); }
    $('edAgora').textContent = mmss(t);
    $('edScrub').value = t.toFixed(2);
    tl.setCustomTime(Math.round(t * 1000), 'ph');
  }
  function irPara(t) {
    t = Math.max(0, Math.min(total, t));
    if (temAudio) { aud.currentTime = t; } else { manual = t; marca = performance.now(); }
    atual = -1;
    acordar();
  }
  $('edPlay').addEventListener('click', function () {
    tocando = !tocando;
    this.innerHTML = tocando ? '&#10073;&#10073;' : '&#9654;';
    if (temAudio) { if (tocando) { aud.play().catch(function () {}); } else { aud.pause(); } }
    else { if (tocando) { marca = performance.now(); } else { manual = agora(); } }
    acordar();
  });
  $('edScrub').addEventListener('input', function () { irPara(parseFloat(this.value)); });
  tl.on('timechange', function (p) { if (p.id === 'ph') { irPara((+p.time) / 1000); } });
  tl.on('click', function (p) { if (p.time != null && p.what !== 'item') { irPara((+p.time) / 1000); } });
  acordar();

  /* ---- salvar: compila no servidor, grava a versao e enfileira o render ----
     O que vai no POST e a FOTO INTEIRA do documento, nao a operacao: depois de meia hora de
     edicao quem tem o estado e o navegador, e mandar operacao por operacao faria os dois
     discordarem na primeira que se perdesse. As marcas que comecam com "_" sao da previa deste
     navegador (`_refeito`) e nao entram no documento gravado. */
  var acoes = document.querySelector('.ed-acoes');
  var tkt = acoes ? acoes.dataset.ticket : '';
  var pastaCriativo = acoes ? acoes.dataset.pasta : '';
  var bSalvar = $('edSalvar'), bProxies = $('edProxies'), caixaEst = $('edEstado');
  var sujo = false, enviando = false, relogio = null;

  function limpar(o) {
    if (Array.isArray(o)) { return o.map(limpar); }
    if (o && typeof o === 'object') {
      var saida = {};
      Object.keys(o).forEach(function (k) { if (k.charAt(0) !== '_') { saida[k] = limpar(o[k]); } });
      return saida;
    }
    return o;
  }
  function mudou() {
    sujo = true;
    if (bSalvar && !leitura) { bSalvar.disabled = false; }
  }
  /* O ACOMPANHAMENTO DO RENDER NAO PODE APAGAR A RESPOSTA DE UMA ACAO. Ele pergunta de 5 em 5 s e
     escreve na mesma caixa, e com um render andando (o caso normal depois de salvar) a frase do
     corte, do ajuste de legenda ou da recusa do keyframe sumia antes de ser lida: visto na tela em
     18/11/2026, duas vezes, procurando um defeito que nao existia. `avisar` e a porta das acoes, e
     ela cala o acompanhamento por 12 s. */
  var mudoAte = 0;
  function avisar(html, mau) {
    mudoAte = Date.now() + 12000;
    estadoTexto(html, mau);
  }
  function estadoTexto(html, mau) {
    if (!caixaEst) { return; }
    caixaEst.innerHTML = html;
    caixaEst.className = 'ed-est' + (mau ? ' bad' : '');
  }
  function postar(campos) {
    var corpo = Object.keys(campos).map(function (k) {
      return encodeURIComponent(k) + '=' + encodeURIComponent(campos[k]);
    }).join('&');
    return fetch('/acao', {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8' },
      body: corpo
    }).then(function (r) { return r.json(); });
  }

  if (bSalvar) {
    bSalvar.addEventListener('click', function () {
      if (enviando || leitura) { return; }
      enviando = true;
      bSalvar.disabled = true;
      estadoTexto('<span class="gira"></span> compilando e gravando...');
      postar({ acao: 'edicao_salvar', id: tkt, pasta: pastaCriativo, _json: '1',
               ops: JSON.stringify(ops), doc: JSON.stringify(limpar(doc)) }).then(function (r) {
        enviando = false;
        if (!r.ok) {
          /* a frase e a que o motor devolveu: ela ja explica o problema, e reescrever aqui seria
             uma segunda verdade sobre a mesma recusa. Nada foi gravado. */
          recusar(r.erro, true);
          estadoTexto('nada foi gravado: o documento foi recusado', true);
          bSalvar.disabled = false;
          return;
        }
        sujo = false;
        ops.length = 0;          // ja estao no registro desta versao: repetir duplicaria
        estadoTexto(esc(r.aviso || 'salvo'));
        if (r.ticket) { acompanhar(r.ticket); }
      }).catch(function (ex) {
        enviando = false;
        bSalvar.disabled = false;
        estadoTexto('não deu para falar com o painel: ' + esc(ex), true);
      });
    });
  }

  /* ---- acompanhar o render ----
     Ele leva uns 4 minutos (261 s e 268 s medidos ao vivo em 18/11/2026). Perguntar de 5 em 5 s e
     mais barato que recarregar a pagina, e recarregar perderia a edicao que esta na memoria. */
  function acompanhar(tid, soSeVivo) {
    clearInterval(relogio);
    var lado = $('edLado');
    function olhar() {
      fetch('/edicao-estado/' + encodeURIComponent(tid), { cache: 'no-store' })
        .then(function (r) { return r.json(); })
        .then(function (est) {
          if (est.erro) { estadoTexto(esc(est.erro), true); clearInterval(relogio); return; }
          /* ao abrir a pagina so interessa render que ainda esta andando: o resultado de uma
             edicao de ontem nao precisa abrir dois videos na cara de quem veio editar hoje */
          if (soSeVivo && !est.vivo) { clearInterval(relogio); return; }
          if (Date.now() < mudoAte) { return; }
          if (est.vivo) {
            estadoTexto('<span class="gira"></span> <b>' + esc(tid) + '</b> passo ' + est.passo_n +
              ' de ' + est.passos + ': ' + esc(est.passo_nome) + ' (o render leva uns 4 min)');
            return;
          }
          clearInterval(relogio);
          if (est.estado === 'concluido') {
            estadoTexto('<b>' + esc(tid) + '</b> pronto: o vídeo novo está abaixo, ao lado da versão anterior');
            if (lado && est.video) {
              $('edVideoNovo').src = est.video;
              $('edVideoVelho').src = est.video_anterior || '';
              lado.hidden = false;
              document.getElementById('edEditor').classList.add('comparando');
            }
          } else {
            estadoTexto('<b>' + esc(tid) + '</b> ' + esc(est.estado || 'parado') + ': ' +
              esc(est.nota || est.passo_nome), true);
          }
        }).catch(function () {});
    }
    olhar();
    relogio = setInterval(olhar, 5000);
  }

  if (bProxies) {
    bProxies.addEventListener('click', function () {
      bProxies.disabled = true;
      estadoTexto('<span class="gira"></span> gerando as prévias...');
      postar({ acao: 'edicao_proxies', id: tkt, pasta: pastaCriativo, _json: '1' }).then(function (r) {
        /* 88 s para os 13 blocos e 275 s com os takes (medido em 18/11/2026): a requisicao volta
           na hora e a geracao segue atras. Recarregar a pagina e o que traz as previas novas. */
        estadoTexto(r.ok ? esc(r.aviso) + ' <a href="javascript:location.reload()">recarregar</a>'
          : esc(r.erro), !r.ok);
        if (!r.ok) { bProxies.disabled = false; }
      }).catch(function (ex) {
        bProxies.disabled = false;
        estadoTexto('não deu para falar com o painel: ' + esc(ex), true);
      });
    });
  }

  /* o render que ficou rodando antes desta aba abrir */
  if (D.ticket_render) { acompanhar(D.ticket_render, true); }

  window.addEventListener('beforeunload', function (ev) {
    if (!sujo) { return; }
    ev.preventDefault();
    ev.returnValue = '';
  });

  API.clipe = clipe;
  API.itens = itens;
  API.tl = tl;
  API.mudou = mudou;
  API.recusar = recusar;
  API.acordar = acordar;
  API.postar = postar;
  API.estadoTexto = avisar;
  API.agora = agora;
  API.props = props;
  API.esc = esc;
  API.mmss = mmss;
  if (API.pronto) { API.pronto(); }

  /* ---- as abas da biblioteca ---- */
  document.querySelectorAll('.ed-abas button').forEach(function (b) {
    b.addEventListener('click', function () {
      document.querySelectorAll('.ed-abas button').forEach(function (x) { x.classList.remove('on'); });
      b.classList.add('on');
      ['takes', 'audio', 'legenda', 'elementos'].forEach(function (a) {
        var el = document.getElementById('edAba-' + a);
        if (el) { el.hidden = a !== b.dataset.aba; }
      });
    });
  });
})();
