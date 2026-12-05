# -*- coding: utf-8 -*-
u"""O que o sistema chamava de transição era um desfoque estampado em cima de um corte seco.

A emenda dos blocos é `concat` demuxer com `-c copy` (1,3 a 1,9 s, porque não recodifica nada) e a
"transição" era um `gblur=sigma=10` ligado em ±0,10 s em volta de cada ponto de `transition_times`,
dentro do PASSE FINAL, junto com a legenda e o fade. Isso desfoca o corte, não cruza as duas imagens.

Cruzar imagem é `xfade`, e `xfade` não pode entrar no passe final: ele tem a flag `.S.` (slice
threading, sem suporte a linha de tempo), ou seja não aceita `enable=`. Tem de acontecer na EMENDA.

E `xfade` COME a duração dele de cada lado: dois clipes de 5 s com xfade de 0,3 s dão 9,7 s, não 10.
Com 7 transições de 0,3 s o programa encurtaria 2,1 s, e como o eixo do tempo deste sistema é o
áudio, a legenda passaria a apontar para depois do fim da imagem e o `-shortest` do passe final
cortaria a fala. Por isso a compensação é o coração desta suíte: a soma das durações EFETIVAS dos
blocos passa a ser a soma das nominais mais a soma das transições, e o programa sai com a duração
nominal, igual ao corte seco.

Esta suíte nunca toca /home/agentes/ofertas: todo criativo daqui nasce num tempfile.mkdtemp() e os
vídeos são gerados na hora pelo próprio ffmpeg (-f lavfi -i testsrc), nunca copiados de material
real (mesmo padrão do tests/test_render_cache.py).
"""
from __future__ import unicode_literals
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from construcao import criativos as C
from construcao import timeline_calc as TC

sys.path.insert(0, C.SCRIPTS)
import renderizar as R


ASS = u"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Impact,80,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,4,0,2,60,60,200,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:02.00,Default,,0,0,0,,teste
"""
RX_CACHE = re.compile(r"CACHE: (\d+|desligado)[^,]*, (\d+) recodificados")


def _ff(*args):
    cmd = [C.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-y"] + list(args)
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode:
        raise AssertionError("ffmpeg do teste falhou: %s" % (p.stderr or b"")[-400:])


def _video(caminho, dur=4.0, semente=0):
    d = os.path.dirname(caminho)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    _ff("-f", "lavfi", "-i", "testsrc=size=320x568:rate=30:duration=%s" % dur,
        "-vf", "hue=h=%d" % (semente * 60), "-pix_fmt", "yuv420p",
        "-c:v", "libx264", "-preset", "ultrafast", caminho)


def _solido(caminho, cor, dur=4.0):
    u"""Take de UMA cor so. E o unico jeito de um teste provar que a imagem CRUZA: com testsrc o
    padrao anda sozinho, e dois quadros quaisquer ja saem diferentes mesmo num corte seco."""
    d = os.path.dirname(caminho)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    _ff("-f", "lavfi", "-i", "color=c=%s:size=320x568:rate=30:duration=%s" % (cor, dur),
        "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", caminho)


def _cor_media(video, t):
    u"""O (R, G, B) medio do quadro em t: o quadro inteiro reduzido a um pixel."""
    p = subprocess.run([C.ffmpeg_cmd(), "-v", "error", "-ss", str(t), "-i", video, "-frames:v", "1",
                        "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True)
    b = p.stdout or b""
    if len(b) < 3:
        raise AssertionError("nao consegui ler o quadro de %ss" % t)
    return tuple(bytearray(b[:3]))


def _dur(caminho):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", caminho], capture_output=True, text=True)
    return float((p.stdout or "0").strip() or 0)


def _segs(n, dur=1.0):
    return [{"path": "t%d.mp4" % i, "start": 0.2, "duration": dur, "hdr": False} for i in range(n)]


def _trans(i, tipo="dissolve", dur=0.3):
    u"""A transição entre o bloco i e o i+1, em índice de 1 como no documento de edição."""
    return {"entre": [i, i + 1], "tipo": tipo, "dur": dur}


# ---------- a emenda ----------
class TestEmendaPorCopia(unittest.TestCase):
    u"""Sem nenhuma junta que exija xfade, a emenda é a de hoje, argumento por argumento."""

    def setUp(self):
        self.t = tempfile.mkdtemp(prefix="transM_")
        self.lista = os.path.join(self.t, "concat.txt")

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    def test_timeline_so_com_corte_seco_produz_o_comando_de_hoje(self):
        segs = _segs(3)
        xf, erros = R.conferir_transicoes(segs, [])
        self.assertEqual(erros, [])
        cmd = R.plano_da_emenda("ffmpeg", ["a.mp4", "b.mp4", "c.mp4"], segs, xf, self.lista, "mudo.mp4")
        self.assertEqual(cmd, ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                               "-f", "concat", "-safe", "0", "-i", self.lista, "-c", "copy", "mudo.mp4"])

    def test_timeline_so_com_desfoque_continua_copiando_e_desfoca_no_passe_final(self):
        u"""O desfoque é do PASSE FINAL e não da emenda: ele não cruza imagem, só borra o corte."""
        segs = _segs(3)
        trans = [_trans(1, "blur", 0.20), _trans(2, "blur", 0.20)]
        xf, erros = R.conferir_transicoes(segs, trans)
        self.assertEqual(erros, [])
        cmd = R.plano_da_emenda("ffmpeg", ["a.mp4", "b.mp4", "c.mp4"], segs, xf, self.lista, "mudo.mp4")
        self.assertEqual(cmd[cmd.index("-c") + 1], "copy")
        self.assertNotIn("-filter_complex", cmd)
        vf = R.filtro_video({"transition_times": [1.0, 2.0], "transicoes": trans}, "")
        self.assertIn("gblur=sigma=10:enable='between(t,0.9,1.1)+between(t,1.9,2.1)'", vf)

    def test_o_desfoque_declarado_so_nas_transicoes_chega_ao_passe_final(self):
        u"""Quem escreve `transicoes` não deve ter de repetir o ponto em `transition_times`."""
        vf = R.filtro_video({"transicoes": [_trans(1, "blur", 0.20)], "segments": _segs(3)}, "")
        self.assertIn("between(t,0.9,1.1)", vf)

    def test_a_dissolucao_nao_deixa_desfoque_no_passe_final(self):
        u"""Transição que cruza imagem acontece na emenda; borrar de novo no final seria dobrado."""
        vf = R.filtro_video({"transicoes": [_trans(1, "dissolve", 0.3)], "segments": _segs(3)}, "")
        self.assertNotIn("gblur", vf)


class TestEmendaPorXfade(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp(prefix="transM_")
        self.lista = os.path.join(self.t, "concat.txt")

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    def emenda(self, trans, n=3, dur=1.0):
        segs = _segs(n, dur)
        xf, erros = R.conferir_transicoes(segs, trans)
        self.assertEqual(erros, [])
        efetivos = R.segs_efetivos(segs, xf)
        cmd = R.plano_da_emenda("ffmpeg", ["c%d.mp4" % i for i in range(n)], efetivos, xf,
                                self.lista, "mudo.mp4")
        return cmd, cmd[cmd.index("-filter_complex") + 1] if "-filter_complex" in cmd else ""

    def test_uma_dissolucao_faz_a_emenda_virar_filter_complex_com_xfade(self):
        cmd, filtro = self.emenda([_trans(1, "dissolve", 0.3)])
        self.assertIn("-filter_complex", cmd)
        self.assertIn("xfade=", filtro)
        self.assertNotIn("-c", cmd[:cmd.index("-filter_complex")])
        self.assertIn("libx264", cmd)

    def test_o_tipo_pedido_chega_ao_xfade(self):
        for tipo in ("dissolve", "wipeleft", "wipeup", "circleopen", "fadeblack"):
            _cmd, filtro = self.emenda([_trans(1, tipo, 0.3)])
            self.assertIn("xfade=transition=%s:" % tipo, filtro)

    def test_a_duracao_pedida_chega_ao_xfade(self):
        _cmd, filtro = self.emenda([_trans(1, "dissolve", 0.45)])
        self.assertIn("duration=0.45", filtro)

    def test_a_junta_sem_transicao_no_meio_do_xfade_e_concat_e_nao_fade(self):
        u"""Corte seco ao lado de dissolução continua corte seco: nada de fade de consolação."""
        _cmd, filtro = self.emenda([_trans(2, "dissolve", 0.3)], n=3)
        self.assertEqual(filtro.count("xfade="), 1)
        self.assertIn("concat=n=2:v=1:a=0", filtro)

    def test_o_offset_do_xfade_poe_o_cruzamento_no_corte_nominal(self):
        u"""O cruzamento COMEÇA no corte que a narração mandou; é de lá que ele come 0,3 s."""
        _cmd, filtro = self.emenda([_trans(1, "dissolve", 0.3)], n=2, dur=2.0)
        self.assertIn("offset=2", filtro)


# ---------- a compensação da duração ----------
class TestCompensacao(unittest.TestCase):
    def test_com_uma_transicao_de_tres_decimos_a_soma_compensa_os_tres_decimos(self):
        segs = _segs(3, 1.0)
        xf, erros = R.conferir_transicoes(segs, [_trans(1, "dissolve", 0.3)])
        self.assertEqual(erros, [])
        efetivos = R.segs_efetivos(segs, xf)
        self.assertAlmostEqual(sum(s["duration"] for s in efetivos), 3.0 + 0.3, places=3)

    def test_com_sete_transicoes_a_compensacao_e_a_soma_das_sete(self):
        u"""O criativo de referencia tem 13 blocos e 7 pontos de transição: 2,1 s de programa."""
        segs = _segs(13, 1.0)
        trans = [_trans(i, "dissolve", 0.3) for i in (1, 2, 4, 6, 8, 10, 12)]
        xf, erros = R.conferir_transicoes(segs, trans)
        self.assertEqual(erros, [])
        efetivos = R.segs_efetivos(segs, xf)
        self.assertAlmostEqual(sum(s["duration"] for s in efetivos), 13.0 + 2.1, places=3)

    def test_a_compensacao_sai_do_RABO_do_bloco_e_nunca_mexe_no_start(self):
        u"""Puxar material ANTES do start do bloco faria um bloco de start 0 pedir tempo negativo do
        take, e faria a segunda janela de um take repetido voltar para trás."""
        segs = _segs(3, 1.0)
        xf, _e = R.conferir_transicoes(segs, [_trans(1, "dissolve", 0.3), _trans(2, "dissolve", 0.3)])
        efetivos = R.segs_efetivos(segs, xf)
        self.assertEqual([s["start"] for s in efetivos], [0.2, 0.2, 0.2])
        self.assertEqual([s["duration"] for s in efetivos], [1.3, 1.3, 1.0])

    def test_o_ultimo_bloco_nunca_cresce_e_por_isso_o_esticao_da_narracao_segue_valido(self):
        segs = _segs(3, 1.0)
        xf, _e = R.conferir_transicoes(segs, [_trans(2, "dissolve", 0.3)])
        self.assertEqual(R.segs_efetivos(segs, xf)[-1]["duration"], 1.0)


# ---------- as recusas ----------
class TestRecusas(unittest.TestCase):
    def erro(self, segs, trans):
        xf, erros = R.conferir_transicoes(segs, trans)
        self.assertTrue(erros, "era para recusar e passou: %r" % (trans,))
        return " ".join(erros)

    def test_transicao_maior_que_o_bloco_vizinho_e_recusada_com_mensagem(self):
        segs = _segs(3, 1.0)
        segs[1]["duration"] = 0.25
        msg = self.erro(segs, [_trans(1, "dissolve", 0.3)])
        self.assertIn("0.30", msg)
        self.assertIn("0.25", msg)
        self.assertIn("bloco 2", msg)

    def test_transicao_do_tamanho_exato_do_bloco_vizinho_tambem_e_recusada(self):
        u"""dur == dur do bloco come o bloco inteiro: não sobra um quadro dele sozinho na tela."""
        segs = _segs(3, 1.0)
        segs[1]["duration"] = 0.3
        self.erro(segs, [_trans(1, "dissolve", 0.3)])

    def test_transicao_entre_blocos_que_nao_sao_vizinhos_e_recusada(self):
        msg = self.erro(_segs(4, 1.0), [{"entre": [1, 3], "tipo": "dissolve", "dur": 0.3}])
        self.assertIn("vizinhos", msg)

    def test_transicao_para_um_bloco_que_nao_existe_e_recusada(self):
        msg = self.erro(_segs(3, 1.0), [{"entre": [3, 4], "tipo": "dissolve", "dur": 0.3}])
        self.assertIn("3 blocos", msg)

    def test_tipo_de_transicao_desconhecido_e_recusado(self):
        msg = self.erro(_segs(3, 1.0), [_trans(1, "redemoinho", 0.3)])
        self.assertIn("redemoinho", msg)
        self.assertIn("dissolve", msg)      # a mensagem diz quais existem

    def test_duas_transicoes_para_o_mesmo_par_sao_recusadas(self):
        msg = self.erro(_segs(3, 1.0), [_trans(1, "dissolve", 0.3), _trans(1, "wipeleft", 0.3)])
        self.assertIn("duas", msg)

    def test_duracao_zero_ou_negativa_e_recusada(self):
        self.erro(_segs(3, 1.0), [_trans(1, "dissolve", 0.0)])
        self.erro(_segs(3, 1.0), [_trans(1, "dissolve", -0.3)])

    def test_o_render_morre_em_voz_alta_com_transicao_invalida(self):
        t = tempfile.mkdtemp(prefix="transM_")
        try:
            tl = os.path.join(t, "timeline.json")
            with io.open(tl, "w", encoding="utf-8") as f:
                f.write(json.dumps({"segments": _segs(2, 1.0), "transicoes": [_trans(1, "redemoinho")]}))
            for nome in ("t0.mp4", "t1.mp4"):
                _video(os.path.join(t, "takes", nome), dur=2.0)
            vazio = os.path.join(t, "x")
            with io.open(vazio, "w", encoding="utf-8") as f:
                f.write(u"x")
            with self.assertRaises(SystemExit) as ctx:
                with redirect_stdout(io.StringIO()):
                    R.renderizar(os.path.join(t, "takes"), tl, vazio, vazio,
                                 os.path.join(t, "final.mp4"), trabalho=os.path.join(t, "_render"))
            self.assertIn("redemoinho", str(ctx.exception))
        finally:
            shutil.rmtree(t, ignore_errors=True)


# ---------- o catálogo de tipos ----------
class TestTipos(unittest.TestCase):
    def test_os_tipos_sao_os_mesmos_nos_dois_lados(self):
        u"""O renderizar mora no repo das skills e o timeline_calc no do sistema: duas listas que
        divergissem deixariam o cálculo aceitar um tipo que o render recusa, ou o contrário."""
        self.assertEqual(set(TC.TIPOS), set(R.TIPOS))

    def test_todo_tipo_de_xfade_existe_no_ffmpeg_desta_maquina(self):
        p = subprocess.run([C.ffmpeg_cmd(), "-hide_banner", "-h", "filter=xfade"],
                           capture_output=True, text=True)
        texto = (p.stdout or "") + (p.stderr or "")
        for nome in R.XFADE.values():
            self.assertRegex(texto, r"\b%s\b" % re.escape(nome))

    def test_corte_seco_e_desfoque_nao_sao_xfade(self):
        for t in ("nenhuma", "corte", "blur"):
            self.assertIn(t, R.TIPOS)
            self.assertNotIn(t, R.XFADE)


# ---------- o cálculo da timeline ----------
class TestTimelineCalc(unittest.TestCase):
    TRANSCRICAO = {u"duration": 6.2,
                   u"segments": [{u"words": [{u"start": 0.5, u"end": 1.0, u"word": u"a"},
                                             {u"start": 1.5, u"end": 2.0, u"word": u"b"},
                                             {u"start": 2.5, u"end": 3.0, u"word": u"c"}]},
                                 {u"words": [{u"start": 3.5, u"end": 4.0, u"word": u"d"},
                                             {u"start": 4.5, u"end": 5.0, u"word": u"e"},
                                             {u"start": 5.5, u"end": 6.0, u"word": u"f"}]}]}
    TAKES = [{u"path": u"a.mov", u"duracao": 10.0, u"hdr": False},
             {u"path": u"b.mov", u"duracao": 8.0, u"hdr": False}]

    def montar(self, casamento):
        return TC.montar(casamento, self.TRANSCRICAO, self.TAKES)

    def test_secao_sem_tipo_continua_sendo_o_desfoque_de_hoje(self):
        tl, erros = self.montar([{u"ate_palavra": 3, u"path": u"a.mov", u"start": 0.2},
                                 {u"ate_palavra": 6, u"path": u"b.mov", u"start": 0.0, u"secao": True}])
        self.assertEqual(erros, [])
        self.assertEqual(tl[u"transition_times"], [3.0])
        self.assertEqual(tl[u"transicoes"],
                         [{u"entre": [1, 2], u"tipo": u"blur", u"dur": 0.2}])

    def test_sem_secao_nenhuma_a_timeline_nao_ganha_chave_nova(self):
        u"""Criativo que ninguém marcou tem de sair chave por chave igual ao de antes."""
        tl, erros = self.montar([{u"ate_palavra": 3, u"path": u"a.mov", u"start": 0.2},
                                 {u"ate_palavra": 6, u"path": u"b.mov", u"start": 0.0}])
        self.assertEqual(erros, [])
        self.assertEqual(tl[u"transition_times"], [])
        self.assertEqual(tl[u"transicoes"], [])

    def test_o_tipo_e_a_duracao_do_casamento_chegam_na_timeline(self):
        tl, erros = self.montar([{u"ate_palavra": 3, u"path": u"a.mov", u"start": 0.2},
                                 {u"ate_palavra": 6, u"path": u"b.mov", u"start": 0.0,
                                  u"transicao": u"dissolve", u"transicao_dur": 0.4}])
        self.assertEqual(erros, [])
        self.assertEqual(tl[u"transicoes"],
                         [{u"entre": [1, 2], u"tipo": u"dissolve", u"dur": 0.4}])
        self.assertEqual(tl[u"transition_times"], [])      # dissolução não é desfoque

    def test_a_duracao_nominal_dos_blocos_nao_muda_com_a_transicao(self):
        u"""A duração na timeline é a do EIXO DO ÁUDIO: é dela que saem a legenda e a cobertura."""
        sem, _e = self.montar([{u"ate_palavra": 3, u"path": u"a.mov", u"start": 0.2},
                               {u"ate_palavra": 6, u"path": u"b.mov", u"start": 0.0}])
        com, _e2 = self.montar([{u"ate_palavra": 3, u"path": u"a.mov", u"start": 0.2},
                                {u"ate_palavra": 6, u"path": u"b.mov", u"start": 0.0,
                                 u"transicao": u"dissolve"}])
        self.assertEqual([s[u"duration"] for s in sem[u"segments"]],
                         [s[u"duration"] for s in com[u"segments"]])

    def test_tipo_desconhecido_no_casamento_e_recusado(self):
        _tl, erros = self.montar([{u"ate_palavra": 3, u"path": u"a.mov", u"start": 0.2},
                                  {u"ate_palavra": 6, u"path": u"b.mov", u"start": 0.0,
                                   u"transicao": u"redemoinho"}])
        self.assertTrue(any(u"redemoinho" in e for e in erros))

    def test_transicao_que_nao_cabe_no_rabo_do_take_e_recusada(self):
        u"""Os 0,3 s a mais saem do take: take que não os tem entregaria um clipe curto sem erro."""
        takes = [{u"path": u"a.mov", u"duracao": 3.1, u"hdr": False},
                 {u"path": u"b.mov", u"duracao": 8.0, u"hdr": False}]
        _tl, erros = TC.montar([{u"ate_palavra": 3, u"path": u"a.mov", u"start": 0.2},
                                {u"ate_palavra": 6, u"path": u"b.mov", u"start": 0.0,
                                 u"transicao": u"dissolve", u"transicao_dur": 0.4}],
                               self.TRANSCRICAO, takes)
        self.assertTrue(any(u"a.mov" in e for e in erros), erros)


# ---------- o render de verdade ----------
class TestRenderDeVerdade(unittest.TestCase):
    u"""Teste de string não prova que a imagem cruza, nem que o programa manteve a duração."""

    BLOCOS = 4
    DUR = 1.0

    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="transR_")
        self.takes = os.path.join(self.base, "takes")
        self.cd = os.path.join(self.base, "criativo")
        os.makedirs(self.cd)
        for i in range(self.BLOCOS):
            _video(os.path.join(self.takes, "t%d.mp4" % i), dur=4.0, semente=i)
        self.narracao = os.path.join(self.cd, "narracao.wav")
        _ff("-f", "lavfi", "-i", "sine=frequency=440:duration=%s" % (self.DUR * self.BLOCOS),
            "-ar", "44100", "-ac", "2", self.narracao)
        self.legendas = os.path.join(self.cd, "legendas.ass")
        with io.open(self.legendas, "w", encoding="utf-8") as f:
            f.write(ASS)
        self.timeline = os.path.join(self.cd, "timeline.json")
        os.environ["PRESET_FINAL"] = "ultrafast"

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)
        os.environ.pop("PRESET_FINAL", None)

    def escrever(self, transicoes):
        tl = {"segments": _segs(self.BLOCOS, self.DUR), "fade_start": 99, "fade_duration": 0.2}
        if transicoes:
            tl["transicoes"] = transicoes
        with io.open(self.timeline, "w", encoding="utf-8") as f:
            f.write(json.dumps(tl))

    def render(self, transicoes, saida="final.mp4", trabalho="_render"):
        self.escrever(transicoes)
        alvo = os.path.join(self.cd, saida)
        buf = io.StringIO()
        with redirect_stdout(buf):
            R.renderizar(self.takes, self.timeline, self.narracao, self.legendas, alvo,
                         trabalho=os.path.join(self.cd, trabalho))
        m = RX_CACHE.search(buf.getvalue())
        self.assertIsNotNone(m, buf.getvalue())
        reapr = m.group(1)
        return alvo, (reapr if reapr == "desligado" else int(reapr)), int(m.group(2))

    def test_a_duracao_final_do_programa_continua_cobrindo_a_narracao(self):
        u"""É a prova de que a compensação funciona: a dissolução não encurta o programa."""
        seco, _r, _c = self.render([], saida="seco.mp4", trabalho="_r_seco")
        dis, _r2, _c2 = self.render([_trans(i, "dissolve", 0.3) for i in (1, 2, 3)],
                                    saida="dis.mp4", trabalho="_r_dis")
        d_seco, d_dis = _dur(seco), _dur(dis)
        self.assertGreaterEqual(d_dis, self.DUR * self.BLOCOS - 0.05)
        self.assertAlmostEqual(d_dis, d_seco, delta=0.08)

    def test_o_cache_de_clipes_continua_funcionando_com_transicao(self):
        trans = [_trans(1, "dissolve", 0.3), _trans(3, "wipeleft", 0.3)]
        _a, _r, recod = self.render(trans, saida="um.mp4")
        self.assertEqual(recod, self.BLOCOS)
        _b, reapr2, recod2 = self.render(trans, saida="dois.mp4")
        self.assertEqual((reapr2, recod2), (self.BLOCOS, 0))

    def test_ligar_a_transicao_recodifica_so_os_blocos_que_dao_o_material(self):
        u"""O rabo a mais entra na assinatura do bloco: quem não dá material não é tocado."""
        _a, _r, recod = self.render([], saida="seco.mp4")
        self.assertEqual(recod, self.BLOCOS)
        _b, reapr, recod2 = self.render([_trans(1, "dissolve", 0.3)], saida="dis.mp4")
        self.assertEqual((reapr, recod2), (self.BLOCOS - 1, 1))


class TestCruzamentoDeImagem(unittest.TestCase):
    u"""A prova de que a imagem CRUZA, e não de que ela foi borrada em cima de um corte seco.

    Dois takes de uma cor só, vermelho e verde. No corte seco, todo quadro é vermelho puro ou verde
    puro e nunca os dois. Na dissolução, o quadro do meio da janela tem os dois canais acesos: ele é
    os dois takes somados. O desfoque de hoje deixaria o quadro do meio ainda vermelho puro,
    desfocado, porque o gblur borra UM quadro e não mistura dois.
    """

    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="cruzaR_")
        self.takes = os.path.join(self.base, "takes")
        self.cd = os.path.join(self.base, "criativo")
        os.makedirs(self.cd)
        _solido(os.path.join(self.takes, "t0.mp4"), "red")
        _solido(os.path.join(self.takes, "t1.mp4"), "green")
        self.narracao = os.path.join(self.cd, "narracao.wav")
        _ff("-f", "lavfi", "-i", "sine=frequency=440:duration=4", "-ar", "44100", "-ac", "2",
            self.narracao)
        self.legendas = os.path.join(self.cd, "legendas.ass")
        with io.open(self.legendas, "w", encoding="utf-8") as f:
            f.write(ASS.replace("0:00:02.00", "0:00:00.05"))   # a legenda nao suja a media do quadro
        self.timeline = os.path.join(self.cd, "timeline.json")
        os.environ["PRESET_FINAL"] = "ultrafast"

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)
        os.environ.pop("PRESET_FINAL", None)

    def render(self, transicoes, saida, trabalho):
        tl = {"segments": [{"path": "t0.mp4", "start": 0.2, "duration": 2.0, "hdr": False},
                           {"path": "t1.mp4", "start": 0.2, "duration": 2.0, "hdr": False}],
              "fade_start": 99, "fade_duration": 0.2}
        if transicoes:
            tl["transicoes"] = transicoes
        with io.open(self.timeline, "w", encoding="utf-8") as f:
            f.write(json.dumps(tl))
        alvo = os.path.join(self.cd, saida)
        with redirect_stdout(io.StringIO()):
            R.renderizar(self.takes, self.timeline, self.narracao, self.legendas, alvo,
                         trabalho=os.path.join(self.cd, trabalho))
        return alvo

    def test_no_corte_seco_nenhum_quadro_tem_as_duas_cores(self):
        v = self.render([], "seco.mp4", "_r_seco")
        for t in (1.0, 1.95, 2.0, 2.05, 3.0):
            r, g, _b = _cor_media(v, t)
            self.assertLess(min(r, g), 40, "em %ss o quadro já era mistura no corte seco" % t)

    def test_no_meio_da_dissolucao_o_quadro_e_a_mistura_dos_dois_takes(self):
        v = self.render([_trans(1, "dissolve", 0.6)], "dis.mp4", "_r_dis")
        r, g, _b = _cor_media(v, 2.3)              # a janela vai de 2,0 s a 2,6 s
        self.assertGreater(min(r, g), 60, "no meio da dissolução o quadro saiu (%d,%d)" % (r, g))
        r0, g0, _b0 = _cor_media(v, 1.0)
        self.assertLess(min(r0, g0), 40)           # longe da janela continua cor pura
        r1, g1, _b1 = _cor_media(v, 3.5)
        self.assertLess(min(r1, g1), 40)

    def test_o_wipe_tambem_poe_as_duas_imagens_no_mesmo_quadro(self):
        v = self.render([_trans(1, "wipeleft", 0.6)], "wipe.mp4", "_r_wipe")
        r, g, _b = _cor_media(v, 2.3)
        self.assertGreater(min(r, g), 60, "no meio do wipe o quadro saiu (%d,%d)" % (r, g))

    def test_a_dissolucao_nao_encurta_o_programa(self):
        seco = self.render([], "d_seco.mp4", "_d_seco")
        dis = self.render([_trans(1, "dissolve", 0.6)], "d_dis.mp4", "_d_dis")
        self.assertAlmostEqual(_dur(dis), _dur(seco), delta=0.08)


if __name__ == "__main__":
    unittest.main()
