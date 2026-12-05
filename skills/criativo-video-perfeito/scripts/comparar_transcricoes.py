# -*- coding: utf-8 -*-
"""Compara duas transcrições palavra por palavra (passo 4 da skill: narração original x narração limpa).
Sai com 1 se alguma palavra sumiu ou mudou; imprime o que divergiu.

    python comparar_transcricoes.py original.json limpa.json
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validar import palavras, comparar

if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
a, b = palavras(sys.argv[1]), palavras(sys.argv[2])
faltam, sobram, ratio = comparar(a, b)
print(u"original: %d palavras | limpa: %d palavras | similaridade %.1f%%" % (len(a), len(b), ratio * 100))
if faltam: print(u"FALTAM na limpa: " + u" ".join(faltam))
if sobram: print(u"A MAIS na limpa: " + u" ".join(sobram))
sys.exit(1 if faltam else 0)
