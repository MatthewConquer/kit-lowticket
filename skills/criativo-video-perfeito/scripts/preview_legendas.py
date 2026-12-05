# -*- coding: utf-8 -*-
"""Imagem de amostra de cada modelo de legenda (para o operador escolher no painel).

    python preview_legendas.py <pasta de saída> [--estilo padrao] [--fundo caminho.jpg]

Gera <saida>/<estilo>.png (540x960) com um bloco de exemplo sobre um fundo (um quadro de take, se informado; senão cinza).
"""
import argparse, io, os, re, shutil, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ferramentas import ffmpeg, rodar
from gerar_legendas import CABECALHO_PADRAO, ESTILOS, montar_texto, ass_time
from renderizar import fonte

if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
EXEMPLO = [{"start": 0.0, "end": 0.3, "texto": "Você"}, {"start": 0.3, "end": 0.6, "texto": "ainda"}, {"start": 0.6, "end": 1.0, "texto": "estuda"},
           {"start": 1.0, "end": 1.2, "texto": "por"}, {"start": 1.2, "end": 1.8, "texto": "apostila"}, {"start": 1.8, "end": 2.3, "texto": "solta?"}]


def gerar(saida, estilo, fundo=None):
    est = ESTILOS[estilo]; ff = ffmpeg(); saida = os.path.abspath(saida); fundo = os.path.abspath(fundo) if fundo else None
    trabalho = tempfile.mkdtemp(prefix="legprev_"); nome_fonte = fonte(os.path.join(trabalho, "fonts"))
    modelo = CABECALHO_PADRAO.split("[Events]")[0].rstrip()   # o mesmo cabeçalho do gerar_legendas.py
    modelo = re.sub(r"^Style: Default,.*$", est["style"], modelo, flags=re.M)
    if nome_fonte != "Impact": modelo = re.sub(r"^(Style: [^,]*,)Impact,", r"\1%s," % nome_fonte, modelo, flags=re.M)
    alta = est.get("caixa_alta", True)
    if est["modo"] in ("palavra", "pop", "marca"): texto = montar_texto(EXEMPLO, {"apostila"}, est["chave"], ate=4, tags_atual=est.get("atual"), caixa_alta=alta)
    elif est["modo"] == "flash": texto = montar_texto([EXEMPLO[4]], {"apostila"}, est["chave"], caixa_alta=alta)
    else: texto = montar_texto(EXEMPLO, {"apostila"}, est["chave"], caixa_alta=alta, karaoke=(est["modo"] == "karaoke"))
    ass = modelo + "\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    ass += "Dialogue: 0,%s,%s,Default,,0,0,0,,%s\n" % (ass_time(0), ass_time(5), texto)   # sem a animação de entrada: quadro parado
    io.open(os.path.join(trabalho, "legendas.ass"), "w", encoding="utf-8-sig").write(ass)
    os.makedirs(saida, exist_ok=True); alvo = os.path.join(saida, estilo + ".png")
    antes = os.getcwd(); os.chdir(trabalho)
    try:
        if fundo and os.path.exists(fundo):
            rodar([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", fundo, "-frames:v", "1",
                   "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,subtitles='legendas.ass':fontsdir='fonts',scale=540:960", alvo], "preview " + estilo)
        else:
            rodar([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=0x3a3f47:s=1080x1920:d=1", "-frames:v", "1",
                   "-vf", "subtitles='legendas.ass':fontsdir='fonts',scale=540:960", alvo], "preview " + estilo)
    finally:
        os.chdir(antes); shutil.rmtree(trabalho, ignore_errors=True)
    return alvo


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("saida"); ap.add_argument("--estilo"); ap.add_argument("--fundo")
    a = ap.parse_args()
    for e in ([a.estilo] if a.estilo else sorted(ESTILOS)): print(gerar(a.saida, e, a.fundo))
