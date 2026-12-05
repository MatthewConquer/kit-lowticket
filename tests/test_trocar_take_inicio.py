# -*- coding: utf-8 -*-
u"""O ponto de entrada no take chega do formulario do painel ate o trocar_take.

painel/servidor.py chamava `C.trocar_take(pasta, t, criativo, idx, take)`: sem o sexto argumento,
`inicio`, e o trocar_take usa 0,2 s quando ele nao vem. Medido em 18/11/2026, na primeira vez que a
troca de take rodou ao vivo (dois tickets): quem quisesse a janela do take que mostra a ficha, e nao
os primeiros 0,2 s, nao tinha como pedir. O trocar_take ja sabia receber o inicio; so ninguem o
mandava.

Estes testes montam a oferta sintetica em tempfile.mkdtemp() e passam pelo acao() de verdade, como
o POST do navegador: unidade verde sobre fio solto foi o que escondeu isto (nenhum teste do repo
chamava a acao trocar_take).
"""
import io
import json
import os
import re
import shutil
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from motor import config
from construcao import criativos as C
from painel import servidor
from painel import tela_criativos as TC

TRECHO = 4.0        # duracao dos dois trechos da timeline sintetica
TAKE_LONGO = 20.0   # o take para onde o trecho vai: janela de 4,0 s, inicio de no maximo 16,0 s


def escrever(p, txt):
    with io.open(p, "w", encoding="utf-8") as f:
        f.write(txt)


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR)
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = (tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp())
        self.addCleanup(self._devolver)
        self.id = u"constr-teste-inicio"
        self.t = {u"id": self.id, u"oferta": u"CONSTRUCAO/teste-inicio", u"fluxo": u"construir-oferta",
                  u"estado": u"concluido", u"passo": 0, u"entrada": {u"titulo": u"Oferta de teste"}}
        escrever(os.path.join(config.FILA_DIR, self.id + u".json"), json.dumps(self.t, ensure_ascii=False))
        self.pasta = os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"teste-inicio")
        td = os.path.join(self.pasta, u"Criativos", u"takes")
        os.makedirs(os.path.join(td, u"_inventario"))
        for nome in (u"t1.mp4", u"t2.mp4"):
            escrever(os.path.join(td, nome), u"video")
        escrever(os.path.join(td, u"_inventario", u"takes.json"), json.dumps({u"takes": [
            {u"path": u"t1.mp4", u"duracao": 10.0, u"hdr": False, u"quadros": []},
            {u"path": u"t2.mp4", u"duracao": TAKE_LONGO, u"hdr": False, u"quadros": []}]}))
        self.cd = os.path.join(self.pasta, u"Criativos", u"01-um")
        os.makedirs(self.cd)
        escrever(os.path.join(self.cd, u"meta.json"), json.dumps({u"nome": u"Um", u"criado": u"2026-11-18 10:00"}))
        escrever(os.path.join(self.cd, u"final.mp4"), u"video final")
        escrever(os.path.join(self.cd, u"timeline.json"), json.dumps({u"segments": [
            {u"path": u"t1.mp4", u"start": 0.2, u"duration": TRECHO, u"hdr": False},
            {u"path": u"t1.mp4", u"start": 5.0, u"duration": TRECHO, u"hdr": False}]}))
        # o espiao deixa a funcao de verdade rodar e anota o que o painel mandou
        self.chamadas = []
        self._trocar = C.trocar_take
        C.trocar_take = self._espiar
        self.addCleanup(self._soltar)

    def _espiar(self, *args, **kw):
        self.chamadas.append((args, kw))
        return self._trocar(*args, **kw)

    def _soltar(self):
        C.trocar_take = self._trocar

    def _devolver(self):
        for d in (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR):
            shutil.rmtree(d, ignore_errors=True)
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = self._orig

    def form(self, **kw):
        base = {u"id": [self.id], u"acao": [u"trocar_take"], u"pasta": [u"01-um"], u"idx": [u"0"], u"take": [u"t2.mp4"]}
        base.update({k: [v] for k, v in kw.items()})
        return base

    def segmento(self, i=0):
        with io.open(os.path.join(self.cd, u"timeline.json"), encoding="utf-8") as f:
            return json.load(f)[u"segments"][i]

    def tickets_novos(self):
        return sorted(f for f in os.listdir(config.FILA_DIR) if f != self.id + u".json")


class TestOInicioChega(Base):
    def test_o_inicio_do_formulario_chega_no_trocar_take(self):
        f = self.form(inicio=u"5.5")
        self.assertIsNone(servidor.acao(f))
        self.assertEqual(len(self.chamadas), 1)
        args, kw = self.chamadas[0]
        inicio = args[5] if len(args) > 5 else kw.get(u"inicio")
        self.assertEqual(inicio, 5.5)

    def test_e_a_timeline_sai_com_a_janela_pedida(self):
        self.assertIsNone(servidor.acao(self.form(inicio=u"5.5")))
        seg = self.segmento(0)
        self.assertEqual((seg[u"path"], seg[u"start"], seg[u"duration"]), (u"t2.mp4", 5.5, TRECHO))
        self.assertEqual(len(self.tickets_novos()), 1)

    def test_virgula_decimal_vale_como_ponto(self):
        u"""O operador digita em portugues: 5,5."""
        self.assertIsNone(servidor.acao(self.form(inicio=u"5,5")))
        self.assertEqual(self.segmento(0)[u"start"], 5.5)

    def test_zero_e_um_inicio_valido_e_nao_ausente(self):
        u"""0 nao pode virar "vazio" e cair no padrao de 0,2 s."""
        self.assertIsNone(servidor.acao(self.form(inicio=u"0")))
        self.assertEqual(self.segmento(0)[u"start"], 0.0)

    def test_espacos_em_volta_nao_atrapalham(self):
        self.assertIsNone(servidor.acao(self.form(inicio=u"  7  ")))
        self.assertEqual(self.segmento(0)[u"start"], 7.0)


class TestOInicioAusente(Base):
    def test_sem_o_campo_mantem_o_padrao_de_hoje(self):
        self.assertIsNone(servidor.acao(self.form()))
        self.assertEqual(self.segmento(0)[u"start"], 0.2)

    def test_campo_vazio_mantem_o_padrao_de_hoje(self):
        u"""O formulario sempre manda o campo, vazio quando o operador nao escolheu nada."""
        self.assertIsNone(servidor.acao(self.form(inicio=u"")))
        self.assertEqual(self.segmento(0)[u"start"], 0.2)

    def test_campo_so_com_espacos_tambem(self):
        self.assertIsNone(servidor.acao(self.form(inicio=u"   ")))
        self.assertEqual(self.segmento(0)[u"start"], 0.2)

    def test_o_trocar_take_recebe_none_e_nao_zero(self):
        servidor.acao(self.form())
        args, kw = self.chamadas[0]
        inicio = args[5] if len(args) > 5 else kw.get(u"inicio")
        self.assertIsNone(inicio)


class TestOInicioQueEstoura(Base):
    def recusa(self, inicio, **kw):
        u"""Recusado: devolve a mensagem, e nada mudou em disco (timeline, final.mp4, fila)."""
        antes = self.segmento(0)
        erro = servidor.acao(self.form(inicio=inicio, **kw))
        self.assertTrue(erro, u"o inicio %r devia ser recusado e a acao devolveu %r" % (inicio, erro))
        self.assertEqual(self.segmento(0), antes)
        self.assertTrue(os.path.exists(os.path.join(self.cd, u"final.mp4")), u"o final.mp4 foi guardado numa revisao que nao houve")
        self.assertEqual(self.tickets_novos(), [], u"abriu ticket de re-render para um inicio recusado")
        return erro

    def test_inicio_que_estoura_o_fim_do_take_e_recusado(self):
        u"""O take tem 20,0 s e o trecho 4,0 s: o inicio vai ate 16,0 s."""
        erro = self.recusa(u"17")
        self.assertIn(u"20.0", erro)
        self.assertIn(u"16.0", erro)

    def test_o_limite_exato_passa(self):
        self.assertIsNone(servidor.acao(self.form(inicio=u"16")))
        self.assertEqual(self.segmento(0)[u"start"], 16.0)

    def test_dois_decimos_acima_do_limite_ja_estoura(self):
        self.recusa(u"16.2")

    def test_a_folga_e_a_mesma_do_conferir_timeline(self):
        u"""criativo_passo.conferir_timeline tolera 0,05 s a mais que o take (ruido de arredondamento
        da duracao). O que o painel aceita, o render aceita sem ajustar nada por baixo dos panos."""
        self.assertIsNone(servidor.acao(self.form(inicio=u"16.04")))
        self.assertEqual(self.segmento(0)[u"start"], 16.0)

    def test_vale_para_o_take_escolhido_e_nao_para_o_que_o_trecho_tinha(self):
        u"""t1 tem 10,0 s: o inicio vai ate 6,0 s. O mesmo 7 s cabe em t2, que tem 20,0 s."""
        self.recusa(u"7", take=u"t1.mp4")
        self.assertIsNone(servidor.acao(self.form(take=u"t2.mp4", inicio=u"7")))
        self.assertEqual(self.segmento(0)[u"start"], 7.0)

    def test_inicio_negativo_e_recusado(self):
        self.recusa(u"-1")

    def test_inicio_que_nao_e_numero_e_recusado(self):
        for lixo in (u"abc", u"1..5", u"5 s", u"nan", u"inf", u"-inf"):
            self.recusa(lixo)

    def test_a_recusa_diz_que_o_problema_e_o_inicio(self):
        self.assertIn(u"início", self.recusa(u"abc"))


class TestACampoNaTela(Base):
    # o estilo da tela tambem tem `input[name="inicio"]`: o que conta e a tag <input>, nao o nome solto
    CAMPO = u'<input[^>]*name="inicio"[^>]*>'

    def test_a_tela_de_troca_de_take_oferece_o_campo_inicio(self):
        html = TC.tela(self.t)
        self.assertIn(u"</html>", html, u"a tela nao chegou ao fim")
        self.assertIn(u'value="trocar_take"', html)
        self.assertTrue(re.search(self.CAMPO, html), u"nenhum <input name=inicio> na tela")

    def test_o_campo_esta_dentro_do_formulario_da_troca(self):
        html = TC.tela(self.t)
        forms = [f.split(u"</form>")[0] for f in html.split(u"<form")]
        da_troca = [f for f in forms if u'value="trocar_take"' in f]
        self.assertTrue(da_troca, u"nenhum formulario de trocar_take na tela")
        self.assertTrue(all(re.search(self.CAMPO, f) for f in da_troca))

    def test_o_campo_nao_vem_preenchido_para_o_padrao_continuar_sendo_o_padrao(self):
        tag = re.search(self.CAMPO, TC.tela(self.t)).group(0)
        self.assertNotIn(u'value="', tag)


if __name__ == "__main__":
    unittest.main()
