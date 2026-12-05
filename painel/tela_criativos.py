# -*- coding: utf-8 -*-
"""Fase 4: tela de criativos de uma construção (takes da oferta + criativos produzidos, com revisão pontual)."""
import os, re, urllib.parse
from datetime import datetime
from painel import dados as D
from painel.ui import pagina, ic, e
from construcao import criativos as C
from construcao import copy_criativo as CC
from construcao import banco_ugc as B
from construcao import previa_ugc as PU

CSS = r"""<style>
/* O cabecalho de secao: icone, titulo, contador, regua ate a borda e, na direita, o que age ali. As
   quatro secoes da aba usam o mesmo, para a pagina ter um ritmo so. */
.tsec{display:flex;align-items:center;gap:12px;margin:32px 0 12px}
.tsec h2{margin:0;font-size:17px}
.tsec .conta{font-family:var(--mono);font-size:11.5px;color:var(--mu2);background:var(--s2);border:1px solid var(--line);padding:2px 8px;border-radius:20px}
.tsec .regua{flex:1;height:1px;background:var(--line)}
/* A lista de copys escritas. Fechada, a linha diz o gancho, o tamanho e se ha problema; aberta, a
   narracao vem em tamanho de leitura e a procedencia fica abaixo, mais apagada. */
.lcopys{border:1px solid var(--line);border-radius:var(--r2);overflow:hidden;margin-top:14px}
.lcopys .cap{display:flex;align-items:baseline;gap:10px;padding:10px 14px;background:var(--s2);border-bottom:1px solid var(--line);font-size:13px;color:var(--mu)}
.lcopys .cap b{color:var(--tx);font-size:14px}
.lcopys .cap .arq{margin-left:auto;font-family:var(--mono);font-size:11.5px;color:var(--mu2)}
.lcopy{border-bottom:1px solid var(--line)}
.lcopy:last-child{border-bottom:0}
.lcopy>summary{display:flex;align-items:center;gap:12px;padding:10px 14px;cursor:pointer;list-style:none}
.lcopy>summary::-webkit-details-marker{display:none}
.lcopy>summary:hover{background:var(--s1)}
.lcopy .ch{flex:0 0 10px;color:var(--mu2);font-size:11px;transition:transform .12s}
.lcopy[open]>summary{background:var(--s2);box-shadow:inset 2px 0 0 var(--br)}
.lcopy[open] .ch{transform:rotate(90deg)}
.lcopy .num{font-family:var(--mono);font-size:11.5px;color:var(--mu2);flex:0 0 18px}
.lcopy .gan{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:14px}
.lcopy .tempo{font-family:var(--mono);font-size:12px;color:var(--mu);white-space:nowrap}
.lcopy .pt{width:6px;height:6px;border-radius:50%;flex:0 0 6px;background:transparent}
.lcopy .pt.av{background:var(--warn)}
.lcopy .usar{border:1px solid var(--line2);background:var(--s2);color:var(--mu);font-size:11.5px;font-weight:700;padding:4px 10px;border-radius:var(--r2);font-family:inherit;cursor:pointer}
.lcopy .usar:hover{color:var(--tx);border-color:var(--br)}
.lcopy .refazer{border:1px solid transparent;background:none;color:var(--mu2);font-size:11.5px;padding:4px 8px;border-radius:var(--r2);font-family:inherit;cursor:pointer}
.lcopy .refazer:hover{color:var(--warn);border-color:var(--line2)}
.lcopy .corpo{padding:2px 16px 16px 44px;background:var(--s2)}
.lcopy .narra{font-size:15px;line-height:1.6;max-width:68ch;margin:6px 0 14px;white-space:pre-wrap}
.lcopy .proc{border-top:1px dashed var(--line2);padding-top:10px;color:var(--mu2);font-size:12.5px;line-height:1.55;white-space:pre-wrap;max-width:84ch;margin:0}
.lcopy .conf{color:var(--warn);font-size:12.5px;margin:0 0 10px}
.campo{display:flex;flex-direction:column;gap:5px;margin:10px 0}.campo label{font-size:13px;color:var(--mu);font-weight:700}
.campo input[type=text],.campo textarea,.campo select{background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:9px 11px;border-radius:var(--r2);font-family:inherit;font-size:14px;width:100%}
.campo textarea{min-height:150px;font-size:14px;line-height:1.5}
.btn.sug{align-self:flex-start;margin-top:2px;padding:4px 9px;font-size:12px;font-weight:400;background:transparent;border:1px dashed var(--line);color:var(--mu);border-radius:var(--r2);cursor:pointer}
.btn.sug:hover{color:var(--tx);border-style:solid}
.takes{display:grid;grid-template-columns:repeat(auto-fill,minmax(128px,1fr));gap:8px;margin:10px 0}
.take{background:var(--s1);border:1px solid var(--line);border-radius:var(--r2);overflow:hidden;font-size:11.5px;color:var(--mu)}
.take img{width:100%;aspect-ratio:9/16;object-fit:cover;display:block;background:#000}.take .n{padding:5px 7px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.take .n b{color:var(--tx);display:block;overflow:hidden;text-overflow:ellipsis}
.log{background:var(--s2);border:1px solid var(--line);border-radius:var(--r2);padding:10px 12px;font-family:ui-monospace,Consolas,monospace;font-size:12px;white-space:pre-wrap;max-height:180px;overflow:auto;color:var(--mu)}
.crs{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:16px;margin-top:12px}
.cr{background:var(--s1);border:1px solid var(--line);border-radius:var(--r);padding:16px;display:flex;flex-direction:column;gap:10px}
.cr .vid{display:grid;grid-template-columns:200px 1fr;gap:14px;align-items:start}@media (max-width:560px){.cr .vid{grid-template-columns:1fr}}
.cr video{width:200px;aspect-ratio:9/16;background:#000;border-radius:var(--r2);display:block}
.cr .qa{font-size:13px;color:var(--mu);white-space:pre-wrap;line-height:1.45;max-height:260px;overflow:auto}
.tl{display:flex;gap:6px;overflow-x:auto;padding:6px 0}.tl .seg{flex:0 0 118px;background:var(--s2);border:1px solid var(--line);border-radius:var(--r2);overflow:hidden;font-size:11px;color:var(--mu)}
.tl .seg img{width:100%;aspect-ratio:9/16;object-fit:cover;display:block;background:#000}.tl .seg .t{padding:5px 6px;line-height:1.3;max-height:70px;overflow:hidden}
.tl .seg .t b{color:var(--tx)}.tl .seg select{width:100%;background:var(--s3);border:0;color:var(--tx);font-size:11px;padding:4px;font-family:inherit}
.tl .seg input[name="inicio"]{width:100%;box-sizing:border-box;background:var(--s3);border:0;border-top:1px solid var(--line);color:var(--tx);font-size:11px;padding:4px;font-family:inherit}
.tl .seg button{width:100%;background:var(--br);color:#fff;border:0;padding:5px;font-weight:700;font-size:11px;cursor:pointer;font-family:inherit;display:none}.tl .seg.mud button{display:block}
details.copy summary{cursor:pointer;color:var(--mu);font-size:13px}details.copy pre{white-space:pre-wrap;font-family:inherit;font-size:13.5px;line-height:1.5;margin:8px 0 0}
.duas{display:grid;grid-template-columns:1fr 1fr;gap:14px}@media (max-width:820px){.duas{grid-template-columns:1fr}}
.pick{display:grid;grid-template-columns:repeat(auto-fill,minmax(96px,1fr));gap:6px;margin:6px 0}
.pick label{position:relative;display:block;background:var(--s2);border:2px solid var(--line);border-radius:var(--r2);overflow:hidden;cursor:pointer;font-size:11px;color:var(--mu)}
.pick label img,.pick label video{width:100%;aspect-ratio:9/16;object-fit:cover;display:block;background:#000}.pick label span{display:block;padding:3px 5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pick label input{position:absolute;top:4px;left:4px;margin:0}.pick label:has(input:checked){border-color:var(--br);box-shadow:0 0 0 2px rgba(139,69,255,.3)}
.pick.leg{grid-template-columns:repeat(auto-fill,minmax(150px,1fr))}.pick.leg label span{white-space:normal;line-height:1.3;padding:5px 7px}
.copybox{position:relative}.copybox .hl,.copybox textarea{font-family:inherit;font-size:14px;line-height:1.5;padding:9px 11px;border:1px solid var(--line);border-radius:var(--r2);width:100%;min-height:150px;box-sizing:border-box;white-space:pre-wrap;overflow-wrap:break-word;word-break:break-word;margin:0}
.copybox .hl{position:absolute;inset:0;background:var(--s1);color:var(--tx);pointer-events:none;overflow:hidden;height:100%}
.copybox textarea{position:relative;background:transparent;color:transparent;caret-color:var(--tx);resize:vertical;display:block}
.copybox .rot{color:var(--warn);background:rgba(241,187,100,.14);border-radius:3px;text-decoration:line-through;text-decoration-color:rgba(241,187,100,.6)}
.copybox .hl::after{content:" "}
.copybox .sep{color:var(--br2);background:rgba(139,69,255,.12);display:inline-block;width:100%}.copybox .nome{color:var(--info);font-weight:700}
.presets{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:8px;margin:6px 0 4px}.preset{display:flex;align-items:center;gap:8px;padding:8px 10px;background:var(--s2);border:1px solid var(--line);border-radius:var(--r2)}
.preset b{display:block;font-size:13.5px}.preset small{display:block;color:var(--mu);font-size:11.5px;line-height:1.3}
.fcards{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px;margin:6px 0 10px}.fcards label{display:flex;flex-direction:column;align-items:center;gap:4px;padding:10px 8px;background:var(--s2);border:2px solid var(--line);border-radius:var(--r2);cursor:pointer;text-align:center}
.fcards label input{display:none}.fcards label:has(input:checked){border-color:var(--br);box-shadow:0 0 0 2px rgba(139,69,255,.25)}.fcards label b{font-size:13px}.fcards label small{color:var(--mu);font-size:11px;line-height:1.25}
.mini{position:relative;display:block;width:54px;height:96px;border-radius:8px;background:#2a3140;border:2px solid #4a5468;overflow:hidden;margin-bottom:4px}.mini i{position:absolute;display:block}
/* os cinzas das .mini desenham o VIDEO dentro da miniatura do formato, nao a interface: ficam */
.mini .cheio{inset:0;background:linear-gradient(180deg,#5b6b8a,#3d4a63)}.mini .cx{left:8px;right:8px;top:12px;height:22px;border-radius:5px;background:#fff}.mini.caixinha{background:linear-gradient(180deg,#5b6b8a,#3d4a63)}
.mini .fundo{inset:0;background:repeating-linear-gradient(0deg,#e9eef3 0 10px,#cfd8e3 10px 12px)}.mini .pessoa{left:3px;bottom:0;width:26px;height:38px;border-radius:12px 12px 0 0;background:#d9534f}
.mini .meia{left:0;right:0;height:50%}.mini .cima{top:0;background:repeating-linear-gradient(0deg,#e9eef3 0 8px,#cfd8e3 8px 10px)}.mini .baixo{bottom:0;background:linear-gradient(180deg,#5b6b8a,#3d4a63)}
.mini.noticia{background:#f4f5f7}.mini .barra{left:0;right:0;top:0;height:14px;background:#b91c1c}.mini .linha{left:6px;right:6px;top:22px;height:5px;background:#333;border-radius:2px}.mini .linha.curta{top:31px;right:18px;background:#777}.mini .foto{left:6px;right:6px;top:44px;height:36px;background:linear-gradient(180deg,#5b6b8a,#3d4a63);border-radius:3px}
.fop{display:none}#fmtOpts[data-tipo="caixinha"] .fop[data-for="caixinha"],#fmtOpts[data-tipo="tela_verde"] .fop[data-for="tela_verde"],#fmtOpts[data-tipo="dividida"] .fop[data-for="dividida"],#fmtOpts[data-tipo="noticia"] .fop[data-for="noticia"]{display:block}
#fmtOpts[data-tipo="inteiro"] > .campo,#fmtOpts[data-tipo="noticia"] > .campo{display:none}.seg label{display:block;margin:3px 0;font-size:13px}.chk{display:block;font-size:13px;margin:4px 0}
.modo{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:0 0 12px}.modo label{display:flex;flex-direction:column;gap:2px;padding:10px 12px;background:var(--s2);border:2px solid var(--line);border-radius:var(--r2);cursor:pointer}
.modo label b{font-size:14px}.modo label small{color:var(--mu);font-size:12px}.modo label input{display:none}.modo label:has(input:checked){border-color:var(--br);box-shadow:0 0 0 2px rgba(139,69,255,.25)}
.cbox{background:var(--s2);border:1px solid var(--line);border-radius:var(--r2);padding:8px 10px}.cbox .copybox textarea,.cbox .copybox .hl{min-height:120px}
/* A barra do andamento. Fixa porque esta tela tem 93 KB de HTML: a faixa de estado fica no byte
   37 mil e os botoes de gerar no 67 mil e no 77 mil, entao um aviso no corpo da pagina aparece
   30 a 40 KB ACIMA do botao apertado, fora da vista de quem acabou de clicar. */
#barraAb{position:fixed;left:0;right:0;bottom:0;z-index:60;display:none;background:var(--s2);border-top:1px solid var(--line2);box-shadow:0 -8px 24px rgba(0,0,0,.35);padding:9px 16px}
#barraAb .vv{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center}
#barraAb .v{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--tx)}
#barraAb .v b{font-weight:600;color:var(--br2)}
#barraAb .v .on{color:var(--mu)}
#barraAb .v .rel{font-variant-numeric:tabular-nums;color:var(--mu)}
#barraAb .pb{width:84px;height:5px;border-radius:3px;background:var(--line);overflow:hidden;flex:0 0 auto}
#barraAb .pb i{display:block;height:100%;background:var(--br)}
#barraAb #avisoAb{margin:7px 0 0;font-size:12.5px;color:var(--br2)}
.ugc-filtros{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 10px}
.ugc-filtros .f{background:var(--s2);border:1px solid var(--line);color:var(--mu);padding:5px 11px;
 border-radius:999px;cursor:pointer;font-family:inherit;font-size:12.5px}
.ugc-filtros .f.on{border-color:var(--ac);color:var(--tx)}
.ugc-lista{display:grid;grid-template-columns:repeat(auto-fill,minmax(248px,1fr));gap:8px;
 max-height:380px;overflow-y:auto;padding-right:4px}
.ugc{display:flex;align-items:center;gap:9px;position:relative;background:var(--s2);
 border:1px solid var(--line);border-radius:var(--r2);padding:8px 11px 8px 30px;cursor:pointer}
.ugc input{position:absolute;left:9px;top:50%;transform:translateY(-50%)}
.ugc .txt{display:flex;flex-direction:column;gap:2px;min-width:0}
.ugc b{font-size:13px;font-weight:600;overflow-wrap:anywhere}
.ugc .txt span{font-size:11.5px;color:var(--mu)}
/* A previa. A caixa e 40x71 (9:16, o formato de quase todo o banco) e o conteudo entra com
   object-fit:contain, NAO cover: cortar o quadro
   para encher a caixa esconderia justamente o enquadramento que o operador esta avaliando, e e a
   proporcao que decide se o UGC serve de anuncio. O video deita em cima da miniatura e so acende
   no hover; sem src ele nem aparece, e por isso a regra pede video[src]. */
.ugc .mini{flex:0 0 40px;height:71px;border-radius:4px;overflow:hidden;background:#000;position:relative}
.ugc .mini img,.ugc .mini video{width:100%;height:100%;object-fit:contain;display:block}
.ugc .mini video{position:absolute;left:0;top:0;opacity:0;transition:opacity .12s}
.ugc:hover .mini video[src]{opacity:1}
/* Quem ainda nao tem previa: tracejado discreto no lugar e a linha segue inteira. A geracao leva
   minutos e roda em segundo plano, entao item sem previa e estado normal, nao defeito. */
.ugc .mini.vazia{background:none;border:1px dashed var(--line2)}
.ugc-previa{display:flex;align-items:center;gap:8px}
.ugc-previa .sub{margin:0;font-size:12.5px}
.ugc:has(input:checked){border-color:var(--ac)}
.ugc.baixa b::after{content:"resolução baixa";margin-left:7px;font-size:10px;font-weight:400;
 color:#e0a33e;border:1px solid #e0a33e55;border-radius:999px;padding:1px 6px;white-space:nowrap}
.ugc.nenhum{background:none;border-style:dashed}
.ugc[hidden]{display:none}
</style><script>
function modoCopy(v){var b=document.getElementById('buscaCopy');if(b)b.style.display=(v==='manual')?'none':'';}
// A caixa que recebe e a primeira VAZIA do lote, nao a primeira da lista: com lote de 5, clicar em
// "usar" em cinco copys diferentes enchia cinco vezes a caixa 1 e as outras quatro ficavam vazias.
function usarCopy(txt){var cs=document.querySelectorAll('#copies textarea');if(!cs.length)return;
 var c=null;for(var i=0;i<cs.length;i++){if(!cs[i].value.trim()){c=cs[i];break;}}
 if(!c){abDizer('as '+cs.length+' caixa(s) do lote ja estao preenchidas: limpe uma para usar outra copy');return;}
 c.value=txt;c.dispatchEvent(new Event('input',{bubbles:true}));c.scrollIntoView({behavior:'smooth',block:'center'});
 var cx=c.closest('.cbox');if(!cx)return;cx.style.boxShadow='0 0 0 2px var(--br)';
 setTimeout(function(){cx.style.boxShadow='';},900);}
// Refazer uma copy do lote: o form e montado na hora, como no excluirPreset, porque esta lista mora
// DENTRO do formulario grande do criativo, e form dentro de form o navegador ignora.
function refazerCopy(id,lote,n,gancho){
 if(!confirm('Refazer a copy '+n+'?\n\n'+gancho+'\n\nEla sai do lote e volta reescrita em cima de outro modelo do banco. A rejeitada fica guardada em _copy/descartadas.'))return;
 var f=document.createElement('form');f.method='post';f.action='/acao';
 [['acao','refazer_copy'],['id',id],['lote',lote],['copy_n',n]].forEach(function(p){
  var i=document.createElement('input');i.type='hidden';i.name=p[0];i.value=p[1];f.appendChild(i);});
 document.body.appendChild(f);f.submit();}
function usarSug(b){var i=document.querySelector('[name="busca_'+b.dataset.c+'"]');if(!i)return;i.value=b.dataset.v;i.focus();b.style.display='none';}
</script>
<script>
document.addEventListener('mouseover',function(ev){var v=ev.target.closest&&ev.target.closest('.pick label');if(!v)return;var vid=v.querySelector('video.hv');if(!vid)return;
 if(!vid.getAttribute('src')){vid.src=vid.dataset.src;}var p=vid.play();if(p&&p.catch)p.catch(function(){});});
document.addEventListener('mouseout',function(ev){var v=ev.target.closest&&ev.target.closest('.pick label');if(!v||v.contains(ev.relatedTarget))return;var vid=v.querySelector('video.hv');if(!vid)return;vid.pause();try{vid.currentTime=0;vid.load();}catch(e){}});
function mudou(el){var seg=el.closest('.seg');var s=seg.querySelector('select'),i=seg.querySelector('input[name="inicio"]');seg.classList.toggle('mud',s.value!==s.getAttribute('data-orig')||(!!i&&i.value.trim()!==''));}
function ouvir(sel){var a=document.getElementById('ouvirVoz');if(!a)return;a.src='/voz/'+sel.value+'.mp3';a.load();}
document.addEventListener('DOMContentLoaded',function(){var s=document.querySelector('select[name="voz"]');if(s&&s.value)ouvir(s);});
var ROT="HOOK|BODY|CTA|GANCHO|CORPO|ABERTURA|FECHAMENTO|OFERTA|PROVA|PROBLEMA|SOLU[ÇC][ÃA]O|TRANSI[ÇC][ÃA]O|BENEF[ÍI]CIOS?|CHAMADA|MECANISMO|PROMESSA|DOR|DESEJO|AGITA[ÇC][ÃA]O|INTRO|OUTRO|MEIO|FIM|PARTE|BLOCO|CENA|TAKE";
var RX_ROT=new RegExp("^\\W*(?:"+ROT+")(?:\\s*(?:\\d+|[IVX]+|final|inicial|principal|secund[áa]rio))?\\W*$","i");
var RX_PRE=new RegExp("^(\\W*(?:"+ROT+")(?:\\s*(?:\\d+|[IVX]+))?\\s*[:\\-–—\\]\\)]+\\s*)","i");
function esc(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
function realcar(ta){var hl=ta.previousElementSibling;if(!hl)return;var out=ta.value.split('\n').map(function(l){var t=l.trim();
 if(/^(-{3,}|={3,})$/.test(t))return '<span class="sep">'+esc(l)+'</span>';if(/^#/.test(t))return '<span class="nome">'+esc(l)+'</span>';
 if(t&&(RX_ROT.test(t)||/^\[.*\]$/.test(t)))return '<span class="rot">'+esc(l)+'</span>';var m=t?l.match(RX_PRE):null;
 if(m)return '<span class="rot">'+esc(m[1])+'</span>'+esc(l.slice(m[1].length));return esc(l);});
 hl.innerHTML=out.join('\n');hl.scrollTop=ta.scrollTop;hl.style.height=ta.offsetHeight+'px';}
function fmtVer(t){var o=document.getElementById('fmtOpts');if(o)o.dataset.tipo=t;}
function aplicarPreset(c){var f=document.getElementById('fNovo');if(!f)return;Object.keys(c).forEach(function(k){var v=c[k];var els=f.querySelectorAll('[name="'+k+'"]');if(!els.length)return;var el=els[0];
 if(el.type==='radio'){var r=f.querySelector('[name="'+k+'"][value="'+v+'"]');if(r){r.checked=true;if(k==='formato')fmtVer(v);}}
 else if(el.type==='checkbox'){el.checked=!!v;el.dispatchEvent(new Event('change'));}
 else if(el.tagName==='SELECT'){var ok=false;for(var i=0;i<el.options.length;i++){if(el.options[i].value===v){el.selectedIndex=i;ok=true;break;}}if(!ok)el.selectedIndex=0;el.dispatchEvent(new Event('change'));}
 else{el.value=v;el.dispatchEvent(new Event('input'));}});
 var al=document.getElementById('avisoPreset');if(al){al.textContent='preset aplicado: confira e escreva a copy';al.style.display='';}
 window.scrollTo({top:f.getBoundingClientRect().top+window.scrollY-20,behavior:'smooth'});}
function excluirPreset(id){var f=document.createElement('form');f.method='post';f.action='/acao';[['acao','preset_excluir'],['id',document.querySelector('#fNovo input[name="id"]').value],['preset',id]].forEach(function(p){var i=document.createElement('input');i.type='hidden';i.name=p[0];i.value=p[1];f.appendChild(i);});document.body.appendChild(f);f.submit();}
function ligarCaixa(ta){if(ta.dataset.ok)return;ta.dataset.ok='1';realcar(ta);ta.addEventListener('input',function(){realcar(ta);});ta.addEventListener('scroll',function(){ta.previousElementSibling.scrollTop=ta.scrollTop;});new ResizeObserver(function(){realcar(ta);}).observe(ta);}
function ligarCaixas(){document.querySelectorAll('.copybox textarea').forEach(ligarCaixa);}
function modoLote(n){var box=document.getElementById('copies');if(!box)return;var atuais=box.querySelectorAll('.cbox');
 var vals={};atuais.forEach(function(c){var i=c.dataset.i;vals[i]={n:c.querySelector('input').value,t:c.querySelector('textarea').value};});
 var h='';for(var i=1;i<=n;i++){h+='<div class="campo cbox" data-i="'+i+'"><label>Copy '+i+' <input type="text" name="nome_'+i+'" placeholder="nome (opcional)" style="width:auto;display:inline-block;margin-left:10px;padding:4px 8px;font-size:12.5px"></label><div class="copybox"><div class="hl" aria-hidden="true"></div><textarea name="copy_'+i+'" placeholder="Cole aqui a copy do criativo '+i+'." spellcheck="false"></textarea></div></div>';}
 box.innerHTML=h;box.querySelectorAll('.cbox').forEach(function(c){var v=vals[c.dataset.i];if(v){c.querySelector('input').value=v.n;c.querySelector('textarea').value=v.t;}});ligarCaixas();}
document.addEventListener('DOMContentLoaded',ligarCaixas);
var AB={id:null,timer:null,cp:null,vd:null,pux:false,ts:[],dt:0,tick:null,aviso:''};
function abLigar(id){AB.id=id;abPulso(600);}
function abPulso(ms){if(AB.timer)clearTimeout(AB.timer);AB.timer=setTimeout(function(){AB.timer=null;
 fetch('/criativos-estado/'+AB.id,{cache:'no-store'}).then(function(r){return r.json();}).then(function(j){
  // o relogio da VPS menos o do navegador: o desde de cada ticket vem de la, e o operador pode estar fora de hora
  AB.dt=(j.agora||Date.now()/1000)-Date.now()/1000;AB.ts=j.tickets||[];
  abFaixa(AB.ts);abVivos();
  var pux=j.puxada||{};var lg=document.getElementById('logPux');if(lg&&pux.log)lg.textContent=pux.log;
  if(AB.pux&&!pux.rodando){location.reload();return;}
  AB.pux=!!pux.rodando;
  var a=j.assinaturas||{};
  if(AB.cp!==null&&a.copys!==AB.cp)abCopys();
  if(AB.vd!==null&&a.videos!==AB.vd)abNovidade();
  AB.cp=a.copys;AB.vd=a.videos;
  if(j.rodando)abPulso(5000);
 }).catch(function(){abPulso(9000);});},ms);}
function abFaixa(ts){var box=document.getElementById('faixaAb');if(!box)return;
 if(!ts.length){box.innerHTML='';box.style.display='none';return;}
 box.style.display='';
 box.innerHTML=ts.slice(0,8).map(function(t){
  var cls=t.estado==='em_andamento'?'br':(t.estado==='falhou'?'bad':(t.estado==='concluido'?'rodando':''));
  var rot=t.estado==='em_andamento'?('em andamento'+(t.passo_nome?': '+t.passo_nome:'')):(t.estado==='falhou'?('falhou'+(t.passo_nome?' em '+t.passo_nome:'')):(t.estado==='concluido'?'pronto':'na fila'));
  var nome=t.tipo==='copy'?'copy':(t.criativo?t.criativo.replace('Criativos/',''):'criativo');
  return '<a class="tag '+cls+'" href="/construcao/'+encodeURIComponent(t.id)+'" title="'+t.id+'"><i></i>'+nome+': '+rot+'</a>';
 }).join(' ');}
function abCopys(){fetch('/criativos-bloco/'+AB.id+'/copys',{cache:'no-store'}).then(function(r){return r.text();}).then(function(h){
 var alvo=document.getElementById('blocoCopys');if(!alvo)return;alvo.innerHTML=h;
 abDizer('a copy ficou pronta e entrou aqui embaixo.');}).catch(function(){});}
function abNovidade(){abDizer('um criativo novo ficou pronto. <a href="#" onclick="location.reload();return false;">recarregar para ver</a>');}
function abDizer(txt){AB.aviso=txt||'';var a=document.getElementById('avisoAb');
 if(a){a.innerHTML=AB.aviso;a.style.display=AB.aviso?'':'none';}abBarra();}
function abAgora(){return Date.now()/1000+AB.dt;}
function abMMSS(s){s=Math.max(0,Math.round(s));return Math.floor(s/60)+':'+('0'+(s%60)).slice(-2);}
function abVivos_(){return (AB.ts||[]).filter(function(t){return t.estado==='pendente'||t.estado==='em_andamento';});}
function abLinha(t){
 var nome=t.tipo==='copy'?'copy':(t.criativo?t.criativo.replace('Criativos/',''):'criativo');
 var d=abAgora()-(t.desde||abAgora());
 var onde=t.estado==='pendente'?'na fila'
   :((t.passo_nome||'rodando')+(t.passos?' \u00b7 passo '+t.passo_n+' de '+t.passos:''));
 var rel=abMMSS(d)+(t.tipico?' de ~'+abMMSS(t.tipico):'');
 var pb=t.tipico?'<span class="pb"><i style="width:'+Math.min(100,100*d/t.tipico).toFixed(1)+'%"></i></span>':'';
 return '<span class="v"><b>'+nome+'</b><span class="on">'+onde+'</span><span class="rel">'+rel+'</span>'+pb+'</span>';}
function abVivos(){var box=document.getElementById('vivosAb');if(!box)return;
 var vs=abVivos_();box.innerHTML=vs.map(abLinha).join('');
 // o decorrido anda de segundo em segundo; a resposta do servidor so chega a cada 5 s
 if(vs.length&&!AB.tick)AB.tick=setInterval(abVivos,1000);
 if(!vs.length&&AB.tick){clearInterval(AB.tick);AB.tick=null;}
 abBarra();}
function abBarra(){var b=document.getElementById('barraAb');if(!b)return;
 // 'block' e nao '': a regra #barraAb tem display:none, e apagar o estilo em linha devolve o
 // comando ao CSS, que esconde de novo. Com '' a barra nunca aparecia.
 var tem=abVivos_().length>0||!!AB.aviso;b.style.display=tem?'block':'none';
 document.body.style.paddingBottom=tem?(b.offsetHeight+14)+'px':'';}
function ugcSegundos(){
 // quanto a narracao vai durar, pela mesma medida do copy_criativo: 2,94 palavras por segundo,
 // mediana de 24 criativos reais. E o que permite esconder o UGC que nao cabe ANTES de o ticket rodar.
 var t='';document.querySelectorAll('textarea[name^="copy_"]').forEach(function(c){if(c.value.length>t.length)t=c.value;});
 var pal=t.trim()?t.trim().split(/\s+/).length:0;return pal/2.94;}
function filtrarUgc(){
 var lista=document.getElementById('ugcLista');if(!lista)return;
 var b=document.querySelector('.ugc-filtros .f.on');var cena=b?b.getAttribute('data-cena'):'';
 var seg=ugcSegundos();
 lista.querySelectorAll('.ugc').forEach(function(l){
  var cabe=parseFloat(l.getAttribute('data-seg'))>=seg;
  var daCena=!cena||l.getAttribute('data-cena')===cena;
  l.hidden=!(cabe&&daCena);
  // esconder o que esta marcado deixaria uma escolha invisivel viajar no formulario
  if(l.hidden){var r=l.querySelector('input');if(r&&r.checked){r.checked=false;
   var n=lista.querySelector('.ugc.nenhum input');if(n)n.checked=true;}}});}
// O <video> da linha nasce SEM src, e e isso que segura a pagina de pe: sao 50 UGC, e 50 videos
// baixando de uma vez travam a aba. O src entra no mouseenter (o preload="none" garante que o
// navegador nao busque nada antes disso) e o video volta para o inicio quando o mouse sai.
function ugcTocar(l,entrar){var v=l.querySelector('.mini video');if(!v)return;
 if(entrar){if(!v.getAttribute('src')){var s=v.getAttribute('data-src');if(!s)return;
   v.setAttribute('src',s);}
  var pr=v.play?v.play():null;if(pr&&pr.catch)pr.catch(function(){});}
 else if(v.getAttribute('src')){if(v.pause)v.pause();try{v.currentTime=0;}catch(err){}}}
function ugcLigar(){var lista=document.getElementById('ugcLista');if(!lista)return;
 // mouseenter/mouseleave e nao mouseover: o mouseover dispara de novo a cada filho da linha, e a
 // primeira versao reiniciava o video ao passar do nome para a miniatura.
 lista.querySelectorAll('.ugc').forEach(function(l){if(l.getAttribute('data-hv'))return;
  l.setAttribute('data-hv','1');
  l.addEventListener('mouseenter',function(){ugcTocar(l,true);});
  l.addEventListener('mouseleave',function(){ugcTocar(l,false);});});}
if(document.readyState!=='loading')ugcLigar();else document.addEventListener('DOMContentLoaded',ugcLigar);
document.addEventListener('click',function(e){
 var f=e.target.closest?e.target.closest('.ugc-filtros .f'):null;if(!f)return;
 document.querySelectorAll('.ugc-filtros .f').forEach(function(x){x.classList.remove('on');});
 f.classList.add('on');filtrarUgc();});
document.addEventListener('input',function(e){
 if(e.target&&e.target.name&&e.target.name.indexOf('copy_')===0)filtrarUgc();});
function gerar(btn){var f=btn.form;if(!f||!window.fetch||!window.FormData)return true;
 var fd=new FormData(f);fd.set('acao',btn.value);fd.set('_json','1');
 var antes=btn.innerHTML;btn.disabled=true;btn.textContent='enviando...';
 fetch('/acao',{method:'POST',body:new URLSearchParams(fd)}).then(function(r){return r.json();}).then(function(j){
  btn.disabled=false;btn.innerHTML=antes;abDizer(j.aviso||j.erro||'');
  AB.cp=null;AB.vd=null;abPulso(600);
 }).catch(function(){btn.disabled=false;btn.innerHTML=antes;f.submit();});
 return false;}
</script>"""


def _texto_trecho(tr, ini, fim):
    """Palavras da transcrição que caem no intervalo do trecho."""
    if not tr: return u""
    ws = [w["word"] for s in tr.get("segments", []) for w in s.get("words", []) if ini - 0.05 <= float(w["start"]) < fim]
    return u" ".join(ws)


def _caixa_copy(i):
    """Uma caixa de copy numerada (nome + texto), usada 1 vez no modo individual e N vezes no lote."""
    return (u'<div class="campo cbox" data-i="%d"><label>Copy %d <input type="text" name="nome_%d" placeholder="nome (opcional)" style="width:auto;display:inline-block;margin-left:10px;padding:4px 8px;font-size:12.5px"></label>'
            u'<div class="copybox"><div class="hl" aria-hidden="true"></div><textarea name="copy_%d" placeholder="Cole aqui a copy do criativo %d." spellcheck="false"></textarea></div></div>' % (i, i, i, i, i))


def _pick_takes(tk, rel):
    """Grade de takes com rádio: o escolhido abre o vídeo; 'o agente escolhe' é o padrão."""
    out = [u'<label style="display:flex;align-items:center;justify-content:center;min-height:60px"><input type="radio" name="hook_take" value="" checked><span>o agente escolhe</span></label>']
    for x in tk:
        q = x.get("quadros") or []
        poster = (u'/arq/%s/Criativos/takes/_inventario/%s' % (e(rel), e(q[0]))) if q else u""
        img = u'<video class="hv" muted loop playsinline preload="none" poster="%s" data-src="/arq/%s/Criativos/takes/%s"></video>' % (poster, e(rel), e(x["path"]))
        out.append(u'<label><input type="radio" name="hook_take" value="%s">%s<span title="%s">%s</span></label>' % (e(x["path"]), img, e(x["path"]), e(x["path"])))
    return u"".join(out)


def _mini(tipo):
    """Miniatura do layout (um celular desenhado em CSS) para o card do formato."""
    if tipo == "caixinha": dentro = u'<i class="cx"></i>'
    elif tipo == "tela_verde": dentro = u'<i class="fundo"></i><i class="pessoa"></i>'
    elif tipo == "dividida": dentro = u'<i class="meia cima"></i><i class="meia baixo"></i>'
    elif tipo == "noticia": dentro = u'<i class="barra"></i><i class="linha"></i><i class="linha curta"></i><i class="foto"></i>'
    else: dentro = u'<i class="cheio"></i>'
    return u'<span class="mini %s">%s</span>' % (tipo, dentro)


def _opcoes_takes(tk, nome, atual="", extras=()):
    """<select> com as fontes de conteúdo: extras = [(valor, rótulo)], depois os takes."""
    out = [u'<option value="%s"%s>%s</option>' % (v, u" selected" if v == atual else u"", e(r)) for v, r in extras]
    out += [u'<option value="take:%s"%s>take %s</option>' % (e(x["path"]), u" selected" if ("take:" + x["path"]) == atual else u"", e(x["path"])) for x in tk]
    return u'<select name="%s">%s</select>' % (nome, u"".join(out))


def _campos_formato(tk, fmt=None, el=None):
    """Cards de formato (um por criativo) + opções do formato escolhido + elementos extras."""
    from construcao import formatos as F
    fmt = fmt or {}; el = el or {}; tipo = fmt.get("tipo") or "inteiro"
    cards = u"".join(u'<label class="fcard"><input type="radio" name="formato" value="%s"%s onchange="fmtVer(this.value)">%s<b>%s</b><small>%s</small></label>'
                     % (t, u" checked" if t == tipo else u"", _mini(t), e(nome), e(desc)) for t, nome, desc in F.FORMATOS)
    alc = fmt.get("so_hook", True)
    alcance = (u'<div class="campo"><label>Onde o formato aparece</label><div class="seg"><label><input type="radio" name="fmt_alcance" value="hook"%s> só no hook (até a última palavra do HOOK da copy)</label>'
               u'<label><input type="radio" name="fmt_alcance" value="inteiro"%s> o vídeo inteiro</label></div></div>' % (u" checked" if alc else u"", u"" if alc else u" checked"))
    cx = fmt if tipo == "caixinha" else (el.get("caixinha") or {})
    caixinha = (u'<div class="duas"><div class="campo"><label>Estilo do sticker</label><select name="cx_estilo">%s</select></div>'
                u'<div class="campo"><label>Posição</label><select name="cx_posicao"><option value="alto"%s>alto</option><option value="centro"%s>centro</option></select></div></div>'
                u'<div class="campo"><label>Texto da pergunta (vazio = o HOOK da copy)</label><input type="text" name="cx_texto" value="%s" placeholder="ex.: O que você faria se estivesse começando?"></div>'
                % (u"".join(u'<option value="%s"%s>%s</option>' % (v, u" selected" if cx.get("estilo") == v else u"", r) for v, r in (("claro", u"claro (branco)"), ("escuro", u"escuro"), ("cor", u"colorido (laranja)"))),
                   u" selected" if cx.get("posicao", "alto") == "alto" else u"", u" selected" if cx.get("posicao") == "centro" else u"", e(cx.get("texto") or u"")))
    fontes = (("paginas", u"páginas do entregável passando"), ("mockup", u"mockup do pacote completo"), ("ia", u"a IA escolhe um take"), ("hook", u"o take do hook"))
    tv = (u'<div class="duas"><div class="campo"><label>A pessoa (recortada) vem de</label>%s</div><div class="campo"><label>O fundo</label>%s</div></div>'
          u'<div class="duas"><div class="campo"><label>Canto</label><select name="tv_canto"><option value="esq"%s>inferior esquerdo</option><option value="dir"%s>inferior direito</option></select></div>'
          u'<div class="campo"><label>Tamanho da pessoa</label><select name="tv_tamanho"><option value="0.34"%s>pequena</option><option value="0.42"%s>média</option><option value="0.52"%s>grande</option></select></div></div>'
          % (_opcoes_takes(tk, "tv_pessoa", fmt.get("pessoa") or "hook", (("hook", u"o take do hook"), ("ia", u"a IA escolhe"))), _opcoes_takes(tk, "tv_fundo", fmt.get("fundo") or "paginas", fontes),
             u" selected" if fmt.get("canto", "esq") == "esq" else u"", u" selected" if fmt.get("canto") == "dir" else u"",
             u" selected" if str(fmt.get("tamanho")) == "0.34" else u"", u" selected" if str(fmt.get("tamanho", "0.42")) == "0.42" else u"", u" selected" if str(fmt.get("tamanho")) == "0.52" else u""))
    def sel(nome, atual, ops): return u'<select name="%s">%s</select>' % (nome, u"".join(u'<option value="%s"%s>%s</option>' % (v, u" selected" if str(atual) == str(v) else u"", r) for v, r in ops))
    td = (u'<div class="duas"><div class="campo"><label>A outra metade mostra</label>%s</div><div class="campo"><label>Ela fica</label>%s</div></div>'
          u'<div class="duas"><div class="campo"><label>Proporção</label>%s</div><div class="campo"><label>Enquadramento do take da pessoa</label>%s</div></div>'
          u'<div class="duas"><div class="campo"><label>Enquadramento da outra metade</label>%s</div></div>'
          % (_opcoes_takes(tk, "td_outro", fmt.get("outro") or "paginas", fontes), sel("td_posicao", fmt.get("posicao_outro", "cima"), (("cima", u"em cima"), ("baixo", u"embaixo"))),
             sel("td_proporcao", fmt.get("proporcao", 0.5), (("0.5", u"metade e metade"), ("0.4", u"a outra menor (40%)"), ("0.6", u"a outra maior (60%)"))),
             sel("td_foco_base", fmt.get("foco_base", 0.35), (("0.2", u"mais para cima (rosto alto)"), ("0.35", u"rosto"), ("0.5", u"centro"), ("0.7", u"mais para baixo"))),
             sel("td_foco_outro", fmt.get("foco_outro", 0.5), (("0.0", u"topo"), ("0.5", u"centro"), ("1.0", u"base")))))
    nt = (u'<div class="duas"><div class="campo"><label>Editoria (barra do topo)</label><input type="text" name="nt_editoria" value="%s" placeholder="ex.: SAÚDE, ECONOMIA, TECNOLOGIA"></div>'
          u'<div class="campo"><label>Cor da barra</label>%s</div></div>'
          u'<div class="campo"><label>Manchete (vazio = o HOOK da copy)</label><input type="text" name="nt_manchete" value="%s"></div>'
          u'<div class="campo"><label>Subtítulo (vazio = a primeira frase do BODY)</label><input type="text" name="nt_subtitulo" value="%s"></div>'
          u'<div class="duas"><div class="campo"><label>Autor</label><input type="text" name="nt_autor" value="%s" placeholder="Redação"></div>'
          u'<div class="campo"><label>Imagem da versão estática (botão "Exportar como imagem" depois)</label>%s</div></div>'
          u'<span class="sub" style="font-size:12px">O vídeo inteiro roda dentro da janela da página; a legenda cai dentro dela. A versão em imagem usa a mesma página com a imagem escolhida.</span>'
          % (e(fmt.get("editoria") or u""), sel("nt_cor", fmt.get("cor", "vermelho"), (("vermelho", u"vermelho"), ("azul", u"azul"), ("preto", u"preto"), ("verde", u"verde"))),
             e(fmt.get("manchete") or u""), e(fmt.get("subtitulo") or u""), e(fmt.get("autor") or u""),
             _opcoes_takes(tk, "nt_imagem", fmt.get("imagem") or "capa", (("capa", u"capa do entregável"), ("mockup", u"mockup"), ("hook", u"quadro do take do hook")))))
    elementos = (u'<div class="campo" style="margin-top:8px"><label>Elementos extras (valem com qualquer formato)</label>'
                 u'<label class="chk"><input type="checkbox" name="el_caixinha" value="1"%s onchange="document.getElementById(\'elCx\').style.display=this.checked?\'\':\'none\'"> caixinha de pergunta no hook</label>'
                 u'<div id="elCx" style="display:%s;margin:6px 0 0 22px">%s</div></div>'
                 % (u" checked" if el.get("caixinha") else u"", u"" if el.get("caixinha") else u"none", caixinha.replace(u'name="cx_', u'name="ex_')))
    return (u'<div class="campo"><label>Formato do criativo</label><div class="fcards">%s</div></div>'
            u'<div id="fmtOpts" data-tipo="%s">%s<div class="fop" data-for="caixinha">%s</div><div class="fop" data-for="tela_verde">%s</div><div class="fop" data-for="dividida">%s</div>'
            u'<div class="fop" data-for="noticia">%s</div></div>%s'
            % (cards, tipo, alcance, caixinha, tv, td, nt, elementos))



def _bloco_copy(t, pasta, tk):
    """De onde vem a copy: o modo, os campos da busca e o que ja foi escrito.

    Manual nao e o caminho de segunda: e um dos tres. Quem escolhe manual nao ve os campos da busca,
    porque nao ha busca."""
    from construcao import copy_criativo as CC
    s = CC.sugerir(pasta)
    cards = u"".join(
        u'<label class="fcard"><input type="radio" name="modo_copy" value="%s"%s onchange="modoCopy(this.value)"><b>%s</b><small>%s</small></label>'
        % (k, u" checked" if k == u"manual" else u"", e(nome), e(desc))
        for k, nome, desc in ((u"produto", u"Focando em produto",
                               u"modelada no banco de copy de produto"),
                              (u"storytelling", u"Focando em storytelling",
                               u"modelada no banco de copy de storytelling"),
                              (u"manual", u"Copy manual",
                               u"eu trago a copy, o banco não entra")))
    campo = (u'<div class="campo"><label>%s <span style="font-weight:400;color:var(--mu2)">%s</span></label>'
             u'<input type="text" name="busca_%s" value="%s" placeholder="%s">%s</div>')
    vem = lambda k: (u"(de %s)" % s[u"de_onde"][k]) if s[u"de_onde"][k] else u"(a oferta não respondeu: escreva)"

    def sug(k):
        u"""O que a triagem da concepção diz, como um clique, não como preenchimento.

        A triagem descreve o CONCORRENTE: na oferta de poda ela diz "Agro: manejo de horta" e
        a modelagem tinha levado o material para pomar. Campo vazio o operador revisa; campo
        preenchido errado, não."""
        v = (s.get(u"sugestoes") or {}).get(k)
        if not v:
            return u""
        curto = v if len(v) <= 70 else v[:70] + u"..."
        return (u'<button type="button" class="btn sug" onclick="usarSug(this)" data-c="%s" data-v="%s"'
                u' title="vem da triagem da concepção, que descreve o concorrente: confira antes de buscar">'
                u'usar o do concorrente: %s</button>' % (k, e(v), e(curto)))

    campos = (campo % (u"Formato", vem(u"formato"), u"formato", e(s[u"formato"]), u"o que o entregável É", sug(u"formato"))
              + campo % (u"Nicho", vem(u"nicho"), u"nicho", e(s[u"nicho"]), u"o campo em que se usa", sug(u"nicho"))
              + campo % (u"Persona", vem(u"persona"), u"persona", e(s[u"persona"]), u"quem compra", sug(u"persona")))
    # (t or {}): esta função já recebia `t` sem usar, e há teste que a chama com None. Quebrar isso
    # agora só pelo id seria trocar um teste por um crash de aba.
    escritas = _copys_escritas(pasta, (t or {}).get("id") or u"")
    return (u'<div class="campo" style="margin-top:14px"><label>De onde vem a copy</label><div class="fcards">%s</div></div>'
            u'<div id="buscaCopy" style="display:none"><span class="sub" style="font-size:12.5px;margin:0 0 6px">A busca acha no banco as ofertas do mesmo formato e nicho, e cada copy é modelada em UMA delas, frase a frase. Confira os três campos antes: é a busca inteira que depende deles.</span>'
            u'<div class="duas">%s</div>'
            u'<div class="duas"><div class="campo"><label>Quantas copys</label><input type="number" name="quantas" value="5" min="1" max="10" style="width:90px"></div></div>'
            u'<button class="btn q" name="acao" value="escrever_copy" formnovalidate onclick="return gerar(this)"%s>%s Escrever a copy</button>'
            u'%s</div><div id="blocoCopys">%s</div>'
            % (cards, campos, u"" if tk else u" disabled",
               ic("spark"),
               u"" if tk else u'<span class="sub" style="margin-left:10px;font-size:13px">precisa de takes antes: a copy nasce depois deles, para caber neles</span>',
               escritas))


def bloco_copys(t):
    """O pedaço da tela com as copys escritas, buscável sozinho pelo navegador.

    A tela inteira usa este mesmo desenho: se divergirem, o que entra ao vivo fica diferente do que
    aparece ao recarregar, e o operador não sabe em qual acreditar."""
    return _copys_escritas(D.pasta_oferta(t), t["id"])


def _secao(icone, titulo, conta=None, direita=u""):
    u"""O cabecalho de uma secao da aba: icone, titulo, contador, regua e o que age ali.

    As quatro secoes usam este mesmo desenho desde 16/11/2026. Antes cada uma trazia o seu <h2> com um
    `margin-top` escrito na mao e um jeito proprio de mostrar a contagem (ou nenhum), e era disso que
    vinha a sensacao de pagina sem ritmo."""
    chip = (u'<span class="conta">%d</span>' % conta) if conta is not None else u""
    return u'<div class="tsec">%s<h2>%s</h2>%s<i class="regua"></i>%s</div>' % (icone, e(titulo), chip, direita)


def _tempos_do_ticket(tk):
    u"""(inicio, fim, minutos) de uma corrida, pelo historico do ticket.

    O cartao do criativo mostrava so o `criado` do meta.json, escrito quando a pasta nasce: no
    01-que-ideia-brilhante ele dizia 14:51 e o final.mp4 saiu as 15:06, 14,3 min depois, e quem lia a
    aba entendia 14:51 como hora de entrega. Hora estragada no historico devolve vazio em vez de
    derrubar a aba."""
    h = (tk or {}).get("historico") or []
    if not h:
        return (None, None, 0.0)
    try:
        a = datetime.strptime(h[0]["inicio"], "%Y-%m-%d %H:%M:%S")
        b = datetime.strptime(h[-1]["fim"], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return (None, None, 0.0)
    return (a.strftime("%H:%M"), b.strftime("%H:%M"), (b - a).total_seconds() / 60.0)


def _copys_escritas(pasta, tid=u""):
    """Uma linha por copy: o gancho, o tamanho e o estado, sem precisar abrir.

    Ate 16/11/2026 a linha fechada dizia so "Copy N", com o mesmo icone em todas, e o aviso do
    conferir() morava DENTRO do corpo fechado. Para escolher entre cinco era preciso abrir as cinco,
    e copy com problema parecia copy limpa. No lote real da oferta das Cartilhas de Poda de Fruteiras a Copy
    3 tem 647 palavras, mais de tres minutos contra trinta segundos das irmas, e dali nao se via."""
    import glob
    d = os.path.join(pasta, "Criativos", "_copy")
    arqs = sorted(glob.glob(os.path.join(d, "copys-*.md")))
    if not arqs: return u""
    import json as _j
    with open(arqs[-1], encoding="utf-8") as f:
        txt = f.read() if os.path.exists(arqs[-1]) else u""
    # O que vem ANTES do primeiro "## " é o cabeçalho do lote (oferta, modo, números usados,
    # conferência de sobreposição). Ele fica à vista, porque diz de onde cada número saiu, mas não é
    # copy: não ganha o botão que joga o texto na caixa da narração.
    pedacos = re.split(r"\n##\s+", u"\n" + txt)
    cabeca = pedacos[0].strip()
    partes = [p for p in pedacos[1:] if p.strip()]
    if not partes and not cabeca: return u""
    itens = []
    if cabeca:
        # O cabecalho do lote nao e copy: diz de onde saiu cada numero. Fica na lista, sem numero,
        # sem tempo e sem o botao que joga texto na caixa da narracao.
        itens.append(u'<details class="lcopy"><summary><span class="ch">&#9656;</span><span class="num"></span>'
                     u'<span class="gan" style="color:var(--mu)">sobre este lote</span></summary>'
                     u'<div class="corpo"><p class="proc" style="border:0;padding:0">%s</p></div></details>' % e(cabeca))
    for i, p in enumerate(partes, 1):
        linhas = p.strip().split(u"\n")
        titulo = linhas[0].strip()
        corpo = u"\n".join(linhas[1:]).strip()
        # Só a narração vai para a caixa: o que vem depois do primeiro "**" é a procedência (o modelo,
        # a tabela frase a frase, os takes que sustentam), que se lê aqui e não se narra. Aberta, a
        # narração vem em tamanho de leitura e a procedência abaixo, apagada: são coisas diferentes.
        falada = corpo.split(u"\n\n**")[0].strip()
        proc = corpo[len(falada):].strip()
        pal, seg = CC.tamanho(falada)
        # As duas regras da casa, conferidas aqui e nao num relatorio. O ponto vai para a LINHA
        # fechada: dentro do corpo, ninguem via. O botao fica: quem decide reescrever e o operador.
        probs = CC.conferir(falada)
        # Rejeitar e refazer sao o mesmo botao: quem rejeita quer outra no lugar. So aparece quando a
        # lista sabe de que construcao ela e (a aba sabe; um teste que chama a funcao solta, nao).
        refaz = (u'<button type="button" class="refazer" title="rejeita esta copy e pede outra, em cima de outro modelo"'
                 u' onclick=\'event.preventDefault();event.stopPropagation();refazerCopy(%s,%s,%d,%s)\'>refazer</button>'
                 % (e(_j.dumps(tid)), e(_j.dumps(os.path.join(u"Criativos", u"_copy", os.path.basename(arqs[-1])).replace(os.sep, u"/"))),
                    i, e(_j.dumps(CC.gancho(falada, 70) or titulo)))) if tid else u""
        itens.append(
            u'<details class="lcopy"><summary><span class="ch">&#9656;</span><span class="num">%02d</span>'
            u'<span class="gan" title="%s">%s</span><span class="pt%s" title="%s"></span>'
            u'<span class="tempo">%d pal · %s</span>'
            u'<button type="button" class="usar" title="joga a narração na primeira caixa vazia do lote"'
            u' onclick=\'event.preventDefault();event.stopPropagation();usarCopy(%s)\'>usar</button>%s</summary>'
            u'<div class="corpo">%s<p class="narra">%s</p>%s</div></details>'
            % (i, e(titulo), e(CC.gancho(falada) or titulo), u" av" if probs else u"",
               e(u"; ".join(probs)) if probs else u"", pal, e(CC.relogio(seg)), e(_j.dumps(falada)), refaz,
               (u'<p class="conf">%s</p>' % u"<br>".join(u"confira: " + e(x) for x in probs)) if probs else u"",
               e(falada), (u'<p class="proc">%s</p>' % e(proc)) if proc else u""))
    return (u'<div class="lcopys"><div class="cap"><b>Copys escritas</b><span>%d copy(s)</span>'
            u'<span class="arq">%s</span></div>%s</div>'
            % (len(partes), e(os.path.basename(arqs[-1])), u"".join(itens)))

def _bloco_presets():
    """Presets globais: um clique preenche o formulário (no navegador); excluir vai ao servidor."""
    import json as _j
    from painel import presets as P
    from construcao import formatos as F
    ps = P.listar()
    if not ps: return u'<div class="sub" style="font-size:12.5px;margin:0 0 10px">Nenhum preset salvo ainda. Configure o criativo abaixo e use "Salvar preset" no rodapé para reaproveitar em qualquer oferta.</div>'
    nf = {t: n for t, n, _ in F.FORMATOS}; nl = dict(C.estilos_legenda())
    itens = u"".join(u'<div class="preset"><div class="grow"><b>%s</b><small>%s</small></div><button type="button" class="btn q" onclick=\'aplicarPreset(%s)\'>%s Aplicar</button>'
                     u'<button type="button" class="btn q d" style="padding:5px 8px;font-size:12px" onclick="if(confirm(&quot;Excluir o preset %s?&quot;))excluirPreset(\'%s\')">excluir</button></div>'
                     % (e(p["nome"]), e(P.resumo(p, nf, nl, C.nome_voz)), e(_j.dumps(p.get("campos") or {}, ensure_ascii=False)), ic("spark"), e(p["nome"]), e(p["id"])) for p in ps)
    return u'<div class="campo"><label>Presets</label><div class="presets">%s</div><span id="avisoPreset" class="sub" style="display:none;font-size:12.5px;color:var(--br2)"></span></div>' % itens


def _campos_legenda(atual=None, opts=None, prefixo=""):
    """Os campos de modelo + personalização (usados no novo criativo e no 'Trocar legenda')."""
    o = opts or {}
    def sel(nome, val, ops):
        return u'<select name="%s">%s</select>' % (nome, u"".join(u'<option value="%s"%s>%s</option>' % (e(v), u" selected" if v == val else u"", e(r)) for v, r in ops))
    return (u'<div class="campo"><label>Modelo de legenda <span style="font-weight:400;color:var(--mu2)">(passe o mouse para ver em movimento)</span></label><div class="pick leg">%s</div></div>'
            u'<details style="margin:6px 0 10px"%s><summary class="sub" style="cursor:pointer;margin:0">Personalizar a legenda (posição, tamanho, cores, caixa alta)</summary>'
            u'<div class="duas" style="margin-top:8px"><div class="campo"><label>Posição na tela</label>%s</div>'
            u'<div class="campo"><label>Tamanho <span class="tamv">%s%%</span></label><input type="range" name="leg_tamanho" min="70" max="130" step="5" value="%s" oninput="this.previousElementSibling.querySelector(\'.tamv\').textContent=this.value+\'%%\'"></div></div>'
            u'<div class="duas"><div class="campo"><label>Destaque da palavra-chave</label><select name="leg_destaque" onchange="var f=this.form;f.leg_cor.parentElement.style.display=this.value==\'fixa\'?\'\':\'none\';f.leg_cores.parentElement.style.display=this.value==\'alternar\'?\'\':\'none\'">'
            u'<option value=""%s>a cor do modelo</option><option value="fixa"%s>uma cor fixa</option><option value="alternar"%s>alternar entre cores (um bloco de cada vez)</option><option value="nenhum"%s>sem destaque</option></select></div>'
            u'<div class="campo"><label>Caixa alta</label>%s</div></div>'
            u'<div class="duas"><div class="campo" style="%s"><label>Cor fixa</label><input type="color" name="leg_cor" value="%s" style="width:60px;height:34px;border:0;background:none;padding:0"></div>'
            u'<div class="campo" style="%s"><label>Cores para alternar (#hex separados por vírgula)</label><input type="text" name="leg_cores" value="%s"></div></div>'
            u'<div class="duas"><div class="campo"><label>Cor do texto <span style="font-weight:400;color:var(--mu2)">(vazio = a do modelo)</span></label><input type="text" name="leg_cor_texto" placeholder="#ffffff" value="%s"></div>'
            u'<div class="campo"><label>Cor do contorno</label><input type="text" name="leg_cor_contorno" placeholder="#000000" value="%s"></div></div>'
            u'<div class="duas"><div class="campo"><label>Cor da sombra (ou da caixa)</label><input type="text" name="leg_cor_sombra" placeholder="#000000" value="%s"></div>'
            u'<div class="campo"><label>Letra dentro da marca-texto</label><input type="text" name="leg_cor_marca" placeholder="#000000 (só no Marca-texto)" value="%s"></div></div></details>'
            % (_pick_legendas(atual), u" open" if o else u"",
               sel("leg_posicao", o.get("posicao", ""), [("", u"a do modelo"), ("rodape", u"rodapé"), ("meio-baixo", u"meio-baixo"), ("centro", u"centro"), ("alto", u"alto")]),
               e(o.get("tamanho") or "100"), e(o.get("tamanho") or "100"),
               u" selected" if not o.get("destaque") else u"", u" selected" if o.get("destaque") == "fixa" else u"", u" selected" if o.get("destaque") == "alternar" else u"", u" selected" if o.get("destaque") == "nenhum" else u"",
               sel("leg_caixa", o.get("caixa", ""), [("", u"a do modelo"), ("alta", u"tudo em maiúsculas"), ("normal", u"como escrito")]),
               u"" if o.get("destaque") == "fixa" else u"display:none", e(o.get("cor") or "#ffe500"),
               u"" if o.get("destaque") == "alternar" else u"display:none", e(o.get("cores") or "#ffe500,#00f0e8,#ff7a0a"),
               e(o.get("cor_texto", "")), e(o.get("cor_contorno", "")), e(o.get("cor_sombra", "")), e(o.get("cor_marca", ""))))


def _pick_legendas(atual=None):
    out = []
    for i, (k, nome) in enumerate(C.estilos_legenda()):
        img = (u'<video class="hv" muted loop playsinline preload="none" poster="/legenda-preview/%s.png" data-src="/legenda-video/%s.mp4"></video>' % (e(k), e(k))) if C.preview_legenda(k) else u""
        marcado = (k == atual) if atual else (i == 0)
        out.append(u'<label><input type="radio" name="legenda" value="%s"%s>%s<span>%s</span></label>' % (e(k), u" checked" if marcado else u"", img, e(nome)))
    return u"".join(out)


def _revisao(r):
    u"""Uma revisão em uma linha, seja qual for o formato que está gravado no meta.json.

    Havia dois no código: a troca de take (com `trecho`, `de` e `para`) e a troca de legenda. O
    terceiro, que é o único que existe em disco, é a refação do criativo inteiro, com o motivo
    escrito e SEM `trecho`: a linha estourava com KeyError no meio do HTML, o servidor fechava a
    conexão sem resposta e a aba inteira da oferta virava erro de rede no navegador (07/11/2026, a
    criativo de referência). Formato que ninguém previu vira a versão e o que der para ler, nunca exceção:
    uma linha de texto descritivo não pode derrubar a tela que mostra os vídeos.
    """
    k = r.get("k") or r.get("versao") or u"?"
    tipo = r.get("tipo") or (u"take" if "trecho" in r else (u"legenda" if "legenda" in r else u"refeito"))
    if tipo == "take" and "trecho" in r:
        return u"v%s trecho %s: %s \u2192 %s" % (k, r.get("trecho"), r.get("de") or u"?", r.get("para") or u"?")
    if tipo == "legenda":
        return u"v%s legenda: %s" % (k, r.get("legenda") or u"")
    motivo = (r.get("motivo") or u"").strip().replace(u"\n", u" ")
    return u"v%s refeito%s" % (k, (u": " + motivo[:110] + (u"..." if len(motivo) > 110 else u"")) if motivo else u"")


def _estado_ticket(t):
    if not t: return u""
    est = t.get("estado", ""); p = t.get("passo", 0)
    tl = D.fluxo(t["fluxo"]).get("passos", []); nome = tl[p]["nome"] if p < len(tl) else ""
    cls = {"em_andamento": "br", "falhou": "bad", "concluido": "rodando", "pendente": ""}.get(est, "")
    rot = {"em_andamento": u"em andamento: %s" % nome, "falhou": u"falhou em %s" % nome, "concluido": u"pronto", "pendente": u"na fila"}.get(est, est)
    return u'<a class="tag %s" href="/construcao/%s" title="ver o ticket"><i></i>%s</a>' % (cls, e(t["id"]), e(rot))


def _arq_url(rel):
    u"""A URL da rota /arq/ para um caminho relativo a OFERTAS_DIR. O quote existe porque a pasta do
    banco tem espaços no nome ("Banco de UGC")."""
    return u"/arq/" + urllib.parse.quote(rel, safe="/")


def _ugc_previa(u, prev):
    u"""A miniatura da linha e, por cima dela, o vídeo leve que toca no hover.

    `prev` vem do construcao/previa_ugc (`disponiveis`) e é None para quem ainda não tem: aí a linha
    leva um tracejado no lugar, porque a geração dos 50 leva minutos e roda em segundo plano, então
    item sem prévia é estado normal e não pode quebrar a lista.

    O vídeo sai sem `src` de propósito, com o caminho no `data-src`: 50 vídeos carregando de uma vez
    travam a página. Quem põe o src é o ugcTocar, no mouseenter.
    """
    if not prev:
        return u'<span class="mini vazia" title="sem prévia ainda"></span>'
    return (u'<span class="mini"><img loading="lazy" src="%s" alt="">'
            u'<video muted loop playsinline preload="none" data-src="%s"></video></span>'
            % (e(_arq_url(prev[u"miniatura"])), e(_arq_url(prev[u"video"]))))


def _ugc_opcao(u, prev=None):
    u"""Uma linha do banco: a prévia, o nome, a cena, a duração e a resolução, que é o que decide se
    serve de anúncio.

    O form="fNovo" é obrigatório: a seção fica FORA do formulário de novo criativo, e sem ele o
    navegador simplesmente não manda o campo, deixando a escolha do operador presa na tela.
    O data-seg leva a duração para o filtro que esconde o que não cabe na narração.
    """
    baixa = u" baixa" if (u.get(u"largura") or 0) < 720 else u""
    seg = int(round(u.get(u"duracao") or 0))
    return (u'<label class="ugc%s" data-cena="%s" data-seg="%d">'
            u'<input type="radio" name="ugc" form="fNovo" value="%s">%s'
            u'<span class="txt"><b>%s</b><span>%s · %s · %d s · %dx%d</span></span></label>') % (
        baixa, u.get(u"cena") or u"", seg, u[u"arquivo"], _ugc_previa(u, prev), u[u"arquivo"],
        u.get(u"cena") or u"", u.get(u"sexo") or u"", seg,
        u.get(u"largura") or 0, u.get(u"altura") or 0)


def _botao_previa(tid):
    u"""O botão que gera as prévias que faltam, mais o que a última rodada fez.

    Botão e não geração na abertura da tela: o banco real inteiro levou 478,7 s (medido em
    25/11/2026, 50 UGC e 100 arquivos), e nenhuma requisição de navegador espera isso. O mesmo desenho do "Regerar prévia" do editor
    (painel/editor_salvar.py, `regerar`): dispara numa thread e volta na hora.
    """
    if PU.gerando():
        return (u'<span class="ugc-previa"><span class="sub">%s gerando as prévias; '
                u'recarregue a página para vê-las</span></span>' % ic(u"clock"))
    faltam = len(PU.plano()[u"gerar"])
    r = PU.relatorio() or {}
    feitas = (u'<span class="sub">%d prévia(s) na última rodada, %d s</span>'
              % (len(r.get(u"gerados") or []), int(r.get(u"segundos") or 0))) if r else u""
    if not faltam:
        return u'<span class="ugc-previa"><span class="sub">prévias em dia</span>%s</span>' % feitas
    return (u'<span class="ugc-previa">%s'
            u'<form class="inl" method="post" action="/acao"><input type="hidden" name="id" value="%s">'
            u'<button class="btn q" name="acao" value="ugc_previa">%s Gerar as prévias (%d)</button>'
            u'</form></span>' % (feitas, e(tid), ic(u"refresh"), faltam))


def _bloco_ugc(tk, itens=None, tid=u""):
    u"""A seção de UGC: o operador escolhe de quem é a boca, vendo a pessoa.

    A duração aparece em cada um porque a regra do lip sync é dura: 26 dos 50 UGC têm menos de 59,5 s,
    e escolher um curto demais só apareceria como ticket falhado meia hora depois. A resolução aparece
    porque 14 dos 50 são 404x720, pequenos demais para anúncio, e isso tem de se ver antes. A prévia é
    a continuação da mesma ideia: até 25/11/2026 a linha dizia tudo do arquivo e nada da pessoa, e de
    quem era a boca o operador só descobria com o criativo pronto.

    `itens` vem de fora quando quem chama já leu o banco (a tela lê uma vez e usa a mesma lista aqui
    e no botão de produzir): ler duas vezes é inventariar duas vezes.
    """
    itens = B.listar() if itens is None else itens
    if not itens:
        return _secao(ic(u"user"), u"Banco de UGC") + u'<p class="vazio">nenhum UGC no banco</p>'
    prev = PU.disponiveis()
    filtros = (u'<button type="button" class="f on" data-cena="">todas</button>' +
               u"".join(u'<button type="button" class="f" data-cena="%s">%s</button>' % (c, c)
                        for c in B.CENAS))
    nenhum = (u'<label class="ugc nenhum" data-cena="" data-seg="99999">'
              u'<input type="radio" name="ugc" form="fNovo" value="" checked>'
              u'<span class="txt"><b>sem UGC</b>'
              u'<span>criativo montado com os takes da oferta</span></span></label>')
    return (_secao(ic(u"user"), u"Banco de UGC", len(itens), _botao_previa(tid)) +
            u'<div class="ugc-filtros">' + filtros + u'</div>' +
            u'<div class="ugc-lista" id="ugcLista">' + nenhum +
            u"".join(_ugc_opcao(u, prev.get(u[u"arquivo"])) for u in itens) + u'</div>')


def tela(t, aviso=""):
    pasta = D.pasta_oferta(t); rel = D.rel(pasta); en = t["entrada"]
    tk = C.takes(pasta); pux = C.estado_puxada(pasta); origem = C._json(os.path.join(C.takes_dir(pasta), "_origem.json"), {}) or {}
    crs = C.listar(pasta); tks = C.tickets_criativos(pasta)
    corpo = CSS
    if aviso: corpo += u'<div class="dec" style="margin-bottom:12px">%s %s</div>' % (ic("spark"), e(aviso))
    corpo += (u'<p class="row"><a href="/construcao/%s">%s construção</a><a href="/pagina/%s" style="margin-left:14px">%s página</a><a href="/carrossel/%s" style="margin-left:14px">%s carrosséis</a>'
              u'<a class="btn" style="margin-left:auto" href="/laboratorio/%s">%s Laboratório de criativos</a></p>'
              % (e(t["id"]), ic("back"), e(t["id"]), ic("doc"), e(t["id"]), ic("img"), e(t["id"]), ic("build")))
    corpo += u'<p class="sub">%s</p>' % e(en.get("titulo") or (en.get("modelagem") or {}).get("headline") or t["oferta"])
    # A faixa de acompanhamento e a linha de novidade. Nascem vazias e escondidas: quem as preenche é o
    # abPulso, a cada 5 segundos, enquanto houver algo vivo nesta aba.
    corpo += u'<div id="faixaAb" class="row" style="display:none;gap:6px;flex-wrap:wrap;margin:8px 0 0"></div>'
    # O aviso do clique e o que esta rodando vao na barra fixa: no corpo da pagina eles caem 30 a 40 KB
    # acima dos botoes de gerar, fora da vista de quem acabou de clicar.
    corpo += (u'<div id="barraAb"><div id="vivosAb" class="vv"></div>'
              u'<p id="avisoAb"></p></div>')

    # ---- takes ----
    corpo += _secao(ic("play"), u"Takes da oferta", len(tk))
    corpo += (u'<form method="post" action="/acao" class="card"><input type="hidden" name="id" value="%s">'
              u'<div class="campo"><label>Link da pasta no Google Drive</label><input type="text" name="drive" placeholder="https://drive.google.com/drive/folders/..." value="%s"></div>'
              u'<p class="sub" style="font-size:13px">O servidor copia só os vídeos da pasta (rclone, retomável). Rode de novo quando adicionar takes: só os novos descem.</p>'
              u'<button class="btn p" name="acao" value="puxar_takes"%s>%s %s</button></form>'
              % (e(t["id"]), e(origem.get("drive", "")), u" disabled" if pux["rodando"] else u"", ic("refresh"), u"Puxando..." if pux["rodando"] else u"Puxar takes do Drive"))
    if pux["log"]: corpo += u'<div class="log" id="logPux" style="margin-top:10px">%s</div>' % e(pux["log"])
    if pux["rodando"]: corpo += u'<p class="sub" style="font-size:12.5px;margin:6px 0 0">%s Puxando e inventariando; a tela atualiza sozinha quando terminar.</p>' % ic("clock")
    if tk:
        cards = u""
        for x in tk:
            q = x.get("quadros") or []
            img = (u'<img loading="lazy" src="/arq/%s/Criativos/takes/_inventario/%s" alt="">' % (e(rel), e(q[len(q) // 2]))) if q else u'<div style="aspect-ratio:9/16;background:#000"></div>'
            cards += (u'<div class="take">%s<div class="n"><b title="%s">%s</b>%s</div></div>'
                      % (img, e(x["path"]), e(x["path"]), (u"%.1f s%s" % (x.get("duracao") or 0, u" · HDR" if x.get("hdr") else u"")) if x.get("duracao") else u"sem inventário"))
        corpo += u'<div class="takes">%s</div>' % cards
        if not C.inventariado(pasta) and not pux["rodando"]:
            corpo += (u'<form class="inl" method="post" action="/acao"><input type="hidden" name="id" value="%s"><button class="btn" name="acao" value="inventariar_takes">%s Inventariar os takes novos (quadros e duração)</button></form>'
                      % (e(t["id"]), ic("refresh")))
        elif os.path.exists(os.path.join(C.inventario_dir(pasta), "folha-contato.jpg")):
            corpo += u'<p><a class="btn q" href="/arq/%s/Criativos/takes/_inventario/folha-contato.jpg" target="_blank">%s Abrir a folha de contato</a></p>' % (e(rel), ic("ext"))
    else:
        corpo += u'<div class="empty">Nenhum take ainda. Cole o link da pasta do Drive ou envie os vídeos.</div>'

    # ---- novo criativo ----
    # ---- vozes ----
    vs = C.vozes()
    corpo += _secao(ic("chat"), u"Vozes", len(C.vozes()),
                    u'<span class="sub" style="margin:0;font-size:12.5px">ElevenLabs</span>')
    def _voz(i, v):
        audio = (u'<audio controls preload="none" src="/voz/%s.mp3" style="height:30px;width:230px"></audio>' % e(v["id"])) if C.preview_voz(v["id"]) else u'<span class="sub" style="margin:0;font-size:12px">sem amostra</span>'
        padrao = (u'<span class="tag br"><i></i>padrão</span>' if i == 0 else
                  u'<form class="inl" method="post" action="/acao"><input type="hidden" name="id" value="%s"><input type="hidden" name="voz" value="%s"><button class="btn q" name="acao" value="voz_padrao" style="padding:4px 9px;font-size:12px">tornar padrão</button></form>' % (e(t["id"]), e(v["id"])))
        return (u'<div class="row" style="gap:10px;padding:6px 0;border-bottom:1px solid var(--line)"><b style="min-width:260px">%s</b>%s%s'
                u'<form class="inl right" method="post" action="/acao"><input type="hidden" name="id" value="%s"><input type="hidden" name="voz" value="%s"><button name="acao" value="remover_voz" title="tirar da lista" style="background:none;border:0;color:var(--mu);cursor:pointer;font-size:16px">&times;</button></form></div>'
                % (e(v["nome"]), audio, padrao, e(t["id"]), e(v["id"])))
    lista = u"".join(_voz(i, v) for i, v in enumerate(vs))
    corpo += (u'<div class="card"><div style="margin-bottom:10px">%s</div>'
              u'<form method="post" action="/acao" class="row" style="gap:8px"><input type="hidden" name="id" value="%s">'
              u'<input type="text" name="voz" placeholder="ID da voz no ElevenLabs (ex.: PznTnBc8X6pvixs9UkQm)" style="flex:1;min-width:260px;background:var(--s2);border:1px solid var(--line);color:var(--tx);padding:9px 11px;border-radius:var(--r2);font-family:inherit;font-size:14px">'
              u'<button class="btn" name="acao" value="adicionar_voz">%s Adicionar voz</button></form>'
              u'<p class="sub" style="font-size:12.5px;margin:8px 0 0">O nome vem do ElevenLabs pelo ID (a voz precisa estar na sua biblioteca). A primeira da lista é a padrão.</p></div>'
              % (lista or u'<span class="sub" style="margin:0">nenhuma voz registrada ainda</span>', e(t["id"]), ic("plus")))

    # O banco é lido uma vez: a seção mostra os UGC e o botão de produzir decide por ele também.
    # Criativo de UGC não tem take nenhum (a boca vem do banco), então exigir takes para liberar o
    # botão trancava justamente o caso novo: a seção aparecia e a escolha não tinha como ser enviada.
    ugcs = B.listar()
    corpo += _bloco_ugc(tk, ugcs, t["id"])
    corpo += _secao(ic("plus"), u"Novo criativo")
    opc_voz = u"".join(u'<option value="%s">%s</option>' % (e(v["id"]), e(v["nome"])) for v in vs)
    corpo += (u'<form method="post" action="/acao" class="card" id="fNovo"><input type="hidden" name="id" value="%s">'
              u'%s'
              u'<div class="modo"><label><input type="radio" name="modo" value="1" checked onchange="modoLote(1)"><b>Individual</b><small>1 criativo</small></label>'
              u'<label><input type="radio" name="modo" value="5" onchange="modoLote(5)"><b>Lote de 5</b><small>5 copies, mesmas configurações</small></label>'
              u'<label><input type="radio" name="modo" value="10" onchange="modoLote(10)"><b>Lote de 10</b><small>10 copies, mesmas configurações</small></label></div>'
              u'<div class="duas"><div class="campo"><label>Voz</label><select name="voz" onchange="ouvir(this)">%s</select><audio id="ouvirVoz" controls preload="none" style="height:30px;width:100%%;margin-top:6px"></audio></div></div>'
              u'<div class="campo"><label>Hook visual: take que abre o vídeo (primeiro frame)</label><div class="pick">%s</div></div>'
              u'%s%s'
              u'<div class="campo"><label>Velocidade da narração <span id="velv">1.00x</span> (tratamento nosso no áudio, tom preservado; não é o ElevenLabs)</label>'
              u'<input type="range" name="velocidade" min="1" max="2" step="0.05" value="1" oninput="document.getElementById(\'velv\').textContent=(+this.value).toFixed(2)+\'x\'"></div>'
              u'%s<div id="copies">%s</div><span class="sub" style="font-size:12px;margin:4px 0 0">O que aparece riscado em laranja não é narrado (rótulos de estrutura como HOOK, BODY e CTA e linhas inteiras entre colchetes); +80 vira "mais de 80". Voz, velocidade, legenda e hook valem para todas as copies do lote.</span>'
              u'<button class="btn p" name="acao" value="novo_criativo" onclick="return gerar(this)"%s>%s Produzir criativo(s)</button>%s'
              u'<span class="row" style="gap:6px;margin-left:14px;display:inline-flex;align-items:center"><input type="text" name="preset_nome" placeholder="salvar esta configuração como preset..." style="width:280px;padding:7px 10px;font-size:13px" onkeydown="if(event.key===\'Enter\'){event.preventDefault();this.nextElementSibling.click();}">'
              u'<button class="btn q" name="acao" value="preset_salvar" style="padding:7px 10px;font-size:13px" formnovalidate>%s Salvar preset</button></span></form>'
              % (e(t["id"]), _bloco_presets(), opc_voz or u'<option value="">registre uma voz acima</option>', _pick_takes(tk, rel), _campos_formato(tk), _campos_legenda(), _bloco_copy(t, pasta, tk), _caixa_copy(1), u"" if (vs and (tk or ugcs)) else u" disabled", ic("play"),
                 u"" if (tk or ugcs) else u'<span class="sub" style="margin-left:10px;font-size:13px">precisa de takes (ou de um UGC no banco) antes</span>', ic("save")))

    # ---- criativos ----
    if crs:
        corpo += _secao(ic("img"), u"Criativos produzidos", len(crs)) + u'<div class="crs">'
        opcoes_takes = [x["path"] for x in tk]
        for c in crs:
            tks_c = sorted(tks.get(c["rel"], []), key=lambda x: x["id"])
            ult = tks_c[-1] if tks_c else None
            # O `criado` e a hora em que a pasta nasceu, antes de existir audio: sozinho, ele passa por
            # hora de entrega. O fim vem do historico do ticket, que ja o guarda passo a passo.
            _i, _f, _m = _tempos_do_ticket(ult)
            quando = (u"%s, pronto %s (%d min)" % (c["criado"], _f, round(_m))) if _f else c["criado"]
            corpo += (u'<div class="cr"><div class="row"><b>%s</b><span class="sub" style="margin:0 0 0 6px;font-size:12.5px">%s · %s · voz %s%s</span><span class="right">%s</span></div>'
                      % (e(c["nome"]), e(c["pasta"]), e(quando), e(c["voz_nome"]), (u" · %.2fx" % c["velocidade"]) if c["velocidade"] != 1.0 else u"", _estado_ticket(ult)))
            o = c.get("legenda_opts") or {}
            ajustes = u", ".join(x for x in (o.get("posicao", ""), (u"%s%%" % o["tamanho"]) if o.get("tamanho") and str(o["tamanho"]) != "100" else u"", {"fixa": u"cor fixa", "alternar": u"cores alternando", "nenhum": u"sem destaque"}.get(o.get("destaque"), u""), o.get("caixa", ""),
                                            u"cores próprias" if any(o.get(k) for k in ("cor_texto", "cor_contorno", "cor_sombra", "cor_marca")) else u"") if x)
            from construcao import formatos as F
            fm = c.get("formato") or {}; nomes_f = {t: n for t, n, _ in F.FORMATOS}
            ftxt = nomes_f.get(fm.get("tipo") or "inteiro", fm.get("tipo") or "inteiro") + ((u" só no hook" if fm.get("so_hook", True) else u" inteiro") if (fm.get("tipo") or "inteiro") != "inteiro" else u"")
            ex = [k for k in ("caixinha",) if (c.get("elementos") or {}).get(k)]
            corpo += u'<div class="sub" style="font-size:12px;margin:-4px 0 0">formato: %s%s · hook: %s · legenda: %s%s</div>' % (e(ftxt), (u" + " + u", ".join(ex)) if ex else u"", e(c["hook_take"] or u"escolhido pelo agente"), e(dict(C.estilos_legenda()).get(c["legenda"], c["legenda"]).split(":")[0]), (u" (%s)" % e(ajustes)) if ajustes else u"")
            if c.get("linhagem"): corpo += u'<div class="sub" style="font-size:12px;margin:-4px 0 0">%s laboratório (%s): %s</div>' % (ic("build"), e(u"corte rápido" if c.get("mistura") == "corte" else u"produção completa"), e(c["linhagem"]))
            corpo += u'<details class="copy"><summary>copy da narração</summary><pre>%s</pre></details>' % e(c["copy"].strip())
            if c["final"]:
                corpo += (u'<div class="vid"><video controls preload="metadata" src="/arq/%s/%s/final.mp4?v=%d"></video><div>'
                          % (e(rel), e(c["rel"]), len(c["revisoes"])))
                corpo += u'<div class="qa">%s</div>' % e(re.sub(r"^# .*\n", "", c["qa_md"]).strip() or u"sem relatório de QA")
                corpo += u'<p class="row" style="margin:10px 0 0;gap:8px"><a class="btn" href="/arq/%s/%s/final.mp4" download>%s Baixar MP4</a>' % (e(rel), e(c["rel"]), ic("zip"))
                corpo += u"".join(u'<a class="btn q" href="/arq/%s/%s/%s" target="_blank">%s</a>' % (e(rel), e(c["rel"]), e(v), e(v.replace("final-", "").replace(".mp4", ""))) for v in c["versoes"])
                corpo += u'</p></div></div>'
            elif ult and ult.get("estado") == "falhou":
                h = (ult.get("historico") or [])[-1] if ult.get("historico") else {}
                corpo += u'<div class="dec no">%s Falhou: %s %s</div>' % (ic("alert"), e((h.get("nota") or "")[:400]), _retomar(ult["id"]))
            else:
                corpo += u'<p class="sub" style="font-size:13px;margin:0">O vídeo aparece aqui quando o ticket terminar (narração, limpeza, timeline, legendas, render e QA: 15 a 40 min no servidor).</p>'
            # timeline com troca de take
            tl = c["timeline"]
            if tl and tl.get("segments"):
                inv = {x["path"]: x for x in tk}; t0 = 0.0; segs = u""
                for i, s in enumerate(tl["segments"]):
                    dur = float(s.get("duration") or 0); x = inv.get(s.get("path")) or {}; q = x.get("quadros") or []
                    img = (u'<img loading="lazy" src="/arq/%s/Criativos/takes/_inventario/%s" alt="">' % (e(rel), e(q[len(q) // 2]))) if q else u'<div style="aspect-ratio:9/16;background:#000"></div>'
                    ops = u"".join(u'<option value="%s"%s>%s</option>' % (e(p), u" selected" if p == s.get("path") else u"", e(p)) for p in opcoes_takes)
                    segs += (u'<form class="seg" method="post" action="/acao"><input type="hidden" name="id" value="%s"><input type="hidden" name="pasta" value="%s"><input type="hidden" name="idx" value="%d">%s'
                             u'<div class="t"><b>%d · %.1f s a %.1f s</b><br>%s</div><select name="take" data-orig="%s" onchange="mudou(this)">%s</select>'
                             u'<input type="text" name="inicio" inputmode="decimal" autocomplete="off" placeholder="início (s)" title="Segundo do take onde o trecho começa, como 5 ou 5,5. Vazio: 0,2 s, como sempre." oninput="mudou(this)">'
                             u'<button name="acao" value="trocar_take">Trocar e re-renderizar</button></form>'
                             % (e(t["id"]), e(c["pasta"]), i, img, i + 1, t0, t0 + dur, e(_texto_trecho(c["transcricao"], t0, t0 + dur)[:110]), e(s.get("path", "")), ops))
                    t0 += dur
                corpo += u'<div class="tl">%s</div><p class="sub" style="font-size:12px;margin:0">Revisão pontual: escolha outro take num trecho e clique em trocar. Só esse trecho muda; narração, legendas e o resto ficam iguais. O campo "início" é o segundo do take onde o trecho começa; vazio, começa em 0,2 s.</p>' % segs
            if c["revisoes"]:
                corpo += u'<p class="sub" style="font-size:12px;margin:0">Revisões: %s</p>' % e(u"; ".join(_revisao(r) for r in c["revisoes"]))
            if c["transcricao"] and c["timeline"]:
                corpo += (u'<details class="copy"><summary>%s Trocar legenda (só a legenda muda; narração e cortes ficam)</summary>'
                          u'<form method="post" action="/acao" style="margin-top:8px"><input type="hidden" name="id" value="%s"><input type="hidden" name="pasta" value="%s">%s'
                          u'<button class="btn p" name="acao" value="trocar_legenda">%s Aplicar e re-renderizar</button></form></details>'
                          % (ic("doc"), e(t["id"]), e(c["pasta"]), _campos_legenda(c["legenda"], c.get("legenda_opts") or {}), ic("play")))
            if (c.get("formato") or {}).get("tipo") == "noticia":
                png = os.path.join(pasta, c["pasta"], "noticia.png")
                corpo += (u'<form method="post" action="/acao" class="row" style="gap:8px;margin-bottom:6px"><input type="hidden" name="id" value="%s"><input type="hidden" name="pasta" value="%s">'
                          u'<button class="btn q" name="acao" value="exportar_noticia">%s Exportar como imagem (1080x1920)</button>%s</form>'
                          % (e(t["id"]), e(c["pasta"]), ic("img"), (u'<a class="btn" href="/arq/%s/%s/noticia.png" target="_blank">%s abrir noticia.png</a>' % (e(rel), e(c["pasta"]), ic("ext"))) if os.path.exists(png) else u""))
            corpo += (u'<form method="post" action="/acao" class="row" style="gap:8px"><input type="hidden" name="id" value="%s"><input type="hidden" name="pasta" value="%s">'
                      u'<button class="btn q" name="acao" value="refazer_criativo" title="mesma copy e voz, timeline nova">%s Refazer do zero (nova versão)</button></form></div>' % (e(t["id"]), e(c["pasta"]), ic("refresh")))
        corpo += u'</div>'
    # Liga o acompanhamento sempre: ele pergunta uma vez, e se nada estiver vivo para de perguntar.
    corpo += u'<script>abLigar(%s)</script>' % __import__("json").dumps(t["id"])
    return pagina(u"Criativos", corpo, "construcoes", D.contadores())


def _retomar(tid):
    return (u'<form class="inl" method="post" action="/acao"><input type="hidden" name="id" value="%s"><button class="btn" name="acao" value="retomar">%s Tentar de novo</button></form>'
            % (e(tid), ic("refresh")))
