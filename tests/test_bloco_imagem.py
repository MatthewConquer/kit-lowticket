# -*- coding: utf-8 -*-
u"""Os tres poderes de imagem por bloco: enquadramento, velocidade e cor.

A cadeia de filtro de cada bloco era FIXA: `argumentos_segmento` montava sempre `fps=30`, mais o
tonemap quando hdr, mais o FIT (scale decrease + pad preto + setsar). Nao havia como pedir outra
coisa por bloco, e o caso real que isso deixava de pe esta no criativo examinado em 18/11/2026: o
bloco 10 usa o IMG_3942.MOV, filmado NA HORIZONTAL (1920x1080) num programa vertical, e entrava
com tarja preta em cima e embaixo, sem alternativa.

As tres capacidades sao parametro por bloco, nao capacidade nova do ffmpeg: `crop` e `zoompan` ja
estao em uso no `construcao/formatos.py` (video_paginas, video_mockup) e `crop` tambem no
`compor.py`. O que faltava era expor.

A TRAVA QUE ESTA SUITE GUARDA, e que e a que pode estragar um criativo em silencio: a assinatura do
clipe passa a cobrir os tres campos. Sem isso o cache de clipes (_render/_cache, 18/11/2026) serve
um arquivo antigo para um bloco cuja COR mudou, e o editor mostra um proxy que nao corresponde ao
que o render vai produzir. Por isso a VERSAO_CACHE sobe junto: toda assinatura guardada antes desta
mudanca e de outra conta.

A segunda trava: clipe SEM nenhum dos tres campos tem de produzir exatamente a cadeia e exatamente
a assinatura de hoje, argumento por argumento. Os 113 criativos da carteira nunca foram editados, e
nenhum deles pode mudar de resultado por causa desta entrega.

Nenhum teste desta suite toca /home/agentes/ofertas: os videos nascem na hora do proprio ffmpeg
(-f lavfi -i testsrc), no mesmo padrao do tests/test_render_cache.py.
"""
from __future__ import unicode_literals
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from construcao import criativos as C
from construcao import edicao as E
from construcao import edicao_operar as O

sys.path.insert(0, C.SCRIPTS)
import renderizar as R

from tests.test_edicao import Base as BaseEdicao

# A cadeia de HOJE, escrita a mao e nao lida das constantes do renderizar: se alguem mexer no FIT,
# este teste tem de falhar e nao acompanhar a mudanca em silencio.
FIT_DE_HOJE = ("fps=30,scale=1080:1920:force_original_aspect_ratio=decrease:flags=lanczos,"
               "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black,setsar=1,format=yuv420p")


def _vf(seg):
    u"""So o `-vf` da linha do ffmpeg que `argumentos_segmento` monta para `seg`."""
    a = R.argumentos_segmento("ffmpeg", "/tmp/entrada.mov", seg, "/tmp/saida.mp4")
    return a[a.index("-vf") + 1]


def _seg(**kw):
    s = {"path": "t.mov", "start": 0.2, "duration": 0.4, "hdr": False}
    s.update(kw)
    return s


def _ff(*args):
    cmd = [C.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-y"] + list(args)
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode:
        raise AssertionError("ffmpeg do teste falhou: %s" % (p.stderr or b"")[-500:])


def _sonda(caminho):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", caminho],
                       capture_output=True, text=True)
    d = json.loads(p.stdout or "{}")
    s = (d.get("streams") or [{}])[0]
    return int(s.get("width") or 0), int(s.get("height") or 0), float((d.get("format") or {}).get("duration") or 0)


# ---------- a cadeia de filtro ----------
class TestCadeiaDeHoje(unittest.TestCase):
    u"""Criativo que nunca foi editado nao pode mudar de resultado por causa desta entrega."""

    def test_sem_nenhum_dos_tres_campos_a_cadeia_e_exatamente_a_de_hoje(self):
        self.assertEqual(_vf(_seg()), FIT_DE_HOJE)

    def test_sem_nenhum_dos_tres_campos_a_linha_inteira_e_a_de_hoje(self):
        u"""Argumento por argumento, e nao so o -vf: preset, crf e g entram no concat `-c copy`."""
        esperado = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", "0.2",
                    "-i", "/tmp/entrada.mov", "-t", "0.4", "-an", "-vf", FIT_DE_HOJE,
                    "-threads", R.nucleos_ffmpeg(),
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-pix_fmt", "yuv420p",
                    "-profile:v", "high", "-level", "4.1", "-g", "60", "-keyint_min", "30",
                    "-movflags", "+faststart", "/tmp/saida.mp4"]
        self.assertEqual(R.argumentos_segmento("ffmpeg", "/tmp/entrada.mov", _seg(), "/tmp/saida.mp4"),
                         esperado)

    def test_hdr_sem_os_tres_campos_tambem_e_a_cadeia_de_hoje(self):
        self.assertEqual(_vf(_seg(hdr=True)), "fps=30," + R.TONEMAP + "," + R.FIT)

    def test_enquadramento_neutro_e_a_cadeia_de_hoje(self):
        u"""Pedir `caber` com foco no centro e ampliacao 1 e pedir o de hoje: a mesma cadeia e,
        por consequencia (ver TestAssinatura), a mesma assinatura."""
        self.assertEqual(_vf(_seg(enquadramento={"modo": "caber", "foco": [0.5, 0.5], "ampliacao": 1.0})),
                         FIT_DE_HOJE)


class TestEnquadramento(unittest.TestCase):
    def test_encher_recorta_em_vez_de_por_tarja(self):
        u"""O caso do IMG_3942.MOV: 1920x1080 num programa vertical. `encher` escala pelo lado que
        FALTA (increase) e recorta o que sobra, em vez de escalar pelo que CABE e preencher o resto
        de preto."""
        vf = _vf(_seg(enquadramento={"modo": "encher"}))
        self.assertIn("force_original_aspect_ratio=increase", vf)
        self.assertIn("crop=", vf)
        self.assertNotIn("force_original_aspect_ratio=decrease", vf)

    def test_caber_continua_pondo_tarja(self):
        vf = _vf(_seg(enquadramento={"modo": "caber", "ampliacao": 1.2}))
        self.assertIn("force_original_aspect_ratio=decrease", vf)
        self.assertIn("pad=1080:1920", vf)

    def test_o_foco_move_a_area_recortada(self):
        u"""Foco e o que decide QUAL pedaco do horizontal fica: a cabeca do operador costuma estar
        num dos lados, nao no centro."""
        centro = _vf(_seg(enquadramento={"modo": "encher", "foco": [0.5, 0.5]}))
        esquerda = _vf(_seg(enquadramento={"modo": "encher", "foco": [0.0, 0.5]}))
        direita = _vf(_seg(enquadramento={"modo": "encher", "foco": [1.0, 0.5]}))
        self.assertNotEqual(centro, esquerda)
        self.assertNotEqual(esquerda, direita)
        self.assertIn("(iw-ow)*0", esquerda)
        self.assertIn("(iw-ow)*1", direita)
        # o foco vertical tambem anda, e sozinho
        self.assertNotEqual(centro, _vf(_seg(enquadramento={"modo": "encher", "foco": [0.5, 0.0]})))

    def test_ampliacao_maior_que_um_amplia(self):
        u"""Ampliar e escalar para um quadro MAIOR que a tela e recortar a tela de dentro dele."""
        vf = _vf(_seg(enquadramento={"modo": "encher", "ampliacao": 1.5}))
        self.assertIn("scale=1620:2880", vf)
        self.assertIn("crop=", vf)

    def test_ampliacao_um_nao_amplia(self):
        self.assertIn("scale=1080:1920", _vf(_seg(enquadramento={"modo": "encher"})))


class TestVelocidade(unittest.TestCase):
    def test_velocidade_um_nao_acrescenta_filtro_nenhum(self):
        self.assertEqual(_vf(_seg(velocidade=1.0)), FIT_DE_HOJE)

    def test_velocidade_entra_como_setpts(self):
        vf = _vf(_seg(velocidade=0.5))
        self.assertIn("setpts=PTS/0.5", vf)
        # e volta para 30 fps constante: clipe fora dos 30 fps nao emenda com os outros no `-c copy`
        self.assertTrue(vf.endswith("fps=30,format=yuv420p") or vf.endswith("fps=30"),
                        "a cadeia tem de voltar a 30 fps depois do setpts: " + vf)

    def test_velocidade_meio_mantem_a_duracao_do_bloco_no_programa(self):
        u"""A borda do bloco e uma PALAVRA: a janela no programa nao muda de tamanho. Em 0,5x o
        bloco mostra METADE do material esticado nos mesmos segundos."""
        tmp = tempfile.mkdtemp(prefix="velH_")
        try:
            take = os.path.join(tmp, "t.mp4")
            _ff("-f", "lavfi", "-i", "testsrc=size=320x568:rate=30:duration=3",
                "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", take)
            for v, rotulo in ((1.0, "1x"), (0.5, "meio"), (2.0, "dobro")):
                saida = os.path.join(tmp, "s-%s.mp4" % rotulo)
                seg = _seg(start=0.0, duration=1.0, velocidade=v)
                _ff(*R.argumentos_segmento(C.ffmpeg_cmd(), take, seg, saida)[5:])
                w, h, dur = _sonda(saida)
                self.assertEqual((w, h), (1080, 1920), "velocidade %s mudou a tela" % v)
                self.assertAlmostEqual(dur, 1.0, delta=0.08,
                                       msg="velocidade %s mudou a duracao do bloco: %.3f s" % (v, dur))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestCor(unittest.TestCase):
    def test_cor_neutra_nao_acrescenta_filtro_nenhum(self):
        self.assertEqual(_vf(_seg(cor={"brilho": 0.0, "contraste": 1.0, "saturacao": 1.0,
                                       "temperatura": 6500})), FIT_DE_HOJE)

    def test_cor_vazia_nao_acrescenta_filtro_nenhum(self):
        self.assertEqual(_vf(_seg(cor={})), FIT_DE_HOJE)

    def test_cada_ajuste_de_cor_aparece_na_cadeia(self):
        self.assertIn("brightness=0.1", _vf(_seg(cor={"brilho": 0.1})))
        self.assertIn("contrast=1.2", _vf(_seg(cor={"contraste": 1.2})))
        self.assertIn("saturation=0.8", _vf(_seg(cor={"saturacao": 0.8})))
        self.assertIn("colortemperature=temperature=4500", _vf(_seg(cor={"temperatura": 4500})))

    def test_os_quatro_ajustes_juntos_cabem_na_mesma_cadeia(self):
        u"""E o caso que a cor existe para resolver: dois takes de telefones diferentes igualados."""
        vf = _vf(_seg(cor={"brilho": -0.05, "contraste": 1.1, "saturacao": 1.15, "temperatura": 7200}))
        self.assertIn("eq=brightness=-0.05:contrast=1.1:saturation=1.15", vf)
        self.assertIn("colortemperature=temperature=7200", vf)


class TestORenderAceitaOsTres(unittest.TestCase):
    u"""A cadeia nao e so texto: o ffmpeg 6.1.1 da maquina tem de aceitar e devolver 1080x1920."""

    def test_os_tres_juntos_rendem_e_a_tela_continua_1080x1920(self):
        tmp = tempfile.mkdtemp(prefix="imgH_")
        try:
            take = os.path.join(tmp, "horizontal.mp4")
            _ff("-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=3",
                "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", take)
            seg = _seg(start=0.0, duration=1.0,
                       enquadramento={"modo": "encher", "foco": [0.25, 0.75], "ampliacao": 1.3},
                       velocidade=0.5,
                       cor={"brilho": 0.05, "contraste": 1.1, "saturacao": 1.2, "temperatura": 5200})
            saida = os.path.join(tmp, "s.mp4")
            _ff(*R.argumentos_segmento(C.ffmpeg_cmd(), take, seg, saida)[5:])
            w, h, dur = _sonda(saida)
            self.assertEqual((w, h), (1080, 1920))
            self.assertAlmostEqual(dur, 1.0, delta=0.08)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_hdr_com_os_tres_tambem_monta(self):
        u"""O tonemap entra na frente e os tres depois: a ordem nao pode quebrar o grafo."""
        vf = _vf(_seg(hdr=True, enquadramento={"modo": "encher"}, velocidade=2.0,
                      cor={"saturacao": 1.1}))
        self.assertTrue(vf.startswith("fps=30," + R.TONEMAP + ","))
        self.assertIn("crop=", vf)
        self.assertIn("setpts=PTS/2", vf)
        self.assertIn("saturation=1.1", vf)


# ---------- a assinatura e o cache ----------
class TestAssinatura(unittest.TestCase):
    BASE = ("t.mov", 0.2, 0.4, False)

    def test_sem_os_tres_campos_a_assinatura_e_a_de_antes(self):
        u"""O valor de hoje, com o campo novo ausente: o cache e os proxies dos 113 criativos da
        carteira continuam valendo."""
        self.assertEqual(E.assinatura(*self.BASE), E.assinatura(*self.BASE, imagem=None))
        self.assertEqual(E.assinatura(*self.BASE),
                         E.assinatura(*self.BASE, imagem={"enquadramento": None, "velocidade": 1.0,
                                                          "cor": {}}))

    def test_a_assinatura_muda_quando_o_enquadramento_muda(self):
        a = E.assinatura(*self.BASE)
        b = E.assinatura(*self.BASE, imagem={"enquadramento": {"modo": "encher"}})
        c = E.assinatura(*self.BASE, imagem={"enquadramento": {"modo": "encher", "foco": [0.1, 0.5]}})
        d = E.assinatura(*self.BASE, imagem={"enquadramento": {"modo": "encher", "ampliacao": 1.2}})
        self.assertEqual(len({a, b, c, d}), 4)

    def test_a_assinatura_muda_quando_a_velocidade_muda(self):
        a = E.assinatura(*self.BASE)
        b = E.assinatura(*self.BASE, imagem={"velocidade": 0.5})
        c = E.assinatura(*self.BASE, imagem={"velocidade": 2.0})
        self.assertEqual(len({a, b, c}), 3)

    def test_a_assinatura_muda_quando_a_cor_muda(self):
        a = E.assinatura(*self.BASE)
        outras = {E.assinatura(*self.BASE, imagem={"cor": {k: v}})
                  for k, v in (("brilho", 0.1), ("contraste", 1.2), ("saturacao", 0.8),
                               ("temperatura", 4500))}
        self.assertEqual(len(outras), 4)
        self.assertNotIn(a, outras)

    def test_a_assinatura_e_estavel_entre_chamadas(self):
        img = {"enquadramento": {"modo": "encher", "foco": [0.25, 0.75], "ampliacao": 1.3},
               "velocidade": 0.5, "cor": {"brilho": 0.05, "temperatura": 5200}}
        self.assertEqual(E.assinatura(*self.BASE, imagem=img), E.assinatura(*self.BASE, imagem=img))

    def test_o_render_assina_igual_ao_documento_com_os_tres_campos(self):
        u"""Se o render e o documento divergirem, o editor mostra um proxy que nao corresponde."""
        seg = _seg(enquadramento={"modo": "encher", "foco": [0.25, 0.75], "ampliacao": 1.3},
                   velocidade=0.5, cor={"brilho": 0.05, "temperatura": 5200})
        doc = E._assinar({"dur": 0.4, "fonte_de": 0.2,
                          "origem": {"arquivo": "t.mov", "hdr": False},
                          "enquadramento": seg["enquadramento"], "velocidade": seg["velocidade"],
                          "cor": seg["cor"]})
        self.assertEqual(R.assinatura_do_segmento(seg), doc["assinatura"])

    def test_o_render_assina_igual_ao_documento_sem_os_tres_campos(self):
        seg = _seg()
        self.assertEqual(R.assinatura_do_segmento(seg),
                         E.assinatura("t.mov", 0.2, 0.4, False))

    def test_a_versao_do_cache_subiu(self):
        u"""Toda assinatura guardada antes desta mudanca foi calculada por outra conta: cache velho
        apontaria um clip-<sha1>.mp4 de cor antiga para um bloco de cor nova."""
        self.assertGreaterEqual(R.VERSAO_CACHE, 2)


# ---------- o documento ----------
class TestDocumento(BaseEdicao):
    def test_clipe_sem_os_tres_campos_nasce_sem_os_tres_campos(self):
        u"""Ausentes por padrao: criativo que nunca foi editado abre igual ao de ontem."""
        for c in self.clipes(self.doc()):
            self.assertNotIn("enquadramento", c)
            self.assertNotIn("velocidade", c)
            self.assertNotIn("cor", c)

    def test_ida_e_volta_preserva_os_tres_campos(self):
        doc = self.doc()
        doc = O.aplicar(doc, {"op": "enquadrar", "clipe": "c01", "modo": "encher",
                              "foco": [0.25, 0.75], "ampliacao": 1.3})
        doc = O.aplicar(doc, {"op": "definir_velocidade", "clipe": "c02", "velocidade": 0.5})
        doc = O.aplicar(doc, {"op": "corrigir_cor", "clipe": "c03",
                              "cor": {"brilho": 0.05, "temperatura": 5200}})
        O.compilar(self.cd, doc)
        de_volta = self.clipes(E.derivar(self.cd))
        self.assertEqual(de_volta[0]["enquadramento"],
                         {"modo": "encher", "foco": [0.25, 0.75], "ampliacao": 1.3})
        self.assertEqual(de_volta[1]["velocidade"], 0.5)
        self.assertEqual(de_volta[2]["cor"], {"brilho": 0.05, "contraste": 1.0,
                                              "saturacao": 1.0, "temperatura": 5200})
        self.assertNotIn("velocidade", de_volta[0])
        self.assertNotIn("enquadramento", de_volta[1])

    def test_compilar_com_os_tres_campos_passa_as_conferencias_que_ja_existem(self):
        doc = self.doc()
        doc = O.aplicar(doc, {"op": "enquadrar", "clipe": "c01", "modo": "encher"})
        doc = O.aplicar(doc, {"op": "definir_velocidade", "clipe": "c02", "velocidade": 0.5})
        doc = O.aplicar(doc, {"op": "corrigir_cor", "clipe": "c03", "cor": {"contraste": 1.2}})
        tl = O.compilar(self.cd, doc)
        # as duracoes no programa nao mudaram: a borda de um bloco continua sendo uma palavra
        self.assertEqual([s["duration"] for s in tl["segments"]], [2.0, 2.0, 2.3])
        self.assertEqual([round(c["t"], 2) for c in self.clipes(doc)], [0.0, 2.0, 4.0])
        self.assertEqual(tl["segments"][0]["enquadramento"]["modo"], "encher")
        self.assertEqual(tl["segments"][1]["velocidade"], 0.5)
        self.assertEqual(tl["segments"][2]["cor"]["contraste"], 1.2)
        self.assertNotIn("cor", tl["segments"][0])

    def test_a_assinatura_do_clipe_muda_com_cada_um_dos_tres(self):
        base = [c["assinatura"] for c in self.clipes(self.doc())]
        for op in ({"op": "enquadrar", "clipe": "c01", "modo": "encher"},
                   {"op": "definir_velocidade", "clipe": "c01", "velocidade": 0.5},
                   {"op": "corrigir_cor", "clipe": "c01", "cor": {"brilho": 0.1}}):
            doc = O.aplicar(self.doc(), op)
            cs = self.clipes(doc)
            self.assertNotEqual(cs[0]["assinatura"], base[0], "%s nao mudou a assinatura" % op["op"])
            # e so a daquele bloco: os outros nao podem ser recodificados de graca
            self.assertEqual([c["assinatura"] for c in cs[1:]], base[1:])

    def test_a_assinatura_nao_muda_quando_nenhum_dos_tres_muda(self):
        base = [c["assinatura"] for c in self.clipes(self.doc())]
        doc = O.aplicar(self.doc(), {"op": "definir_transicao", "entre": ["c01", "c02"],
                                     "tipo": "nenhuma"})
        self.assertEqual([c["assinatura"] for c in self.clipes(doc)], base)
        doc = O.aplicar(self.doc(), {"op": "enquadrar", "clipe": "c01", "modo": "caber"})
        self.assertEqual([c["assinatura"] for c in self.clipes(doc)], base)
        doc = O.aplicar(self.doc(), {"op": "definir_velocidade", "clipe": "c01", "velocidade": 1.0})
        self.assertEqual([c["assinatura"] for c in self.clipes(doc)], base)


class TestOperacoes(BaseEdicao):
    def test_velocidade_que_pede_mais_material_do_que_o_take_tem_e_recusada(self):
        u"""Em 2x um bloco de 2 s come 4 s do take. O t1.mov tem 20 s e o clipe de 2 s entra em 1 s:
        em 10x ele pediria 21 s de um take de 20, e o ffmpeg entregaria um clipe curto SEM erro, o
        que furaria o eixo da narracao sem ninguem ver."""
        with self.assertRaises(E.Recusado) as ex:
            O.aplicar(self.doc(), {"op": "definir_velocidade", "clipe": "c01", "velocidade": 10.0})
        m = u"%s" % ex.exception
        self.assertIn("t1.mov", m)
        self.assertIn("20.00", m)
        self.assertIn("10x", m)

    def test_velocidade_fora_da_faixa_e_recusada_dizendo_a_faixa(self):
        with self.assertRaises(E.Recusado) as ex:
            O.aplicar(self.doc(), {"op": "definir_velocidade", "clipe": "c01", "velocidade": 12.0})
        self.assertIn("10x", u"%s" % ex.exception)

    def test_velocidade_que_cabe_e_aceita(self):
        doc = O.aplicar(self.doc(), {"op": "definir_velocidade", "clipe": "c01", "velocidade": 4.0})
        self.assertEqual(self.clipes(doc)[0]["velocidade"], 4.0)

    def test_velocidade_zero_ou_negativa_e_recusada(self):
        for v in (0, -1.0):
            with self.assertRaises(E.Recusado):
                O.aplicar(self.doc(), {"op": "definir_velocidade", "clipe": "c01", "velocidade": v})

    def test_compilar_recusa_velocidade_que_nao_cabe_no_take(self):
        u"""A conferencia nao fica so na operacao: documento vindo de fora passa pelo mesmo guarda."""
        doc = self.doc()
        E.clipe(doc, "c01")["velocidade"] = 12.0
        with self.assertRaises(E.Recusado):
            O.compilar(self.cd, doc, gravar=False)

    def test_enquadrar_volta_ao_padrao_com_caber(self):
        doc = O.aplicar(self.doc(), {"op": "enquadrar", "clipe": "c01", "modo": "encher",
                                     "ampliacao": 1.4})
        self.assertIn("enquadramento", self.clipes(doc)[0])
        doc = O.aplicar(doc, {"op": "enquadrar", "clipe": "c01", "modo": "caber"})
        self.assertNotIn("enquadramento", self.clipes(doc)[0])

    def test_enquadrar_recusa_modo_desconhecido(self):
        with self.assertRaises(E.Recusado):
            O.aplicar(self.doc(), {"op": "enquadrar", "clipe": "c01", "modo": "esticar"})

    def test_enquadrar_recusa_foco_fora_da_tela_e_ampliacao_menor_que_um(self):
        for op in ({"op": "enquadrar", "clipe": "c01", "modo": "encher", "foco": [1.5, 0.5]},
                   {"op": "enquadrar", "clipe": "c01", "modo": "encher", "ampliacao": 0.5}):
            with self.assertRaises(E.Recusado):
                O.aplicar(self.doc(), op)

    def test_corrigir_cor_e_cumulativo_e_volta_ao_neutro(self):
        doc = O.aplicar(self.doc(), {"op": "corrigir_cor", "clipe": "c01", "cor": {"brilho": 0.1}})
        doc = O.aplicar(doc, {"op": "corrigir_cor", "clipe": "c01", "cor": {"contraste": 1.2}})
        self.assertEqual(self.clipes(doc)[0]["cor"], {"brilho": 0.1, "contraste": 1.2,
                                                      "saturacao": 1.0, "temperatura": 6500})
        doc = O.aplicar(doc, {"op": "corrigir_cor", "clipe": "c01",
                              "cor": {"brilho": 0.0, "contraste": 1.0}})
        self.assertNotIn("cor", self.clipes(doc)[0])

    def test_corrigir_cor_recusa_valor_fora_da_faixa(self):
        for cor in ({"brilho": 3.0}, {"contraste": -1.0}, {"saturacao": 9.0}, {"temperatura": 100}):
            with self.assertRaises(E.Recusado):
                O.aplicar(self.doc(), {"op": "corrigir_cor", "clipe": "c01", "cor": cor})

    def test_as_tres_operacoes_nao_mexem_no_documento_que_receberam(self):
        doc = self.doc()
        antes = json.dumps(doc, sort_keys=True)
        O.aplicar(doc, {"op": "enquadrar", "clipe": "c01", "modo": "encher"})
        O.aplicar(doc, {"op": "definir_velocidade", "clipe": "c01", "velocidade": 0.5})
        O.aplicar(doc, {"op": "corrigir_cor", "clipe": "c01", "cor": {"brilho": 0.1}})
        self.assertEqual(json.dumps(doc, sort_keys=True), antes)

    def test_reordenar_leva_os_tres_campos_junto_com_o_conteudo(self):
        u"""Enquadramento, velocidade e cor sao do CONTEUDO, nao da posicao: o recorte que salva um
        take horizontal tem de andar com o take quando o bloco troca de lugar."""
        doc = O.aplicar(self.doc(), {"op": "enquadrar", "clipe": "c01", "modo": "encher"})
        doc = O.aplicar(doc, {"op": "corrigir_cor", "clipe": "c01", "cor": {"brilho": 0.1}})
        doc = O.aplicar(doc, {"op": "reordenar", "de": 0, "para": 2})
        cs = self.clipes(doc)
        self.assertNotIn("enquadramento", cs[0])
        self.assertEqual(cs[2]["enquadramento"]["modo"], "encher")
        self.assertEqual(cs[2]["cor"]["brilho"], 0.1)
        self.assertEqual(cs[2]["origem"]["arquivo"], "t1.mov")

    def test_trocar_take_limpa_os_tres_campos(self):
        u"""O recorte e a cor foram escolhidos olhando OUTRO take: herdar as duas e entregar um
        bloco com correcao de cor de um telefone que nao e o do material que esta ali."""
        doc = O.aplicar(self.doc(), {"op": "enquadrar", "clipe": "c01", "modo": "encher"})
        doc = O.aplicar(doc, {"op": "trocar_take", "clipe": "c01", "fonte_de": 0.0,
                              "origem": dict(E.clipe(doc, "c03")["origem"])})
        self.assertNotIn("enquadramento", self.clipes(doc)[0])


if __name__ == "__main__":
    unittest.main()
