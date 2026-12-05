# -*- coding: utf-8 -*-
u"""O trocar_take recusa o ponto de entrada explicito que nao cabe no take, em vez de encolher.

O defeito: quando o `inicio` pedido estourava o fim do take, o trocar_take encolhia o valor sem
avisar ninguem (`ini = max(0.0, dur_take - dur)`). Pedir 17 s num take que so comporta 16 entregava
16, e quem pediu nunca ficava sabendo. O painel ja recusava ANTES de chamar (conserto de 18/11,
painel/servidor.py `_inicio_do_take`), mas o editor nao passa pelo painel: chama a funcao direto, e
entao o silencio voltava.

O que nao muda: sem `inicio` (o padrao de 0,2 s) o valor e escolha do sistema e nao pedido de
ninguem, e num take curto ele continua encolhendo, como sempre.

Estes testes chamam C.trocar_take DIRETO, sem passar pelo servidor.acao: e exatamente o caminho
que o painel protege e o editor nao tem. Toda oferta daqui nasce num tempfile.mkdtemp().
"""
import hashlib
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
from construcao import criativos as C
from painel import servidor

TRECHO = 4.0        # duracao dos dois trechos da timeline sintetica
TAKE_LONGO = 20.0   # a janela do trecho cabe ate o inicio de 16,0 s
TAKE_CURTO = 4.1    # cabe o trecho, mas nao com o padrao de 0,2 s: 0,2 + 4,0 passa de 4,1
TAKE_MINUSCULO = 3.0


def escrever(p, txt):
    with io.open(p, "w", encoding="utf-8") as f:
        f.write(txt)


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR)
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = (tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp())
        self.addCleanup(self._devolver)
        self.od = os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"teste-recusa")
        td = os.path.join(self.od, u"Criativos", u"takes")
        os.makedirs(os.path.join(td, u"_inventario"))
        tks = ((u"t1.mp4", 10.0), (u"longo.mp4", TAKE_LONGO), (u"curto.mp4", TAKE_CURTO), (u"minusculo.mp4", TAKE_MINUSCULO))
        for nome, _ in tks:
            escrever(os.path.join(td, nome), u"video")
        escrever(os.path.join(td, u"_inventario", u"takes.json"), json.dumps({u"takes": [
            {u"path": n, u"duracao": d, u"hdr": False, u"quadros": []} for n, d in tks]}))
        self.cd = os.path.join(self.od, u"Criativos", u"01-um")
        os.makedirs(self.cd)
        escrever(os.path.join(self.cd, u"meta.json"), json.dumps({u"nome": u"Um", u"criado": u"2026-11-18 10:00", u"revisoes": []}))
        escrever(os.path.join(self.cd, u"final.mp4"), u"video final")
        self.restaurar()
        self.tc = {u"id": u"constr-teste-recusa", u"oferta": u"CONSTRUCAO/teste-recusa", u"entrada": {}}

    def _devolver(self):
        for d in (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR):
            shutil.rmtree(d, ignore_errors=True)
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = self._orig

    def restaurar(self):
        u"""A timeline de partida. O start do trecho 0 e 1,0 e nao 0,2 de proposito: se fosse 0,2, o
        padrao de 0,2 s e "nao mexeu em nada" ficariam iguais e o teste do padrao nao provaria nada."""
        escrever(os.path.join(self.cd, u"timeline.json"), json.dumps({u"segments": [
            {u"path": u"t1.mp4", u"start": 1.0, u"duration": TRECHO, u"hdr": False},
            {u"path": u"t1.mp4", u"start": 5.0, u"duration": TRECHO, u"hdr": False}]}))

    def trocar(self, take, **kw):
        return C.trocar_take(self.od, self.tc, u"01-um", 0, take, **kw)

    def segmento(self, i=0):
        with io.open(os.path.join(self.cd, u"timeline.json"), encoding="utf-8") as f:
            return json.load(f)[u"segments"][i]

    def foto(self):
        u"""Tudo o que a troca poderia mover ou gravar: nome, tamanho e sha1 de cada arquivo do
        criativo, e os nomes na fila."""
        out = {}
        for raiz, _, arqs in os.walk(self.cd):
            for a in arqs:
                p = os.path.join(raiz, a)
                with open(p, "rb") as f:
                    out[os.path.relpath(p, self.cd)] = hashlib.sha1(f.read()).hexdigest()
        return out, sorted(os.listdir(config.FILA_DIR))

    def recusa(self, take, inicio):
        u"""Recusado: nada de ticket, e nada mudou em disco. Devolve a mensagem."""
        antes = self.foto()
        tid, erro = self.trocar(take, inicio=inicio)
        self.assertIsNone(tid, u"o inicio %r devia ser recusado e abriu o ticket %s" % (inicio, tid))
        self.assertTrue(erro, u"o inicio %r devia ser recusado com mensagem" % (inicio,))
        self.assertEqual(antes, self.foto(), u"a recusa de %r mexeu em arquivo" % (inicio,))
        return erro


class TestInicioExplicitoQueEstoura(Base):
    def test_inicio_explicito_que_estoura_o_take_recusa_com_mensagem(self):
        u"""O take tem 20,0 s e o trecho 4,0 s: o inicio vai ate 16,0 s e o pedido foi 17."""
        self.recusa(u"longo.mp4", 17)

    def test_a_mensagem_diz_o_tamanho_do_take_e_a_janela_pedida(self):
        erro = self.recusa(u"longo.mp4", 17)
        self.assertIn(u"início", erro)
        self.assertIn(u"longo.mp4", erro)
        self.assertIn(u"20.0", erro, u"falta o tamanho do take")
        self.assertIn(u"17.0", erro, u"falta o inicio pedido")
        self.assertIn(u"21.0", erro, u"falta o fim da janela pedida (17,0 + 4,0)")
        self.assertIn(u"16.0", erro, u"falta ate onde o inicio podia ir")

    def test_a_mensagem_combina_com_a_do_painel(self):
        u"""O operador nao ve duas linguagens para o mesmo problema: a frase do painel
        (servidor._inicio_do_take) e o comeco da do trocar_take."""
        _, do_painel = servidor._inicio_do_take(self.od, u"01-um", 0, u"longo.mp4", u"17")
        self.assertTrue(do_painel, u"o painel devia recusar o 17 e nao recusou")
        self.assertTrue(self.recusa(u"longo.mp4", 17).startswith(do_painel),
                        u"o trocar_take e o painel dizem a mesma coisa com palavras diferentes")

    def test_a_recusa_acontece_antes_de_qualquer_arquivo_ser_movido_ou_gravado(self):
        antes = self.foto()
        tid, erro = self.trocar(u"longo.mp4", inicio=17)
        self.assertIsNone(tid)
        self.assertTrue(erro)
        self.assertTrue(os.path.exists(os.path.join(self.cd, u"final.mp4")), u"o final.mp4 saiu do lugar")
        self.assertFalse(os.path.exists(os.path.join(self.cd, u"final-v1.mp4")), u"guardou o final numa revisao que nao houve")
        self.assertFalse(os.path.exists(os.path.join(self.cd, u"timeline-v1.json")), u"copiou a timeline para uma versao que nao houve")
        self.assertEqual(self.segmento(0), {u"path": u"t1.mp4", u"start": 1.0, u"duration": TRECHO, u"hdr": False})
        with io.open(os.path.join(self.cd, u"meta.json"), encoding="utf-8") as f:
            self.assertEqual([], json.load(f)[u"revisoes"])
        self.assertEqual([], os.listdir(config.FILA_DIR), u"abriu ticket de re-render para um inicio recusado")
        self.assertEqual(antes, self.foto())

    def test_dois_decimos_acima_do_limite_ja_estoura(self):
        self.recusa(u"longo.mp4", 16.2)

    def test_acima_da_folga_estoura_e_dentro_dela_nao(self):
        u"""0,05 s e a folga do conferir_timeline (meio quadro, ruido de arredondamento da duracao).
        16,06 passa dela por 0,01 s e e recusado; 16,04 esta dentro."""
        self.recusa(u"longo.mp4", 16.06)
        tid, erro = self.trocar(u"longo.mp4", inicio=16.04)
        self.assertIsNone(erro)
        self.assertTrue(tid)

    def test_vale_para_o_take_escolhido_e_nao_para_o_que_o_trecho_tinha(self):
        u"""t1 tem 10,0 s: o inicio vai ate 6,0 s. O mesmo 7 s cabe no take de 20,0 s."""
        self.recusa(u"t1.mp4", 7)
        tid, erro = self.trocar(u"longo.mp4", inicio=7)
        self.assertIsNone(erro)
        self.assertEqual(7.0, self.segmento(0)[u"start"])

    def test_o_inicio_vindo_como_texto_vale_igual_e_a_virgula_e_decimal(self):
        self.recusa(u"longo.mp4", u"17")
        self.assertIsNone(self.trocar(u"longo.mp4", inicio=u"5,5")[1])
        self.assertEqual(5.5, self.segmento(0)[u"start"])

    def test_o_take_menor_que_o_trecho_continua_com_a_mensagem_de_sempre(self):
        tid, erro = self.trocar(u"minusculo.mp4", inicio=0)
        self.assertIsNone(tid)
        self.assertIn(u"3.0", erro)
        self.assertIn(u"4.0", erro)


class TestInicioExplicitoQueCabe(Base):
    def test_inicio_explicito_no_limite_exato_passa(self):
        tid, erro = self.trocar(u"longo.mp4", inicio=16.0)
        self.assertIsNone(erro)
        self.assertTrue(tid)
        seg = self.segmento(0)
        self.assertEqual((seg[u"path"], seg[u"start"], seg[u"duration"]), (u"longo.mp4", 16.0, TRECHO))

    def test_dentro_da_folga_o_valor_encolhe_no_maximo_meio_quadro(self):
        u"""16,04 em take de 20,0 s com trecho de 4,0 s: a janela passa 0,04 s do fim. E o mesmo
        ruido que o conferir_timeline tolera e o que o painel aceita, e o teste do painel
        (test_trocar_take_inicio) fixa o resultado: 16,0."""
        self.assertIsNone(self.trocar(u"longo.mp4", inicio=16.04)[1])
        self.assertEqual(16.0, self.segmento(0)[u"start"])

    def test_zero_e_um_inicio_pedido_e_nao_ausente(self):
        self.assertIsNone(self.trocar(u"longo.mp4", inicio=0)[1])
        self.assertEqual(0.0, self.segmento(0)[u"start"])

    def test_um_inicio_que_cabe_chega_inteiro_na_timeline(self):
        self.assertIsNone(self.trocar(u"longo.mp4", inicio=9.37)[1])
        self.assertEqual(9.37, self.segmento(0)[u"start"])


class TestSemInicio(Base):
    def test_sem_inicio_continua_com_o_padrao_de_hoje(self):
        self.assertIsNone(self.trocar(u"longo.mp4")[1])
        self.assertEqual(0.2, self.segmento(0)[u"start"])

    def test_inicio_none_ou_vazio_e_o_mesmo_que_ausente(self):
        for vazio in (None, u"", u"   "):
            with self.subTest(vazio=vazio):
                self.restaurar()
                self.assertIsNone(self.trocar(u"longo.mp4", inicio=vazio)[1])
                self.assertEqual(0.2, self.segmento(0)[u"start"])

    def test_sem_inicio_num_take_curto_continua_encolhendo_em_silencio(self):
        u"""O padrao de 0,2 s e escolha do sistema, nao pedido de ninguem: num take de 4,1 s para um
        trecho de 4,0 s ele continua indo para 0,1 s, como sempre."""
        tid, erro = self.trocar(u"curto.mp4")
        self.assertIsNone(erro)
        self.assertTrue(tid)
        self.assertEqual(0.1, self.segmento(0)[u"start"])


class TestInicioInvalido(Base):
    def test_negativo_e_recusado(self):
        self.assertIn(u"início", self.recusa(u"longo.mp4", -1))

    def test_o_que_nao_e_numero_e_recusado_e_nao_estoura_em_excecao(self):
        for lixo in (u"abc", u"1..5", u"5 s", float("nan"), float("inf"), float("-inf")):
            with self.subTest(lixo=lixo):
                self.assertIn(u"início", self.recusa(u"longo.mp4", lixo))


if __name__ == "__main__":
    unittest.main()
