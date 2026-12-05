# -*- coding: utf-8 -*-
u"""A tela do editor de criativos: /edicao/<id>. So desenho; a regra mora no painel/editor.py.

A disposicao e a do CapCut: biblioteca a esquerda, previa 9:16 no meio, propriedades a direita e a
linha do tempo ocupando a largura inteira embaixo. A previa compoe NO NAVEGADOR (o proxy do bloco
corrente num <canvas>, a legenda por cima, o audio da narracao como relogio): o hardware e o do
operador e o servidor nao entra na conta.

A linha do tempo e a vis-timeline (Apache-2.0/MIT), servida de painel/estatico/ e nao de CDN: a
VPS pode nao ter saida e o operador pode estar sem internet boa.
"""
from __future__ import unicode_literals

import json
import mimetypes
import os

from painel import editor as ED
from painel import editor_corte as CT
from painel import editor_legenda as LG
from painel import editor_movimento as MV
from painel import editor_ops as OP
from painel import editor_salvar as ES
from painel import tela_editor_blocos as B
from painel.ui import pagina, ic, e

ESTATICO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "estatico")
# so estes: a rota /estatico/ nao e um servidor de arquivos, e a lista do que a tela usa
PERMITIDOS = ("vis-timeline.min.js", "vis-timeline.min.css", "editor.js", "editor_mais.js")

CSS = r"""<style>
/* O editor ocupa a altura da janela e rola por dentro. Sem isto a linha do tempo cai abaixo da
   dobra: a lista de takes e a previa crescem com o conteudo e empurram a trilha para fora da tela,
   que e justamente a parte que o operador olha o tempo todo. */
.ed{display:flex;flex-direction:column;gap:10px;margin-top:10px;height:calc(100vh - 215px);min-height:600px}
@media (max-width:1100px){.ed{height:auto}}
.ed-avisos{display:flex;flex-direction:column;gap:6px}
.ed-aviso{display:flex;gap:9px;align-items:flex-start;border:1px solid var(--line2);background:var(--s2);border-radius:var(--r2);padding:9px 12px;font-size:13px;color:var(--mu)}
.ed-aviso b{color:var(--tx)}
.ed-aviso.leitura{border-color:var(--warn);background:rgba(241,187,100,.1)}
.ed-aviso.proxy{border-color:var(--info);background:rgba(79,168,240,.08)}
.ed-aviso.mau{border-color:var(--erro);background:rgba(255,122,107,.1)}
.ed-maus{margin:6px 0 0;padding-left:18px;font-size:12.5px;line-height:1.45;max-height:88px;overflow:auto}
.ed-maus b{font-family:var(--mono);font-size:11.5px;color:var(--erro)}
.ed-topo{display:grid;grid-template-columns:248px minmax(0,1fr) 300px;gap:10px;min-height:0;flex:1 1 auto}
@media (max-width:1100px){.ed-topo{grid-template-columns:1fr}}
.ed-col,.ed-mid{background:var(--s1);border:1px solid var(--line);border-radius:var(--r);min-height:0;display:flex;flex-direction:column}
.ed-cab{display:flex;align-items:center;gap:8px;padding:9px 12px;border-bottom:1px solid var(--line);font-size:12px;color:var(--mu2);text-transform:uppercase;letter-spacing:.06em}
.ed-cab b{color:var(--tx);font-size:12.5px;letter-spacing:0;text-transform:none}
.ed-abas{display:flex;gap:4px;padding:8px 8px 0}
.ed-abas button{flex:1;background:var(--s2);border:1px solid var(--line);color:var(--mu);font-family:inherit;font-size:12px;padding:5px 2px;border-radius:var(--r2);cursor:pointer}
.ed-abas button.on{background:var(--selected);border-color:var(--selected-br);color:var(--tx)}
.ed-lista{overflow:auto;padding:8px;display:flex;flex-direction:column;gap:6px;flex:1 1 auto;min-height:0}
.ed-take{border:1px solid var(--line);background:var(--s2);border-radius:var(--r2);padding:8px 9px;font-size:12px;color:var(--mu)}
.ed-take .mostra{color:var(--tx);font-size:13px;line-height:1.4;margin-bottom:5px}
.ed-take .mostra.vazia{color:var(--mu2);font-style:italic;font-size:12px}
.ed-take .nm{color:var(--mu);font-family:var(--mono);font-size:11.5px;word-break:break-all}
.ed-take .dim{color:var(--mu2);font-size:11px;margin-top:2px}
.ed-take .lt{margin-top:5px;line-height:1.35;max-height:72px;overflow:auto}
.ed-take .vazia{color:var(--mu2);font-style:italic}
.ed-take.ed-descartado{border-color:var(--erro);background:rgba(255,122,107,.08)}
.ed-mau{display:flex;gap:6px;margin-top:6px;color:var(--erro);font-size:11.5px;line-height:1.35}
.ed-mau b{color:var(--erro)}
.ed-palco{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;padding:12px;min-height:0}
#edTela{width:auto;height:100%;max-height:100%;min-height:0;aspect-ratio:9/16;background:#000;border-radius:10px;display:block;box-shadow:0 10px 30px rgba(0,0,0,.45)}
.ed-ctl{display:flex;align-items:center;gap:10px;width:100%;max-width:420px}
.ed-ctl button{background:var(--accent);border:0;color:#fff;width:34px;height:34px;border-radius:50%;cursor:pointer;font-size:14px;font-family:inherit}
.ed-ctl input[type=range]{flex:1;accent-color:var(--accent)}
.ed-ctl .rel{font-family:var(--mono);font-size:12px;color:var(--mu)}
.ed-props{overflow:auto;padding:10px 12px;font-size:13px;color:var(--mu);display:flex;flex-direction:column;gap:9px}
.ed-props .vazio{color:var(--mu2);font-style:italic}
.ed-props dl{margin:0;display:grid;grid-template-columns:auto 1fr;gap:3px 10px;font-size:12.5px}
.ed-props dt{color:var(--mu2)}.ed-props dd{margin:0;color:var(--tx);word-break:break-all}
.ed-props .mostra{color:var(--tx);font-size:13.5px;line-height:1.45}
.ed-props .mostra.vazia{color:var(--mu2);font-style:italic;font-size:12px}
.ed-props .lt{font-size:12.5px;line-height:1.4;color:var(--mu);max-height:120px;overflow:auto}
.ed-props .lt.vazia{color:var(--mu2);font-style:italic}
.ed-props .travado{border-left:2px solid var(--warn);padding-left:8px;color:var(--mu2);font-size:12px;line-height:1.4}
.ed-props input[type=number]{background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:6px 8px;border-radius:var(--r2);font-family:inherit;width:100%}
.ed-baixo{background:var(--s1);border:1px solid var(--line);border-radius:var(--r);padding:10px;display:flex;flex-direction:column;gap:8px;flex:0 0 auto}
.ed-chips{display:flex;flex-wrap:wrap;gap:6px}
.ed-trilha{display:flex;align-items:center;gap:6px;background:var(--s2);border:1px solid var(--line);border-radius:var(--r-pilula);padding:3px 10px;font-size:11.5px;color:var(--mu)}
.ed-trilha b{color:var(--tx);font-family:var(--mono);font-size:11px}
.ed-trilha.travada{border-color:var(--warn);color:var(--warn)}
#edTl{border:1px solid var(--line);border-radius:var(--r2);background:var(--s2)}
/* display:flex ganha do atributo [hidden], entao sem esta regra a linha de recusa aparece com a
   pagina aberta (bronca antes de o operador tentar nada) e as abas fechadas da biblioteca ficam
   todas empilhadas na tela */
.ed-recusa[hidden],.ed-lista[hidden]{display:none}
.ed-recusa{display:flex;gap:8px;align-items:flex-start;margin:0;border:1px solid var(--erro);background:rgba(255,122,107,.1);color:var(--tx);border-radius:var(--r2);padding:8px 11px;font-size:12.5px;line-height:1.4}
/* a vis-timeline vem com o tema claro dela: aqui ela entra no painel */
#edTl .vis-timeline{border:0;font-family:var(--sans);color:var(--tx)}
#edTl .vis-panel,#edTl .vis-time-axis{border-color:var(--line)!important}
#edTl .vis-labelset .vis-label{border-color:var(--line);color:var(--mu);font-size:11.5px;padding-left:8px}
#edTl .vis-time-axis .vis-text{color:var(--mu2);font-family:var(--mono);font-size:10.5px}
#edTl .vis-time-axis .vis-grid.vis-minor{border-color:var(--line)}
#edTl .vis-item{border-radius:5px;border-color:var(--line2);background:var(--s3);color:var(--tx);font-size:11px}
#edTl .vis-item.vis-selected{border-color:var(--accent-l);background:var(--selected);box-shadow:0 0 0 2px var(--accent-soft)}
#edTl .vis-item.ed-descartado{border-color:var(--erro);background:rgba(255,122,107,.18)}
#edTl .vis-item.ed-espinha{background:linear-gradient(180deg,rgba(139,69,255,.22),rgba(139,69,255,.08));border-color:var(--selected-br);cursor:not-allowed}
#edTl .vis-item.ed-legenda{background:var(--s2);border-color:var(--line)}
#edTl .vis-item.ed-sobre{background:transparent;border-style:dashed}
#edTl .vis-item .vis-item-content{padding:2px 5px;width:100%}
#edTl .ed-chip{display:flex;align-items:center;gap:5px;overflow:hidden;white-space:nowrap}
#edTl .ed-chip img{width:16px;height:28px;object-fit:cover;border-radius:2px;background:#000;flex:0 0 16px}
#edTl .ed-chip .cid{font-family:var(--mono);font-size:10px;color:var(--accent-l)}
#edTl .ed-chip .mau{color:var(--erro);font-weight:700}
#edTl .ed-espinha .ed-chip,#edTl .vis-item.ed-espinha .vis-item-content>div{position:relative}
#edTl .ed-onda{display:block;width:100%;height:26px}
#edTl .ed-espinha .rot{position:absolute;left:7px;top:4px;font-size:10px;color:var(--mu2);pointer-events:none;text-shadow:0 1px 2px rgba(9,10,18,.9)}
#edTl .ed-trava{font-size:10px;color:var(--warn);margin-left:4px}
#edTl .vis-custom-time{background:var(--accent-l);width:2px;cursor:ew-resize}
.ed-acoes{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
.ed-acoes button{background:var(--accent);border:0;color:#fff;font-family:inherit;font-size:12.5px;padding:7px 13px;border-radius:var(--r2);cursor:pointer}
.ed-acoes button.sec{background:var(--s2);border:1px solid var(--line);color:var(--mu)}
.ed-acoes button[disabled]{opacity:.45;cursor:not-allowed}
.ed-est{font-size:12px;color:var(--mu);display:flex;align-items:center;gap:7px;min-height:18px}
.ed-est b{color:var(--tx)}
.ed-est.bad{color:var(--erro)}
.ed-est .gira{width:11px;height:11px;border:2px solid var(--line2);border-top-color:var(--accent-l);border-radius:50%;display:inline-block;animation:edgira .9s linear infinite}
@keyframes edgira{to{transform:rotate(360deg)}}
/* o lado a lado: o render novo e a versao que o operador tinha, para a conferencia ser dos
   olhos dele e nao da nossa palavra */
.ed-lado{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:0}
.ed-lado[hidden]{display:none}
/* com os dois videos abertos a pagina passa a rolar: sem isto o calc(100vh) espremia a
   biblioteca e a previa ate sobrar so a faixa do cabecalho delas. O topo passa a ter altura
   propria no lugar do flex, senao ele cresce com a lista de takes e a previa vira um canvas de
   mil pixels de altura (visto na tela, em 18/11/2026) */
.ed.comparando{height:auto}
.ed.comparando .ed-topo{flex:0 0 auto;height:540px}
.ed-lado figure{margin:0;display:flex;flex-direction:column;gap:5px}
.ed-lado figcaption{font-size:11.5px;color:var(--mu2)}
.ed-lado video{width:100%;max-height:300px;background:#000;border-radius:var(--r2)}
#edTl .vis-custom-time>.vis-custom-time-marker{background:var(--accent-l);color:#120f1c;font-family:var(--mono);font-size:10px;padding:1px 4px;border-radius:3px}
</style>"""


def _extras(doc, pasta):
    u"""Tudo o que as sete capacidades novas precisam ter na mao no navegador, derivado da pasta do
    criativo. Campo DERIVADO, como a `validade` dos proxies: nada disto entra no documento.

    Cada peca vem protegida porque nenhuma delas pode impedir a tela de abrir, e foi assim que esta
    tela abriu enquanto o backend nao existia. `alinhamento` e a lista de tokens da GRAFIA da copy,
    com o indice da palavra na transcricao em cada um: e a conversao que o arquivo de ajustes de
    legenda exige, e sem ela um ajuste pintaria a palavra errada (painel/editor_legenda.py)."""
    out = {"faixas": OP.faixas(), "alinhamento": [], "ajustes": [], "campos_legenda": list(LG.CAMPOS),
           "camadas": [], "sem_camadas": u"", "historico": {}, "palavras": [], "copy": u"",
           "tarjas": {}, "takes_proxy": ED.proxies_de_take(doc)}
    tela = doc.get("tela") or {}
    out["tarjas"] = dict((c.get("id"), OP.aviso_de_tarja(c, tela)) for c in ED.clipes(doc)
                         if OP.aviso_de_tarja(c, tela))
    if not pasta:
        return out
    for chave, pegar in (("alinhamento", lambda: LG.alinhamento(pasta)),
                         ("ajustes", lambda: LG.ler(pasta)),
                         ("camadas", lambda: MV.camadas(pasta)),
                         ("sem_camadas", lambda: MV.porque_sem_camadas(pasta)),
                         ("historico", lambda: ED.historico(pasta)),
                         ("palavras", lambda: ED.palavras_da_narracao(pasta)),
                         ("copy", lambda: CT.copy_atual(pasta))):
        try:
            out[chave] = pegar()
        except Exception:
            pass
    return out


def _biblioteca(doc):
    u"""Os takes do documento. A ordem dentro do cartao nao e enfeite: `mostra` (o que a camera
    mostra) vem primeiro e em tamanho de leitura, porque e o que o operador le para escolher;
    depois o nome do arquivo; depois o que esta ESCRITO no take; e o descartado em vermelho com o
    motivo, que foi a falta disso que deixou passar o criativo com duas legendas empilhadas."""
    linhas = []
    for t in ED.biblioteca(doc):
        mau = (u'<div class="ed-mau">%s<span><b>take descartado:</b> %s</span></div>'
               % (ic("trash"), e(t["descartado"]))) if t["descartado"] else u""
        mostra = (u'<div class="mostra">%s</div>' % e(t["mostra"]) if t["mostra"]
                  else u'<div class="mostra vazia">o inventário não descreve o que este take mostra</div>')
        lt = (u'<div class="lt"><b>escrito no take:</b> %s</div>' % e(t["leitura"]) if t["leitura"]
              else u'<div class="lt vazia">sem leitura: o passo ler-takes não leu texto neste take</div>')
        linhas.append(u'<div class="ed-take%s" data-arquivo="%s">%s<div class="nm">%s</div>'
                      u'<div class="dim">%sx%s · %.1f s · usado em %s</div>%s%s</div>'
                      % (u" ed-descartado" if t["descartado"] else u"", e(t["arquivo"]), mostra,
                         e(t["arquivo"]), t["largura"], t["altura"], t["dur_fonte"],
                         e(u", ".join(t["usos"])), lt, mau))
    return u"".join(linhas) or u'<div class="ed-take vazia">nenhum take no documento</div>'


def _aba_audio(doc):
    u"""A narracao e o eixo: a aba diz de onde ela vem e por que nao se corta."""
    out = []
    for t in ED.por_tipo(doc, "audio"):
        for c in t.get("clipes") or []:
            o = c.get("origem") or {}
            out.append(u'<div class="ed-take"><div class="nm">%s</div><div class="dim">%.2f s · '
                       u'velocidade %s · base 1x: %s</div><div class="lt">Esta trilha é o eixo do '
                       u'tempo e não se divide: a duração de cada bloco de vídeo é onde a frase dele '
                       u'termina.</div></div>'
                       % (e(o.get("arquivo")), o.get("dur_fonte") or 0.0, e(o.get("velocidade")),
                          e(o.get("base_1x") or u"—")))
        tr = t.get("tratamento") or {}
        if tr:
            out.append(u'<div class="ed-take"><div class="nm">tratamento</div><div class="dim">%s</div></div>'
                       % e(u" · ".join(u"%s %s" % (k, v) for k, v in sorted(tr.items()))))
    return u"".join(out) or u'<div class="ed-take vazia">nenhuma trilha de áudio</div>'


def _aba_legenda(doc):
    out = []
    for t in ED.por_tipo(doc, "legenda"):
        st = t.get("estilo") or {}
        out.append(u'<div class="ed-take"><div class="nm">%s · %s %s</div><div class="dim">modo %s · '
                   u'%d bloco(s) · compilado em %s</div><div class="lt">Os blocos são derivados da '
                   u'transcrição a cada compilação; exceção do operador vai em <code>ajustes</code>, '
                   u'ancorada na palavra.</div></div>'
                   % (e(st.get("modelo")), e(st.get("fonte_tipografica")), e(st.get("tamanho")),
                      e(t.get("modo")), len(t.get("blocos") or []), e(t.get("compilado") or u"—")))
    return u"".join(out) or u'<div class="ed-take vazia">nenhuma trilha de legenda</div>'


def _avisos(doc, faltam, validade=None):
    av = []
    maus = ED.clipes_com_problema(doc)
    if maus:
        itens = u"".join(u'<li><b>%s</b> (%s): %s</li>' % (e(m["id"]), e(m["arquivo"]), e(m["motivo"]))
                         for m in maus)
        av.append(u'<div class="ed-aviso mau">%s<span><b>%d de %d clipes estão em takes que o '
                  u'inventário marcou com problema.</b> O criativo de referência foi ao ar assim: o '
                  u'aviso aqui é para ninguém precisar clicar em cada bloco para descobrir.'
                  u'<ul class="ed-maus">%s</ul></span></div>'
                  % (ic("trash"), len(maus), len(ED.clipes(doc)), itens))
    d = ED.divergencia(doc)
    if d:
        av.append(u'<div class="ed-aviso leitura">%s<span><b>Aberto em modo leitura.</b> O documento '
                  u'traz marca de divergência com o <code>legendas.ass</code>: %s<br>Enquanto a '
                  u'legenda compilada e a derivada não baterem, editar aqui gravaria por cima de uma '
                  u'diferença que ninguém conferiu.</span></div>' % (ic("alert"), e(d)))
    # o proxy que existe e nao vale mais: a previa cai para o proxy do take, que e correto e
    # so mais lento. Dizer isso aqui e o que evita a pergunta 'por que esse bloco demora'
    velhos = [c for c, ok in (validade or {}).items() if not ok]
    if velhos and not faltam:
        av.append(u'<div class="ed-aviso proxy">%s<span><b>%d bloco(s) estão sem prévia própria.</b> O arquivo de prévia deles não corresponde mais ao conteúdo (troca de take, deslize de janela, ou prévia gerada antes deste conserto), então a imagem vem do proxy do take inteiro, com o deslocamento certo: correto, só mais lento.<br><span class="m">%s</span>'
                  u'</span></div>' % (ic("alert"), len(velhos), e(u" · ".join(sorted(velhos)))))
    if faltam:
        av.append(u'<div class="ed-aviso proxy">%s<span><b>A prévia abre sem os proxies.</b> '
                  u'%d arquivo(s) de prévia não estão no disco, então o quadro não aparece; a linha '
                  u'do tempo, a leitura dos takes e as propriedades funcionam.<br><span class="m">%s</span>'
                  u'</span></div>' % (ic("alert"), len(faltam), e(u" · ".join(faltam[:6]))))
    return u'<div class="ed-avisos">%s</div>' % u"".join(av) if av else u""


def _chips(doc):
    ch = []
    for t in doc.get("trilhas") or []:
        tipo = t.get("tipo") or u""
        n = len(t.get("clipes") or t.get("blocos") or [])
        trava = tipo == "audio"
        ch.append(u'<span class="ed-trilha%s" data-trilha="%s"><b>%s</b> %s · %d%s</span>'
                  % (u" travada" if trava else u"", e(t.get("id")), e(t.get("id")),
                     e(ED.ROTULOS.get(tipo, tipo)), n,
                     u' <span class="ed-trava">travada: o eixo é o áudio</span>' if trava else u""))
    return u'<div class="ed-chips">%s</div>' % u"".join(ch)


def _previa(doc, base):
    a = next((c for t in ED.por_tipo(doc, "audio") for c in (t.get("clipes") or [])), {})
    src = a.get("proxy") or u""
    return (u'<div class="ed-cab">%s <b>Prévia</b> <span style="margin-left:auto">%d×%d · %d fps</span></div>'
            u'<div class="ed-palco"><canvas id="edTela" width="%d" height="%d"></canvas>'
            u'<div class="ed-ctl"><button type="button" id="edPlay" aria-label="Tocar">&#9654;</button>'
            u'<input type="range" id="edScrub" min="0" max="%.2f" step="0.01" value="0">'
            u'<span class="rel"><span id="edAgora">00:00</span> / <span id="edTotal">00:00</span></span></div>'
            u'<audio id="edAudio" src="%s" preload="auto"></audio>'
            u'<video id="edFonte" muted playsinline preload="auto" style="display:none"></video></div>'
            % (ic("play"), (doc.get("tela") or {}).get("largura", 1080),
               (doc.get("tela") or {}).get("altura", 1920), (doc.get("tela") or {}).get("fps", 30),
               540, 960, ED.duracao(doc), e(base + src) if src else u""))



def _acoes(ticket, pasta_rel, leitura):
    u"""Salvar, regerar a prévia e acompanhar o render.

    O botao de salvar nasce DESLIGADO e so acende quando alguma coisa muda no documento (o
    editor.js liga). Nao e enfeite: salvar enfileira um render de uns 4 minutos (261 s e 268 s
    medidos ao vivo em 18/11/2026), e um clique sem mudanca nenhuma gastaria isso para
    reproduzir o video que ja esta no disco."""
    if not ticket or not pasta_rel:
        return (u'<div class="ed-acoes"><span class="ed-est">Esta tela abriu sem a '
                u'construção do criativo (documento de exemplo): dá para ver e tocar, não dá '
                u'para salvar.</span></div>')
    trava = u' disabled' if leitura else u''
    return (u'<div class="ed-acoes" data-ticket="%s" data-pasta="%s">'
            u'<button type="button" id="edSalvar" disabled>%s Salvar e renderizar</button>'
            u'<button type="button" class="sec" id="edProxies"%s>%s Regerar prévia</button>'
            u'<span class="ed-est" id="edEstado"></span></div>'
            u'<div class="ed-lado" id="edLado" hidden>'
            u'<figure><figcaption>versão nova</figcaption>'
            u'<video id="edVideoNovo" controls preload="metadata"></video></figure>'
            u'<figure><figcaption>versão anterior</figcaption>'
            u'<video id="edVideoVelho" controls preload="metadata"></video></figure></div>'
            % (e(ticket), e(pasta_rel), ic("check"), trava, ic("refresh")))


def tela(doc=None, pasta=None, base=u"", aviso=u"", titulo=None, ticket=u"", criativo=u""):
    u"""A pagina inteira. `doc` e o documento do contrato; `pasta` e a pasta do criativo no disco,
    usada para conferir os proxies e para montar o caminho /arq/ que a previa pede.

    `ticket` e a construcao e `criativo` e a pasta dele dentro dela: sao os dois que a
    acao de salvar precisa, e sem eles a tela abre so para ver (o documento de exemplo
    abre assim)."""

    doc = doc if doc is not None else ED.carregar(pasta)
    faltam = ED.proxies_faltando(doc, pasta)
    base = base or ED.base_arq(pasta, doc)
    nome_pasta = os.path.basename((criativo or pasta or u"").rstrip("/\\"))
    validade = ED.proxies_validos(doc, pasta)
    dados = {"doc": doc, "itens": ED.itens_timeline(doc), "grupos": ED.grupos_timeline(doc),
             "opcoes": ED.opcoes_timeline(doc), "base": base,
             "leitura": ED.somente_leitura(doc), "recusa": ED.RECUSA_REDIMENSIONAR,
             "recusa_janela": ED.RECUSA_DESLIZAR,
             # campo derivado, calculado agora: o proxy de um bloco vale enquanto a assinatura
             # dele bater com a que o _proxy/_indice.json registrou (painel/editor.py)
             "validade": validade, "ticket": ticket, "pasta": nome_pasta,
             # o render que ficou rodando quando esta aba abriu: a tela retoma o
             # acompanhamento em vez de deixar o operador sem noticia depois de recarregar
             "ticket_render": ES.ticket_de_render(pasta) if pasta else u""}
    extras = _extras(doc, pasta)
    dados.update(extras)
    js = json.dumps(dados, ensure_ascii=False).replace("</", "<\\/")
    corpo = (
        CSS + B.CSS
        + (u'<div class="dec" style="margin-bottom:10px">%s %s</div>' % (ic("spark"), e(aviso)) if aviso else u"")
        + u'<div class="ed" id="edEditor" data-leitura="%s">' % (u"1" if ED.somente_leitura(doc) else u"0")
        + _avisos(doc, faltam, validade)
        + u'<div class="ed-topo">'
        + u'<aside class="ed-col" id="edBiblioteca"><div class="ed-cab">%s <b>Biblioteca</b></div>'
          u'<div class="ed-abas"><button type="button" class="on" data-aba="takes">takes</button>'
          u'<button type="button" data-aba="audio">áudio</button>'
          u'<button type="button" data-aba="legenda">legenda</button>'
          u'<button type="button" data-aba="elementos">elementos</button></div>'
          u'<div class="ed-lista" id="edAba-takes">%s</div>'
          u'<div class="ed-lista" id="edAba-audio" hidden>%s</div>'
          u'<div class="ed-lista" id="edAba-legenda" hidden>%s</div>'
          u'<div class="ed-lista" id="edAba-elementos" hidden>'
          u'<div class="ed-take vazia">a trilha s1 está vazia: sobreposição é onda 3</div></div></aside>'
          % (ic("folder"), _biblioteca(doc), _aba_audio(doc), _aba_legenda(doc))
        + u'<section class="ed-mid" id="edPrevia">%s</section>' % _previa(doc, base)
        + u'<aside class="ed-col" id="edProps"><div class="ed-cab">%s <b>Propriedades</b></div>'
          u'<div class="ed-props" id="edPropsCorpo"><p class="vazio">clique num bloco da linha do tempo</p></div></aside>'
          % ic("build")
        + u'</div>'
        + u'<div class="ed-baixo" id="edLinha"><div class="ed-cab">%s <b>Linha do tempo</b>'
          u'<span style="margin-left:auto">%.2f s · narração %.2f s</span></div>%s<div id="edTl"></div>'
          u'<p class="ed-recusa" id="edRecusa" hidden>%s<span>%s</span></p>%s</div>'
          % (ic("clock"), ED.duracao(doc), (doc.get("programa") or {}).get("narracao", 0.0),
             _chips(doc), ic("alert"), e(ED.RECUSA_REDIMENSIONAR),
             _acoes(ticket, nome_pasta, ED.somente_leitura(doc)))
        + (u'<div class="ed-baixo2">%s%s</div>'
           % (B.painel_corte(extras["palavras"], extras["copy"]),
              B.painel_historico(extras["historico"])) if (ticket and pasta) else u"")
        + u'</div>'
        + u'<link rel="stylesheet" href="/estatico/vis-timeline.min.css">'
        + u'<script>window.LT_TIMELINE=%s;</script>' % js
        + u'<script src="/estatico/vis-timeline.min.js"></script>'
        + u'<script src="/estatico/editor.js"></script>'
        + u'<script src="/estatico/editor_mais.js"></script>')
    nome = titulo or os.path.basename(doc.get("criativo") or u"criativo")
    return pagina(u"Editor de criativos", corpo, ativo="construcoes", sub=e(nome))


def estatico(nome):
    u"""(caminho, tipo) de um arquivo de painel/estatico/, ou (None, None). A lista e fechada: a
    rota nao e um servidor de arquivos."""
    if nome not in PERMITIDOS:
        return None, None
    alvo = os.path.join(ESTATICO, nome)
    if not os.path.isfile(alvo):
        return None, None
    tipo = mimetypes.guess_type(alvo)[0] or "application/octet-stream"
    if tipo.startswith("text/") or tipo in ("application/javascript", "text/javascript"):
        tipo += "; charset=utf-8"
    return alvo, tipo
