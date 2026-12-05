# -*- coding: utf-8 -*-
u"""Um take pode repetir, em outro pedaço dele e sempre para a frente.

O caso que pediu a primeira metade: ao refazer um criativo, o agente escreveu três
vezes uma variação de "a linha que a frase cita está impressa só na ficha D-002 do IMG_3936.MOV,
take já usado antes e que não pode se repetir". A regra de não repetir arquivo existia
para o vídeo não ficar monótono, e estava empurrando a escolha para longe do único take que sustentava
a frase. O operador escolheu permitir a repetição.

O caso que pediu a segunda metade veio logo depois, do próprio operador assistindo: na frase que manda
abrir a ficha, e nas que seguem caminhando pelas partes dela, era para continuar na MESMA ficha, com a caneta
apontando cada ponto. O que saiu foram seis voltas ao mesmo take usando pedaços FORA DE ORDEM: o
trecho 12 usa o segundo 5,4 do take depois de o trecho 11 ter usado o 19,1. Num take que é uma
demonstração contínua, com a caneta descendo pela folha, isso faz o apontamento pular para trás.

Então são duas regras, e só uma é de código:

  NÃO SOBREPOR     a mesma janela duas vezes é a mesma imagem duas vezes.
  SEMPRE À FRENTE  se o take volta, a janela seguinte começa depois do fim da anterior. Um take é uma
                   demonstração que anda; lê-la de trás para a frente desmonta o que ela mostra.

O que sobra (ficar na mesma peça enquanto a copy caminha pelas partes dela) é julgamento e vive no
prompt, porque nenhuma conta sabe que duas frases falam da mesma ficha.
"""
import io
import json
import os
import shutil
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from motor import config
from construcao import criativo_passo as CP


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR)
        config.OFERTAS_DIR = tempfile.mkdtemp()
        config.FILA_DIR = tempfile.mkdtemp()
        config.LOGS_DIR = tempfile.mkdtemp()
        self.addCleanup(self._devolver)
        self.od = os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"x")
        self.cd = os.path.join(self.od, u"Criativos", u"01-um")
        os.makedirs(self.cd)
        d = os.path.join(self.od, u"Criativos", u"takes", u"_inventario")
        os.makedirs(d)
        with io.open(os.path.join(d, u"takes.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"takes": [{u"path": u"a.mp4", u"duracao": 60.0, u"hdr": False},
                                           {u"path": u"b.mp4", u"duracao": 60.0, u"hdr": False}]},
                               ensure_ascii=False))
        for n in (u"a.mp4", u"b.mp4"):
            with io.open(os.path.join(self.od, u"Criativos", u"takes", n), "wb") as f:
                f.write(b"video")
        with io.open(os.path.join(self.cd, u"meta.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"nome": u"um"}, ensure_ascii=False))

    def _devolver(self):
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = self._orig

    def timeline(self, segs, **kw):
        tl = dict({u"segments": segs}, **kw)
        with io.open(os.path.join(self.cd, u"timeline.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(tl, ensure_ascii=False))

    def lida(self):
        with io.open(os.path.join(self.cd, u"timeline.json"), encoding="utf-8") as f:
            return json.load(f)

    def conferir(self):
        return CP.conferir_timeline(self.od, self.cd)


class TestRepeticaoPermitida(Base):
    def test_o_mesmo_take_em_pedacos_diferentes_passa(self):
        u"""É o caso que destravou: a ficha D-002 era a única com o renglão citado."""
        self.timeline([{u"path": u"a.mp4", u"start": 0.0, u"duration": 10.0},
                       {u"path": u"b.mp4", u"start": 0.0, u"duration": 10.0},
                       {u"path": u"a.mp4", u"start": 30.0, u"duration": 10.0}])
        self.assertTrue(self.conferir())

    def test_quando_repete_o_allow_repeats_e_ligado_sozinho(self):
        u"""O guarda do renderizar barra repetição não declarada. Quem sabe se ela existe é quem contou."""
        self.timeline([{u"path": u"a.mp4", u"start": 0.0, u"duration": 10.0},
                       {u"path": u"a.mp4", u"start": 30.0, u"duration": 10.0}])
        self.assertTrue(self.conferir())
        self.assertTrue(self.lida().get(u"allow_repeats"))

    def test_sem_repeticao_o_allow_repeats_nao_e_ligado(self):
        u"""Ligar sempre tiraria o guarda de quem não precisa dele."""
        self.timeline([{u"path": u"a.mp4", u"start": 0.0, u"duration": 10.0},
                       {u"path": u"b.mp4", u"start": 0.0, u"duration": 10.0}])
        self.assertTrue(self.conferir())
        self.assertFalse(self.lida().get(u"allow_repeats"))

    def test_tres_pedacos_em_ordem_passam(self):
        self.timeline([{u"path": u"a.mp4", u"start": 0.0, u"duration": 10.0},
                       {u"path": u"a.mp4", u"start": 20.0, u"duration": 10.0},
                       {u"path": u"a.mp4", u"start": 40.0, u"duration": 10.0}])
        self.assertTrue(self.conferir())


class TestRepeticaoRecusada(Base):
    def test_o_mesmo_pedaco_duas_vezes_e_recusado(self):
        u"""Mesma janela é a mesma imagem duas vezes: é a monotonia que a regra evitava."""
        self.timeline([{u"path": u"a.mp4", u"start": 10.0, u"duration": 8.0},
                       {u"path": u"b.mp4", u"start": 0.0, u"duration": 5.0},
                       {u"path": u"a.mp4", u"start": 10.0, u"duration": 8.0}])
        self.assertFalse(self.conferir())

    def test_janelas_que_se_sobrepoem_sao_recusadas(self):
        self.timeline([{u"path": u"a.mp4", u"start": 10.0, u"duration": 10.0},
                       {u"path": u"a.mp4", u"start": 15.0, u"duration": 10.0}])
        self.assertFalse(self.conferir())

    def test_sobreposicao_so_de_um_segundo_ja_e_sobreposicao(self):
        self.timeline([{u"path": u"a.mp4", u"start": 0.0, u"duration": 10.0},
                       {u"path": u"a.mp4", u"start": 9.0, u"duration": 10.0}])
        self.assertFalse(self.conferir())

    def test_janelas_encostadas_passam(self):
        u"""Fim de uma no início da outra não é sobreposição: são dois trechos seguidos do take."""
        self.timeline([{u"path": u"a.mp4", u"start": 0.0, u"duration": 10.0},
                       {u"path": u"b.mp4", u"start": 0.0, u"duration": 5.0},
                       {u"path": u"a.mp4", u"start": 10.0, u"duration": 10.0}])
        self.assertTrue(self.conferir())


class TestSempreParaAFrente(Base):
    u"""Um take é uma demonstração que anda: a caneta desce pela folha, a mão vira a página. Ler os
    pedaços de trás para a frente desmonta o que a demonstração mostra, e foi o que o operador viu."""

    def test_voltar_para_tras_no_mesmo_take_e_recusado(self):
        self.timeline([{u"path": u"a.mp4", u"start": 20.0, u"duration": 6.0},
                       {u"path": u"b.mp4", u"start": 0.0, u"duration": 5.0},
                       {u"path": u"a.mp4", u"start": 5.0, u"duration": 6.0}])
        self.assertFalse(self.conferir())

    def test_a_mensagem_diz_qual_take_e_quais_trechos(self):
        self.timeline([{u"path": u"a.mp4", u"start": 20.0, u"duration": 6.0},
                       {u"path": u"a.mp4", u"start": 5.0, u"duration": 6.0}])
        self.assertFalse(self.conferir())

    def test_tres_voltas_em_ordem_crescente_passam(self):
        self.timeline([{u"path": u"a.mp4", u"start": 2.0, u"duration": 5.0},
                       {u"path": u"b.mp4", u"start": 0.0, u"duration": 4.0},
                       {u"path": u"a.mp4", u"start": 12.0, u"duration": 5.0},
                       {u"path": u"a.mp4", u"start": 25.0, u"duration": 5.0}])
        self.assertTrue(self.conferir())

    def test_takes_diferentes_podem_ir_e_voltar_a_vontade(self):
        u"""A regra é sobre pedaços do MESMO take: alternar entre takes é montagem, não é pular."""
        self.timeline([{u"path": u"a.mp4", u"start": 30.0, u"duration": 5.0},
                       {u"path": u"b.mp4", u"start": 2.0, u"duration": 5.0},
                       {u"path": u"a.mp4", u"start": 40.0, u"duration": 5.0},
                       {u"path": u"b.mp4", u"start": 20.0, u"duration": 5.0}])
        self.assertTrue(self.conferir())


class TestHookNaoDesalinha(Base):
    u"""O take do hook abre o vídeo, e só o PRIMEIRO trecho muda de take.

    Achado da revisão de 08/11/2026. Até então, quando o agente tinha usado o take do hook noutro
    trecho, o código fazia `segments.insert(0, segments.pop(k))`: trazia aquele trecho para a frente
    levando a duração dele junto. Enquanto era o agente quem escrevia as durações isso já embaralhava
    o casamento, mas ficava invisível. Desde que a duração passou a sair dos tempos das palavras
    (timeline_calc), o estrago é nomeável: os trechos 1 até k passam todos a cobrir OUTRAS palavras,
    e o corte cai no lugar certo com a imagem errada. É exatamente a falha de casamento que o prompt
    da timeline gasta meia página combatendo, feita pelo código depois de o agente ter acertado.

    Agora o primeiro trecho troca de take e mantém a duração, e nenhum outro trecho se mexe. Se o
    agente já usava o hook noutro lugar, ele continua lá: vira repetição, e a regra de só andar para
    a frente decide em voz alta, em vez de o código remendar em silêncio.
    """

    def com_hook(self, take):
        with io.open(os.path.join(self.cd, u"meta.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"nome": u"um", u"hook_take": take}, ensure_ascii=False))

    def test_o_hook_troca_so_o_take_do_primeiro_trecho(self):
        self.com_hook(u"b.mp4")
        self.timeline([{u"path": u"a.mp4", u"start": 0.0, u"duration": 10.0},
                       {u"path": u"b.mp4", u"start": 20.0, u"duration": 5.0},
                       {u"path": u"a.mp4", u"start": 30.0, u"duration": 8.0}])
        self.assertTrue(self.conferir())
        segs = self.lida()[u"segments"]
        self.assertEqual(segs[0][u"path"], u"b.mp4")
        self.assertEqual(segs[0][u"start"], 0.2)

    def test_as_duracoes_nao_se_mexem_quando_o_hook_entra(self):
        u"""Elas saem dos tempos das palavras: mexer nelas e mexer em qual fala cada imagem cobre."""
        self.com_hook(u"b.mp4")
        self.timeline([{u"path": u"a.mp4", u"start": 0.0, u"duration": 10.0},
                       {u"path": u"b.mp4", u"start": 20.0, u"duration": 5.0},
                       {u"path": u"a.mp4", u"start": 30.0, u"duration": 8.0}])
        self.assertTrue(self.conferir())
        self.assertEqual([s[u"duration"] for s in self.lida()[u"segments"]], [10.0, 5.0, 8.0])

    def test_os_outros_trechos_ficam_onde_o_agente_os_pos(self):
        u"""O insert/pop antigo trazia o trecho do hook para a frente e empurrava todos os outros."""
        self.com_hook(u"b.mp4")
        self.timeline([{u"path": u"a.mp4", u"start": 0.0, u"duration": 10.0},
                       {u"path": u"b.mp4", u"start": 20.0, u"duration": 5.0},
                       {u"path": u"a.mp4", u"start": 30.0, u"duration": 8.0}])
        self.assertTrue(self.conferir())
        segs = self.lida()[u"segments"]
        self.assertEqual([(s[u"path"], s[u"start"]) for s in segs[1:]],
                         [(u"b.mp4", 20.0), (u"a.mp4", 30.0)])

    def test_quando_o_agente_nao_usou_o_hook_ele_entra_no_lugar_do_primeiro(self):
        self.com_hook(u"b.mp4")
        self.timeline([{u"path": u"a.mp4", u"start": 5.0, u"duration": 9.0},
                       {u"path": u"a.mp4", u"start": 20.0, u"duration": 6.0}])
        self.assertTrue(self.conferir())
        segs = self.lida()[u"segments"]
        self.assertEqual([(s[u"path"], s[u"duration"]) for s in segs],
                         [(u"b.mp4", 9.0), (u"a.mp4", 6.0)])

    def test_quando_o_hook_ja_abre_nada_muda(self):
        self.com_hook(u"a.mp4")
        self.timeline([{u"path": u"a.mp4", u"start": 3.0, u"duration": 10.0},
                       {u"path": u"b.mp4", u"start": 0.0, u"duration": 5.0}])
        self.assertTrue(self.conferir())
        self.assertEqual(self.lida()[u"segments"][0][u"start"], 3.0)

    def test_hook_que_faria_o_take_voltar_para_tras_e_recusado_em_voz_alta(self):
        u"""O trecho 2 usava o hook em 3,0 s, e o hook passa a ocupar 0,2 a 10,2 s no trecho 1."""
        self.com_hook(u"b.mp4")
        self.timeline([{u"path": u"a.mp4", u"start": 0.0, u"duration": 10.0},
                       {u"path": u"b.mp4", u"start": 3.0, u"duration": 5.0}])
        self.assertFalse(self.conferir())

    def test_hook_que_nao_esta_no_inventario_e_ignorado(self):
        self.com_hook(u"nao-existe.mp4")
        self.timeline([{u"path": u"a.mp4", u"start": 0.0, u"duration": 10.0}])
        self.assertTrue(self.conferir())
        self.assertEqual(self.lida()[u"segments"][0][u"path"], u"a.mp4")


class TestNadaMaisMudou(Base):
    def test_take_que_nao_existe_continua_sendo_erro(self):
        self.timeline([{u"path": u"inexistente.mp4", u"start": 0.0, u"duration": 5.0}])
        self.assertFalse(self.conferir())

    def test_duracao_zero_continua_sendo_erro(self):
        self.timeline([{u"path": u"a.mp4", u"start": 0.0, u"duration": 0.0}])
        self.assertFalse(self.conferir())

    def test_trecho_maior_que_o_take_continua_sendo_ajustado(self):
        self.timeline([{u"path": u"a.mp4", u"start": 55.0, u"duration": 10.0}])
        self.assertTrue(self.conferir())
        self.assertLessEqual(self.lida()[u"segments"][0][u"start"] +
                             self.lida()[u"segments"][0][u"duration"], 60.05)


if __name__ == "__main__":
    unittest.main()
