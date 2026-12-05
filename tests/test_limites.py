# -*- coding: utf-8 -*-
"""O detector de limite, contra as mensagens que as CLIs realmente devolveram.

Por que existe: em 25/09/2026 quinze chamadas do Claude voltaram com

    You've hit your session limit · resets 4:50am (America/Sao_Paulo)

e `eh_limite` disse False. O agente não dorme quando não reconhece o limite: ele FALHA o passo. Cinco
tickets morreram assim, no montar-pagina e no pacote-mockups, e o sintoma aparecia justamente quando
vários projetos rodavam juntos, porque aí a janela de 5 h da conta acaba mais cedo.

A causa era a redação: o padrão pedia "hit your limit" ou "hit your usage limit", e a mensagem diz
"hit your SESSION limit"; e o horário vinha como "resets 4:50am", sem o "at" que o segundo padrão
exigia, então mesmo detectando ele dormiria 30 min em vez de esperar até as 4:50.

As mensagens deste arquivo são as que estão nos logs, copiadas letra por letra. Mensagem nova que
aparecer entra aqui antes de mexer no regex.
"""
import os, sys, time, unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import limites


# copiadas dos logs, sem editar
REAIS = [
    u"You've hit your session limit · resets 4:50am (America/Sao_Paulo)",
    u"You've hit your session limit · resets 11:00pm (America/Sao_Paulo)",
    u"Claude usage limit reached. Your limit will reset at 3pm (America/Sao_Paulo).",
    u"You've reached your usage limit",
    u"HTTP Error 429: Too Many Requests",
    u"rate limit exceeded",
    u"quota exceeded",
]

NAO_SAO_LIMITE = [
    u"",
    u"Pronto: escrevi as 30 páginas e rodei o build.",
    u"O PROMPT-CODEX.txt cita o limite de 60 páginas por pacote.",   # a palavra limite no conteúdo
    u"Gerei o arquivo em 4 minutos, sem erro.",
]


class TestEhLimite(unittest.TestCase):
    def test_as_mensagens_reais_sao_reconhecidas(self):
        for m in REAIS:
            self.assertTrue(limites.eh_limite(m), m)

    def test_texto_de_trabalho_nao_vira_limite(self):
        for m in NAO_SAO_LIMITE:
            self.assertFalse(limites.eh_limite(m), m)

    def test_a_palavra_do_meio_nao_importa(self):
        """session, usage, weekly, 5-hour: a CLI já usou várias, e virão outras."""
        for meio in (u"", u"usage ", u"session ", u"weekly ", u"daily "):
            self.assertTrue(limites.eh_limite(u"You've hit your %slimit" % meio), meio)


class TestQuandoReabre(unittest.TestCase):
    def esperado(self, hora, minuto):
        """Segundos até a próxima ocorrência daquele horário, mais o minuto de folga que a função dá."""
        agora = datetime.now()
        alvo = agora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
        if alvo <= agora:
            alvo += timedelta(days=1)
        return int((alvo - agora).total_seconds()) + 60

    def test_resets_sem_a_preposicao(self):
        """'resets 4:50am' é a redação de hoje; sem isto ele dormia os 30 min do padrão."""
        seg = limites.segundos_ate_reabrir(u"You've hit your session limit · resets 4:50am (America/Sao_Paulo)")
        self.assertNotEqual(seg, limites.DORMIR_PADRAO)
        self.assertAlmostEqual(seg, min(self.esperado(4, 50), limites.DORMIR_MAX), delta=120)

    def test_resets_com_a_preposicao_continua_valendo(self):
        seg = limites.segundos_ate_reabrir(u"Your limit will reset at 3pm (America/Sao_Paulo).")
        self.assertAlmostEqual(seg, min(self.esperado(15, 0), limites.DORMIR_MAX), delta=120)

    def test_relativo_continua_valendo(self):
        self.assertAlmostEqual(limites.segundos_ate_reabrir(u"try again in 45 minutes"), 45 * 60 + 60, delta=5)
        self.assertAlmostEqual(limites.segundos_ate_reabrir(u"resets in 2 hours"), 2 * 3600 + 60, delta=5)

    def test_sem_horario_dorme_o_padrao(self):
        self.assertEqual(limites.segundos_ate_reabrir(u"rate limit exceeded"), limites.DORMIR_PADRAO)

    def test_um_numero_solto_nao_vira_horario(self):
        """'resets 5 minutes' não pode virar 'reabre às 5 da manhã'."""
        self.assertEqual(limites.segundos_ate_reabrir(u"limit reached, resets 5 minutes from now"),
                         limites.DORMIR_PADRAO)

    def test_nunca_dorme_mais_que_o_teto(self):
        self.assertLessEqual(limites.segundos_ate_reabrir(u"resets in 40 hours"), limites.DORMIR_MAX)


if __name__ == "__main__":
    unittest.main()
