# -*- coding: utf-8 -*-
u"""Conta com assinatura vencida sai do rodizio, em vez de ganhar o rodizio.

Por que existe: em 11/11/2026 a Codex D caiu para o plano `free` e, como `situacao()` so olhava
ativa, login, marca de deslogada e limite, ela respondeu "livre". Pior: o `escolher()` ordena pela
barra mais folgada, e conta morta tem uso ZERO, entao ela ordenava na frente da conta sa. Resultado:
210 corridas, todas nela, nenhuma na Codex B, seis tickets derrubados e duas ofertas pela metade.

A leitura do plano vem do cache de uso (arquivo local), nunca da rede: `situacao()` e chamada a cada
escolha de processo e pelo painel de minuto em minuto. E plano DESCONHECIDO nao bloqueia: se a
consulta falhar, `_consultar_*` devolve `plano` vazio, e barrar nisso tiraria todas as contas do ar
de uma vez por um soluco de rede.
"""
import io, json, os, shutil, sys, tempfile, time, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import contas as K


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._orig = (K.ARQ, K.DIR, K.ESTADO)
        K.ARQ = os.path.join(self.tmp, "_contas.json")
        K.DIR = os.path.join(self.tmp, "contas")
        K.ESTADO = os.path.join(K.DIR, "estado.json")
        os.makedirs(K.DIR)
        self.dirs = {}
        for i in ("b", "d"):
            d = os.path.join(self.tmp, ".codex-" + i)
            os.makedirs(d)
            with io.open(os.path.join(d, "auth.json"), "w", encoding="utf-8") as f:
                f.write(u'{"tokens": {"access_token": "t", "account_id": "a"}}')
            self.dirs[i] = d
        K._gravar(K.ARQ, {"claude": [], "codex": [
            {"id": "b", "nome": "Codex B", "dir": self.dirs["b"], "ativa": True},
            {"id": "d", "nome": "Codex D", "dir": self.dirs["d"], "ativa": True}]})

    def tearDown(self):
        K.ARQ, K.DIR, K.ESTADO = self._orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def cache(self, id_, **campos):
        u"""Escreve o cache de uso dessa conta, com `quando` fresco para nada ir para a rede."""
        d = {"quando": time.time(), "quando_txt": "00:00:00"}
        d.update(campos)
        K._gravar(K._cache("codex", id_), d)

    def c(self, id_):
        return K.conta("codex", id_)


class PlanoMorto(Base):
    def test_plano_free_nao_e_livre(self):
        self.cache("d", plano="free", semana=0)
        self.assertEqual(K.situacao("codex", self.c("d"))[0], "plano vencido")

    def test_plano_pago_segue_livre(self):
        self.cache("b", plano="prolite", semana=53)
        self.assertEqual(K.situacao("codex", self.c("b"))[0], "livre")

    def test_plano_desconhecido_nao_bloqueia(self):
        u"""Consulta que falhou devolve plano vazio. Barrar nisso derruba todas as contas juntas."""
        self.cache("d", plano="", erro=u"HTTP 500")
        self.assertEqual(K.situacao("codex", self.c("d"))[0], "livre")

    def test_sem_cache_nenhum_nao_bloqueia(self):
        self.assertEqual(K.situacao("codex", self.c("d"))[0], "livre")

    def test_desativada_continua_vindo_antes_do_plano(self):
        u"""A ordem importa: quem desativou na mao quer ver 'desativada', nao 'plano vencido'."""
        K.ativar("codex", "d", False)
        self.cache("d", plano="free")
        self.assertEqual(K.situacao("codex", self.c("d"))[0], "desativada")

    def test_sem_login_continua_vindo_antes_do_plano(self):
        os.remove(os.path.join(self.dirs["d"], "auth.json"))
        self.cache("d", plano="free")
        self.assertEqual(K.situacao("codex", self.c("d"))[0], "sem login")


class NaoGanhaORodizio(Base):
    def test_a_conta_morta_nao_e_escolhida_mesmo_com_uso_zero(self):
        u"""O caso de 11/11 ao pe da letra: a morta tem semana=0 e ordenaria na frente da sa."""
        self.cache("d", plano="free", semana=0)
        self.cache("b", plano="prolite", semana=53)
        escolhida = K.escolher("codex")
        self.assertIsNotNone(escolhida)
        self.assertEqual(escolhida["id"], "b")

    def test_sem_conta_sa_o_escolher_devolve_nada_em_vez_da_morta(self):
        self.cache("d", plano="free", semana=0)
        K.ativar("codex", "b", False)
        self.assertIsNone(K.escolher("codex"))


class Claude(Base):
    def test_claude_nao_e_afetado_porque_nao_reporta_plano(self):
        u"""`_consultar_claude` devolve plano vazio sempre; a trava nao pode pegar a Claude por isso."""
        d = os.path.join(self.tmp, ".claude-a")
        os.makedirs(d)
        with io.open(os.path.join(d, ".credentials.json"), "w", encoding="utf-8") as f:
            f.write(u'{"claudeAiOauth": {"accessToken": "t"}}')
        reg = K.registro()
        reg["claude"] = [{"id": "a", "nome": "Claude A", "dir": d, "ativa": True}]
        K._gravar(K.ARQ, reg)
        K._gravar(K._cache("claude", "a"), {"quando": time.time(), "plano": "", "cinco_h": 10})
        self.assertEqual(K.situacao("claude", K.conta("claude", "a"))[0], "livre")


if __name__ == "__main__":
    unittest.main()
