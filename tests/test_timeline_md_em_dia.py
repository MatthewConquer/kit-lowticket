# -*- coding: utf-8 -*-
u"""O timeline.md acompanha o timeline.json: depois de uma troca de take, ele nao mente.

O timeline.md e escrito UMA vez, pelo agente do passo `timeline`, e e o documento que o humano le
para saber qual take esta em qual trecho. Ninguem o escrevia de novo. Medido em 18/11/2026, na
primeira vez que a troca de take rodou ao vivo (dois tickets, trechos 1 e 13 do criativo
90-fase0-trocar-take): o timeline.json e o video passaram a usar 7675034676213452033.mp4 e
7337430196011715845.mp4, e o timeline.md continuou dizendo IMG_3932.MOV e IMG_3940.MOV. Pior: o
mesmo arquivo dizia, em "Takes descartados", que aqueles dois takes tinham sido recusados pelo
agente (legenda queimada em portugues), ou seja, afirmava o contrario do que o video mostra.

Estes testes montam a pasta do criativo em tempfile.mkdtemp(): nenhum toca /home/agentes/ofertas.
"""
import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import criativo_passo as P

DO_AGENTE = (u"# Timeline: 01-um\n\n"
             u"Takes descartados: `x.mp4` (legenda queimada em portugues).\n\n"
             u"| # | Tramo | Texto narrado | Take (start → fin) | Por qué |\n"
             u"|---|-------|---------------|--------------------|---------|\n"
             u"| 1 | 0,00–4,00 | \"Mira este caso\" | a.mp4 (0,20 → 4,20) | Ficha D-004 con CAUSAS MAS PROBABLES |\n"
             u"| 2 | 4,00–8,00 | \"el refrigerador no enfria\" | b.mp4 (1,00 → 5,00) | Ficha D-037 motor y arranque |\n"
             u"| 3 | 8,00–12,00 | \"y el motor\" | c.mp4 (0,50 → 4,50) | Compresor real senalado con la varilla |\n")

TIMELINE = {u"segments": [
    {u"path": u"a.mp4", u"start": 0.2, u"duration": 4.0, u"hdr": False},
    {u"path": u"b.mp4", u"start": 1.0, u"duration": 4.0, u"hdr": False},
    {u"path": u"c.mp4", u"start": 0.5, u"duration": 4.0, u"hdr": False}]}

PALAVRAS = [(u"Mira", 0.2), (u"este", 1.0), (u"caso", 2.0), (u"el", 4.1), (u"refrigerador", 5.0),
            (u"no", 6.0), (u"enfria", 7.0), (u"y", 8.1), (u"el", 9.0), (u"motor", 10.0)]

TROCA = {u"k": 1, u"tipo": u"take", u"trecho": 2, u"de": u"b.mp4", u"para": u"x.mp4",
         u"quando": u"2026-11-18 14:57", u"ticket": u"criat-teste-01-r1"}


def escrever(p, txt):
    with io.open(p, "w", encoding="utf-8") as f:
        f.write(txt)


def ler(p):
    with io.open(p, encoding="utf-8") as f:
        return f.read()


class Base(unittest.TestCase):
    def setUp(self):
        self.od = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.od, ignore_errors=True)
        self.cd = os.path.join(self.od, u"Criativos", u"01-um")
        os.makedirs(self.cd)
        self.json(u"timeline.json", TIMELINE)
        self.json(u"transcricao.json", {u"duration": 12.0, u"segments": [
            {u"words": [{u"word": w, u"start": ini, u"end": ini + 0.3} for w, ini in PALAVRAS]}]})
        self.json(u"meta.json", {u"nome": u"Um"})
        escrever(self.md_path, DO_AGENTE)

    @property
    def md_path(self):
        return os.path.join(self.cd, u"timeline.md")

    def json(self, nome, dados):
        escrever(os.path.join(self.cd, nome), json.dumps(dados, ensure_ascii=False))

    def md(self):
        return ler(self.md_path)

    def sincronizar(self):
        return P.sincronizar_timeline_md(self.cd)

    def trocar_take(self, trecho=2, para=u"x.mp4", inicio=3.0, revisao=TROCA):
        u"""O que o painel faz: regrava o timeline.json com o take novo e anota a revisao no meta."""
        tl = json.loads(json.dumps(TIMELINE))
        tl[u"segments"][trecho - 1].update({u"path": para, u"start": inicio})
        self.json(u"timeline.json", tl)
        escrever(os.path.join(self.cd, u"meta.json"), json.dumps({u"nome": u"Um", u"revisoes": [revisao]}))

    def linha(self, n):
        u"""As colunas da linha do trecho n da tabela, ou None."""
        for l in self.md().split(u"\n"):
            cols = [c.strip() for c in l.strip().strip(u"|").split(u"|")]
            if len(cols) >= 5 and cols[0] == str(n):
                return cols
        return None


class TestPrimeiraProducao(Base):
    def test_o_texto_do_agente_continua_como_estava(self):
        u"""Na producao o timeline.json sai do casamento do agente: nao ha o que corrigir, e as razoes
        de escolha dele sao o valor do documento."""
        self.sincronizar()
        self.assertTrue(self.md().startswith(DO_AGENTE), self.md())

    def test_a_primeira_vez_so_carimba(self):
        self.assertEqual(self.sincronizar(), u"carimbada")
        self.assertFalse(os.path.exists(os.path.join(self.cd, u"timeline-agente.md")))

    def test_sem_mudanca_nao_reescreve_nada(self):
        self.sincronizar()
        antes = self.md()
        self.assertEqual(self.sincronizar(), u"em dia")
        self.assertEqual(self.md(), antes)

    def test_sem_timeline_md_nao_cria_um(self):
        u"""Quem nao tem o documento nao ganha um: o que nao existe nao mente."""
        os.remove(self.md_path)
        self.assertEqual(self.sincronizar(), u"sem timeline.md")
        self.assertFalse(os.path.exists(self.md_path))

    def test_sem_timeline_json_nao_mexe_no_md(self):
        os.remove(os.path.join(self.cd, u"timeline.json"))
        self.assertEqual(self.sincronizar(), u"sem timeline.md")
        self.assertEqual(self.md(), DO_AGENTE)


class TestDepoisDaTrocaDeTake(Base):
    def setUp(self):
        Base.setUp(self)
        self.sincronizar()           # a producao
        self.trocar_take()           # a revisao
        self.resultado = self.sincronizar()

    def test_o_timeline_md_e_regerado(self):
        self.assertEqual(self.resultado, u"regerada")

    def test_o_trecho_trocado_mostra_o_take_novo_e_nao_o_antigo(self):
        cols = self.linha(2)
        self.assertTrue(cols, self.md())
        self.assertTrue(cols[3].startswith(u"x.mp4"), cols)
        self.assertNotIn(u"b.mp4", cols[3])

    def test_a_janela_dentro_do_take_e_a_do_timeline_json(self):
        self.assertIn(u"3,00 → 7,00", self.linha(2)[3])

    def test_a_troca_diz_quem_era_e_quando(self):
        nota = self.linha(2)[4]
        self.assertIn(u"b.mp4", nota)
        self.assertIn(u"revisão 1", nota)
        self.assertIn(u"2026-11-18 14:57", nota)

    def test_os_trechos_que_nao_mudaram_continuam_iguais(self):
        self.assertTrue(self.linha(1)[3].startswith(u"a.mp4"))
        self.assertTrue(self.linha(3)[3].startswith(u"c.mp4"))
        self.assertEqual(self.linha(1)[4], u"")

    def test_a_razao_velha_do_agente_nao_fica_no_documento_atual(self):
        u"""Era a mentira: a razao de escolher o take b, escrita ao lado do take x."""
        self.assertNotIn(u"D-037", self.md())

    def test_a_afirmacao_de_descartado_que_contradiz_o_video_sai(self):
        self.assertNotIn(u"descartados", self.md())

    def test_o_texto_do_agente_nao_se_perde_fica_guardado(self):
        guardado = ler(os.path.join(self.cd, u"timeline-agente.md"))
        self.assertTrue(guardado.startswith(DO_AGENTE), guardado)
        self.assertIn(u"D-037", guardado)

    def test_o_documento_novo_diz_onde_esta_o_do_agente_e_que_ele_envelheceu(self):
        self.assertIn(u"timeline-agente.md", self.md())

    def test_o_texto_falado_de_cada_trecho_vem_da_transcricao(self):
        self.assertEqual(self.linha(1)[2], u'"Mira este caso"')
        self.assertEqual(self.linha(2)[2], u'"el refrigerador no enfria"')
        self.assertEqual(self.linha(3)[2], u'"y el motor"')

    def test_os_tempos_do_tramo_acumulam_as_duracoes(self):
        self.assertEqual([self.linha(n)[1] for n in (1, 2, 3)], [u"0,00–4,00", u"4,00–8,00", u"8,00–12,00"])

    def test_depois_disso_o_documento_esta_em_dia(self):
        self.assertEqual(self.sincronizar(), u"em dia")

    def test_uma_segunda_troca_regera_de_novo_e_nao_apaga_o_texto_do_agente(self):
        tl = json.loads(ler(os.path.join(self.cd, u"timeline.json")))
        tl[u"segments"][2].update({u"path": u"y.mp4", u"start": 1.5})
        self.json(u"timeline.json", tl)
        escrever(os.path.join(self.cd, u"meta.json"), json.dumps({u"nome": u"Um", u"revisoes": [
            TROCA, {u"k": 2, u"tipo": u"take", u"trecho": 3, u"de": u"c.mp4", u"para": u"y.mp4", u"quando": u"2026-11-18 15:03"}]}))
        self.assertEqual(self.sincronizar(), u"regerada")
        self.assertTrue(self.linha(3)[3].startswith(u"y.mp4"))
        self.assertIn(u"revisão 2", self.linha(3)[4])
        self.assertTrue(self.linha(2)[3].startswith(u"x.mp4"))
        self.assertTrue(ler(os.path.join(self.cd, u"timeline-agente.md")).startswith(DO_AGENTE),
                        u"a segunda regeracao guardou o documento GERADO por cima do do agente")

    def test_barra_vertical_na_fala_nao_quebra_a_tabela(self):
        u"""A coluna do texto e entre barras: uma barra dentro dele viraria uma coluna a mais."""
        tr = json.loads(ler(os.path.join(self.cd, u"transcricao.json")))
        tr[u"segments"][0][u"words"][1][u"word"] = u"es|te"
        self.json(u"transcricao.json", tr)
        tl = json.loads(ler(os.path.join(self.cd, u"timeline.json")))
        tl[u"segments"][2][u"start"] = 0.9          # uma troca de janela basta para regerar
        self.json(u"timeline.json", tl)
        self.assertEqual(self.sincronizar(), u"regerada")
        self.assertEqual(self.linha(1)[2], u'"Mira es/te caso"')


class TestCriativoAntigoSemCarimbo(Base):
    u"""O que ja esta no disco: o timeline.md de antes do conserto nao tem carimbo, e o criativo ja foi revisado."""
    def test_revisado_por_troca_de_take_e_regerado(self):
        self.trocar_take()
        self.assertEqual(self.sincronizar(), u"regerada")
        self.assertTrue(self.linha(2)[3].startswith(u"x.mp4"))
        self.assertTrue(ler(os.path.join(self.cd, u"timeline-agente.md")).startswith(DO_AGENTE))

    def test_revisado_so_na_legenda_o_texto_do_agente_continua_valendo(self):
        escrever(os.path.join(self.cd, u"meta.json"), json.dumps({u"nome": u"Um", u"revisoes": [
            {u"k": 1, u"tipo": u"legenda", u"legenda": u"palavra por palavra", u"quando": u"2026-11-18 14:57"}]}))
        self.assertEqual(self.sincronizar(), u"carimbada")
        self.assertTrue(self.md().startswith(DO_AGENTE))

    def test_revisao_de_formato_antigo_sem_tipo_regera_na_duvida(self):
        u"""O formato do refazer (motivo, sem tipo): na duvida, o que e regerado a partir do json nao mente."""
        escrever(os.path.join(self.cd, u"meta.json"), json.dumps({u"nome": u"Um", u"revisoes": [
            {u"k": 1, u"ticket": u"criat-x-01-r1", u"quando": u"2026-10-08 14:22", u"motivo": u"a timeline ligava frases a takes errados"}]}))
        self.assertEqual(self.sincronizar(), u"regerada")


class TestORenderDaRevisaoSincroniza(Base):
    u"""O fio: e o p_renderizar, o passo que roda em TODA revisao, quem chama a sincronizacao."""
    def setUp(self):
        Base.setUp(self)
        td = os.path.join(self.od, u"Criativos", u"takes")
        os.makedirs(os.path.join(td, u"_inventario"))
        takes = []
        for nome in (u"a.mp4", u"b.mp4", u"c.mp4", u"x.mp4"):
            escrever(os.path.join(td, nome), u"video")
            takes.append({u"path": nome, u"duracao": 30.0, u"hdr": False, u"quadros": []})
        escrever(os.path.join(td, u"_inventario", u"takes.json"), json.dumps({u"takes": takes}))
        self.rodou = []
        self._sh = P.sh
        P.sh = lambda *cmd, **kw: (self.rodou.append(cmd), 0)[1]
        self.addCleanup(self._soltar)

    def _soltar(self):
        P.sh = self._sh

    def renderizar(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return P.p_renderizar(self.od, self.cd)

    def test_o_render_da_revisao_deixa_o_timeline_md_em_dia(self):
        self.assertEqual(self.renderizar(), 0)          # a producao: carimba
        self.trocar_take()
        self.assertEqual(self.renderizar(), 0)          # a revisao
        self.assertTrue(self.linha(2)[3].startswith(u"x.mp4"), self.md())
        self.assertTrue(self.rodou, u"o render nem chegou a ser chamado")

    def test_a_falha_ao_sincronizar_nao_derruba_o_render(self):
        u"""Sao 250 s de ffmpeg: um documento que nao se regera nao pode reprovar o ticket."""
        original = P.sincronizar_timeline_md
        P.sincronizar_timeline_md = lambda cd: 1 / 0
        self.addCleanup(setattr, P, u"sincronizar_timeline_md", original)
        self.assertEqual(self.renderizar(), 0)
        self.assertTrue(self.rodou)


if __name__ == "__main__":
    unittest.main()
