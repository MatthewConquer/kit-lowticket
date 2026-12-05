# -*- coding: utf-8 -*-
"""Um passo da produção de um criativo (chamado pelo fluxo produzir-criativos / revisar-criativo):

    python3 criativo_passo.py <oferta_dir> <Criativos/NN-slug> <passo>

Passos (cada um pula o que já existe, para o ticket retomar de onde parou):
  inventario   takes.json + folha de contato, se algum take ainda não foi inventariado
  narracao     copy.txt -> narracao.mp3 (ElevenLabs V3, voz do meta.json)
  limpar       narracao.mp3 -> narracao_limpa.wav; transcreve original e limpa; compara palavra por palavra
               (se divergir, repete com --guarda-ms maior, até 3 vezes); transcricao.json é a da limpa
  legendas     transcricao.json + copy.txt (+ chaves.txt do Claude) -> legendas.ass
  renderizar   confere e completa a timeline.json (hdr pelo inventário, cobertura da narração), deixa o timeline.md em dia e renderiza final.mp4
  validar      relatório do final.mp4 (_qa.md/_qa.json, quadros/); não reprova, sai sempre 0
  entrega      linha no ENTREGA.md
"""
import hashlib, io, json, os, re, shutil, subprocess, sys, time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from construcao import criativos as C
from construcao import banco_ugc as B
from construcao import dreamface as D
from motor import semaforo

MAX_MIDIA = int(os.environ.get("MAX_MIDIA", "3"))   # passos de midia ao mesmo tempo. 2 foi medido e e
                                                    # pior: o trabalho e o mesmo e a fila so adia (lote
                                                    # de 3 renders: 557s com 3 vagas, 658s com 2). Quem
                                                    # paga a disputa e o numero de nucleos por encode.
PESADOS = ("inventario", "limpar", "renderizar", "validar", "lipsync")
PERFIL_DREAMFACE = os.environ.get("DREAMFACE_PERFIL", "/home/agentes/.dreamface-perfil")   # BASE: e o perfil da vaga 0
VAGAS_DREAMFACE = int(os.environ.get("VAGAS_DREAMFACE", "3"))
# Era 1, com o comentario "um Chromium por vez: o perfil persistente e unico". Era suposicao, e
# ela e FALSA: em 18/11 dois Chromium subiram no MESMO perfil ao mesmo tempo e os dois abriram,
# os dois logados, os dois leram a pagina. A conta do DreamFace tambem aceita trabalhos
# concorrentes sem esperar um terminar, e o cartao e achado por NOME (o nome do job carrega
# -t<N>.mp3), entao dois trabalhos na lista do site nao se confundem. Quem quiser voltar para 1
# precisa medir o contrario primeiro. O lip sync nao chama Claude nenhum: paralelizar ele nao
# custa token, so nucleo.
TETO_AUDIO = 180.0        # teto do proprio app DreamFace, medido em 16/11
FOLGA = 0.05              # meio quadro: 59,98 contra 60,00 e empate, nao e UGC curto

SC = C.SCRIPTS


def sh(*cmd, **kw):
    cmd = [sys.executable if c == "py" else c for c in cmd]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    sys.stdout.write((p.stdout or "")[-3000:]); sys.stderr.write((p.stderr or "")[-3000:])
    return p.returncode


def existe(p): return os.path.exists(p) and os.path.getsize(p) > 0


def p_inventario(od, cd):
    if C.inventariado(od): print("inventário em dia"); return 0
    if not C._videos(C.takes_dir(od)): print("não há takes em", C.takes_dir(od)); return 1
    return sh("py", os.path.join(SC, "folha_contato.py"), C.takes_dir(od), "--saida", C.inventario_dir(od))


def p_narracao(od, cd):
    if existe(os.path.join(cd, "narracao.mp3")): print("narração já existe"); return 0
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
    return sh("py", os.path.join(SC, "gerar_narracao.py"), "--arquivo", os.path.join(cd, "copy.txt"), "--saida", os.path.join(cd, "narracao.mp3"), "--voz", meta.get("voz") or C.VOZ_PADRAO)


def _acelerar(cd, wav, velocidade):
    """Velocidade da narração é tratamento nosso (ffmpeg atempo, tom preservado), nunca parâmetro do ElevenLabs.
    Grava o áudio em velocidade normal como narracao_limpa-1x.wav e deixa o acelerado em narracao_limpa.wav."""
    if abs(velocidade - 1.0) < 0.01: return 0
    base = os.path.join(cd, "narracao_limpa-1x.wav")
    if not existe(base): shutil.copy(wav, base)
    if sh(C.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-y", "-i", base, "-af", "atempo=%.3f" % velocidade, "-ar", "44100", wav): return 1
    print("narração acelerada %.2fx (atempo)" % velocidade); return 0


def _idioma(cd):
    return ((C._json(os.path.join(cd, "meta.json"), {}) or {}).get("idioma") or "pt")


def p_limpar(od, cd):
    mp3, wav, tr0, tr1 = (os.path.join(cd, x) for x in ("narracao.mp3", "narracao_limpa.wav", "_tr_original.json", "transcricao.json"))
    if existe(wav) and existe(tr1): print("narração limpa e transcrita"); return 0
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}; vel = float(meta.get("velocidade") or 1.0); lang = _idioma(cd)
    print("idioma da narração:", lang)
    if not existe(tr0) and sh("py", os.path.join(SC, "transcrever_audio.py"), mp3, tr0, "--language", lang): return 1
    ok = False
    for guarda in (25, 45, 70):
        if sh("py", os.path.join(SC, "limpar_respiros.py"), mp3, wav, "--relatorio", os.path.join(cd, "respiros.json"), "--guarda-ms", str(guarda), "--language", lang, "--transcricao", tr0): return 1
        if sh("py", os.path.join(SC, "transcrever_audio.py"), wav, tr1, "--language", lang): return 1
        if sh("py", os.path.join(SC, "comparar_transcricoes.py"), tr0, tr1) == 0: print("limpeza ok (guarda %d ms)" % guarda); ok = True; break
        print("divergiu com guarda %d ms; tentando maior" % guarda)
    if not ok:
        # a limpeza comeu palavra mesmo com guarda alta: fica com a narração original (a skill manda não entregar palavra faltando)
        shutil.copy(tr0, tr1)
        if sh(C.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-y", "-i", mp3, "-ar", "44100", "-ac", "1", wav): return 1
        print("AVISO: respiros não removidos (a limpeza perdia palavras); narração original usada")
    if vel > 1.0:
        # acelera e transcreve de novo: os tempos das legendas e dos cortes têm que ser os do áudio final
        if _acelerar(cd, wav, vel): return 1
        if sh("py", os.path.join(SC, "transcrever_audio.py"), wav, tr1, "--language", lang): return 1
        if sh("py", os.path.join(SC, "comparar_transcricoes.py"), tr0, tr1): print("AVISO: a transcrição do áudio acelerado divergiu da original; conferir a legenda no QA")
    return 0


def p_legendas(od, cd):
    ass = os.path.join(cd, "legendas.ass")
    chaves = C._ler(os.path.join(cd, "chaves.txt")).replace("\n", ",").strip(", ")
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}; o = meta.get("legenda_opts") or {}
    extra = []
    if o.get("posicao"): extra += ["--posicao", o["posicao"]]
    if o.get("tamanho") and str(o["tamanho"]) != "100": extra += ["--tamanho", str(o["tamanho"])]
    if o.get("caixa"): extra += ["--caixa", o["caixa"]]
    if o.get("destaque") == "fixa" and o.get("cor"): extra += ["--cor-chave", o["cor"]]
    elif o.get("destaque") == "alternar" and o.get("cores"): extra += ["--cores-alternar", o["cores"]]
    elif o.get("destaque") == "nenhum": extra += ["--sem-destaque"]
    # o ajuste fino de legenda, que a tela grava ao clicar numa palavra. So entra quando existe
    # e tem item: criativo que ninguem ajustou produz o comando de sempre, e e isso que mantem o
    # .ass dos criativos antigos byte a byte igual.
    #
    # Medido em 18/11/2026: a flag --ajustes nasceu no gerador e o editor passou a gravar o
    # arquivo no mesmo dia, mas ninguem ligou os dois. O operador clicava na palavra, escolhia a
    # cor, via a confirmacao, o render rodava os 500 s e o video saia sem a cor. Nenhum erro em
    # lugar nenhum, porque do ponto de vista de cada peca estava tudo certo.
    #
    # Arquivo meio escrito nao derruba o passo: legenda custa 1 s dentro de um render de 500 s,
    # e perder o render inteiro por causa de um JSON quebrado seria o troco errado.
    aj = os.path.join(cd, "legenda_ajustes.json")
    try:
        d = C._json(aj, None)
        itens = (d.get("ajustes") if isinstance(d, dict) else d) or []
    except Exception:
        itens = []
    if itens:
        extra += ["--ajustes", aj]
    for k, flag in (("cor_texto", "--cor-texto"), ("cor_contorno", "--cor-contorno"), ("cor_sombra", "--cor-sombra"), ("cor_marca", "--cor-marca")):
        if o.get(k): extra += [flag, o[k]]
    return sh("py", os.path.join(SC, "gerar_legendas.py"), os.path.join(cd, "transcricao.json"), os.path.join(cd, "copy.txt"), ass, "--chaves", chaves, "--estilo", meta.get("legenda") or "padrao", *extra)


def _duracao_narracao(cd):
    tr = C._json(os.path.join(cd, "transcricao.json"), {}) or {}
    ws = [w for s in tr.get("segments", []) for w in s.get("words", [])]
    return max(float(tr.get("duration") or 0), float(ws[-1]["end"]) if ws else 0)


def _renderizar_modulo():
    """O módulo renderizar.py, que mora no repositório das skills, ou None.

    O catálogo de transições e a compensação da duração são DELE: ele é quem monta o comando do
    ffmpeg, e `xfade` só pode acontecer na emenda dos clipes. Reimplementar a lista aqui faria o
    cálculo aceitar um tipo que o render recusa, ou o contrário, que é pior que não conferir.

    Import tolerante porque o passo tem de continuar rodando com o repositório das skills fora do
    lugar: aí a conferência fina das transições fica para o próprio render, que reprova do mesmo
    jeito, só mais tarde e depois de gastar os clipes."""
    try:
        if SC not in sys.path: sys.path.insert(0, SC)
        import renderizar
        return renderizar
    except Exception:
        return None


def conferir_timeline(od, cd):
    """hdr pelo inventário; start/duration dentro do take; as transições; soma cobre a narração (estica o último trecho se der)."""
    tlp = os.path.join(cd, "timeline.json"); tl = C._json(tlp)
    if not tl:
        # O agente grava casamento.json: qual take sustenta qual frase, que e o julgamento dele. A conta
        # e nossa (duracao pelos tempos das palavras, limites do take, cobertura da narracao, repeticao
        # so para a frente), porque conta ele erra e o passo voltava para refazer com tudo carregado de
        # novo. Timeline que ja existe manda: e por ela que a revisao pontual troca um take sem agente.
        cas = C._json(os.path.join(cd, "casamento.json"))
        if cas:
            from construcao import timeline_calc as TC
            tl, erros_cas = TC.montar(cas, C._json(os.path.join(cd, "transcricao.json"), {}) or {}, C.takes(od))
            if erros_cas:
                for x in erros_cas: print("CASAMENTO:", x)
                return False
            # Nao grava aqui: quem grava e o fim desta funcao, depois do hook, dos limites do take,
            # da cobertura e da repeticao. Gravar antes deixava uma timeline INTEIRA mas nao conferida
            # no disco quando qualquer dessas conferencias reprovava, e como o casamento so e lido
            # quando a timeline nao existe, o agente podia corrigir o casamento para sempre sem que
            # ninguem lesse. Achado da revisao de 08/11/2026, reproduzido.
            print("timeline calculada do casamento.json: %d trechos" % len(tl["segments"]))
    if not tl or not tl.get("segments"): print("timeline.json ausente ou sem segmentos"); return False
    inv = {t["path"]: t for t in C.takes(od)}; erros = []
    hook = (C._json(os.path.join(cd, "meta.json"), {}) or {}).get("hook_take")
    if hook and hook in inv and tl["segments"] and tl["segments"][0].get("path") != hook:
        # O operador escolheu o take do hook: ele abre o vídeo. Só o PRIMEIRO trecho troca de take, e a
        # duração dele não se mexe.
        #
        # Até 08/11/2026 este bloco fazia `insert(0, pop(k))` quando o agente já tinha usado o hook
        # noutro trecho: trazia aquele trecho para a frente levando a duração junto. A duração sai dos
        # tempos das palavras, então mover trecho de lugar faz os trechos 1 até k cobrirem OUTRAS
        # palavras, e o corte cai no lugar certo com a imagem errada. É a falha de casamento que o
        # prompt da timeline gasta meia página combatendo, feita pelo código depois de o agente ter
        # acertado. Achado da revisão de 08/11/2026.
        #
        # Se o agente já usava o hook noutro trecho, ele continua lá: vira repetição do mesmo take, e
        # a regra de só andar para a frente (mais abaixo) recusa em voz alta se as duas janelas se
        # atropelarem, em vez de o código remendar em silêncio. O prompt já manda o agente abrir com
        # o hook quando ele está escolhido, então isso é o caso raro, não o comum.
        tl["segments"][0] = dict(tl["segments"][0], path=hook, start=0.2)
        print("hook: o primeiro trecho passa a ser %s" % hook)
    for i, s in enumerate(tl["segments"], 1):
        t = inv.get(s.get("path"))
        if not t: erros.append("trecho %d: take %s não existe" % (i, s.get("path"))); continue
        s["hdr"] = bool(t.get("hdr")); s["start"] = round(max(0.0, float(s.get("start") or 0)), 2); s["duration"] = round(float(s.get("duration") or 0), 2)
        if s["duration"] <= 0: erros.append("trecho %d: duração zero" % i)
        if t.get("duracao") and s["start"] + s["duration"] > float(t["duracao"]) + 0.05:
            novo_ini = max(0.0, float(t["duracao"]) - s["duration"])
            if novo_ini + s["duration"] <= float(t["duracao"]) + 0.05: s["start"] = round(novo_ini, 2); print("trecho %d: início ajustado para %.2f (take de %.2f s)" % (i, s["start"], t["duracao"]))
            else: erros.append("trecho %d: %s tem %.1f s, pediu %.1f s" % (i, s["path"], t["duracao"], s["duration"]))
    # As transições são conferidas AQUI, antes de o render gastar um clipe: tipo desconhecido, par
    # que não é vizinho, duas para a mesma junta, transição tão longa quanto o bloco. A lista de
    # verdade é do renderizar.py (ver `_renderizar_modulo`).
    #
    # E o material a mais que o cruzamento come sai do RABO do bloco anterior
    # (renderizar.segs_efetivos): é aqui que se sabe quanto o take tem, porque o render não lê o
    # inventário. Sem esta conferência o ffmpeg entrega um clipe CURTO sem erro nenhum, o offset do
    # xfade da junta seguinte sai do lugar e ninguém descobre por que o vídeo encurtou.
    RM = _renderizar_modulo()
    if RM is not None and tl.get("transicoes"):
        xf, erros_t = RM.conferir_transicoes(tl["segments"], tl["transicoes"])
        erros += erros_t
        if not erros_t:
            for i, (nom, efe) in enumerate(zip(tl["segments"],
                                               RM.segs_efetivos(tl["segments"], xf)), 1):
                rabo = round(efe["duration"] - nom["duration"], 2)
                tk = inv.get(nom.get("path")) or {}
                if rabo and tk.get("duracao") and \
                        nom["start"] + efe["duration"] > float(tk["duracao"]) + 0.05:
                    erros.append("trecho %d: a transição depois dele pede %.2f s a mais no fim e %s "
                                 "tem %.1f s, para um trecho que iria de %.2f s a %.2f s"
                                 % (i, rabo, nom["path"], tk["duracao"], nom["start"],
                                    nom["start"] + efe["duration"]))
    # Um take pode repetir, desde que em OUTRO pedaço dele: a mesma janela duas vezes é a mesma imagem
    # duas vezes, que é a monotonia que a regra de não repetir existia para evitar. O que sobra de
    # julgamento (um plano parado dá duas janelas quase iguais) fica no prompt, porque nenhuma conta
    # pega isso. Regra do operador, 08/10/2026: a ficha certa vale mais que a variedade.
    janelas = {}
    for i, s in enumerate(tl["segments"], 1):
        p = (s.get("path") or "").lower(); a = s["start"]; b = s["start"] + s["duration"]
        ant = janelas.get(p)
        if ant and a < ant[-1][2] - 0.01:
            # Um take é uma demonstração que anda: a caneta desce pela folha, a mão vira a página. Ler
            # os pedaços fora de ordem desmonta o que a demonstração mostra, e foi o que o operador viu
            # (08/10/2026: os seis takes repetidos voltavam para trás). Exigir ordem já proíbe
            # sobrepor, então é uma regra só em vez de duas.
            erros.append("trecho %d volta para trás em %s: começa em %.1f s e o trecho %d já tinha ido "
                         "até %.1f s. Os pedaços do mesmo take entram em ordem."
                         % (i, s.get("path"), a, ant[-1][0], ant[-1][2]))
        janelas.setdefault(p, []).append((i, a, b))
    if any(len(v) > 1 for v in janelas.values()):
        # O guarda do renderizar barra repetição não declarada; quem sabe se ela existe é quem contou.
        tl["allow_repeats"] = True
    # A soma é das durações NOMINAIS, e continua sendo mesmo com transição que cruza imagem: o
    # `xfade` come a duração dele de cada lado E o render devolve a mesma quantidade no rabo dos
    # blocos, então o programa sai com exatamente esta soma (renderizar.segs_efetivos). O ÚLTIMO
    # bloco nunca cresce, porque não há junta depois dele: o esticão abaixo segue valendo letra por
    # letra, e é ele que garante que a legenda não aponte para depois do fim da imagem.
    narr = _duracao_narracao(cd); soma = sum(s["duration"] for s in tl["segments"])
    if narr and soma < narr:
        ult = tl["segments"][-1]; t = inv.get(ult["path"]) or {}; folga = float(t.get("duracao") or 0) - ult["start"] - ult["duration"]
        falta = narr - soma + 0.3
        if folga >= falta: ult["duration"] = round(ult["duration"] + falta, 2); print("último trecho esticado em %.2f s para cobrir a narração" % falta)
        else: erros.append("os trechos somam %.1f s e a narração tem %.1f s" % (soma, narr))
    if tl.get("fade_start") is None and narr: tl["fade_start"] = round(narr - 0.4, 2); tl["fade_duration"] = 0.4
    if erros:
        for x in erros: print("TIMELINE:", x)
        return False
    C._salvar(tlp, tl); return True


# O timeline.md e escrito UMA vez, pelo agente do passo `timeline`, e e o documento que o humano le
# para saber qual take esta em qual trecho. Ninguem o escrevia de novo. Medido em 18/11/2026, na
# primeira vez que a troca de take rodou ao vivo (criativo 90-fase0-trocar-take, dois tickets, trechos
# 1 e 13): o timeline.json e o video passaram a usar 7675034676213452033.mp4 e 7337430196011715845.mp4,
# e o timeline.md seguiu dizendo IMG_3932.MOV e IMG_3940.MOV. Pior: o mesmo arquivo listava aqueles
# dois takes em "Takes descartados", ou seja, afirmava o contrario do que o video mostra.
#
# Escolha: REGERAR, e nao so marcar como obsoleto. Um aviso no alto de uma tabela errada deixa o
# humano lendo a tabela errada. A tabela de trechos (tempo, fala, take, janela) e funcao pura do
# timeline.json mais a transcricao, entao o sistema a escreve sem agente e sem token. O que NAO da
# para regerar e a razao de escolha de cada take, que e julgamento do agente: por isso o texto dele
# fica guardado inteiro em timeline-agente.md (uma vez, o original), e o timeline.md novo diz isso no
# alto em vez de fingir que a razao antiga vale para o take novo.
#
# Quando: o carimbo na ultima linha guarda a assinatura (take, inicio e duracao de cada trecho) do
# timeline.json que o documento descreve. Assinatura diferente da de agora = o json mudou, e o
# documento e regerado. So esses tres campos, e nao o arquivo inteiro, porque o conferir_timeline
# grava hdr, fade e allow_repeats por cima a cada render, e isso nao muda o que o humano le. Texto
# sem carimbo e o do agente ainda intocado (producao: o json sai do casamento dele e o documento
# descreve exatamente isso, entao so se carimba) OU o de um criativo anterior a este conserto: se a
# revisao dele mexeu em algo alem da legenda, e regerado; na duvida regera, porque o regerado nunca
# mente. Quem chama e o p_renderizar, o passo que roda em TODA revisao, logo depois do
# conferir_timeline: ali o json esta final e o video vai ser feito dele.
RX_CARIMBO = re.compile(u"^<!-- timeline\\.json: ([0-9a-f]{12})(, regerada)? -->[ \\t]*$", re.M)


def _assinatura_timeline(tl):
    cortes = [[s.get("path"), round(float(s.get("start") or 0), 2), round(float(s.get("duration") or 0), 2)]
              for s in tl.get("segments") or []]
    return hashlib.sha1(json.dumps(cortes, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def _v(x): return (u"%.2f" % x).replace(u".", u",")


def _fala_do_trecho(tr, ini, fim):
    u"""Palavras da transcricao que caem no intervalo do trecho (a mesma regra da tela do painel)."""
    ws = [w["word"] for s in (tr or {}).get("segments", []) for w in s.get("words", []) if ini - 0.05 <= float(w["start"]) < fim]
    return u" ".join(ws).replace(u"|", u"/")     # a coluna e entre barras: uma barra na fala viraria coluna a mais


def _nota_do_trecho(meta, n, path):
    for r in reversed(meta.get("revisoes") or []):
        if r.get("tipo") == "take" and r.get("trecho") == n and r.get("para") == path:
            return u"Trocado na revisão %s (%s): era %s" % (r.get("k"), r.get("quando") or u"sem data", r.get("de"))
    return u""


def _timeline_md_gerada(cd, tl, meta, assinatura):
    tr = C._json(os.path.join(cd, "transcricao.json"), {}) or {}
    saida = [u"# Timeline: %s" % (meta.get("nome") or os.path.basename(cd)), u"",
             u"Gerada pelo sistema em %s a partir do timeline.json, que mudou depois que o agente escreveu este documento: "
             u"o que está abaixo é o vídeo atual. O texto original do agente, com a razão de cada escolha dele, está em "
             u"timeline-agente.md e vale só para o casamento original, não para os takes que a coluna Nota marca como trocados."
             % time.strftime("%Y-%m-%d %H:%M"), u"",
             u"| # | Trecho | Texto narrado | Take (início → fim no take) | Nota |",
             u"|---|-------|---------------|-----------------------------|------|"]
    t0 = 0.0
    for i, s in enumerate(tl.get("segments") or [], 1):
        dur = float(s.get("duration") or 0); ini = float(s.get("start") or 0); fala = _fala_do_trecho(tr, t0, t0 + dur)
        saida.append(u"| %d | %s–%s | %s | %s (%s → %s) | %s |"
                     % (i, _v(t0), _v(t0 + dur), (u'"%s"' % fala) if fala else u"", s.get("path"), _v(ini), _v(ini + dur),
                        _nota_do_trecho(meta, i, s.get("path")).replace(u"|", u"/")))
        t0 += dur
    return u"\n".join(saida) + u"\n\n<!-- timeline.json: %s, regerada -->\n" % assinatura


def sincronizar_timeline_md(cd):
    u"""Deixa o timeline.md dizendo o que o timeline.json diz. Devolve o que fez, para o log e para o teste:
    "sem timeline.md", "em dia", "carimbada" ou "regerada". Nunca cria um timeline.md que nao existia."""
    mdp = os.path.join(cd, "timeline.md"); tl = C._json(os.path.join(cd, "timeline.json"))
    if not os.path.exists(mdp) or not (tl or {}).get("segments"): return u"sem timeline.md"
    assinatura = _assinatura_timeline(tl); atual = C._ler(mdp); carimbo = RX_CARIMBO.search(atual)
    if carimbo and carimbo.group(1) == assinatura: return u"em dia"
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
    if not carimbo and not any(r.get("tipo") != "legenda" for r in meta.get("revisoes") or []):
        with io.open(mdp, "w", encoding="utf-8") as f: f.write(atual.rstrip(u"\n") + u"\n\n<!-- timeline.json: %s -->\n" % assinatura)
        return u"carimbada"
    do_agente = os.path.join(cd, "timeline-agente.md")
    if not (carimbo and carimbo.group(2)) and not os.path.exists(do_agente):
        # o original do agente, sem o carimbo que o sistema pos nele, uma vez: a segunda regeracao nao o sobrescreve
        with io.open(do_agente, "w", encoding="utf-8") as f: f.write(RX_CARIMBO.sub(u"", atual).rstrip(u"\n") + u"\n")
    with io.open(mdp, "w", encoding="utf-8") as f: f.write(_timeline_md_gerada(cd, tl, meta, assinatura))
    return u"regerada"


PASTA_CACHE_RENDER = "_cache"   # o mesmo nome do renderizar.PASTA_CACHE, que e a fonte da verdade
                                # (travado em tests/test_render_cache.py)


def _enxugar_render(cd):
    u"""Apaga o _render/ MENOS o cache de clipes.

    O _render de uma tentativa anterior nao serve para nada e ficou grande: medido em 18/11/2026
    no criativo de referencia (13 blocos, 74,3 s), a pasta deu 1073 MiB. Quem apagava era o
    p_validar, que nao roda quando o render falha, entao sem uma limpeza aqui cada falha deixava
    um giga para tras.

    O que mudou e que 476 MiB daquele giga sao os clipes de bloco, e eles nao sao lixo: sao o
    cache que faz uma revisao recodificar um bloco em vez dos treze. Apagar o _render inteiro no
    COMECO (aqui) e no FIM (p_validar) era o que fazia trocar um take de 6 s custar um render
    inteiro: 251 s e 258 s nas duas primeiras revisoes que o fluxo rodou, 96% disso em render.

    O resto do _render continua indo embora, e e a maior parte: o concat sem audio (499 MiB), o
    resultado.mp4 (110 MiB, copia do final.mp4), o pcm da narracao (13 MiB), as fontes e os PNGs
    do formato. Desses, o render ja apaga os dois maiores sozinho quando termina bem; esta funcao
    e o que varre o que ficou de um render que morreu no meio."""
    r = os.path.join(cd, "_render")
    if not os.path.isdir(r): return
    for n in os.listdir(r):
        if n == PASTA_CACHE_RENDER: continue
        p = os.path.join(r, n)
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
        else:
            try: os.remove(p)
            except OSError: pass


def p_renderizar(od, cd):
    _enxugar_render(cd)
    if not conferir_timeline(od, cd): return 1
    # um documento que nao se regera nao pode reprovar 250 s de ffmpeg que ainda nem comecaram
    try: print("timeline.md: " + sincronizar_timeline_md(cd))
    except Exception as ex: print("AVISO: nao consegui deixar o timeline.md em dia (%s); o render segue" % ex)
    # formato e elementos (caixinha, tela verde, tela dividida, chip): composição gerada a partir do meta.json
    from construcao import formatos as F
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
    comp_p = os.path.join(cd, "_composicao.json")
    try:
        comp = F.montar(od, cd, meta, os.path.join(cd, "_render", "formato"))
        json.dump(comp, io.open(comp_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("formato %s: %d camada(s), hook até %.2f s" % ((meta.get("formato") or {}).get("tipo") or "inteiro", len(comp["camadas"]), comp["hook_fim"]))
    except Exception as ex:
        print("composição falhou (renderizando sem formato):", ex); comp_p = None
    extra = ["--composicao", comp_p] if comp_p else []
    # AGENTES_RAIZ: o renderizar.py mora no repositorio skills, fora deste repo, e precisa achar
    # a construcao.edicao para assinar os blocos do cache com a MESMA assinatura do documento de
    # edicao. Sem isto ele roda sem cache (e recodifica tudo, como antes de 18/11/2026) porque o
    # cwd do despachante nao e garantia nenhuma de onde o repo esta.
    return sh("py", os.path.join(SC, "renderizar.py"), "--takes", C.takes_dir(od), "--timeline", os.path.join(cd, "timeline.json"), "--narracao", os.path.join(cd, "narracao_limpa.wav"),
              "--legendas", os.path.join(cd, "legendas.ass"), "--saida", os.path.join(cd, "final.mp4"), "--trabalho", os.path.join(cd, "_render"), *extra,
              env=dict(os.environ, AGENTES_RAIZ=RAIZ))


def p_validar(od, cd):
    rc = sh("py", os.path.join(SC, "validar.py"), os.path.join(cd, "final.mp4"), "--referencia", os.path.join(cd, "transcricao.json"), "--legendas", os.path.join(cd, "legendas.ass"), "--saida", cd, "--idioma", _idioma(cd))
    # guarda o cache de clipes e joga o resto fora: o proximo render do mesmo criativo recodifica
    # so o bloco que a revisao mexeu. Era aqui que o cache morria todo dia.
    _enxugar_render(cd)
    return rc


def _dur(caminho):
    p = subprocess.run([u"ffprobe", u"-v", u"error", u"-show_entries", u"format=duration",
                        u"-of", u"csv=p=0", caminho],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        return float((p.stdout or u"").strip())
    except ValueError:
        return 0.0


def conferir_par(ugc_s, audio_s):
    u"""Vazio quando o par serve; senao a queixa pronta para o operador ler no painel.

    A saida do DreamFace segue a duracao do AUDIO, e o que acontece quando o audio passa do video nao
    foi testado. Em vez de apostar, o par e recusado: 26 dos 50 UGC tem menos de 59,5 s e o mais curto
    tem 21,6 s, entao narracao de 40 s ja descarta parte do banco.

    Duracao zero e RECUSA, nao aprovacao: o ffprobe devolve 0.0 para arquivo truncado ou sem stream, e
    com zero tanto o teto de 180 s quanto a regra do UGC curto ficariam sem efeito.
    """
    if ugc_s <= 0 or audio_s <= 0:
        return u"não consegui medir a duração (UGC %.1f s, narração %.1f s): arquivo truncado?" % (ugc_s, audio_s)
    if audio_s > TETO_AUDIO:
        return u"narração de %.1f s passa do teto de %d s do DreamFace" % (audio_s, int(TETO_AUDIO))
    if ugc_s + FOLGA < audio_s:
        return (u"UGC curto demais: %.1f s de vídeo para %.1f s de narração" % (ugc_s, audio_s)).replace(u".", u",")
    return u""


def nome_do_job(od, cd, tentativa):
    u"""O nome do arquivo de audio, que e a chave que acha o cartao em /creation.

    Leva oferta E criativo porque e isso que o torna unico entre criativos, e leva TENTATIVA porque e
    isso que o torna unico no tempo: com nome repetido, a primeira volta do laco de espera acha o
    cartao PRONTO da tentativa anterior, baixa a narracao velha e devolve rc 0. Falha silenciosa.
    """
    return u"ugc-%s-%s-t%d.mp3" % (os.path.basename(od.rstrip(u"/")),
                                   os.path.basename(cd.rstrip(u"/")), int(tentativa))


def _tentativa(cd):
    u"""Qual tentativa esta e, lendo o _lipsync.json que a anterior deixou."""
    d = C._json(os.path.join(cd, "_lipsync.json"), {}) or {}
    try:
        return int(d.get("tentativa") or 0) + 1
    except (TypeError, ValueError):
        return 1


class _BloqueioIndisponivel(Exception):
    u"""Marcador: nunca é levantada por ninguém.

    O driver é de outro agente e `D.TrabalhoBloqueado` pode ainda não existir no momento em que este
    passo roda. Sem um marcador, o `except` do bloqueio quebraria o módulo inteiro no import (e com
    ele os outros sete passos) só porque a exceção não chegou. Com o marcador, o `except` existe e
    não casa com nada até o driver exportar a classe de verdade.
    """


def _bloqueado():
    u"""A classe do bloqueio de conteúdo, pelo contrato do driver.

    Resolvida na hora da exceção, e não no import, para que o passo passe a tratar o bloqueio no
    instante em que o driver ganhar a classe, sem tocar neste arquivo de novo.
    """
    return getattr(D, u"TrabalhoBloqueado", _BloqueioIndisponivel)


def _gravar_diario(cd, dados):
    u"""O _lipsync.json: o diário do passo, que é o que o operador e o agente auditor leem depois.

    Guarda a resolucao que saiu, que e o dado do agente auditor e a justificativa de nao reescalonar.
    """
    try:
        with io.open(os.path.join(cd, u"_lipsync.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(dados, ensure_ascii=False, indent=1))
    except OSError as ex:
        print(u"não consegui gravar o _lipsync.json:", ex)


def perfil_da_vaga(i):
    u"""O diretorio de perfil do Chromium da vaga i do semaforo "dreamface".

    A vaga 0 e o PERFIL_DREAMFACE de hoje, que JA ESTA LOGADO: a primeira vaga nunca precisa de
    nada, e e por isso que o sufixo comeca na vaga 1. Dois Chromium no mesmo perfil abrem (medido
    em 18/11), mas duas escritas no mesmo perfil persistente podem corromper a sessao com o
    tempo, e um diretorio por vaga custa nada."""
    i = int(i)
    return PERFIL_DREAMFACE if i == 0 else u"%s-%d" % (PERFIL_DREAMFACE, i)


def queixa_do_perfil(perfil, i):
    u"""Vazia quando a vaga pode abrir o navegador; a mensagem do operador quando nao pode.

    Perfil novo nasce DESLOGADO, e o agente nao loga sozinho nem mexe no perfil que ja existe:
    sem o diretorio da vaga, o passo falha dizendo qual diretorio precisa de login manual. A vaga
    0 nao e conferida: o perfil dela e o do operador, e quem diz se a sessao caiu e a
    SessaoExpirada do driver."""
    if int(i) == 0 or os.path.isdir(perfil):
        return u""
    return (u"o perfil do DreamFace da vaga %d nao existe: %s. Abra o Chromium nesse diretorio pelo "
            u"VNC, logue na conta e retome o ticket (o agente nao loga sozinho)." % (int(i), perfil))


def indice_da_vaga(vaga):
    u"""O numero da vaga que o semaforo entregou: os arquivos dele sao vaga-0, vaga-1, ...

    Sem lock (nunca deve acontecer) cai na 0, que e o perfil logado: errar para o lado de um
    perfil que funciona e melhor do que errar para o lado de um que precisa de login."""
    try:
        return int(os.path.basename(vaga.lock).rsplit("-", 1)[1])
    except Exception:
        return 0


def p_lipsync(od, cd):
    saida = os.path.join(cd, u"ugc.mp4")
    if existe(saida):
        print(u"ugc.mp4 já existe"); return 0

    bruto = os.path.join(cd, u"_ugc_bruto.mp4")
    mp3 = [u""]     # so sabido depois do nome do job; lista para o limpar() ver o valor de agora
    registro = []
    # A tentativa ja gravada MENOS o que esta volta ainda nao tentou: uma recusa de par nao abre
    # navegador nem cria cartao, entao nao pode queimar numero de tentativa.
    diario = {u"ugc": None, u"job": u"", u"tentativa": max(0, _tentativa(cd) - 1),
              u"largura": 0, u"altura": 0, u"erro": u"", u"passos": registro}

    def limpar():
        for lixo in (bruto, mp3[0]):
            if not lixo:
                continue
            try: os.remove(lixo)
            except OSError: pass

    def falhar(msg):
        u"""Toda falha sai por aqui: a razao impressa, o lixo apagado e o diario gravado.

        As tres coisas juntas porque e exatamente a combinacao que a retomada exige: sem o diario
        ela le o _lipsync.json de OUTRA tentativa e acredita nele, e sem a limpeza ela acha um
        _ugc_bruto.mp4 ou um mp3 pela metade e mede, muxa e entrega sobra de outra volta.
        """
        diario[u"erro"] = msg
        print(msg)
        limpar()
        _gravar_diario(cd, diario)
        return 1

    meta = C._json(os.path.join(cd, u"meta.json"), {}) or {}
    nome_ugc = meta.get(u"ugc")
    diario[u"ugc"] = nome_ugc
    if not nome_ugc:
        return falhar(u"o meta.json não diz qual UGC usar (campo ugc)")
    item = B.achar(nome_ugc)
    if not item or not os.path.exists(item[u"caminho"]):
        return falhar(u"UGC fora do banco: %s" % nome_ugc)
    wav = os.path.join(cd, u"narracao_limpa.wav")
    if not existe(wav):
        return falhar(u"falta narracao_limpa.wav: rode narracao e limpar antes")

    queixa = conferir_par(item[u"duracao"], _dur(wav))
    if queixa:
        return falhar(queixa)

    diario[u"tentativa"] = tentativa = _tentativa(cd)
    diario[u"job"] = nome = nome_do_job(od, cd, tentativa)
    mp3[0] = os.path.join(cd, nome)   # so dirige a boca; o audio entregue e o wav

    if sh("ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", wav,
          "-c:a", "libmp3lame", "-b:a", "192k", mp3[0]) != 0:
        return falhar(u"não consegui preparar o mp3 da narração")

    dd = [None]                      # o driver so nasce dentro da vaga: o perfil dele e o da vaga
    perfil_usado = [PERFIL_DREAMFACE]

    def retratar():
        if dd[0]:
            dd[0].foto_da_falha(os.path.join(cd, u"_lipsync-falha.png")); dd[0].fechar()

    try:
        # vaga PROPRIA, fora dos PESADOS, que limitam passos de midia e nao lip sync. Quantas sao e
        # por que: ver VAGAS_DREAMFACE. Cada vaga abre o SEU perfil: ver perfil_da_vaga.
        with semaforo.Vaga("dreamface", VAGAS_DREAMFACE, dono=os.path.basename(cd)) as vaga:
            i = indice_da_vaga(vaga)
            perfil_usado[0] = perfil_da_vaga(i)
            queixa = queixa_do_perfil(perfil_usado[0], i)
            if queixa:
                return falhar(queixa)
            d = dd[0] = D.Driver(perfil_usado[0], registro)
            d.abrir().enviar(item[u"caminho"], mp3[0]).gerar()
            d.baixar(d.esperar(nome), bruto)
    except D.SessaoExpirada as ex:
        # o motor nao tem pausa por codigo de saida (agente.py trata todo rc != 0 como falhou), entao
        # isto falha com a razao na cara do operador: ele loga pelo VNC e manda retomar. Como o passo e
        # retomavel e o ugc.mp4 nao existe, a retomada refaz este passo e so ele.
        retratar()
        return falhar(u"SESSÃO EXPIRADA no DreamFace no perfil %s. Logue pelo VNC nesse perfil e "
                      u"retome o ticket. %s" % (perfil_usado[0], ex))
    except D.CaptchaNaFrente as ex:
        retratar()
        return falhar(u"CAPTCHA no DreamFace. Resolva pelo VNC e retome o ticket. %s" % ex)
    except _bloqueado() as ex:
        # O site barrou o nosso cartao na checagem de conteudo DELE. Nada aqui esta quebrado: a
        # sessao esta boa, o seletor achou o cartao, foi o cartao que saiu bloqueado. Quem resolve
        # e quem escolhe o conteudo, entao a mensagem manda fazer A unica coisa que resolve, em vez
        # de mandar o operador para o VNC gastar a madrugada numa sessao que esta sadia.
        #
        # Nao ha codigo de saida de pausa para pedir (agente.py trata todo rc != 0 como falhou):
        # falha com a razao no painel, o operador troca o campo ugc do meta.json e retoma. A
        # retomada sobe a tentativa, entao o cartao novo nasce com nome novo.
        retratar()
        return falhar(u"CONTEÚDO BARRADO pelo DreamFace: o site bloqueou este trabalho. O problema "
                      u"está no vídeo UGC ou na narração, não no login. Troque o UGC (campo ugc do "
                      u"meta.json) e retome o ticket. %s" % ex)
    except Exception as ex:
        retratar()
        return falhar(u"lip sync falhou: %s" % ex)
    d.fechar()

    # So o video deles; o audio e o nosso master, de onde vieram os tempos da legenda. Sem os dois
    # -map o ffmpeg escolhe trilha por conta e pode entregar o audio recodificado por eles, e ai a
    # legenda anda sozinha. `-c:v copy` tambem e a regra de nao reescalonar: a resolucao entregue e a
    # do UGC, e e ela que o diario registra, medida do arquivo FINAL.
    #
    # SEM -shortest, de proposito. Medido em 18/11: o wav tinha 6,880 s e o video que o DreamFace
    # devolveu tinha 6,767 s. O -shortest corta pelo mais curto, entao cortava 123 ms DO NOSSO
    # MASTER, e a regra 5 do design diz o contrario: o audio entregue e sempre o nosso, porque os
    # tempos de transcricao.json que governam a legenda saem desse mesmo arquivo. A sobra e sempre
    # uns 0,1 s (nao cresce com a duracao: 4,700 -> 4,597 na rodada de 17/11), e o preco de deixar
    # o audio inteiro e a faixa de video terminar um quadro antes, com o player segurando o ultimo
    # quadro. Preferivel a legenda apontando para depois do fim do audio.
    rc = sh("ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-i", bruto, "-i", wav, "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", saida)
    if rc != 0:
        # o ffmpeg com -y ja escreveu cabecalho quando falha no meio, e um ugc.mp4 parcial faz a
        # retomada dizer "ja existe" e o ENTREGA.md apontar para um MP4 corrompido
        try: os.remove(saida)
        except OSError: pass
        falhar(u"o mux falhou e a saída parcial foi apagada")
        return rc
    limpar()
    # a foto velha: deu certo agora, entao o _lipsync-falha.png de uma tentativa anterior
    # passa a mentir sobre a pasta. O diario ja diz erro vazio; a pasta tem de dizer o mesmo.
    try: os.remove(os.path.join(cd, u"_lipsync-falha.png"))
    except OSError: pass
    larg, alt, dur = B._medir(saida)
    diario[u"largura"], diario[u"altura"] = larg, alt
    _gravar_diario(cd, diario)
    print(u"ugc.mp4 pronto: %dx%d, %.1f s" % (larg, alt, dur))
    return 0


def arquivo_entregue(cd):
    u"""O nome do arquivo que o fluxo DESTE criativo produziu de verdade.

    Medido em 18/11, na primeira rodada nascida do painel: o fluxo de UGC nao tem passo de
    renderizacao nem de validacao, entao nao existe final.mp4 e nao existe _qa.json. A linha do
    ENTREGA.md saiu "Criativos/06-ugc-pelo-painel/final.mp4 (0.0 s)": um caminho para nada e uma
    duracao que nao e de arquivo nenhum. O ENTREGA.md e o que o operador le para saber o que
    entregar, entao a linha nomeia o que esta na pasta.
    """
    for nome in (u"final.mp4", u"ugc.mp4"):
        if os.path.exists(os.path.join(cd, nome)):
            return nome
    return u"final.mp4"


def acomodar_linha(txt, rel, linha):
    u"""Poe `linha` no texto do ENTREGA.md: NO LUGAR da que o criativo `rel` ja tinha, ou no fim.

    Medido em 18/11/2026, na primeira vez que o fluxo revisar-criativo rodou ao vivo (dois tickets,
    261 s e 268 s): este passo sempre acrescentava e nunca olhava o que ja estava la. O criativo
    90-fase0-trocar-take saiu com a MESMA linha duas vezes em "TESTE - Criativos/ENTREGA.md", byte por
    byte, e cada revisao nova poe mais uma: um editor que revisa o mesmo criativo dez vezes deixaria
    dez linhas iguais, e nenhuma diria qual valeu.

    Quem identifica o criativo e a PASTA dele (rel, "Criativos/NN-slug"), nao o nome: o nome vem do
    meta.json e muda, a pasta nao. A pasta vem depois de ": " e termina em "/" porque 01-a e 01-a-b
    sao criativos diferentes. A linha nova entra onde a primeira antiga estava, para a ordem das
    outras nao mudar; as demais antigas do mesmo criativo (a pilha que este passo deixava ate
    18/11) saem, e e assim que as ja empilhadas se limpam na proxima revisao, sem varredura a parte.
    Nunca mexe em linha de outro criativo nem no resto do arquivo.
    """
    dele = re.compile(u"^- Criativo .*: %s/[^/\\s]+ \\(" % re.escape(rel))
    if u"## Criativos" not in txt: txt += u"\n## Criativos\n"
    saida, posta = [], False
    for l in txt.rstrip(u"\n").split(u"\n"):
        if not dele.match(l): saida.append(l); continue
        if not posta: saida.append(linha); posta = True
    if not posta: saida.append(linha)
    return u"\n".join(saida) + u"\n"


def p_entrega(od, cd):
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}; qa = C._json(os.path.join(cd, "_qa.json"), {}) or {}
    arq = arquivo_entregue(cd)
    # quem passou pelo QA tem a duracao conferida la; medir de novo e trocar o certo pelo parecido
    dur = qa.get("duracao") or (_dur(os.path.join(cd, arq)) if os.path.exists(os.path.join(cd, arq)) else 0)
    rel = os.path.relpath(cd, od).replace("\\", "/")
    linha = u"- Criativo %s: %s/%s (%.1f s, %s)" % (meta.get("nome") or os.path.basename(cd), rel, arq, dur, u"sem observações" if not (qa.get("observacoes") or qa.get("problemas")) else u"%d observação(ões), ver _qa.md" % len(qa.get("observacoes") or qa.get("problemas")))
    p = os.path.join(od, "ENTREGA.md")
    # montado ANTES de abrir: io.open(p, "w") esvazia o arquivo, e ler depois dele devolveria vazio
    novo = acomodar_linha(C._ler(p), rel, linha)
    with io.open(p, "w", encoding="utf-8") as f: f.write(novo)
    print(linha); return 0


PASSOS = {"inventario": p_inventario, "narracao": p_narracao, "limpar": p_limpar, "lipsync": p_lipsync, "legendas": p_legendas, "renderizar": p_renderizar, "validar": p_validar, "entrega": p_entrega}

if __name__ == "__main__":
    od, rel, passo = sys.argv[1], sys.argv[2], sys.argv[3]
    cd = os.path.join(od, rel)
    if not os.path.isdir(cd): sys.exit("pasta do criativo não existe: " + cd)
    if passo in PESADOS:
        # whisper e ffmpeg de vários criativos ao mesmo tempo dividem a CPU: no máximo MAX_MIDIA por vez
        with semaforo.Vaga("midia", MAX_MIDIA, dono=rel): sys.exit(PASSOS[passo](od, cd))
    sys.exit(PASSOS[passo](od, cd))
