# -*- coding: utf-8 -*-
u"""Os blocos novos da tela do editor: o corte por palavra, a copy e o historico. So desenho.

Moram num arquivo proprio e nao no painel/tela_editor.py por tamanho: aquele arquivo ja desenha a
pagina inteira, e a regra da casa e arquivo novo abaixo de 500 linhas. A regra destes tres blocos
mora em painel/editor_corte.py e construcao/edicao_historico.py; aqui nao se decide nada.

O que esta escrito na tela, e nao em comentario, porque e o operador quem precisa ler:

  - encurtar o criativo e REMOVER FALA. O bloco do corte diz isso na primeira linha, mostra as
    palavras que vao sair com o texto antes de confirmar, e so entao oferece o botao;
  - a copy.txt nao e ajustada sozinha. Depois do corte o aviso do motor aparece em destaque e a copy
    abre para o operador tirar a frase a mao: tirar os tokens por programa deixaria espanhol
    quebrado, em cima de conteudo aprovado;
  - desfazer uma operacao pode ser impossivel, e o motivo e uma frase. Ela aparece no proprio botao.
"""
from __future__ import unicode_literals

from painel.ui import ic, e

CSS = r"""<style>
.ed-fino{display:flex;flex-direction:column;gap:7px;border-top:1px solid var(--line);padding-top:9px;margin-top:2px}
.ed-fino > b,.ed-fino summary b{color:var(--tx);font-size:12.5px}
details.ed-fino > summary{cursor:pointer;list-style:none;color:var(--mu);font-size:12.5px;padding:1px 0}
details.ed-fino > summary::-webkit-details-marker{display:none}
details.ed-fino > summary::before{content:"B8 ";color:var(--mu2)}
details.ed-fino[open] > summary::before{content:"BE "}
.ed-fino .pq{font-size:11.5px;color:var(--mu2);line-height:1.35}
.ed-linha{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.ed-linha label{font-size:11.5px;color:var(--mu2);display:flex;flex-direction:column;gap:2px;flex:1 1 72px;min-width:66px}
.ed-fino input[type=number],.ed-fino input[type=text],.ed-fino select,.ed-fino textarea{background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:5px 7px;border-radius:var(--r2);font-family:inherit;font-size:12px;width:100%}
.ed-fino input[type=range]{width:100%;accent-color:var(--accent)}
.ed-fino button{background:var(--s2);border:1px solid var(--line);color:var(--mu);font-family:inherit;font-size:11.5px;padding:5px 9px;border-radius:var(--r2);cursor:pointer}
.ed-fino button.on,.ed-fino button.pr{background:var(--accent);border-color:var(--accent);color:#fff}
.ed-fino button[disabled]{opacity:.45;cursor:not-allowed}
.ed-tarja{display:flex;gap:6px;border-left:2px solid var(--info);padding-left:7px;color:var(--mu);font-size:11.5px;line-height:1.35}
.ed-aprox{color:var(--mu2);font-size:11px;line-height:1.3}
.ed-pal{display:flex;flex-wrap:wrap;gap:4px}
.ed-pal button{font-size:12px;padding:3px 7px}
.ed-pal button.sel{background:var(--selected);border-color:var(--accent-l);color:var(--tx)}
/* o corte: o bloco que remove fala. A cor e a do aviso, nao a do accent: o botao que encurta o
   criativo apaga narracao, e ele nao pode parecer um botao qualquer */
.ed-corte,.ed-hist{background:var(--s1);border:1px solid var(--line);border-radius:var(--r);padding:10px 12px;display:flex;flex-direction:column;gap:8px}
.ed-corte{border-color:var(--warn)}
.ed-corte h3,.ed-hist h3{margin:0;font-size:12.5px;color:var(--tx);font-family:var(--titulo)}
.ed-corte .av{font-size:12px;color:var(--mu);line-height:1.4}
.ed-corte .av b{color:var(--warn)}
.ed-corte-palavras{display:none;flex-direction:column;gap:6px;border:1px solid var(--warn);background:rgba(241,187,100,.08);border-radius:var(--r2);padding:8px 10px}
.ed-corte-palavras.on{display:flex}
.ed-corte-palavras .frase{font-size:13.5px;color:var(--tx);line-height:1.45}
.ed-corte-palavras .conta{font-size:11.5px;color:var(--mu2)}
.ed-copy{display:none;flex-direction:column;gap:6px}
.ed-copy.on{display:flex}
.ed-copy textarea{min-height:86px;background:var(--s1);border:1px solid var(--line);color:var(--tx);border-radius:var(--r2);padding:7px 9px;font-family:inherit;font-size:12.5px;line-height:1.45;width:100%}
.ed-baixo2{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:10px}
@media (max-width:1100px){.ed-baixo2{grid-template-columns:1fr}}
.ed-hist ol{margin:0;padding-left:0;list-style:none;display:flex;flex-direction:column;gap:5px;max-height:188px;overflow:auto}
.ed-hist li{display:flex;align-items:flex-start;gap:7px;font-size:12px;color:var(--mu);border:1px solid var(--line);background:var(--s2);border-radius:var(--r2);padding:5px 8px}
.ed-hist li.off{opacity:.6}
.ed-hist li .id{font-family:var(--mono);font-size:10.5px;color:var(--accent-l);flex:0 0 auto}
.ed-hist li .ds{flex:1 1 auto;line-height:1.35}
.ed-hist li .bq{display:block;color:var(--warn);font-size:11px;line-height:1.3;margin-top:2px}
.ed-hist .porque{font-size:12px;color:var(--mu2);line-height:1.4}
</style>"""


def painel_corte(palavras, copy):
    u"""O bloco do corte: marcar o intervalo, VER as palavras que saem, e so depois confirmar.

    Os dois numeros de palavra ficam a vista junto dos segundos porque a unidade do eixo e a palavra
    inteira: o operador marca na linha do tempo, que esta em segundos, e o motor converte para
    palavra, recusando um instante que caia no meio de uma. Ver os dois lados e o que explica a
    recusa antes de ela acontecer."""
    return (u'<section class="ed-corte" id="edCorte" data-palavras="%d">'
            u'<h3>%s Encurtar: remover fala</h3>'
            u'<p class="av">Encurtar o criativo é <b>remover palavras da narração</b>: o eixo do '
            u'tempo é o áudio, e imagem e legenda andam com a palavra. A unidade é a palavra '
            u'inteira, e a narração tem %d delas.</p>'
            u'<div class="ed-linha">'
            u'<button type="button" id="edCorteIni">marcar início aqui</button>'
            u'<button type="button" id="edCorteFim">marcar fim aqui</button>'
            u'<label>de (s)<input type="number" id="edCorteDe" step="0.01" min="0"></label>'
            u'<label>até (s)<input type="number" id="edCorteAte" step="0.01" min="0"></label>'
            u'<label>palavra de<input type="number" id="edCortePde" step="1" min="1"></label>'
            u'<label>palavra até<input type="number" id="edCortePate" step="1" min="1"></label>'
            u'<button type="button" id="edCorteVer">ver o que sai</button></div>'
            u'<div class="ed-corte-palavras" id="edCortePrevia">'
            u'<div class="conta" id="edCorteConta"></div>'
            u'<div class="frase" id="edCorteFrase"></div>'
            u'<div class="ed-pal" id="edCorteLista"></div>'
            u'<div class="ed-linha"><button type="button" class="pr" id="edCorteOk">'
            u'confirmar: remover estas palavras</button>'
            u'<span class="pq">o áudio é remontado, a transcrição reescrita e o render entra na fila</span>'
            u'</div></div>'
            u'<div class="ed-copy" id="edCopy"><div class="av" id="edCopyAviso"></div>'
            u'<textarea id="edCopyTexto" spellcheck="false">%s</textarea>'
            u'<div class="ed-linha"><button type="button" class="pr" id="edCopyOk">gravar a copy.txt'
            u'</button><span class="pq">a anterior fica guardada como copy-vK.txt</span></div></div>'
            u'</section>' % (len(palavras), ic("clock"), len(palavras), e(copy)))


def _linha_historico(o):
    return (u'<li class="%s"><span class="id">%s</span><span class="ds">%s%s</span>'
            u'<button type="button" data-op="%s" data-refazer="%s"%s>%s</button></li>'
            % (u"" if o.get("ativa") else u"off", e(o.get("id")), e(o.get("descricao")),
               (u'<span class="bq">%s</span>' % e(o["bloqueada"])) if o.get("bloqueada") else u"",
               e(o.get("id")), u"1" if not o.get("ativa") else u"0",
               u' disabled title="%s"' % e(o["bloqueada"]) if o.get("bloqueada") else u"",
               u"refazer" if not o.get("ativa") else u"desfazer"))


def painel_historico(h):
    u"""A lista das operacoes da edicao, uma linha por operacao, com o botao de desfazer.

    Desfazer uma operacao e reaplicar todas as outras sem ela, e algumas nao podem: o motor recusa
    com a frase que diz quem depende de quem e qual desfazer primeiro. A frase aparece na linha e no
    titulo do botao desligado, para o operador nao descobrir clicando."""
    h = h or {}
    if not h.get("ha_registro"):
        return (u'<section class="ed-hist" id="edHistorico"><h3>%s Histórico</h3>'
                u'<p class="porque">Não há desfazer de uma operação só: %s.<br>Voltar a uma versão '
                u'inteira continua existindo na aba Criativos.</p></section>'
                % (ic("clock"), e(h.get("porque") or u"este criativo ainda não foi editado")))
    aviso = u""
    if not h.get("consistente"):
        aviso = (u'<p class="porque">A lista abaixo está <b>em leitura</b>: %s</p>'
                 % e(h.get("porque") or u""))
    return (u'<section class="ed-hist" id="edHistorico"><h3>%s Histórico da edição</h3>%s'
            u'<ol>%s</ol><p class="porque">Desfazer grava uma versão nova sem aquela operação: a '
            u'anterior continua no disco.</p></section>'
            % (ic("clock"), aviso, u"".join(_linha_historico(o) for o in h.get("operacoes") or [])))
