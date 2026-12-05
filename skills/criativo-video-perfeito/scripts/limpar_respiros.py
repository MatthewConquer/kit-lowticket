"""Remove respiros e aperta pausas da narração usando as palavras como verdade.

Estratégia: transcreve o áudio com timestamps por palavra (faster-whisper) e
trata cada intervalo entre duas palavras consecutivas. Dentro do intervalo, a
palavra anterior decai até um mínimo de energia; tudo dali até o ataque da
palavra seguinte (respiro, clique, silêncio) é cortado e substituído por uma
pausa fixa, cujo tamanho depende da pontuação que fecha a palavra anterior.
Os respiros vivem justamente entre esse mínimo e o ataque, então saem junto.

O VAD não é usado: em vozes expressivas ele marca o respiro colado ao ataque
como fala, e nenhum critério de energia/espectro separa respiro de "s" final.

Uso:
    python limpar_respiros.py narracao.mp3 narracao_limpa.wav [--relatorio r.json]
        [--pausa-frase 150] [--pausa-virgula 80] [--pausa-outra 60]
        [--guarda-ms 25] [--fade-ms 6] [--model small] [--language pt]
        [--transcricao _tr_original.json]

Com --transcricao, as palavras saem desse arquivo em vez de um segundo whisper sobre o mesmo audio.
O passo `limpar` do fluxo ja transcreve o mp3 antes de chamar este script, e transcrever de novo aqui
custa o modelo inteiro outra vez, uma por tentativa de guarda, sem descobrir nada diferente.
"""

import argparse
import json
import os
import sys
import wave
from pathlib import Path

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ferramentas import whisper_pronto, opcoes_whisper
whisper_pronto()

from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio

TAXA = 44100
HOP = 441  # 10 ms
FRASE = ".!?:;…"
VIRGULA = ",—-"


def transcrever(caminho, modelo, idioma):
    m = WhisperModel(**opcoes_whisper(modelo))
    segs, _ = m.transcribe(caminho, language=idioma, beam_size=5, vad_filter=True, word_timestamps=True)
    palavras = []
    for s in segs:
        for w in s.words or []:
            palavras.append({"start": float(w.start), "end": float(w.end), "word": w.word.strip()})
    return palavras


def palavras_de_json(caminho):
    """Palavras com tempo tiradas de uma transcricao do transcrever_audio.py.

    Lista vazia quando o arquivo nao existe, nao e json ou nao tem palavras: quem chama cai para o
    whisper, porque cortar sem saber onde as palavras estao e justamente o jeito de comer palavra.
    A pontuacao fica como esta: pausa_para() le o ultimo caractere da palavra para decidir a pausa."""
    try:
        with open(caminho, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return []
    out = []
    for s in (d.get("segments") or []):
        for w in (s.get("words") or []):
            try:
                out.append({"start": float(w["start"]), "end": float(w["end"]), "word": (w.get("word") or "").strip()})
            except (KeyError, TypeError, ValueError):
                return []
    return out


def obter_palavras(entrada, modelo, idioma, transcricao=None):
    """As palavras que guiam o corte, da transcricao pronta do MESMO audio quando ela existe.

    O passo `limpar` transcreve o mp3 para _tr_original.json, que e a ponta de referencia da
    comparacao palavra por palavra. Este script trabalha sobre esse mesmo mp3, com o mesmo modelo e o
    mesmo idioma, entao a transcricao dele e essa. A transcricao da narracao LIMPA, que e a outra
    ponta da comparacao, continua sendo feita pelo passo a cada tentativa."""
    if transcricao:
        p = palavras_de_json(transcricao)
        if p:
            print("palavras: %d, lidas de %s (sem transcrever de novo)" % (len(p), transcricao))
            return p
        print("AVISO: %s nao trouxe palavras; transcrevendo o audio" % transcricao)
    return transcrever(entrada, modelo, idioma)


def envelope_db(audio):
    n = len(audio) // HOP
    q = audio[: n * HOP].reshape(n, HOP)
    db = 20 * np.log10(np.sqrt(np.mean(q * q, axis=1)) + 1e-9)
    # suaviza em 3 quadros (30 ms) para o mínimo não cair em ruído
    k = np.array([0.25, 0.5, 0.25])
    return np.convolve(db, k, mode="same")


SIBILANTES = ("s", "z", "x")


def termina_em_sibilante(palavra):
    return palavra.strip().rstrip(".,!?;:…—-\"'¿¡").lower().endswith(SIBILANTES)


def razao_hf(audio):
    """Fração da energia acima de 2 kHz por quadro de 10 ms (janela de 1024)."""
    n = len(audio) // HOP
    janela = np.hanning(1024).astype(np.float32)
    freqs = np.fft.rfftfreq(1024, 1 / TAXA)
    alto = freqs > 2000
    out = np.zeros(n, dtype=np.float32)
    for i in range(n):
        ini = max(0, i * HOP - 512)
        x = audio[ini : ini + 1024]
        if len(x) < 1024:
            x = np.pad(x, (0, 1024 - len(x)))
        S = np.abs(np.fft.rfft(x * janela)) ** 2
        tot = S.sum() + 1e-12
        out[i] = S[alto].sum() / tot
    return out


def fim_da_cauda(db, hf, i_ini, i_fim, palavra, piso_db=-55.0, queda_db=15.0):
    """Primeiro quadro, a partir do fim (Whisper) da palavra anterior, onde ela
    terminou de decair.

    Aceita o primeiro quadro abaixo do piso, ou o primeiro mínimo local que
    esteja pelo menos ``queda_db`` abaixo do pico visto desde i_ini (a energia
    voltar a subir depois desse ponto é respiro ou a próxima palavra).
    Se a palavra termina em sibilante (s, z, x), o corte não pode começar
    enquanto houver quadros ruidosos (hf > 0,4) acima de pico-35 dB: o "s"
    final é 20 dB mais fraco que a vogal e cria um mínimo local falso na
    transição ("segundos" -> "segundo").
    None se a energia nunca cai: não há o que cortar.

    Não use critério relativo ao pico da palavra inteira: sílaba final átona em
    português fica >14 dB abaixo da tônica e seria decepada (lixo -> li).
    """
    pico = -120.0
    sib = termina_em_sibilante(palavra)
    i = i_ini
    while i < i_fim - 1:
        pico = max(pico, db[i])
        achou = db[i] <= piso_db or (db[i] < db[i + 1] - 0.5 and db[i] <= pico - queda_db)
        if achou:
            if sib:
                # a sibilante pode começar 1-4 quadros depois do mínimo (transição)
                j = i
                while j < min(i + 5, i_fim - 1) and not (hf[j] > 0.4 and db[j] > pico - 35.0):
                    j += 1
                if j < i_fim - 1 and hf[j] > 0.4 and db[j] > pico - 35.0:
                    while j < i_fim - 1 and hf[j] > 0.4 and db[j] > pico - 35.0:
                        j += 1
                    i = j + 2  # pula a sibilante e uma guarda de 20 ms, segue procurando
                    continue
            return i
        i += 1
    return None


def ataque_da_palavra(db, i_busca_ini, i_busca_fim, queda_db=28.0):
    """Quadro onde a próxima palavra realmente começa.

    O Whisper costuma puxar o início da palavra para trás, englobando o respiro
    que a antecede. Aqui o ataque é achado pelo áudio, varrendo para a frente:
    o primeiro quadro que sobe acima de (pico da palavra - ``queda_db``).
    Respiro fica 30-45 dB abaixo do pico; uma consoante inicial fica bem menos.
    A varredura é para a frente de propósito: andar para trás a partir do pico
    esbarra no fechamento de oclusivas dentro da palavra (o "c" de termoColante)
    e decepa sílabas.
    """
    i_busca_fim = min(i_busca_fim, len(db) - 1)
    if i_busca_fim <= i_busca_ini:
        return None
    pico = float(np.max(db[i_busca_ini:i_busca_fim]))
    for i in range(i_busca_ini, i_busca_fim):
        if db[i] > pico - queda_db:
            return i
    return None


def pausa_para(palavra, frase, virgula, outra):
    fim = palavra.rstrip()[-1:] if palavra.strip() else ""
    if fim in FRASE:
        return frase
    if fim in VIRGULA:
        return virgula
    return outra


def gravar_wav(caminho, audio):
    pcm = (np.clip(audio, -1.0, 1.0) * 32767.0).astype(np.int16)
    estereo = np.repeat(pcm[:, None], 2, axis=1)
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(caminho), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(TAXA)
        w.writeframes(estereo.tobytes())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("entrada")
    p.add_argument("saida")
    p.add_argument("--relatorio")
    p.add_argument("--pausa-frase", type=int, default=150, help="ms após . ! ? : ;")
    p.add_argument("--pausa-virgula", type=int, default=80, help="ms após vírgula ou travessão")
    p.add_argument("--pausa-outra", type=int, default=60, help="ms entre palavras sem pontuação")
    p.add_argument("--guarda-ms", type=int, default=25, help="margem preservada antes do ataque da palavra seguinte")
    p.add_argument("--fade-ms", type=int, default=6, help="rampa nas bordas de cada corte")
    p.add_argument("--inicio-ms", type=int, default=60, help="silêncio mantido antes da primeira palavra")
    p.add_argument("--fim-ms", type=int, default=250, help="cauda mantida após a última palavra")
    p.add_argument("--model", default="small")
    p.add_argument("--language", default="pt")
    p.add_argument("--transcricao", help="json do transcrever_audio.py do MESMO audio; evita transcrever de novo")
    args = p.parse_args()

    palavras = obter_palavras(args.entrada, args.model, args.language, args.transcricao)
    if len(palavras) < 2:
        raise SystemExit("Transcrição sem palavras suficientes; nada foi alterado.")

    audio = decode_audio(args.entrada, sampling_rate=TAXA).astype(np.float32)
    db = envelope_db(audio)
    hf = razao_hf(audio)
    fade = int(TAXA * args.fade_ms / 1000)
    rampa = np.linspace(0.0, 1.0, fade, dtype=np.float32)
    guarda = args.guarda_ms / 1000

    def a_(t):
        return int(round(t * TAXA))

    partes = []
    cursor = 0
    cortes = []
    pulados = []

    # cabeça
    ini_primeira = palavras[0]["start"]
    if ini_primeira > args.inicio_ms / 1000 + 0.02:
        cursor = a_(ini_primeira - args.inicio_ms / 1000)
        cortes.append({"tipo": "inicio", "de": 0.0, "ate": round(ini_primeira - args.inicio_ms / 1000, 3)})

    for i in range(1, len(palavras)):
        ant, prox = palavras[i - 1], palavras[i]
        gap = prox["start"] - ant["end"]
        # Onde a próxima palavra realmente ataca (o Whisper engloba o respiro anterior).
        i_ataque = ataque_da_palavra(
            db,
            int(max(0.0, prox["start"] - 0.12) * TAXA / HOP),
            int(prox["end"] * TAXA / HOP),
        )
        if i_ataque is None:
            continue
        i_ini = int(ant["end"] * TAXA / HOP)
        i_fim = i_ataque - int(guarda * TAXA / HOP)
        if i_fim - i_ini < 3:
            continue
        k = fim_da_cauda(db, hf, i_ini, i_fim, ant["word"])
        if k is None:
            pulados.append({"apos": ant["word"], "antes": prox["word"], "gap_ms": round(gap * 1000), "motivo": "energia não cai"})
            continue
        t_corte_ini = k * HOP / TAXA
        t_corte_fim = i_fim * HOP / TAXA
        pausa = pausa_para(ant["word"], args.pausa_frase, args.pausa_virgula, args.pausa_outra) / 1000
        if t_corte_fim - t_corte_ini <= pausa + 0.04:
            pulados.append({"apos": ant["word"], "antes": prox["word"], "gap_ms": round(gap * 1000), "motivo": "já curto"})
            continue

        bloco = audio[cursor : a_(t_corte_ini)].copy()
        if len(bloco) >= fade:
            bloco[-fade:] *= rampa[::-1]
        partes.append(bloco)
        partes.append(np.zeros(int(pausa * TAXA), dtype=np.float32))
        cursor = a_(t_corte_fim)
        # rampa de entrada na próxima parte
        cabeca = audio[cursor : cursor + fade].copy()
        cabeca *= rampa[: len(cabeca)]
        partes.append(cabeca)
        cursor += len(cabeca)
        cortes.append(
            {
                "apos": ant["word"],
                "antes": prox["word"],
                "de": round(t_corte_ini, 3),
                "ate": round(t_corte_fim, 3),
                "removido_ms": round((t_corte_fim - t_corte_ini - pausa) * 1000),
                "pausa_ms": round(pausa * 1000),
            }
        )

    # cauda
    fim_ultima = palavras[-1]["end"]
    fim_total = len(audio) / TAXA
    corte_fim = min(fim_total, fim_ultima + args.fim_ms / 1000)
    bloco = audio[cursor : a_(corte_fim)].copy()
    if len(bloco) >= fade:
        bloco[-fade:] *= rampa[::-1]
    partes.append(bloco)
    if corte_fim < fim_total - 0.02:
        cortes.append({"tipo": "fim", "de": round(corte_fim, 3), "ate": round(fim_total, 3)})

    limpo = np.concatenate(partes)
    gravar_wav(args.saida, limpo)

    relatorio = {
        "entrada": str(Path(args.entrada).resolve()),
        "saida": str(Path(args.saida).resolve()),
        "duracao_original_s": round(fim_total, 3),
        "duracao_final_s": round(len(limpo) / TAXA, 3),
        "palavras": len(palavras),
        "cortes": cortes,
        "pulados": pulados,
        "parametros": vars(args),
    }
    if args.relatorio:
        Path(args.relatorio).write_text(json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")
    n_int = sum(1 for c in cortes if "apos" in c)
    print(f"palavras: {len(palavras)} | intervalos cortados: {n_int} | {fim_total:.2f}s -> {len(limpo) / TAXA:.2f}s")
    print(relatorio["saida"])


if __name__ == "__main__":
    main()
