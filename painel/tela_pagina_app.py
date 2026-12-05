# -*- coding: utf-8 -*-
u"""A aba de edição da página do app: a página é o editor.

Primeira versão desta tela tinha três listas ao lado da prévia: 115 textos, 40 cores e 34 imagens.
Lista desacoplada da página é inútil, e os números diziam isso: das 93 cores da página, 56
aparecem uma vez só (borda, sombra, detalhe de ícone), e a lista de imagens escolhia por nome de
arquivo (`clipboard-image-1764534724.png`), misturando arte da página com entulho do tema de onde
ela foi clonada. Ninguém decide nada assim.

Agora é um modo só: você clica no elemento na prévia. Se for texto, digita por cima. As cores
daquele elemento aparecem ao lado, para trocar. Se for imagem, o botão de trocar aparece ali. Ao
lado da prévia fica só o que não existe na página: o checkout, o pixel, os blocos (a única lista
que vale, porque mostra a página inteira na ordem) e a conferência da copy.

O editor da casa (`editar_pagina.py`) continua não servindo: ele pergunta o checkout do plano
básico e o do completo, calcula a economia dos seis bônus e pulsa mockups com as classes de lá.
"""
import os

from painel import dados as D
from painel.ui import pagina, ic, e
from construcao import editar_pagina_app as EA

CSS = r"""<style>
.edit2{display:grid;grid-template-columns:minmax(300px,380px) minmax(0,1fr);gap:18px;align-items:start}
.prev{position:sticky;top:14px}
.prev .bar2{display:flex;gap:8px;align-items:center;margin-bottom:8px;color:var(--mu);font-size:13px;flex-wrap:wrap}
.prev .bar2 button{background:var(--s2);border:1px solid var(--line2);color:var(--tx);border-radius:8px;padding:6px 10px;cursor:pointer;font-family:inherit;font-size:13px}
.prev .bar2 button.on{border-color:var(--br);color:var(--br2)}
.prev .bar2 input[type=search]{background:var(--s1);border:1px solid var(--line);color:var(--tx);border-radius:8px;padding:6px 10px;font-family:inherit;font-size:13px;width:190px}
.prev .box{background:#fff;border:1px solid var(--line);border-radius:var(--r);overflow:hidden;height:calc(100vh - 120px);display:flex;justify-content:center}
.prev iframe{border:0;width:100%;height:100%;display:block;background:#fff}.prev .box.mob iframe{width:390px}
@media (max-width:1100px){.edit2{grid-template-columns:1fr}.prev{position:static}.prev .box{height:70vh}}
.campo{display:flex;flex-direction:column;gap:5px;margin:10px 0}
.campo label{font-size:13px;color:var(--mu);font-weight:700}
.campo input[type=text],.campo textarea{background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:9px 11px;border-radius:var(--r2);font-family:inherit;font-size:14px;width:100%}
.campo textarea{min-height:90px;font-family:ui-monospace,Consolas,monospace;font-size:12.5px}
details.rec>summary{cursor:pointer;color:var(--mu);font-size:13px;padding:6px 0}
.ck{display:flex;align-items:flex-start;gap:9px;padding:7px 9px;border:1px solid var(--line);border-radius:var(--r2);background:var(--s1);margin-bottom:5px;font-size:12.5px;cursor:pointer}
.ck:hover{border-color:var(--br)}
.ck input{margin-top:3px}
.av{border-left:3px solid var(--bad);background:rgba(255,122,107,.08);padding:8px 11px;border-radius:0 var(--r2) var(--r2) 0;margin-bottom:7px;font-size:12.5px}
.av.falta{border-color:var(--warn);background:rgba(241,187,100,.08)}
.av button{background:none;border:1px solid var(--line2);color:var(--mu);border-radius:6px;padding:2px 8px;font-size:11.5px;cursor:pointer;margin-top:5px;font-family:inherit}
#sel{background:var(--s2);border:1px solid var(--br);border-radius:var(--r2);padding:11px 12px;margin-bottom:12px;display:none}
#sel .tt{font-size:12px;color:var(--br2);text-transform:uppercase;letter-spacing:.6px;margin-bottom:8px}
#sel .cor{display:flex;align-items:center;gap:8px;margin:6px 0;font-size:12.5px}
#sel .cor input[type=color]{width:32px;height:26px;border:0;background:none;padding:0;cursor:pointer}
#sel .cor code{color:var(--mu)}#sel .cor .q{color:var(--mu2);font-size:11.5px;margin-left:auto}
#sel .vazio{color:var(--mu2);font-size:12.5px}
</style>
"""

JS = r"""<script>
/* A página é o editor. Tudo o que se vê na prévia se resolve clicando nela; ao lado fica só o que
   não existe na página. A prévia é do mesmo domínio do painel (o /arq/ é servido pelo próprio
   painel), então daqui se alcança o documento de dentro sem truque. */
var LT = {orig:{}, n:0, edit:true, sel:null, cores:{}, base:"", pendentes:{}};

function pvApp(){return document.getElementById('pv');}
function ltDoc(){try{return pvApp().contentDocument;}catch(e){return null;}}
function recarregar(){var p=pvApp();p.src=p.src.split('?')[0]+'?t='+Date.now();}
function mob(on){document.getElementById('cxPrev').className='box'+(on?' mob':'');
 document.getElementById('bD').classList.toggle('on',!on);document.getElementById('bM').classList.toggle('on',on);}

function hex(c){
 var m=(c||'').match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
 if(!m){return null;}
 return '#'+[1,2,3].map(function(i){return ('0'+parseInt(m[i],10).toString(16)).slice(-2);}).join('').toUpperCase();
}

/* ---------- preparar a prévia ---------- */
function ltPreparar(){
 var d=ltDoc(); if(!d||!d.body){return;}
 if(d.getElementById('lt-css')){return;}
 var st=d.createElement('style'); st.id='lt-css';
 st.textContent=
  '[data-lt]{outline:1px dashed rgba(139,69,255,.35);outline-offset:2px}'+
  '[data-lt]:hover{outline:2px solid #8B45FF;background:rgba(139,69,255,.08)}'+
  '[data-lt]:focus{outline:2px solid #6FD08C;background:rgba(111,208,140,.14)}'+
  '[data-lt-mudou]{background:rgba(111,208,140,.20)!important}'+
  '.lt-sel{outline:3px solid #F1BB64!important;outline-offset:2px}'+
  '.lt-achado{animation:ltpisca 1.6s ease-in-out 2}'+
  '@keyframes ltpisca{0%,100%{background:transparent}50%{background:rgba(241,187,100,.5)}}'+
  'img:hover{outline:2px solid #4FA8F0;outline-offset:2px;cursor:pointer}';
 d.head.appendChild(st);

 var pilha=[d.body],no;
 while(pilha.length){
  no=pilha.pop();
  for(var i=no.childNodes.length-1;i>=0;i--){
   var f=no.childNodes[i];
   if(f.nodeType===3){
    if(f.textContent.trim().length<2){continue;}
    var sp=d.createElement('span'); LT.n++;
    sp.setAttribute('data-lt',LT.n); sp.setAttribute('contenteditable','true');
    sp.textContent=f.textContent; LT.orig[LT.n]=f.textContent;
    f.parentNode.replaceChild(sp,f);
   }else if(f.nodeType===1){
    var tag=f.tagName.toLowerCase();
    if(tag!=='script'&&tag!=='style'&&tag!=='noscript'&&!f.hasAttribute('data-lt')){pilha.push(f);}
   }
  }
 }

 d.body.addEventListener('input',function(ev){
  var el=ev.target; if(!el.hasAttribute||!el.hasAttribute('data-lt')){return;}
  var k=el.getAttribute('data-lt');
  if(el.textContent!==LT.orig[k]){el.setAttribute('data-lt-mudou','1');}else{el.removeAttribute('data-lt-mudou');}
  ltContar();
 },true);

 d.body.addEventListener('click',function(ev){
  var a=ev.target.closest&&ev.target.closest('a');
  if(a&&LT.edit){ev.preventDefault();}
  ltSelecionar(ev.target);
 },true);

 ltContar();
}

/* ---------- o elemento clicado ---------- */
function ltSelecionar(el){
 var d=ltDoc(); if(!d){return;}
 d.querySelectorAll('.lt-sel').forEach(function(x){x.classList.remove('lt-sel');});
 var alvo=el;
 if(alvo.hasAttribute&&alvo.hasAttribute('data-lt')&&alvo.parentElement){alvo=alvo.parentElement;}
 LT.sel=alvo; alvo.classList.add('lt-sel');

 var cx=document.getElementById('sel'); cx.style.display='block';
 var nome=alvo.tagName.toLowerCase();
 var html='<div class="tt">'+nome+' selecionado</div>';

 var img=(nome==='img')?alvo:alvo.querySelector('img');
 if(img){
  var rel=(img.getAttribute('src')||'').replace(/^.*\/arq\/[^?]*?pagina\//,'');
  html+='<div class="cor"><code>'+rel.split('/').pop()+'</code>'+
        '<button class="btn" style="margin-left:auto" onclick="ltTrocarImagem(\''+rel+'\')">trocar imagem</button></div>';
 }

 var vistos={}, achou=false, cs=pvApp().contentWindow.getComputedStyle(alvo);
 ['color','backgroundColor','borderTopColor'].forEach(function(p){
  var h=hex(cs[p]); if(!h||vistos[h]){return;}
  if(!LT.cores[h]){return;}      /* cor que nao existe literal no arquivo: o repintar nao a acharia */
  vistos[h]=1; achou=true;
  var rot={color:'texto',backgroundColor:'fundo',borderTopColor:'borda'}[p];
  html+='<div class="cor"><input type="color" value="'+h+'" oninput="ltCor(\''+h+'\',this.value)">'+
        '<code>'+h+'</code> <span>'+rot+'</span><span class="q">'+LT.cores[h]+'x na página</span></div>';
 });
 if(!achou){html+='<div class="vazio">As cores deste elemento não estão escritas no arquivo (vêm de herança ou de gradiente). Clique no bloco em volta.</div>';}
 html+='<div class="vazio" style="margin-top:8px">Para o texto, clique nele e digite por cima.</div>';
 cx.innerHTML=html;
}

function ltCor(velha,nova){
 LT.pendentes[velha]=nova;
 var f=document.getElementById('corForm');
 var id='cp-'+velha.replace('#','');
 var inp=document.getElementById(id);
 if(!inp){inp=document.createElement('input');inp.type='hidden';inp.id=id;f.appendChild(inp);}
 inp.name='c_'+velha.replace('#',''); inp.value=nova;
 document.getElementById('corN').textContent=Object.keys(LT.pendentes).length+' cor(es) a repintar';
 document.getElementById('corBtn').disabled=false;
}

function ltTrocarImagem(rel){
 document.getElementById('imgDestino').value=rel;
 document.getElementById('imgArquivo').click();
}

/* ---------- textos ---------- */
function ltContar(){
 var d=ltDoc(), n=d?d.querySelectorAll('[data-lt-mudou]').length:0;
 document.getElementById('ltN').textContent=n?(n+' trecho(s) alterado(s)'):'';
 document.getElementById('ltSalvar').disabled=!n;
}

function ltSalvar(){
 var d=ltDoc(), f=document.getElementById('ltForm');
 f.querySelectorAll('.ltpar').forEach(function(x){x.remove();});
 var i=0, vistos={};
 d.querySelectorAll('[data-lt-mudou]').forEach(function(el){
  var k=el.getAttribute('data-lt'), velho=(LT.orig[k]||'').trim(), novo=el.textContent.trim();
  if(!velho||!novo||velho===novo||vistos[velho]){return;}
  vistos[velho]=1; i++;
  ['o','t'].forEach(function(pre){
   var inp=document.createElement('input'); inp.type='hidden'; inp.className='ltpar';
   inp.name=pre+'_p'+i; inp.value=(pre==='o'?velho:novo); f.appendChild(inp);
  });
 });
 if(i){f.submit();}
}

/* ---------- achar na página ---------- */
function ltAchar(texto){
 var d=ltDoc(); if(!d||!texto){return 0;}
 var alvo=null, t=texto.toLowerCase();
 d.querySelectorAll('[data-lt]').forEach(function(s){
  if(alvo){return;}
  if((s.textContent||'').toLowerCase().indexOf(t)>=0){alvo=s;}
 });
 if(!alvo){return 0;}
 alvo.scrollIntoView({block:'center',behavior:'smooth'});
 alvo.classList.add('lt-achado');
 setTimeout(function(){alvo.classList.remove('lt-achado');},3400);
 ltSelecionar(alvo);
 return 1;
}
function ltBuscar(){
 var v=document.getElementById('busca').value.trim();
 if(v&&!ltAchar(v)){document.getElementById('ltN').textContent='não achei "'+v+'" na página';}
}

/* ---------- blocos ---------- */
function ltRealcar(id,on){
 var d=ltDoc(); if(!d){return;}
 var el=d.querySelector('[data-id="'+id+'"]'); if(!el){return;}
 el.classList.toggle('lt-sel',on);
 if(on){el.scrollIntoView({block:'center',behavior:'smooth'});}
}

window.addEventListener('load',function(){
 var p=pvApp();
 p.addEventListener('load',function(){LT.orig={};LT.n=0;ltPreparar();});
 if(p.contentDocument&&p.contentDocument.body){ltPreparar();}
});
</script>
"""


def _form(id_, acao, dentro, botao=u"Salvar", cls=u"btn p"):
    return (u'<form method="post" action="/acao"><input type="hidden" name="id" value="%s">'
            u'%s<div style="margin-top:10px"><button class="%s" name="acao" value="%s">%s</button></div></form>'
            % (e(id_), dentro, cls, e(acao), e(botao)))


def _sem_pagina(t, aviso):
    corpo = CSS
    if aviso:
        corpo += u'<div class="dec" style="margin-bottom:12px">%s %s</div>' % (ic("spark"), e(aviso))
    corpo += (u'<div class="empty"><p>Esta oferta ainda não tem página do app.</p>'
              u'<p class="sub">A página sai do template <code>pagina-app-consultor</code>, que é a do '
              u'Consultor da Reforma. Depois de criada, tudo se edita clicando nela.</p>%s</div>'
              % _form(t["id"], u"app_criar", u"", u"Criar a página a partir do template"))
    return pagina(u"Página do app: " + (t["entrada"].get("titulo") or t["id"]), corpo, "", D.contadores())


def editar(t, aviso=""):
    pasta = D.pasta_oferta(t)
    d = EA.ler(pasta)
    if not d:
        return _sem_pagina(t, aviso)

    rel = D.rel(os.path.join(pasta, EA.PAGINA_REL, EA.ARQ)).replace(os.sep, u"/")
    cores = u"{" + u",".join(u'"%s":%d' % (c["cor"], c["vezes"]) for c in d["cores"]) + u"}"

    corpo = CSS + JS.replace(u"cores:{}", u"cores:" + cores)
    if aviso:
        corpo += u'<div class="dec" style="margin-bottom:12px">%s %s</div>' % (ic("spark"), e(aviso))
    corpo += (u'<p class="row"><a href="/construcao/%s">%s voltar para o upsell</a>'
              u'<a class="btn" style="margin-left:auto" href="/arq/%s" target="_blank">%s Abrir a página</a></p>'
              % (e(t["id"]), ic("back"), e(rel), ic("ext")))

    corpo += u'<div class="edit2"><div>'

    # ---- o elemento clicado (preenchido pelo JS) ----
    corpo += u'<div id="sel"></div>'

    # ---- a oferta ----
    dentro = (u'<div class="campo"><label>Link do checkout (um só: a página do app não tem plano básico e completo)</label>'
              u'<input type="text" name="checkout" value="%s" placeholder="https://pay..."></div>'
              u'<div class="campo"><label>ID do pixel do Facebook</label>'
              u'<input type="text" name="pixel_id" value="%s" placeholder="1234567890"></div>'
              u'<details class="rec"><summary>bloco extra no &lt;head&gt;</summary>'
              u'<div class="campo"><textarea name="head_extra" placeholder="&lt;script&gt;...&lt;/script&gt;">%s</textarea></div>'
              u'</details>'
              % (e(d["checkout"]), e(d["pixel_id"]), e(d["head_extra"])))
    corpo += u'<h2 style="margin-top:0">%s A oferta</h2>%s' % (ic("ext"), _form(t["id"], u"app_oferta", dentro))

    # ---- a paleta das seis ----
    seis = EA.paleta(pasta)
    corpo += u'<h2 style="margin-top:22px">%s Paleta</h2>' % ic("img")
    if not seis:
        corpo += (u'<p class="sub">Esta p\u00e1gina n\u00e3o tem <code>paleta.json</code>: ela veio '
                  u'de antes da paleta, ou de fora. As cores continuam no clique sobre o elemento.</p>')
    if seis:
        dentro = u"".join(
            u'<div class="campo"><label>%s <span class="sub">%s, %dx nesta p\u00e1gina</span></label>'
            u'<input type="color" name="p_%s" value="%s"></div>'
            % (e(i.get("rotulo") or i["id"]), e(i["cor"]), i.get("na_pagina", i["vezes"]),
               e(i["id"]), e(i["cor"])) for i in seis)
        corpo += (u'<p class="sub">As cores que fazem a p\u00e1gina. As outras continuam no clique '
                  u'sobre o elemento.</p>%s'
                  % _form(t["id"], u"app_paleta", dentro, botao=u"Repintar a paleta"))

    # ---- conferência da copy ----
    corpo += u'<h2 style="margin-top:22px">%s Conferência da copy</h2>' % ic("eye")
    if d["avisos"]:
        for a in d["avisos"]:
            termo = (a["onde"].split(u",")[0] or u"").strip()
            if a["tipo"] == u"proibida":
                corpo += (u'<div class="av"><b>%s</b>: <i>%s</i>'
                          u'<div><button type="button" onclick="ltAchar(\'%s\')">achar na página</button></div></div>'
                          % (e(a["o_que"]), e(a["onde"]), e(termo.replace(u"'", u""))))
            else:
                corpo += (u'<div class="av falta"><b>falta: %s</b>'
                          u'<div class="sub">toda página de app precisa disso para não virar promessa</div></div>'
                          % e(a["o_que"]))
    else:
        corpo += u'<p class="sub">Nada a apontar: a página fala em estimativa e diz o que o documento não é.</p>'

    # ---- blocos ----
    corpo += (u'<h2 style="margin-top:22px">%s Blocos <span class="sub">(%d)</span></h2>'
              u'<p class="sub">A página inteira, na ordem. Passe o mouse para achar na prévia; desmarque para esconder.</p>'
              % (ic("img"), len(d["blocos"])))
    dentro = u""
    for b in d["blocos"]:
        dentro += (u'<label class="ck" onmouseenter="ltRealcar(\'%s\',true)" onmouseleave="ltRealcar(\'%s\',false)">'
                   u'<input type="checkbox" name="bloco" value="%s"%s><span>%s</span></label>'
                   % (e(b["id"]), e(b["id"]), e(b["id"]), u"" if b["desligado"] else u" checked",
                      e(b["rotulo"] or b["id"])))
    corpo += _form(t["id"], u"app_blocos", dentro, u"Aplicar os blocos")

    # ---- CTA livre ----
    corpo += u'<h2 style="margin-top:22px">%s CTA livre</h2>' % ic("ext")
    if d["blocos"]:
        opcoes = u"".join(
            u'<option value="%s">%s%s</option>'
            % (e(b["id"]), e((b["rotulo"] or b["id"])[:60]), u" (j\u00e1 tem CTA)" if b.get("tem_cta") else u"")
            for b in d["blocos"])
        corpo += (u'<p class="sub">Um bot\u00e3o igual aos do template, com o mesmo checkout e o texto '
                  u'no idioma da oferta.</p>'
                  u'<form method="post" action="/acao"><input type="hidden" name="id" value="%s">'
                  u'<div class="campo"><label>Depois de qual bloco</label>'
                  u'<select name="bloco">%s</select></div>'
                  u'<div style="margin-top:10px;display:flex;gap:8px">'
                  u'<button class="btn p" name="acao" value="app_cta_por">P\u00f4r o CTA</button>'
                  u'<button class="btn" name="acao" value="app_cta_tirar">Tirar o CTA</button>'
                  u'</div></form>' % (e(t["id"]), opcoes))
    else:
        corpo += (u'<p class="sub">Esta p\u00e1gina n\u00e3o tem bloco com identificador, ent\u00e3o '
                  u'n\u00e3o h\u00e1 onde ancorar o CTA: ele entra \u00e0 m\u00e3o.</p>')

    # ---- restaurar ----
    if d["tem_backup"]:
        corpo += (u'<details class="rec" style="margin-top:18px"><summary>voltar a página ao original</summary>'
                  u'<p class="sub">Devolve HTML, CSS e imagens como estavam antes da primeira edição.</p>%s</details>'
                  % _form(t["id"], u"app_restaurar", u"", u"Restaurar", u"btn"))

    # ---- a prévia, que é o editor ----
    corpo += (u'</div><div class="prev"><div class="bar2">'
              u'<button id="bD" class="on" type="button" onclick="mob(false)">computador</button>'
              u'<button id="bM" type="button" onclick="mob(true)">celular</button>'
              u'<button type="button" onclick="recarregar()">recarregar</button>'
              u'<input type="search" id="busca" placeholder="achar um texto" '
              u'onkeydown="if(event.key===\'Enter\'){event.preventDefault();ltBuscar();}">'
              u'<span id="ltN" class="sub"></span>'
              u'<form id="ltForm" method="post" action="/acao" style="margin-left:auto;display:flex;gap:8px">'
              u'<input type="hidden" name="id" value="%s"><input type="hidden" name="acao" value="app_textos">'
              u'<button id="ltSalvar" class="btn p" type="button" onclick="ltSalvar()" disabled>Salvar os textos</button>'
              u'</form></div>'
              u'<div class="bar2">'
              u'<span id="corN" class="sub"></span>'
              u'<form id="corForm" method="post" action="/acao" style="margin-left:auto;display:flex;gap:8px">'
              u'<input type="hidden" name="id" value="%s"><input type="hidden" name="acao" value="app_cores">'
              u'<button id="corBtn" class="btn" type="submit" disabled>Repintar</button></form>'
              u'<form id="imgForm" method="post" action="/upload-app/%s" enctype="multipart/form-data" style="display:none">'
              u'<input type="hidden" name="destino" id="imgDestino">'
              u'<input type="file" name="arquivo" id="imgArquivo" onchange="this.form.submit()"></form>'
              u'</div>'
              u'<div class="box" id="cxPrev"><iframe id="pv" src="/arq/%s"></iframe></div></div></div>'
              % (e(t["id"]), e(t["id"]), e(t["id"]), e(rel)))

    return pagina(u"Página do app: " + (t["entrada"].get("titulo") or t["id"]), corpo, "", D.contadores())
