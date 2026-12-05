# -*- coding: utf-8 -*-
"""Chave do concorrente para a regra "nunca o estilo dele" (LATAM): domínio + primeiro trecho do caminho, sem www.
Um domínio-mãe (site.pomarexemplo.exemplo.com) tem vários produtos (/poda-de-fruteiras, /enxertia...): só o produto da
página modelada é o "mesmo entregável"; os outros estilos do mesmo domínio continuam disponíveis."""
import re


def chave_concorrente(url):
    """'https://site.pomarexemplo.exemplo.com/poda-de-fruteiras?x=1' -> 'pomarexemplo.exemplo.com/poda-de-fruteiras'; sem caminho -> só o domínio."""
    u = (url or "").strip()
    if "//" not in u: return ""
    resto = u.split("//", 1)[1]
    host = resto.split("/", 1)[0].split("?")[0].lower()
    host = re.sub(r"^(www|site|app|pages?)[.]", "", host)
    caminho = resto.split("/", 1)[1] if "/" in resto else ""
    seg = caminho.split("?")[0].split("#")[0].strip("/").split("/")[0].lower()
    return host + ("/" + seg if seg else "")


def cita_concorrente(texto, chave):
    """O texto (ESTILO.md) cita o produto do concorrente? Chave com caminho: exige domínio + caminho; o texto que cita só
    o domínio, sem nenhum caminho, também conta (não dá para saber de qual produto veio)."""
    if not chave or not texto: return False
    t = texto.lower()
    if chave in t: return True
    host = chave.split("/")[0]
    if "/" in chave and host in t and (host + "/") not in t: return True
    return False
