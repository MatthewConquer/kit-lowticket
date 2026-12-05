# -*- coding: utf-8 -*-
"""A redefinição de barra que o Codex dá por conta: ler do endpoint e mostrar na tela.

O retorno de chatgpt.com/backend-api/wham/usage traz `rate_limit_reset_credits`, com quantas
redefinições a conta tem. É a única forma de saber isso sem abrir o app, e o painel não lia. Uma
por conta hoje. O campo `applicable_available_count` parecia querer dizer "dá para usar agora",
mas não quer: em 29/09/2026 a conta A consumiu a dela com esse campo em zero e sem estar
travada. Quem manda é o `available_count`.

O payload deste arquivo é o de 29/09/2026, copiado de uma conta real (sem token, sem id de conta): o
plano prolite passou a vir com UMA janela só, de 7 dias, e `secondary_window` nulo. Por isso a barra
de 5 horas não aparece mais no Codex, e isso está certo, não é leitura quebrada.
"""
import json, os, sys, tempfile, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import contas as K
from painel import tela_contas as T


PAYLOAD = {
    "email": "conta@exemplo.com",
    "plan_type": "prolite",
    "rate_limit": {
        "allowed": True, "limit_reached": False,
        "primary_window": {"used_percent": 75, "limit_window_seconds": 604800,
                           "reset_after_seconds": 329432, "reset_at": 1791051227},
        "secondary_window": None,
    },
    "rate_limit_reset_credits": {"available_count": 1, "applicable_available_count": 0},
    "credits": {"has_credits": False, "unlimited": False, "balance": "0"},
}


def ler(payload):
    """Roda o leitor do Codex contra um payload de mentira, sem rede."""
    class Resp(object):
        def __init__(self, d): self.d = json.dumps(d).encode("utf-8")
        def read(self): return self.d
        def __enter__(self): return self
        def __exit__(self, *a): return False
    import urllib.request
    dir_ = tempfile.mkdtemp()
    with open(os.path.join(dir_, "auth.json"), "w") as f:
        json.dump({"tokens": {"access_token": "t", "account_id": "a"}}, f)
    orig = urllib.request.urlopen
    urllib.request.urlopen = lambda *a, **k: Resp(payload)
    try:
        return K._consultar_codex({"id": "x", "nome": "Codex X", "dir": dir_})
    finally:
        urllib.request.urlopen = orig


class TestLeitura(unittest.TestCase):
    def test_a_redefinicao_chega_no_uso(self):
        u = ler(PAYLOAD)
        self.assertEqual(u["redefinicoes"], {"disponiveis": 1, "aplicaveis": 0})

    def test_conta_sem_o_campo_nao_quebra(self):
        p = dict(PAYLOAD); p.pop("rate_limit_reset_credits")
        self.assertIsNone(ler(p).get("redefinicoes"))

    def test_uma_janela_so_vira_semana_e_nao_inventa_cinco_horas(self):
        """prolite hoje manda só a janela de 7 dias: a barra de 5 h não existe, e não pode virar zero."""
        u = ler(PAYLOAD)
        self.assertEqual(u["semana"], 75)
        self.assertEqual(u.get("janela_semana_seg"), 604800)
        self.assertIsNone(u.get("cinco_h"))

    def test_plano_com_as_duas_janelas_continua_lendo_as_duas(self):
        p = json.loads(json.dumps(PAYLOAD))
        p["rate_limit"]["secondary_window"] = {"used_percent": 12, "limit_window_seconds": 18000,
                                               "reset_at": 1791000000}
        u = ler(p)
        self.assertEqual(u["cinco_h"], 12)
        self.assertEqual(u["semana"], 75)


class TestTela(unittest.TestCase):
    def linha(self, redef):
        c = {"tipo": "codex", "id": "x", "nome": u"Codex X", "situacao": "livre", "rodando": 0,
             "limite_ate": 0, "uso": {"semana": 75, "plano": "prolite", "redefinicoes": redef}}
        return T._linha(c)

    def test_mostra_quantas_a_conta_tem(self):
        self.assertIn(u"1 redefinição", self.linha({"disponiveis": 1, "aplicaveis": 0}))

    def test_o_campo_aplicaveis_nao_muda_o_que_a_tela_diz(self):
        """Ele não quer dizer "dá para usar agora": a conta A consumiu a dela com ele em zero."""
        self.assertEqual(self.linha({"disponiveis": 1, "aplicaveis": 0}),
                         self.linha({"disponiveis": 1, "aplicaveis": 1}))

    def test_conta_sem_redefinicao_nao_mostra_nada(self):
        self.assertNotIn(u"redefiniç", self.linha({"disponiveis": 0, "aplicaveis": 0}))
        self.assertNotIn(u"redefiniç", self.linha(None))


if __name__ == "__main__":
    unittest.main()
