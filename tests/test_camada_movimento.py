# -*- coding: utf-8 -*-
u"""Movimento por camada: a posicao e o tamanho de uma sobreposicao variam ao longo da janela dela.

Ate aqui cada camada entrava numa posicao e ficava parada ate sumir: `x`, `y` e o tamanho eram
constantes durante o `de`..`ate`. O ffmpeg ja sabe fazer o contrario: o `overlay` aceita expressao
em x e y com a variavel `t`, e o `scale` com `eval=frame` aceita a mesma variavel. Entao uma
posicao que varia e uma expressao, nao um recurso novo.

O formato escolhido e uma lista de pontos no dicionario da camada, no tempo absoluto do video (o
mesmo de `de` e `ate`):

    "movimento": [{"t": 0, "x": 0.2, "y": 0.5, "escala": 1.0}, {"t": 3, "x": 0.8, "escala": 1.4}]

`x` e `y` sao fracoes da tela onde fica o CENTRO da camada (o `y` do chip ja era assim), `escala` e
um multiplicador do tamanho de hoje, e cada ponto pode trazer so alguns dos tres. Cada eixo e
interpolado so entre os pontos que o trazem; um eixo que nenhum ponto traz continua exatamente
como era.

Duas coisas sao inegociaveis e viram o primeiro bloco de testes: camada SEM movimento produz a
cadeia de filtro de hoje, argumento por argumento (os golden abaixo foram capturados do compor.py
de 18/11/2026, antes desta mudanca, por um script que rodou o codigo velho), e a montagem vale nos
dois caminhos, na passada propria do compor e na cadeia do passe final, porque os dois usam o
mesmo `filtro_png`.

Os testes de string provam a montagem. Para provar que a expressao e ACEITA pelo ffmpeg e que a
camada anda de verdade, o ultimo bloco renderiza um video preto de 1 a 2 s, extrai quadros e mede
onde esta o pixel claro da camada.
"""
import contextlib
import io
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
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
CAIXINHA_C = {u"tipo": u"caixinha", u"texto": u"olha isso", u"estilo": u"escuro",
              u"cabecalho": u"Pergunta", u"posicao": u"centro", u"de": 1.5, u"ate": 6}
CHIP = {u"tipo": u"chip", u"texto": u"150 guias visuais", u"y": 0.62, u"de": 0, u"ate": 8.17}
CHIP2 = {u"tipo": u"chip", u"texto": u"sem janela", u"y": 0.4, u"de": 2.5, u"ate": None}
FUNDO = {u"tipo": u"fundo", u"video": u"fundo.mp4", u"de": 0, u"ate": None}

PIP_DICT = {u"tipo": u"pip", u"alfa": {u"rgb": u"pessoa_rgb.mp4", u"mask": u"pessoa_alpha.mp4"},
            u"canto": u"esq", u"tamanho": 0.42, u"de": 0, u"ate": None}
PIP_ALFA = {u"tipo": u"pip", u"video": u"pessoa.mov", u"alfa": True, u"canto": u"dir", u"tamanho": 0.3,
            u"margem": 30, u"margem_baixo": 60, u"de": 1.5, u"ate": 6}
PIP_QUADRO = {u"tipo": u"pip", u"video": u"take.mp4", u"alfa": False, u"canto": u"esq", u"tamanho": 0.5,
              u"margem": 20, u"de": 0, u"ate": 4}


# ---------- o que o compor.py produzia ANTES do movimento (capturado do codigo velho) ----------
GOLDEN_FC_FINAL = (
    u"[2:v]format=rgba,fade=in:st=0:d=0.2:alpha=1,fade=out:st=7.92:d=0.25:alpha=1[ov2];"
    u"[3:v]format=rgba,fade=in:st=0:d=0.15:alpha=1,fade=out:st=8.02:d=0.15:alpha=1[ov3];"
    u"[4:v]format=rgba,fade=in:st=2.5:d=0.15:alpha=1[ov4];"
    u"[5:v]format=rgba,fade=in:st=1.5:d=0.2:alpha=1,fade=out:st=5.75:d=0.25:alpha=1[ov5];"
    u"[0:v][ov2]overlay=(main_w-overlay_w)/2:260:enable='between(t,0,8.17)':format=auto:shortest=1[t2];"
    u"[t2][ov3]overlay=(main_w-overlay_w)/2:main_h*0.62-overlay_h/2:enable='between(t,0,8.17)':format=auto:shortest=1[t3];"
    u"[t3][ov4]overlay=(main_w-overlay_w)/2:main_h*0.4-overlay_h/2:enable='gte(t,2.5)':format=auto:shortest=1[t4];"
    u"[t4][ov5]overlay=(main_w-overlay_w)/2:(main_h-overlay_h)/2:enable='between(t,1.5,6)':format=auto:shortest=1[vcomp]")
GOLDEN_ENTS_FINAL = [u"-framerate", u"30", u"-loop", u"1", u"-i", u"<TRAB>/caixinha_01.png",
                     u"-framerate", u"30", u"-loop", u"1", u"-i", u"<TRAB>/chip_02.png",
                     u"-framerate", u"30", u"-loop", u"1", u"-i", u"<TRAB>/chip_03.png",
                     u"-framerate", u"30", u"-loop", u"1", u"-i", u"<TRAB>/caixinha_04.png"]
GOLDEN_FC_PROPRIA = (
    u"[1:v]format=rgba,fade=in:st=0:d=0.2:alpha=1,fade=out:st=7.92:d=0.25:alpha=1[ov1];"
    u"[2:v]format=rgba,fade=in:st=0:d=0.15:alpha=1,fade=out:st=8.02:d=0.15:alpha=1[ov2];"
    u"[0:v][ov1]overlay=(main_w-overlay_w)/2:260:enable='between(t,0,8.17)':format=auto:shortest=1[t1];"
    u"[t1][ov2]overlay=(main_w-overlay_w)/2:main_h*0.62-overlay_h/2:enable='between(t,0,8.17)':format=auto:shortest=1")
GOLDEN_PIP = {
    u"dict": (PIP_DICT,
              u"[1:v][2:v]alphamerge,format=rgba,scale=453:-2:flags=lanczos[ov];"
              u"[0:v][ov]overlay=0:main_h-overlay_h-0:enable='gte(t,0)':format=auto:eof_action=pass"),
    u"alfa": (PIP_ALFA,
              u"[1:v]format=rgba,scale=324:-2:flags=lanczos[ov];"
              u"[0:v][ov]overlay=main_w-overlay_w-30:main_h-overlay_h-60:enable='between(t,1.5,6)':format=auto:eof_action=pass"),
    u"quadro": (PIP_QUADRO,
                u"[1:v]scale=540:-2:flags=lanczos,format=rgba,geq=lum='p(X,Y)':cb='p(X,Y)':cr='p(X,Y)':"
                u"a='if(lt(X,40)*lt(Y,40)*gt(hypot(40-X,40-Y),40)+gt(X,W-40)*lt(Y,40)*gt(hypot(X-(W-40),40-Y),40)"
                u"+lt(X,40)*gt(Y,H-40)*gt(hypot(40-X,Y-(H-40)),40)+gt(X,W-40)*gt(Y,H-40)*gt(hypot(X-(W-40),Y-(H-40)),40),0,255)'[ov];"
                u"[0:v][ov]overlay=20:main_h-overlay_h-0:enable='between(t,0,4)':format=auto:eof_action=pass"),
}


# ---------- leitura da string do filtro ----------
def overlays(fc):
    u"""[(x, y, enable)] de cada overlay do grafo, sem as aspas."""
    achados = re.findall(r"overlay=((?:'[^']*'|[^:'])*):((?:'[^']*'|[^:'])*):enable='([^']*)'", fc)
    return [(x.strip(u"'"), y.strip(u"'"), en) for x, y, en in achados]


def cadeias(fc):
    u"""{numero da entrada: lista de filtros} das cadeias `[N:v]...[ovN]` do grafo."""
    saida = {}
    for seg in fc.split(u";"):
        m = re.match(r"\[(\d+):v\](.*)\[ov\1\]$", seg)
        if m: saida[int(m.group(1))] = separar_filtros(m.group(2))
    return saida


def separar_filtros(cadeia):
    u"""Quebra `a=1,b='x,y',c` nas virgulas de fora das aspas."""
    partes, atual, aspas = [], u"", False
    for ch in cadeia:
        if ch == u"'": aspas = not aspas
        if ch == u"," and not aspas:
            partes.append(atual); atual = u""
        else:
            atual += ch
    partes.append(atual)
    return partes


def avalia(expr, **v):
    u"""Avalia uma expressao do ffmpeg (o subconjunto que o compor emite) em Python."""
    py = re.sub(r"\bif\(", u"se(", expr.strip(u"'"))
    env = {u"se": lambda c, a, b: a if c else b,
           u"lt": lambda a, b: 1 if a < b else 0, u"lte": lambda a, b: 1 if a <= b else 0,
           u"gt": lambda a, b: 1 if a > b else 0, u"gte": lambda a, b: 1 if a >= b else 0,
           u"between": lambda x, a, b: 1 if a <= x <= b else 0,
           u"max": max, u"min": min, u"round": lambda x: int(math.floor(x + 0.5)),
           u"clip": lambda x, a, b: max(a, min(b, x))}
    env.update(v)
    return eval(py, {u"__builtins__": {}}, env)


def linear(pontos, t):
    u"""Referencia independente: interpolacao linear por trechos, segurando as pontas."""
    pontos = sorted(pontos)
    if t <= pontos[0][0]: return pontos[0][1]
    for (t0, v0), (t1, v1) in zip(pontos, pontos[1:]):
        if t <= t1: return v0 + (v1 - v0) * (t - t0) / float(t1 - t0)
    return pontos[-1][1]


class Base(unittest.TestCase):
    def setUp(self):
        self.trabalho = tempfile.mkdtemp(prefix=u"keyframe_")
        self.addCleanup(shutil.rmtree, self.trabalho, True)

    def itens(self, camadas):
        return compor.itens_png([(i, c) for i, c in enumerate(camadas, 1)], self.trabalho)

    def monta(self, camadas, indice=2, saida=u"[vcomp]"):
        return compor.filtro_png(self.itens(camadas), u"[0:v]", indice, saida)

    def centro_x(self, fc, k, t, ow=400, oh=200):
        x, _y, _en = overlays(fc)[k]
        return avalia(x, t=t, main_w=1080, main_h=1920, overlay_w=ow, overlay_h=oh) + ow / 2.0

    def centro_y(self, fc, k, t, ow=400, oh=200):
        _x, y, _en = overlays(fc)[k]
        return avalia(y, t=t, main_w=1080, main_h=1920, overlay_w=ow, overlay_h=oh) + oh / 2.0


# =====================================================================================
# 1. camada sem movimento = a cadeia de hoje, argumento por argumento
# =====================================================================================
class TestSemMovimentoEIdenticoAHoje(Base):
    def cadeia_final(self, camadas):
        ents, fc, rot = self.monta(camadas)
        return [a.replace(self.trabalho, u"<TRAB>") for a in ents], fc, rot

    def test_a_cadeia_do_passe_final_sem_movimento_e_a_de_hoje(self):
        ents, fc, rot = self.cadeia_final([CAIXINHA, CHIP, CHIP2, CAIXINHA_C])
        self.assertEqual(fc, GOLDEN_FC_FINAL)
        self.assertEqual(ents, GOLDEN_ENTS_FINAL)
        self.assertEqual(rot, u"[vcomp]")

    def test_a_cadeia_da_passada_propria_sem_movimento_e_a_de_hoje(self):
        _e, fc, rot = compor.filtro_png(self.itens([CAIXINHA, CHIP]), u"[0:v]", 1, None)
        self.assertEqual(fc, GOLDEN_FC_PROPRIA)
        self.assertEqual(rot, u"")   # sem saida, o ultimo overlay fica sem rotulo

    def test_movimento_vazio_ou_nulo_tambem_e_sem_movimento(self):
        for vazio in ([], None):
            camadas = [dict(CAIXINHA, movimento=vazio), dict(CHIP, movimento=vazio),
                       dict(CHIP2, movimento=vazio), dict(CAIXINHA_C, movimento=vazio)]
            _e, fc, _r = self.cadeia_final(camadas)
            self.assertEqual(fc, GOLDEN_FC_FINAL, repr(vazio))

    def test_a_chave_movimento_nao_vaza_para_o_png(self):
        u"""O PNG da caixinha e gerado a partir do texto e do estilo: movimento nao mexe nele."""
        a = compor._png_da_camada(CAIXINHA, self.trabalho, 1)
        b = compor._png_da_camada(dict(CAIXINHA, movimento=[{u"t": 0, u"x": 0.3}, {u"t": 2, u"x": 0.7}]),
                                  self.trabalho, 2)
        with io.open(a[0], "rb") as fa, io.open(b[0], "rb") as fb:
            self.assertEqual(fa.read(), fb.read())


class TestPipSemMovimentoEIdenticoAHoje(unittest.TestCase):
    def setUp(self):
        self.chamadas = []
        self._rodar, self._dur = compor.rodar, compor.duracao
        compor.rodar = self.falso_rodar
        compor.duracao = lambda p: 5.0
        self.addCleanup(self.devolver)
        self.trabalho = tempfile.mkdtemp(prefix=u"keyframe_pip_")
        self.addCleanup(shutil.rmtree, self.trabalho, True)

    def devolver(self):
        compor.rodar, compor.duracao = self._rodar, self._dur

    def falso_rodar(self, cmd, erro):
        self.chamadas.append(list(cmd))
        with io.open(cmd[-1], "wb") as f: f.write(b"video")
        return u""

    def pip(self, c):
        del self.chamadas[:]
        compor._pip(u"ffmpeg", u"entrada.mp4", os.path.join(self.trabalho, u"saida.mp4"), c)
        cmd = self.chamadas[0]
        return cmd[cmd.index(u"-filter_complex") + 1], cmd

    def test_as_tres_variantes_do_pip_sem_movimento_sao_as_de_hoje(self):
        for nome, (camada, esperado) in sorted(GOLDEN_PIP.items()):
            fc, _cmd = self.pip(camada)
            self.assertEqual(fc, esperado, nome)

    def test_movimento_vazio_no_pip_tambem_nao_muda_nada(self):
        for nome, (camada, esperado) in sorted(GOLDEN_PIP.items()):
            fc, _cmd = self.pip(dict(camada, movimento=[]))
            self.assertEqual(fc, esperado, nome)

    def test_o_resto_do_comando_do_pip_nao_muda(self):
        _fc, cmd = self.pip(PIP_ALFA)
        self.assertEqual(cmd[cmd.index(u"-itsoffset") + 1], u"1.5")
        self.assertIn(u"-t", cmd)


# =====================================================================================
# 2. posicao que varia (PNG: caixinha e chip)
# =====================================================================================
class TestPosicaoQueVaria(Base):
    def test_dois_pontos_de_posicao_geram_expressao_com_a_variavel_de_tempo(self):
        cam = dict(CHIP, movimento=[{u"t": 0, u"x": 0.2, u"y": 0.5}, {u"t": 4, u"x": 0.8, u"y": 0.3}])
        _e, fc, _r = self.monta([cam])
        (x, y, _en), = overlays(fc)
        self.assertRegex(x, r"\bt\b")
        self.assertRegex(y, r"\bt\b")

    def test_a_expressao_com_virgula_vai_entre_aspas_para_nao_quebrar_a_cadeia(self):
        u"""Fora de aspas, a virgula separaria filtros do grafo; o `enable` ja era assim."""
        cam = dict(CHIP, movimento=[{u"t": 0, u"x": 0.2}, {u"t": 4, u"x": 0.8}])
        _e, fc, _r = self.monta([cam])
        self.assertRegex(fc, r"overlay='[^']*,[^']*':")

    def test_o_overlay_seguinte_continua_achando_o_rotulo_anterior(self):
        cam = dict(CHIP, movimento=[{u"t": 0, u"x": 0.2}, {u"t": 4, u"x": 0.8}])
        _e, fc, _r = self.monta([CAIXINHA, cam])
        self.assertIn(u"[0:v][ov2]overlay=", fc)
        self.assertIn(u"[t2][ov3]overlay=", fc)
        self.assertTrue(fc.endswith(u"[vcomp]"))

    def test_a_posicao_no_primeiro_instante_e_a_do_primeiro_ponto(self):
        cam = dict(CHIP, de=1, ate=9, movimento=[{u"t": 1, u"x": 0.2, u"y": 0.7}, {u"t": 5, u"x": 0.8, u"y": 0.3}])
        _e, fc, _r = self.monta([cam])
        self.assertAlmostEqual(self.centro_x(fc, 0, 1), 0.2 * 1080, delta=0.6)
        self.assertAlmostEqual(self.centro_y(fc, 0, 1), 0.7 * 1920, delta=0.6)

    def test_a_posicao_no_ultimo_instante_e_a_do_ultimo_ponto(self):
        cam = dict(CHIP, de=1, ate=9, movimento=[{u"t": 1, u"x": 0.2, u"y": 0.7}, {u"t": 9, u"x": 0.8, u"y": 0.3}])
        _e, fc, _r = self.monta([cam])
        self.assertAlmostEqual(self.centro_x(fc, 0, 9), 0.8 * 1080, delta=0.6)
        self.assertAlmostEqual(self.centro_y(fc, 0, 9), 0.3 * 1920, delta=0.6)

    def test_antes_do_primeiro_ponto_segura_o_primeiro_valor(self):
        u"""A camada comeca em `de` mas o primeiro ponto pode vir depois: ate la ela fica parada nele."""
        cam = dict(CHIP, de=0, ate=9, movimento=[{u"t": 3, u"x": 0.25}, {u"t": 6, u"x": 0.75}])
        _e, fc, _r = self.monta([cam])
        for t in (0, 1.5, 3):
            self.assertAlmostEqual(self.centro_x(fc, 0, t), 0.25 * 1080, delta=0.6, msg=str(t))

    def test_depois_do_ultimo_ponto_segura_o_ultimo_valor(self):
        cam = dict(CHIP, de=0, ate=9, movimento=[{u"t": 1, u"x": 0.25}, {u"t": 4, u"x": 0.75}])
        _e, fc, _r = self.monta([cam])
        for t in (4, 6, 9):
            self.assertAlmostEqual(self.centro_x(fc, 0, t), 0.75 * 1080, delta=0.6, msg=str(t))

    def test_dois_pontos_interpolam_em_linha_reta(self):
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": 2, u"x": 0.2}, {u"t": 6, u"x": 0.8}])
        _e, fc, _r = self.monta([cam])
        self.assertAlmostEqual(self.centro_x(fc, 0, 4), 0.5 * 1080, delta=0.6)
        self.assertAlmostEqual(self.centro_x(fc, 0, 3), 0.35 * 1080, delta=0.6)

    def test_tres_pontos_interpolam_no_trecho_certo(self):
        pts = [(0, 0.2), (2, 0.8), (6, 0.5)]
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": t, u"x": x} for t, x in pts])
        _e, fc, _r = self.monta([cam])
        self.assertAlmostEqual(self.centro_x(fc, 0, 1), 0.5 * 1080, delta=0.6)    # meio do 1o trecho
        self.assertAlmostEqual(self.centro_x(fc, 0, 2), 0.8 * 1080, delta=0.6)    # no ponto do meio
        self.assertAlmostEqual(self.centro_x(fc, 0, 4), 0.65 * 1080, delta=0.6)   # meio do 2o trecho, descendo
        self.assertAlmostEqual(self.centro_x(fc, 0, 6), 0.5 * 1080, delta=0.6)
        self.assertAlmostEqual(self.centro_x(fc, 0, 7.5), 0.5 * 1080, delta=0.6)  # depois do ultimo

    def test_quatro_pontos_batem_com_a_referencia_em_todo_o_percurso(self):
        pts = [(0.5, 0.1), (2.0, 0.9), (3.25, 0.4), (7.0, 0.6)]
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": t, u"y": y} for t, y in pts])
        _e, fc, _r = self.monta([cam])
        for k in range(0, 33):
            t = k * 0.25
            self.assertAlmostEqual(self.centro_y(fc, 0, t), linear(pts, t) * 1920, delta=0.7, msg=str(t))

    def test_pontos_fora_de_ordem_sao_ordenados_pelo_tempo(self):
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": 6, u"x": 0.8}, {u"t": 2, u"x": 0.2}])
        _e, fc, _r = self.monta([cam])
        self.assertAlmostEqual(self.centro_x(fc, 0, 4), 0.5 * 1080, delta=0.6)

    def test_a_posicao_negativa_deixa_a_camada_entrar_de_fora_da_tela(self):
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": 0, u"x": -0.2}, {u"t": 2, u"x": 0.5}])
        _e, fc, _r = self.monta([cam])
        self.assertAlmostEqual(self.centro_x(fc, 0, 0), -0.2 * 1080, delta=0.6)

    def test_um_ponto_so_e_posicao_fixa(self):
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": 3, u"x": 0.3, u"y": 0.4}])
        _e, fc, _r = self.monta([cam])
        (x, y, _en), = overlays(fc)
        self.assertNotRegex(x, r"\bt\b")
        self.assertNotRegex(y, r"\bt\b")
        for t in (0, 3, 8):
            self.assertAlmostEqual(self.centro_x(fc, 0, t), 0.3 * 1080, delta=0.6)
            self.assertAlmostEqual(self.centro_y(fc, 0, t), 0.4 * 1920, delta=0.6)

    def test_o_ponto_unico_de_y_e_o_y_do_chip_de_hoje(self):
        u"""O chip ja posicionava o CENTRO numa fracao da altura: o ponto unico fala a mesma lingua."""
        cam = dict(CHIP, movimento=[{u"t": 1, u"y": 0.62}])
        _e, fc, _r = self.monta([cam])
        self.assertEqual(overlays(fc)[0][1], u"main_h*0.62-overlay_h/2")

    def test_o_eixo_sem_ponto_continua_exatamente_como_era(self):
        u"""Movimento so em x: o y da caixinha segue em 260 e o do chip em main_h*0.62-overlay_h/2."""
        mov = [{u"t": 0, u"x": 0.2}, {u"t": 4, u"x": 0.8}]
        _e, fc, _r = self.monta([dict(CAIXINHA, movimento=mov), dict(CHIP, movimento=mov)])
        self.assertEqual(overlays(fc)[0][1], u"260")
        self.assertEqual(overlays(fc)[1][1], u"main_h*0.62-overlay_h/2")
        mov_y = [{u"t": 0, u"y": 0.2}, {u"t": 4, u"y": 0.8}]
        _e, fc, _r = self.monta([dict(CAIXINHA, movimento=mov_y)])
        self.assertEqual(overlays(fc)[0][0], u"(main_w-overlay_w)/2")

    def test_pontos_parciais_cada_eixo_interpola_so_entre_os_seus(self):
        u"""x aparece em t=0 e t=6; y so em t=2 e t=4. Cada eixo ignora os pontos do outro."""
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": 0, u"x": 0.1}, {u"t": 2, u"y": 0.2},
                                                 {u"t": 4, u"y": 0.6}, {u"t": 6, u"x": 0.7}])
        _e, fc, _r = self.monta([cam])
        self.assertAlmostEqual(self.centro_x(fc, 0, 3), 0.4 * 1080, delta=0.6)
        self.assertAlmostEqual(self.centro_y(fc, 0, 3), 0.4 * 1920, delta=0.6)
        self.assertAlmostEqual(self.centro_y(fc, 0, 1), 0.2 * 1920, delta=0.6)   # antes do 1o ponto de y

    def test_o_valor_e_arredondado_em_quatro_casas_sem_notacao_cientifica(self):
        cam = dict(CHIP, movimento=[{u"t": 0, u"x": 1.0 / 3}, {u"t": 4, u"x": 2.0 / 3}])
        _e, fc, _r = self.monta([cam])
        x = overlays(fc)[0][0]
        self.assertNotIn(u"e-", x)
        self.assertNotIn(u"0.3333333", x)


# =====================================================================================
# 3. tamanho que varia
# =====================================================================================
def filtro_scale(fc, n):
    u"""O filtro `scale=` da cadeia da entrada n, ou None."""
    for f in cadeias(fc).get(n, []):
        if f.startswith(u"scale="): return f
    return None


def lado(scale, eixo):
    u"""A expressao do lado `w` ou `h` de um `scale=`, sem as aspas; falha com a razao se nao houver."""
    assert scale is not None, u"nao ha filtro scale na cadeia"
    m = re.search(r"%s='([^']*)'" % eixo, scale)
    assert m, u"o scale nao tem %s='...': %s" % (eixo, scale)
    return m.group(1)


class TestTamanhoQueVaria(Base):
    def test_sem_escala_nenhuma_nao_ha_filtro_scale(self):
        cam = dict(CHIP, movimento=[{u"t": 0, u"x": 0.2}, {u"t": 4, u"x": 0.8}])
        _e, fc, _r = self.monta([cam])
        self.assertIsNone(filtro_scale(fc, 2))

    def test_dois_pontos_de_escala_geram_scale_por_quadro(self):
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": 0, u"escala": 1.0}, {u"t": 4, u"escala": 1.5}])
        _e, fc, _r = self.monta([cam])
        sc = filtro_scale(fc, 2)
        self.assertIsNotNone(sc)
        self.assertIn(u"eval=frame", sc)

    def test_a_escala_multiplica_o_tamanho_do_png(self):
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": 0, u"escala": 1.0}, {u"t": 4, u"escala": 1.5}])
        _e, fc, _r = self.monta([cam])
        sc = filtro_scale(fc, 2)
        for t, fator in ((0, 1.0), (2, 1.25), (4, 1.5), (7, 1.5)):
            self.assertAlmostEqual(avalia(lado(sc, u"w"), iw=800, ih=200, t=t), 800 * fator, delta=1, msg=str(t))
            self.assertAlmostEqual(avalia(lado(sc, u"h"), iw=800, ih=200, t=t), 200 * fator, delta=1, msg=str(t))

    def test_encolher_tambem_vale(self):
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": 0, u"escala": 1.0}, {u"t": 4, u"escala": 0.5}])
        _e, fc, _r = self.monta([cam])
        sc = filtro_scale(fc, 2)
        self.assertAlmostEqual(avalia(lado(sc, u"w"), iw=800, ih=200, t=4), 400, delta=1)

    def test_a_escala_nunca_chega_a_zero_pixel(self):
        u"""Largura 0 e erro do ffmpeg, nao imagem pequena."""
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": 0, u"escala": 1.0}, {u"t": 4, u"escala": 0.01}])
        _e, fc, _r = self.monta([cam])
        sc = filtro_scale(fc, 2)
        self.assertGreaterEqual(avalia(lado(sc, u"w"), iw=100, ih=50, t=4), 2)
        self.assertGreaterEqual(avalia(lado(sc, u"h"), iw=100, ih=50, t=4), 2)

    def test_tres_pontos_de_escala_interpolam_no_trecho_certo(self):
        pts = [(0, 1.0), (2, 2.0), (6, 1.0)]
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": t, u"escala": e} for t, e in pts])
        _e, fc, _r = self.monta([cam])
        sc = filtro_scale(fc, 2)
        for t in (0, 1, 2, 3, 4, 5, 6, 7):
            self.assertAlmostEqual(avalia(lado(sc, u"w"), iw=1000, ih=100, t=t), 1000 * linear(pts, t), delta=1, msg=str(t))

    def test_um_ponto_de_escala_e_tamanho_fixo_sem_eval_por_quadro(self):
        cam = dict(CHIP, movimento=[{u"t": 2, u"escala": 1.4}])
        _e, fc, _r = self.monta([cam])
        sc = filtro_scale(fc, 2)
        self.assertIsNotNone(sc)
        self.assertNotIn(u"eval=frame", sc)
        self.assertNotRegex(lado(sc, u"w"), r"\bt\b")
        self.assertAlmostEqual(avalia(lado(sc, u"w"), iw=800, ih=200), 1120, delta=1)

    def test_escala_constante_um_nao_gasta_filtro_nenhum(self):
        for mov in ([{u"t": 0, u"escala": 1.0}], [{u"t": 0, u"escala": 1.0}, {u"t": 4, u"escala": 1.0}]):
            _e, fc, _r = self.monta([dict(CHIP, movimento=mov)])
            self.assertIsNone(filtro_scale(fc, 2), repr(mov))

    def test_o_scale_vem_depois_dos_fades_para_que_eles_vejam_o_png_de_sempre(self):
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": 0, u"escala": 1.0}, {u"t": 4, u"escala": 1.5}])
        _e, fc, _r = self.monta([cam])
        nomes = [f.split(u"=")[0] for f in cadeias(fc)[2]]
        self.assertEqual(nomes, [u"format", u"fade", u"fade", u"scale"])

    def test_posicao_e_escala_juntas(self):
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": 0, u"x": 0.2, u"y": 0.3, u"escala": 1.0},
                                                 {u"t": 4, u"x": 0.8, u"y": 0.6, u"escala": 2.0}])
        _e, fc, _r = self.monta([cam])
        self.assertIsNotNone(filtro_scale(fc, 2))
        self.assertAlmostEqual(self.centro_x(fc, 0, 2), 0.5 * 1080, delta=0.6)
        self.assertAlmostEqual(self.centro_y(fc, 0, 2), 0.45 * 1920, delta=0.6)

    def test_o_centro_acompanha_o_tamanho_porque_a_posicao_usa_overlay_w(self):
        u"""Com a camada crescendo, o centro continua no mesmo ponto: x e main_w*f - overlay_w/2."""
        cam = dict(CHIP, de=0, ate=8, movimento=[{u"t": 0, u"x": 0.5, u"escala": 1.0}, {u"t": 4, u"x": 0.5, u"escala": 2.0}])
        _e, fc, _r = self.monta([cam])
        for ow in (400, 800):
            self.assertAlmostEqual(self.centro_x(fc, 0, 3, ow=ow), 540, delta=0.6)


# =====================================================================================
# 4. janela de tempo, ordem e o que se recusa
# =====================================================================================
class TestMovimentoEJanelaDeTempo(Base):
    MOV = [{u"t": 1, u"x": 0.2, u"escala": 1.0}, {u"t": 5, u"x": 0.8, u"escala": 1.5}]

    def test_fora_da_janela_a_camada_continua_desligada(self):
        u"""O movimento e so a posicao: quem liga e desliga a camada continua sendo o enable."""
        _e, fc, _r = self.monta([dict(CHIP, de=1, ate=6, movimento=self.MOV)])
        self.assertEqual(overlays(fc)[0][2], u"between(t,1,6)")

    def test_sem_ate_o_enable_e_o_de_hoje(self):
        _e, fc, _r = self.monta([dict(CHIP2, movimento=[{u"t": 3, u"x": 0.2}, {u"t": 9, u"x": 0.8}])])
        self.assertEqual(overlays(fc)[0][2], u"gte(t,2.5)")

    def test_os_fades_de_entrada_e_saida_continuam(self):
        _e, fc, _r = self.monta([dict(CHIP, de=1, ate=6, movimento=self.MOV)])
        filtros = cadeias(fc)[2]
        self.assertIn(u"fade=in:st=1:d=0.15:alpha=1", filtros)
        self.assertIn(u"fade=out:st=5.85:d=0.15:alpha=1", filtros)

    def test_overlay_continua_com_shortest_e_format_auto(self):
        _e, fc, _r = self.monta([dict(CHIP, de=1, ate=6, movimento=self.MOV)])
        self.assertIn(u":format=auto:shortest=1", fc)


class TestPontoForaDaJanela(Base):
    u"""Decisao: ponto fora de `de`..`ate` e RECUSADO (ValueError), nao encaixado.

    Encaixar mudaria o tempo que o operador desenhou sem avisar (um ponto em t=9 numa janela que
    acaba em 8 viraria t=8 e a camada correria mais depressa), e deixar solto faria a camada sumir
    no meio do deslize. Recusar e barato: o `camadas_para_o_final` ja valida antes de qualquer
    encode, e a interface pode chamar `validar_movimentos` ao salvar."""

    def recusa(self, camada, trecho):
        with self.assertRaises(ValueError) as ctx:
            self.itens([camada])
        self.assertIn(trecho, str(ctx.exception))

    def test_ponto_depois_do_fim_da_janela_e_recusado(self):
        self.recusa(dict(CHIP, de=0, ate=8, movimento=[{u"t": 0, u"x": 0.2}, {u"t": 9, u"x": 0.8}]), u"janela")

    def test_ponto_antes_do_inicio_da_janela_e_recusado(self):
        self.recusa(dict(CHIP, de=2, ate=8, movimento=[{u"t": 1, u"x": 0.2}, {u"t": 5, u"x": 0.8}]), u"janela")

    def test_ponto_exatamente_nas_bordas_vale(self):
        _e, fc, _r = self.monta([dict(CHIP, de=2, ate=8, movimento=[{u"t": 2, u"x": 0.2}, {u"t": 8, u"x": 0.8}])])
        self.assertAlmostEqual(self.centro_x(fc, 0, 2), 0.2 * 1080, delta=0.6)
        self.assertAlmostEqual(self.centro_x(fc, 0, 8), 0.8 * 1080, delta=0.6)

    def test_sem_ate_so_o_inicio_limita(self):
        _e, fc, _r = self.monta([dict(CHIP2, movimento=[{u"t": 2.5, u"x": 0.2}, {u"t": 90, u"x": 0.8}])])
        self.assertAlmostEqual(self.centro_x(fc, 0, 90), 0.8 * 1080, delta=0.6)
        self.recusa(dict(CHIP2, movimento=[{u"t": 1, u"x": 0.2}, {u"t": 5, u"x": 0.8}]), u"janela")

    def test_a_mensagem_diz_a_camada_o_ponto_e_a_janela(self):
        with self.assertRaises(ValueError) as ctx:
            self.itens([dict(CHIP, de=0, ate=8, movimento=[{u"t": 0, u"x": 0.2}, {u"t": 9, u"x": 0.8}])])
        msg = str(ctx.exception)
        for trecho in (u"chip", u"t=9", u"0..8"):
            self.assertIn(trecho, msg)


class TestMovimentoMalFormado(Base):
    def recusa(self, mov, trecho=None, camada=CHIP):
        with self.assertRaises(ValueError) as ctx:
            self.itens([dict(camada, de=0, ate=8, movimento=mov)])
        if trecho: self.assertIn(trecho, str(ctx.exception))

    def test_chave_desconhecida_e_recusada_em_vez_de_ignorada(self):
        u"""`tamanho` no lugar de `escala` nao pode virar uma camada que nao se mexe e ninguem sabe por que."""
        self.recusa([{u"t": 0, u"tamanho": 0.5}, {u"t": 2, u"tamanho": 0.9}], u"tamanho")

    def test_x_em_pixels_e_recusado(self):
        self.recusa([{u"t": 0, u"x": 540}, {u"t": 2, u"x": 900}], u"fracao")

    def test_escala_zero_ou_negativa_e_recusada(self):
        self.recusa([{u"t": 0, u"escala": 0}, {u"t": 2, u"escala": 1}], u"escala")
        self.recusa([{u"t": 0, u"escala": -1}, {u"t": 2, u"escala": 1}], u"escala")

    def test_dois_pontos_do_mesmo_eixo_no_mesmo_instante_sao_recusados(self):
        self.recusa([{u"t": 1, u"x": 0.2}, {u"t": 1, u"x": 0.8}], u"mesmo instante")

    def test_dois_pontos_no_mesmo_instante_de_eixos_diferentes_valem(self):
        _e, fc, _r = self.monta([dict(CHIP, de=0, ate=8, movimento=[{u"t": 1, u"x": 0.2}, {u"t": 1, u"y": 0.3},
                                                                       {u"t": 4, u"x": 0.8}])])
        self.assertAlmostEqual(self.centro_x(fc, 0, 4), 0.8 * 1080, delta=0.6)

    def test_ponto_sem_valor_nenhum_e_recusado(self):
        self.recusa([{u"t": 0}, {u"t": 2, u"x": 0.5}], u"sem x, y nem escala")

    def test_ponto_sem_tempo_e_recusado(self):
        self.recusa([{u"x": 0.2}, {u"t": 2, u"x": 0.5}], u"sem o tempo")

    def test_tempo_que_nao_e_numero_e_recusado(self):
        self.recusa([{u"t": u"1s", u"x": 0.2}, {u"t": 2, u"x": 0.5}], u"o tempo")
        self.recusa([{u"t": True, u"x": 0.2}, {u"t": 2, u"x": 0.5}], u"o tempo")
        self.recusa([{u"t": float(u"nan"), u"x": 0.2}, {u"t": 2, u"x": 0.5}], u"o tempo")

    def test_valor_que_nao_e_numero_e_recusado(self):
        self.recusa([{u"t": 0, u"x": u"meio"}, {u"t": 2, u"x": 0.5}], u'"x"')
        self.recusa([{u"t": 0, u"x": None}, {u"t": 2, u"x": 0.5}], u'"x"')

    def test_movimento_que_nao_e_lista_e_recusado(self):
        self.recusa({u"t": 0, u"x": 0.2}, u"lista")

    def test_ponto_que_nao_e_dicionario_e_recusado(self):
        self.recusa([[0, 0.2], [2, 0.5]], u"ponto")

    def test_numero_em_texto_nao_vale(self):
        self.recusa([{u"t": 0, u"x": u"0.2"}, {u"t": 2, u"x": 0.5}], u'"x"')


class TestValidarOMovimentoCedo(Base):
    def test_validar_movimentos_percorre_todas_as_camadas(self):
        comp = {u"camadas": [FUNDO, CHIP, dict(CAIXINHA, movimento=[{u"t": 0, u"x": 540}, {u"t": 2, u"x": 900}])]}
        with self.assertRaises(ValueError):
            compor.validar_movimentos(comp)

    def test_validar_movimentos_aceita_composicao_sem_movimento_e_composicao_valida(self):
        compor.validar_movimentos({u"camadas": [FUNDO, CHIP, CAIXINHA]})
        compor.validar_movimentos({u"camadas": []})
        compor.validar_movimentos({})
        compor.validar_movimentos({u"camadas": [dict(CHIP, movimento=[{u"t": 0, u"x": 0.2}, {u"t": 4, u"x": 0.8}])]})

    def test_o_render_recusa_antes_de_gastar_um_encode_na_composicao(self):
        u"""`camadas_para_o_final` e a primeira coisa que o renderizar chama sobre as camadas, antes de
        compor.aplicar: um movimento invalido num PNG do rabo tem de cair ali, nao depois de minutos
        de encode das camadas que ficam em passada propria."""
        ruim = dict(CHIP, movimento=[{u"t": 0, u"x": 540}, {u"t": 2, u"x": 900}])
        with self.assertRaises(ValueError):
            compor.camadas_para_o_final({u"camadas": [FUNDO, ruim]})

    def test_camadas_para_o_final_nao_muda_a_divisao_por_causa_do_movimento(self):
        mov = [{u"t": 0, u"x": 0.2}, {u"t": 4, u"x": 0.8}]
        a = compor.camadas_para_o_final({u"camadas": [FUNDO, CAIXINHA, CHIP]})
        b = compor.camadas_para_o_final({u"camadas": [FUNDO, dict(CAIXINHA, movimento=mov), dict(CHIP, movimento=mov)]})
        self.assertEqual([c[u"tipo"] for c in a[0]], [c[u"tipo"] for c in b[0]])
        self.assertEqual([(i, c[u"tipo"]) for i, c in a[1]], [(i, c[u"tipo"]) for i, c in b[1]])


class TestAOrdemDasCamadas(Base):
    def test_a_ordem_dos_overlays_e_a_ordem_da_lista_com_movimento(self):
        u"""O overlay de cada item entra sobre o resultado do anterior: o ultimo da lista fica na frente."""
        mov = [{u"t": 2.5, u"x": 0.2}, {u"t": 4, u"x": 0.8}]   # dentro da janela das tres camadas
        _e, fc, _r = self.monta([dict(CAIXINHA, movimento=mov), CHIP, dict(CHIP2, movimento=mov)])
        self.assertLess(fc.index(u"[0:v][ov2]overlay="), fc.index(u"[t2][ov3]overlay="))
        self.assertLess(fc.index(u"[t2][ov3]overlay="), fc.index(u"[t3][ov4]overlay="))
        self.assertTrue(fc.endswith(u"[vcomp]"))

    def test_a_ordem_das_cadeias_de_entrada_acompanha_as_entradas(self):
        u"""Errar o numero da entrada nao da erro no ffmpeg: pega o stream errado."""
        mov = [{u"t": 0, u"escala": 1.0}, {u"t": 4, u"escala": 1.5}]
        ents, fc, _r = self.monta([dict(CAIXINHA, movimento=mov), dict(CHIP, movimento=mov)])
        self.assertEqual(sorted(cadeias(fc)), [2, 3])
        self.assertTrue(ents[5].endswith(u"caixinha_01.png"))
        self.assertTrue(ents[11].endswith(u"chip_02.png"))

    def test_camada_com_movimento_entre_duas_sem_movimento_nao_troca_a_vizinha(self):
        mov = [{u"t": 0, u"x": 0.2}, {u"t": 4, u"x": 0.8}]
        _e, fc, _r = self.monta([CAIXINHA, dict(CHIP, movimento=mov), CHIP2])
        xs = [x for x, _y, _en in overlays(fc)]
        self.assertEqual(xs[0], u"(main_w-overlay_w)/2")
        self.assertRegex(xs[1], r"\bt\b")
        self.assertEqual(xs[2], u"(main_w-overlay_w)/2")


# =====================================================================================
# 5. a mesma montagem nos dois caminhos
# =====================================================================================
class TestOsDoisCaminhos(Base):
    MOV = [{u"t": 0, u"x": 0.2, u"y": 0.4, u"escala": 1.0}, {u"t": 3, u"x": 0.8, u"y": 0.6, u"escala": 1.5},
           {u"t": 6, u"x": 0.5, u"escala": 1.0}]

    def camadas(self):
        return [dict(CAIXINHA, movimento=self.MOV), dict(CHIP, movimento=self.MOV)]

    def pecas(self, fc):
        u"""Tudo que e movimento: as expressoes de x e y, o enable e o scale de cada cadeia."""
        return overlays(fc), [filtro_scale(fc, n) for n in sorted(cadeias(fc))]

    def test_passada_propria_e_passe_final_montam_o_mesmo_movimento(self):
        _e, fc_p, _r = compor.filtro_png(self.itens(self.camadas()), u"[0:v]", 1, None)
        _e, fc_f, _r = compor.filtro_png(self.itens(self.camadas()), u"[0:v]", 2, u"[vcomp]")
        self.assertEqual(self.pecas(fc_p)[0], self.pecas(fc_f)[0])
        self.assertEqual(self.pecas(fc_p)[1], self.pecas(fc_f)[1])
        self.assertIsNotNone(self.pecas(fc_f)[1][0])

    def test_o_aplicar_chama_o_mesmo_filtro_png(self):
        u"""A passada propria do compor (grupo de PNGs antes de um fundo, ou compor.py na mao)."""
        chamadas = []
        velho = compor.rodar

        def falso(cmd, erro):
            chamadas.append(list(cmd))
            with io.open(cmd[-1], "wb") as f: f.write(b"video")
            return u""
        compor.rodar = falso
        try:
            entrada = os.path.join(self.trabalho, u"base.mp4")
            with io.open(entrada, "wb") as f: f.write(b"video")
            compor.aplicar(entrada, os.path.join(self.trabalho, u"saida.mp4"), {u"camadas": self.camadas()}, self.trabalho)
        finally:
            compor.rodar = velho
        self.assertEqual(len(chamadas), 1)
        fc = chamadas[0][chamadas[0].index(u"-filter_complex") + 1]
        _e, esperado, _r = compor.filtro_png(self.itens(self.camadas()), u"[0:v]", 1, None)
        self.assertEqual(fc, esperado)
        self.assertRegex(fc, r"\bt\b.*overlay")

    def test_o_aplicar_avisa_e_ignora_movimento_em_camada_que_nao_anda(self):
        u"""fundo, dividida, moldura e noticia ocupam a tela inteira ou tem geometria propria: o
        movimento delas e ignorado COM AVISO, e o filtro e o de sempre."""
        sem_movimento = {u"fundo": FUNDO,
                         u"dividida": {u"tipo": u"dividida", u"outro": u"outro.mp4", u"de": 0, u"ate": None},
                         u"moldura": {u"tipo": u"moldura", u"png": u"moldura.png", u"janela": [40, 300, 1000, 1200], u"de": 0, u"ate": None},
                         u"noticia": {u"tipo": u"noticia", u"manchete": u"Titulo", u"de": 0, u"ate": None}}
        entrada = os.path.join(self.trabalho, u"base.mp4")
        with io.open(entrada, "wb") as f: f.write(b"video")
        velho = compor.rodar
        try:
            for tipo, camada in sorted(sem_movimento.items()):
                chamadas = []

                def falso(cmd, erro):
                    chamadas.append(list(cmd))
                    with io.open(cmd[-1], "wb") as f: f.write(b"video")
                    return u""
                compor.rodar = falso
                saida = io.StringIO()
                with contextlib.redirect_stdout(saida):
                    compor.aplicar(entrada, os.path.join(self.trabalho, u"s_%s_a.mp4" % tipo), {u"camadas": [dict(camada, movimento=self.MOV)]}, self.trabalho)
                    compor.aplicar(entrada, os.path.join(self.trabalho, u"s_%s_b.mp4" % tipo), {u"camadas": [camada]}, self.trabalho)
                fcs = [c[c.index(u"-filter_complex") + 1] for c in chamadas]
                self.assertEqual(fcs[0], fcs[1], tipo)
                self.assertIn(u"nao aceita movimento", saida.getvalue(), tipo)
                self.assertIn(tipo, saida.getvalue())
        finally:
            compor.rodar = velho


class TestNoRenderDeVerdadeComRodarFalso(unittest.TestCase):
    u"""O renderizar.py de ponta a ponta com `rodar` falso: a cadeia com movimento chega ao passe final."""

    def roda(self, camadas):
        import json
        pasta = tempfile.mkdtemp(prefix=u"keyframe_render_")
        self.addCleanup(shutil.rmtree, pasta, True)
        tk = os.path.join(pasta, u"takes")
        os.makedirs(tk)
        for n in (u"a.mp4", u"b.mp4"):
            with io.open(os.path.join(tk, n), "wb") as f: f.write(b"video")
        for n, c in ((u"narracao.wav", b"audio"), (u"legendas.ass", b"Style: x,Impact,10\n")):
            with io.open(os.path.join(pasta, n), "wb") as f: f.write(c)
        with io.open(os.path.join(pasta, u"timeline.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"segments": [{u"path": u"a.mp4", u"start": 0.0, u"duration": 2.0},
                                              {u"path": u"b.mp4", u"start": 0.0, u"duration": 2.0}]}))
        with io.open(os.path.join(pasta, u"_composicao.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"camadas": camadas}))
        chamadas = []

        def falso(cmd, erro):
            chamadas.append(list(cmd))
            with io.open(cmd[-1], "wb") as f: f.write(b"video")
            return u""
        velho_r, velho_c = R.rodar, compor.rodar
        R.rodar = falso
        compor.rodar = falso
        try:
            R.renderizar(tk, os.path.join(pasta, u"timeline.json"), os.path.join(pasta, u"narracao.wav"),
                         os.path.join(pasta, u"legendas.ass"), os.path.join(pasta, u"final.mp4"),
                         os.path.join(pasta, u"trab"), os.path.join(pasta, u"_composicao.json"))
        finally:
            R.rodar, compor.rodar = velho_r, velho_c
        return chamadas

    def fc_final(self, chamadas):
        final = [c for c in chamadas if u"-shortest" in c][0]
        return final[final.index(u"-filter_complex") + 1]

    def test_o_movimento_do_rabo_de_pngs_chega_ao_passe_final(self):
        mov = [{u"t": 0, u"x": 0.2, u"escala": 1.0}, {u"t": 3, u"x": 0.8, u"escala": 1.5}]
        chamadas = self.roda([dict(CAIXINHA, ate=3.5, movimento=mov), dict(CHIP, ate=3.5)])
        fc = self.fc_final(chamadas)
        self.assertIn(u"scale=", fc)
        self.assertRegex(fc, r"\[0:v\]\[ov2\]overlay='[^']*\bt\b")
        self.assertIn(u"[t2][ov3]overlay=(main_w-overlay_w)/2:main_h*0.62-overlay_h/2:", fc)
        self.assertIn(u"[vcomp]format=yuv420p,tpad=", fc)

    def test_o_fundo_fica_na_passada_dele_e_o_movimento_do_chip_vai_para_o_final(self):
        mov = [{u"t": 0, u"y": 0.3}, {u"t": 3, u"y": 0.7}]
        chamadas = self.roda([FUNDO, dict(CHIP, ate=3.5, movimento=mov)])
        self.assertEqual(len([c for c in chamadas if u"camada_01.mp4" in c[-1]]), 1)
        self.assertRegex(self.fc_final(chamadas), r"overlay=\(main_w-overlay_w\)/2:'[^']*\bt\b")

    def test_movimento_invalido_derruba_o_render_antes_de_qualquer_passada(self):
        ruim = dict(CHIP, ate=3.5, movimento=[{u"t": 0, u"x": 540}, {u"t": 2, u"x": 900}])
        with self.assertRaises(ValueError):
            self.roda([FUNDO, ruim])


# =====================================================================================
# 6. o pip (a pessoa recortada): as tres variantes
# =====================================================================================
class TestPipComMovimento(unittest.TestCase):
    def setUp(self):
        self.chamadas = []
        self._rodar, self._dur = compor.rodar, compor.duracao
        compor.rodar = self.falso_rodar
        compor.duracao = lambda p: 5.0
        self.addCleanup(self.devolver)
        self.trabalho = tempfile.mkdtemp(prefix=u"keyframe_pip_")
        self.addCleanup(shutil.rmtree, self.trabalho, True)

    def devolver(self):
        compor.rodar, compor.duracao = self._rodar, self._dur

    def falso_rodar(self, cmd, erro):
        self.chamadas.append(list(cmd))
        with io.open(cmd[-1], "wb") as f: f.write(b"video")
        return u""

    def fc(self, c):
        del self.chamadas[:]
        compor._pip(u"ffmpeg", u"entrada.mp4", os.path.join(self.trabalho, u"saida.mp4"), c)
        cmd = self.chamadas[0]
        return cmd[cmd.index(u"-filter_complex") + 1]

    def centro(self, fc, t, eixo, ow=400, oh=800):
        x, y, _en = overlays(fc)[0]
        e = x if eixo == u"x" else y
        v = avalia(e, t=t, main_w=1080, main_h=1920, overlay_w=ow, overlay_h=oh)
        return v + (ow if eixo == u"x" else oh) / 2.0

    def escala_w(self, fc, t):
        sc = [f for f in re.findall(r"scale=[^\[;]*", fc)][0]
        return avalia(lado(sc, u"w"), t=t, iw=453, ih=800)

    def test_as_tres_variantes_aceitam_posicao_que_varia(self):
        mov = [{u"t": 0, u"x": 0.25, u"y": 0.6}, {u"t": 4, u"x": 0.75, u"y": 0.8}]
        for nome, (camada, _g) in sorted(GOLDEN_PIP.items()):
            camada = dict(camada, de=0, ate=4, movimento=mov)
            fc = self.fc(camada)
            self.assertRegex(overlays(fc)[0][0], r"\bt\b", nome)
            self.assertAlmostEqual(self.centro(fc, 0, u"x"), 0.25 * 1080, delta=0.6, msg=nome)
            self.assertAlmostEqual(self.centro(fc, 2, u"x"), 0.5 * 1080, delta=0.6, msg=nome)
            self.assertAlmostEqual(self.centro(fc, 4, u"y"), 0.8 * 1920, delta=0.6, msg=nome)

    def test_o_enable_do_pip_continua_o_de_hoje(self):
        fc = self.fc(dict(PIP_ALFA, movimento=[{u"t": 2, u"x": 0.25}, {u"t": 5, u"x": 0.75}]))
        self.assertEqual(overlays(fc)[0][2], u"between(t,1.5,6)")

    def test_so_x_mantem_o_y_do_canto_inferior_de_hoje(self):
        fc = self.fc(dict(PIP_ALFA, movimento=[{u"t": 2, u"x": 0.25}, {u"t": 5, u"x": 0.75}]))
        self.assertEqual(overlays(fc)[0][1], u"main_h-overlay_h-60")

    def test_so_y_mantem_o_x_do_canto_de_hoje(self):
        fc = self.fc(dict(PIP_ALFA, movimento=[{u"t": 2, u"y": 0.5}, {u"t": 5, u"y": 0.9}]))
        self.assertEqual(overlays(fc)[0][0], u"main_w-overlay_w-30")

    def test_sem_escala_o_scale_do_pip_e_o_de_hoje(self):
        fc = self.fc(dict(PIP_ALFA, movimento=[{u"t": 2, u"x": 0.25}, {u"t": 5, u"x": 0.75}]))
        self.assertIn(u"[1:v]format=rgba,scale=324:-2:flags=lanczos[ov];", fc)

    def test_escala_variavel_no_pip_com_mascara(self):
        mov = [{u"t": 0, u"escala": 1.0}, {u"t": 4, u"escala": 1.5}]
        fc = self.fc(dict(PIP_DICT, ate=4, movimento=mov))
        self.assertIn(u"alphamerge,format=rgba,scale=w='", fc)
        self.assertIn(u"eval=frame", fc)
        self.assertIn(u":h=-2:", fc)
        for t, fator in ((0, 1.0), (2, 1.25), (4, 1.5)):
            self.assertAlmostEqual(self.escala_w(fc, t), 453 * fator, delta=1, msg=str(t))

    def test_escala_variavel_no_pip_com_alfa_proprio(self):
        mov = [{u"t": 2, u"escala": 1.0}, {u"t": 5, u"escala": 0.5}]
        fc = self.fc(dict(PIP_ALFA, movimento=mov))
        for t, fator in ((2, 1.0), (3.5, 0.75), (5, 0.5)):
            self.assertAlmostEqual(self.escala_w(fc, t), 324 * fator, delta=1, msg=str(t))

    def test_escala_variavel_no_pip_em_quadro_arredondado_vem_depois_do_geq(self):
        u"""O geq desenha os cantos de 40 px na largura que ve; escalar DEPOIS leva o raio junto e o
        geq nunca ve o quadro mudar de tamanho."""
        mov = [{u"t": 0, u"escala": 1.0}, {u"t": 4, u"escala": 1.5}]
        fc = self.fc(dict(PIP_QUADRO, movimento=mov))
        self.assertIn(u"eval=frame", fc)
        self.assertLess(fc.index(u"geq="), fc.index(u"eval=frame"))
        self.assertIn(u"scale=540:-2:flags=lanczos,format=rgba,geq=", fc)
        sc = fc[fc.index(u"scale=w="):]
        sc = sc[:sc.index(u"[ov]")]
        for t, fator in ((0, 1.0), (2, 1.25), (4, 1.5)):
            self.assertAlmostEqual(avalia(lado(sc, u"w"), t=t, iw=540, ih=960), 540 * fator, delta=1, msg=str(t))

    def test_escala_de_um_ponto_no_pip_e_largura_fixa(self):
        fc = self.fc(dict(PIP_ALFA, movimento=[{u"t": 2, u"escala": 1.5}]))
        self.assertNotIn(u"eval=frame", fc)
        self.assertIn(u"scale=486:-2:flags=lanczos", fc)

    def test_ponto_fora_da_janela_do_pip_e_recusado(self):
        with self.assertRaises(ValueError):
            self.fc(dict(PIP_ALFA, movimento=[{u"t": 1, u"x": 0.25}, {u"t": 5, u"x": 0.75}]))   # janela 1.5..6
        with self.assertRaises(ValueError):
            self.fc(dict(PIP_ALFA, movimento=[{u"t": 2, u"x": 0.25}, {u"t": 7, u"x": 0.75}]))

    def test_pip_sem_ate_so_o_inicio_limita(self):
        fc = self.fc(dict(PIP_DICT, de=1, movimento=[{u"t": 1, u"x": 0.2}, {u"t": 50, u"x": 0.8}]))
        self.assertAlmostEqual(self.centro(fc, 50, u"x"), 0.8 * 1080, delta=0.6)


# =====================================================================================
# 7. video de verdade: a expressao e aceita pelo ffmpeg e a camada anda
# =====================================================================================
def _ff():
    return _ferramentas.ffmpeg()


def _tem_ffmpeg_e_pil():
    try:
        import PIL  # noqa
    except ImportError:
        return False
    return bool(shutil.which(u"ffmpeg"))


@unittest.skipUnless(_tem_ffmpeg_e_pil(), u"precisa de ffmpeg e PIL")
class TestVideoDeVerdade(unittest.TestCase):
    u"""Um video preto de 1 a 2 s, uma camada clara com movimento, quadros extraidos no inicio, no meio
    e no fim da janela e a posicao do pixel claro medida com o PIL. Mede o que as strings nao provam."""

    def setUp(self):
        self.trabalho = tempfile.mkdtemp(prefix=u"keyframe_real_")
        self.addCleanup(shutil.rmtree, self.trabalho, True)

    def video(self, nome, fonte, dur):
        p = os.path.join(self.trabalho, nome)
        subprocess.run([_ff(), u"-hide_banner", u"-loglevel", u"error", u"-y", u"-f", u"lavfi", u"-i",
                        u"%s:r=30:d=%s" % (fonte, dur), u"-c:v", u"libx264", u"-preset", u"ultrafast",
                        u"-pix_fmt", u"yuv420p", u"-an", p], check=True)
        return p

    def compor_e_medir(self, camada, tempos, dur=2):
        base = self.video(u"base.mp4", u"color=c=black:s=1080x1920", dur)
        saida = os.path.join(self.trabalho, u"saida.mp4")
        compor.aplicar(base, saida, {u"camadas": [camada]}, os.path.join(self.trabalho, u"w"))
        from PIL import Image
        medidas = []
        for t in tempos:
            png = os.path.join(self.trabalho, u"q_%s.png" % str(t).replace(u".", u"_"))
            subprocess.run([_ff(), u"-hide_banner", u"-loglevel", u"error", u"-y", u"-ss", str(t), u"-i", saida,
                            u"-frames:v", u"1", png], check=True)
            with Image.open(png) as im:
                caixa = im.convert(u"L").point(lambda p: 255 if p > 128 else 0).getbbox()
            self.assertIsNotNone(caixa, u"nenhum pixel claro em t=%s" % t)
            l, c, r, b = caixa
            medidas.append({u"cx": (l + r) / 2.0, u"cy": (c + b) / 2.0, u"w": r - l, u"h": b - c})
        return medidas

    def test_o_chip_desliza_da_esquerda_para_a_direita(self):
        camada = {u"tipo": u"chip", u"texto": u"anda", u"y": 0.5, u"de": 0, u"ate": None,
                  u"movimento": [{u"t": 0, u"x": 0.25}, {u"t": 2, u"x": 0.75}]}
        m = self.compor_e_medir(camada, [0.5, 1.0, 1.7])
        for med, x in zip(m, (0.375, 0.5, 0.675)):
            self.assertAlmostEqual(med[u"cx"], 1080 * x, delta=8)
        self.assertLess(m[0][u"cx"], m[1][u"cx"])
        self.assertLess(m[1][u"cx"], m[2][u"cx"])

    def test_o_chip_cresce_ao_longo_da_janela_e_o_centro_nao_foge(self):
        camada = {u"tipo": u"chip", u"texto": u"cresce", u"y": 0.5, u"de": 0, u"ate": None,
                  u"movimento": [{u"t": 0, u"x": 0.5, u"escala": 1.0}, {u"t": 2, u"x": 0.5, u"escala": 2.0}]}
        m = self.compor_e_medir(camada, [0.5, 1.0, 1.8])
        self.assertLess(m[0][u"w"], m[1][u"w"])
        self.assertLess(m[1][u"w"], m[2][u"w"])
        self.assertAlmostEqual(m[2][u"w"] / float(m[0][u"w"]), 1.9 / 1.25, delta=0.12)   # escala 1.25 em t=0.5, 1.9 em t=1.8
        for med in m: self.assertAlmostEqual(med[u"cx"], 540, delta=8)

    def test_a_camada_fica_desligada_fora_da_janela_mesmo_com_movimento(self):
        base = self.video(u"base.mp4", u"color=c=black:s=1080x1920", 2)
        camada = {u"tipo": u"chip", u"texto": u"janela", u"y": 0.5, u"de": 1.0, u"ate": 2.0,
                  u"movimento": [{u"t": 1.0, u"x": 0.25}, {u"t": 2.0, u"x": 0.75}]}
        saida = os.path.join(self.trabalho, u"saida.mp4")
        compor.aplicar(base, saida, {u"camadas": [camada]}, os.path.join(self.trabalho, u"w"))
        from PIL import Image
        png = os.path.join(self.trabalho, u"fora.png")
        subprocess.run([_ff(), u"-hide_banner", u"-loglevel", u"error", u"-y", u"-ss", u"0.5", u"-i", saida,
                        u"-frames:v", u"1", png], check=True)
        with Image.open(png) as im:
            self.assertIsNone(im.convert(u"L").point(lambda p: 255 if p > 128 else 0).getbbox())

    def test_a_caixinha_com_tres_pontos_faz_o_caminho_todo(self):
        camada = {u"tipo": u"caixinha", u"texto": u"oi", u"estilo": u"claro", u"cabecalho": u"Pergunta",
                  u"posicao": u"alto", u"de": 0, u"ate": None,
                  u"movimento": [{u"t": 0, u"y": 0.2}, {u"t": 1, u"y": 0.7}, {u"t": 2, u"y": 0.3}]}
        m = self.compor_e_medir(camada, [0.5, 1.0, 1.6])
        # o cabecalho da caixinha e preto e nao entra no pixel claro, entao mede-se o DESLOCAMENTO
        # entre quadros: y vale 0.45 em t=0.5, 0.7 em t=1.0 e 0.46 em t=1.6
        self.assertAlmostEqual(m[1][u"cy"] - m[0][u"cy"], 1920 * (0.7 - 0.45), delta=12)
        self.assertAlmostEqual(m[2][u"cy"] - m[1][u"cy"], 1920 * (0.46 - 0.7), delta=12)

    def pip_real(self, camada, tempos):
        return self.compor_e_medir(camada, tempos, dur=1.5)

    def test_o_pip_em_quadro_arredondado_anda_e_cresce(self):
        take = self.video(u"take.mp4", u"color=c=white:s=540x960", 1.5)
        camada = {u"tipo": u"pip", u"video": take, u"alfa": False, u"tamanho": 0.25, u"canto": u"esq", u"de": 0, u"ate": None,
                  u"movimento": [{u"t": 0, u"x": 0.3, u"y": 0.5, u"escala": 1.0}, {u"t": 1.5, u"x": 0.7, u"y": 0.5, u"escala": 1.6}]}
        m = self.pip_real(camada, [0.2, 0.75, 1.3])
        self.assertLess(m[0][u"cx"], m[1][u"cx"])
        self.assertLess(m[1][u"cx"], m[2][u"cx"])
        self.assertLess(m[0][u"w"], m[2][u"w"])
        self.assertAlmostEqual(m[1][u"cx"], 540, delta=10)

    def test_o_pip_com_mascara_alphamerge_anda_e_cresce(self):
        rgb = self.video(u"rgb.mp4", u"color=c=white:s=540x960", 1.5)
        mask = self.video(u"mask.mp4", u"color=c=white:s=540x960", 1.5)
        camada = {u"tipo": u"pip", u"alfa": {u"rgb": rgb, u"mask": mask}, u"tamanho": 0.25, u"canto": u"esq", u"de": 0, u"ate": None,
                  u"movimento": [{u"t": 0, u"x": 0.3, u"y": 0.5, u"escala": 1.0}, {u"t": 1.5, u"x": 0.7, u"y": 0.5, u"escala": 1.6}]}
        m = self.pip_real(camada, [0.2, 0.75, 1.3])
        self.assertLess(m[0][u"cx"], m[1][u"cx"])
        self.assertLess(m[1][u"cx"], m[2][u"cx"])
        self.assertLess(m[0][u"w"], m[2][u"w"])
        self.assertAlmostEqual(m[1][u"cx"], 540, delta=10)


if __name__ == "__main__":
    unittest.main()
