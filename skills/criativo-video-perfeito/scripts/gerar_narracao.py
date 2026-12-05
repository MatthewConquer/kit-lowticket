# -*- coding: utf-8 -*-
"""Narração ElevenLabs V3 (mesmos parâmetros do gerar_narracao_elevenlabs.ps1), em Python para rodar no
Windows e no Linux.

    python gerar_narracao.py --texto "..." --saida narracao.mp3
    python gerar_narracao.py --arquivo copy.txt --saida narracao.mp3 [--voz ID] [--estabilidade 0.5]
                             [--similaridade 0.8] [--estilo 0.15] [--velocidade 1.0] [--modelo eleven_v3]
    python gerar_narracao.py --listar-vozes

Chave: variável ELEVENLABS_API_KEY (servidor: agentes.env); sem ela, no Windows, lê o segredo DPAPI
%USERPROFILE%\\.codex\\secrets\\elevenlabs_api_key.dpapi como o .ps1. A chave nunca é impressa.
"""
import argparse, io, json, os, subprocess, sys, urllib.request

if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
VOZ_PADRAO = "s3HcihgjJqNMQfwYBKLg"   # Voz Feminina - Adult Handbook


def chave():
    k = (os.environ.get("ELEVENLABS_API_KEY") or "").strip()
    if k: return k
    if os.name == "nt":
        p = os.path.join(os.environ.get("USERPROFILE", ""), ".codex", "secrets", "elevenlabs_api_key.dpapi")
        if os.path.exists(p):
            ps = ("$s=(Get-Content -Raw -LiteralPath '%s').Trim();$k=ConvertTo-SecureString -String $s;"
                  "$p=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($k);"
                  "try{[Runtime.InteropServices.Marshal]::PtrToStringBSTR($p)}finally{[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($p)}" % p.replace("'", "''"))
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True)
            if r.returncode == 0 and r.stdout.strip(): return r.stdout.strip()
    sys.exit("chave do ElevenLabs ausente: defina ELEVENLABS_API_KEY (ou o segredo DPAPI no Windows)")


def _req(url, k, dados=None):
    h = {"xi-api-key": k}
    if dados is not None: h["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(url, data=(json.dumps(dados).encode("utf-8") if dados is not None else None), headers=h)
    try:
        with urllib.request.urlopen(req, timeout=300) as r: return r.read()
    except urllib.error.HTTPError as ex:
        corpo = ex.read().decode("utf-8", "replace")[:600]
        sys.exit("ElevenLabs respondeu %s: %s" % (ex.code, corpo))


def gerar(texto, saida, voz=VOZ_PADRAO, modelo="eleven_v3", estabilidade=0.5, similaridade=0.8, estilo=0.15, velocidade=1.0):
    corpo = {"text": texto, "model_id": modelo,
             "voice_settings": {"stability": estabilidade, "similarity_boost": similaridade, "style": estilo, "use_speaker_boost": True, "speed": velocidade}}
    dados = _req("https://api.elevenlabs.io/v1/text-to-speech/%s?output_format=mp3_44100_128" % voz, chave(), corpo)
    os.makedirs(os.path.dirname(os.path.abspath(saida)) or ".", exist_ok=True)
    open(saida, "wb").write(dados)
    return saida


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--texto"); ap.add_argument("--arquivo"); ap.add_argument("--saida")
    ap.add_argument("--voz", default=VOZ_PADRAO); ap.add_argument("--modelo", default="eleven_v3")
    ap.add_argument("--estabilidade", type=float, default=0.5, choices=[0.0, 0.5, 1.0])
    ap.add_argument("--similaridade", type=float, default=0.8); ap.add_argument("--estilo", type=float, default=0.15)
    ap.add_argument("--velocidade", type=float, default=1.0); ap.add_argument("--listar-vozes", action="store_true")
    a = ap.parse_args()
    if a.listar_vozes:
        j = json.loads(_req("https://api.elevenlabs.io/v2/voices?page_size=100&include_total_count=false", chave()))
        for v in j.get("voices", []): print("%-40s %s  %s" % (v.get("name"), v.get("voice_id"), v.get("category", "")))
        return
    texto = a.texto if a.texto is not None else (io.open(a.arquivo, encoding="utf-8-sig").read() if a.arquivo else None)
    if not texto or not a.saida: ap.error("informe --texto ou --arquivo, e --saida")
    print(gerar(texto.strip(), a.saida, a.voz, a.modelo, a.estabilidade, a.similaridade, a.estilo, a.velocidade))


if __name__ == "__main__":
    main()
