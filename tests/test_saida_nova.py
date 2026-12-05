# -*- coding: utf-8 -*-
"""saida_nova: o passo tem que GRAVAR a saída; existir não basta.

Por que existe: no levar-idioma o passo 0 (construcao/traduzir.py) copia da origem quase tudo o que os
passos seguintes prometem (Entregavel/PROMPT-CODEX.txt, Entregavel/prompts, docs/08-entregavel.md,
Mockups/PROMPT-CODEX.txt, Mockups/prompts, pagina/IMAGENS.md), e nas fases 2 e 3 o PROMPT-CODEX e o
ENTREGA.md já vêm prontos da fase 1. O motor só conferia existência e tamanho, então um passo claude que
não traduzia nada passava. A cópia do traduzir.py é copy2, que preserva a data da origem: a cópia
intocada é sempre mais velha que o passo, e a tradução de verdade difere da origem. saida_nova cobra as
duas coisas, contando desde o primeiro começo do passo, para que tentativa que falhou, retomada depois de
queda e rodada anterior não reprovem trabalho que já foi feito.
"""
import io, json, os, shutil, tempfile, time, unittest
try:
    from unittest import mock
except ImportError:  # pragma: no cover
    import mock

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
import agente
from motor import config as _cfg
from construcao import traduzir

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLUXOS_IDIOMA = ("levar-idioma", "completar-entregavel-idioma", "produzir-bonus-idioma")
ANTIGO = time.time() - 3 * 3600          # data dos arquivos da origem: bem antes de qualquer passo


def escrever(caminho, texto, quando=None):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with io.open(caminho, "w", encoding="utf-8") as f: f.write(texto)
    if quando: os.utime(caminho, (quando, quando))


def fluxo(nome):
    with io.open(os.path.join(RAIZ, "fluxos", nome + ".json"), encoding="utf-8") as f: return json.load(f)


def eh_pasta(rel): return "." not in os.path.basename(rel)     # Entregavel/prompts, Mockups/prompts


class Base(unittest.TestCase):
    """Uma oferta de origem com data antiga e a pasta traduzida montada pelo traduzir.py de verdade."""
    ORIGEM = (("docs/08-entregavel.md", u"Primeira fase: 001, 002\n"), ("Entregavel/PROMPT-CODEX.txt", u"gere em espanhol\n"),
              ("Entregavel/prompts/001-capa.txt", u"Portada\n"), ("Entregavel/prompts/002-ficha.txt", u"Ficha\n"),
              ("Entregavel/prompts/003-ficha.txt", u"Ficha 3\n"), ("pagina/index.html", u"<html lang=\"es\"></html>"),
              ("pagina/IMAGENS.md", u"# Imagenes\n"), ("ENTREGA.md", u"# Entrega da origem\n"))

    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        self.origem = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "oferta-x")
        for rel, txt in self.ORIGEM: escrever(os.path.join(self.origem, rel), txt, ANTIGO)
        self.t = {"id": "trad-fr-oferta-x", "oferta": "CONSTRUCAO/oferta-x-fr", "fluxo": "levar-idioma", "prioridade": 2,
                  "estado": "pendente", "passo": 0, "historico": [],
                  "entrada": {"titulo": u"Oferta X", "idioma": "fr", "modo": "traducao", "origem_id": "constr-oferta-x",
                              "origem_dir": self.origem, "origem_idioma": "es"}}
        agente.salvar(self.t)
        self.assertEqual(traduzir.preparar(self.t["id"]), 0)
        self.dest = os.path.join(_cfg.OFERTAS_DIR, self.t["oferta"])
        self.c = agente.contexto(json.loads(json.dumps(self.t)))

    def tearDown(self):
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = self._orig

    def d(self, rel): return os.path.join(self.dest, rel)

    def ok(self, saidas, nova=True, desde=None, c=None):
        passo = {"nome": "p", "saida_esperada": saidas}
        if nova is not None: passo["saida_nova"] = nova
        return agente.saidas_ok(passo, c or self.c, time.time() - 60 if desde is None else desde)


class TestSaidasOk(Base):
    def test_a_copia_do_passo_0_preserva_a_data_da_origem(self):
        """É o que torna a cópia intocada reconhecível pela data (shutil.copy2 no _copiar_arquivo)."""
        for rel in ("Entregavel/PROMPT-CODEX.txt", "Entregavel/prompts/002-ficha.txt", "docs/08-entregavel.md"):
            self.assertAlmostEqual(os.path.getmtime(self.d(rel)), ANTIGO, delta=2, msg=rel)

    def test_sem_a_marca_nada_muda(self):
        """Passo sem saida_nova: a cópia intocada continua passando e o que falta continua reprovando."""
        self.assertEqual(self.ok(["Entregavel/PROMPT-CODEX.txt", "Entregavel/prompts"], nova=None), (True, None))
        self.assertEqual(self.ok(["docs/10-traducao.md"], nova=None), (False, self.d("docs/10-traducao.md")))
        escrever(self.d("docs/vazio.md"), u"")
        self.assertFalse(self.ok(["docs/vazio.md"], nova=None)[0])

    def test_copia_intocada_reprova(self):
        for rel in ("Entregavel/PROMPT-CODEX.txt", "Entregavel/prompts", "docs/08-entregavel.md", "pagina/IMAGENS.md"):
            ok, falta = self.ok([rel])
            self.assertFalse(ok, rel)
            self.assertIn(u"cópia da origem", falta)
            self.assertTrue(falta.startswith(self.d(rel)), falta)

    def test_traducao_de_verdade_passa_mesmo_com_parte_da_pasta(self):
        """As amostras traduzem só as páginas da primeira fase: um arquivo gravado na pasta basta."""
        escrever(self.d("Entregavel/PROMPT-CODEX.txt"), u"générer en français\n")
        escrever(self.d("Entregavel/prompts/002-ficha.txt"), u"Fiche\n")
        escrever(self.d("docs/08-entregavel.md"), u"Première phase: 001, 002\n")
        self.assertEqual(self.ok(["Entregavel/PROMPT-CODEX.txt", "Entregavel/prompts", "docs/08-entregavel.md"]), (True, None))

    def test_regravar_igual_a_origem_reprova(self):
        """Rodar o build sem traduzir nada deixa a data nova, mas o texto é o da origem."""
        for rel, txt in self.ORIGEM:
            if rel.startswith("Entregavel/"): escrever(self.d(rel), txt)
        self.assertFalse(self.ok(["Entregavel/PROMPT-CODEX.txt"])[0])
        self.assertFalse(self.ok(["Entregavel/prompts"])[0])

    def test_pronto_de_antes_do_passo_reprova(self):
        """Fases 2 e 3: o ENTREGA.md e o PROMPT-CODEX já diferem da origem desde a fase 1; só a data prova o passo."""
        escrever(self.d("ENTREGA.md"), u"# Entrega em francês (fase 1)\n", ANTIGO + 600)
        self.assertFalse(self.ok(["ENTREGA.md"])[0])
        escrever(self.d("ENTREGA.md"), u"# Entrega em francês (fase 2)\n")
        self.assertTrue(self.ok(["ENTREGA.md"])[0])

    def test_arquivo_que_a_origem_nao_tem_so_conta_a_data(self):
        escrever(self.d("docs/10-traducao.md"), u"# Manifesto de uma rodada antiga\n", ANTIGO)
        self.assertFalse(self.ok(["docs/10-traducao.md"])[0])
        escrever(self.d("docs/10-traducao.md"), u"# Manifesto\n")
        self.assertTrue(self.ok(["docs/10-traducao.md"])[0])

    def test_lista_so_cobra_as_listadas(self):
        escrever(self.d("Entregavel/prompts/001-capa.txt"), u"Couverture\n")
        self.assertTrue(self.ok(["Entregavel/PROMPT-CODEX.txt", "Entregavel/prompts"], nova=["Entregavel/prompts"])[0])
        self.assertFalse(self.ok(["Entregavel/PROMPT-CODEX.txt", "Entregavel/prompts"], nova=["Entregavel/PROMPT-CODEX.txt"])[0])

    def test_pasta_vazia_nao_e_saida_nova(self):
        os.makedirs(self.d("Mockups/prompts"))
        self.assertTrue(self.ok(["Mockups/prompts"], nova=None)[0])
        self.assertFalse(self.ok(["Mockups/prompts"])[0])

    def test_ticket_sem_origem_so_conta_a_data(self):
        c = dict(self.c, entrada={})
        escrever(self.d("pagina/IMAGENS.md"), u"# Imagenes\n")       # igual à origem, mas gravado agora
        self.assertTrue(self.ok(["pagina/IMAGENS.md"], c=c)[0])
        self.assertFalse(self.ok(["docs/08-entregavel.md"], c=c)[0])


class TestInicioDoPasso(unittest.TestCase):
    def h(self, passo, inicio, fim, ok=True): return {"passo": passo, "nome": "x", "inicio": inicio, "fim": fim, "ok": ok}
    def ep(self, s): return time.mktime(time.strptime(s, "%Y-%m-%d %H:%M:%S"))

    def test_primeira_tentativa_conta_da_marca_ou_do_fim_do_passo_anterior(self):
        t = {"passo": 2, "inicio_passo": {"passo": 2, "desde": self.ep("2026-09-27 10:00:01")},
             "historico": [self.h(1, "2026-09-27 09:40:00", "2026-09-27 10:00:00")]}
        self.assertEqual(agente.inicio_do_passo(t), self.ep("2026-09-27 10:00:00"))
        t["historico"] = []
        self.assertEqual(agente.inicio_do_passo(t), self.ep("2026-09-27 10:00:01"))

    def test_marca_em_epoca_vale_mesmo_com_o_historico_em_outro_fuso(self):
        """Histórico gravado em UTC (o fuso do servidor já mudou) e lido em -03 parece 3 h mais novo: a marca em época segura."""
        t = {"passo": 1, "inicio_passo": {"passo": 1, "desde": self.ep("2026-09-19 12:49:00")},
             "historico": [self.h(1, "2026-09-19 15:49:08", "2026-09-19 15:54:06", ok=False)]}
        self.assertEqual(agente.inicio_do_passo(t), self.ep("2026-09-19 12:49:00"))

    def test_tentativa_que_falhou_e_rodada_anterior_contam(self):
        t = {"passo": 2, "inicio_passo": {"passo": 2, "desde": self.ep("2026-09-27 11:00:00")},
             "historico": [self.h(1, "2026-09-26 19:00:00", "2026-09-26 19:10:00"),
                           self.h(2, "2026-09-26 19:10:01", "2026-09-26 19:30:00", ok=False),
                           self.h(2, "2026-09-27 11:00:00", "2026-09-27 11:20:00", ok=False)]}
        self.assertEqual(agente.inicio_do_passo(t), self.ep("2026-09-26 19:10:00"))

    def test_marca_de_outro_passo_e_anterior_que_falhou_nao_contam(self):
        t = {"passo": 3, "inicio_passo": {"passo": 2, "desde": self.ep("2026-09-27 08:00:00")},
             "historico": [self.h(2, "2026-09-27 08:00:00", "2026-09-27 09:00:00", ok=False),
                           self.h(2, "2026-09-27 09:01:00", "2026-09-27 09:30:00")]}
        self.assertEqual(agente.inicio_do_passo(t), self.ep("2026-09-27 09:30:00"))

    def test_sem_nada_devolve_none(self):
        self.assertIsNone(agente.inicio_do_passo({"passo": 0, "historico": []}))
        self.assertIsNone(agente.inicio_do_passo({"passo": 0, "historico": [], "inicio_passo": {"passo": 0, "desde": "lixo"}}))


class TestExecutar(Base):
    """O motor inteiro: claude falso, o resto de verdade (fila, histórico, tentativas)."""
    SAIDAS = ["Entregavel/PROMPT-CODEX.txt", "Entregavel/prompts", "docs/08-entregavel.md"]

    def setUp(self):
        super(TestExecutar, self).setUp()
        self.fl = {"nome": "teste", "avisar_passos": False, "preambulo": "",
                   "passos": [{"nome": "entregavel-amostras", "tipo": "claude", "prompt": "traduza", "tentativas": 1,
                               "saida_esperada": self.SAIDAS, "saida_nova": True}]}
        self.respostas = []
        for alvo, kw in ((agente, dict(carregar_fluxo=lambda nome: self.fl)), (agente.telegram, dict(avisar=lambda *a, **k: None)),
                         (agente.drive, dict(sincronizar=lambda *a, **k: None)), (agente.time, dict(sleep=lambda *a: None)),
                         (agente.claude_cli, dict(rodar=self.claude))):
            p = mock.patch.multiple(alvo, **kw); p.start(); self.addCleanup(p.stop)

    def traduzir(self):
        escrever(self.d("Entregavel/PROMPT-CODEX.txt"), u"générer en français\n")
        escrever(self.d("Entregavel/prompts/001-capa.txt"), u"Couverture\n")
        escrever(self.d("docs/08-entregavel.md"), u"Première phase\n")

    def claude(self, *a, **k):
        faz, ok = self.respostas.pop(0)
        if faz: self.traduzir()
        return {"ok": ok, "limite": False, "texto": u"pronto"}

    def rodar(self, respostas, t=None):
        self.respostas = list(respostas)
        t = t or agente.carregar(self.t["id"])
        agente.executar(t)
        self.assertEqual(self.respostas, [])
        return agente.carregar(self.t["id"])

    def test_passo_que_nao_traduziu_falha(self):
        t = self.rodar([(False, True), (False, True)])
        self.assertEqual(t["estado"], "falhou")
        self.assertIn(u"cópia da origem", t["historico"][-1]["nota"])

    def test_passo_que_traduziu_passa(self):
        t = self.rodar([(True, True)])
        self.assertEqual(t["estado"], "concluido")
        self.assertEqual(t["inicio_passo"]["passo"], 0)

    def test_trabalho_da_tentativa_que_falhou_vale_na_seguinte(self):
        """compl-fr-05: a 1a tentativa traduziu e saiu com erro; a 2a achou tudo pronto e não regravou nada."""
        t = self.rodar([(True, False), (False, True)])
        self.assertEqual(t["estado"], "concluido")
        self.assertEqual([h["ok"] for h in t["historico"]], [False, True])

    def test_retomada_depois_de_queda_nao_reprova_o_que_ja_foi_feito(self):
        """A queda não deixa linha no histórico; a marca gravada no começo do passo é que lembra quando ele começou."""
        marca = int(time.time()) - 1800
        self.t.update(estado="em_andamento", inicio_passo={"passo": 0, "desde": marca}); agente.salvar(self.t)
        self.traduzir()
        for rel in ("Entregavel/PROMPT-CODEX.txt", "Entregavel/prompts/001-capa.txt", "docs/08-entregavel.md"):
            os.utime(self.d(rel), (time.time() - 900, time.time() - 900))
        t = self.rodar([(False, True)])
        self.assertEqual(t["estado"], "concluido")
        self.assertEqual(t["inicio_passo"], {"passo": 0, "desde": marca})

    def test_passo_sem_a_marca_nao_grava_inicio_passo(self):
        del self.fl["passos"][0]["saida_nova"]
        t = self.rodar([(False, True)])
        self.assertEqual(t["estado"], "concluido")
        self.assertNotIn("inicio_passo", t)


class TestFluxosDeIdioma(Base):
    def test_todo_passo_claude_dos_fluxos_de_idioma_cobra_saida_nova(self):
        for nome in FLUXOS_IDIOMA:
            for p in fluxo(nome)["passos"]:
                if p["tipo"] == "claude": self.assertIs(p.get("saida_nova"), True, "%s/%s" % (nome, p["nome"]))
                else: self.assertNotIn("saida_nova", p, "%s/%s" % (nome, p["nome"]))

    def test_a_entrega_das_fases_2_e_3_cobra_saida_nova_tambem_fora_da_traducao(self):
        """O ENTREGA.md já existe desde a construção; e a entrega do -idioma é cópia letra por letra da do original."""
        for nome in ("completar-entregavel", "produzir-bonus"):
            p = next(x for x in fluxo(nome)["passos"] if x["nome"] == "entrega")
            self.assertEqual((p["saida_esperada"], p.get("saida_nova")), (["ENTREGA.md"], True), nome)

    def test_nenhum_passo_passa_com_a_pasta_so_copiada(self):
        """Cada saída de cada passo claude dos três fluxos, como estaria sem o passo ter feito nada: cópia da origem
        pelo passo 0 (ou, o que o passo 0 não copia, sobra de antes com a data antiga). Nenhum passa; traduzido, todos passam."""
        passos = [(n, p) for n in FLUXOS_IDIOMA for p in fluxo(n)["passos"] if p.get("saida_nova")]
        rels = sorted(set(agente.preencher(r, self.c) for _, p in passos for r in p["saida_esperada"]))
        for rel in rels:
            escrever(os.path.join(self.origem, rel, "001.txt") if eh_pasta(rel) else os.path.join(self.origem, rel), u"origem\n", ANTIGO)
        self.assertEqual(traduzir.preparar(self.t["id"]), 0)
        for rel in rels:
            o, d = os.path.join(self.origem, rel), self.d(rel)
            if eh_pasta(rel): o, d = os.path.join(o, "001.txt"), os.path.join(d, "001.txt")
            if not os.path.exists(d): os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy2(o, d)
        desde = time.time() - 60
        for nome, p in passos:
            ok, falta = agente.saidas_ok(p, self.c, desde)
            self.assertFalse(ok, "%s/%s" % (nome, p["nome"]))
        for rel in rels: escrever(os.path.join(self.d(rel), "001.txt") if eh_pasta(rel) else self.d(rel), u"traduzido\n")
        for nome, p in passos:
            self.assertEqual(agente.saidas_ok(p, self.c, desde), (True, None), "%s/%s" % (nome, p["nome"]))


if __name__ == "__main__":
    unittest.main()
