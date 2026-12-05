# -*- coding: utf-8 -*-
u"""O caminho de volta do editor: compilar, gravar a versao e enfileirar o render.

Ate 18/11/2026 a tela lia, mostrava, tocava e deixava editar, e NAO salvava: o que o operador
mexia morria no fechar da aba. O que fecha o laco e uma acao so, e ela tem uma ordem que nao e
gosto: valida ANTES de escrever. Meia timeline no disco e pior que nenhuma, porque o render aceita
e o QA so reclama depois de 498 s medianos de render (edicao_operar.py).

A outra metade e a validade do proxy. Depois de uma troca de take ou de um deslize de janela o
`_proxy/clip_NN.mp4` daquele bloco deixa de corresponder ao conteudo; hoje a tela resolve isso so
na memoria do navegador, e gravada e reaberta ela mostraria o proxy velho sem saber. O conserto e
comparar a assinatura do clipe com a que o `_proxy/_indice.json` registra, no carregamento, sem
mexer no schema do documento.

Nenhum teste daqui toca /home/agentes/ofertas: todo criativo nasce num tempfile.mkdtemp(), no
padrao do tests/test_edicao.py e do tests/test_trocar_take_inicio.py. Os testes do salvar passam
pelo `servidor.acao` de verdade, como o POST do navegador.
"""
from __future__ import unicode_literals
import io
import json
import os
import shutil
import tempfile
import threading
import time
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from motor import config
from construcao import criativos as C
from construcao import edicao as E
from construcao import proxies as PX
from painel import editor as ED
from painel import editor_salvar as ES
from painel import servidor
from painel import tela_editor

PALAVRAS = u"uno dos tres cuatro cinco seis siete ocho nueve diez once doce".split()
PASSO = 0.5
NARRACAO = len(PALAVRAS) * PASSO      # 6,0 s: os cortes caem em 2,0 / 4,0 / 6,3
DUR_TAKE = 20.0
# o campo que o proxies.gerar grava em cada item do _proxy/_indice.json com a assinatura DO
# CLIPE. Escrito a mao aqui para o teste montar o indice sem rodar ffmpeg nenhum.
CHAVE_CLIPE = u"assinatura_clipe"


def _escrever(caminho, texto):
    d = os.path.dirname(caminho)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with io.open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)


def _gravar(caminho, dados):
    _escrever(caminho, json.dumps(dados, ensure_ascii=False, indent=1))


def _transcricao():
    ws = [{"start": round(i * PASSO, 2), "end": round((i + 1) * PASSO, 2), "word": w, "probability": 0.9}
          for i, w in enumerate(PALAVRAS)]
    return {"language": "es", "duration": NARRACAO,
            "segments": [{"start": 0.0, "end": 3.0, "text": u" ".join(PALAVRAS[:6]), "words": ws[:6]},
                         {"start": 3.0, "end": 6.0, "text": u" ".join(PALAVRAS[6:]), "words": ws[6:]}]}


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR)
        config.OFERTAS_DIR = tempfile.mkdtemp()
        config.FILA_DIR = tempfile.mkdtemp()
        config.LOGS_DIR = tempfile.mkdtemp()
        self.addCleanup(self._devolver)
        self.id = u"constr-teste-salvar"
        self.t = {u"id": self.id, u"oferta": u"CONSTRUCAO/teste-salvar", u"fluxo": u"construir-oferta",
                  u"estado": u"concluido", u"passo": 0,
                  u"entrada": {u"titulo": u"Oferta de teste", u"idioma": u"es"}}
        _gravar(os.path.join(config.FILA_DIR, self.id + u".json"), self.t)
        self.pasta = os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"teste-salvar")
        self.cd = os.path.join(self.pasta, u"Criativos", u"01-um")
        inv = os.path.join(self.pasta, u"Criativos", u"takes", u"_inventario")
        os.makedirs(self.cd)
        for nome in (u"t1.mov", u"t2.mov", u"t3.mov"):
            _escrever(os.path.join(self.pasta, u"Criativos", u"takes", nome), u"video")
        _gravar(os.path.join(inv, u"takes.json"), {u"takes": [
            {u"path": u"t1.mov", u"duracao": DUR_TAKE, u"largura": 1080, u"altura": 1920, u"hdr": False, u"quadros": []},
            {u"path": u"t2.mov", u"duracao": DUR_TAKE, u"largura": 1080, u"altura": 1920, u"hdr": False, u"quadros": []},
            {u"path": u"t3.mov", u"duracao": DUR_TAKE, u"largura": 1080, u"altura": 1920, u"hdr": False, u"quadros": []}]})
        _gravar(os.path.join(inv, u"leitura.json"), {u"takes": [
            {u"arquivo": u"t1.mov", u"mostra": u"um termostato", u"texto": u"FICHA D-002", u"problema": u""}]})
        _gravar(os.path.join(self.cd, u"transcricao.json"), _transcricao())
        _escrever(os.path.join(self.cd, u"copy.txt"), u" ".join(PALAVRAS) + u"\n")
        _gravar(os.path.join(self.cd, u"meta.json"), {u"nome": u"Um", u"ticket": u"criat-teste-01",
                                                      u"voz": u"vz1", u"velocidade": 1.0, u"revisoes": []})
        _gravar(os.path.join(self.cd, u"timeline.json"), {
            u"transition_times": [2.0], u"fade_start": 5.6, u"fade_duration": 0.4,
            u"allow_repeats": False, u"segments": [
                {u"path": u"t1.mov", u"start": 1.0, u"duration": 2.0, u"hdr": False},
                {u"path": u"t2.mov", u"start": 3.0, u"duration": 2.0, u"hdr": False},
                {u"path": u"t3.mov", u"start": 0.5, u"duration": 2.3, u"hdr": False}]})
        for n in (u"narracao_limpa.wav", u"narracao_limpa-1x.wav"):
            _escrever(os.path.join(self.cd, n), u"x")
        _escrever(os.path.join(self.cd, u"final.mp4"), u"video final")

    def _devolver(self):
        for d in (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR):
            shutil.rmtree(d, ignore_errors=True)
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = self._orig

    # ---------- atalhos ----------
    def doc(self):
        return E.derivar(self.cd)

    def form(self, doc, **kw):
        base = {u"id": [self.id], u"acao": [u"edicao_salvar"], u"pasta": [u"01-um"],
                u"doc": [json.dumps(doc, ensure_ascii=False)], u"_json": [u"1"]}
        base.update({k: [v] for k, v in kw.items()})
        return base

    def salvar(self, doc, **kw):
        f = self.form(doc, **kw)
        return servidor.acao(f), f

    def timeline(self):
        return C._json(os.path.join(self.cd, u"timeline.json"))

    def meta(self):
        return C._json(os.path.join(self.cd, u"meta.json"), {}) or {}

    def tickets_novos(self):
        return sorted(f for f in os.listdir(config.FILA_DIR) if f != self.id + u".json")

    def arquivos(self):
        return sorted(os.listdir(self.cd))


class TestSalvarGrava(Base):
    def test_salvar_grava_o_timeline_com_a_mudanca(self):
        doc = E.aplicar(self.doc(), {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5})
        erro, _ = self.salvar(doc)
        self.assertIsNone(erro)
        self.assertEqual(self.timeline()[u"segments"][0][u"start"], 4.5)

    def test_salvar_grava_o_edicao_v0_na_primeira_vez(self):
        u"""O v0 e a foto do documento DERIVADO, gravada antes de qualquer mudanca: sem ele a versao
        original so existiria como funcao de arquivos que a edicao vai sobrescrever."""
        doc = E.aplicar(self.doc(), {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5})
        self.assertNotIn(u"edicao-v0.json", self.arquivos())
        self.assertIsNone(self.salvar(doc)[0])
        v0 = C._json(os.path.join(self.cd, u"edicao-v0.json"))
        self.assertEqual(E.trilha(v0, u"v1")[u"clipes"][0][u"fonte_de"], 1.0)
        self.assertFalse(v0[u"derivado_de"][u"editado"])

    def test_salvar_grava_o_edicao_vk_na_vez_k(self):
        self.assertIsNone(self.salvar(E.aplicar(self.doc(), {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5}))[0])
        self.assertIn(u"edicao-v1.json", self.arquivos())
        atual = C._json(os.path.join(self.cd, u"edicao.json"))
        self.assertIsNone(self.salvar(E.aplicar(atual, {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 6.0}))[0])
        self.assertIn(u"edicao-v2.json", self.arquivos())
        self.assertEqual(E.trilha(C._json(os.path.join(self.cd, u"edicao-v2.json")), u"v1")[u"clipes"][0][u"fonte_de"], 6.0)
        # o v0 nao e reescrito na segunda vez: ele e a origem, nao a anterior
        self.assertEqual(E.trilha(C._json(os.path.join(self.cd, u"edicao-v0.json")), u"v1")[u"clipes"][0][u"fonte_de"], 1.0)

    def test_salvar_acrescenta_uma_entrada_em_revisoes(self):
        doc = E.aplicar(self.doc(), {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5})
        self.assertEqual(self.meta().get(u"revisoes"), [])
        self.assertIsNone(self.salvar(doc)[0])
        revs = self.meta()[u"revisoes"]
        self.assertEqual(len(revs), 1)
        self.assertEqual((revs[0][u"tipo"], revs[0][u"k"], revs[0][u"documento"]), (u"edicao", 1, u"edicao-v1.json"))
        self.assertEqual(revs[0][u"ticket"], self.tickets_novos()[0][:-5])
        self.assertIn(u"c01", revs[0][u"resumo"])

    def test_salvar_guarda_o_final_anterior_como_final_vk(self):
        u"""O render novo escreve final.mp4: sem guardar, a versao que o operador tinha desaparece e
        nao ha lado a lado nenhum para comparar."""
        self.assertIsNone(self.salvar(E.aplicar(self.doc(), {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5}))[0])
        self.assertIn(u"final-v1.mp4", self.arquivos())
        self.assertNotIn(u"final.mp4", self.arquivos())


class TestSalvarEnfileira(Base):
    def test_salvar_enfileira_um_ticket_do_fluxo_revisar_criativo(self):
        doc = E.aplicar(self.doc(), {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5})
        self.assertIsNone(self.salvar(doc)[0])
        novos = self.tickets_novos()
        self.assertEqual(len(novos), 1, u"enfileirou %d tickets" % len(novos))
        t = C._json(os.path.join(config.FILA_DIR, novos[0]))
        self.assertEqual(t[u"fluxo"], u"revisar-criativo")
        self.assertEqual((t[u"estado"], t[u"passo"]), (u"pendente", 0))
        self.assertEqual(t[u"oferta"], self.t[u"oferta"])
        self.assertEqual(t[u"origem"], self.id)
        self.assertEqual(t[u"entrada"][u"criativo"], u"Criativos/01-um")

    def test_o_aviso_da_acao_diz_o_ticket_que_entrou(self):
        erro, f = self.salvar(E.aplicar(self.doc(), {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5}))
        self.assertIsNone(erro)
        self.assertIn(self.tickets_novos()[0][:-5], f[u"_aviso"][0])


class TestARecusaNaoGravaNada(Base):
    def sem_corte(self):
        u"""Duracao mudada sem corte de programa: a borda de um bloco e uma palavra."""
        doc = self.doc()
        E.trilha(doc, u"v1")[u"clipes"][0][u"dur"] = 3.0
        return doc

    def fora_do_take(self):
        u"""A janela passa do fim do take: 19,5 s + 2,0 s em take de 20,0 s."""
        doc = self.doc()
        E.trilha(doc, u"v1")[u"clipes"][0][u"fonte_de"] = 19.5
        return doc

    def frase_do_motor(self, doc):
        with self.assertRaises(E.Recusado) as ex:
            E.compilar(self.cd, doc, gravar=False)
        return u"%s" % ex.exception

    def nada_gravado(self, antes):
        self.assertEqual(self.timeline(), antes, u"gravou o timeline.json de um documento recusado")
        self.assertEqual(self.meta().get(u"revisoes"), [], u"indexou uma revisao que nao houve")
        self.assertEqual(self.tickets_novos(), [], u"enfileirou render de um documento recusado")
        arqs = self.arquivos()
        self.assertIn(u"final.mp4", arqs, u"guardou o final.mp4 numa revisao que nao houve")
        self.assertEqual([a for a in arqs if a.startswith(u"edicao")], [],
                         u"gravou documento de edicao de um documento recusado")

    def test_documento_com_duracao_mudada_sem_corte_e_recusado(self):
        antes = self.timeline()
        erro, _ = self.salvar(self.sem_corte())
        self.assertTrue(erro)
        self.nada_gravado(antes)

    def test_documento_com_janela_fora_do_take_e_recusado(self):
        antes = self.timeline()
        erro, _ = self.salvar(self.fora_do_take())
        self.assertTrue(erro)
        self.nada_gravado(antes)

    def test_a_frase_da_recusa_e_a_que_o_motor_devolveu(self):
        u"""Sem reescrever: a frase do motor ja explica o problema em portugues claro."""
        for montar in (self.sem_corte, self.fora_do_take):
            doc = montar()
            esperada = self.frase_do_motor(doc)
            erro, _ = self.salvar(doc)
            self.assertEqual(erro, esperada)

    def test_documento_ilegivel_recusa_sem_gravar(self):
        antes = self.timeline()
        f = self.form(self.doc())
        f[u"doc"] = [u"{nao e json"]
        erro = servidor.acao(f)
        self.assertTrue(erro)
        self.nada_gravado(antes)


class TestValidadeDoProxy(Base):
    u"""Depois de uma troca de take ou de um deslize, o clip_NN.mp4 daquele bloco deixa de
    corresponder ao conteudo. A decisao e no carregamento, comparando assinaturas: a do clipe, que o
    documento ja traz, contra a que o `_proxy/_indice.json` registra."""

    def indice(self, itens):
        _gravar(os.path.join(self.cd, u"_proxy", u"_indice.json"), {u"versao": 1, u"itens": itens})

    def com_proxies(self, doc):
        for c in E.trilha(doc, u"v1")[u"clipes"]:
            _escrever(os.path.join(self.cd, c[u"proxy"].replace(u"/", os.sep)), u"mp4")

    def test_proxy_com_assinatura_igual_e_valido(self):
        doc = self.doc()
        self.com_proxies(doc)
        self.indice({os.path.basename(c[u"proxy"]): {CHAVE_CLIPE: c[u"assinatura"]}
                     for c in E.trilha(doc, u"v1")[u"clipes"]})
        val = ED.proxies_validos(doc, self.cd)
        self.assertEqual(val, {u"c01": True, u"c02": True, u"c03": True})

    def test_proxy_com_assinatura_diferente_e_invalido(self):
        doc = self.doc()
        self.com_proxies(doc)
        self.indice({os.path.basename(c[u"proxy"]): {CHAVE_CLIPE: c[u"assinatura"]}
                     for c in E.trilha(doc, u"v1")[u"clipes"]})
        # o deslize muda a assinatura do clipe e nao o arquivo do proxy: e exatamente o defeito
        novo = E.aplicar(doc, {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5})
        val = ED.proxies_validos(novo, self.cd)
        self.assertFalse(val[u"c01"])
        self.assertTrue(val[u"c02"] and val[u"c03"])

    def test_proxy_ausente_do_indice_e_invalido(self):
        u"""Indice sem a assinatura do clipe e "nao sei": assume invalido, e a previa cai para o
        proxy do take com o deslocamento certo, que e o que o navegador ja faz."""
        doc = self.doc()
        self.com_proxies(doc)
        self.indice({u"clip_01.mp4": {u"assinatura": u"a-do-proxies-py-sem-a-do-clipe"}})
        val = ED.proxies_validos(doc, self.cd)
        self.assertEqual(val, {u"c01": False, u"c02": False, u"c03": False})

    def test_sem_indice_nenhum_todos_invalidos(self):
        doc = self.doc()
        self.com_proxies(doc)
        self.assertEqual(ED.proxies_validos(doc, self.cd), {u"c01": False, u"c02": False, u"c03": False})

    def test_proxy_que_nao_esta_no_disco_e_invalido(self):
        doc = self.doc()
        self.indice({os.path.basename(c[u"proxy"]): {CHAVE_CLIPE: c[u"assinatura"]}
                     for c in E.trilha(doc, u"v1")[u"clipes"]})
        self.assertEqual(ED.proxies_validos(doc, self.cd), {u"c01": False, u"c02": False, u"c03": False})

    def test_a_validade_nao_entra_no_schema_do_documento(self):
        u"""Campo derivado: calculado no carregamento, nunca gravado no documento."""
        doc = self.doc()
        self.com_proxies(doc)
        self.indice({os.path.basename(c[u"proxy"]): {CHAVE_CLIPE: c[u"assinatura"]}
                     for c in E.trilha(doc, u"v1")[u"clipes"]})
        ED.proxies_validos(doc, self.cd)
        for c in E.trilha(doc, u"v1")[u"clipes"]:
            self.assertEqual(sorted(k for k in c if k.startswith(u"proxy")), [u"proxy"])

    def test_a_tela_manda_a_validade_para_o_navegador(self):
        doc = self.doc()
        self.com_proxies(doc)
        self.indice({os.path.basename(c[u"proxy"]): {CHAVE_CLIPE: c[u"assinatura"]}
                     for c in E.trilha(doc, u"v1")[u"clipes"]})
        html = tela_editor.tela(doc=doc, pasta=self.cd, ticket=self.id, criativo=u"Criativos/01-um")
        self.assertIn(u"</html>", html)
        self.assertIn(u'"validade"', html)
        self.assertIn(u'"c01": true', html.replace(u'"c01":true', u'"c01": true'))


class TestAAssinaturaVemDoServidor(Base):
    u"""O editor.js muda `fonte_de` no documento e NAO mexe na assinatura: ela e um sha1 do
    contrato, e quem assina e o motor. Achado em 18/11/2026 usando a tela de verdade: a
    primeira edicao salva pelo navegador gravou a janela nova com a assinatura velha, e
    assinatura velha e uma mentira cara, porque e por ela que o render decide o que
    reaproveitar e que a previa decide se o proxy daquele bloco ainda vale."""

    def do_navegador(self):
        doc = self.doc()
        c = E.trilha(doc, u"v1")[u"clipes"][0]
        c[u"fonte_de"] = 4.5         # exatamente o que o editor.js faz, e so isso
        return doc

    def test_a_assinatura_do_clipe_e_refeita_no_servidor(self):
        doc = self.do_navegador()
        velha = E.trilha(doc, u"v1")[u"clipes"][0][u"assinatura"]
        self.assertIsNone(self.salvar(doc)[0])
        novo = E.trilha(C._json(os.path.join(self.cd, u"edicao-v1.json")), u"v1")[u"clipes"][0]
        o = novo[u"origem"]
        self.assertEqual(novo[u"assinatura"],
                         E.assinatura(o[u"arquivo"], 4.5, novo[u"dur"], o[u"hdr"]))
        self.assertNotEqual(novo[u'assinatura'], velha)

    def test_e_o_resumo_nomeia_o_bloco_que_mudou(self):
        u"""Com a assinatura velha o resumo dizia "nenhum bloco mudou de conteúdo" de uma
        edicao que mudou um bloco."""
        self.assertIsNone(self.salvar(self.do_navegador())[0])
        self.assertIn(u"c01", self.meta()[u"revisoes"][0][u"resumo"])

    def test_o_documento_que_o_navegador_mandou_nao_e_tocado(self):
        doc = self.do_navegador()
        velha = E.trilha(doc, u"v1")[u"clipes"][0][u"assinatura"]
        self.assertIsNone(self.salvar(doc)[0])
        self.assertEqual(E.trilha(doc, u"v1")[u"clipes"][0][u"assinatura"], velha)

class TestAcompanhar(Base):
    def um_ticket(self):
        doc = E.aplicar(self.doc(), {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5})
        self.assertIsNone(self.salvar(doc)[0])
        return self.tickets_novos()[0][:-5]

    def test_a_tela_mostra_o_estado_do_ticket_enquanto_ele_roda(self):
        tid = self.um_ticket()
        est = ES.estado(tid)
        self.assertTrue(est[u"vivo"])
        self.assertEqual(est[u"estado"], u"pendente")
        self.assertEqual(est[u"passos"], 4)        # legendas, renderizar, validar, entrega
        self.assertEqual(est[u"passo_n"], 1)
        self.assertTrue(est[u"passo_nome"])
        self.assertEqual(est[u"criativo"], u"Criativos/01-um")
        # e o navegador tem onde perguntar
        with io.open(os.path.join(os.path.dirname(os.path.abspath(tela_editor.__file__)),
                                  u"estatico", u"editor.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn(u"/edicao-estado/", js)

    def test_o_passo_que_esta_rodando_aparece_pelo_nome(self):
        tid = self.um_ticket()
        t = C._json(os.path.join(config.FILA_DIR, tid + u".json"))
        t[u"estado"] = u"em_andamento"
        t[u"passo"] = 1
        _gravar(os.path.join(config.FILA_DIR, tid + u".json"), t)
        est = ES.estado(tid)
        self.assertTrue(est[u"vivo"])
        self.assertEqual(est[u"passo_n"], 2)
        self.assertIn(u"render", est[u"passo_nome"].lower())

    def test_quando_conclui_oferece_o_video_novo_e_o_anterior(self):
        tid = self.um_ticket()
        t = C._json(os.path.join(config.FILA_DIR, tid + u".json"))
        t[u"estado"] = u"concluido"
        t[u"passo"] = 4
        _gravar(os.path.join(config.FILA_DIR, tid + u".json"), t)
        _escrever(os.path.join(self.cd, u"final.mp4"), u"video novo")
        est = ES.estado(tid)
        self.assertFalse(est[u"vivo"])
        self.assertTrue(est[u"video"].endswith(u"/final.mp4"), est[u"video"])
        self.assertTrue(est[u"video_anterior"].endswith(u"/final-v1.mp4"), est[u"video_anterior"])
        self.assertTrue(est[u"video"].startswith(u"/arq/"))

    def test_ticket_que_nao_existe_nao_derruba_a_tela(self):
        est = ES.estado(u"criat-que-nunca-houve-r9")
        self.assertFalse(est[u"vivo"])
        self.assertTrue(est[u"erro"])


class TestRetomarOAcompanhamento(Base):
    u"""O render leva uns 4 minutos e o operador recarrega a pagina, muda de aba, volta
    depois. Sem retomar, o acompanhamento so existe na memoria daquela aba: recarregou,
    sumiu, e a tela volta a nao dizer nada sobre o render que esta rodando naquele instante."""

    def test_a_tela_retoma_o_render_que_ficou_rodando(self):
        doc = E.aplicar(self.doc(), {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5})
        self.assertIsNone(self.salvar(doc)[0])
        tid = self.tickets_novos()[0][:-5]
        html = tela_editor.tela(pasta=self.cd, ticket=self.id, criativo=u"Criativos/01-um")
        self.assertIn(u"</html>", html)
        self.assertIn(u'"ticket_render": "%s"' % tid, html)

    def test_criativo_sem_revisao_nenhuma_nao_manda_ticket(self):
        html = tela_editor.tela(pasta=self.cd, ticket=self.id, criativo=u"Criativos/01-um")
        self.assertIn(u'"ticket_render": ""', html)

class TestRegerarProxies(Base):
    def setUp(self):
        Base.setUp(self)
        self.solta = threading.Event()
        self.entrou = threading.Event()
        self._gerar = PX.gerar

        def devagar(cd, od, forcar=False):
            self.entrou.set()
            self.solta.wait(10)
            return {u"gerados": [u"clip_01.mp4"], u"mantidos": [], u"falhas": [],
                    u"segundos": 88.2, u"bytes": 1234}

        PX.gerar = devagar
        self.addCleanup(self._devolver_gerar)

    def _devolver_gerar(self):
        self.solta.set()
        PX.gerar = self._gerar

    def test_regerar_proxies_nao_trava_a_requisicao(self):
        u"""Medido em 18/11/2026: os 13 blocos de um criativo custam 88 s e a pasta inteira com os
        takes 275 s. Nenhuma requisicao que o navegador espera pode durar isso."""
        t0 = time.time()
        f = {u"id": [self.id], u"acao": [u"edicao_proxies"], u"pasta": [u"01-um"], u"_json": [u"1"]}
        self.assertIsNone(servidor.acao(f))
        gasto = time.time() - t0
        self.assertLess(gasto, 2.0, u"a acao esperou a geracao: %.1f s" % gasto)
        self.assertTrue(self.entrou.wait(5), u"a geracao nem comecou")
        self.assertTrue(ES.gerando(self.cd))
        self.assertIn(u"proxies", f[u"_aviso"][0])
        self.solta.set()
        ES.esperar(self.cd, 10)
        self.assertFalse(ES.gerando(self.cd))
        rel = C._json(os.path.join(self.cd, u"_proxy", ES.RELATORIO))
        self.assertEqual(rel[u"gerados"], [u"clip_01.mp4"])

    def test_duas_vezes_seguidas_nao_dobram_a_geracao(self):
        r, erro = ES.regerar(self.pasta, u"01-um")
        self.assertIsNone(erro)
        self.assertTrue(self.entrou.wait(5))
        r2, erro2 = ES.regerar(self.pasta, u"01-um")
        self.assertIsNone(r2)
        self.assertTrue(erro2)
        self.solta.set()
        ES.esperar(self.cd, 10)

    def test_a_tela_oferece_o_botao_de_regerar_e_o_de_salvar(self):
        html = tela_editor.tela(pasta=self.cd, ticket=self.id, criativo=u"Criativos/01-um")
        self.assertIn(u"</html>", html)
        self.assertIn(u"edSalvar", html)
        self.assertIn(u"edProxies", html)


if __name__ == "__main__":
    unittest.main()
