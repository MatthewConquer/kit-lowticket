# -*- coding: utf-8 -*-
u"""A suíte nunca pode mandar mensagem no Telegram do dono.

O `motor/config.py` lê o `~/agentes.env` no import, então o ambiente do shell não protege nada: o
token da produção entra em qualquer processo que importe o config, inclusive o da suíte. Em
10/11/2026 uma rodada da suíte despejou no celular do dono as mensagens de "Oferta X" e de
"constr-x" dos testes do painel, e elas empurraram para cima a pergunta de verdade que um ticket
esperava responder.

Quem mantém a suíte muda é o `tests/__init__.py`, que zera as duas variáveis antes de qualquer
import de `motor.config`. Isto vale para `python3 -m unittest` em todas as formas (discover, módulo,
classe, método), porque o pacote `tests` é importado antes dos módulos de teste.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from motor import config, telegram


class SemTelegramNaSuite(unittest.TestCase):
    def test_a_suite_nao_carrega_credencial_do_telegram(self):
        self.assertEqual(config.TELEGRAM_TOKEN, u"")
        self.assertEqual(config.TELEGRAM_CHAT, u"")

    def test_avisar_nao_chega_a_bater_na_api(self):
        u"""Sem chat configurado, o avisar imprime e para. O _chamar aqui é espião, não a rede."""
        chamadas = []
        antes = telegram._chamar
        telegram._chamar = lambda *a, **k: chamadas.append((a, k))
        try:
            telegram.avisar(u"mensagem de teste que não pode chegar no celular do dono")
        finally:
            telegram._chamar = antes
        self.assertEqual(chamadas, [])


if __name__ == "__main__":
    unittest.main()
