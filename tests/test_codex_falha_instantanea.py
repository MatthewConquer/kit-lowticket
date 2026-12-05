# -*- coding: utf-8 -*-
u"""Corrida que morre em segundos sem gerar nada tira a conta do rodizio, depois de insistir.

Por que existe: em 11/11/2026 a Codex D voltava `rc=1` em 0.1 min sem gerar peca nenhuma. Nao casava
com o texto de limite nem com o de deslogado, entao nada era marcado, a conta seguia "livre" e o
passo tentava de novo NA MESMA CONTA. Foram 210 corridas assim, em seis tickets, numa noite.

O plano vencido e UMA causa disso. Config corrompido, escopo revogado, geracao de imagem desligada e
texto de limite novo dao o mesmo laco. Esta trava nao pergunta o motivo: corrida instantanea, codigo
diferente de zero e nada gerado, tres vezes seguidas na mesma conta, e a conta sai.

Por que tres e nao uma: marcar de primeira deixa um solucao qualquer tirar uma conta do ar, e com
duas contas Codex dois solucos param a fila inteira, que e pior, porque fila parada so aparece no dia
seguinte. E por que "nada gerado": em corrida que gerou parte das pecas a conta esta viva, e marcar
nela e o erro que ja custou 17 h em tres tickets antes (o comentario no topo de `rodar`).
"""
import io, json, os, shutil, sys, tempfile, time, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import contas as K
from motor import codex_cli as C


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._orig = (K.ARQ, K.DIR, K.ESTADO)
        K.ARQ = os.path.join(self.tmp, "_contas.json")
        K.DIR = os.path.join(self.tmp, "contas")
        K.ESTADO = os.path.join(K.DIR, "estado.json")
        os.makedirs(K.DIR)
        self.dir_d = os.path.join(self.tmp, ".codex-d")
        os.makedirs(self.dir_d)
        with io.open(os.path.join(self.dir_d, "auth.json"), "w", encoding="utf-8") as f:
            f.write(u'{"tokens": {"access_token": "t", "account_id": "a"}}')
        K._gravar(K.ARQ, {"claude": [], "codex": [
            {"id": "d", "nome": "Codex D", "dir": self.dir_d, "ativa": True}]})

    def tearDown(self):
        K.ARQ, K.DIR, K.ESTADO = self._orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def c(self):
        return K.conta("codex", "d")


class Reconhecer(Base):
    u"""A decisao, isolada: isto foi uma corrida instantanea e vazia?"""

    def test_rc_um_em_segundos_sem_gerar_nada_e_falha_instantanea(self):
        self.assertTrue(C.falha_instantanea(1, 0.1, ["a", "b"], ["a", "b"]))

    def test_corrida_que_gerou_parte_das_pecas_nao_e(self):
        u"""Conta viva. Marcar nela e o erro que ja custou 17 h em tres tickets."""
        self.assertFalse(C.falha_instantanea(1, 0.1, ["b"], ["a", "b"]))

    def test_corrida_demorada_que_falhou_nao_e(self):
        self.assertFalse(C.falha_instantanea(1, 8.0, ["a", "b"], ["a", "b"]))

    def test_corrida_que_terminou_bem_nao_e(self):
        self.assertFalse(C.falha_instantanea(0, 0.1, [], ["a", "b"]))

    def test_sem_lista_de_pecas_pedidas_usa_o_que_faltou(self):
        self.assertTrue(C.falha_instantanea(1, 0.1, ["a"], None))
        self.assertFalse(C.falha_instantanea(1, 0.1, [], None))


class Contador(Base):
    def test_primeira_falha_nao_tira_a_conta(self):
        n = K.marcar_falha_instantanea("codex", self.c())
        self.assertEqual(n, 1)
        self.assertEqual(K.situacao("codex", self.c())[0], "livre")

    def test_na_terceira_seguida_a_conta_sai_do_rodizio(self):
        for _ in range(C.FALHAS_PARA_PARAR):
            n = K.marcar_falha_instantanea("codex", self.c())
        self.assertEqual(n, C.FALHAS_PARA_PARAR)
        K.marcar_limite("codex", self.c(), C.ESPERA_FALHA_SEG, u"tres corridas instantaneas")
        self.assertEqual(K.situacao("codex", self.c())[0], "limitada")
        self.assertIsNone(K.escolher("codex"))

    def test_corrida_boa_zera_o_contador(self):
        K.marcar_falha_instantanea("codex", self.c())
        K.marcar_falha_instantanea("codex", self.c())
        K.limpar_falhas("codex", self.c())
        self.assertEqual(K.marcar_falha_instantanea("codex", self.c()), 1)

    def test_limpar_sem_nada_marcado_nao_quebra(self):
        K.limpar_falhas("codex", self.c())
        self.assertEqual(K.marcar_falha_instantanea("codex", self.c()), 1)


if __name__ == "__main__":
    unittest.main()
