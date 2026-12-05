# -*- coding: utf-8 -*-
"""Laboratório de criativos (lateralizações) de uma oferta: biblioteca de blocos, mesa de mistura, matriz, misturas feitas."""
import json, os
from construcao import criativos as C, laboratorio as L
from painel import dados as D, presets as P
from painel.ui import pagina, e, ic

CSS = u"""<style>
.lab table{width:100%;border-collapse:separate;border-spacing:6px 6px}.lab th{font-size:12px;color:var(--mu);text-align:left;font-weight:600;padding:0 6px}
.lab th.cr{font-size:13px;color:var(--tx)}.lab th.cr small{display:block;color:var(--mu);font-weight:400;font-size:11px}
.bl{background:var(--s2);border:1px solid var(--line);border-radius:var(--r2);padding:8px 10px;vertical-align:top;min-width:180px;max-width:320px;position:relative}
.bl .tx{font-size:12.5px;line-height:1.4;max-height:5.6em;overflow:hidden;cursor:pointer}.bl .tx.aberto{max-height:none}.bl .rd{display:flex;gap:6px;align-items:center;margin-top:6px;flex-wrap:wrap}
.bl .rd .btn{padding:3px 8px;font-size:11.5px}.bl .tm{font-size:11px;color:var(--mu)}.bl .est{font-size:11px;padding:2px 7px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--tx)}
.bl .nota{width:100%;margin-top:5px;background:var(--s1);border:1px solid var(--line);color:var(--tx);border-radius:6px;padding:3px 7px;font-size:11.5px;font-family:inherit;box-sizing:border-box}
.bl.hook{border-left:3px solid var(--warn)}.bl.body{border-left:3px solid var(--info)}.bl.cta{border-left:3px solid var(--ok)}.bl input[type=checkbox]{margin:0}.bl.oculto{display:none}
.mesa{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:8px 0}.slot{background:var(--s2);border:2px dashed var(--line);border-radius:var(--r2);padding:10px;min-height:96px}
.slot.cheio{border-style:solid;border-color:var(--br)}.slot b{display:block;font-size:12px;color:var(--mu);margin-bottom:4px}.slot .tx{font-size:12.5px;line-height:1.4}.slot small{display:block;color:var(--mu);font-size:11px;margin-top:4px}
.aviso{color:var(--warn);font-size:12.5px;margin:4px 0}.mix{display:flex;gap:10px;align-items:center;padding:8px 10px;background:var(--s2);border:1px solid var(--line);border-radius:var(--r2);margin-bottom:6px;flex-wrap:wrap}
.mix b{font-size:13px}.mix small{display:block;color:var(--mu);font-size:11.5px}.mix .st{font-size:11.5px;padding:2px 8px;border-radius:999px;border:1px solid var(--line)}
.previa{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:6px;margin:8px 0}.previa label{display:flex;gap:8px;align-items:flex-start;font-size:12px;background:var(--s2);border:1px solid var(--line);border-radius:var(--r2);padding:6px 8px}
.filtro{background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:7px 10px;border-radius:var(--r2);font-family:inherit;font-size:13px;min-width:280px}
</style>"""


def _estado(et, bid): return (et.get(bid) or {}).get("estado") or "novo"


def _celula(b, et, rel, com_video=True, extra=u""):
    bid = b["id"]; est = _estado(et, bid); nota = (et.get(bid) or {}).get("nota") or b.get("nota") or u""
    ver = (u'<a class="btn" target="_blank" href="/arq/%s/Criativos/%s/final.mp4#t=%s,%s">%s ver</a>' % (e(rel), e(b["pasta"]), e(str(b["de"])), e(str(b["ate"])), ic("play"))) if (com_video and b.get("pasta") and b.get("de") is not None and b.get("final")) else u""
    tm = (u'<span class="tm">%.1f s</span>' % (float(b["ate"]) - float(b["de"]))) if b.get("de") is not None else u""
    ests = u"".join(u'<option value="%s"%s>%s</option>' % (x, u" selected" if x == est else u"", x) for x in L.ESTADOS)
    dados = {"id": bid, "tipo": b["tipo"], "texto": b["texto"][:220], "origem": b.get("criativo") or u"bloco solto", "voz": b.get("voz") or u"", "formato": b.get("formato") or u"", "legenda": b.get("legenda") or u"", "video": bool(b.get("final"))}
    busca = (b["texto"] + u" " + nota + u" " + (b.get("criativo") or u"")).lower()
    return (u'<td class="bl %s" id="cel-%s" data-busca="%s"><div class="tx" onclick="this.classList.toggle(\'aberto\')">%s</div>'
            u'<div class="rd"><button type="button" class="btn q" onclick="porNaMesa(%s)">%s usar</button>%s%s'
            u'<label class="tm" title="entra na matriz"><input type="checkbox" name="mx_%s" value="%s" form="fMatriz" data-txt="%s" data-origem="%s" onchange="previaMatriz()"> matriz</label>'
            u'<select class="est" onchange="etiquetar(%s,this.value,null)">%s</select>%s</div>'
            u'<input class="nota" type="text" value="%s" placeholder="nota (ângulo, consciência...)" onchange="etiquetar(%s,null,this.value)"></td>'
            % (e(b["tipo"]), e(bid), e(busca), e(b["texto"]), e(json.dumps(dados, ensure_ascii=False)), ic("plus"), ver, tm,
               e(b["tipo"]), e(bid), e(b["texto"][:70]), e(b.get("criativo") or u"solto"), e(json.dumps(bid)), ests, extra, e(nota), e(json.dumps(bid))))


def tela(t, aviso=""):
    pasta = D.pasta_oferta(t); rel = D.rel(pasta); en = t["entrada"]
    crs, soltos, et = L.biblioteca(pasta); ps = P.listar(); mixes = L.misturas(pasta)
    corpo = CSS + u'<div class="lab">'
    if aviso: corpo += u'<div class="dec" style="margin-bottom:12px">%s %s</div>' % (ic("spark"), e(aviso))
    corpo += (u'<p class="row"><a href="/construcao/%s">%s construção</a><a href="/criativos/%s" style="margin-left:14px">%s criativos</a></p>'
              % (e(t["id"]), ic("back"), e(t["id"]), ic("play")))
    corpo += u'<p class="sub">%s</p>' % e(en.get("titulo") or t["oferta"])
    # ---- biblioteca ----
    corpo += (u'<h2>%s Biblioteca de blocos <input class="filtro" type="text" placeholder="filtrar por texto ou nota" oninput="filtrar(this.value)" style="margin-left:12px;font-weight:400"></h2>'
              u'<p class="sub">Cada criativo dividido em HOOK, BODY e CTA (pelos rótulos da copy; o tempo vem da transcrição, palavra a palavra). Clique no texto para ler inteiro; "usar" põe o bloco na mesa; "matriz" marca para as combinações; a nota fica gravada no bloco.</p>' % ic("doc"))
    if crs:
        cab = u"".join(u'<th class="cr">%s<small>%s%s%s</small></th>' % (e(c["item"]["nome"]), e(c["item"]["pasta"]), u"" if c["item"]["final"] else u" · sem vídeo ainda", u" · laboratório" if c["item"].get("mistura") else u"") for c in crs)
        linhas = u""
        for tp in L.TIPOS:
            cels = u""
            for c in crs:
                b = next((x for x in c["blocos"] if x["tipo"] == tp), None)
                cels += _celula(b, et, rel) if b else u'<td class="bl" style="opacity:.5"><span class="tm">sem %s</span></td>' % L.ROTULO[tp]
            linhas += u'<tr><th>%s</th>%s</tr>' % (L.ROTULO[tp], cels)
        corpo += u'<div style="overflow:auto"><table><tr><th></th>%s</tr>%s</table></div>' % (cab, linhas)
    else:
        corpo += u'<div class="empty">nenhum criativo nesta oferta ainda: produza os primeiros na aba Criativos</div>'
    # ---- soltos ----
    corpo += u'<h3 style="margin-top:18px">Blocos soltos</h3><p class="sub">Hooks, bodies e CTAs escritos à mão, sem vídeo ainda. Entram na mesa e na matriz como qualquer outro (só na produção completa).</p>'
    if soltos:
        def apagar(s):
            return (u'<form method="post" action="/acao" class="inl" style="margin-left:6px"><input type="hidden" name="id" value="%s"><input type="hidden" name="solto" value="%s"><button class="btn q d" name="acao" value="lab_remover_solto" style="padding:3px 8px;font-size:11.5px">apagar</button></form>'
                    % (e(t["id"]), e(s["id"][2:])))
        corpo += u'<div style="overflow:auto"><table><tr>%s</tr></table></div>' % u"".join(_celula(dict(s, criativo=None, final=False), et, rel, com_video=False, extra=apagar(s)) for s in soltos)
    corpo += (u'<form method="post" action="/acao" class="row" style="gap:8px;flex-wrap:wrap;align-items:flex-start;margin-top:8px"><input type="hidden" name="id" value="%s">'
              u'<select name="tipo"><option value="hook">HOOK</option><option value="body">BODY</option><option value="cta">CTA</option></select>'
              u'<textarea name="texto" placeholder="texto do bloco (ou vários, um por linha)" style="min-width:420px;min-height:90px;background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:8px 10px;border-radius:var(--r2);font-family:inherit;font-size:13px"></textarea>'
              u'<span style="display:flex;flex-direction:column;gap:6px"><label class="sub" style="margin:0;font-size:12.5px"><input type="checkbox" name="lote" value="1" checked> um bloco por linha</label>'
              u'<button class="btn q" name="acao" value="lab_adicionar_solto">%s Adicionar</button></span></form>' % (e(t["id"]), ic("plus")))
    # ---- mesa ----
    opc_presets = u"".join(u'<option value="%s">%s</option>' % (e(p["id"]), e(p["nome"])) for p in ps)
    corpo += (u'<h2 style="margin-top:26px">%s Mesa de mistura</h2><p class="sub">Escolha um hook, um body e um CTA de criativos diferentes (ou do mesmo). Corte rápido emenda os vídeos prontos (em segundo plano); produção completa grava narração nova com a configuração escolhida.</p>'
              u'<form method="post" action="/acao" id="fMesa"><input type="hidden" name="id" value="%s"><input type="hidden" name="b_hook" id="b_hook"><input type="hidden" name="b_body" id="b_body"><input type="hidden" name="b_cta" id="b_cta">'
              u'<div class="mesa"><div class="slot" id="slot_hook"><b>HOOK</b><span class="tx sub">vazio: clique em "usar" num bloco de hook</span></div><div class="slot" id="slot_body"><b>BODY</b><span class="tx sub">vazio</span></div><div class="slot" id="slot_cta"><b>CTA</b><span class="tx sub">vazio</span></div></div>'
              u'<div id="mesaAvisos"></div>'
              u'<div class="duas"><div class="campo"><label>Nome do criativo novo (opcional)</label><input type="text" name="nome" placeholder="ex.: hook dor + body prova"></div>'
              u'<div class="campo"><label>Configuração da produção completa</label><select name="preset"><option value="">herdar do criativo do hook (formato, legenda, voz)</option>%s</select></div></div>'
              u'<div class="row" style="gap:8px"><button class="btn q" name="acao" value="lab_corte" id="bCorte" title="emenda os trechos dos vídeos prontos">%s Corte rápido</button>'
              u'<button class="btn p" name="acao" value="lab_producao" title="narração nova, timeline nova">%s Produção completa</button><span id="mesaAviso" class="sub" style="margin:0;font-size:12.5px"></span></div></form>'
              % (ic("spark"), e(t["id"]), opc_presets, ic("refresh"), ic("play")))
    # ---- matriz ----
    chk_presets = u"".join(u'<label class="chk"><input type="checkbox" name="mx_preset" value="%s" data-txt="%s" onchange="previaMatriz()"> %s</label>' % (e(p["id"]), e(p["nome"]), e(p["nome"])) for p in ps) or u'<span class="sub">sem presets salvos: as combinações herdam a configuração do criativo do hook</span>'
    corpo += (u'<h2 style="margin-top:26px">%s Matriz de combinações</h2><p class="sub">Marque "matriz" nos blocos acima (quantos hooks, bodies e CTAs quiser) e os presets. A prévia lista quem vai com quem; desmarque as que não quer. Cada combinação vira um criativo com produção completa e a linhagem anotada. Teto de %d por vez.</p>'
              u'<form method="post" action="/acao" id="fMatriz"><input type="hidden" name="id" value="%s"><div class="campo"><label>Presets (configuração visual de cada combinação)</label>%s</div>'
              u'<div id="previa" class="previa"></div>'
              u'<div class="row" style="gap:10px"><button class="btn p" name="acao" value="lab_matriz" id="bMatriz" onclick="return confirm(\'Gerar \'+document.getElementById(\'nMatriz\').textContent+\' criativo(s)?\')">%s Gerar combinações</button><span class="sub" style="margin:0">= <b id="nMatriz">0</b> criativo(s)</span></div></form>'
              % (ic("build"), C.MAX_LOTE, e(t["id"]), chk_presets, ic("play")))
    # ---- misturas feitas ----
    if mixes:
        corpo += u'<h2 style="margin-top:26px">%s Misturas feitas</h2>' % ic("clock")
        cor = {"pronto": "var(--ok,var(--ok))", "pronta": "var(--ok,var(--ok))", "erro": "var(--bad)", "falhou": "var(--bad)", "cortando": "var(--warn)", "produzindo": "var(--warn)", "na fila": "var(--mu)"}
        for m in sorted(mixes, key=lambda x: x["pasta"], reverse=True):
            vid = (u'<a class="btn" target="_blank" href="/arq/%s/%s/final.mp4">%s ver</a>' % (e(rel), e(m["rel"]), ic("play"))) if m["final"] else u""
            corpo += (u'<div class="mix"><div class="grow"><b>%s</b><small>%s · %s%s</small>%s</div><span class="st" style="color:%s">%s</span>%s<a class="btn q" href="/criativos/%s#%s" style="padding:4px 9px;font-size:12px">na aba Criativos</a></div>'
                      % (e(m["nome"]), u"corte rápido" if m["mistura"] == "corte" else u"produção completa", e(m["linhagem"]), (u" · preset " + e(m["preset"])) if m.get("preset") else u"",
                         (u'<small style="color:var(--bad)">%s</small>' % e(m["erro"])) if m.get("erro") else u"", cor.get(m["estado"], "var(--mu)"), e(m["estado"]), vid, e(t["id"]), e(m["pasta"])))
        if any(m["estado"] in ("cortando", "produzindo", "na fila") for m in mixes):
            corpo += u'<script>setTimeout(function(){location.reload();},20000);</script>'
    corpo += u"</div>"
    corpo += u"""<script>
var mesa={};
function porNaMesa(b){mesa[b.tipo]=b;document.getElementById('b_'+b.tipo).value=b.id;var s=document.getElementById('slot_'+b.tipo);s.classList.add('cheio');
 s.innerHTML='<b>'+b.tipo.toUpperCase()+'</b><div class="tx">'+esc(b.texto)+'</div><small>'+esc(b.origem)+(b.voz?' · '+esc(b.voz):'')+'</small>';
 avisosMesa();window.scrollTo({top:document.getElementById('fMesa').getBoundingClientRect().top+window.scrollY-80,behavior:'smooth'});}
function avisosMesa(){var bs=Object.values(mesa),av=[];var vz=new Set(bs.map(function(b){return b.voz;}).filter(Boolean)),fm=new Set(bs.map(function(b){return b.formato;}).filter(Boolean)),lg=new Set(bs.map(function(b){return b.legenda;}).filter(Boolean));
 if(vz.size>1)av.push('vozes diferentes ('+[...vz].join(' / ')+'): no corte rápido a voz troca no meio; na produção completa fica uma só');
 if(fm.size>1)av.push('formatos diferentes ('+[...fm].join(' / ')+'): no corte rápido o visual muda na emenda');
 if(lg.size>1)av.push('modelos de legenda diferentes ('+[...lg].join(' / ')+') no corte rápido');
 var semVideo=bs.filter(function(b){return !b.video;});if(semVideo.length)av.push('bloco sem vídeo na mesa ('+semVideo.map(function(b){return b.tipo;}).join(', ')+'): só produção completa');
 document.getElementById('mesaAvisos').innerHTML=av.map(function(a){return '<div class="aviso">'+esc(a)+'</div>';}).join('');document.getElementById('bCorte').disabled=semVideo.length>0;}
function esc(s){return (s||'').replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
function etiquetar(bid,estado,nota){var f=new URLSearchParams();f.append('acao','lab_etiquetar');f.append('id',document.querySelector('#fMesa input[name="id"]').value);f.append('bloco',bid);if(estado!==null)f.append('estado',estado);if(nota!==null)f.append('nota',nota);
 fetch('/acao',{method:'POST',body:f}).then(function(){});}
function filtrar(q){q=(q||'').toLowerCase().trim();document.querySelectorAll('td.bl[data-busca]').forEach(function(td){td.classList.toggle('oculto',!!q&&td.dataset.busca.indexOf(q)<0);});}
function marcados(k){return [...document.querySelectorAll('input[name="'+k+'"]:checked')].map(function(i){return {v:i.value,t:i.dataset.txt||i.value,o:i.dataset.origem||''};});}
function previaMatriz(){var H=marcados('mx_hook'),B=marcados('mx_body'),Cc=marcados('mx_cta'),Pp=marcados('mx_preset');var out=[];
 (H.length?H:[null]).forEach(function(h){(B.length?B:[null]).forEach(function(b){(Cc.length?Cc:[null]).forEach(function(c){(Pp.length?Pp:[null]).forEach(function(p){if(h||b)out.push({h:h,b:b,c:c,p:p});});});});});
 var box=document.getElementById('previa');box.innerHTML=out.map(function(x,i){return '<label><input type="checkbox" class="pv" data-i="'+i+'" checked onchange="contar()"><span><b>hook:</b> '+esc(x.h?x.h.t:'(sem)')+'<br><b>body:</b> '+esc(x.b?x.b.t:'(sem)')+(x.c?'<br><b>cta:</b> '+esc(x.c.t):'')+(x.p?'<br><b>preset:</b> '+esc(x.p.t):'')+'</span></label>';}).join('');contar();}
function contar(){var n=document.querySelectorAll('#previa .pv:checked').length;var el=document.getElementById('nMatriz');el.textContent=n;var b=document.getElementById('bMatriz');b.disabled=n===0||n>%d;el.style.color=n>%d?'var(--bad)':'';
 document.querySelectorAll('#fMatriz input[name="mx_pular"]').forEach(function(i){i.remove();});document.querySelectorAll('#previa .pv').forEach(function(i){if(!i.checked){var h=document.createElement('input');h.type='hidden';h.name='mx_pular';h.value=i.dataset.i;document.getElementById('fMatriz').appendChild(h);}});}
document.getElementById('fMesa').addEventListener('submit',function(ev){if(!document.getElementById('b_hook').value&&!document.getElementById('b_body').value){ev.preventDefault();document.getElementById('mesaAviso').textContent='ponha pelo menos hook e body na mesa';}});
previaMatriz();
</script>""" % (C.MAX_LOTE, C.MAX_LOTE)
    return pagina(u"Laboratório: %s" % (en.get("titulo") or t["id"]), corpo, "construcoes", D.contadores(), sub=u"Lateralizações: misture hooks, bodies e CTAs dos criativos desta oferta.")
