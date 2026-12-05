# -*- coding: utf-8 -*-
u"""Proxies do editor: os arquivos leves que o navegador do operador carrega para a previa ser instantanea.

A VPS nao tem aceleracao de hardware (medido em 18/11/2026: h264_nvenc morre com
"Cannot load libcuda.so.1", h264_vaapi acha o /dev/dri/renderD128 e falha com "No VA display
found") e o render mediano de um criativo e 498 s. Previa por render esta fora; quem decodifica e
desenha e o computador do operador, e para isso ele precisa de arquivo leve.

Esta suite nunca toca /home/agentes/ofertas: toda oferta daqui nasce num tempfile.mkdtemp() e os
videos sao gerados na hora pelo proprio ffmpeg (-f lavfi -i testsrc), nunca copiados de material
real (mesmo padrao do tests/test_arquivar.py).
"""
from __future__ import unicode_literals
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from motor import config as _cfg
from construcao import criativos as C
from construcao import proxies as P


def _ff(*args):
    cmd = [C.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-y"] + list(args)
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode:
        raise AssertionError("ffmpeg do teste falhou: %s" % (p.stderr or b"")[-400:])


def _video(caminho, largura, altura, dur=3):
    u"""Video minusculo gerado na hora: testsrc em 10 fps, libx264 ultrafast, poucos kB."""
    d = os.path.dirname(caminho)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    _ff("-f", "lavfi", "-i", "testsrc=size=%dx%d:rate=10:duration=%s" % (largura, altura, dur),
        "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", caminho)


def _wav(caminho, dur=1.0):
    # volume=6 porque o `sine` do lavfi sai em 4095 de 32768 (medido em 18/11/2026: max 4095,
    # min -4095), ou seja 0,125 de escala cheia, e a onda do editor e justamente a escala.
    _ff("-f", "lavfi", "-i", "sine=frequency=440:duration=%s" % dur, "-af", "volume=6",
        "-ar", "44100", "-ac", "1", caminho)


def _sonda(caminho):
    p = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json",
                        "-show_streams", caminho], capture_output=True, text=True)
    return json.loads(p.stdout or "{}").get("streams", [])


def _faixa_preta(caminho, largura, altura, x, y):
    u"""Verdadeiro quando o retangulo pedido do primeiro quadro e todo preto (a tarja do pad)."""
    cmd = [C.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-i", caminho, "-frames:v", "1",
           "-vf", "crop=%d:%d:%d:%d" % (largura, altura, x, y), "-pix_fmt", "rgb24",
           "-f", "rawvideo", "-"]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode or not p.stdout:
        raise AssertionError("nao deu para ler o quadro: %s" % (p.stderr or b"")[-400:])
    return max(bytearray(p.stdout)) < 16


def _arquivos(pasta):
    out = []
    for raiz, _, arqs in os.walk(pasta):
        for a in arqs:
            out.append(os.path.relpath(os.path.join(raiz, a), pasta).replace(os.sep, "/"))
    return sorted(out)


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = tempfile.mkdtemp(), tempfile.mkdtemp()
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR
        self._tmps = [_cfg.OFERTAS_DIR, _cfg.FILA_DIR]

    def tearDown(self):
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = self._orig
        for t in self._tmps:
            shutil.rmtree(t, ignore_errors=True)

    def criativo(self, blocos=None, takes=None, narracao=1.0):
        u"""Oferta sintetica com pasta de takes e um criativo com timeline.json e narracao."""
        od = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "x")
        td = C.takes_dir(od)
        for nome, (w, h) in (takes or {"t1.mp4": (120, 200), "t2.mp4": (100, 200)}).items():
            _video(os.path.join(td, nome), w, h)
        cd = os.path.join(C.raiz(od), "01-criativo")
        os.makedirs(cd)
        segs = blocos if blocos is not None else [
            {"path": "t1.mp4", "start": 0.5, "duration": 1.0, "hdr": False},
            {"path": "t2.mp4", "start": 0.2, "duration": 1.0, "hdr": False}]
        with io.open(os.path.join(cd, "timeline.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"segments": segs, "fade_start": 1.6, "fade_duration": 0.4},
                               ensure_ascii=False))
        if narracao:
            _wav(os.path.join(cd, "narracao_limpa.wav"), narracao)
        return od, cd

    def mexer_timeline(self, cd, i, campo, valor):
        p = os.path.join(cd, "timeline.json")
        with io.open(p, encoding="utf-8") as f:
            tl = json.load(f)
        tl["segments"][i][campo] = valor
        with io.open(p, "w", encoding="utf-8") as f:
            f.write(json.dumps(tl, ensure_ascii=False))


class Plano(Base):
    def test_plano_nao_gera_nada(self):
        u"""`plano` e leitura pura: nenhum arquivo novo na pasta do criativo, nem a _proxy/."""
        od, cd = self.criativo()
        antes = _arquivos(cd)
        pl = P.plano(cd, od)
        self.assertEqual(antes, _arquivos(cd))
        self.assertFalse(os.path.isdir(os.path.join(cd, P.PASTA)))
        self.assertIn("clip_01.mp4", [t["arquivo"] for t in pl["gerar"]])
        self.assertEqual([], pl["manter"])

    def test_plano_depois_de_gerar_nao_pede_nada(self):
        od, cd = self.criativo()
        P.gerar(cd, od)
        pl = P.plano(cd, od)
        self.assertEqual([], pl["gerar"])
        self.assertIn("clip_01.mp4", [t["arquivo"] for t in pl["manter"]])


class Gerar(Base):
    def test_gerar_cria_um_proxy_por_bloco_com_o_nome_do_contrato(self):
        od, cd = self.criativo()
        r = P.gerar(cd, od)
        self.assertEqual([], r["falhas"])
        pr = os.path.join(cd, P.PASTA)
        tem = _arquivos(pr)
        for esperado in ("clip_01.mp4", "clip_02.mp4", "narracao.m4a", "onda.json",
                         "quadros/01.jpg", "quadros/02.jpg", "take-t1.mp4", "take-t2.mp4"):
            self.assertIn(esperado, tem, "falta %s em %s" % (esperado, tem))
        self.assertEqual("_proxy/clip_01.mp4", P.caminho_do_proxy(cd, {"id": "c01"}))
        self.assertEqual("_proxy/narracao.m4a", P.caminho_do_proxy(cd, {"id": "a01"}))

    def test_clipe_sai_mudo_e_em_h264_yuv420p(self):
        od, cd = self.criativo()
        P.gerar(cd, od)
        fluxos = _sonda(os.path.join(cd, P.PASTA, "clip_01.mp4"))
        self.assertEqual([], [s for s in fluxos if s.get("codec_type") == "audio"])
        v = [s for s in fluxos if s.get("codec_type") == "video"][0]
        self.assertEqual("h264", v.get("codec_name"))
        self.assertEqual("yuv420p", v.get("pix_fmt"))

    def test_narracao_sai_em_aac(self):
        od, cd = self.criativo()
        P.gerar(cd, od)
        fluxos = _sonda(os.path.join(cd, P.PASTA, "narracao.m4a"))
        self.assertEqual(["aac"], [s.get("codec_name") for s in fluxos if s.get("codec_type") == "audio"])

    def test_gerar_duas_vezes_nao_refaz_nada_na_segunda(self):
        od, cd = self.criativo()
        um = P.gerar(cd, od)
        self.assertTrue(um["gerados"])
        dois = P.gerar(cd, od)
        self.assertEqual([], dois["gerados"])
        self.assertEqual(sorted(um["gerados"]), sorted(dois["mantidos"]))

    def test_mudar_o_fonte_de_refaz_so_aquele_proxy(self):
        od, cd = self.criativo()
        P.gerar(cd, od)
        self.mexer_timeline(cd, 1, "start", 1.4)
        r = P.gerar(cd, od)
        self.assertEqual(["clip_02.mp4", "quadros/02.jpg"], sorted(r["gerados"]))

    def test_forcar_refaz_tudo(self):
        od, cd = self.criativo()
        um = P.gerar(cd, od)
        dois = P.gerar(cd, od, forcar=True)
        self.assertEqual(sorted(um["gerados"]), sorted(dois["gerados"]))

    def test_take_que_nao_existe_vira_falha_registrada(self):
        od, cd = self.criativo(blocos=[
            {"path": "t1.mp4", "start": 0.5, "duration": 1.0, "hdr": False},
            {"path": "nao-existe.mp4", "start": 0.0, "duration": 1.0, "hdr": False}])
        r = P.gerar(cd, od)
        self.assertEqual(["clip_02.mp4"], [f["arquivo"] for f in r["falhas"]])
        self.assertIn("nao-existe.mp4", r["falhas"][0]["motivo"])
        self.assertIn("clip_01.mp4", r["gerados"])
        with io.open(os.path.join(cd, P.PASTA, P.INDICE), encoding="utf-8") as f:
            self.assertIn("clip_02.mp4", json.load(f)["falhas"])


class Onda(Base):
    def test_onda_tem_o_numero_de_amostras_da_duracao(self):
        od, cd = self.criativo(narracao=2.0)
        P.gerar(cd, od)
        with io.open(os.path.join(cd, P.PASTA, "onda.json"), encoding="utf-8") as f:
            onda = json.load(f)
        self.assertEqual(int(round(2.0 / P.PASSO_ONDA)), len(onda))
        self.assertTrue(all(0.0 <= v <= 1.0 for v in onda))
        self.assertGreater(max(onda), 0.5)


class Enquadramento(Base):
    def test_proxy_sai_na_altura_pedida_com_a_proporcao_preservada(self):
        od, cd = self.criativo(takes={"t1.mp4": (100, 200)}, blocos=[
            {"path": "t1.mp4", "start": 0.2, "duration": 1.0, "hdr": False}])
        P.gerar(cd, od)
        p = os.path.join(cd, P.PASTA, "clip_01.mp4")
        v = [s for s in _sonda(p) if s.get("codec_type") == "video"][0]
        self.assertEqual((P.LARGURA, P.ALTURA), (v["width"], v["height"]))
        # 100x200 e mais alto que 270x480: o conteudo encosta no topo e sobra tarja na laterais.
        self.assertTrue(_faixa_preta(p, 8, P.ALTURA, 0, 0))

    def test_take_horizontal_vira_vertical_com_tarja(self):
        u"""1920x1080 num programa vertical: o render final poe tarja, e o proxy tem de mentir igual."""
        od, cd = self.criativo(takes={"h.mp4": (320, 180)}, blocos=[
            {"path": "h.mp4", "start": 0.2, "duration": 1.0, "hdr": False}])
        P.gerar(cd, od)
        p = os.path.join(cd, P.PASTA, "clip_01.mp4")
        v = [s for s in _sonda(p) if s.get("codec_type") == "video"][0]
        self.assertEqual((P.LARGURA, P.ALTURA), (v["width"], v["height"]))
        self.assertTrue(_faixa_preta(p, P.LARGURA, 40, 0, 0))
        self.assertTrue(_faixa_preta(p, P.LARGURA, 40, 0, P.ALTURA - 40))
        self.assertFalse(_faixa_preta(p, P.LARGURA, 40, 0, P.ALTURA // 2 - 20))


class Limpar(Base):
    def test_limpar_apaga_so_o_proxy(self):
        od, cd = self.criativo()
        P.gerar(cd, od)
        antes = [a for a in _arquivos(cd) if not a.startswith(P.PASTA + "/")]
        self.assertTrue(os.path.isdir(os.path.join(cd, P.PASTA)))
        P.limpar(cd)
        self.assertFalse(os.path.exists(os.path.join(cd, P.PASTA)))
        self.assertEqual(antes, _arquivos(cd))

    def test_limpar_sem_proxy_nao_reclama(self):
        od, cd = self.criativo()
        P.limpar(cd)
        self.assertFalse(os.path.exists(os.path.join(cd, P.PASTA)))


if __name__ == "__main__":
    unittest.main()
