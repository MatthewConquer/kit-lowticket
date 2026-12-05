# -*- coding: utf-8 -*-
u"""Quantos núcleos cada ferramenta pede, e quantos passos de mídia rodam ao mesmo tempo.

A máquina tem 4 núcleos. Hoje o semáforo deixa 3 passos pesados rodarem juntos e cada um deles
(libx264, ctranslate2) pede todos os núcleos que encontra. Medido em 08/11/2026, comparando a mediana
de cada passo rodando sozinho com a mediana rodando acompanhado: o render custa 2,9x, a validação
4,1x e a limpeza de respiros 10,2x. Nada disso é trabalho novo, é troca de contexto.

Isto não acelera um criativo sozinho, e metade da ideia original não sobreviveu à medição. Três
renders ao mesmo tempo, tempo de parede do lote inteiro:

    3 por vez, núcleos livres (como era)    613s
    2 por vez, 2 núcleos cada               658s   o terceiro espera 210 s na fila
    3 por vez, 2 núcleos cada               557s

Limitar os núcleos de cada encode ganha 10%: a CPU para de trocar de contexto e cada render fica
mais rápido (563s para 467s no mais pesado). Limitar as vagas do semáforo PERDE 18%: o trabalho
total é o mesmo e a fila só adia o começo. Por isso ficaram os dois núcleos por ferramenta e o
MAX_MIDIA voltou para 3.

As três contas ficam em variável de ambiente porque o mesmo código roda no PC do operador, que tem
outra máquina.
"""
import io
import os
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from construcao import criativos as C

sys.path.insert(0, C.SCRIPTS)
import _ferramentas as F
import renderizar as R


class ComAmbienteLimpo(unittest.TestCase):
    VARIAVEIS = ()

    def setUp(self):
        self.antes = {k: os.environ.get(k) for k in self.VARIAVEIS}
        for k in self.VARIAVEIS:
            os.environ.pop(k, None)

    def tearDown(self):
        for k, v in self.antes.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class TestNucleosDoFfmpeg(ComAmbienteLimpo):
    VARIAVEIS = (u"FFMPEG_THREADS",)

    def valor(self, args, flag):
        return args[args.index(flag) + 1]

    def trecho(self):
        return R.argumentos_segmento(u"ffmpeg", u"take.mov",
                                     {u"start": 0.2, u"duration": 4.0, u"hdr": True}, u"clip_01.mp4")

    def final(self):
        return R.argumentos_final(u"ffmpeg", u"mudo.mp4", u"pcm.wav", u"[1:a]anull[aout]",
                                  u"subtitles='legendas.ass'", u"saida.mp4")

    def test_cada_encode_fica_em_dois_nucleos(self):
        self.assertEqual(self.valor(self.trecho(), u"-threads"), u"2")
        self.assertEqual(self.valor(self.final(), u"-threads"), u"2")

    def test_a_variavel_de_ambiente_manda(self):
        u"""No PC do operador, que tem mais núcleos, a conta é outra."""
        os.environ[u"FFMPEG_THREADS"] = u"6"
        self.assertEqual(self.valor(self.trecho(), u"-threads"), u"6")
        self.assertEqual(self.valor(self.final(), u"-threads"), u"6")


class TestNucleosDoWhisper(ComAmbienteLimpo):
    VARIAVEIS = (u"WHISPER_THREADS",)

    def test_o_modelo_fica_em_dois_nucleos(self):
        o = F.opcoes_whisper(u"small")
        self.assertEqual(o[u"cpu_threads"], 2)

    def test_as_outras_opcoes_do_modelo_nao_mudaram(self):
        u"""CPU, int8 e a pasta dos modelos são o que faz o whisper rodar nesta máquina."""
        o = F.opcoes_whisper(u"small")
        self.assertEqual(o[u"model_size_or_path"], u"small")
        self.assertEqual(o[u"device"], u"cpu")
        self.assertEqual(o[u"compute_type"], u"int8")
        self.assertEqual(o[u"download_root"], F.modelos_whisper())

    def test_a_variavel_de_ambiente_manda(self):
        os.environ[u"WHISPER_THREADS"] = u"4"
        self.assertEqual(F.opcoes_whisper(u"small")[u"cpu_threads"], 4)

    def test_os_dois_scripts_que_transcrevem_usam_as_opcoes(self):
        u"""validar.py não entra: ele chama o transcrever_audio.py por fora, não constrói modelo."""
        for nome in (u"transcrever_audio.py", u"limpar_respiros.py"):
            with io.open(os.path.join(C.SCRIPTS, nome), encoding=u"utf-8") as f:
                t = f.read()
            self.assertIn(u"opcoes_whisper", t, nome)
            self.assertNotIn(u'compute_type="int8"', t, nome)


class TestVagasDeMidia(ComAmbienteLimpo):
    u"""Três vagas, não duas: medido. Ver a explicação no topo do arquivo."""

    VARIAVEIS = (u"MAX_MIDIA",)

    def recarregar(self):
        import importlib
        from construcao import criativo_passo
        return importlib.reload(criativo_passo)

    def test_tres_passos_de_midia_ao_mesmo_tempo(self):
        u"""Com 2, o terceiro criativo do lote espera 210 s de fila e o lote inteiro perde 18%."""
        self.assertEqual(self.recarregar().MAX_MIDIA, 3)

    def test_a_variavel_de_ambiente_manda(self):
        os.environ[u"MAX_MIDIA"] = u"5"
        self.assertEqual(self.recarregar().MAX_MIDIA, 5)

    def test_os_passos_pesados_continuam_os_mesmos(self):
        u"""Quem passa pelo semáforo: inventário, limpeza, render, validação e lip sync.

        O lipsync entrou em 16/11 com o fluxo de UGC. Não é passo de ffmpeg, é um Chromium do
        Playwright, e ele disputa os mesmos 7 GB de RAM com os renders: dois tickets de UGC ao mesmo
        tempo, somados a um render, derrubam o painel. Acrescentar passo a esta tupla é decisão sobre
        memória do servidor, e é por isso que este teste existe.
        """
        self.assertEqual(self.recarregar().PESADOS,
                         (u"inventario", u"limpar", u"renderizar", u"validar", u"lipsync"))


if __name__ == "__main__":
    unittest.main()
