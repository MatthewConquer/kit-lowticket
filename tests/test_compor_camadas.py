# -*- coding: utf-8 -*-
u"""As camadas que são só um PNG por cima do vídeo entram juntas, numa passada de ffmpeg.

O `compor.aplicar` aplicava uma camada por passada, e cada passada decodifica e reencoda o vídeo
inteiro. A docstring dele dizia por quê: "simples e fácil de depurar". O preço disso só ficou visível
quando a Tarefa 1 do plano de 08/11/2026 pôs um cronômetro em cada fase do render, e apareceu
`FASE composicao 226.0s` de `FASE total 413.0s` num criativo de 41 segundos com duas camadas.

Medido sobre a mesma entrada que o `aplicar()` recebe de verdade, o concat dos trechos com 277 MB:

    2 passadas, fast crf 17        207,4s
    2 passadas, ultrafast crf 12    54,2s
    1 passada com os dois overlays  30,9s

O encode barato entrou primeiro, porque é uma linha. Isto aqui é a outra metade.

As camadas `fundo`, `pip` e `dividida` continuam uma por passada: cada uma tem filtro próprio, com
outro vídeo de entrada, e juntá-las não é a mesma conta. A `moldura` e a `notícia` são PNG, mas com
uma janela recortada por cima, então também ficaram de fora.
"""
import io
import os
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from construcao import criativos as C

sys.path.insert(0, C.SCRIPTS)
import compor


class Base(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.trabalho = tempfile.mkdtemp(prefix=u"compor_")
        self.entrada = os.path.join(self.trabalho, u"base.mp4")
        with io.open(self.entrada, "wb") as f:
            f.write(b"video")
        self.chamadas = []
        self._rodar = compor.rodar
        compor.rodar = self.falso_rodar
        self.addCleanup(self.devolver)

    def devolver(self):
        compor.rodar = self._rodar

    def falso_rodar(self, cmd, erro):
        self.chamadas.append(list(cmd))
        with io.open(cmd[-1], "wb") as f:   # o proximo passo copia este arquivo
            f.write(b"video")
        return u""

    def filtro(self, i):
        c = self.chamadas[i]
        return c[c.index(u"-filter_complex") + 1]

    def aplicar(self, camadas):
        saida = os.path.join(self.trabalho, u"saida.mp4")
        return compor.aplicar(self.entrada, saida, {u"camadas": camadas}, self.trabalho)


CAIXINHA = {u"tipo": u"caixinha", u"texto": u"olha isso", u"estilo": u"claro",
            u"cabecalho": u"Faça uma pergunta", u"posicao": u"alto", u"de": 0, u"ate": 8.0}
CHIP = {u"tipo": u"chip", u"texto": u"150 guias", u"y": 0.62, u"de": 0, u"ate": 8.0}
FUNDO = {u"tipo": u"fundo", u"video": u"fundo.mp4", u"de": 0, u"ate": None}


class TestUmaPassadaParaOsPngs(Base):
    def test_duas_camadas_de_png_viram_uma_passada_so(self):
        self.aplicar([CAIXINHA, CHIP])
        self.assertEqual(len(self.chamadas), 1,
                         u"cada passada decodifica e reencoda o vídeo inteiro")

    def test_a_passada_recebe_os_dois_pngs_como_entrada(self):
        self.aplicar([CAIXINHA, CHIP])
        self.assertEqual(self.chamadas[0].count(u"-loop"), 2)

    def test_o_segundo_overlay_entra_por_cima_do_primeiro(self):
        u"""A ordem das camadas é o que decide o resultado na tela."""
        self.aplicar([CAIXINHA, CHIP])
        fc = self.filtro(0)
        self.assertIn(u"[0:v][ov1]overlay=", fc)
        self.assertIn(u"[t1][ov2]overlay=", fc)

    def test_cada_png_mantem_o_proprio_fade(self):
        u"""A caixinha abre em 0,2 s e o chip em 0,15: são tempos diferentes de propósito."""
        self.aplicar([CAIXINHA, CHIP])
        fc = self.filtro(0)
        self.assertIn(u"fade=in:st=0:d=0.2:alpha=1", fc)
        self.assertIn(u"fade=in:st=0:d=0.15:alpha=1", fc)

    def test_cada_png_mantem_a_propria_janela(self):
        self.aplicar([dict(CAIXINHA, de=0, ate=8.0), dict(CHIP, de=2.0, ate=None)])
        fc = self.filtro(0)
        self.assertIn(u"between(t,0,8)", fc)
        self.assertIn(u"gte(t,2)", fc)

class TestOQueNaoEPngContinuaSeparado(Base):
    def test_fundo_tem_passada_propria(self):
        self.aplicar([FUNDO])
        self.assertEqual(len(self.chamadas), 1)
        self.assertIn(u"eof_action=pass", self.filtro(0))

    def test_png_fundo_png_dao_tres_passadas_na_ordem(self):
        u"""Juntar os dois PNGs saltando por cima do fundo mudaria o que fica na frente de quê."""
        self.aplicar([CAIXINHA, FUNDO, CHIP])
        self.assertEqual(len(self.chamadas), 3)
        self.assertIn(u"overlay=", self.filtro(0))
        self.assertIn(u"eof_action=pass", self.filtro(1))
        self.assertIn(u"overlay=", self.filtro(2))

    def test_camada_desconhecida_e_ignorada_e_nao_derruba(self):
        self.aplicar([{u"tipo": u"inventada"}, CAIXINHA])
        self.assertEqual(len(self.chamadas), 1)

    def test_sem_camada_nenhuma_o_video_passa_inteiro(self):
        saida = self.aplicar([])
        self.assertEqual(self.chamadas, [])
        self.assertTrue(os.path.exists(saida))


class TestOQuePngDaCamadaDevolve(Base):
    def test_caixinha_e_chip_sao_png(self):
        for c, i in ((CAIXINHA, 1), (CHIP, 2)):
            item = compor._png_da_camada(c, self.trabalho, i)
            self.assertIsNotNone(item, c[u"tipo"])
            self.assertTrue(os.path.exists(item[0]), c[u"tipo"])

    def test_fundo_pip_e_dividida_nao_sao(self):
        for t in (u"fundo", u"pip", u"dividida", u"noticia"):
            self.assertIsNone(compor._png_da_camada({u"tipo": t}, self.trabalho, 1), t)


if __name__ == "__main__":
    unittest.main()
