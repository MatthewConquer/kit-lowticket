# -*- coding: utf-8 -*-
"""Tela de escolha de estilos, antes de a construção começar: entregável (vault) e mockups (arsenal), separados."""
import os
from painel import dados as D, estilos as E
from painel.ui import pagina, ic, e
from construcao import idiomas as I

AVISO_CONCORRENTE = (
    u"ATENÇÃO: você está escolhendo o ENTREGÁVEL DO CONCORRENTE como estilo desta oferta LATAM.\n\n"
    u"O agente vai abrir as páginas dele, destilar a receita (grade, cabeçalho, tipografia, paleta) e gravar um estilo novo no seu cofre. "
    u"O conteúdo é escrito do zero em espanhol, mas o material vai PARECER o dele.\n\n"
    u"Risco: a oferta LATAM é a mesma do concorrente em outro idioma. Copiar o visual dele aumenta a semelhança e a chance de reclamação de direito autoral.\n\n"
    u"O padrão do modo LATAM é escolher um estilo do cofre, diferente do dele.")

AVISO_MOCKUP = (
    u"ATENÇÃO: você está escolhendo COPIAR O %s DO CONCORRENTE numa oferta %s.\n\n"
    u"O agente ingere a peça dele no seu arsenal como família nova e usa ela como referência.\n\n"
    u"Risco: o mockup é a embalagem que aparece na página de vendas. Numa oferta que já é a dele em outro "
    u"idioma, copiar a embalagem deixa as duas páginas parecidas justamente no que o comprador vê primeiro.\n\n"
    u"O padrão é escolher uma família do arsenal que não venha dele.")

AVISO_DO_COFRE = (
    u"ATENÇÃO: o estilo \"%s\" do seu cofre foi destilado do entregável DESTE concorrente.\n\n"
    u"Escolher ele é a mesma decisão de copiar o entregável dele: o material vai PARECER o do concorrente, "
    u"numa oferta que já é a dele em outro idioma.\n\n"
    u"O padrão é escolher um estilo do cofre que venha de outra origem.")

CSS_EXTRA = r"""
<style>
.opts{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px;margin:10px 0 6px}
.opt{position:relative;background:var(--s1);border:1px solid var(--line);border-radius:var(--r);overflow:hidden;cursor:pointer;display:flex;flex-direction:column}
.opt input{position:absolute;opacity:0;pointer-events:none}.opt:has(input:checked){border-color:var(--br);box-shadow:0 0 0 2px rgba(139,69,255,.28)}
.opt .pv{display:grid;grid-template-columns:repeat(3,1fr);gap:2px;background:var(--bg);aspect-ratio:3/1.35}.opt .pv.um{grid-template-columns:1fr;aspect-ratio:4/3}
.opt .pv img{width:100%;height:100%;object-fit:cover;display:block}.opt .pv .vazio{grid-column:1/-1;display:flex;align-items:center;justify-content:center;color:var(--mu2)}
.opt .b{padding:10px 12px 12px;display:flex;flex-direction:column;gap:4px}.opt .t{font-weight:700;display:flex;align-items:center;gap:8px}
.opt .t .rec{font-size:11px;color:#fff;background:var(--br);padding:2px 8px;border-radius:999px;font-weight:800;white-space:nowrap;margin-left:auto}
.opt .t{flex-wrap:wrap}.opt .t .nome{flex:1;min-width:0}
.opt .pv{position:relative}.opt .ferr{position:absolute;right:6px;top:6px;display:flex;gap:6px;z-index:2}
.opt .ferr button{width:30px;height:30px;border-radius:8px;border:1px solid rgba(255,255,255,.15);background:rgba(9,10,18,.82);color:var(--tx);display:flex;align-items:center;justify-content:center;cursor:pointer;padding:0}
.opt .ferr button svg{width:15px;height:15px;stroke:currentColor}.opt .ferr button.del:hover{color:var(--bad)}.opt .ferr button:hover{background:rgba(9,10,18,.98)}
.lb{position:fixed;inset:0;background:rgba(4,4,9,.94);z-index:50;display:none;align-items:center;justify-content:center;flex-direction:column;gap:10px;padding:20px}.lb.on{display:flex}
.lb img{flex:0 1 auto;min-height:0;max-width:min(96vw,1400px);max-height:calc(100vh - 150px);object-fit:contain;border-radius:8px;background:#000;box-shadow:0 20px 60px rgba(0,0,0,.6)}
.lb .lbbar{flex:none;display:flex;gap:10px;align-items:center;justify-content:center;color:var(--mu);font-size:14px;padding:6px 12px;background:var(--s1);border:1px solid var(--line);border-radius:12px}
.lb .lbbar button{background:var(--s2);border:1px solid var(--line2);color:var(--tx);border-radius:8px;padding:9px 16px;cursor:pointer;font-family:inherit;font-weight:700;font-size:14px}
.lb .lbbar button:hover{background:var(--s3)}.lb .lbbar span{min-width:60px;text-align:center}
.lb .x{position:fixed;top:16px;right:18px;width:40px;height:40px;border-radius:10px;background:var(--s2);border:1px solid var(--line2);color:var(--tx);display:flex;align-items:center;justify-content:center;cursor:pointer;z-index:51}.lb .x svg{width:18px;height:18px;stroke:currentColor}
@media (max-width:820px){.lb{padding-bottom:84px}.lb img{max-height:calc(100vh - 220px)}}
.opt .m{color:var(--mu);font-size:12.5px;line-height:1.45}.opt:has(input:checked) .t:before{content:"";width:9px;height:9px;border-radius:50%;background:var(--br);display:inline-block}
.sec{margin:22px 0 4px;display:flex;align-items:baseline;gap:10px}.sec h2{margin:0}.sec span{color:var(--mu);font-size:13px}
.fixo{position:sticky;bottom:0;background:linear-gradient(transparent,var(--bg) 30%);padding:18px 0 8px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
@media (max-width:820px){.fixo{bottom:64px}}
</style>
<div class="lb" id="lb"><button type="button" class="x" onclick="lbClose()" title="fechar"><svg class="ic" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg></button><img id="lbimg" alt=""><div class="lbbar"><button type="button" onclick="lbNav(-1)">Anterior</button><span id="lbn"></span><button type="button" onclick="lbNav(1)">Próxima</button></div></div>
<script>
var lbList=[],lbI=0;
function lbOpen(ev,list){ev.preventDefault();ev.stopPropagation();lbList=list;lbI=0;lbShow();}
function lbShow(){document.getElementById('lbimg').src=lbList[lbI];document.getElementById('lbn').textContent=(lbI+1)+' / '+lbList.length;document.getElementById('lb').classList.add('on');}
function lbNav(d){if(!lbList.length)return;lbI=(lbI+d+lbList.length)%lbList.length;lbShow();}
function lbClose(){document.getElementById('lb').classList.remove('on');}
document.addEventListener('keydown',function(e){if(!document.getElementById('lb').classList.contains('on'))return;if(e.key==='Escape')lbClose();if(e.key==='ArrowRight')lbNav(1);if(e.key==='ArrowLeft')lbNav(-1);});
document.addEventListener('click',function(e){if(e.target&&e.target.id==='lb')lbClose();});
function excluir(ev,tipo,chave,rotulo){ev.preventDefault();ev.stopPropagation();
 var frase=prompt('Excluir "'+rotulo+'" do acervo? Isso apaga a pasta e publica no repositório.\n\nDigite EXCLUIR para confirmar:');
 if(frase!=='EXCLUIR'){return;}
 var f=document.createElement('form');f.method='post';f.action='/acao';
 [['acao','excluir_estilo'],['tipo',tipo],['chave',chave],['volta',location.pathname]].forEach(function(p){var i=document.createElement('input');i.type='hidden';i.name=p[0];i.value=p[1];f.appendChild(i);});
 document.body.appendChild(f);f.submit();}
var ultimoRadio={};
function memoRadios(){var rs=document.querySelectorAll('input[type="radio"]');for(var i=0;i<rs.length;i++){if(rs[i].checked)ultimoRadio[rs[i].name]=rs[i].value;}}
document.addEventListener('DOMContentLoaded',memoRadios);
function radioConfirmado(el){var hid=document.getElementById('confirma_'+el.name);
 if(!el.dataset.confirmar){if(hid)hid.value='';ultimoRadio[el.name]=el.value;return true;}
 var f=prompt(el.dataset.confirmar+'\n\nDigite CONFIRMAR para usar assim mesmo:');
 if(f===null||f.trim().toUpperCase()!=='CONFIRMAR'){
  var v=ultimoRadio[el.name],a=v?document.querySelector('input[name="'+el.name+'"][value="'+v+'"]'):null;
  if(a){a.checked=true;}else{el.checked=false;}
  if(hid)hid.value='';return false;}
 if(hid)hid.value='CONFIRMAR';ultimoRadio[el.name]=el.value;return true;}
function famDe(nome){var r=document.querySelector('input[name="'+nome+'"]:checked');return r?(r.dataset.familia||r.value):'';}
function checarFamilias(){var p=famDe('mockup_principal'),b=famDe('mockup_bonus');var el=document.getElementById('avisofam');if(!el)return;
 if(p&&b&&p!=='concorrente'&&b!=='concorrente'&&p!==b){el.style.display='';el.textContent='Principal (família '+p+') e bônus (família '+b+') vêm de famílias diferentes: o conjunto fica com cara de colagem. Se for de propósito, tudo bem; senão escolha bônus da família '+p+'.';}
 else{el.style.display='none';}}
document.addEventListener('change',function(ev){if(!ev.target||ev.target.type!=='radio')return;
 if(!radioConfirmado(ev.target)){checarFamilias();return;}
 if(ev.target.name==='mockup_principal'&&ev.target.dataset.familia){var b=document.querySelector('input[name="mockup_bonus"][data-familia="'+ev.target.dataset.familia+'"]');if(b)b.checked=true;}
 checarFamilias();});
document.addEventListener('DOMContentLoaded',checarFamilias);
function mover(ev,tipo,chave,rotulo){ev.preventDefault();ev.stopPropagation();
 var outros={principal:'bonus ou completo',bonus:'principal ou completo',completo:'principal ou bonus'}[tipo];
 var d=prompt('Mover "'+rotulo+'" (hoje em '+tipo+') para onde?\n\nDigite: '+outros);
 if(!d)return;d=d.trim().toLowerCase().replace('ô','o').replace('ú','u');
 if(['principal','bonus','completo'].indexOf(d)<0||d===tipo){alert('Destino inválido: '+d);return;}
 var sub=d==='completo'?prompt('Quantos bônus esse arranjo mostra? (vai para 03-completo/NN-bonus)','6'):prompt('Família (pasta) de destino em '+d+':',chave.indexOf('/')<0?'':chave);
 if(sub===null)return;
 var f=document.createElement('form');f.method='post';f.action='/acao';
 [['acao','mover_mockup'],['tipo',tipo],['chave',chave],['destino',d],['sub',sub],['volta',location.pathname]].forEach(function(p){var i=document.createElement('input');i.type='hidden';i.name=p[0];i.value=p[1];f.appendChild(i);});
 document.body.appendChild(f);f.submit();}
</script>"""


def _opt(nome, valor, titulo, sub, imgs, rec=False, marcado=False, um=False, excluir=None, rec_oferta=None, evitar=None, mover=None, familia=None, confirmar=None):
    import json as _j
    if rec_oferta: sub = u"Recomendado para esta oferta: %s | %s" % (rec_oferta, sub)
    if evitar: sub = u"Não encaixa: %s | %s" % (evitar, sub)
    pv = (u"".join(u'<img loading="lazy" src="%s" alt="">' % e(i) for i in imgs[:3]) if imgs else u'<div class="vazio">%s</div>' % ic("img"))
    ferr = u""
    if imgs: ferr += u"<button type=\"button\" title=\"ampliar\" onclick='lbOpen(event,%s)'>%s</button>" % (e(_j.dumps(imgs)), ic("expand"))
    if mover: ferr += u"<button type=\"button\" title=\"mover para outra categoria\" onclick='mover(event,%s,%s,%s)'>%s</button>" % (e(_j.dumps(mover[0])), e(_j.dumps(mover[1])), e(_j.dumps(titulo)), ic("move"))
    if excluir: ferr += u"<button type=\"button\" class=\"del\" title=\"excluir do acervo\" onclick='excluir(event,%s,%s,%s)'>%s</button>" % (e(_j.dumps(excluir[0])), e(_j.dumps(excluir[1])), e(_j.dumps(titulo)), ic("trash"))
    selo = (u'<span class="rec">recomendado</span>' if rec else
            (u'<span class="rec">para esta oferta</span>' if rec_oferta else
             (u'<span class="rec" style="background:var(--s3);color:var(--mu)">evitar</span>' if evitar else
              (u'<span class="rec" style="background:var(--bad);color:#fff">pede confirmação</span>' if confirmar else u""))))
    return (u'<label class="opt"><input type="radio" name="%s" value="%s"%s%s%s><div class="pv%s"><div class="ferr">%s</div>%s</div><div class="b"><div class="t"><span class="nome">%s</span>%s</div><div class="m">%s</div></div></label>'
            % (nome, e(valor), " checked" if marcado else "", (u' data-familia="%s"' % e(familia)) if familia else "",
               (u' data-confirmar="%s"' % e(confirmar)) if confirmar else "", " um" if um else "", ferr, pv, e(titulo), selo, e(sub)))


def tela(t, aviso=""):
    """`t` e um ticket ou uma LISTA deles (o lote). Com um so, a tela sai exatamente como sempre saiu.

    Os quatro estilos sao um bloco compartilhado; o ticket e o texto sao um bloco por oferta, porque
    cada idioma ja chega com a moeda e os precos dele (a oferta francesa e EUR, nao USD).
    """
    ts = [t] if isinstance(t, dict) else [x for i, x in enumerate(t) if x["id"] not in [y["id"] for y in t[:i]]]
    lote = len(ts) > 1
    t = ts[0]
    pasta = D.pasta_oferta(t); en = t["entrada"]
    conc = D.imagens(os.path.join(pasta, "00-origem", "imagens")) or D.imagens(os.path.join(en.get("concepcao_dir", ""), "imagens"))
    conc_urls = [u"/arq/" + D.rel(p) for p in conc]
    # heurística só para o preview: páginas do entregável do concorrente costumam ser as imagens de "materiais"/carrossel; mockups têm "mockup"/"bonus" no nome
    pags = [u for u in conc_urls if any(k in u.lower() for k in ("materia", "carross", "amostra", "pagina", "page"))] or conc_urls[1:4]
    mocks = [u for u in conc_urls if "mockup" in u.lower() or "hero" in u.lower()] or conc_urls[:1]
    bons = [u for u in conc_urls if "bonus" in u.lower() or "bônus" in u.lower()] or conc_urls[4:7]
    v = E.estilos_vault(); a = E.arsenal()
    esc = t["entrada"].get("estilos") or {}
    fora_do_pt = [x for x in ts if I.de_entrada(x["entrada"]) != "pt"]
    cod = I.de_entrada(t["entrada"]); tag = I.dados(cod)["tag"]
    # a etiqueta aparece nos pop-ups e no aviso do topo. Num lote misto ela tem de nomear a oferta
    # que causou a restricao, nao a primeira da URL: "numa oferta BRASIL" se contradizia sozinho
    if fora_do_pt: tag = I.dados(I.de_entrada(fora_do_pt[0]["entrada"]))["tag"]
    # no lote vale o menu mais restrito: se QUALQUER oferta nao for em portugues, a regra vale para
    # todas. Nao da para ter os dois menus na mesma tela, e apertar a mais nunca afrouxa uma trava
    latam = bool(fora_do_pt)   # oferta em outro idioma: nada do concorrente, fora o entregavel confirmado
    # recomendação do cofre (garimpo ou botão): ordena os recomendados primeiro e marca motivo
    arq_rec = "estilos_recomendados-latam.json" if latam else "estilos_recomendados.json"
    rec = D.ler_json(os.path.join(pasta, arq_rec)) or D.ler_json(os.path.join(en.get("concepcao_dir", ""), arq_rec)) or {}
    if latam and not rec:
        # ainda não tem a recomendação LATAM: usa a geral só para o completo (por quantidade de bônus); o entregável espera o botão
        geral = D.ler_json(os.path.join(en.get("concepcao_dir", ""), "estilos_recomendados.json")) or {}
        rec = {"completo": geral.get("completo", []), "bonus": geral.get("bonus")} if geral else {}
    rec_map = {x["estilo"]: x.get("motivo", "") for x in rec.get("entregavel", [])}
    evitar_map = {x["estilo"]: x.get("motivo", "") for x in rec.get("evitar", [])}
    ordem = {x["estilo"]: i for i, x in enumerate(rec.get("entregavel", []))}
    v.sort(key=lambda x: ordem.get(u"%s/%s" % (x["cofre"], x["nome"]), 99 if u"%s/%s" % (x["cofre"], x["nome"]) in evitar_map else 50))
    completos_rec = set(rec.get("completo") or [])
    andamento = os.path.exists(os.path.join(pasta, "_recomendando")) or os.path.exists(os.path.join(en.get("concepcao_dir", "") or pasta, "_recomendando"))
    do_conc = set()
    if latam:
        # regra 2: o estilo destilado deste concorrente não é o padrão. Ele aparece, mas atrás do pop-up de
        # confirmação, como a opção "Copiar do concorrente": a decisão é a mesma, por outro caminho.
        chave = E.chave_do_concorrente(t)
        do_conc = set(u"%s/%s" % (x["cofre"], x["nome"]) for x in v
                      if E.estilo_do_concorrente(u"%s/%s" % (x["cofre"], x["nome"]), chave))
        limpos = [x for x in v if u"%s/%s" % (x["cofre"], x["nome"]) not in do_conc]
        padrao_v = (rec["entregavel"][0]["estilo"] if rec.get("entregavel") and any(u"%s/%s" % (x["cofre"], x["nome"]) == rec["entregavel"][0]["estilo"] for x in limpos) else ((u"%s/%s" % (limpos[0]["cofre"], limpos[0]["nome"])) if limpos else ""))
        esc = dict(esc); esc.setdefault("entregavel", padrao_v)
        esc.setdefault("mockup_principal", a["principal"][0]["chave"] if a["principal"] else "")
        fam_p = next((x["familia"] for x in a["principal"] if x["chave"] == esc.get("mockup_principal")), "")
        esc.setdefault("mockup_bonus", next((f["familia"] for f in a["bonus"] if f["familia"] == fam_p), a["bonus"][0]["familia"] if a["bonus"] else ""))
        esc.setdefault("mockup_completo", next((x["chave"] for x in a["completo"] if x["chave"] in completos_rec), a["completo"][0]["chave"] if a["completo"] else ""))
    # 1. entregável
    if latam:
        s1 = _opt("estilo_entregavel", "concorrente", u"Copiar do concorrente", u"Fora do padrão do LATAM: o agente destila o estilo das páginas dele e grava um estilo novo no seu cofre.",
                  pags, marcado=esc.get("entregavel") == "concorrente", confirmar=AVISO_CONCORRENTE)
    else:
        s1 = _opt("estilo_entregavel", "concorrente", u"Copiar do concorrente", u"O agente destila o estilo das páginas dele e cria um estilo novo no seu cofre.", pags, rec=True, marcado=esc.get("entregavel", "concorrente") == "concorrente")
    for x in v:
        chave = u"%s/%s" % (x["cofre"], x["nome"])
        sub = u"%s · %s · %s" % (x["tipo"], x["formato"], x["publico"])
        if chave in do_conc: sub = u"Destilado do entregável DESTE concorrente. " + sub
        s1 += _opt("estilo_entregavel", chave, x["nome"], sub, [u"/vault/" + E.rel_vault(p) for p in x["refs"]],
                   marcado=esc.get("entregavel") == chave, excluir=("vault", chave), rec_oferta=rec_map.get(chave) if chave not in do_conc else None,
                   evitar=evitar_map.get(chave), confirmar=AVISO_DO_COFRE % x["nome"] if chave in do_conc else None)
    # 2. mockup principal. Em outro idioma a opção do concorrente existe, mas atrás do pop-up e nunca como
    # padrão: quem não escolheu nada fica com o arsenal, não com ele.
    s2 = _opt("mockup_principal", "concorrente", u"Copiar do concorrente", u"O agente ingere o mockup principal dele no arsenal como família nova.", mocks,
              rec=not latam, marcado=esc.get("mockup_principal", "" if latam else "concorrente") == "concorrente", um=True,
              confirmar=(AVISO_MOCKUP % (u"MOCKUP PRINCIPAL", tag)) if latam else None)
    for x in a["principal"]:
        s2 += _opt("mockup_principal", x["chave"], x["chave"], u"família %s · %s" % (x["familia"], x["desc"]), [u"/arq/" + D.rel(x["arquivo"])], marcado=esc.get("mockup_principal") == x["chave"], um=True, excluir=("principal", x["chave"]), mover=("principal", x["chave"]), familia=x["familia"])
    # 3. mockups dos bônus (família)
    s3 = _opt("mockup_bonus", "concorrente", u"Copiar do concorrente", u"O agente ingere as capas de bônus dele e escolhe o formato de cada bônus por afinidade.", bons,
              rec=not latam, marcado=esc.get("mockup_bonus", "" if latam else "concorrente") == "concorrente",
              confirmar=(AVISO_MOCKUP % (u"MOCKUP DOS BÔNUS", tag)) if latam else None)
    for fam in a["bonus"]:
        s3 += _opt("mockup_bonus", fam["familia"], u"família %s" % fam["familia"], u"%d formatos: %s" % (len(fam["itens"]), u", ".join(i["chave"] for i in fam["itens"])), [u"/arq/" + D.rel(i["arquivo"]) for i in fam["itens"]], marcado=esc.get("mockup_bonus") == fam["familia"], excluir=("bonus", fam["familia"]), mover=("bonus", fam["familia"]), familia=fam["familia"])
    # 4. completo (por quantidade de bônus)
    s4 = _opt("mockup_completo", "concorrente", u"Copiar do concorrente", u"O agente ingere o arranjo do completo dele (com a quantidade de bônus que ele tem).", mocks[-1:] or conc_urls[:1],
              rec=not latam, marcado=esc.get("mockup_completo", "" if latam else "concorrente") == "concorrente", um=True,
              confirmar=(AVISO_MOCKUP % (u"ARRANJO DO COMPLETO", tag)) if latam else None)
    for x in a["completo"]:
        s4 += _opt("mockup_completo", x["chave"], u"%s (%d bônus)" % (x["chave"], x["n"]), x["desc"] or x["arranjo"], [u"/arq/" + D.rel(x["arquivo"])], marcado=esc.get("mockup_completo") == x["chave"], um=True, excluir=("completo", x["chave"]), mover=("completo", x["chave"]), rec_oferta=(u"arranjo com %d bônus, a quantidade desta oferta" % x["n"]) if x["chave"] in completos_rec else None)
    barra = (u'<p class="row"><a href="/concepcao/%s">%s concepção</a><span class="right row" style="gap:8px">%s<form class="inl" method="post" action="/acao"><input type="hidden" name="id" value="%s"><button class="btn q" name="acao" value="atualizar_acervos">%s Atualizar acervos agora</button></form>'
             u'<form class="inl" method="post" action="/acao"><input type="hidden" name="id" value="%s"><button class="btn q" name="acao" value="recomendar">%s %s</button></form></span></p>'
             % (e(en.get("concepcao_id", "")), ic("back"), (u'<span class="tag">%s</span>' % e(aviso)) if aviso else u"", e(t["id"]), ic("refresh"), e(t["id"]), ic("spark"),
                u"Recomendando... recarregue em 1 min" if andamento else (u"Recomendar de novo" if rec.get("entregavel") else (u"Recomendar estilos sem o do concorrente" if latam else u"Recomendar estilos para esta oferta"))))
    if lote:
        # os botoes da barra postam o lote inteiro: clicar em Recomendar nao pode desfazer o lote
        barra = barra.replace(u'name="id" value="%s"' % e(t["id"]),
                              u'name="id" value="%s"' % e(u",".join(x["id"] for x in ts)))
    if rec.get("quando"):
        barra += u'<p class="sub">Recomendação do cofre em %s: %s.</p>' % (e(rec["quando"]), e(u", ".join(x["estilo"] for x in rec.get("entregavel", [])) or u"nenhum estilo encaixou"))
    # sem moeda ou preço no ticket, os do idioma dele (a oferta francesa é EUR, não USD)
    def _bloco_oferta(x, sufixo=u""):
        """O 0. Oferta e o 0. Ticket de UMA oferta. Sem sufixo, sai igual ao de sempre."""
        en = x["entrada"]; cod = I.de_entrada(en)
        di = I.dados(cod); moeda = en.get("moeda") or di["moeda"]
        pb = en.get("preco_basico_num") or di["preco_basico"]; pc = en.get("preco_completo_num") or di["preco_completo"]
        m = en.get("modelagem") or {}
        inp = u'style="width:100%%;background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:8px 10px;border-radius:var(--r2);font-family:inherit;font-size:14px"'
        dados = (u'<div class="sec"><h2>0. Oferta</h2><span>o que o agente recebe antes de começar; tudo editável até o primeiro passo rodar</span></div>'
                 u'<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px 14px;margin:8px 0 4px">'
                 u'<label class="sub" style="margin:0;display:block">Título<input type="text" name="titulo" value="%s" %s></label>'
                 u'<label class="sub" style="margin:0;display:block">Persona<input type="text" name="persona" value="%s" %s></label>'
                 u'<label class="sub" style="margin:0;display:block;grid-column:1/-1">Headline (da modelagem aprovada)<input type="text" name="headline" value="%s" %s></label>'
                 u'<label class="sub" style="margin:0;display:block;grid-column:1/-1">Instruções para o agente (opcional)<textarea name="instrucoes" rows="3" placeholder="Ex.: os bônus todos em formato de checklist; não usar a palavra estagiário; o principal em 120 páginas." %s>%s</textarea></label></div>'
                 % (e(en.get("titulo", "")), inp, e(m.get("nome", "")), inp, e(m.get("headline", "")), inp, inp.replace("width:100%%", "width:100%%;min-height:70px"), e(en.get("instrucoes", ""))))
        ticket = dados + (u'<div class="sec"><h2>0. Ticket</h2><span>preços que o agente vai usar na tabela, nos bumps, na copy e na página</span></div>'
                  u'<div class="row" style="gap:10px;flex-wrap:wrap;margin:8px 0 4px"><label class="sub" style="margin:0">Moeda <select name="moeda" style="background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:8px 10px;border-radius:var(--r2);font-family:inherit">'
                  u'%s</select></label>'
                  u'<label class="sub" style="margin:0">Plano básico <input type="text" name="preco_basico" value="%s" style="width:110px;background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:8px 10px;border-radius:var(--r2);font-family:inherit"></label>'
                  u'<label class="sub" style="margin:0">Plano completo <input type="text" name="preco_completo" value="%s" style="width:110px;background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:8px 10px;border-radius:var(--r2);font-family:inherit"></label></div>'
                  % (D.opcoes_moeda(moeda), e(pb), e(pc)))
        bloco = ticket
        for k in ("titulo", "persona", "headline", "instrucoes", "moeda", "preco_basico", "preco_completo"):
            if sufixo: bloco = bloco.replace(u'name="%s"' % k, u'name="%s%s"' % (k, sufixo))
        return bloco

    cabecalho = u""
    if lote:
        cabecalho = (u'<div class="dec" style="margin-bottom:10px">%s Escolha de estilos de %d ofertas de uma vez. '
                     u'Os quatro estilos valem para todas; o ticket e o texto sao de cada uma.<br>%s</div>'
                     % (ic("spark"), len(ts),
                        u"<br>".join(u"<b>%s</b> (%s) &middot; %s" % (e(x["entrada"].get("titulo") or x["id"]),
                                                                      e(I.dados(I.de_entrada(x["entrada"]))["tag"]),
                                                                      e(x["id"])) for x in ts)))
        if fora_do_pt:
            cabecalho += (u'<div class="dec" style="margin-bottom:10px">%s O menu abaixo segue a regra de fora do '
                          u'português para TODAS as ofertas do lote, porque %s não %s em português. Isso só aperta: '
                          u'nenhuma oferta fica com menos trava do que teria sozinha.</div>'
                          % (ic("spark"), u", ".join(e(x["id"]) for x in fora_do_pt),
                             u"é" if len(fora_do_pt) == 1 else u"são"))
    ticket = cabecalho + u"".join(_bloco_oferta(x, u"" if not lote else u"__" + x["id"]) for x in ts)
    corpo = (CSS_EXTRA + barra
             + u'<form method="post" action="/acao"><input type="hidden" name="id" value="%s">' % e(u",".join(x["id"] for x in ts))
             + u'<input type="hidden" id="confirma_estilo_entregavel" name="confirma_estilo_entregavel" value="%s">' % (u"CONFIRMAR" if (not lote and (en.get("entregavel_concorrente") or {}).get("confirmado")) else u"")
             # um campo por escolha de mockup: o JS preenche o que o operador confirmar no pop-up, e o que
             # já veio confirmado numa visita anterior volta preenchido para a tela não pedir de novo
             + u"".join(u'<input type="hidden" id="confirma_%s" name="confirma_%s" value="%s">'
                        % (k, k, u"CONFIRMAR" if (not lote and k in ((en.get("mockups_concorrente") or {}).get("quais") or [])) else u"")
                        for k in ("mockup_principal", "mockup_bonus", "mockup_completo"))
             + ticket
             + u'<div class="sec"><h2>1. Estilo do entregável</h2><span>%d no seu cofre</span></div><div class="opts">%s</div>' % (len(v), s1)
             + u'<div class="sec"><h2>2. Mockup principal</h2><span>%d no arsenal</span></div><div class="opts">%s</div>' % (len(a["principal"]), s2)
             + u'<div class="sec"><h2>3. Mockups dos bônus</h2><span>%d famílias</span></div><div class="dec" id="avisofam" style="display:none;margin:6px 0 10px"></div><div class="opts">%s</div>' % (len(a["bonus"]), s3)
             + u'<div class="sec"><h2>4. Mockup do completo</h2><span>%d arranjos, por quantidade de bônus</span></div><div class="opts">%s</div>' % (len(a["completo"]), s4)
             + u'<div class="fixo"><button class="btn p" name="acao" value="escolher_estilos">' + ic("play") + ((u' Começar as %d construções' % len(ts) if lote else u' Começar construção') if t.get("estado") == "aguardando_estilo" else u' Salvar (a construção continua na fila)') + u'</button><span class="sub" style="margin:0">A oferta terá 6 bônus; se o arranjo escolhido for de outra quantidade, o agente avisa e usa o mais próximo.</span></div></form>')
    if latam:
        corpo = (u'<div class="dec" style="margin-bottom:10px">%s Oferta %s: o padrão é não copiar nada do concorrente. Os mockups saem sempre do arsenal; o estilo do entregável sai do cofre, a não ser que você confirme o dele no pop-up. A copy sai traduzida com headline e subheadline fiéis e o resto reescrito.</div>' % (ic("spark"), e(tag))) + corpo
    return pagina(u"Estilos: %s" % (en.get("titulo") or t["id"]), corpo, "construcoes", D.contadores(), sub=((u"Oferta %s: mockups do arsenal; o entregável sai do cofre, a não ser que você confirme o do concorrente." % tag) if latam else u"Escolha como o entregável e os mockups vão ser feitos. O recomendado copia o concorrente."))
