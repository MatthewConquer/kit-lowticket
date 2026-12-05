# -*- coding: utf-8 -*-
u"""O _render deixa de ser lixo e vira cache: trocar um bloco para de custar o criativo inteiro.

O render de um criativo produz um arquivo de video POR BLOCO (_render/clip_NN.mp4, 13 no criativo
o criativo de referencia), cada um ja codificado e normalizado (1080x1920, 30 fps, tonemap quando hdr,
libx264 ultrafast crf 12). O sistema apagava essa pasta DUAS vezes: o p_renderizar no comeco e o
p_validar no fim. Com isso trocar o take de UM bloco de 6 s custava o render inteiro.

Medido ao vivo em 18/11/2026, nas duas primeiras revisoes que o fluxo `revisar-criativo` rodou na
historia do sistema: 251 s e 258 s, dos quais 96% era render. A maquina tem 4 vCPU e nenhuma
aceleracao de hardware (h264_nvenc morre com "Cannot load libcuda.so.1", h264_vaapi com "No VA
display found"), entao nao ha de onde tirar velocidade: so de nao refazer o que ja esta feito.

A chave do cache e a ASSINATURA do bloco, nunca o numero dele, e e exatamente a
`construcao.edicao.assinatura` que o documento de edicao ja grava por clipe. Se as duas
divergissem, o editor e o render discordariam sobre o que mudou, o que e pior do que nao ter cache.

Esta suite nunca toca /home/agentes/ofertas: todo criativo daqui nasce num tempfile.mkdtemp() e os
videos sao gerados na hora pelo proprio ffmpeg (-f lavfi -i testsrc), nunca copiados de material
real (mesmo padrao do tests/test_proxies.py e do tests/test_arquivar.py).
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
from construcao import edicao as E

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


def _video(caminho, dur=2.0, semente=0):
    u"""Video minusculo gerado na hora. `semente` muda o conteudo para o take trocado ser outro."""
    d = os.path.dirname(caminho)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    _ff("-f", "lavfi", "-i", "testsrc=size=320x568:rate=10:duration=%s" % dur,
        "-vf", "hue=h=%d" % (semente * 60), "-pix_fmt", "yuv420p",
        "-c:v", "libx264", "-preset", "ultrafast", caminho)


def _sonda(caminho, campos):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        campos, "-of", "json", caminho], capture_output=True, text=True)
    return json.loads(p.stdout or "{}")


class Base(unittest.TestCase):
    u"""Monta um criativo sintetico com N blocos e renderiza de verdade, com ffmpeg."""

    BLOCOS = 4

    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="cacheE_")
        self.takes = os.path.join(self.base, "takes")
        self.cd = os.path.join(self.base, "criativo")
        os.makedirs(self.cd)
        for i in range(self.BLOCOS + 1):          # o ultimo e o take de reposicao da troca
            _video(os.path.join(self.takes, "t%d.mp4" % i), dur=2.0, semente=i)
        self.segs = [{"path": "t%d.mp4" % i, "start": 0.2, "duration": 0.4, "hdr": False}
                     for i in range(self.BLOCOS)]
        self.narracao = os.path.join(self.cd, "narracao.wav")
        _ff("-f", "lavfi", "-i", "sine=frequency=440:duration=%s" % (0.4 * self.BLOCOS),
            "-ar", "44100", "-ac", "2", self.narracao)
        self.legendas = os.path.join(self.cd, "legendas.ass")
        with io.open(self.legendas, "w", encoding="utf-8") as f:
            f.write(ASS)
        self.timeline = os.path.join(self.cd, "timeline.json")
        self.escrever(self.segs)
        os.environ["PRESET_FINAL"] = "ultrafast"   # o passe final nao e o que se mede aqui
        for k in ("CACHE_TETO_MB", "CACHE_TETO_GLOBAL_GB", "CACHE_MIN_LIVRE_GB"):
            os.environ.pop(k, None)

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)
        os.environ.pop("PRESET_FINAL", None)
        for k in ("CACHE_TETO_MB", "CACHE_TETO_GLOBAL_GB", "CACHE_MIN_LIVRE_GB"):
            os.environ.pop(k, None)

    def escrever(self, segs):
        with io.open(self.timeline, "w", encoding="utf-8") as f:
            f.write(json.dumps({"segments": segs, "fade_start": 99, "fade_duration": 0.2}))

    def render(self, saida="final.mp4"):
        u"""Renderiza e devolve (reaproveitados, recodificados) da linha CACHE do proprio render."""
        alvo = os.path.join(self.cd, saida)
        buf = io.StringIO()
        with redirect_stdout(buf):
            R.renderizar(self.takes, self.timeline, self.narracao, self.legendas, alvo,
                         trabalho=os.path.join(self.cd, "_render"))
        m = RX_CACHE.search(buf.getvalue())
        self.assertIsNotNone(m, "o render nao disse o que reaproveitou:\n" + buf.getvalue())
        self.assertTrue(os.path.getsize(alvo) > 0)
        reapr = m.group(1)
        return (reapr if reapr == "desligado" else int(reapr)), int(m.group(2))

    def cache(self):
        return R.cache_de(os.path.join(self.cd, "_render"))


class TestReaproveitamento(Base):
    def test_render_duas_vezes_seguidas_nao_recodifica_nenhum_bloco(self):
        self.assertEqual(self.render(), (0, self.BLOCOS))
        self.assertEqual(self.render(), (self.BLOCOS, 0))

    def test_trocar_o_take_de_um_bloco_recodifica_um_so(self):
        u"""E o caso que o fluxo `revisar-criativo` faz: uma revisao troca o take de um trecho."""
        self.render()
        segs = [dict(s) for s in self.segs]
        segs[2]["path"] = "t%d.mp4" % self.BLOCOS
        self.escrever(segs)
        self.assertEqual(self.render(), (self.BLOCOS - 1, 1))

    def test_deslizar_a_janela_de_um_bloco_recodifica_so_aquele(self):
        self.render()
        segs = [dict(s) for s in self.segs]
        segs[1]["start"] = 0.9
        self.escrever(segs)
        self.assertEqual(self.render(), (self.BLOCOS - 1, 1))

    def test_reordenar_todos_os_blocos_nao_recodifica_nenhum(self):
        u"""O nome do arquivo e a assinatura, nao a posicao: reordenar nao toca em um byte de video,
        muda so a ORDEM das linhas do concat.txt, e a emenda e `-c copy`."""
        self.render()
        self.escrever(list(reversed(self.segs)))
        self.assertEqual(self.render(), (self.BLOCOS, 0))

    def test_clipe_no_indice_e_ausente_do_disco_e_recodificado_sem_erro(self):
        self.render()
        ind = R.ler_indice(self.cache())
        alvo = sorted(ind["itens"].values(), key=lambda v: v["arquivo"])[0]["arquivo"]
        os.remove(os.path.join(self.cache(), alvo))
        self.assertEqual(self.render(), (self.BLOCOS - 1, 1))

    def test_indice_ilegivel_nao_derruba_o_render_e_recodifica_tudo(self):
        self.render()
        with io.open(os.path.join(self.cache(), R.INDICE_CACHE), "w", encoding="utf-8") as f:
            f.write("{isto nao e json")
        self.assertEqual(self.render(), (0, self.BLOCOS))

    def test_versao_do_cache_diferente_invalida_tudo(self):
        u"""O que o clipe guarda depende da cadeia de filtros e do encode, que a assinatura NAO ve.
        Quem mexer em argumentos_segmento sobe a VERSAO_CACHE e os clipes velhos caem fora."""
        self.render()
        ind = R.ler_indice(self.cache())
        ind["versao"] = R.VERSAO_CACHE + 1       # na mao: o gravar_indice sempre carimba a versao de agora
        with io.open(os.path.join(self.cache(), R.INDICE_CACHE), "w", encoding="utf-8") as f:
            f.write(json.dumps(ind))
        self.assertEqual(self.render(), (0, self.BLOCOS))


class TestAssinatura(Base):
    BLOCOS = 2

    def test_a_assinatura_do_cache_e_a_do_documento_de_edicao(self):
        u"""Se divergirem, o editor e o render discordam sobre o que mudou. O documento arredonda
        inicio e duracao em duas casas (edicao._trilha_video), e o cache arredonda igual."""
        for seg in ({"path": "t0.mp4", "start": 0.2, "duration": 0.4, "hdr": False},
                    {"path": "IMG_3932.MOV", "start": 12.0, "duration": 4.7, "hdr": True},
                    {"path": "x.mp4", "start": 1.4449, "duration": 4.2951, "hdr": False}):
            self.assertEqual(
                R.assinatura_do_segmento(seg),
                E.assinatura(seg["path"], round(float(seg["start"]), 2),
                             round(float(seg["duration"]), 2), seg["hdr"]))

    def test_a_assinatura_e_a_mesma_que_o_documento_grava_no_clipe(self):
        u"""Caminho completo: o mesmo timeline.json entra no documento e no render."""
        self.escrever(self.segs)
        doc = E._assinar({"dur": round(self.segs[0]["duration"], 2),
                          "fonte_de": round(self.segs[0]["start"], 2),
                          "origem": {"arquivo": self.segs[0]["path"], "hdr": self.segs[0]["hdr"]}})
        self.assertEqual(R.assinatura_do_segmento(self.segs[0]), doc["assinatura"])


class TestEspaco(Base):
    BLOCOS = 3

    def test_o_teto_por_criativo_descarta_o_mais_antigo(self):
        self.render()
        ind = R.ler_indice(self.cache())
        bytes_ = R.tamanho_do_cache(self.cd)
        self.assertEqual(len(ind["itens"]), self.BLOCOS)
        # troca os tres blocos: sem teto o cache guardaria seis clipes
        segs = [dict(s, start=1.1) for s in self.segs]
        self.escrever(segs)
        os.environ["CACHE_TETO_MB"] = "%.6f" % (bytes_ / 1024.0 / 1024.0)
        self.assertEqual(self.render(), (0, self.BLOCOS))
        ind2 = R.ler_indice(self.cache())
        self.assertEqual(len(ind2["itens"]), self.BLOCOS, "o teto nao descartou nada")
        self.assertEqual(sorted(ind2["itens"]), sorted(R.assinatura_do_segmento(s) for s in segs),
                         "descartou o clipe do render de agora em vez do mais antigo")

    def test_o_teto_nunca_descarta_o_clipe_do_render_de_agora(self):
        u"""O teto governa o que FICA entre renders; estourar nao pode quebrar o render em curso."""
        os.environ["CACHE_TETO_MB"] = "0.001"
        self.assertEqual(self.render(), (0, self.BLOCOS))
        self.assertEqual(len(R.ler_indice(self.cache())["itens"]), self.BLOCOS)

    def test_com_o_disco_abaixo_do_minimo_o_cache_nao_cresce(self):
        self.render()
        self.assertTrue(os.path.isdir(self.cache()))
        os.environ["CACHE_MIN_LIVRE_GB"] = "999999"      # nenhum disco tem isto livre
        self.assertEqual(self.render("final2.mp4"), ("desligado", self.BLOCOS))
        self.assertFalse(os.path.isdir(self.cache()), "o cache cresceu com o disco no fim")

    def test_limpar_cache_apaga_so_o_cache_daquele_criativo(self):
        self.render()
        outro = os.path.join(self.base, "outro")
        os.makedirs(os.path.join(outro, "_render", "_cache"))
        with io.open(os.path.join(outro, "_render", "_cache", "clip-ffff.mp4"), "wb") as f:
            f.write(b"x" * 10)
        R.limpar_cache(self.cd)
        self.assertFalse(os.path.isdir(self.cache()))
        self.assertTrue(os.path.exists(os.path.join(self.cd, "final.mp4")))
        self.assertTrue(os.path.exists(os.path.join(outro, "_render", "_cache", "clip-ffff.mp4")))
        self.assertEqual(R.tamanho_do_cache(self.cd), 0)
        self.assertEqual(R.tamanho_do_cache(outro), 10)

    def test_o_render_nao_deixa_o_concat_nem_o_resultado_no_disco(self):
        u"""Os dois sao do tamanho do video inteiro e nenhum dos dois e cache: o resultado.mp4 e
        copia byte a byte do final.mp4 e o video_sem_audio.mp4 se refaz em 1 s com `-c copy`."""
        self.render()
        t = os.path.join(self.cd, "_render")
        self.assertFalse(os.path.exists(os.path.join(t, "resultado.mp4")))
        self.assertFalse(os.path.exists(os.path.join(t, "video_sem_audio.mp4")))
        self.assertTrue(os.path.isdir(self.cache()))


class TestSemCache(Base):
    BLOCOS = 2

    def test_sem_repo_por_perto_o_render_produz_o_mesmo_resultado_de_hoje(self):
        u"""O renderizar.py mora no repositorio skills, fora do repo do sistema, e tem de continuar
        rodando sozinho: sem a `construcao.edicao` nao ha assinatura, e sem assinatura nao ha cache.
        O caminho antigo (clip_NN.mp4 na pasta de trabalho, tudo recodificado) continua de pe."""
        com = os.path.join(self.cd, "com.mp4")
        R.renderizar(self.takes, self.timeline, self.narracao, self.legendas, com,
                     trabalho=os.path.join(self.cd, "_r1"))
        original = R._do_repo
        R._do_repo = lambda: (None, None)
        try:
            sem, recod = self.render("sem.mp4")
        finally:
            R._do_repo = original
        self.assertEqual((sem, recod), ("desligado", self.BLOCOS))
        t = os.path.join(self.cd, "_render")
        self.assertFalse(os.path.isdir(R.cache_de(t)))
        self.assertTrue(os.path.exists(os.path.join(t, "clip_01.mp4")))
        a = _sonda(com, "stream=width,height,nb_read_frames,pix_fmt")
        b = _sonda(os.path.join(self.cd, "sem.mp4"), "stream=width,height,nb_read_frames,pix_fmt")
        self.assertEqual(a, b)


class TestOCwdNaoDerrubaORender(Base):
    u"""Achado desta tarefa, na prova de tempo: o passe final roda com `os.chdir(trabalho)`, porque
    o `subtitles=` e o `fontsdir=` do filtro sao relativos, e no fim volta para o cwd de antes. Se
    nao der para voltar, o render inteiro ia embora DEPOIS de pronto: medido em 18/11/2026 com cwd
    em /root (o render roda como `agentes`, que nao le /root), PermissionError no os.chdir e 259 s
    de trabalho feito perdidos, sem o final.mp4 ser copiado uma unica vez. Nada daqui para baixo usa
    caminho relativo."""

    BLOCOS = 2

    def test_render_termina_mesmo_sem_poder_voltar_para_o_cwd(self):
        base = tempfile.mkdtemp(prefix="cwdE_")
        fechado = os.path.join(base, "fechado")
        os.makedirs(fechado)
        antes = os.getcwd()
        try:
            os.chdir(fechado)
            os.chmod(fechado, 0o000)
            self.assertEqual(self.render(), (0, self.BLOCOS))
        finally:
            os.chmod(fechado, 0o700)
            os.chdir(antes)
            shutil.rmtree(base, ignore_errors=True)


class TestPlano(unittest.TestCase):
    u"""O plano, bloco a bloco, sem ffmpeg nenhum: e ele que decide o que recodifica."""

    def setUp(self):
        self.t = tempfile.mkdtemp(prefix="planoE_")
        self.cache = R.cache_de(self.t)
        self.segs = [{"path": "t%02d.mp4" % i, "start": i * 1.0, "duration": 5.0, "hdr": False}
                     for i in range(13)]

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    def encher(self, segs):
        os.makedirs(self.cache)
        itens = {}
        for i, s in enumerate(segs):
            a = R.assinatura_do_segmento(s)
            nome = R.nome_do_clipe(a)
            with io.open(os.path.join(self.cache, nome), "wb") as f:
                f.write(b"v" * 100)
            itens[a] = {"arquivo": nome, "bytes": 100, "usado": 1000 + i}
        R.gravar_indice(self.cache, {"versao": R.VERSAO_CACHE, "itens": itens})

    def test_reordenar_os_treze_blocos_nao_recodifica_nenhum(self):
        self.encher(self.segs)
        itens, _ind = R.plano_do_cache(self.t, list(reversed(self.segs)), self.cache)
        self.assertEqual([i["reaproveita"] for i in itens], [True] * 13)
        self.assertEqual([os.path.basename(i["arquivo"]) for i in itens],
                         [R.nome_do_clipe(R.assinatura_do_segmento(s)) for s in reversed(self.segs)])

    def test_bloco_repetido_na_mesma_timeline_e_codificado_uma_vez_so(self):
        u"""Com allow_repeats dois blocos podem ter a MESMA janela do MESMO take: assinatura igual,
        arquivo igual. O segundo nao e recodificado em cima do primeiro."""
        segs = [self.segs[0], self.segs[1], dict(self.segs[0])]
        itens, _ind = R.plano_do_cache(self.t, segs, self.cache)
        self.assertEqual([i["reaproveita"] for i in itens], [False, False, True])
        self.assertEqual(itens[0]["arquivo"], itens[2]["arquivo"])

    def test_sem_cache_o_plano_e_o_de_antes_clipe_por_posicao(self):
        itens, ind = R.plano_do_cache(self.t, self.segs, None)
        self.assertEqual(ind, {})
        self.assertEqual([i["reaproveita"] for i in itens], [False] * 13)
        self.assertEqual([os.path.basename(i["arquivo"]) for i in itens],
                         ["clip_%02d.mp4" % i for i in range(1, 14)])


class TestOPassoGuardaOCache(unittest.TestCase):
    u"""O passo `renderizar` apagava o _render no comeco e o `validar` apagava no fim. Os dois passam
    a poupar a pasta do cache, e os dois usam a MESMA funcao para isso."""

    def test_o_nome_da_pasta_de_cache_e_o_mesmo_nos_dois_lados(self):
        from construcao import criativo_passo as P
        self.assertEqual(P.PASTA_CACHE_RENDER, R.PASTA_CACHE)

    def test_enxugar_poupa_o_cache_e_leva_o_resto(self):
        from construcao import criativo_passo as P
        cd = tempfile.mkdtemp(prefix="enxugaE_")
        try:
            os.makedirs(os.path.join(cd, "_render", R.PASTA_CACHE))
            os.makedirs(os.path.join(cd, "_render", "fonts"))
            for p in (("_render", R.PASTA_CACHE, "clip-abc.mp4"), ("_render", "video_sem_audio.mp4"),
                      ("_render", "fonts", "Anton-Regular.ttf"), ("final.mp4",)):
                with io.open(os.path.join(cd, *p), "wb") as f:
                    f.write(b"x")
            P._enxugar_render(cd)
            self.assertTrue(os.path.exists(os.path.join(cd, "_render", R.PASTA_CACHE, "clip-abc.mp4")))
            self.assertTrue(os.path.exists(os.path.join(cd, "final.mp4")))
            self.assertFalse(os.path.exists(os.path.join(cd, "_render", "video_sem_audio.mp4")))
            self.assertFalse(os.path.isdir(os.path.join(cd, "_render", "fonts")))
        finally:
            shutil.rmtree(cd, ignore_errors=True)

    def test_enxugar_nao_estoura_sem_render_nenhum(self):
        from construcao import criativo_passo as P
        cd = tempfile.mkdtemp(prefix="enxugaE_")
        try:
            P._enxugar_render(cd)
        finally:
            shutil.rmtree(cd, ignore_errors=True)


class TestEmenda(unittest.TestCase):
    def test_a_emenda_copia_e_nao_recodifica(self):
        u"""E este caminho que faz reordenar custar 1 s em vez de um render."""
        t = tempfile.mkdtemp(prefix="emendaE_")
        try:
            cmd = R.emendar("ffmpeg", [os.path.join(t, "a.mp4"), os.path.join(t, "b.mp4")],
                            os.path.join(t, "concat.txt"), os.path.join(t, "mudo.mp4"))
            self.assertEqual(cmd[cmd.index("-c") + 1], "copy")
            self.assertNotIn("libx264", cmd)
            with io.open(os.path.join(t, "concat.txt"), encoding="utf-8") as f:
                self.assertEqual(len(f.read().strip().splitlines()), 2)
        finally:
            shutil.rmtree(t, ignore_errors=True)

    def test_a_emenda_escapa_aspas_no_caminho(self):
        t = tempfile.mkdtemp(prefix="emendaE_")
        try:
            R.emendar("ffmpeg", [os.path.join(t, "o'brien.mp4")], os.path.join(t, "c.txt"), "x.mp4")
            with io.open(os.path.join(t, "c.txt"), encoding="utf-8") as f:
                self.assertIn("o'\\''brien.mp4", f.read())
        finally:
            shutil.rmtree(t, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
