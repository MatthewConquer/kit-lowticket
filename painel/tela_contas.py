# -*- coding: utf-8 -*-
"""Contas do Claude e do Codex no painel: barra de cada uma (5 h e semana), processos rodando, ativar/desativar,
adicionar conta nova (o login é feito no servidor pelo operador, com as instruções da própria tela)."""
import time
from motor import contas as K, semaforo
from painel import dados as D
from painel.ui import pagina, e, ic

CSS = u"""<style>
.cta-row{display:flex;align-items:center;gap:12px;padding:10px 12px;background:var(--s1);border:1px solid var(--line);border-radius:var(--r2);margin-bottom:8px;flex-wrap:wrap}
.cta-row .nm{font-weight:700;min-width:120px}.cta-row .barras{display:flex;gap:14px;flex-wrap:wrap;flex:1}.cta-row .desat{opacity:.55}
.barra{min-width:150px}.barra small{display:block;color:var(--mu);font-size:11.5px;margin-bottom:3px}.barra .tr{height:8px;background:var(--s2);border:1px solid var(--line);border-radius:6px;overflow:hidden}
.barra .tr i{display:block;height:100%;background:var(--ok,var(--ok))}.barra .tr i.m{background:var(--warn)}.barra .tr i.a{background:var(--bad)}.barra b{font-size:12.5px}
.sit{font-size:12px;padding:3px 8px;border-radius:999px;border:1px solid var(--line);background:var(--s2)}.sit.ok{color:var(--ok,var(--ok))}.sit.no{color:var(--bad)}.sit.md{color:var(--warn)}
.proc{font-size:12.5px;color:var(--mu);min-width:80px}
</style>"""


def _fmt_reset(iso):
    """'2026-09-20T18:40:00+00:00' -> 'hoje 15:40' no fuso do servidor; ISO local sem fuso passa direto."""
    if not iso: return u""
    try:
        from datetime import datetime, timezone
        s = iso.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s[:26] + s[26:] if "." in s else s)
        if dt.tzinfo: dt = dt.astimezone()
        hoje = datetime.now().date()
        if dt.date() == hoje: return u"hoje %s" % dt.strftime("%H:%M")
        if (dt.date() - hoje).days == 1: return u"amanhã %s" % dt.strftime("%H:%M")
        return dt.strftime("%d/%m %H:%M")
    except Exception:
        return iso[:16]


def _barra(rotulo, pct, reset):
    if pct is None: return u""
    try: v = float(pct)
    except (TypeError, ValueError): return u""
    livre = max(0, min(100, 100 - int(round(v))))
    cls = "a" if livre <= 10 else "m" if livre <= 30 else ""
    # igual ao app: a barra cheia é o que sobra, e o número é o restante
    return (u'<div class="barra"><small>%s%s</small><div class="tr"><i class="%s" style="width:%d%%"></i></div><b>%d%% restante</b></div>'
            % (e(rotulo), (u" · zera %s" % e(_fmt_reset(reset))) if reset else u"", cls, livre, livre))


def _redefinicao(r):
    """A carta na mão: quantas vezes esta conta pode zerar a barra antes da hora.

    Uma redefinição abre uma JANELA NOVA de 7 dias a partir do instante do uso, não limpa a janela
    corrente: conferido em 29/09/2026, quando a conta A saiu de 100% com renovação em 03/10 para 0%
    com renovação em 06/10. Vale mais do que parece, e não volta."""
    if not isinstance(r, dict): return u""
    n = r.get("disponiveis") or 0
    if not n: return u""
    return u'<span class="sub" style="margin:0;font-size:11.5px;align-self:end">%d %s guardada%s</span>' % (
        n, u"redefinição" if n == 1 else u"redefinições", u"" if n == 1 else u"s")


def _linha(c, compacta=False):
    s = c["situacao"]; u = c.get("uso") or {}
    sit = {"livre": ("ok", u"livre"), "limitada": ("no", u"no limite até %s" % time.strftime("%H:%M", time.localtime(c["limite_ate"])) if c.get("limite_ate") else u"no limite"),
           "desativada": ("md", u"desativada"), "sem login": ("no", u"sem login"), "deslogada": ("no", u"deslogada: refazer login"),
           "plano vencido": ("no", u"plano vencido: renovar a assinatura")}[s]
    if u.get("erro"): barras = u'<span class="sub" style="margin:0;font-size:12px">barra: %s</span>' % e(u["erro"])
    elif not u: barras = u'<span class="sub" style="margin:0;font-size:12px">consultando a barra...</span>'
    else:
        barras = _barra(u"5 horas", u.get("cinco_h"), u.get("reset_5h")) + _barra(u"semana" if (u.get("janela_semana_seg") or 604800) >= 6 * 86400 else u"janela", u.get("semana"), u.get("reset_semana"))
        if u.get("plano"): barras += u'<span class="sub" style="margin:0;font-size:11.5px;align-self:end">%s</span>' % e(u["plano"])
        barras += _redefinicao(u.get("redefinicoes"))
        if u.get("quando_txt"): barras += u'<span class="sub" style="margin:0;font-size:11px;align-self:end;color:var(--mu2)">lido às %s</span>' % e(u["quando_txt"])
    n = c["rodando"]; proc = u'<span class="proc">%d rodando</span>' % n
    if compacta:
        botao = u""
    else:
        botao = (u'<form method="post" action="/acao" class="inl"><input type="hidden" name="id" value="%s:%s"><button class="btn q" name="acao" value="%s" style="padding:5px 10px;font-size:12.5px">%s</button></form>'
                 % (e(c["tipo"]), e(c["id"]), "conta_ativar" if s == "desativada" else "conta_desativar", u"Ativar" if s == "desativada" else u"Desativar"))
        if c["tipo"] == "codex" and ((u.get("redefinicoes") or {}).get("disponiveis") or 0) >= 1:
            botao += (u' <form method="post" action="/acao" class="inl"><input type="hidden" name="id" value="%s:%s">'
                      u'<button class="btn q" name="acao" value="conta_redefinir" style="padding:5px 10px;font-size:12.5px"'
                      u' onclick="return confirm(&quot;Usar a redefinição de %s agora? É uma por conta, e não volta.&quot;)">%s Usar redefinição</button></form>'
                      % (e(c["tipo"]), e(c["id"]), e(u.get("email") or c["nome"]), ic("spark")))
        if s == "deslogada":
            botao += (u' <form method="post" action="/acao" class="inl"><input type="hidden" name="id" value="%s:%s">'
                      u'<button class="btn q" name="acao" value="conta_destravar" style="padding:5px 10px;font-size:12.5px"'
                      u' onclick="return confirm(&quot;Devolver %s ao rodízio? A marca sai e a próxima rodada de verdade diz se o login ainda vale; se não valer, ela é marcada de novo.&quot;)">%s Tentar de novo</button></form>'
                      % (e(c["tipo"]), e(c["id"]), e(c["nome"]), ic("play")))
        if s in ("sem login", "deslogada") and n == 0:
            botao += (u' <form method="post" action="/acao" class="inl"><input type="hidden" name="id" value="%s:%s"><button class="btn q d" name="acao" value="conta_remover" style="padding:5px 10px;font-size:12.5px" onclick="return confirm(&quot;Remover a conta %s do registro? O diretório fica.&quot;)">remover</button></form>'
                      % (e(c["tipo"]), e(c["id"]), e(c["nome"])))
    return (u'<div class="cta-row%s"><span class="tag">%s</span><span class="nm">%s</span><span class="sit %s">%s</span>%s<div class="barras">%s</div>%s</div>'
            % (u" desat" if s == "desativada" else u"", e(c["tipo"]), e(c["nome"]), sit[0], e(sit[1]), proc, barras, botao))


def linha_inicio(c):
    """A conta em tres linhas, para a coluna da direita do Início: nome com o plano e a situação, a
    barra da semana, e o restante com a data de zerar.

    A de 5 horas sai: duas barras lado a lado numa coluna de 400 px são duas barras ilegíveis, e a
    da semana é a que decide se a conta serve hoje. O carimbo "lido às 19:07:11" sai também, porque
    o segundo da leitura não muda nenhuma decisão de quem olha a tela de entrada; quem quer o detalhe
    abre /contas, que continua com tudo.
    """
    st = c["situacao"]; u = c.get("uso") or {}
    sit = {"livre": ("ok", u"livre"),
           "limitada": ("no", u"no limite até %s" % time.strftime("%H:%M", time.localtime(c["limite_ate"])) if c.get("limite_ate") else u"no limite"),
           "desativada": ("md", u"desativada"), "sem login": ("no", u"sem login"),
           "deslogada": ("no", u"deslogada: refazer login"),
           "plano vencido": ("no", u"plano vencido: renovar a assinatura")}[st]
    plano = (u' <span class="sub" style="margin:0;font-size:12px">%s</span>' % e(u["plano"])) if u.get("plano") else u""
    if u.get("erro"):
        meio = u'<div class="l3">barra: %s</div>' % e(u["erro"])
    elif not u:
        meio = u'<div class="l3">consultando a barra...</div>'
    else:
        rot = u"semana" if (u.get("janela_semana_seg") or 604800) >= 6 * 86400 else u"janela"
        meio = _barra(rot, u.get("semana"), u.get("reset_semana")) + _redefinicao(u.get("redefinicoes"))
    return (u'<div class="cta-row conta3%s" style="display:block"><div class="l1"><span class="tag">%s</span><b>%s</b>%s'
            u'<span class="sit %s">%s</span></div>%s</div>'
            % (u" desat" if st == "desativada" else u"", e(c["tipo"]), e(c["nome"]), plano, sit[0], e(sit[1]), meio))


def bloco_inicio():
    """Resumo para a tela Início: três linhas por conta, sem botões."""
    rs = K.resumo()
    if not rs: return u""
    return (u'<h2>%s Contas <a href="/contas" class="sub" style="margin-left:8px;font-size:12.5px">gerenciar</a></h2>%s' % (ic("key"), u"".join(linha_inicio(c) for c in rs)))


def contas(aviso=""):
    rs = K.resumo(esperar=True)
    corpo = CSS
    if aviso: corpo += u'<div class="dec" style="margin-bottom:12px">%s %s</div>' % (ic("spark"), e(aviso))
    corpo += (u'<p class="sub">Cada conta é uma assinatura com o próprio login no servidor. O motor escolhe, a cada processo, a conta ativa com menos coisas rodando e a barra mais folgada; '
              u'quando uma bate no limite, as outras seguem. <b>Desativar</b> tira a conta do rodízio na hora (o que já está rodando nela termina); o resto passa a usar só as outras. '
              u'A barra é a que o próprio app consulta, lida ao abrir esta tela (e a tela recarrega sozinha a cada 60 s): barra e número são o que ainda resta na janela, como no app.</p>')
    for tipo in K.TIPOS:
        corpo += u'<h2 style="margin-top:18px">%s %s</h2>' % (ic("key"), tipo.capitalize())
        cs = [c for c in rs if c["tipo"] == tipo]
        corpo += u"".join(_linha(c) for c in cs) or u'<div class="empty">nenhuma conta</div>'
    postos = semaforo.ocupadas("postos-codex"); esperando = semaforo.esperando("postos-codex"); midia = semaforo.ocupadas("midia")
    corpo += (u'<h2 style="margin-top:22px">%s Postos</h2><p class="sub">Codex: %d oferta(s) nos postos%s%s · Mídia (whisper/ffmpeg): %d rodando%s</p>'
              % (ic("clock"), len(postos), (u" (" + u", ".join(e(x) for x in postos if x) + u")") if any(postos) else u"", (u"; esperando posto: " + u", ".join(e(x) for x in esperando)) if esperando else u"",
                 len(midia), (u" (" + u", ".join(e(x) for x in midia if x) + u")") if any(midia) else u""))
    corpo += (u'<h2 style="margin-top:22px">%s Adicionar conta</h2>'
              u'<form method="post" action="/acao" class="row" style="gap:8px;flex-wrap:wrap"><input type="hidden" name="id" value="-">'
              u'<select name="tipo" style="background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:8px 10px;border-radius:var(--r2);font-family:inherit"><option value="claude">Claude</option><option value="codex">Codex</option></select>'
              u'<input type="text" name="nome" placeholder="nome (ex.: Claude B)" style="min-width:220px;background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:8px 10px;border-radius:var(--r2);font-family:inherit">'
              u'<button class="btn p" name="acao" value="conta_adicionar">%s Criar</button></form>'
              u'<p class="sub" style="margin-top:10px">Criar prepara o diretório da conta no servidor (skills e configuração copiadas). Depois vem o login, feito uma vez no terminal do servidor com a pasta da conta: '
              u'<code>CLAUDE_CONFIG_DIR=&lt;pasta&gt; claude</code> e <code>/login</code> para o Claude; <code>CODEX_HOME=&lt;pasta&gt; codex login</code> para o Codex (o link abre no seu navegador por um túnel ssh). '
              u'A conta aparece como "sem login" até isso acontecer.</p>' % (ic("key"), ic("plus")))
    corpo += u'<script>setTimeout(function(){location.reload();},60000);</script>'
    return pagina(u"Contas", corpo, "contas", D.contadores(), sub=u"Assinaturas do Claude e do Codex: barra, processos e rodízio. A barra é lida ao abrir a tela e a cada 60 s.")
