# -*- coding: utf-8 -*-
u"""Limite de uma rodada ANTIGA não pode virar limite da rodada atual.

O caso: em 21/10/2026 a conferência de 04-150-exerccios-visuais, 05-pack-profissional-de-autocad e
fim-6x1-mapa-varejo reprovou peças, tirou-as de saida/ e a regeração delas bateu no limite do Codex
("429 Too Many Requests" / "You've hit your usage limit", gravados em saida/_codex.log). Da volta em
diante, cada conferência achava a peça faltando, o pacote sem nada para conferir ("nada gerado para
conferir", o Codex nem abre) e, na cauda do _codex.log, o 429 antigo: "limite". A conta era marcada,
o passo trocava de conta e repetia, e nunca chegava à passada de geração do que falta. Foram 17 h
nisso, com as contas C e D a 100% e nenhuma peça nova.

Agora codex_cli.rodar lê do _codex.log só o que esta execução escreveu, e o _ultima_mensagem.txt só
se esta execução o regravou. Limite de verdade, escrito agora, continua sendo limite.
"""
import io
import os
import tempfile
import unittest
from contextlib import contextmanager

from unittest import mock

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

import agente
from motor import codex_cli

LIMITE_ANTIGO = (u'{"type":"turn.started"}\n{"type":"error","message":"exceeded retry limit, last status: 429 Too Many Requests"}\n'
                 u'{"type":"turn.failed","error":{"message":"You\'ve hit your usage limit."}}\n')


def pacote(nome, pecas=(u"D01.png", u"D02.png"), geradas=(u"D02.png",)):
    u"""Pacote com uma peça faltando e o log/última mensagem de uma rodada antiga que bateu no limite."""
    raiz = os.path.join(os.environ["OFERTAS_DIR"], u"CONSTRUCAO", nome, u"Depoimentos")
    for d in (u"prompts", u"saida"):
        os.makedirs(os.path.join(raiz, d))
    with io.open(os.path.join(raiz, u"PROMPT-CODEX.txt"), "w", encoding="utf-8") as f:
        f.write(u"pedido")
    for p in pecas:
        with io.open(os.path.join(raiz, u"prompts", p.replace(u".png", u".txt")), "w", encoding="utf-8") as f:
            f.write(u"SALVE COMO: saida/%s\n====\ndesenhe\n" % p)
    for p in geradas:
        with io.open(os.path.join(raiz, u"saida", p), "wb") as f:
            f.write(b"png")
    with io.open(os.path.join(raiz, u"saida", u"_codex.log"), "w", encoding="utf-8") as f:
        f.write(u"\n===== 2026-10-21 19:30:00  geracao so=['D01']\n" + LIMITE_ANTIGO)
    with io.open(os.path.join(raiz, u"saida", u"_ultima_mensagem.txt"), "w", encoding="utf-8") as f:
        f.write(u"Parei: You've hit your usage limit.")
    os.utime(os.path.join(raiz, u"saida", u"_ultima_mensagem.txt"), (1, 1))
    return raiz


class Codex(object):
    u"""Faz o papel do rodar_codex.py: a conferência sem peça para ver não abre o Codex; a geração cria o que falta.
    `limite_agora` escreve no log um limite desta rodada, sem gerar nada."""

    def __init__(self, limite_agora=False):
        self.chamadas, self.limite_agora = [], limite_agora

    def __call__(self, cmd, cwd=None, **k):
        conferir = "--conferir" in cmd
        self.chamadas.append("conferir" if conferir else "gerar")
        saida = os.path.join(cwd, u"saida")
        if self.limite_agora:
            with io.open(os.path.join(saida, u"_codex.log"), "a", encoding="utf-8") as f:
                f.write(u"\n===== agora\n" + LIMITE_ANTIGO)
        elif not conferir:
            for _, alvo in codex_cli._alvos(cwd):
                if not os.path.exists(alvo):
                    with io.open(alvo, "wb") as f:
                        f.write(b"png")
        return mock.Mock(returncode=0, stdout=b"nada gerado para conferir\n" if conferir else b"ok\n", stderr=b"")


@contextmanager
def _nada(*a, **k):
    yield


class Base(unittest.TestCase):
    def setUp(self):
        self.marcadas = []
        conta = {"id": "b", "nome": "Codex B", "dir": tempfile.mkdtemp()}
        for alvo, nome, valor in ((codex_cli.contas, "escolher", lambda tipo: conta),
                                  (codex_cli.contas, "Uso", _nada),
                                  (codex_cli.contas, "marcar_limite", lambda *a, **k: self.marcadas.append(a)),
                                  (codex_cli, "_pegar_vaga", lambda: None),
                                  (codex_cli, "_soltar_vaga", lambda v: None),
                                  (codex_cli, "limpar_imagens", lambda c: None),
                                  (codex_cli.semaforo, "Vaga", _nada)):
            p = mock.patch.object(alvo, nome, valor)
            p.start()
            self.addCleanup(p.stop)

    def codex(self, **k):
        c = Codex(**k)
        p = mock.patch.object(codex_cli.subprocess, "run", c)
        p.start()
        self.addCleanup(p.stop)
        return c


class TestRodar(Base):
    def test_limite_antigo_no_log_nao_e_limite(self):
        raiz = pacote(u"r1")
        self.codex()
        r = codex_cli.rodar(raiz, conferir=True)
        self.assertFalse(r["limite"])
        self.assertEqual(len(r["faltam"]), 1)
        self.assertEqual(self.marcadas, [])

    def test_ultima_mensagem_antiga_nao_vira_o_texto_da_rodada(self):
        raiz = pacote(u"r2")
        self.codex()
        r = codex_cli.rodar(raiz, conferir=True)
        self.assertNotIn(u"usage limit", r["texto"])
        self.assertIn(u"nada gerado para conferir", r["texto"])

    def test_limite_escrito_nesta_rodada_continua_sendo_limite(self):
        raiz = pacote(u"r3")
        self.codex(limite_agora=True)
        r = codex_cli.rodar(raiz, conferir=True)
        self.assertTrue(r["limite"])
        self.assertEqual(len(self.marcadas), 1)


class TestPassoConferencia(Base):
    def test_conferencia_com_peca_faltando_gera_e_confere_em_vez_de_repetir(self):
        raiz = pacote(u"p1")
        codex = self.codex()
        passo = {"nome": "conferir-imagens", "tipo": "codex", "pastas": ["Depoimentos"], "conferir": True}
        c = {"oferta_dir": os.path.dirname(raiz)}
        estado, nota = agente.passo_codex(passo, {}, {"id": "constr-p1"}, c)
        self.assertEqual(estado, "ok", nota)
        self.assertEqual(codex.chamadas, ["conferir", "gerar", "conferir"])
        self.assertEqual(codex_cli.faltando(raiz), [])
        self.assertEqual(self.marcadas, [])


if __name__ == "__main__":
    unittest.main()
