# -*- coding: utf-8 -*-
"""Relatório do MP4 final (passo 10 da skill): duração, 1080x1920, faixa de áudio, legendas, e os quadros
do início, meio e fim mais uma folha dos últimos 15 segundos. NÃO reprova: sai sempre com código 0.

    python validar.py final.mp4 [--referencia ignorado] [--legendas legendas.ass] [--saida <pasta>]

A comparação palavra por palavra com a narração saiu em 16/11/2026, com três casos medidos. Ela
comparava duas transcrições do Whisper do MESMO áudio e culpava o vídeo pela diferença, sem nunca
olhar o copy.txt. Num dos casos a própria referência ouviu "de cem" como "e sem" e o QA passou a
exigir do vídeo uma palavra que ninguém escreveu nem falou; noutro, a janela de 1,4 s do áudio do MP4
mostrou que a palavra "faltando" estava lá, e a passada no arquivo inteiro só a tinha fundido na
vizinha. Palavra perdida de verdade continua barrada onde isso pode acontecer: no passo `limpar`,
que confere o corte de respiros contra a transcrição de antes do corte.

Grava _qa.json e _qa.md (o relatório que o painel mostra) e quadros/ em --saida (padrão: pasta do MP4).
"""
import argparse, difflib, io, json, os, re, subprocess, sys, unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ferramentas import ffmpeg, rodar, sonda

if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
AQUI = Path(__file__).resolve().parent


def norm(t):
    t = unicodedata.normalize("NFD", t.lower()); t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^\w]", "", t)


def palavras(transcricao):
    d = json.load(io.open(transcricao, encoding="utf-8"))
    return [w["word"] for s in d["segments"] for w in s.get("words", []) if norm(w["word"])]


def transcrever(mp4, saida, idioma="pt"):
    subprocess.run([sys.executable, str(AQUI / "transcrever_audio.py"), mp4, saida, "--language", idioma], check=True, capture_output=True)
    return saida


def _juntar_numeros(ws):
    """"3 mil" (como está na copy) e "3.000" (como o transcritor escreve) são a mesma coisa: vira um token só."""
    out, i = [], 0
    while i < len(ws):
        w = ws[i]; n = norm(w)
        if i + 1 < len(ws) and n.isdigit() and norm(ws[i + 1]) in ("mil",):
            out.append(n + "000"); i += 2; continue
        if n.isdigit() and n.endswith("000") and len(n) > 3: out.append(n)   # "3.000" já normaliza para 3000
        else: out.append(w)
        i += 1
    return out


def comparar(ref, fin):
    """Palavra faltando de verdade = trecho da referência sem contrapartida no final (delete), ou trocado por algo que
    nem se parece (replace com pouca semelhança de letras). "placas" ouvido como "placa es" ou "mides el" como "mide ser"
    é ruído do transcritor: o áudio é o mesmo, a segmentação em palavras é que varia. Devolve (faltam, sobram, ratio)."""
    ref, fin = _juntar_numeros(ref), _juntar_numeros(fin)
    a, b = [norm(w) for w in ref], [norm(w) for w in fin]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False); faltam, sobram = [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "delete": faltam += ref[i1:i2]
        elif tag == "insert": sobram += fin[j1:j2]
        elif tag == "replace":
            sa, sb = "".join(a[i1:i2]), "".join(b[j1:j2])
            parecido = difflib.SequenceMatcher(a=sa, b=sb, autojunk=False).ratio()
            if parecido >= 0.75 and abs(len(sa) - len(sb)) <= max(3, len(sa) // 4): sobram += fin[j1:j2]   # ruído: mesmas letras, outra divisão
            else: faltam += ref[i1:i2]; sobram += fin[j1:j2]
    return faltam, sobram, sm.ratio()


def quadros(ff, mp4, dur, pasta):
    os.makedirs(pasta, exist_ok=True); out = []
    for nome, t in (("inicio", 0.5), ("meio", dur / 2), ("fim", max(0, dur - 1.0))):
        q = os.path.join(pasta, nome + ".jpg")
        rodar([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.2f" % t, "-i", mp4, "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "4", q], "quadro " + nome); out.append(q)
    ini = max(0, dur - 15); folha = os.path.join(pasta, "ultimos-15s.jpg")
    rodar([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.2f" % ini, "-i", mp4, "-t", "15", "-vf", "fps=1/1.5,scale=240:-2,tile=5x2", "-frames:v", "1", "-q:v", "4", folha], "folha dos últimos 15 s")
    out.append(folha)
    return out


def validar(mp4, referencia=None, legendas=None, saida=None, idioma="pt"):
    ff = ffmpeg(); saida = saida or os.path.dirname(os.path.abspath(mp4)); os.makedirs(saida, exist_ok=True)
    info = sonda(mp4); problemas = []
    if (info["largura"], info["altura"]) != (1080, 1920): problemas.append("resolução %dx%d (esperado 1080x1920)" % (info["largura"], info["altura"]))
    if not info["audio"]: problemas.append("sem faixa de áudio")
    # a transcrição do MP4 e a comparação com a narração saíram em 16/11/2026: ver o cabeçalho.
    qs = quadros(ff, mp4, info["duracao"], os.path.join(saida, "quadros"))
    leg = None
    if legendas and os.path.exists(legendas):
        txt = io.open(legendas, encoding="utf-8-sig").read()
        blocos = re.findall(r"^Dialogue:[^,]*,([^,]*),([^,]*),.*?,,(.*)$", txt, re.M)
        leg = {"blocos": len(blocos), "ultimo_fim": blocos[-1][1] if blocos else ""}
        fora = [b for b in blocos if len(re.sub(r"\{[^}]*\}", "", b[2]).replace("\\N", " ")) > 44]
        if fora: problemas.append("%d bloco(s) de legenda longos demais (podem sair da tela)" % len(fora))
    qa = {"ok": True, "problemas": [], "observacoes": problemas, "duracao": round(info["duracao"], 2), "largura": info["largura"], "altura": info["altura"], "fps": info["fps"],
          "legendas": leg,
          "quadros": [os.path.relpath(q, saida).replace("\\", "/") for q in qs]}
    json.dump(qa, io.open(os.path.join(saida, "_qa.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    md = [u"# QA do criativo", u"", u"**RELATÓRIO** (este passo não reprova criativo)", u"",
          u"- Duração: %.2f s · %dx%d · %s fps · áudio %s" % (info["duracao"], info["largura"], info["altura"], info["fps"], u"sim" if info["audio"] else u"não")]
    if leg: md.append(u"- Legendas: %d blocos, última termina em %s" % (leg["blocos"], leg["ultimo_fim"]))
    for p in problemas: md.append(u"- OBSERVAÇÃO: " + p)
    md += [u"", u"Quadros: " + u", ".join(qa["quadros"])]
    io.open(os.path.join(saida, "_qa.md"), "w", encoding="utf-8").write(u"\n".join(md) + u"\n")
    print(u"\n".join(md))
    return qa


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    # --referencia e aceito e ignorado desde 16/11/2026, para nao quebrar quem chama
    ap.add_argument("mp4"); ap.add_argument("--referencia"); ap.add_argument("--legendas"); ap.add_argument("--saida"); ap.add_argument("--idioma", default="pt")
    a = ap.parse_args()
    validar(a.mp4, a.referencia, a.legendas, a.saida, a.idioma)
    sys.exit(0)   # relatório, não portão: o que ele acha vai para o _qa.md e o operador decide


if __name__ == "__main__":
    main()
