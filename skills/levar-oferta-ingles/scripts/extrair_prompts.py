# -*- coding: utf-8 -*-
"""Extrai os segmentos de CONTEUDO de uma pasta de prompts (.txt, um por pagina) para um JSON
{segmento PT: ""} a ser preenchido com a traducao. O bloco de estilo do prompt nao entra: e'
instrucao para o modelo de imagem e continua em portugues.

    python extrair_prompts.py <pasta_prompts> <saida.json> [--modo aspas|linhas] [--rotulos rotulos-en.json] [--tudo]

Se o JSON ja existir, as traducoes preenchidas sao preservadas e so os segmentos novos entram vazios.
"""
import io, json, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import segmentos as sg

pasta, saida = sys.argv[1], sys.argv[2]
modo = sys.argv[sys.argv.index("--modo") + 1] if "--modo" in sys.argv else "aspas"
tudo = "--tudo" in sys.argv
ROT = set(json.load(io.open(sys.argv[sys.argv.index("--rotulos") + 1], encoding="utf-8"))) if "--rotulos" in sys.argv else set()
antigo = json.load(io.open(saida, encoding="utf-8")) if os.path.exists(saida) else {}

seg, arquivos = {}, 0
for f in sorted(os.listdir(pasta)):
    if not f.endswith(".txt"):
        continue
    arquivos += 1
    for q in sg.extrair(io.open(os.path.join(pasta, f), encoding="utf-8").read(), modo, tudo):
        if q not in ROT:
            seg[q] = seg.get(q, 0) + 1
ordenado = sorted(seg, key=lambda k: -seg[k])
out = {k: antigo.get(k, "") for k in ordenado}
json.dump(out, io.open(saida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
rep = sum(1 for v in seg.values() if v > 1)
pend = sum(1 for v in out.values() if not str(v).strip())
print("%d prompts, %d segmentos únicos (%d repetidos), %d pendentes de tradução, %d caracteres -> %s"
      % (arquivos, len(seg), rep, pend, sum(len(k) for k in seg), saida))
