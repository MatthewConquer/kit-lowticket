# -*- coding: utf-8 -*-
"""publicar_skill.py: o agente grava o glossário do nicho na skill e publica sem inventar comando git."""
import io, os, subprocess, tempfile, unittest
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
from motor import publicar_skill as PS


def git(repo, *a):
    return subprocess.run(["git", "-C", repo] + list(a), capture_output=True, text=True, encoding="utf-8", errors="replace")


class TestPublicarSkill(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp()
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "teste@local")
        git(self.repo, "config", "user.name", "teste")
        self.skill = os.path.join(self.repo, "levar-oferta-ingles", "references")
        os.makedirs(self.skill)
        self.arq = os.path.join(self.skill, "glossario-eletronica-en.md")
        with io.open(self.arq, "w", encoding="utf-8") as f: f.write(u"| PT | EN | Fonte |\n")

    def test_publica_o_glossario_novo(self):
        rc, rel = PS.publicar(u"glossário de eletrônica em inglês", [self.arq], repo=self.repo, push=False)
        self.assertEqual(rc, 0, rel)
        self.assertIn(u"levar-oferta-ingles/references/glossario-eletronica-en.md", rel)
        self.assertIn(u"glossário de eletrônica", git(self.repo, "log", "-1", "--format=%s").stdout)

    def test_rodar_de_novo_sem_mudanca_nao_commita(self):
        PS.publicar(u"primeira", [self.arq], repo=self.repo, push=False)
        n = git(self.repo, "rev-list", "--count", "HEAD").stdout.strip()
        rc, rel = PS.publicar(u"segunda", [self.arq], repo=self.repo, push=False)
        self.assertEqual(rc, 0, rel)
        self.assertIn(u"nada mudou", rel)
        self.assertEqual(git(self.repo, "rev-list", "--count", "HEAD").stdout.strip(), n)

    def test_recusa_arquivo_fora_do_repositorio(self):
        fora = os.path.join(tempfile.mkdtemp(), "x.md")
        with io.open(fora, "w", encoding="utf-8") as f: f.write(u"x")
        rc, rel = PS.publicar(u"tentativa", [fora], repo=self.repo, push=False)
        self.assertEqual(rc, 1)
        self.assertIn(u"fora do repositório", rel)

    def test_recusa_arquivo_que_nao_existe(self):
        rc, rel = PS.publicar(u"tentativa", [os.path.join(self.skill, "nao-existe.md")], repo=self.repo, push=False)
        self.assertEqual(rc, 1)

    def test_recusa_caminho_que_sobe_com_dois_pontos(self):
        rc, rel = PS.publicar(u"tentativa", [os.path.join(self.repo, "..", "outro.md")], repo=self.repo, push=False)
        self.assertEqual(rc, 1)

    def test_commita_so_os_arquivos_indicados(self):
        outro = os.path.join(self.skill, "nao-pedido.md")
        with io.open(outro, "w", encoding="utf-8") as f: f.write(u"nao deve entrar")
        PS.publicar(u"só o glossário", [self.arq], repo=self.repo, push=False)
        self.assertNotIn(u"nao-pedido", git(self.repo, "show", "--name-only", "--format=", "HEAD").stdout)

    def test_dentro_do_repo_aceita_o_link_da_skill(self):
        self.assertTrue(PS.dentro_do_repo(self.arq, self.repo))
        self.assertEqual(PS.dentro_do_repo(self.repo, self.repo), "")


if __name__ == "__main__":
    unittest.main()
