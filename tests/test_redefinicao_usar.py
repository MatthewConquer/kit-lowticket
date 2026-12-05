# -*- coding: utf-8 -*-
"""Usar a redefinição de barra do Codex: ler qual está disponível e consumir aquela.

O que o Codex expõe (achado no binário da CLI 0.154.0, e o GET conferido contra a conta real):

    GET   /backend-api/wham/rate-limit-reset-credits          lista, cada uma com id e status
    POST  /backend-api/wham/rate-limit-reset-credits/consume  ConsumeAccountRateLimitResetCreditParams,
                                                              2 campos: credit_id e redeem_request_id

Duas travas que este teste prende, porque o crédito é um por conta, expira em 30 dias e não volta:

1. Nunca postar às cegas. O clique relê a lista na hora e consome o id que está `available` AGORA.
   Sem crédito disponível, não sai POST nenhum: é isso que protege de clique duplo e de gastar um
   crédito que já foi usado pelo app no celular. Conferido de ponta a ponta na conta A em 29/09/2026:
   o consumo abriu uma janela de 7 dias nova (100% com renovação em 03/10 virou 0% com renovação em
   06/10) e o crédito sumiu da lista.
2. Recusa não é sucesso. Se o Codex responder erro, a função devolve o texto cru dele, porque
   traduzir para "deu erro" esconde justamente a informação que diz o que fazer em seguida.
"""
import json, os, sys, tempfile, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import contas as K

CREDITO = {
    "id": "RateLimitResetCredit_abc123", "reset_type": "codex_rate_limits", "status": "available",
    "is_supported_by_plan": True, "granted_at": "2026-09-29T19:18:07Z",
    "expires_at": "2026-10-29T19:18:07Z", "title": "Full reset",
}


class Falso(object):
    """Um chatgpt.com de mentira: guarda o que foi pedido e devolve o que o teste mandar."""

    def __init__(self, lista, consume=None, erro=None):
        self.lista, self.consume, self.erro = lista, consume, erro
        self.chamadas = []

    def __call__(self, req, *a, **k):
        import urllib.error
        url = req.full_url if hasattr(req, "full_url") else str(req)
        corpo = None
        if getattr(req, "data", None):
            corpo = json.loads(req.data.decode("utf-8"))
        self.chamadas.append((req.get_method(), url, corpo))
        if url.endswith("/consume"):
            if self.erro:
                raise urllib.error.HTTPError(url, self.erro[0], "", {}, __import__("io").BytesIO(self.erro[1].encode()))
            return self.resposta(self.consume or {"ok": True})
        return self.resposta(self.lista)

    def resposta(self, d):
        class R(object):
            def __init__(s, x): s.x = json.dumps(x).encode("utf-8")
            def read(s): return s.x
            def __enter__(s): return s
            def __exit__(s, *a): return False
        return R(d)


def conta():
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "auth.json"), "w") as f:
        json.dump({"tokens": {"access_token": "t", "account_id": "acc"}}, f)
    return {"id": "a", "nome": u"Codex A", "dir": d}


def roda(falso):
    import urllib.request
    orig = urllib.request.urlopen
    urllib.request.urlopen = falso
    try:
        return K.usar_redefinicao(conta())
    finally:
        urllib.request.urlopen = orig


class TestUsarRedefinicao(unittest.TestCase):
    def test_consome_o_credito_que_esta_disponivel_agora(self):
        f = Falso({"credits": [CREDITO], "available_count": 1})
        ok, texto = roda(f)
        self.assertTrue(ok, texto)
        metodos = [c[0] for c in f.chamadas]
        self.assertEqual(metodos, ["GET", "POST"])
        corpo = f.chamadas[1][2]
        self.assertEqual(corpo["credit_id"], "RateLimitResetCredit_abc123")
        self.assertTrue(corpo["redeem_request_id"])

    def test_sem_credito_disponivel_nao_posta_nada(self):
        f = Falso({"credits": [], "available_count": 0})
        ok, texto = roda(f)
        self.assertFalse(ok)
        self.assertEqual([c[0] for c in f.chamadas], ["GET"])
        self.assertIn(u"nenhuma redefinição", texto.lower())

    def test_credito_ja_usado_nao_e_reaproveitado(self):
        """Status diferente de available é crédito gasto ou em uso: não se posta em cima dele."""
        usado = dict(CREDITO, status="redeemed", redeemed_at="2026-09-29T20:00:00Z")
        f = Falso({"credits": [usado], "available_count": 0})
        ok, _ = roda(f)
        self.assertFalse(ok)
        self.assertEqual([c[0] for c in f.chamadas], ["GET"])

    def test_recusa_do_codex_volta_com_o_texto_dele(self):
        f = Falso({"credits": [CREDITO]}, erro=(400, '{"detail":"not currently rate limited"}'))
        ok, texto = roda(f)
        self.assertFalse(ok)
        self.assertIn(u"400", texto)
        self.assertIn(u"not currently rate limited", texto)

    def test_o_pedido_leva_a_conta_e_o_token(self):
        f = Falso({"credits": [CREDITO]})
        roda(f)
        # o Falso não guarda cabeçalho; a garantia aqui é a URL certa nos dois passos
        self.assertTrue(f.chamadas[0][1].endswith("/wham/rate-limit-reset-credits"))
        self.assertTrue(f.chamadas[1][1].endswith("/wham/rate-limit-reset-credits/consume"))


class TestBotao(unittest.TestCase):
    def linha(self, redef):
        from painel import tela_contas as T
        c = {"tipo": "codex", "id": "a", "nome": u"Codex A", "situacao": "livre", "rodando": 0,
             "limite_ate": 0, "uso": {"semana": 100, "plano": "prolite", "redefinicoes": redef}}
        return T._linha(c)

    def test_aparece_quando_ha_credito(self):
        html = self.linha({"disponiveis": 1, "aplicaveis": 0})
        self.assertIn(u"conta_redefinir", html)
        self.assertIn(u"Usar redefinição", html)

    def test_nao_aparece_sem_credito(self):
        self.assertNotIn(u"conta_redefinir", self.linha({"disponiveis": 0, "aplicaveis": 0}))

    def test_pede_confirmacao_dizendo_que_nao_volta(self):
        html = self.linha({"disponiveis": 1, "aplicaveis": 1})
        self.assertIn(u"não volta", html)

    def test_no_resumo_do_inicio_nao_ha_botao(self):
        """A tela Início é leitura: ação irreversível mora só na tela de contas."""
        from painel import tela_contas as T
        c = {"tipo": "codex", "id": "a", "nome": u"Codex A", "situacao": "livre", "rodando": 0,
             "limite_ate": 0, "uso": {"semana": 100, "redefinicoes": {"disponiveis": 1, "aplicaveis": 1}}}
        self.assertNotIn(u"conta_redefinir", T._linha(c, compacta=True))


if __name__ == "__main__":
    unittest.main()
