# -*- coding: utf-8 -*-
u"""O render diz onde gastou o tempo, e o encode intermediário para de ser caro.

Antes disto o log do passo `renderizar` trazia só o total, e o total não diz se o tempo foi no decode
do take, no encode intermediário que é jogado fora ou no encode final. Sem essa separação nenhuma
otimização do render é verificável: dá para medir por fora, com a máquina livre, mas não dentro do
lote, que é onde o tempo dói.

A segunda metade destes testes trava o preço de cada encode. Medido em 08/11/2026 num trecho de 6 s:
o encode intermediário em `preset fast` custava 30,5 s, metade do custo do trecho, e era descartado
pelo encode final. Em `ultrafast` custa 2,3 s. O `crf` cai de 17 para 12 porque o intermediário é
entrada do passe final: mais barato E menos degradado que o de antes. O encode final não muda.
"""
import io
import json
import os
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from construcao import criativos as C

sys.path.insert(0, C.SCRIPTS)
import renderizar as R


class TestRelatorioDeFases(unittest.TestCase):
    def test_relatorio_lista_cada_fase_e_o_total(self):
        txt = R.relatorio_fases([(u"preparo", 1.2), (u"trecho-01", 5.8), (u"final", 48.1)])
        self.assertIn(u"FASE preparo 1.2s", txt)
        self.assertIn(u"FASE trecho-01 5.8s", txt)
        self.assertIn(u"FASE total 55.1s", txt)

    def test_relatorio_vazio_ainda_diz_o_total(self):
        self.assertIn(u"FASE total 0.0s", R.relatorio_fases([]))


class TestRelatorioSobreviveAFalha(unittest.TestCase):
    u"""Achado da revisão de 08/11/2026: o relatório só era impresso depois do passe final dar certo,
    e qualquer exceção descartava a lista inteira. É no render que travou ou demorou demais que o
    operador mais quer saber qual fase foi."""

    def monta(self, pasta, quando_falhar):
        import shutil as _sh
        tk = os.path.join(pasta, u"takes")
        os.makedirs(tk)
        for n in (u"a.mp4", u"b.mp4"):
            with io.open(os.path.join(tk, n), "wb") as f:
                f.write(b"video")
        for n, c in ((u"narracao.wav", b"audio"), (u"legendas.ass", b"Style: x,Impact,10\n")):
            with io.open(os.path.join(pasta, n), "wb") as f:
                f.write(c)
        with io.open(os.path.join(pasta, u"timeline.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"segments": [{u"path": u"a.mp4", u"start": 0.0, u"duration": 2.0},
                                              {u"path": u"b.mp4", u"start": 0.0, u"duration": 2.0}]}))
        chamadas = []

        def falso_rodar(cmd, erro):
            chamadas.append(cmd)
            if len(chamadas) >= quando_falhar:
                raise RuntimeError(u"ffmpeg morreu")
            return u""
        return tk, falso_rodar

    def test_as_fases_ja_medidas_aparecem_mesmo_com_o_ffmpeg_morrendo(self):
        import tempfile
        from contextlib import redirect_stdout
        pasta = tempfile.mkdtemp(prefix=u"fases_")
        tk, falso = self.monta(pasta, quando_falhar=2)
        original = R.rodar
        R.rodar = falso
        saida = io.StringIO()
        try:
            with redirect_stdout(saida):
                try:
                    R.renderizar(tk, os.path.join(pasta, u"timeline.json"),
                                 os.path.join(pasta, u"narracao.wav"),
                                 os.path.join(pasta, u"legendas.ass"),
                                 os.path.join(pasta, u"final.mp4"),
                                 trabalho=os.path.join(pasta, u"_r"))
                except Exception:
                    pass
        finally:
            R.rodar = original
        txt = saida.getvalue()
        self.assertIn(u"FASE preparo", txt)
        self.assertIn(u"FASE trecho-01", txt)
        self.assertIn(u"FASE total", txt)


class TestAFonteNaoEstoura(unittest.TestCase):
    u"""`fonte()` montava o caminho "C:/Windows/Fonts/impact.ttf" e perguntava se ele existe, em
    qualquer sistema. No Linux isso e um caminho RELATIVO: resolve contra o diretorio de trabalho, e
    se a pasta "C:" cair em lugar sem permissao de leitura o Path.exists() levanta PermissionError
    em vez de devolver False (o exists() do Python 3.12 so engole ENOENT e ENOTDIR, nao EACCES).

    Em producao o despachante roda com cwd no repo, onde nao ha "C:", entao dava False e ninguem
    via. Esbarrei nisso em 08/11/2026 chamando o renderizar.py na mao de outro diretorio, e o render
    morreu antes do primeiro trecho. A Impact e uma fonte do Windows: procurar so la e o conserto."""

    def test_no_linux_a_fonte_e_a_anton_e_nada_estoura(self):
        import tempfile
        destino = tempfile.mkdtemp(prefix=u"fonte_")
        self.assertEqual(R.fonte(destino), u"Impact" if os.name == "nt" else u"Anton")

    @unittest.skipIf(os.name == "nt", u"no Windows o caminho e absoluto e a pergunta faz sentido")
    def test_nao_estoura_quando_ha_uma_pasta_c_sem_leitura_no_caminho(self):
        u"""Este e o caso que derrubou o render: pasta "C:" existindo e sem permissao de leitura."""
        import tempfile
        base = tempfile.mkdtemp(prefix=u"cwd_")
        bloqueada = os.path.join(base, u"C:")
        os.makedirs(os.path.join(bloqueada, u"Windows", u"Fonts"))
        os.chmod(bloqueada, 0o000)
        destino = tempfile.mkdtemp(prefix=u"fonte_")
        antes = os.getcwd()
        try:
            os.chdir(base)
            self.assertEqual(R.fonte(destino), u"Anton")
        finally:
            os.chdir(antes)
            os.chmod(bloqueada, 0o700)

    def test_as_fontes_vao_para_a_pasta_do_render(self):
        u"""O ffmpeg le as legendas com fontsdir apontando para la."""
        import glob
        import tempfile
        destino = tempfile.mkdtemp(prefix=u"fonte_")
        R.fonte(destino)
        self.assertTrue(glob.glob(os.path.join(destino, u"*.ttf")))


class TestEncodeDaComposicao(unittest.TestCase):
    u"""O compor.py aplica uma camada por passada de ffmpeg, e cada passada encodava o video inteiro
    em `preset fast crf 17`. Mas esse arquivo e intermediario: o passe final do renderizar.py reencoda
    tudo de novo, entao a qualidade dele nao chega no entregavel. E o mesmo desperdicio que saiu dos
    trechos na Tarefa 2 do plano, intacto aqui ate 08/11/2026.

    Medido no criativo da caixinha, 41 s com duas camadas, sobre a mesma entrada que o aplicar()
    recebe de verdade (o concat dos trechos, 277 MB):

        2 passadas, fast crf 17        207,4s
        2 passadas, ultrafast crf 12    54,2s   3,83x
        1 passada com os dois overlays  30,9s   6,71x

    Este teste trava a primeira, que e uma linha. A segunda esta no docs/PENDENCIAS.md, porque mexe
    no laco do aplicar() e vale outros 23 s."""

    def enc(self):
        import compor
        return compor.ENC

    def test_a_composicao_encoda_barato(self):
        e = self.enc()
        self.assertEqual(e[e.index(u"-preset") + 1], u"ultrafast")
        self.assertEqual(e[e.index(u"-crf") + 1], u"12")

    def test_a_composicao_tambem_fica_em_dois_nucleos(self):
        u"""Cada passada da composicao e um encode do video inteiro, e ela passa pelo mesmo semaforo
        que o render. Sem isto, tres composicoes ao mesmo tempo pedem a maquina inteira cada uma."""
        import _ferramentas
        e = self.enc()
        self.assertEqual(e[e.index(u"-threads") + 1], _ferramentas.nucleos_ffmpeg())

    def test_a_composicao_entrega_o_formato_que_o_passe_final_espera(self):
        u"""Ela devolve video sem audio para o renderizar.py continuar: 1080x1920 ele herda da
        entrada, mas o pixel format e a ausencia de audio sao dela."""
        e = self.enc()
        self.assertEqual(e[e.index(u"-pix_fmt") + 1], u"yuv420p")
        self.assertIn(u"-an", e)


class TestArgumentosDoEncode(unittest.TestCase):
    def valor(self, args, flag):
        return args[args.index(flag) + 1]

    def trecho(self, hdr):
        return R.argumentos_segmento(u"ffmpeg", u"take.mov",
                                     {u"start": 1.5, u"duration": 3.25, u"hdr": hdr}, u"clip_01.mp4")

    def final(self):
        return R.argumentos_final(u"ffmpeg", u"mudo.mp4", u"pcm.wav",
                                  u"[1:a]anull[aout]", u"subtitles='legendas.ass'", u"saida.mp4")

    def test_trecho_sai_em_ultrafast_crf_12(self):
        a = self.trecho(True)
        self.assertEqual(self.valor(a, u"-preset"), u"ultrafast")
        self.assertEqual(self.valor(a, u"-crf"), u"12")

    def test_trecho_procura_antes_de_abrir_o_take(self):
        a = self.trecho(True)
        self.assertLess(a.index(u"-ss"), a.index(u"-i"))
        self.assertEqual(self.valor(a, u"-ss"), u"1.5")
        self.assertEqual(self.valor(a, u"-t"), u"3.25")

    def test_reduz_para_30_quadros_antes_de_todo_o_resto(self):
        u"""O take sai do iPhone a 60 quadros por segundo e o video entregue tem 30. Tonemapear o
        quadro que vai ser descartado e trabalho pago e jogado fora. A selecao de quadros e a mesma
        em qualquer posicao da cadeia, entao a saida nao muda: o que muda e quanto se paga por ela."""
        for hdr in (True, False):
            vf = self.valor(self.trecho(hdr), u"-vf")
            self.assertTrue(vf.startswith(u"fps=30,"), vf)
            self.assertEqual(vf.count(u"fps=30"), 1, vf)

    def test_trecho_hdr_tonemapeia(self):
        self.assertIn(u"tonemap=hable", self.valor(self.trecho(True), u"-vf"))

    def test_trecho_sem_hdr_nao_tonemapeia_e_fecha_em_yuv420p(self):
        vf = self.valor(self.trecho(False), u"-vf")
        self.assertNotIn(u"tonemap", vf)
        self.assertTrue(vf.endswith(u"format=yuv420p"), vf)

    def test_encode_final_em_veryfast_crf_17(self):
        u"""veryfast desde 08/11/2026, por decisao do operador e com medicao no mesmo criativo:
        o passe final cai de 228,8s para 73,3s, o arquivo fica MENOR (69,8 para 67,5 MB), PSNR 44,6 dB
        e SSIM 0,9917 entre os dois, e o QA do veryfast sai numero por numero igual ao do medium
        (41,10 s, 1080x1920, 120 de 121 palavras, 98,8%).

        O crf 17 nao acompanha: ele e o alvo de qualidade do entregavel, nao um botao de velocidade."""
        a = self.final()
        self.assertEqual(self.valor(a, u"-preset"), u"veryfast")
        self.assertEqual(self.valor(a, u"-crf"), u"17")

    def test_o_preset_do_passe_final_e_um_botao(self):
        u"""O passe final e 72% do render (215,8s de 301,4s num criativo de 41 s) e quase tudo isso e
        o libx264 em `medium`. Medido num trecho de 6 s: `medium` 31,0s, `veryfast` 11,8s, mesmo crf.

        Virou variavel de ambiente para ser MEDIDO antes de virar padrao, e depois da medicao o
        operador trocou o padrao para `veryfast`. O botao continua, para voltar a `medium` numa peca
        em que alguem queira o encode mais caro sem mexer em codigo."""
        self.assertEqual(self.valor(self.final(), u"-preset"), u"veryfast")
        os.environ[u"PRESET_FINAL"] = u"medium"
        try:
            self.assertEqual(self.valor(self.final(), u"-preset"), u"medium")
        finally:
            os.environ.pop(u"PRESET_FINAL", None)

    def test_o_crf_final_nao_e_botao(self):
        u"""O crf e o alvo de qualidade do entregavel e esta nas restricoes do plano."""
        os.environ[u"PRESET_FINAL"] = u"ultrafast"
        try:
            self.assertEqual(self.valor(self.final(), u"-crf"), u"17")
        finally:
            os.environ.pop(u"PRESET_FINAL", None)

    def test_encode_final_mantem_o_formato_de_entrega(self):
        a = self.final()
        self.assertEqual(self.valor(a, u"-profile:v"), u"high")
        self.assertEqual(self.valor(a, u"-level"), u"4.1")
        self.assertEqual(self.valor(a, u"-c:a"), u"aac")
        self.assertEqual(self.valor(a, u"-b:a"), u"192k")
        self.assertEqual(self.valor(a, u"-movflags"), u"+faststart")
        self.assertIn(u"-shortest", a)


if __name__ == "__main__":
    unittest.main()
