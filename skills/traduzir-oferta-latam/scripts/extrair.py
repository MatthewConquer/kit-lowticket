# -*- coding: utf-8 -*-
"""Extrai os segmentos de texto visivel (nos de texto do body + alt/title/meta/placeholder/aria-label)
de um index.html para um JSON {segmento: ""} a ser preenchido com a traducao.
    python loc_extrair.py <index.html> <saida.json>
"""
import io, json, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
src, out = sys.argv[1], sys.argv[2]
s = io.open(src, encoding="utf-8").read()
seg = {}
def add(t, ctx):
    t = t.strip()
    if not t or re.fullmatch(r"[\s\d:.,;|/&#;✓✕↔⚡\U0001F512\U0001F381\U0001F525\U0001F449•·%\-–—\(\)\+]*", t):
        return
    if re.fullmatch(r"&[a-z]+;|&#\d+;", t):
        return
    seg.setdefault(t, {"ctx": ctx, "n": 0})["n"] += 1
# head: title e meta description
for m in re.finditer(r"<title>(.*?)</title>", s, re.S): add(m.group(1), "title")
for m in re.finditer(r'<meta[^>]+(?:name|property)="(?:description|og:title|og:description|twitter:title|twitter:description)"[^>]+content="([^"]*)"', s): add(m.group(1), "meta")
for m in re.finditer(r'content="([^"]*)"[^>]+(?:name|property)="(?:description|og:title|og:description)"', s): add(m.group(1), "meta")
body = s[s.find("<body"):]
body_clean = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", "", body, flags=re.S)
for m in re.finditer(r">([^<>]+)<", body_clean): add(m.group(1), "text")
for m in re.finditer(r'\b(?:alt|title|placeholder|aria-label)="([^"]*)"', body_clean): add(m.group(1), "attr")
json.dump({k: "" for k in seg}, io.open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(seg), "segmentos ->", out)
for k, v in seg.items():
    print("%-5s x%d  %s" % (v["ctx"], v["n"], k[:110].replace("\n", " ")))
