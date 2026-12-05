# -*- coding: utf-8 -*-
u"""As camadas de PNG deixam de virar arquivo e entram no filter_complex do passe final.

O pixel era codificado tres vezes para sair um criativo: o clipe de cada trecho, a composicao das
camadas e o passe final. A emenda entre o primeiro e o segundo e `concat -c copy`, barata (0,7 a
1,6 s). O segundo encode nao: medido nos tickets de `fila/`, no criativo martelinho-04 (caixinha +
chip, 43 s) a composicao sozinha custou 226,0 s de 413,0 s, mais que o passe final de 79,5 s.

A Tarefa anterior ja tinha juntado os PNGs CONSECUTIVOS numa passada so (54,2 s em duas passadas
contra 30,9 s numa). Isto aqui estende o mesmo raciocinio ate o fim: a cadeia de overlay vai para
dentro do filter_complex do passe final, e a passada do meio desaparece.

Medido em 18/11/2026 na copia do martelinho-04, mesma maquina (4 vCPU, libx264) e mesma entrada,
alternando os dois caminhos duas vezes porque outros agentes estavam trabalhando e o load oscilava
entre 5 e 12:

    composicao em passada propria + passe final    164,6s (61,3 + 103,2)    119,0s (39,2 + 79,8)
    cadeia de overlay dentro do passe final        125,3s                    93,0s
    diferenca                                      -39,3s (-24%)            -26,0s (-22%)

As duas saidas tem 41,10 s, 1233 quadros, 1080x1920, 30 fps, yuv420p, aac 44,1 kHz estereo, SSIM
0,9905 e PSNR 43,7 dB entre elas.

O que NAO entra no passe final: toda camada que precisa de filtro proprio com outro video de
entrada (fundo, pip, dividida, moldura, noticia). A ordem da lista de camadas e a ordem de quem
fica na frente, entao so o RABO de camadas de PNG pode migrar: puxar um PNG por cima de um fundo
que vem depois dele mudaria o resultado na tela.
"""
import io
import os
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from construcao import criativos as C

sys.path.insert(0, C.SCRIPTS)
import _ferramentas
import compor
import renderizar as R


CAIXINHA = {u"tipo": u"caixinha", u"texto": u"olha isso", u"estilo": u"claro",
            u"cabecalho": u"Faça uma pergunta", u"posicao": u"alto", u"de": 0, u"ate": 8.17}
CHIP = {u"tipo": u"chip", u"texto": u"150 guias visuais", u"y": 0.62, u"de": 0, u"ate": 8.17}
CHIP2 = {u"tipo": u"chip", u"texto": u"sem janela", u"y": 0.4, u"de": 2.5, u"ate": None}
FUNDO = {u"tipo": u"fundo", u"video": u"fundo.mp4", u"de": 0, u"ate": None}


class TestDivisaoDasCamadas(unittest.TestCase):
    u"""Quem decide o que migra e `camadas_para_o_final`, e ela so olha o rabo da lista."""

    def test_sem_camada_nenhuma_nao_migra_nada(self):
        self.assertEqual(compor.camadas_para_o_final({u"camadas": []}), ([], []))

    def test_so_pngs_migram_todos(self):
        restantes, finais = compor.camadas_para_o_final({u"camadas": [CAIXINHA, CHIP]})
        self.assertEqual(restantes, [])
        self.assertEqual([i for i, _c in finais], [1, 2])

    def test_o_fundo_fica_e_os_pngs_depois_dele_migram(self):
        u"""E o caso real: o `montar` do formatos.py poe caixinha e chip no fim da lista."""
        restantes, finais = compor.camadas_para_o_final({u"camadas": [FUNDO, CAIXINHA, CHIP]})
        self.assertEqual(restantes, [FUNDO])
        self.assertEqual([c[u"tipo"] for _i, c in finais], [u"caixinha", u"chip"])
        self.assertEqual([i for i, _c in finais], [2, 3])

    def test_png_antes_de_um_fundo_nao_migra(self):
        u"""A ordem da lista e a ordem do que fica na frente: a caixinha tem de ficar ATRAS do fundo."""
        restantes, finais = compor.camadas_para_o_final({u"camadas": [CAIXINHA, FUNDO]})
        self.assertEqual(restantes, [CAIXINHA, FUNDO])
        self.assertEqual(finais, [])

    def test_png_fundo_png_migra_so_o_ultimo(self):
        restantes, finais = compor.camadas_para_o_final({u"camadas": [CAIXINHA, FUNDO, CHIP]})
        self.assertEqual(restantes, [CAIXINHA, FUNDO])
        self.assertEqual([i for i, _c in finais], [3])

    def test_tipo_desconhecido_no_fim_nao_migra(self):
        u"""Ele continua sendo ignorado com aviso dentro do aplicar(), como hoje."""
        restantes, finais = compor.camadas_para_o_final({u"camadas": [CAIXINHA, {u"tipo": u"inventada"}]})
        self.assertEqual(finais, [])
        self.assertEqual(len(restantes), 2)


class TestFiltroDosPngs(unittest.TestCase):
    u"""A string do filter_complex, que e onde um indice de stream errado passa calado."""

    def setUp(self):
        import tempfile
        self.trabalho = tempfile.mkdtemp(prefix=u"fase1b_")

    def itens(self, camadas):
        pares = [(i, c) for i, c in enumerate(camadas, 1)]
        return compor.itens_png(pares, self.trabalho)

    def monta(self, camadas, indice=2, saida=u"[vcomp]"):
        return compor.filtro_png(self.itens(camadas), u"[0:v]", indice, saida)

    def test_uma_camada_so(self):
        ents, fc, rotulo = self.monta([CAIXINHA])
        self.assertEqual(ents[:4], [u"-framerate", u"30", u"-loop", u"1"])
        self.assertTrue(os.path.exists(ents[5]))
        self.assertIn(u"[2:v]format=rgba", fc)
        self.assertIn(u"[0:v][ov2]overlay=", fc)
        self.assertTrue(fc.endswith(u"[vcomp]"))
        self.assertEqual(rotulo, u"[vcomp]")

    def test_duas_camadas_do_mesmo_tipo(self):
        ents, fc, _r = self.monta([CHIP, CHIP2])
        self.assertEqual(ents.count(u"-loop"), 2)
        self.assertIn(u"[2:v]format=rgba", fc)
        self.assertIn(u"[3:v]format=rgba", fc)
        self.assertIn(u"[0:v][ov2]overlay=", fc)
        self.assertIn(u"[t2][ov3]overlay=", fc)

    def test_duas_camadas_de_tipos_diferentes(self):
        _e, fc, _r = self.monta([CAIXINHA, CHIP])
        self.assertIn(u"fade=in:st=0:d=0.2:alpha=1", fc)    # caixinha
        self.assertIn(u"fade=in:st=0:d=0.15:alpha=1", fc)   # chip
        self.assertIn(u"overlay=(main_w-overlay_w)/2:260:", fc)
        self.assertIn(u"main_h*0.62-overlay_h/2", fc)

    def test_a_janela_de_tempo_de_cada_camada(self):
        _e, fc, _r = self.monta([CAIXINHA, CHIP2])
        self.assertIn(u"enable='between(t,0,8.17)'", fc)
        self.assertIn(u"enable='gte(t,2.5)'", fc)

    def test_camada_sem_ate_nao_ganha_fade_de_saida(self):
        _e, fc, _r = self.monta([CHIP2])
        self.assertNotIn(u"fade=out", fc)

    def test_camada_com_ate_fecha_o_alfa_antes_de_sumir(self):
        _e, fc, _r = self.monta([CHIP])
        self.assertIn(u"fade=out:st=8.02:d=0.15:alpha=1", fc)

    def test_o_png_entra_no_mesmo_numero_de_quadros_do_video(self):
        u"""`-loop 1` sozinho entrega 25 quadros por segundo, o padrao do ffmpeg, e o video tem 30:
        o framesync do overlay passa a reamostrar o tempo do sticker. Medido no passe final do
        criativo inteiro em 18/11/2026: 167,6s a 25 quadros contra 152,0s a 30."""
        ents, _fc, _r = self.monta([CAIXINHA, CHIP])
        self.assertEqual(ents.count(u"-framerate"), 2)
        for k, a in enumerate(ents):
            if a == u"-framerate": self.assertEqual(ents[k + 1], u"30")

    def test_cada_overlay_termina_junto_com_o_video(self):
        u"""O PNG entra com `-loop 1` e nunca termina. Sem `shortest=1` o framesync do overlay espera
        a ultima entrada e o grafo segue clonando o quadro final para sempre: na passada propria o
        `-t duracao` do compor escondia isso, e no passe final (que nao tem `-t`, porque o tpad
        precisa esticar 2 s) o render de um criativo de 43 s passou de 10 minutos sem terminar, com
        o arquivo crescendo 256 KB a cada 90 s e nenhum erro do ffmpeg."""
        _e, fc, _r = self.monta([CAIXINHA, CHIP])
        self.assertEqual(fc.count(u"shortest=1"), 2)
        self.assertEqual(fc.count(u"overlay="), 2)

    def test_a_ordem_dos_overlays_e_a_ordem_da_lista(self):
        u"""O overlay de cada item entra sobre o resultado do anterior."""
        _e, fc, _r = self.monta([CAIXINHA, CHIP, CHIP2])
        self.assertLess(fc.index(u"[0:v][ov2]overlay="), fc.index(u"[t2][ov3]overlay="))
        self.assertLess(fc.index(u"[t2][ov3]overlay="), fc.index(u"[t3][ov4]overlay="))

    def test_os_indices_acompanham_a_primeira_entrada_livre(self):
        u"""No passe final [0] e o video e [1] e a narracao, entao o primeiro PNG e [2]."""
        for n, primeiro in ((1, 2), (2, 2), (3, 2)):
            _e, fc, _r = self.monta(([CAIXINHA] + [CHIP, CHIP2])[:n], indice=primeiro)
            for k in range(n):
                self.assertIn(u"[%d:v]format=rgba" % (primeiro + k), fc)
            self.assertNotIn(u"[%d:v]format=rgba" % (primeiro + n), fc)

    def test_uma_entrada_por_png_na_ordem_das_camadas(self):
        for n in (1, 2, 3):
            ents, _fc, _r = self.monta(([CAIXINHA, CHIP, CHIP2])[:n])
            self.assertEqual(ents.count(u"-i"), n)

    def test_sem_item_nenhum_o_filtro_e_vazio_e_o_rotulo_e_a_entrada(self):
        ents, fc, rotulo = compor.filtro_png([], u"[0:v]", 2, u"[vcomp]")
        self.assertEqual((ents, fc, rotulo), ([], u"", u"[0:v]"))

    def test_o_overlay_do_aplicar_usa_a_mesma_montagem(self):
        u"""Uma implementacao so: o grupo que ainda roda em passada propria sai daqui tambem."""
        _e, fc, _r = compor.filtro_png(self.itens([CAIXINHA, CHIP]), u"[0:v]", 1, None)
        self.assertIn(u"[0:v][ov1]overlay=", fc)
        self.assertIn(u"[t1][ov2]overlay=", fc)
        self.assertFalse(fc.endswith(u"]"))


def comando_de_hoje(saida=u"saida.mp4", afilt=u"[1:a]anull[aout]", vfilt=u"subtitles='legendas.ass'"):
    u"""O passe final exatamente como era antes desta tarefa, para travar o caso sem camada."""
    return [u"ffmpeg", u"-hide_banner", u"-loglevel", u"error", u"-y", u"-i", u"mudo.mp4", u"-i", u"pcm.wav",
            u"-filter_complex", u"%s;[0:v]%s[vout]" % (afilt, vfilt),
            u"-map", u"[vout]", u"-map", u"[aout]",
            u"-threads", _ferramentas.nucleos_ffmpeg(),
            u"-c:v", u"libx264", u"-preset", os.environ.get(u"PRESET_FINAL", u"veryfast"),
            u"-crf", u"17", u"-pix_fmt", u"yuv420p", u"-profile:v", u"high", u"-level", u"4.1",
            u"-c:a", u"aac", u"-b:a", u"192k", u"-ar", u"44100", u"-movflags", u"+faststart",
            u"-shortest", saida]


class TestComandoDoPasseFinal(unittest.TestCase):
    def test_sem_camada_o_comando_e_identico_ao_de_hoje(self):
        a = R.argumentos_final(u"ffmpeg", u"mudo.mp4", u"pcm.wav", u"[1:a]anull[aout]",
                               u"subtitles='legendas.ass'", u"saida.mp4")
        self.assertEqual(a, comando_de_hoje())

    def test_sem_camada_passar_lista_vazia_tambem_nao_muda_nada(self):
        a = R.argumentos_final(u"ffmpeg", u"mudo.mp4", u"pcm.wav", u"[1:a]anull[aout]",
                               u"subtitles='legendas.ass'", u"saida.mp4", [], u"", u"[0:v]")
        self.assertEqual(a, comando_de_hoje())

    def test_com_camada_as_entradas_dos_pngs_vem_depois_da_narracao(self):
        u"""O audio e [1:a]: inverter a ordem das entradas trocaria o stream calado."""
        a = R.argumentos_final(u"ffmpeg", u"mudo.mp4", u"pcm.wav", u"[1:a]anull[aout]", u"tpad=x",
                               u"saida.mp4", [u"-loop", u"1", u"-i", u"chip.png"],
                               u"[2:v]format=rgba[ov2];[0:v][ov2]overlay=0:0[vcomp]", u"[vcomp]")
        self.assertLess(a.index(u"pcm.wav"), a.index(u"chip.png"))
        self.assertLess(a.index(u"chip.png"), a.index(u"-filter_complex"))

    def test_com_camada_a_cadeia_entra_antes_do_tpad_e_das_legendas(self):
        u"""As camadas vao embaixo das legendas e antes do tpad, como quando eram arquivo."""
        a = R.argumentos_final(u"ffmpeg", u"mudo.mp4", u"pcm.wav", u"[1:a]anull[aout]",
                               u"tpad=stop_duration=2.0,subtitles='legendas.ass'", u"saida.mp4",
                               [u"-loop", u"1", u"-i", u"chip.png"],
                               u"[2:v]format=rgba[ov2];[0:v][ov2]overlay=0:0[vcomp]", u"[vcomp]")
        fc = a[a.index(u"-filter_complex") + 1]
        self.assertEqual(fc, u"[1:a]anull[aout];[2:v]format=rgba[ov2];[0:v][ov2]overlay=0:0[vcomp];"
                             u"[vcomp]tpad=stop_duration=2.0,subtitles='legendas.ass'[vout]")

    def test_com_camada_o_resto_do_passe_final_nao_muda(self):
        a = R.argumentos_final(u"ffmpeg", u"mudo.mp4", u"pcm.wav", u"[1:a]anull[aout]", u"tpad=x",
                               u"saida.mp4", [u"-loop", u"1", u"-i", u"chip.png"],
                               u"[2:v]format=rgba[ov2];[0:v][ov2]overlay=0:0[vcomp]", u"[vcomp]")
        hoje = comando_de_hoje()
        for flag in (u"-crf", u"-preset", u"-c:a", u"-b:a", u"-ar", u"-threads", u"-pix_fmt", u"-level"):
            self.assertEqual(a[a.index(flag) + 1], hoje[hoje.index(flag) + 1], flag)
        self.assertIn(u"-shortest", a)
        self.assertEqual(a[a.index(u"-map") + 1], u"[vout]")


class TestNoRenderOMeioDesaparece(unittest.TestCase):
    u"""O render de ponta a ponta com `rodar` falso: so um encode do video inteiro."""

    def monta(self, pasta, camadas):
        import json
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
        with io.open(os.path.join(pasta, u"_composicao.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"camadas": camadas}))
        chamadas = []

        def falso_rodar(cmd, erro):
            chamadas.append(list(cmd))
            with io.open(cmd[-1], "wb") as f:
                f.write(b"video")
            return u""

        return tk, chamadas, falso_rodar

    def roda(self, camadas):
        import tempfile
        pasta = tempfile.mkdtemp(prefix=u"fase1b_render_")
        tk, chamadas, falso = self.monta(pasta, camadas)
        velho_r, velho_c = R.rodar, compor.rodar
        R.rodar = falso
        compor.rodar = falso
        try:
            R.renderizar(tk, os.path.join(pasta, u"timeline.json"),
                         os.path.join(pasta, u"narracao.wav"), os.path.join(pasta, u"legendas.ass"),
                         os.path.join(pasta, u"final.mp4"), os.path.join(pasta, u"trab"),
                         os.path.join(pasta, u"_composicao.json"))
        finally:
            R.rodar, compor.rodar = velho_r, velho_c
        return chamadas

    def finais(self, chamadas):
        return [c for c in chamadas if u"-shortest" in c]

    def test_caixinha_e_chip_nao_geram_mais_passada_de_composicao(self):
        chamadas = self.roda([CAIXINHA, CHIP])
        self.assertEqual([c for c in chamadas if u"camada_01.mp4" in c[-1]], [])
        fc = self.finais(chamadas)[0]
        fc = fc[fc.index(u"-filter_complex") + 1]
        self.assertIn(u"[0:v][ov2]overlay=", fc)
        self.assertIn(u"[t2][ov3]overlay=", fc)
        self.assertIn(u"subtitles='legendas.ass'", fc)

    def test_o_fundo_continua_na_passada_dele_e_o_png_vai_para_o_final(self):
        chamadas = self.roda([FUNDO, CHIP])
        self.assertEqual(len([c for c in chamadas if u"camada_01.mp4" in c[-1]]), 1)
        fc = self.finais(chamadas)[0]
        fc = fc[fc.index(u"-filter_complex") + 1]
        self.assertIn(u"[0:v][ov2]overlay=", fc)

    def test_com_camada_a_cadeia_devolve_yuv420p_antes_do_tpad(self):
        u"""A composicao entregava um arquivo yuv420p; com a cadeia aqui dentro o overlay sai num
        formato com alfa e o gblur, o subtitles e o fade passariam a trabalhar nele. Medido na fatia
        de 6 s em 18/11/2026: 16,3s sem o format contra 14,0s com ele."""
        chamadas = self.roda([CAIXINHA])
        fc = self.finais(chamadas)[0]
        fc = fc[fc.index(u"-filter_complex") + 1]
        self.assertIn(u"[vcomp]format=yuv420p,tpad=", fc)

    def test_sem_camada_o_passe_final_nao_ganha_format_nenhum(self):
        chamadas = self.roda([])
        fc = self.finais(chamadas)[0]
        fc = fc[fc.index(u"-filter_complex") + 1]
        self.assertIn(u"[0:v]tpad=", fc)
        self.assertNotIn(u"format=yuv420p", fc)

    def test_sem_camada_o_render_nao_toca_no_compor(self):
        chamadas = self.roda([])
        fc = self.finais(chamadas)[0]
        self.assertEqual(fc[fc.index(u"-filter_complex") + 1].count(u"overlay="), 0)

    def test_o_passe_final_roda_dentro_da_pasta_de_trabalho(self):
        u"""subtitles= e fontsdir= sao relativos; as entradas dos PNGs tem de ser absolutas."""
        chamadas = self.roda([CAIXINHA])
        final = self.finais(chamadas)[0]
        pngs = [a for a in final if a.endswith(u".png")]
        self.assertEqual(len(pngs), 1)
        self.assertTrue(os.path.isabs(pngs[0]), pngs[0])


if __name__ == "__main__":
    unittest.main()
