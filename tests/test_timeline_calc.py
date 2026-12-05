# -*- coding: utf-8 -*-
u"""A aritmética da timeline sai do agente e vira código.

Hoje o agente decide E calcula: a duração de cada trecho a partir dos tempos das palavras, se a soma
cobre a narração com 0,3 s de folga, se start+duration cabe no take, se a segunda aparição de um take
vem depois da primeira. Isso é conta, e conta ele erra: o `conferir_timeline` só reprova depois, e o
passo volta para o agente refazer.

O julgamento que é dele é outro, e continua sendo: QUAL take sustenta QUAL frase. É isso que ele
escreve no casamento.json, uma entrada por trecho, em ordem:

    {"ate_palavra": 12, "path": "IMG_5671.MOV", "start": 0.4, "secao": true}

`ate_palavra` é até qual palavra da narração aquele take fica no ar (a contagem corre por todas as
palavras de transcricao.json, na ordem). `secao` é opcional e marca o trecho que abre uma seção nova
da narrativa, que é de onde saem os transition_times.

A transcrição é sempre a do áudio FINAL: quando a narração é acelerada, o passo `limpar` transcreve o
acelerado de novo, e são esses tempos que entram aqui.
"""
import io
import json
import os
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from motor import config
from construcao import criativo_passo as CP
from construcao import timeline_calc as TC


def palavra(i, fim):
    return {u"start": fim - 0.5, u"end": fim, u"word": u"p%d" % i}


TRANSCRICAO = {u"duration": 6.2,
               u"segments": [{u"words": [palavra(1, 1.0), palavra(2, 2.0), palavra(3, 3.0)]},
                             {u"words": [palavra(4, 4.0), palavra(5, 5.0), palavra(6, 6.0)]}]}

TAKES = [{u"path": u"a.mov", u"duracao": 10.0, u"hdr": True},
         {u"path": u"b.mov", u"duracao": 8.0, u"hdr": False}]

CASAMENTO = [{u"ate_palavra": 3, u"path": u"a.mov", u"start": 0.2},
             {u"ate_palavra": 6, u"path": u"b.mov", u"start": 0.0}]


class TestMontar(unittest.TestCase):
    def montar(self, casamento=None, transcricao=None, takes=None):
        return TC.montar(CASAMENTO if casamento is None else casamento,
                         TRANSCRICAO if transcricao is None else transcricao,
                         TAKES if takes is None else takes)

    def test_a_duracao_sai_dos_tempos_das_palavras(self):
        u"""A narração governa os cortes: o trecho acaba quando acaba a palavra que ele cobre."""
        tl, erros = self.montar()
        self.assertEqual(erros, [])
        self.assertEqual([s[u"duration"] for s in tl[u"segments"]], [3.0, 3.5])
        self.assertEqual([s[u"start"] for s in tl[u"segments"]], [0.2, 0.0])

    def test_a_soma_cobre_a_narracao_com_tres_decimos_de_folga(self):
        tl, _ = self.montar()
        self.assertAlmostEqual(sum(s[u"duration"] for s in tl[u"segments"]), 6.5, places=2)

    def test_o_hdr_vem_do_inventario_e_nao_do_agente(self):
        u"""Quem sabe se o take é HLG é o ffprobe do inventário, não quem escolheu o take."""
        cas = [dict(CASAMENTO[0], hdr=False), dict(CASAMENTO[1], hdr=True)]
        tl, _ = self.montar(cas)
        self.assertEqual([s[u"hdr"] for s in tl[u"segments"]], [True, False])

    def test_o_fade_fecha_no_fim_da_narracao(self):
        tl, _ = self.montar()
        self.assertEqual(tl[u"fade_start"], 5.8)
        self.assertEqual(tl[u"fade_duration"], 0.4)

    def test_as_transicoes_saem_das_secoes_marcadas(self):
        cas = [CASAMENTO[0], dict(CASAMENTO[1], secao=True)]
        tl, _ = self.montar(cas)
        self.assertEqual(tl[u"transition_times"], [3.0])

    def test_o_primeiro_trecho_nunca_e_transicao(self):
        u"""Não há seção anterior para transicionar: o gblur cairia no primeiro quadro."""
        cas = [dict(CASAMENTO[0], secao=True), CASAMENTO[1]]
        tl, _ = self.montar(cas)
        self.assertEqual(tl[u"transition_times"], [])

    def test_sem_secao_marcada_nao_ha_transicao(self):
        tl, _ = self.montar()
        self.assertEqual(tl[u"transition_times"], [])

    def test_aceita_o_casamento_embrulhado_em_segments(self):
        tl, erros = self.montar({u"segments": CASAMENTO})
        self.assertEqual(erros, [])
        self.assertEqual(len(tl[u"segments"]), 2)


class TestRepeticaoDeTake(unittest.TestCase):
    def test_repetir_para_frente_passa_e_declara_allow_repeats(self):
        u"""O renderizar.py recusa repetição não declarada, e quem sabe que ela existe é quem contou."""
        cas = [{u"ate_palavra": 3, u"path": u"a.mov", u"start": 0.2},
               {u"ate_palavra": 6, u"path": u"a.mov", u"start": 4.0}]
        tl, erros = TC.montar(cas, TRANSCRICAO, TAKES)
        self.assertEqual(erros, [])
        self.assertTrue(tl[u"allow_repeats"])

    def test_sem_repeticao_o_allow_repeats_fica_desligado(self):
        tl, _ = TC.montar(CASAMENTO, TRANSCRICAO, TAKES)
        self.assertFalse(tl[u"allow_repeats"])

    def test_repetir_para_tras_e_erro(self):
        u"""Um take é uma demonstração que anda: ler os pedaços fora de ordem desmonta o que ela mostra."""
        cas = [{u"ate_palavra": 3, u"path": u"a.mov", u"start": 4.0},
               {u"ate_palavra": 6, u"path": u"a.mov", u"start": 1.0}]
        tl, erros = TC.montar(cas, TRANSCRICAO, TAKES)
        self.assertIsNone(tl)
        self.assertEqual(len(erros), 1)
        self.assertIn(u"a.mov", erros[0])

    def test_a_mesma_janela_duas_vezes_e_erro(self):
        u"""Mesma janela é a mesma imagem duas vezes, que é a monotonia que a regra evita."""
        cas = [{u"ate_palavra": 3, u"path": u"a.mov", u"start": 0.0},
               {u"ate_palavra": 6, u"path": u"a.mov", u"start": 0.0}]
        tl, erros = TC.montar(cas, TRANSCRICAO, TAKES)
        self.assertIsNone(tl)
        self.assertTrue(erros)


class TestOQueVoltaComoErro(unittest.TestCase):
    def erros(self, cas, transcricao=None, takes=None):
        tl, erros = TC.montar(cas, transcricao or TRANSCRICAO, takes or TAKES)
        self.assertIsNone(tl, u"com erro não se devolve timeline pela metade")
        return erros

    def test_trecho_que_passa_do_fim_do_take(self):
        cas = [{u"ate_palavra": 3, u"path": u"b.mov", u"start": 6.0},
               {u"ate_palavra": 6, u"path": u"a.mov", u"start": 0.0}]
        e = self.erros(cas)
        self.assertIn(u"b.mov", e[0])
        self.assertIn(u"8.0", e[0])

    def test_palavras_fora_de_ordem(self):
        cas = [{u"ate_palavra": 4, u"path": u"a.mov", u"start": 0.0},
               {u"ate_palavra": 4, u"path": u"b.mov", u"start": 0.0},
               {u"ate_palavra": 6, u"path": u"a.mov", u"start": 5.0}]
        self.assertIn(u"ordem", u" ".join(self.erros(cas)))

    def test_palavra_que_nao_existe(self):
        cas = [{u"ate_palavra": 99, u"path": u"a.mov", u"start": 0.0}]
        self.assertIn(u"99", u" ".join(self.erros(cas)))

    def test_o_ultimo_trecho_tem_de_ir_ate_a_ultima_palavra(self):
        u"""Parar antes deixa narração sem imagem, que é o que o QA reprova depois."""
        cas = [{u"ate_palavra": 3, u"path": u"a.mov", u"start": 0.0},
               {u"ate_palavra": 5, u"path": u"b.mov", u"start": 0.0}]
        self.assertIn(u"6", u" ".join(self.erros(cas)))

    def test_take_fora_do_inventario(self):
        cas = [{u"ate_palavra": 6, u"path": u"nao-existe.mov", u"start": 0.0}]
        self.assertIn(u"nao-existe.mov", u" ".join(self.erros(cas)))

    def test_start_negativo(self):
        cas = [{u"ate_palavra": 6, u"path": u"a.mov", u"start": -1.0}]
        self.assertTrue(self.erros(cas))

    def test_casamento_vazio(self):
        self.assertTrue(self.erros([]))

    def test_transcricao_sem_palavras(self):
        self.assertTrue(self.erros(CASAMENTO, transcricao={u"segments": []}))

    def test_palavra_sem_tempo_vira_erro_escrito_e_nao_excecao(self):
        u"""Achado da revisão: o passo tem de poder DIZER o que está errado. Traceback no log do
        ticket não diz ao agente que o problema é o timestamp e não a escolha dele."""
        tr = {u"duration": 6.2, u"segments": [{u"words": [palavra(1, 1.0), {u"start": 1.5, u"end": None},
                                                          palavra(3, 3.0), palavra(4, 4.0),
                                                          palavra(5, 5.0), palavra(6, 6.0)]}]}
        cas = [{u"ate_palavra": 2, u"path": u"a.mov", u"start": 0.0},
               {u"ate_palavra": 6, u"path": u"b.mov", u"start": 0.0}]
        tl, erros = TC.montar(cas, tr, TAKES)
        self.assertIsNone(tl)
        self.assertTrue(erros)
        self.assertIn(u"2", u" ".join(erros))

    def test_entrada_sem_os_campos_obrigatorios(self):
        u"""Faltar campo é erro escrito, não exceção: o passo tem de poder dizer o que faltou."""
        self.assertTrue(self.erros([{u"path": u"a.mov"}]))
        self.assertTrue(self.erros([{u"ate_palavra": 6, u"start": 0.0}]))


class TestOPassoUsaOCasamento(unittest.TestCase):
    u"""O passo `renderizar` monta a timeline a partir do casamento.json quando ela não existe.

    Quando ela existe, o casamento é ignorado: é assim que a revisão pontual continua funcionando, em
    que o operador troca um take e o painel reescreve a timeline.json direto, sem agente.
    """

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
        self.gravar(os.path.join(d, u"takes.json"),
                    {u"takes": [{u"path": u"a.mp4", u"duracao": 60.0, u"hdr": True},
                                {u"path": u"b.mp4", u"duracao": 60.0, u"hdr": False}]})
        for n in (u"a.mp4", u"b.mp4"):
            with io.open(os.path.join(self.od, u"Criativos", u"takes", n), "wb") as f:
                f.write(b"video")
        self.gravar(os.path.join(self.cd, u"meta.json"), {u"nome": u"um"})
        self.gravar(os.path.join(self.cd, u"transcricao.json"), TRANSCRICAO)

    def _devolver(self):
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = self._orig

    def gravar(self, p, d):
        with io.open(p, "w", encoding="utf-8") as f:
            f.write(json.dumps(d, ensure_ascii=False))

    def lida(self):
        with io.open(os.path.join(self.cd, u"timeline.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_monta_a_timeline_a_partir_do_casamento(self):
        self.gravar(os.path.join(self.cd, u"casamento.json"),
                    [{u"ate_palavra": 3, u"path": u"a.mp4", u"start": 0.2},
                     {u"ate_palavra": 6, u"path": u"b.mp4", u"start": 0.0}])
        self.assertTrue(CP.conferir_timeline(self.od, self.cd))
        tl = self.lida()
        self.assertEqual([s[u"duration"] for s in tl[u"segments"]], [3.0, 3.5])
        self.assertEqual([s[u"hdr"] for s in tl[u"segments"]], [True, False])

    def test_casamento_com_erro_de_conta_reprova_o_passo(self):
        self.gravar(os.path.join(self.cd, u"casamento.json"),
                    [{u"ate_palavra": 3, u"path": u"a.mp4", u"start": 0.2}])
        self.assertFalse(CP.conferir_timeline(self.od, self.cd))

    def test_timeline_que_ja_existe_manda_e_o_casamento_e_ignorado(self):
        u"""A revisão pontual reescreve a timeline.json na mão: ela não pode ser recalculada."""
        self.gravar(os.path.join(self.cd, u"timeline.json"),
                    {u"segments": [{u"path": u"a.mp4", u"start": 1.0, u"duration": 9.0}]})
        self.gravar(os.path.join(self.cd, u"casamento.json"),
                    [{u"ate_palavra": 6, u"path": u"b.mp4", u"start": 0.0}])
        self.assertTrue(CP.conferir_timeline(self.od, self.cd))
        self.assertEqual(self.lida()[u"segments"][0][u"path"], u"a.mp4")

    def test_sem_casamento_e_sem_timeline_continua_reprovando(self):
        self.assertFalse(CP.conferir_timeline(self.od, self.cd))

    def test_timeline_so_vai_para_o_disco_depois_de_conferida(self):
        u"""Achado da revisão de 08/11/2026, reproduzido: a timeline era gravada assim que o
        timeline_calc devolvia sem erro, e as conferências que vêm depois (hook, limite do take,
        cobertura, repetição) podiam reprovar com o arquivo já no disco. Como o casamento só é lido
        quando a timeline NÃO existe, a partir dali o casamento virava letra morta: o agente podia
        corrigir o que quisesse que ninguém mais lia.

        Aqui o casamento é aritmeticamente válido (o timeline_calc passa) e quem reprova é o laço do
        inventário, porque o hook escolhido pelo operador é mais curto que o trecho que ele assume."""
        self.gravar(os.path.join(self.cd, u"meta.json"), {u"nome": u"um", u"hook_take": u"b.mp4"})
        self.gravar(os.path.join(self.cd, u"takes_curto.json"), {})
        d = os.path.join(self.od, u"Criativos", u"takes", u"_inventario")
        self.gravar(os.path.join(d, u"takes.json"),
                    {u"takes": [{u"path": u"a.mp4", u"duracao": 60.0, u"hdr": True},
                                {u"path": u"b.mp4", u"duracao": 1.5, u"hdr": False}]})
        self.gravar(os.path.join(self.cd, u"casamento.json"),
                    [{u"ate_palavra": 3, u"path": u"a.mp4", u"start": 0.0},
                     {u"ate_palavra": 6, u"path": u"a.mp4", u"start": 10.0}])
        self.assertFalse(CP.conferir_timeline(self.od, self.cd))
        self.assertFalse(os.path.exists(os.path.join(self.cd, u"timeline.json")),
                         u"reprovou e deixou a timeline no disco; o casamento nunca mais é lido")

    def test_o_render_apaga_o_trabalho_da_tentativa_anterior_e_guarda_o_cache(self):
        u"""Achado da revisão: quem apaga o _render é o p_validar, que não roda quando o render falha,
        e sem uma limpeza aqui cada falha deixava um giga para trás (1073 MiB medidos em 18/11/2026
        no criativo de 13 blocos).

        O que mudou em 18/11/2026: a pasta _cache/ dentro do _render NÃO é lixo, é o clipe por bloco
        que faz uma revisão recodificar um bloco em vez dos treze. Apagar o _render inteiro aqui e
        no p_validar era justamente o que fazia trocar um take de 6 s custar o render inteiro."""
        velho = os.path.join(self.cd, u"_render")
        cache = os.path.join(velho, u"_cache")
        os.makedirs(cache)
        with io.open(os.path.join(velho, u"clip_01.mp4"), "wb") as f:
            f.write(b"lixo da tentativa passada")
        with io.open(os.path.join(cache, u"clip-abcdef123456.mp4"), "wb") as f:
            f.write(b"clipe de bloco, que vale guardar")
        self.assertEqual(CP.p_renderizar(self.od, self.cd), 1)
        self.assertFalse(os.path.exists(os.path.join(velho, u"clip_01.mp4")),
                         u"o lixo da tentativa anterior ficou no disco")
        self.assertTrue(os.path.exists(os.path.join(cache, u"clip-abcdef123456.mp4")),
                        u"o cache de clipes foi embora junto com o lixo")


class TestOFluxoPedeOCasamento(unittest.TestCase):
    def passo(self):
        with io.open(os.path.join(RAIZ, u"fluxos", u"produzir-criativos.json"), encoding="utf-8") as f:
            f = json.load(f)
        return [p for p in f[u"passos"] if p[u"nome"] == u"timeline"][0]

    def test_a_saida_esperada_e_o_casamento(self):
        s = self.passo()[u"saida_esperada"]
        self.assertIn(u"{criativo}/casamento.json", s)
        self.assertNotIn(u"{criativo}/timeline.json", s)

    def test_o_prompt_explica_o_ate_palavra(self):
        t = self.passo()[u"prompt"].lower()
        self.assertIn(u"casamento.json", t)
        self.assertIn(u"ate_palavra", t)

    def test_o_prompt_nao_pede_mais_duracao_nem_hdr(self):
        u"""É a conta que saiu do agente: pedir de novo é pedir o erro de volta."""
        t = self.passo()[u"prompt"]
        self.assertNotIn(u'"duration"', t)
        self.assertNotIn(u'"hdr"', t)

    def test_a_timeline_md_continua_sendo_pedida(self):
        u"""É o registro do raciocínio do encaixe, e é o que o operador lê."""
        self.assertIn(u"timeline.md", self.passo()[u"prompt"])


if __name__ == "__main__":
    unittest.main()
