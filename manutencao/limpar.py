# -*- coding: utf-8 -*-
"""Limpeza diária do que as CLIs deixam para trás no servidor. O que engorda não são as ofertas: é o ~/.codex, que
sozinho chega à casa das dezenas de GB entre sessions/, thread_history e generated_images — meça o seu com
`du -sh ~/.codex*` e compare com o que a sua partição tem de folga.

    python3 manutencao/limpar.py            apaga e imprime o que liberou
    python3 manutencao/limpar.py --ver      só mostra o que apagaria

Quantos dias de historico guardar depende do espaco que sobra (dias_efetivos): de APERTO_GB para cima guarda 30 dias
do Codex, 90 do claude -p e 30 das reprovadas; abaixo disso volta aos 2, 7 e 7 do padrao antigo. As variaveis
LIMPAR_DIAS_CODEX, LIMPAR_DIAS_CLAUDE e LIMPAR_DIAS_REPROVADAS vencem sempre, com o disco como estiver.

O que sai (nunca toca nas pastas das ofertas além das _reprovadas):
  ~/.codex*/sessions/**            rollouts das sessões, mais velhos que o prazo do Codex (nunca retomamos sessão do Codex)
  ~/.codex*/thread_history_*.sqlite  histórico de threads (recriado pelo Codex), quando nenhum codex está rodando
  ~/.codex*/generated_images/*     imagens já copiadas para saida/, mais velhas que o prazo do Codex
  ~/.claude*/projects/**/*.jsonl   transcrições das sessões do claude -p, mais velhas que o prazo do claude
  ofertas/**/saida/_reprovadas/    peças reprovadas na conferência, mais velhas que o prazo das reprovadas
"""
import glob, io, os, shutil, subprocess, sys, time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from motor import config

HOME = os.path.expanduser("~")
# Piso de espaco que tem de sobrar, abaixo do qual a limpeza volta aos prazos curtos. E uma escolha, nao uma
# medida: fica acima do pior caso de historico que ja vimos acumulado no ~/.codex, de modo que ele ainda caiba
# antes de o disco acabar. Meca o seu (`du -sh ~/.codex*`) e suba este numero se o seu historico passar dele.
APERTO_GB = 15
VARIAVEIS_DIAS = ("LIMPAR_DIAS_CODEX", "LIMPAR_DIAS_CLAUDE", "LIMPAR_DIAS_REPROVADAS")
OFERTAS = os.environ.get("OFERTAS_DIR") or os.path.join(HOME, "ofertas")
VER = "--ver" in sys.argv
liberado = 0


def dias_efetivos(livre_gb):
    u"""(codex, claude, reprovadas) conforme o espaco que sobra.

    Apagar historico e barato quando o disco aperta e caro quando nao aperta: o que sai e a unica pista de
    uma falha de dias atras. Com disco folgado a rodada diaria libera dezenas de MB e cobra dias de
    historico por isso, ou seja, paga por nada, e foi esse historico (a transcricao do claude -p e o
    rollout do Codex) que faltou para saber por que o DreamFace recusou um trabalho.

    Aperto e ESTRITAMENTE menos de APERTO_GB: exatamente no piso ainda e folga. Quem nao sabe o
    espaco (livre_gb devolve DESCONHECIDO_GB, 1e6) tambem cai em folga: sem leitura do disco, guarda.
    Fixado em tests/test_limpar.py.
    """
    if livre_gb < APERTO_GB:      # 15
        return 2, 7, 7            # os padroes velhos, que existem para o disco apertado
    return 30, 90, 30


def dias_da_rodada(livre=None, ambiente=None):
    u"""Os dias desta rodada: a variavel de ambiente, uma a uma, se existe; senao dias_efetivos(livre).

    As variaveis ja existiam antes de os dias dependerem do disco, e quem as pos no servico quer aquele
    prazo exato, com qualquer espaco livre. Sem `livre`, pergunta ao motor.config.livre_gb, que nunca
    levanta e ja tem teste (tests/test_espaco.py), pelo disco onde mora o historico: o HOME.
    """
    if ambiente is None: ambiente = os.environ
    if livre is None: livre = config.livre_gb(HOME)
    padrao = dias_efetivos(livre)
    return tuple(int(ambiente[v]) if v in ambiente else p for v, p in zip(VARIAVEIS_DIAS, padrao))


def _tamanho(p):
    if os.path.isfile(p): return os.path.getsize(p)
    t = 0
    for r, _, fs in os.walk(p):
        for f in fs:
            try: t += os.path.getsize(os.path.join(r, f))
            except OSError: pass
    return t


def apagar(p, motivo):
    global liberado
    t = _tamanho(p); liberado += t
    print(u"%s %6.1f MB  %s  (%s)" % ("veria" if VER else "apaga", t / 1e6, p, motivo))
    if VER: return
    try:
        if os.path.isdir(p) and not os.path.islink(p): shutil.rmtree(p, ignore_errors=True)
        else: os.remove(p)
    except OSError as ex:
        print("   falhou:", ex)


def mais_velho_que(p, dias):
    try: return time.time() - os.path.getmtime(p) > dias * 86400
    except OSError: return False


def codex_rodando():
    try: return subprocess.run(["pgrep", "-f", "codex exec"], capture_output=True).returncode == 0
    except Exception: return True


def main():
    u"""A limpeza. Ate 18/11/2026 isto rodava no import do modulo, e o tests/test_tudo_importa.py importa todo
    modulo de manutencao/: cada rodada da suite apagava historico de verdade do HOME de quem a rodava."""
    global liberado
    liberado = 0
    livre = config.livre_gb(HOME)
    dias_codex, dias_claude, dias_reprovadas = dias_da_rodada(livre)
    print(u"espaço livre %.1f GB: guarda sessões do Codex %d dias, transcrições do claude -p %d dias, reprovadas %d dias"
          % (livre, dias_codex, dias_claude, dias_reprovadas))

    for casa in sorted(glob.glob(os.path.join(HOME, ".codex*"))):
        for d in ("sessions",):
            for r, dirs, fs in os.walk(os.path.join(casa, d)):
                for f in fs:
                    p = os.path.join(r, f)
                    if mais_velho_que(p, dias_codex): apagar(p, "sessão do Codex com mais de %d dias" % dias_codex)
        gi = os.path.join(casa, "generated_images")
        if os.path.isdir(gi):
            for sub in os.listdir(gi):
                p = os.path.join(gi, sub)
                if os.path.isdir(p) and mais_velho_que(p, dias_codex): apagar(p, "imagens temporárias já copiadas")
        if not codex_rodando():
            for p in glob.glob(os.path.join(casa, "thread_history_*.sqlite*")):
                if _tamanho(p) > 200e6: apagar(p, "histórico de threads do Codex (recriado)")
        # pastas vazias que sobram em sessions/
        for r, dirs, fs in os.walk(os.path.join(casa, "sessions"), topdown=False):
            for d in dirs:
                p = os.path.join(r, d)
                try:
                    if not os.listdir(p) and not VER: os.rmdir(p)
                except OSError: pass

    for casa in sorted(glob.glob(os.path.join(HOME, ".claude*"))):
        pr = os.path.join(casa, "projects")
        if os.path.islink(pr) or not os.path.isdir(pr): continue
        for r, dirs, fs in os.walk(pr):
            for f in fs:
                p = os.path.join(r, f)
                if f.endswith(".jsonl") and mais_velho_que(p, dias_claude): apagar(p, "transcrição do claude -p com mais de %d dias" % dias_claude)

    for r, dirs, fs in os.walk(OFERTAS):
        if "_reprovadas" in dirs:
            p = os.path.join(r, "_reprovadas")
            if mais_velho_que(p, dias_reprovadas): apagar(p, "peças reprovadas na conferência")
            dirs.remove("_reprovadas")
        dirs[:] = [d for d in dirs if d not in ("node_modules", ".git")]

    print(u"%s: %.2f GB" % ("liberaria" if VER else "liberado", liberado / 1e9))


if __name__ == "__main__":
    main()
