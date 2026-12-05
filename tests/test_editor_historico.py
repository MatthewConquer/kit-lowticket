# -*- coding: utf-8 -*-
u"""O desfazer parcial na tela: a lista do historico, o que esta bloqueado e por que, e o desfazer.

O motor ganhou o desfazer de UMA operacao em 18/11/2026 (construcao/edicao_historico.py) e ele nao
existia na pratica, por um fio solto desta ponta: o `painel/editor_salvar.py` chamava `E.salvar` SEM
`operacoes`, entao toda versao saia sem `registro` e nao havia de onde desfazer. Com o fio ligado
(tests/test_editor_imagem.py), o que falta e a tela: uma lista com um botao por operacao, que diz o
que esta bloqueado e por que, em vez de deixar o operador descobrir clicando.

A lista nao e cosmetica. Desfazer uma operacao e reaplicar todas as outras sem ela, e algumas nao
podem: um `reordenar` depois de outro fala de um indice na ordem que o primeiro deixou, e uma
operacao de material depois de uma troca de take foi escolhida olhando o material novo. O motor
RECUSA esses casos com a frase que diz quem depende de quem; a tela mostra a frase no proprio botao.

Nenhum teste daqui toca /home/agentes/ofertas.
"""
from __future__ import unicode_literals
import json
import os
import unittest

from construcao import criativos as C
from construcao import edicao as E
from painel import editor_salvar as ES
from painel import servidor
from painel import tela_editor
from tests.test_editor_salvar import Base


class BaseHist(Base):
    def salvar_ops(self, doc, ops):
        u"""Salva como o navegador salva: a foto inteira mais a lista de operacoes."""
        erro, f = self.salvar(doc, ops=json.dumps(ops))
        self.assertIsNone(erro, erro)
        return f

    def historia(self):
        u"""Duas versoes, tres operacoes: um deslize, um enquadramento e uma velocidade."""
        ops1 = [{u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5},
                {u"op": u"enquadrar", u"clipe": u"c02", u"modo": u"encher",
                 u"foco": [0.5, 0.3], u"ampliacao": 1.0}]
        doc = self.doc()
        for op in ops1:
            doc = E.aplicar(doc, op)
        self.salvar_ops(doc, ops1)
        op2 = {u"op": u"definir_velocidade", u"clipe": u"c03", u"velocidade": 0.5}
        atual = C._json(os.path.join(self.cd, u"edicao.json"))
        self.salvar_ops(E.aplicar(atual, op2), [op2])

    def acao(self, ac, **kw):
        f = {u"id": [self.id], u"acao": [ac], u"pasta": [u"01-um"], u"_json": [u"1"]}
        f.update({k: [v] for k, v in kw.items()})
        return servidor.acao(f), f


class TestAListaDoHistorico(BaseHist):
    def test_a_lista_traz_uma_linha_por_operacao_com_a_descricao(self):
        self.historia()
        h = E.historico(self.cd)
        self.assertTrue(h[u"ha_registro"])
        self.assertTrue(h[u"consistente"], h.get(u"porque"))
        self.assertEqual([o[u"id"] for o in h[u"operacoes"]], [u"1.1", u"1.2", u"2.1"])
        self.assertIn(u"deslizar", h[u"operacoes"][0][u"descricao"])
        self.assertIn(u"c02", h[u"operacoes"][1][u"descricao"])
        self.assertTrue(all(o[u"ativa"] for o in h[u"operacoes"]))
        self.assertTrue(all(o[u"bloqueada"] is None for o in h[u"operacoes"]))

    def test_a_tela_mostra_o_historico_e_o_botao_por_operacao(self):
        self.historia()
        html = tela_editor.tela(pasta=self.cd, ticket=self.id, criativo=u"Criativos/01-um")
        self.assertIn(u"</html>", html)
        self.assertIn(u"edHistorico", html)
        self.assertIn(u'"historico"', html)
        self.assertIn(u"1.1", html)

    def test_criativo_sem_registro_nenhum_diz_por_que_nao_ha_desfazer_parcial(self):
        html = tela_editor.tela(pasta=self.cd, ticket=self.id, criativo=u"Criativos/01-um")
        self.assertIn(u"</html>", html)
        h = E.historico(self.cd)
        self.assertFalse(h[u"ha_registro"])
        self.assertTrue(h[u"porque"])
        self.assertIn(h[u"porque"], html)

    def test_a_lista_diz_o_que_esta_bloqueado_e_por_que(self):
        u"""Um `reordenar` depois de outro: o segundo fala de um indice na ordem que o primeiro
        deixou, e desfazer o primeiro e recusado com a frase que diz qual desfazer antes."""
        ops = [{u"op": u"reordenar", u"de": 0, u"para": 2}, {u"op": u"reordenar", u"de": 1, u"para": 0}]
        doc = self.doc()
        for op in ops:
            doc = E.aplicar(doc, op)
        self.salvar_ops(doc, ops)
        h = E.historico(self.cd)
        self.assertEqual([o[u"id"] for o in h[u"operacoes"]], [u"1.1", u"1.2"])
        self.assertTrue(h[u"operacoes"][0][u"bloqueada"], u"o primeiro reordenar deveria estar bloqueado")
        self.assertIn(u"1.2", h[u"operacoes"][0][u"bloqueada"])
        self.assertIsNone(h[u"operacoes"][1][u"bloqueada"])
        # e a frase chega ao navegador junto da lista
        html = tela_editor.tela(pasta=self.cd, ticket=self.id, criativo=u"Criativos/01-um")
        self.assertIn(u'"bloqueada"', html)


class TestDesfazerPelaTela(BaseHist):
    def test_desfazer_uma_operacao_gera_versao_nova_e_nao_apaga_a_antiga(self):
        self.historia()
        antes = [a for a in self.arquivos() if a.startswith(u"edicao-v")]
        erro, f = self.acao(u"edicao_desfazer", op=u"1.1")
        self.assertIsNone(erro, erro)
        depois = [a for a in self.arquivos() if a.startswith(u"edicao-v")]
        self.assertEqual(depois, sorted(antes + [u"edicao-v3.json"]))
        # a versao nova e a antiga sem AQUELA operacao, com as outras duas de pe
        d = C._json(os.path.join(self.cd, u"edicao-v3.json"))
        cs = E.trilha(d, u"v1")[u"clipes"]
        self.assertEqual(cs[0][u"fonte_de"], 1.0)                 # o deslize foi desfeito
        self.assertEqual(cs[1][u"enquadramento"][u"modo"], u"encher")
        self.assertEqual(cs[2][u"velocidade"], 0.5)
        self.assertEqual(d[u"registro"][u"desfez"], u"1.1")

    def test_desfazer_reescreve_o_timeline_e_enfileira_o_render(self):
        self.historia()
        self.assertIsNone(self.acao(u"edicao_desfazer", op=u"1.1")[0])
        self.assertEqual(self.timeline()[u"segments"][0][u"start"], 1.0)
        self.assertEqual(len(self.tickets_novos()), 3)            # dois salvar e um desfazer

    def test_desfazer_o_que_esta_bloqueado_recusa_com_a_frase_do_motor_e_nao_grava(self):
        ops = [{u"op": u"reordenar", u"de": 0, u"para": 2}, {u"op": u"reordenar", u"de": 1, u"para": 0}]
        doc = self.doc()
        for op in ops:
            doc = E.aplicar(doc, op)
        self.salvar_ops(doc, ops)
        antes = [a for a in self.arquivos() if a.startswith(u"edicao-v")]
        erro, _ = self.acao(u"edicao_desfazer", op=u"1.1")
        self.assertTrue(erro)
        self.assertIn(u"1.2", erro)
        self.assertEqual([a for a in self.arquivos() if a.startswith(u"edicao-v")], antes)

    def test_desfazer_uma_operacao_que_nao_existe_e_recusado(self):
        self.historia()
        erro, _ = self.acao(u"edicao_desfazer", op=u"9.9")
        self.assertTrue(erro)

    def test_refazer_volta_com_a_operacao(self):
        self.historia()
        self.assertIsNone(self.acao(u"edicao_desfazer", op=u"1.1")[0])
        self.assertIsNone(self.acao(u"edicao_refazer", op=u"1.1")[0])
        d = C._json(os.path.join(self.cd, u"edicao.json"))
        self.assertEqual(E.trilha(d, u"v1")[u"clipes"][0][u"fonte_de"], 4.5)
        h = E.historico(self.cd)
        self.assertTrue(h[u"operacoes"][0][u"ativa"])

    def test_o_desfazer_guarda_o_final_anterior_como_o_salvar(self):
        self.historia()
        self.assertIsNone(self.acao(u"edicao_desfazer", op=u"1.1")[0])
        arqs = self.arquivos()
        self.assertIn(u"final-v1.mp4", arqs)
        self.assertNotIn(u"final.mp4", arqs)


if __name__ == "__main__":
    unittest.main()
