# -*- coding: utf-8 -*-
"""Telas de edição: a página montada (checkout, pixel, paleta) e o ticket de construção antes de começar."""
import os
from painel import dados as D
from painel.ui import pagina, ic, e
from construcao import editar_pagina as EP

CSS = r"""<style>
.hv{background:var(--s2);border:1px solid var(--line);border-radius:var(--r2);padding:8px 10px;margin-bottom:8px}.hv .dif{font-size:12.5px;padding:2px 0 0 2px;word-break:break-word}
.hv .dm{color:var(--bad);text-decoration:line-through;text-decoration-color:rgba(255,122,107,.5)}.hv .dp{color:var(--ok)}.hv .dn{color:var(--mu)}
.campo{display:flex;flex-direction:column;gap:5px;margin:10px 0}.campo label{font-size:13px;color:var(--mu);font-weight:700}
.campo input[type=text],.campo textarea,.campo select{background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:9px 11px;border-radius:var(--r2);font-family:inherit;font-size:14px;width:100%}
.campo textarea{min-height:120px;font-family:ui-monospace,Consolas,monospace;font-size:12.5px}
.pal{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px;margin:8px 0}
.pal .v{display:flex;align-items:center;gap:8px;background:var(--s1);border:1px solid var(--line);border-radius:var(--r2);padding:7px 9px;font-size:12.5px}
.pal .v input[type=color]{width:34px;height:28px;border:0;background:none;padding:0;cursor:pointer}.pal .v input[type=text]{width:88px;background:var(--s2);border:1px solid var(--line);color:var(--tx);padding:4px 6px;border-radius:6px;font-family:ui-monospace,monospace;font-size:12px}
.pal .v code{color:var(--mu);flex:1;overflow:hidden;text-overflow:ellipsis}.pal .v .sw{width:18px;height:18px;border-radius:4px;border:1px solid rgba(255,255,255,.15)}
.pal .v{flex-wrap:wrap;cursor:pointer}.pal .v:hover,.pal .v.on{border-color:var(--warn);box-shadow:0 0 0 2px rgba(241,187,100,.25)}
.pal .v .onde{flex-basis:100%;font-size:11.5px;color:var(--mu2);line-height:1.3;margin-top:2px}.pal .v .onde b{color:var(--mu);font-weight:600}
.duas{display:grid;grid-template-columns:1fr 1fr;gap:14px}@media (max-width:820px){.duas{grid-template-columns:1fr}}
.edit2{display:grid;grid-template-columns:minmax(360px,480px) minmax(0,1fr);gap:22px;align-items:start}
.prev{position:sticky;top:14px}.prev .bar2{display:flex;gap:8px;align-items:center;margin-bottom:8px;color:var(--mu);font-size:13px}
.prev .bar2 button{background:var(--s2);border:1px solid var(--line2);color:var(--tx);border-radius:8px;padding:6px 10px;cursor:pointer;font-family:inherit;font-size:13px}.prev .bar2 button.on{border-color:var(--br);color:var(--br2)}
.prev .box{background:#fff;border:1px solid var(--line);border-radius:var(--r);overflow:hidden;height:calc(100vh - 80px);display:flex;justify-content:center}
.prev iframe{border:0;width:100%;height:100%;display:block;background:#fff}.prev .box.mob iframe{width:390px}
.pal{grid-template-columns:repeat(auto-fill,minmax(200px,1fr))}
@media (max-width:1100px){.edit2{grid-template-columns:1fr}.prev{position:static}.prev .box{height:70vh}}
</style>
<script>
function pv(){return document.getElementById('pv');}
function pulsoVivo(){var d=pvDoc();if(!d)return;var st=d.getElementById('__pulso');if(!st){st=d.createElement('style');st.id='__pulso';d.head.appendChild(st);}
 var on=document.querySelector('input[name="pulso_ativo"]');if(!on)return;var seg=document.querySelector('input[name="pulso_seg"]').value,esc=document.querySelector('input[name="pulso_escala"]').value;
 var alvos='.hero-mock,.plan.full .plan-mock';
 st.textContent=on.checked?('@keyframes pulsar{0%,100%{transform:scale(1)}50%{transform:scale('+esc+')}}'+alvos+'{animation:pulsar '+seg+'s ease-in-out infinite!important}'):('.hero-mock,.plan-mock{animation:none!important}');}
function recarregar(){pv().src=pv().src.split('?')[0]+'?t='+Date.now();}
function pvDoc(){try{return pv().contentDocument||pv().contentWindow.document;}catch(e){return null;}}
function espEl(){var d=pvDoc(),s=document.getElementById('espTit');if(!d||!s)return null;var hs=[...d.querySelectorAll('h1,h2,h3')].filter(function(h){return (h.textContent||'').trim();});return hs[parseInt(s.value,10)]||null;}
function espSel(){var s=document.getElementById('espTit'),o=s.options[s.selectedIndex],r=document.getElementById('espPx');r.value=o.dataset.px||0;document.getElementById('espV').textContent=r.value+' px';var el=espEl();if(el){el.scrollIntoView({block:'center',behavior:'smooth'});el.classList.add('__pvhl');setTimeout(function(){el.classList.remove('__pvhl');},1200);}}
function espVivo(){var r=document.getElementById('espPx');document.getElementById('espV').textContent=r.value+' px';var el=espEl();if(el)el.style.marginBottom=r.value+'px';}
function aplicarVar(nome,val){var d=pvDoc();if(d&&d.documentElement)d.documentElement.style.setProperty(nome,val);}
function aplicarTodas(){document.querySelectorAll('input[name^="pal:"]').forEach(function(i){aplicarVar(i.name.slice(4),i.value);});}
function sugerir(nome,val){var i=document.querySelector('input[name="pal:'+nome+'"]');if(!i)return;i.value=val;var c=i.previousElementSibling;if(c&&c.type==='color'&&/^#[0-9a-fA-F]{6}$/.test(val))c.value=val;aplicarVar(nome,val);}
function pvMob(on){var b=pv().parentElement;b.classList.toggle('mob',on);document.getElementById('bDesk').classList.toggle('on',!on);document.getElementById('bMob').classList.toggle('on',on);}
document.addEventListener('input',function(ev){var t=ev.target;if(!t||!t.name||t.name.indexOf('pal:')!==0)return;aplicarVar(t.name.slice(4),t.value);
 var c=t.previousElementSibling;if(c&&c.type==='color'&&/^#[0-9a-fA-F]{6}$/.test(t.value))c.value=t.value;});
document.addEventListener('DOMContentLoaded',function(){var f=pv();if(f)f.addEventListener('load',function(){aplicarTodas();montarMapa();if(editando)ligarEdicao();});});
var varMap=null;
function montarMapa(){var d=pvDoc();varMap={};if(!d)return;
 function walk(rules){for(var i=0;i<rules.length;i++){var r=rules[i];if(!(r.style&&r.selectorText)){if(r.cssRules)walk(r.cssRules);continue;}
  var txt=r.style.cssText||'';var m,rx=/var\((--[a-zA-Z0-9-]+)/g;while((m=rx.exec(txt))){(varMap[m[1]]=varMap[m[1]]||[]).push(r.selectorText);}}}
 for(var s=0;s<d.styleSheets.length;s++){try{walk(d.styleSheets[s].cssRules);}catch(e){}}
 if(!d.getElementById('__pvhl')){var st=d.createElement('style');st.id='__pvhl';/* este CSS entra no documento da OFERTA, dentro do iframe, onde os tokens do painel nao existem:
    var(--warn) ali e uma declaracao invalida, e outline-style volta a none, ou seja, o contorno
    simplesmente nao e desenhado. Aqui a cor vai escrita, e e a certa (o --warn do painel). */
 st.textContent='.__pvhl{outline:3px solid #F1BB64!important;outline-offset:-3px;box-shadow:0 0 0 5px rgba(241,187,100,.35)!important;transition:box-shadow .2s}';d.head.appendChild(st);}
 rotularOnde();}
function elementosDe(nome){var d=pvDoc();if(!d||!varMap)return [];var out=[],vistos=new Set();(varMap[nome]||[]).forEach(function(sel){try{d.querySelectorAll(sel).forEach(function(el){if(!vistos.has(el)){vistos.add(el);out.push(el);}});}catch(e){}});return out;}
function nomeBloco(el){var a=el.closest('section,header,footer,main>div,[id]');if(!a)return '';var n=a.id||(a.className&&typeof a.className==='string'?a.className.split(/\s+/)[0]:'')||a.tagName.toLowerCase();return n.replace(/[-_]/g,' ');}
function rotularOnde(){document.querySelectorAll('input[name^="pal:"]').forEach(function(i){var nome=i.name.slice(4);var els=elementosDe(nome);var blocos=[];els.forEach(function(el){var b=nomeBloco(el);if(b&&blocos.indexOf(b)<0)blocos.push(b);});
 var card=i.closest('.v');var o=card.querySelector('.onde');if(!o){o=document.createElement('div');o.className='onde';card.appendChild(o);}
 if(!els.length){o.innerHTML='<b>não usada</b> no CSS';return;}var vis=els.filter(function(el){return el.getBoundingClientRect().height>0;}).length;
 o.innerHTML='<b>'+(vis||els.length)+' elemento(s)</b> em: '+blocos.slice(0,4).join(', ')+(blocos.length>4?' +'+(blocos.length-4):'');});}
var fixo=null;
function limparHl(){var d=pvDoc();if(!d)return;d.querySelectorAll('.__pvhl').forEach(function(el){el.classList.remove('__pvhl');});document.querySelectorAll('.pal .v.on').forEach(function(c){c.classList.remove('on');});}
function destacar(nome,card,rolar){limparHl();var els=elementosDe(nome);els.forEach(function(el){el.classList.add('__pvhl');});if(card)card.classList.add('on');
 if(rolar){var f=els.filter(function(el){return el.getBoundingClientRect().height>0;})[0];if(f){var w=pvDoc().defaultView,rc=f.getBoundingClientRect();w.scrollTo({top:w.scrollY+rc.top-w.innerHeight/2+Math.min(rc.height,w.innerHeight*0.6)/2,behavior:'smooth'});}}}
document.addEventListener('mouseover',function(ev){var c=ev.target.closest?ev.target.closest('.pal .v'):null;if(!c||fixo)return;var i=c.querySelector('input[name^="pal:"]');if(i)destacar(i.name.slice(4),c,true);});
document.addEventListener('mouseout',function(ev){var c=ev.target.closest?ev.target.closest('.pal .v'):null;if(!c||fixo)return;if(ev.relatedTarget&&c.contains(ev.relatedTarget))return;limparHl();});
document.addEventListener('focusin',function(ev){var c=ev.target.closest?ev.target.closest('.pal .v'):null;if(!c)return;var i=c.querySelector('input[name^="pal:"]');if(i){fixo=c;destacar(i.name.slice(4),c,true);}});
document.addEventListener('focusout',function(ev){var c=ev.target.closest?ev.target.closest('.pal .v'):null;if(c&&fixo===c){fixo=null;limparHl();}});
var editando=false,orig=[],editados=new Set(),removidos=[];
function nosTexto(d){var out=[],w=d.createTreeWalker(d.body,NodeFilter.SHOW_TEXT,{acceptNode:function(n){var p=n.parentNode;if(!p)return NodeFilter.FILTER_REJECT;var tg=p.tagName;if(tg==='SCRIPT'||tg==='STYLE'||tg==='NOSCRIPT')return NodeFilter.FILTER_REJECT;return n.nodeValue.trim()?NodeFilter.FILTER_ACCEPT:NodeFilter.FILTER_REJECT;}});var n;while((n=w.nextNode()))out.push(n);return out;}
function textosDe(el){var out=[];for(var i=0;i<el.childNodes.length;i++){var n=el.childNodes[i];if(n.nodeType===3&&n.nodeValue.trim())out.push(n.nodeValue);}return out;}
function ligarEdicao(){var d=pvDoc();if(!d)return;var pais=[],vistos=new Set();nosTexto(d).forEach(function(n){var p=n.parentNode;if(p&&!vistos.has(p)){vistos.add(p);pais.push(p);}});
 orig=pais.map(function(p){var anc=[],el=p;for(var k=0;k<3&&el&&el!==d.body;k++){anc.push(el);el=el.parentNode;}return {p:p,vals:textosDe(p),anc:anc};});d.designMode='on';editados=new Set();
 d.addEventListener('input',function(){var sel=d.getSelection();var n=sel&&sel.anchorNode;if(!n)return;var el=n.nodeType===3?n.parentNode:n;while(el&&el!==d.body){editados.add(el);el=el.parentNode;}});
 d.addEventListener('click',function(ev){var a=ev.target&&ev.target.closest?ev.target.closest('a'):null;if(a)ev.preventDefault();},true);
 d.querySelectorAll('a[href]').forEach(function(a){a.setAttribute('data-href-ed',a.getAttribute('href'));a.removeAttribute('href');});
 d.addEventListener('click',function(ev){if(!ev.altKey)return;var el=ev.target.closest('.stepcard,.step,.bcard,.fcard,.card,.testi-card,.faq-item,li,blockquote,p,h2,h3');if(!el)return;ev.preventDefault();ev.stopPropagation();
  if(el.classList.contains('cta')||el.querySelector('.cta')||el.closest('.plan')){alert('Os cards dos planos e os botões de compra não podem ser removidos; edite só o texto.');return;}
  var txt=(el.textContent||'').replace(/\s+/g,' ').trim().slice(0,60);if(!confirm('Remover este bloco da página?\n\n'+(txt||'(bloco sem texto)')))return;
  removidos.push({tag:el.tagName.toLowerCase(),cls:el.className||'',txt:txt});editados.add(el);el.remove();},true);
 var av=document.getElementById('avisoEd');if(av)av.style.display='';
 var el=document.getElementById('bEdit');el.classList.add('on');el.textContent='Editando textos';document.getElementById('bSalvarT').style.display='';}
function mesclarNovos(x){var origEls=orig.map(function(o){return o.p;});var n=0,s=x.p.nextSibling,d=x.p.ownerDocument;
 while(s){var prox=s.nextSibling;
  if(s.nodeType===1){if(origEls.indexOf(s)>=0||origEls.some(function(o){return s.contains(o);}))break;
   if((s.textContent||'').trim()){x.p.appendChild(d.createElement('br'));while(s.firstChild)x.p.appendChild(s.firstChild);n++;}s.remove();}
  else if(s.nodeType===3){if(s.nodeValue.trim()){x.p.appendChild(d.createElement('br'));x.p.appendChild(s);n++;}else s.remove();}
  else break;
  s=prox;}
 return n;}
function editarTextos(){if(editando)return;editando=true;ligarEdicao();}
function salvarTextos(){var pares=[],avisos=[];
 var soRelogio=function(v){return /^[\d\s:.,%]+$/.test(v.join(' '));};
 var foiEditado=function(x){return x.anc.some(function(el){return editados.has(el);});};
 var seen={};orig.forEach(function(x){x.ns=x.vals.map(function(v){var k=seen[v]||0;seen[v]=k+1;return k;});});
 orig.forEach(function(x){
  var tag=x.p.tagName?x.p.tagName.toLowerCase():'';var ehCta=x.p.classList&&x.p.classList.contains('cta');
  if(!x.p.isConnected){if(ehCta){avisos.push('o botão "'+x.vals.join(' ').slice(0,30)+'" não pode ser removido; ele volta ao salvar');return;}if(foiEditado(x))x.vals.forEach(function(v,i){pares.push({a:v,b:'',el:tag,n:x.ns[i]});});return;}
  var nMesc=x.p.isConnected?mesclarNovos(x):0;var cur=textosDe(x.p);if(cur.join('\u0001')===x.vals.join('\u0001'))return;
  if(editados.size?!foiEditado(x):(soRelogio(x.vals)||soRelogio(cur)))return;
  if(!cur.length&&!x.p.textContent.trim()){if(ehCta){avisos.push('botão sem texto: o texto original fica');return;}x.vals.forEach(function(v,i){pares.push({a:v,b:'',el:tag,n:x.ns[i]});});return;}
  if(cur.length===x.vals.length){for(var i=0;i<cur.length;i++)if(cur[i]!==x.vals[i])pares.push({a:x.vals[i],b:cur[i],n:x.ns[i]});return;}
  var rem=x.vals.filter(function(v){return cur.indexOf(v)<0;}),add=cur.filter(function(v){return x.vals.indexOf(v)<0;});
  if(rem.length===1){pares.push({a:rem[0],b:add.join(nMesc?'\n':' '),n:x.ns[x.vals.indexOf(rem[0])]});return;}
  if(nMesc&&rem.length===x.vals.length&&add.length){pares.push({a:rem[0],b:add.join('\n'),n:x.ns[x.vals.indexOf(rem[0])]});rem.slice(1).forEach(function(v){pares.push({a:v,b:'',n:x.ns[x.vals.indexOf(v)]});});return;}
  rem.forEach(function(v){pares.push({a:v,b:'',n:x.ns[x.vals.indexOf(v)]});});
  if(add.length)avisos.push('texto novo sem lugar no HTML: '+add.join(' ').slice(0,50));});
 if(!pares.length&&!removidos.length){alert('Nenhum texto mudou.'+(avisos.length?'\n\nNão consegui mapear: '+avisos.join(' | '):'')+'\n\nDica: clique em "Editar textos", clique no texto dentro da página, digite e só então "Salvar textos". Se a página do painel estava aberta há muito tempo, recarregue-a (F5) e tente de novo.');return;}
 if(avisos.length&&!confirm('Vou gravar '+pares.length+' mudança(s). Estas não consegui mapear (ficam como estavam): '+avisos.join(' | ')+'\n\nContinuar?'))return;
 var f=document.createElement('form');f.method='post';f.action='/acao';
 [['acao','salvar_textos'],['id',document.querySelector('input[name="id"]').value],['pares',JSON.stringify(pares)],['blocos',JSON.stringify(removidos)],['volta',location.pathname]].forEach(function(p){var i=document.createElement('input');i.type='hidden';i.name=p[0];i.value=p[1];f.appendChild(i);});
 document.body.appendChild(f);f.submit();}
</script>"""


def _hex(v):
    """Cor para o seletor: #abc vira #aabbcc; rgba(r,g,b,a) vira o hex dos componentes (o seletor não tem alfa)."""
    import re
    v = (v or "").strip()
    if re.match(r"^#[0-9a-fA-F]{6}$", v): return v
    m = re.match(r"^#([0-9a-fA-F])([0-9a-fA-F])([0-9a-fA-F])$", v)
    if m: return "#" + "".join(c * 2 for c in m.groups())
    m = re.match(r"^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", v)
    if m: return "#%02x%02x%02x" % tuple(min(255, int(x)) for x in m.groups())
    # estes hexadecimais NAO sao da paleta do painel: sao os nomes de cor do CSS que o editor de
    # paleta da OFERTA precisa traduzir para o seletor. Nao viram token.
    nomes = {"white": "#ffffff", "black": "#000000", "red": "#ff0000", "transparent": "#ffffff"}
    return nomes.get(v.lower(), "#000000")


def _historico(t, pasta):
    """Últimas versões da página: o que mudou depois de cada uma e o botão de voltar para ela."""
    from construcao import historico_pagina as H
    vs = H.listar(pasta)
    corpo = u'<h2 style="margin-top:22px">%s Histórico da página</h2><p class="sub">Toda mudança feita aqui guarda a versão anterior (ficam as últimas %d). Cada linha mostra o que mudou depois daquela versão; "Voltar" devolve a página exatamente como estava nela.</p>' % (ic("clock"), H.N)
    if not vs: return corpo + u'<div class="empty">nenhuma versão guardada ainda: a primeira entra na próxima mudança</div>'
    for v in vs:
        difs = u"".join(u'<div class="dif %s">%s</div>' % ({"-": "dm", "+": "dp"}.get(sn, "dn"), e((u"tirou: " if sn == "-" else u"entrou: " if sn == "+" else u"") + tx[:140])) for sn, tx in v["difs"]) or u'<div class="dif dn">igual à versão seguinte</div>'
        corpo += (u'<div class="hv"><div class="row" style="gap:10px"><b>%s</b><span class="sub" style="margin:0">%s%s</span>%s</div>%s</div>'
                  % (e(v["quando"]), e(v["acao"]), (u" · " + e(v["quem"])) if v["quem"] else u"",
                     u'<span class="tag" style="margin-left:auto">é a atual</span>' if v["igual_atual"] else
                     u'<form class="inl" method="post" action="/acao" style="margin-left:auto"><input type="hidden" name="id" value="%s"><input type="hidden" name="versao" value="%s"><button class="btn q" name="acao" value="restaurar_pagina" style="padding:5px 10px;font-size:12.5px" onclick="return confirm(&quot;Voltar a página para a versão de %s? A versão atual fica guardada no histórico.&quot;)">%s Voltar para esta</button></form>' % (e(t["id"]), e(v["id"]), e(v["quando"]), ic("refresh")),
                     difs))
    return corpo


def editar_pagina(t, aviso=""):
    import json as _j
    pasta = D.pasta_oferta(t); d = EP.ler(pasta)
    if not d: return None
    en = t["entrada"]
    corpo = CSS
    if aviso: corpo += u'<div class="dec" style="margin-bottom:12px">%s %s</div>' % (ic("spark"), e(aviso))
    corpo += (u'<p class="row"><a href="/construcao/%s">%s construção</a><a href="/carrossel/%s" style="margin-left:14px">%s carrosséis</a><a class="btn" style="margin-left:auto" href="/arq/%s/pagina/index.html" target="_blank">%s Abrir a página</a></p>'
              % (e(t["id"]), ic("back"), e(t["id"]), ic("img"), e(D.rel(pasta)), ic("ext")))
    corpo += u'<div class="edit2"><div>'
    corpo += u'<form method="post" action="/acao"><input type="hidden" name="id" value="%s"><input type="hidden" name="acao" value="salvar_pagina">' % e(t["id"])
    corpo += u'<h2 style="margin-top:0">%s Checkout e pixel</h2><div class="duas">' % ic("ext")
    corpo += (u'<div class="campo"><label>Link do checkout do plano BÁSICO (%s)</label><input type="text" name="checkout_basico" value="%s" placeholder="https://..."></div>'
              u'<div class="campo"><label>Link do checkout do plano COMPLETO (%s)</label><input type="text" name="checkout_completo" value="%s" placeholder="https://..."></div></div>'
              % (e(en.get("preco_basico") or u"preço na página"), e(d["checkout_basico"]), e(en.get("preco_completo") or u"preço na página"), e(d["checkout_completo"])))
    corpo += (u'<div class="campo"><label>Pixel / traqueamento (cole o bloco inteiro; entra no topo do &lt;head&gt;, logo depois do charset, entre marcadores; pode ser trocado depois)</label>'
              u'<textarea name="pixel" placeholder="<script>...</script>">%s</textarea></div>' % e(d["pixel"]))
    # matemática do ticket
    from construcao import precos_pagina as PP
    mt = PP.ler(pasta)
    if mt:
        f = mt["fmt"]
        ref_txt = (e(f(mt["referencia"])) if mt["referencia"] else u"?") + (
            u" (o próprio preço do básico: o card não anuncia âncora)" if mt.get("referencia_inferida") else u"")
        corpo += (u'<h2 style="margin-top:22px">%s Matemática do ticket</h2><p class="sub">Hoje: referência do produto %s; %d bônus somando %s; completo de %s por %s (economia %s); básico de %s por %s (economia %s).</p>'
                  u'<div class="duas"><div class="campo"><label>Economia a mostrar no COMPLETO</label><input type="text" name="economia_completo" placeholder="ex.: 120"></div>'
                  u'<div class="campo"><label>Economia a mostrar no BÁSICO (opcional)</label><input type="text" name="economia_basico" placeholder="ex.: 20"></div></div>'
                  u'<p class="sub">Os valores dos 6 bônus são recalculados na mesma proporção para a economia do completo fechar exatamente; a âncora e o "você economiza" dos dois cards são reescritos. Entra no "Salvar na página".</p>'
                  % (ic("doc"), ref_txt, len(mt["bonus"]), e(f(mt["soma_bonus"])),
                     e(f(mt["ancora_completo"]) if mt["ancora_completo"] else u"?"), e(f(mt["preco_completo"]) if mt["preco_completo"] else u"?"), e(f(mt["economia_completo"]) if mt["economia_completo"] is not None else u"?"),
                     e(f(mt["referencia"]) if mt["referencia"] else u"?"), e(f(mt["preco_basico"]) if mt["preco_basico"] else u"?"), e(f(mt["economia_basico"]) if mt["economia_basico"] is not None else u"?")))
    # efeitos
    pu = d.get("pulso") or {}
    corpo += (u'<h2 style="margin-top:22px">%s Efeitos</h2><div class="campo"><label><input type="checkbox" name="pulso_ativo" value="1"%s onchange="pulsoVivo()"> Mockup principal pulsando</label>'
              u'<div class="alts"><label>Velocidade <input type="range" name="pulso_seg" min="0.6" max="4" step="0.1" value="%s" oninput="pulsoVivo();this.nextElementSibling.textContent=this.value+\' s por batida\'"><span>%s s por batida</span></label>'
              u'<label>Intensidade <input type="range" name="pulso_escala" min="1.01" max="1.08" step="0.005" value="%s" oninput="pulsoVivo()"></label>'
              u'<span class="sub" style="margin:0">Pulsa o mockup do completo: no hero e no card do plano completo.</span></div></div>'
              % (ic("spark"), " checked" if pu.get("ativo") else "", pu.get("seg", 2.0), pu.get("seg", 2.0), pu.get("escala", 1.035)))
    # paleta
    corpo += u'<h2 style="margin-top:22px">%s Paleta da página</h2><p class="sub">Passe o mouse ou clique numa cor: o preview rola até o bloco e contorna em amarelo tudo que usa essa cor. Troque e salve; "Restaurar" volta à paleta original.</p>' % ic("img")
    sug = d.get("sugerida") or {}
    corpo += u'<div class="pal">'
    for k, v in d["paleta"].items():
        hx = _hex(v); s = sug.get("paleta", {}).get(k)
        corpo += (u'<div class="v"><input type="color" value="%s" oninput="this.nextElementSibling.value=this.value;aplicarVar(this.nextElementSibling.name.slice(4),this.value)"><input type="text" name="pal:%s" value="%s"><code>%s</code>%s</div>'
                  % (hx, e(k), e(v), e(k[2:]), (u'<span class="sw" title="sugestão: %s (clique para testar)" style="background:%s;cursor:pointer" onclick="sugerir(%s,%s)"></span>' % (e(s), e(s), e(_j.dumps(k)), e(_j.dumps(s)))) if s and s != v else u""))
    corpo += u'</div>'
    corpo += (u'<div class="row" style="margin:14px 0;gap:8px"><button class="btn p" type="submit">%s Salvar na página</button>'
              u'<button class="btn q" type="submit" name="restaurar" value="1">%s Restaurar paleta original</button></div></form>' % (ic("check"), ic("refresh")))
    # sugestão por IA
    corpo += u'<h3 style="margin-top:18px">%s Paleta recomendada por IA</h3>' % ic("spark")
    if d.get("sugerindo"):
        corpo += u'<div class="dec">Gerando a sugestão (1 a 2 min). Recarregue a página.</div>'
    elif sug:
        corpo += (u'<div class="dec"><b>%s</b> (%s)<br>%s<div class="pal" style="margin-top:10px">%s</div>'
                  u'<div class="row" style="gap:8px;margin-top:8px"><button type="button" class="btn" onclick="%s">%s Testar no preview</button><form class="inl" method="post" action="/acao"><input type="hidden" name="id" value="%s"><button class="btn p" name="acao" value="aplicar_paleta">%s Aplicar esta paleta</button></form>'
                  u'<form class="inl" method="post" action="/acao"><input type="hidden" name="id" value="%s"><button class="btn q" name="acao" value="paleta_ia">%s Sugerir outra</button></form></div></div>'
                  % (e(sug.get("nome")), e(sug.get("quando")), e(sug.get("motivo")),
                     u"".join(u'<div class="v"><span class="sw" style="background:%s"></span><code>%s</code><span style="font-family:monospace">%s</span></div>' % (e(v), e(k[2:]), e(v)) for k, v in sug["paleta"].items()),
                     e(u";".join(u"sugerir(%s,%s)" % (_j.dumps(k), _j.dumps(v)) for k, v in sug["paleta"].items())), ic("eye"), e(t["id"]), ic("check"), e(t["id"]), ic("refresh")))
    else:
        corpo += (u'<form class="inl" method="post" action="/acao"><input type="hidden" name="id" value="%s"><button class="btn" name="acao" value="paleta_ia">%s Recomendar paleta com base na oferta</button></form>'
                  % (e(t["id"]), ic("spark")))
    # espaçamento abaixo dos títulos
    tits = EP.titulos(pasta)
    if tits:
        ops = u"".join(u'<option value="%d" data-px="%s">%s: %s</option>' % (x["i"], x["espaco"] if x["espaco"] is not None else "", x["tag"], e(x["texto"][:60])) for x in tits)
        corpo += (u'<h2 style="margin-top:22px">%s Espaçamento</h2><p class="sub">Espaço entre um título e o que vem embaixo dele (o editor de textos não guarda linhas vazias; o espaço é feito aqui). Escolha o título, arraste e veja no preview; Salvar grava.</p>'
                  u'<form method="post" action="/acao" class="row" style="gap:8px;flex-wrap:wrap;align-items:center"><input type="hidden" name="id" value="%s">'
                  u'<select name="titulo" id="espTit" onchange="espSel()" style="max-width:360px">%s</select>'
                  u'<input type="range" name="px" id="espPx" min="0" max="80" step="2" value="0" oninput="espVivo()"><span id="espV" class="sub" style="margin:0;min-width:48px">0 px</span>'
                  u'<button class="btn q" name="acao" value="salvar_espaco">%s Salvar</button></form>' % (ic("move"), e(t["id"]), ops, ic("check")))
    corpo += _historico(t, pasta)
    corpo += (u'</div><div class="prev"><div class="bar2"><span>Ao vivo: a paleta muda na hora. "Editar textos" deixa você clicar e digitar direto na página; "Salvar textos" grava.</span>'
              u'<span style="margin-left:auto"></span><button type="button" id="bDesk" class="on" onclick="pvMob(false)">Desktop</button><button type="button" id="bMob" onclick="pvMob(true)">Celular 390</button>'
              u'<button type="button" onclick="recarregar()">Recarregar</button><button type="button" id="bEdit" onclick="editarTextos()">Editar textos</button><span id="avisoEd" style="display:none;font-size:12px;color:var(--mu2)">Alt+clique num card ou bullet remove o bloco inteiro · Enter dentro de um texto vira quebra de linha</span><button type="button" id="bSalvarT" style="display:none;border-color:var(--br);color:var(--br2)" onclick="salvarTextos()">Salvar textos</button></div><div class="box"><iframe id="pv" src="/arq/%s/pagina/index.html"></iframe></div></div></div>'
              % e(D.rel(pasta)))
    return pagina(u"Página: %s" % (en.get("titulo") or t["id"]), corpo, "construcoes", D.contadores(), sub=u"Checkout, pixel e paleta da página montada. As mudanças entram direto no pagina/index.html desta construção.")


def editar_ticket(t, aviso=""):
    en = t["entrada"]; m = en.get("modelagem") or {}
    corpo = CSS
    if aviso: corpo += u'<div class="dec" style="margin-bottom:12px">%s %s</div>' % (ic("spark"), e(aviso))
    corpo += u'<p class="row"><a href="/construcao/%s">%s construção</a></p>' % (e(t["id"]), ic("back"))
    corpo += u'<form method="post" action="/acao"><input type="hidden" name="id" value="%s"><input type="hidden" name="acao" value="salvar_ticket">' % e(t["id"])
    corpo += u'<div class="campo"><label>Título da oferta</label><input type="text" name="titulo" value="%s"></div>' % e(en.get("titulo", ""))
    corpo += u'<div class="campo"><label>Headline (da modelagem aprovada)</label><input type="text" name="headline" value="%s"></div>' % e(m.get("headline", ""))
    corpo += u'<div class="campo"><label>Persona</label><input type="text" name="persona" value="%s"></div>' % e(m.get("nome", ""))
    from construcao import idiomas as I
    moeda = en.get("moeda") or I.dados(I.de_entrada(en))["moeda"]      # a oferta francesa é EUR: sem a opção, salvar virava BRL
    corpo += (u'<div class="duas"><div class="campo"><label>Moeda</label><select name="moeda">%s</select></div>'
              u'<div class="campo"><label>Ticket: básico / completo</label><div class="row" style="gap:8px"><input type="text" name="preco_basico" value="%s" placeholder="27,90" style="width:120px"><input type="text" name="preco_completo" value="%s" placeholder="37,90" style="width:120px"></div></div></div>'
              % (D.opcoes_moeda(moeda), e(en.get("preco_basico_num", "")), e(en.get("preco_completo_num", ""))))
    corpo += (u'<div class="campo"><label>Instruções para o agente (entram no preâmbulo de todos os passos e prevalecem sobre as regras padrão)</label>'
              u'<textarea name="instrucoes" placeholder="Ex.: os bônus devem ser todos em formato de checklist; não usar a palavra estagiário; o principal se chama ...">%s</textarea></div>' % e(en.get("instrucoes", "")))
    corpo += u'<div class="row" style="margin:14px 0"><button class="btn p" type="submit">%s Salvar</button></div></form>' % ic("check")
    return pagina(u"Editar: %s" % (en.get("titulo") or t["id"]), corpo, "construcoes", D.contadores(), sub=u"Só antes de a construção começar. O que você mudar aqui é o que o agente vai ler.")


CSS_CARR = r"""<style>
.thumbs{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}.thumb{position:relative;width:96px;background:var(--s1);border:1px solid var(--line);border-radius:8px;padding:4px}
.thumb img{width:100%;height:120px;object-fit:contain;display:block;background:var(--bg);border-radius:5px}.thumb .ctl{display:flex;justify-content:space-between;margin-top:4px}
.thumb .ctl button{background:var(--s2);border:1px solid var(--line2);color:var(--tx);border-radius:6px;width:26px;height:24px;cursor:pointer;font-size:12px}.thumb .ctl button.x{color:var(--bad)}
.pick{display:grid;grid-template-columns:repeat(auto-fill,minmax(92px,1fr));gap:8px;margin:8px 0;max-height:420px;overflow:auto;padding:4px;border:1px solid var(--line);border-radius:var(--r)}
.pick label{display:block;position:relative;cursor:pointer}.pick img{width:100%;height:118px;object-fit:contain;background:var(--bg);border-radius:6px;display:block;border:2px solid transparent}
.pick input{position:absolute;top:6px;left:6px;width:18px;height:18px;accent-color:var(--br)}.pick input:checked+img{border-color:var(--br)}
.pick label.usada img{opacity:.45;border-color:var(--br)}.pick label.usada .no{position:absolute;top:6px;right:6px;background:var(--br);color:#fff;font-size:10px;font-weight:700;padding:2px 6px;border-radius:999px}.pick small{display:block;font-size:10.5px;color:var(--mu2);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.carr{background:var(--s1);border:1px solid var(--line);border-radius:var(--r);padding:12px 14px;margin:10px 0}
.alts{display:flex;gap:14px;flex-wrap:wrap;align-items:center;font-size:13px;color:var(--mu)}.alts input[type=range]{width:150px;accent-color:var(--br)}
</style>
<script>
function mv(btn,d){var th=btn.closest('.thumb'),p=th.parentNode,alvo=d<0?th.previousElementSibling:th.nextElementSibling;if(!alvo)return;if(d<0)p.insertBefore(th,alvo);else p.insertBefore(alvo,th);}
function rmv(btn){var th=btn.closest('.thumb');if(th.parentNode.children.length<=1){alert('Deixe pelo menos uma imagem; para tirar o carrossel inteiro use Remover carrossel.');return;}th.remove();}
function altViva(idx,nome,v,lab){var d=pvDoc();if(d){var m=d.querySelectorAll('.marquee')[idx];if(m)m.style.setProperty(nome,v+'px');}if(lab)lab.textContent=v+' px';}
function marcarGrupo(g,on){document.querySelectorAll('.pick input[data-grupo="'+g+'"]').forEach(function(i){i.checked=on;});}
function desmarcar(){document.querySelectorAll('.pick input').forEach(function(i){i.checked=false;});}
document.addEventListener('DOMContentLoaded',function(){var f=pv();if(!f)return;f.addEventListener('load',function(){var d=pvDoc();if(d&&!d.getElementById('__alt')){var st=d.createElement('style');st.id='__alt';st.textContent='.marquee .a4-livre{height:var(--alt,500px)}@media(max-width:640px){.marquee .a4-livre{height:var(--altm,400px)}}';d.head.appendChild(st);}});});
</script>"""


def _json(x):
    import json
    return json.dumps(x, ensure_ascii=False)


def carrossel(t, aviso=""):
    from construcao import carrossel as C
    pasta = D.pasta_oferta(t); en = t["entrada"]
    if not os.path.exists(os.path.join(pasta, "pagina", "index.html")): return None
    cs, secs = C.listar(pasta); fts = C.fontes(pasta)
    rel = D.rel(pasta)
    corpo = CSS + CSS_CARR
    if aviso: corpo += u'<div class="dec" style="margin-bottom:12px">%s %s</div>' % (ic("spark"), e(aviso))
    corpo += (u'<p class="row"><a href="/construcao/%s">%s construção</a><a href="/pagina/%s" style="margin-left:14px">%s checkout, pixel e paleta</a><a class="btn" style="margin-left:auto" href="/arq/%s/pagina/index.html" target="_blank">%s Abrir a página</a></p>'
              % (e(t["id"]), ic("back"), e(t["id"]), ic("doc"), e(rel), ic("ext")))
    corpo += u'<div class="edit2"><div>'
    if not cs: corpo += u'<div class="empty">A página não tem carrossel. Crie um abaixo.</div>'
    for c in cs:
        thumbs = u"".join(u'<div class="thumb"><input type="hidden" name="img" value="%s"><img src="/arq/%s/pagina/%s" alt="" title="%s"><div class="ctl"><button type="button" onclick="mv(this,-1)" title="para a esquerda">&larr;</button><button type="button" class="x" onclick="rmv(this)" title="tirar">&times;</button><button type="button" onclick="mv(this,1)" title="para a direita">&rarr;</button></div></div>'
                          % (e(i["src"]), e(rel), e(i["src"]), e(i["alt"] or i["src"])) for i in c["imgs"])
        corpo += (u'<div class="carr"><form method="post" action="/acao"><input type="hidden" name="id" value="%s"><input type="hidden" name="idx" value="%d">'
                  u'<div class="row"><b>Carrossel %d</b><span class="sub" style="margin:0 0 0 8px">na seção "%s" · %d imagens</span></div>'
                  u'<div class="thumbs">%s</div>'
                  u'<div class="alts"><label>Altura no desktop <input type="range" name="alt" min="200" max="720" step="10" value="%d" oninput="altViva(%d,&quot;--alt&quot;,this.value,this.nextElementSibling)"><span>%d px</span></label>'
                  u'<label>No celular <input type="range" name="altm" min="140" max="520" step="10" value="%d" oninput="altViva(%d,&quot;--altm&quot;,this.value,this.nextElementSibling)"><span>%d px</span></label></div>'
                  u'<div class="row" style="margin-top:10px;gap:8px"><button class="btn p" name="acao" value="salvar_carrossel">%s Salvar carrossel %d</button>'
                  u'<button class="btn q" name="acao" value="remover_carrossel" onclick="return confirm(&quot;Remover o carrossel %d da página?&quot;)">%s Remover carrossel</button></div></form></div>'
                  % (e(t["id"]), c["idx"], c["idx"] + 1, e(c["secao"]), len(c["imgs"]), thumbs, c["alt"], c["idx"], c["alt"], c["altm"], c["idx"], c["altm"], ic("check"), c["idx"] + 1, c["idx"] + 1, ic("trash")))
    grupos = []
    for f in fts:
        if f["grupo"] not in grupos: grupos.append(f["grupo"])
    def _pick(f):
        em = C.onde_esta(pasta, cs, f["rel"])
        badge = (u'<span class="no" title="já está no carrossel %s">carrossel %s</span>' % (u", ".join(str(i + 1) for i in em), u", ".join(str(i + 1) for i in em))) if em else u""
        return (u'<label class="%s"><input type="checkbox" name="add" value="%s" data-grupo="%s"><img loading="lazy" src="/arq/%s/%s" alt="">%s<small>%s</small></label>'
                % (u"usada" if em else u"", e(f["rel"]), e(f["grupo"]), e(rel), e(f["rel"]), badge, e(os.path.basename(f["rel"]))))
    pick = u"".join(_pick(f) for f in fts)
    n_usadas = sum(1 for f in fts if C.onde_esta(pasta, cs, f["rel"]))
    destinos = u"".join(u'<option value="c:%d">adicionar ao carrossel %d</option>' % (c["idx"], c["idx"] + 1) for c in cs)
    destinos += u"".join(u'<option value="nc:%d">novo carrossel logo abaixo do carrossel %d</option>' % (c["idx"], c["idx"] + 1) for c in cs)
    destinos += u"".join(u'<option value="s:%d">nova seção depois de: %s</option>' % (i, e(s[:60])) for i, s in enumerate(secs))
    atalhos = u" ".join(u'<button type="button" class="btn q" onclick="marcarGrupo(%s,true)">marcar %s</button>' % (e(_json(g)), e(g)) for g in grupos)
    corpo += (u'<h2 style="margin-top:22px">%s Adicionar imagens</h2><p class="sub">%d imagens disponíveis: as páginas geradas do entregável e dos bônus (o entregável completo aparece aqui quando for produzido) e as que a página já usa. As marcadas "carrossel N" já estão na página (%d).</p>'
              u'<form method="post" action="/acao"><input type="hidden" name="id" value="%s"><input type="hidden" name="acao" value="add_carrossel">'
              u'<div class="row" style="gap:6px;flex-wrap:wrap;margin-bottom:6px">%s <button type="button" class="btn q" onclick="desmarcar()">desmarcar tudo</button></div>'
              u'<div class="pick">%s</div>'
              u'<div class="campo"><label>Para onde</label><select name="destino">%s</select></div>'
              u'<div class="duas"><div class="campo"><label>Título da seção nova (opcional, só para "nova seção")</label><input type="text" name="titulo" placeholder="Ex.: VEJA TAMBÉM OS BÔNUS QUE VOCÊ RECEBE"></div>'
              u'<div class="campo"><label>Altura do carrossel novo (desktop / celular, px)</label><div class="row" style="gap:8px"><input type="text" name="alt" value="500" style="width:90px"><input type="text" name="altm" value="400" style="width:90px"></div></div></div>'
              u'<div class="row" style="margin:12px 0"><button class="btn p" type="submit">%s Adicionar</button></div></form>'
              % (ic("img"), len(fts), n_usadas, e(t["id"]), atalhos, pick, destinos, ic("plus")))
    corpo += (u'</div><div class="prev"><div class="bar2"><span>Altura muda ao vivo; imagens e ordem entram ao salvar.</span><span style="margin-left:auto"></span>'
              u'<button type="button" id="bDesk" class="on" onclick="pvMob(false)">Desktop</button><button type="button" id="bMob" onclick="pvMob(true)">Celular 390</button><button type="button" onclick="recarregar()">Recarregar</button>'
              u'<button type="button" id="bEdit" onclick="editarTextos()">Editar textos</button><span id="avisoEd" style="display:none;font-size:12px;color:var(--mu2)">Alt+clique num card ou bullet remove o bloco inteiro · Enter dentro de um texto vira quebra de linha</span><button type="button" id="bSalvarT" style="display:none;border-color:var(--br);color:var(--br2)" onclick="salvarTextos()">Salvar textos</button></div>'
              u'<div class="box"><iframe id="pv" src="/arq/%s/pagina/index.html"></iframe></div></div></div>' % e(rel))
    corpo = corpo.replace(u'Altura muda ao vivo; imagens e ordem entram ao salvar.', u'Altura muda ao vivo; imagens e ordem entram ao salvar. "Editar textos" deixa você digitar direto na página.')
    return pagina(u"Carrosséis: %s" % (en.get("titulo") or t["id"]), corpo, "construcoes", D.contadores(), sub=u"Troque, reordene e redimensione as imagens dos carrosséis, ou crie outro carrossel em qualquer ponto da página.")
