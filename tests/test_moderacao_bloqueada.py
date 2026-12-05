# -*- coding: utf-8 -*-
u"""Peça barrada pela moderação de imagem não se resolve repetindo o mesmo prompt.

O caso: em 28/10/2026 o trad-en-02-30-cortes-de-salmo-para-preparar-sashimi falhou três vezes no imagens-amostra
com "faltam 1 peças: Entregavel/prompts/007-keeping-the-right-edge.txt". O _falhas.txt tinha onze
"HTTP 400 moderation_blocked; safety_violations=[violence]" seguidos: a cena da faca na chaira e na pedra, com a mão
apoiada na lâmina. Cada volta era meia hora de Codex para o mesmo bloqueio.

Agora o passo codex reconhece o bloqueio, o Claude reescreve a cena desses prompts (na fonte, se houver build) e
UMA passada gera de novo. Se ainda faltar, o passo para sem repetir.
"""
import io
import os
import tempfile
import unittest

from unittest import mock

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

import agente
from motor import codex_cli

BLOQUEIO = (u"007-faca.png: image generation failed: HTTP 400 moderation_blocked; safety_violations=[violence]; "
            u"request ID fb1616e1.\n")


def pacote(nome, bloqueio=True):
    u"""Entregavel/ com duas peças: a 006 gerada e a 007 faltando, barrada pela moderação se `bloqueio`."""
    oferta = os.path.join(os.environ["OFERTAS_DIR"], u"CONSTRUCAO", nome)
    raiz = os.path.join(oferta, u"Entregavel")
    for d in (u"prompts", u"saida"):
        os.makedirs(os.path.join(raiz, d))
    io.open(os.path.join(raiz, u"PROMPT-CODEX.txt"), "w", encoding="utf-8").write(u"pedido")
    for p in (u"006-chaira", u"007-faca"):
        io.open(os.path.join(raiz, u"prompts", p + u".txt"), "w", encoding="utf-8").write(u"SALVE COMO: saida/%s.png\n====\ncena\n" % p)
    io.open(os.path.join(raiz, u"saida", u"006-chaira.png"), "wb").write(b"png")
    if bloqueio:
        io.open(os.path.join(raiz, u"saida", u"_falhas.txt"), "w", encoding="utf-8").write(BLOQUEIO * 3)
    return oferta, raiz


class Codex(object):
    u"""Faz o papel do rodar_varios: gera o que falta só se o prompt já foi reescrito (`reescrito` lido do disco)."""

    def __init__(self):
        self.chamadas = []

    def __call__(self, pastas, so=None, conferir=False, **k):
        self.chamadas.append("conferir" if conferir else "gerar")
        for p in pastas:
            for rel, alvo in codex_cli._alvos(p, so):
                if os.path.exists(alvo) or conferir: continue
                if u"reescrito" in io.open(os.path.join(p, rel), encoding="utf-8").read():
                    io.open(alvo, "wb").write(b"png")
        return {"ok": True, "limite": False, "texto": u"ok", "minutos": 1,
                "faltam": sorted(os.path.basename(p) + "/" + f for p in pastas for f in codex_cli.faltando(p, so))}


class Base(unittest.TestCase):
    def setUp(self):
        self.codex = Codex()
        self.prompts_claude = []
        p = mock.patch.object(agente.codex_cli, "rodar_varios", self.codex)
        p.start(); self.addCleanup(p.stop)

    def claude(self, reescreve=True):
        def rodar(prompt, cwd, **k):
            self.prompts_claude.append(prompt)
            if reescreve:
                alvo = os.path.join(cwd, u"Entregavel", u"prompts", u"007-faca.txt")
                io.open(alvo, "a", encoding="utf-8").write(u"reescrito\n")
            return {"ok": True, "limite": False, "texto": u"feito"}
        p = mock.patch.object(agente.claude_cli, "rodar", rodar)
        p.start(); self.addCleanup(p.stop)

    def passo(self, oferta, conferir=False):
        passo = {"nome": "imagens-amostra", "tipo": "codex", "pasta": "Entregavel", "conferir": conferir}
        return agente.passo_codex(passo, {}, {"id": "trad-en-" + os.path.basename(oferta)}, {"oferta_dir": oferta})


class TestBloqueadas(unittest.TestCase):
    def test_so_a_peca_que_falta_e_aparece_barrada(self):
        _, raiz = pacote(u"b1")
        self.assertEqual(codex_cli.bloqueadas(raiz), [os.path.join(u"prompts", u"007-faca.txt")])

    def test_sem_falhas_txt_nada_barrado(self):
        _, raiz = pacote(u"b2", bloqueio=False)
        self.assertEqual(codex_cli.bloqueadas(raiz), [])


class TestForaDoPacote(unittest.TestCase):
    u"""O operador mandou seguir sem a peça: o prompt foi para _fora-moderacao/ e o build o regerou em prompts/."""

    def setUp(self):
        _, self.raiz = pacote(self.id().rsplit(".", 1)[-1])
        os.makedirs(os.path.join(self.raiz, codex_cli.FORA))
        io.open(os.path.join(self.raiz, codex_cli.FORA, u"007-faca.txt"), "w", encoding="utf-8").write(u"guardado")

    def test_nao_conta_como_peca_a_gerar(self):
        self.assertEqual(codex_cli.faltando(self.raiz), [])
        self.assertEqual(codex_cli.bloqueadas(self.raiz), [])

    def test_o_chat_leva_a_lista_e_nao_o_pacote_inteiro(self):
        io.open(os.path.join(self.raiz, u"prompts", u"008-pedra.txt"), "w", encoding="utf-8").write(u"SALVE COMO: saida/008-pedra.png\n====\ncena\n")
        self.assertEqual(codex_cli.lotes(self.raiz), [[u"008-pedra"]])


class TestPassoCodex(Base):
    def test_reescreve_o_prompt_barrado_e_gera_de_novo(self):
        oferta, raiz = pacote(u"p1")
        self.claude()
        estado, nota = self.passo(oferta)
        self.assertEqual(estado, "ok", nota)
        self.assertEqual(len(self.prompts_claude), 1)
        self.assertIn(u"Entregavel/prompts/007-faca.txt", self.prompts_claude[0])
        self.assertEqual(codex_cli.faltando(raiz), [])

    def test_ainda_barrada_depois_de_reescrever_para_sem_repetir(self):
        oferta, _ = pacote(u"p2")
        self.claude(reescreve=False)
        estado, nota = self.passo(oferta)
        self.assertEqual(estado, "sem_repetir")
        self.assertIn(u"moderação", nota)
        self.assertEqual(len(self.prompts_claude), 1)

    def test_falta_sem_bloqueio_continua_falhou_sem_chamar_o_claude(self):
        oferta, _ = pacote(u"p3", bloqueio=False)
        self.claude()
        estado, _ = self.passo(oferta)
        self.assertEqual(estado, "falhou")
        self.assertEqual(self.prompts_claude, [])

    def test_na_conferencia_reescreve_gera_e_confere(self):
        oferta, raiz = pacote(u"p4")
        self.claude()
        estado, nota = self.passo(oferta, conferir=True)
        self.assertEqual(estado, "ok", nota)
        self.assertEqual(self.codex.chamadas, ["conferir", "gerar", "gerar", "conferir"])
        self.assertEqual(codex_cli.faltando(raiz), [])


if __name__ == "__main__":
    unittest.main()
