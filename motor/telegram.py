# -*- coding: utf-8 -*-
"""Avisos no Telegram e leitura das respostas do humano (getUpdates, sem webhook).

Quem lê o chat é o telegram_bot.py (serviço à parte): respostas `id: texto` e comandos /fila /hoje /painel.
"""
import json, os, urllib.parse, urllib.request
from . import config

API = "https://api.telegram.org/bot%s/%s"
_OFFSET_ARQ = os.path.join(config.LOGS_DIR, "_telegram_offset")


def _chamar(metodo, **dados):
    if not config.TELEGRAM_TOKEN: return None
    try:
        req = urllib.request.Request(API % (config.TELEGRAM_TOKEN, metodo), data=urllib.parse.urlencode(dados).encode("utf-8"))
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        print(u"telegram falhou:", e)
        return None


def avisar(texto, prefixo=""):
    print(u"[telegram] " + texto)
    if config.TELEGRAM_CHAT:
        _chamar("sendMessage", chat_id=config.TELEGRAM_CHAT, text=(prefixo + texto)[:4000], disable_web_page_preview="true")


def ler_mensagens(timeout=25):
    """Mensagens novas do chat autorizado (long polling). Devolve lista de textos; o bot decide o que fazer."""
    if not config.TELEGRAM_TOKEN: return []
    off = 0
    if os.path.exists(_OFFSET_ARQ):
        try: off = int(open(_OFFSET_ARQ).read().strip() or 0)
        except Exception: off = 0
    try:
        req = urllib.request.Request(API % (config.TELEGRAM_TOKEN, "getUpdates"), data=urllib.parse.urlencode({"offset": off, "timeout": timeout}).encode())
        with urllib.request.urlopen(req, timeout=timeout + 15) as r: j = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        print(u"telegram getUpdates falhou:", e); return []
    msgs = []
    for u in j.get("result", []):
        off = max(off, u["update_id"] + 1)
        m = u.get("message") or {}
        if str(m.get("chat", {}).get("id")) == str(config.TELEGRAM_CHAT) and m.get("text"): msgs.append(m["text"].strip())
    open(_OFFSET_ARQ, "w").write(str(off))
    return msgs
