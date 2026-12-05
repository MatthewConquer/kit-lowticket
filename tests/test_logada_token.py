# -*- coding: utf-8 -*-
"""logada() e ter TOKEN, nao ter arquivo.

Em 20/10/2026 as duas contas Claude ficaram com o .credentials.json no lugar e os campos
VAZIOS: a CLI esvazia accessToken, refreshToken e expiresAt quando perde a sessao, mas nao
apaga o arquivo. Como logada() so olhava os.path.exists, o painel mostrou as duas como
logadas, o operador trocou a bandeira ativa achando que tinha resolvido, e as tres
construcoes do fim da escala 6x1 morreram em
"Failed to authenticate: OAuth session expired and could not be refreshed".
"""
import io, json, os, shutil, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import contas


class LogadaExigeToken(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="logada-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def conta(self):
        return {"id": "x", "nome": "X", "dir": self.dir, "ativa": True}

    def gravar(self, tipo, dados):
        p = os.path.join(self.dir, contas.ARQ_LOGIN[tipo])
        with io.open(p, "w", encoding="utf-8") as f:
            f.write(dados if isinstance(dados, str) else json.dumps(dados, ensure_ascii=False))

    # --- claude ---

    def test_claude_com_token_esta_logada(self):
        self.gravar("claude", {"claudeAiOauth": {"accessToken": "sk-ant-oat-xxx", "expiresAt": 9999999999999}})
        self.assertTrue(contas.logada("claude", self.conta()))

    def test_claude_com_token_vazio_nao_esta_logada(self):
        """O caso real de 20/10/2026: arquivo no lugar, campos zerados."""
        self.gravar("claude", {"claudeAiOauth": {"accessToken": "", "refreshToken": "", "expiresAt": 0,
                                                 "scopes": ["user:inference"], "subscriptionType": "max"}})
        self.assertFalse(contas.logada("claude", self.conta()))

    def test_claude_sem_a_chave_oauth_nao_esta_logada(self):
        self.gravar("claude", {"outraCoisa": {"accessToken": "x"}})
        self.assertFalse(contas.logada("claude", self.conta()))

    def test_claude_sem_arquivo_nao_esta_logada(self):
        self.assertFalse(contas.logada("claude", self.conta()))

    def test_claude_json_quebrado_nao_esta_logada(self):
        self.gravar("claude", u"{isto nao e json")
        self.assertFalse(contas.logada("claude", self.conta()))

    # --- codex ---

    def test_codex_com_token_esta_logada(self):
        self.gravar("codex", {"tokens": {"access_token": "eyJhbGciOi", "account_id": "abc"}})
        self.assertTrue(contas.logada("codex", self.conta()))

    def test_codex_com_token_vazio_nao_esta_logada(self):
        self.gravar("codex", {"tokens": {"access_token": "", "account_id": "abc"}})
        self.assertFalse(contas.logada("codex", self.conta()))

    def test_codex_sem_a_chave_tokens_nao_esta_logada(self):
        self.gravar("codex", {"last_refresh": "2026-10-06T21:11:11Z"})
        self.assertFalse(contas.logada("codex", self.conta()))

    # --- o que depende disso ---

    def test_situacao_diz_sem_login_quando_o_token_esta_vazio(self):
        self.gravar("claude", {"claudeAiOauth": {"accessToken": "", "expiresAt": 0}})
        self.assertEqual(contas.situacao("claude", self.conta())[0], "sem login")


if __name__ == "__main__":
    unittest.main()
