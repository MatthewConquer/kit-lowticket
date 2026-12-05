# -*- coding: utf-8 -*-
u"""Um dissolve escolhido no editor tem de chegar ao render.

Medido em 18/11/2026, e dois agentes apontaram a mesma lacuna de forma independente: o motor
aprendeu a cruzar imagem (13 tipos de xfade, com a duracao compensada no rabo do bloco anterior) e
o `timeline_calc.montar` ja emite a chave `transicoes`, mas o caminho do EDITOR nao emitia.

O `compilar` do documento escrevia so `transition_times`, que no desenho novo e a lista do DESFOQUE,
aplicado no passe final. Entao o operador escolhia dissolve na tela, salvava, e o render fazia corte
seco com um borrao por cima: nenhum erro, nenhum aviso, so o video saindo diferente do que foi
pedido.

A travessia tem uma conversao no meio que e onde isso quebra se alguem desatentar: no DOCUMENTO a
transicao e amarrada a um PAR DE IDS DE CLIPE (porque id sobrevive a reordenacao), e no timeline.json
ela e um par de INDICES DE SEGMENTO (porque e o que o render enumera).
"""
from __future__ import unicode_literals
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from construcao import edicao as E
from construcao import edicao_operar as EO


PALAVRAS = [{"word": "p%02d" % i, "start": i * 0.5, "end": i * 0.5 + 0.45} for i in range(12)]


def _tl(transicoes=None, pontos=None):
    d = {"transition_times": pontos or [],
         "fade_start": 5.5, "fade_duration": 0.4, "allow_repeats": False,
         "segments": [{"path": "a.mp4", "start": 0.0, "duration": 2.0, "hdr": False},
                      {"path": "b.mp4", "start": 0.0, "duration": 2.0, "hdr": False},
                      {"path": "c.mp4", "start": 0.0, "duration": 2.0, "hdr": False}]}
    if transicoes is not None:
        d["transicoes"] = transicoes
    return d


class Base(unittest.TestCase):
    def setUp(self):
        self.cd = tempfile.mkdtemp(prefix="trans-doc-")
        self.addCleanup(shutil.rmtree, self.cd, True)
        self._gravar("transcricao.json", {"palavras": PALAVRAS, "duration": 6.0})
        self._gravar("meta.json", {"nome": "x", "legenda": "redonda", "legenda_opts": {},
                                   "formato": {"tipo": "inteiro"}, "elementos": {}, "revisoes": []})
        self._gravar("casamento.json", {"trechos": [{"ate_palavra": 4}, {"ate_palavra": 8},
                                                    {"ate_palavra": 12}]})
        os.makedirs(os.path.join(self.cd, "..", "takes", "_inventario"), exist_ok=True)

    def _gravar(self, nome, obj):
        with io.open(os.path.join(self.cd, nome), "w", encoding="utf-8") as f:
            f.write(json.dumps(obj, ensure_ascii=False))

    def _doc(self, tl):
        self._gravar("timeline.json", tl)
        return E.derivar(self.cd)


class TestODissolveChegaAoRender(Base):
    def test_o_tipo_sobrevive_a_ida_e_volta(self):
        u"""O que o operador escolheu tem de voltar igual, senao a tela mente para ele."""
        doc = self._doc(_tl(transicoes=[{"entre": [0, 1], "tipo": "dissolve", "dur": 0.3}]))
        t = E.trilha(doc, "v1")["transicoes"]
        self.assertEqual([x["tipo"] for x in t], ["dissolve"])

    def test_a_transicao_que_cruza_imagem_sai_na_chave_transicoes(self):
        doc = self._doc(_tl(transicoes=[{"entre": [0, 1], "tipo": "dissolve", "dur": 0.3}]))
        tl = EO.compilar(self.cd, doc, gravar=False)
        self.assertEqual(tl.get("transicoes"),
                         [{"entre": [0, 1], "tipo": "dissolve", "dur": 0.3}])

    def test_a_que_cruza_imagem_nao_entra_no_transition_times(self):
        u"""transition_times e a lista do DESFOQUE, que e do passe final. Um dissolve que caisse
        la tambem ganharia um borrao por cima do cruzamento, no mesmo lugar."""
        doc = self._doc(_tl(transicoes=[{"entre": [0, 1], "tipo": "dissolve", "dur": 0.3}]))
        tl = EO.compilar(self.cd, doc, gravar=False)
        self.assertEqual(tl["transition_times"], [])

    def test_o_desfoque_continua_no_transition_times(self):
        doc = self._doc(_tl(pontos=[2.0]))
        tl = EO.compilar(self.cd, doc, gravar=False)
        self.assertEqual(tl["transition_times"], [2.0])

    def test_os_dois_tipos_convivem_no_mesmo_criativo(self):
        u"""E o caso que mais importa: o xfade logo depois de um corte seco foi o que quebrou o
        render em 18/11, com base de tempo incompativel e mp4 vazio."""
        doc = self._doc(_tl(transicoes=[{"entre": [1, 2], "tipo": "wipeleft", "dur": 0.25}],
                            pontos=[2.0]))
        tl = EO.compilar(self.cd, doc, gravar=False)
        self.assertEqual(tl["transition_times"], [2.0])
        self.assertEqual([x["tipo"] for x in tl.get("transicoes") or []], ["wipeleft"])

    def test_criativo_sem_transicao_nenhuma_nao_ganha_a_chave(self):
        u"""O timeline.json de quem nunca marcou nada continua chave por chave o de antes, que e o
        que faz a ida e volta dos 113 criativos existentes continuar sem perda."""
        doc = self._doc(_tl())
        self.assertNotIn("transicoes", EO.compilar(self.cd, doc, gravar=False))

    def test_a_transicao_acompanha_o_par_de_clipes_na_reordenacao(self):
        u"""O par e de IDS no documento justamente para isto: trocar a ordem dos blocos nao pode
        deixar a transicao apontando para outra junta."""
        doc = self._doc(_tl(transicoes=[{"entre": [1, 2], "tipo": "dissolve", "dur": 0.3}]))
        t = E.trilha(doc, "v1")["transicoes"][0]
        self.assertEqual(t["entre"], ["c02", "c03"])


if __name__ == "__main__":
    unittest.main()
