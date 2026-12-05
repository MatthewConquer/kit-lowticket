# -*- coding: utf-8 -*-
u"""Todo módulo do repo importa. É o teste mais barato que existe e faltava.

O caso que pediu isto: em 07/10/2026 o passo `criativos` saiu do fluxo de construção e eu apaguei o
`construcao/criativos_concorrente.py` junto, por achar que ele só servia àquele passo. Servia a mais:
`manutencao/banco_criativos.py` o importa no topo, porque é dele que vêm baixar, transcrever e
caminho_video, as funções com que o banco de criativos ingere vídeo da biblioteca da Meta. O motor do
banco parou de importar.

A suíte inteira passou mesmo assim, 1314 testes verdes, porque o `buscar_modelo.py` embrulha o import
do `banco_criativos` num try/except ImportError, escrito para o caso de ele ser chamado como script
solto. O except engoliu a quebra de verdade. Guarda que tolera um caso tolera todos: quem escreve o
except escolhe o que vai deixar de saber.

Importar todo módulo é um teste de meio segundo que teria dito a verdade na hora. Ele não substitui
teste nenhum: só garante que o grafo de imports fecha.
"""
import importlib
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PACOTES = (u"construcao", u"manutencao", u"motor", u"painel", u"garimpo")

# Módulo que só roda com algo que a máquina de teste não tem (biblioteca pesada, binário externo).
# Lista curta e explicada: entrada nova aqui é uma dívida, não uma solução.
PULAR = frozenset((
))


def modulos():
    for pacote in PACOTES:
        d = os.path.join(RAIZ, pacote)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if not f.endswith(u".py") or f.startswith(u"_"):
                continue
            nome = u"%s.%s" % (pacote, f[:-3])
            if nome not in PULAR:
                yield nome


class TestImports(unittest.TestCase):
    def test_todo_modulo_importa(self):
        quebrados = []
        for nome in modulos():
            try:
                importlib.import_module(nome)
            except Exception as erro:
                quebrados.append(u"%s: %s: %s" % (nome, type(erro).__name__, erro))
        self.assertEqual(quebrados, [], u"\n".join(quebrados))

    def test_o_motor_do_banco_de_criativos_importa(self):
        u"""O que quebrou de verdade, dito pelo nome: sem ele não há busca de modelo nem ingestão."""
        B = importlib.import_module(u"manutencao.banco_criativos")
        self.assertTrue(hasattr(B, u"banco"))
        M = importlib.import_module(u"manutencao.buscar_modelo")
        self.assertIsNotNone(M.banco_criativos,
                             u"buscar_modelo está com banco_criativos None: o try/except escondeu um ImportError")

    def test_a_lista_de_pulados_esta_vazia_ou_explicada(self):
        u"""Pular módulo é dívida: cada entrada precisa de uma razão escrita ao lado dela no código."""
        self.assertEqual(len(PULAR), 0, u"há módulos pulados: %s" % u", ".join(sorted(PULAR)))


if __name__ == "__main__":
    unittest.main()
