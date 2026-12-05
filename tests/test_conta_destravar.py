# -*- coding: utf-8 -*-
"""Destravar uma conta marcada como deslogada, para ela ser tentada de novo.

Por que existe: a marca de deslogada só sai quando o arquivo de login fica MAIS NOVO que ela, e o
escolher() só sorteia conta "livre". Então, uma vez marcada, a conta nunca mais roda, o arquivo nunca
é reescrito e a marca nunca cai: só um login novo quebra o ciclo. Quando a marca está certa isso é o
que se quer. Quando ela veio de uma rodada que falhou por outro motivo, a conta fica trancada para
sempre e ninguém percebe, porque a tela diz "refazer login" nos dois casos.

Em 06/11/2026 a Codex B estava assim desde 02/11, com o access_token ainda dentro da validade (exp em
10/11) e o endpoint da barra devolvendo 401, que é sessão revogada no servidor. Ali a marca estava
certa. O botão não decide isso: ele só devolve a conta ao rodízio para a próxima rodada de verdade
dizer. Se ela estiver mesmo deslogada, a rodada marca de novo.
"""
import io, json, os, shutil, sys, tempfile, time, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import contas as K
from painel import servidor, tela_contas as T


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._orig = (K.ARQ, K.DIR, K.ESTADO)
        K.ARQ = os.path.join(self.tmp, "_contas.json")
        K.DIR = os.path.join(self.tmp, "contas")
        K.ESTADO = os.path.join(K.DIR, "estado.json")
        self.dir_b = os.path.join(self.tmp, ".codex-b")
        os.makedirs(self.dir_b)
        with io.open(os.path.join(self.dir_b, "auth.json"), "w", encoding="utf-8") as f:
            f.write(u'{"tokens": {"access_token": "t", "account_id": "a"}}')
        K._gravar(K.ARQ, {"claude": [], "codex": [{"id": "b", "nome": "Codex B", "dir": self.dir_b, "ativa": True}]})

    def tearDown(self):
        K.ARQ, K.DIR, K.ESTADO = self._orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def c(self):
        return K.conta("codex", "b")

    def marcar(self):
        K.marcar_deslogada("codex", self.c())
        self.assertEqual(K.situacao("codex", self.c())[0], "deslogada")


class TestLimpar(Base):
    def test_a_conta_volta_a_ser_livre_e_o_escolher_sorteia_de_novo(self):
        self.marcar()
        self.assertIsNone(K.escolher("codex"))
        K.limpar_deslogada("codex", self.c())
        self.assertEqual(K.situacao("codex", self.c())[0], "livre")
        self.assertEqual((K.escolher("codex") or {}).get("id"), "b")

    def test_nao_mexe_no_resto_do_estado_da_conta(self):
        K.marcar_limite("codex", self.c(), 3600, u"barra cheia")
        self.marcar()
        K.limpar_deslogada("codex", self.c())
        e = K._estado()[K._chave("codex", "b")]
        self.assertNotIn("deslogada_em", e)
        self.assertEqual(e.get("limites"), 1)
        self.assertEqual(K.situacao("codex", self.c())[0], "limitada")

    def test_uma_rodada_que_falha_de_novo_marca_de_volta(self):
        """O botão não esconde logout de verdade: ele só deixa a próxima rodada responder."""
        self.marcar()
        K.limpar_deslogada("codex", self.c())
        K.marcar_deslogada("codex", self.c())
        self.assertEqual(K.situacao("codex", self.c())[0], "deslogada")

    def test_limpar_sem_marca_nenhuma_nao_quebra(self):
        K.limpar_deslogada("codex", self.c())
        self.assertEqual(K.situacao("codex", self.c())[0], "livre")


class TestAcaoDoPainel(Base):
    def form(self):
        return {"acao": ["conta_destravar"], "id": ["codex:b"]}

    def test_destrava_pela_acao(self):
        self.marcar()
        f = self.form()
        self.assertIsNone(servidor.acao(f))
        self.assertEqual(K.situacao("codex", self.c())[0], "livre")
        self.assertIn(u"rodízio", f["_aviso"][0])

    def test_recusa_conta_que_nao_esta_marcada(self):
        erro = servidor.acao(self.form())
        self.assertTrue(erro)
        self.assertIn(u"não está marcada", erro)

    def test_conta_que_nao_existe(self):
        f = self.form(); f["id"] = ["codex:zzz"]
        self.assertIn(u"não encontrada", servidor.acao(f))


class TestBotao(Base):
    def linha(self, situacao, rodando=0):
        return T._linha({"tipo": "codex", "id": "b", "nome": "Codex B", "situacao": situacao,
                         "uso": {"erro": u"HTTP 401"}, "rodando": rodando})

    def test_aparece_na_conta_marcada(self):
        html = self.linha("deslogada")
        self.assertIn(u'value="conta_destravar"', html)
        self.assertIn(u"Tentar de novo", html)

    def test_nao_aparece_nas_outras(self):
        for s in ("livre", "sem login", "desativada", "limitada"):
            with self.subTest(situacao=s):
                self.assertNotIn(u'value="conta_destravar"', self.linha(s), s)


if __name__ == "__main__":
    unittest.main()
