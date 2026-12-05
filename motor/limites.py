# -*- coding: utf-8 -*-
"""Detecta "limite atingido" na saída do Claude Code e do Codex e diz quanto tempo dormir.

Os dois provedores rodam no plano/login (sem API): quando a barra acaba, a CLI devolve uma mensagem de
limite em vez de trabalhar. O agente não falha o passo: dorme e tenta de novo (o passo é retomável).

O preço de errar aqui é alto e silencioso: limite não reconhecido não vira sono, vira FALHA do passo.
Em 25/09/2026 "You've hit your session limit · resets 4:50am" passou batido por duas letras miúdas (o
padrão pedia "hit your limit" ou "hit your usage limit", e o horário exigia o "at" de "resets at"), e
matou cinco tickets. Por isso a palavra do meio é livre e o horário aceita as duas redações, e por isso
tests/test_limites.py guarda as mensagens reais copiadas dos logs: mensagem nova entra lá antes de
mexer no regex.
"""
import re, time
from datetime import datetime, timedelta

PADROES = [
    # a palavra do meio varia com o plano e com a versão da CLI (session, usage, weekly, 5-hour):
    # não vale enumerar, vale aceitar qualquer uma
    r"hit your (?:\w+ )?limit", r"reached your (?:\w+ )?limit",
    r"usage limit", r"limit reached", r"rate.?limit", r"too many requests",
    r"\b429\b", r"quota exceeded", r"out of (extra )?usage", r"resets? (?:at |in )?\d", r"weekly limit",
    r"5.hour limit", r"you.ve reached", r"límite de uso", r"limite de uso",
]
RX = re.compile("|".join(PADROES), re.I)
DORMIR_PADRAO = 30 * 60      # 30 min quando a mensagem não diz quando reabre
DORMIR_MAX = 6 * 3600        # nunca dorme mais de 6 h de uma vez: reconfere e volta


def eh_limite(texto):
    return bool(texto) and bool(RX.search(texto))


def segundos_ate_reabrir(texto):
    """Tenta ler 'resets at 3pm', 'resets at 14:30', 'resets in 2 hours', 'try again in 45 minutes'."""
    t = (texto or "").lower()
    m = re.search(r"(?:resets?|try again|available) in (\d+)\s*(h|hour|hr|m|min|minute|s|sec)", t)
    if m:
        n, u = int(m.group(1)), m.group(2)[0]
        seg = n * 3600 if u == "h" else n * 60 if u == "m" else n
        return min(max(seg + 60, 120), DORMIR_MAX)
    # "resets at 14:30", "resets 4:50am", "reset at 3pm". O "at" é opcional porque a CLI parou de
    # mandá-lo; em compensação exige-se ou os minutos ou o am/pm, senão "resets 5 minutes" viraria
    # "reabre às 5 da manhã" e o agente dormiria a noite inteira.
    for rx, com_minutos in ((r"resets?(?:\s+at)?\s+(\d{1,2}):(\d{2})\s*(am|pm)?", True),
                            (r"resets?(?:\s+at)?\s+(\d{1,2})\s*(am|pm)\b", False)):
        m = re.search(rx, t)
        if not m: continue
        h = int(m.group(1))
        mi, ap = (int(m.group(2)), m.group(3)) if com_minutos else (0, m.group(2))
        if ap == "pm" and h < 12: h += 12
        if ap == "am" and h == 12: h = 0
        agora = datetime.now()
        alvo = agora.replace(hour=h % 24, minute=mi, second=0, microsecond=0)
        if alvo <= agora: alvo += timedelta(days=1)
        return min(max(int((alvo - agora).total_seconds()) + 60, 120), DORMIR_MAX)
    return DORMIR_PADRAO


def dormir(seg, avisar=None):
    if avisar: avisar(u"limite atingido: dormindo %d min" % (seg // 60))
    time.sleep(seg)
