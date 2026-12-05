# -*- coding: utf-8 -*-
"""O primeiro passo da tradução (construcao/traduzir.py) e o fluxo levar-idioma.json.

O que se prova aqui: a pasta nova nasce com o texto da origem e sem as imagens dela, rodar de novo não
duplica nem apaga trabalho, e o fluxo tem os passos certos, na ordem certa, sem idioma escrito na mão.
"""
import io, json, os, tempfile, unittest

os.environ["FILA_DIR"] = tempfile.mkdtemp(); os.environ["OFERTAS_DIR"] = tempfile.mkdtemp()
os.environ["LOGS_DIR"] = tempfile.mkdtemp()
import agente
from motor import config as _cfg
from construcao import idiomas as I, traduzir

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def escrever(caminho, texto):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with io.open(caminho, "w", encoding="utf-8") as f: f.write(texto)


class TestPreparar(unittest.TestCase):
    def setUp(self):
        # motor/config.py resolve as pastas na primeira importação; reisolamos por teste (ver test_servidor_funil.py)
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = tempfile.mkdtemp(), tempfile.mkdtemp()
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR
        self.origem = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "oferta-x")
        for rel, txt in (
            ("docs/02-oferta.md", u"# Oferta\nplano completo 37,90\n"),
            ("docs/08-entregavel.md", u"Primeira fase: 001, 002\nCarrossel: 002\n"),
            ("src/entregavel/conteudo.py", u"# -*- coding: utf-8 -*-\nPAGINAS = []\n"),
            ("00-origem/01-tabelas.md", u"# Tabelas\n"),
            ("pagina/index.html", u"<html lang=\"pt\"><h1>Oferta</h1></html>"),
            ("pagina/img/01-principal-960.webp", u"webp"),
            ("persona.json", u"{}"),
            ("persona.md", u"# Persona\n"),
            ("ORIGEM.md", u"# Origem\n\nConcorrente: http://x\n"),
            ("Entregavel/prompts/001-capa.txt", u"prompt da capa\n"),
            ("Entregavel/PROMPT-CODEX.txt", u"rode tudo\n"),
            ("Entregavel/saida/001-capa.png", u"png"),
            ("Entregavel/anexos/ref.png", u"png"),
            ("Mockups/prompts/01-principal.txt", u"prompt do principal\n"),
            ("Mockups/saida/01-principal.png", u"png"),
            ("Bonus/b1/prompts/001.txt", u"prompt do bonus\n"),
            ("Bonus/b1/saida/001.png", u"png"),
            ("Bonus/b1/anexos/ref.png", u"png"),
            ("Depoimentos/saida/D01.png", u"png"),
        ):
            escrever(os.path.join(self.origem, *rel.split("/")), txt)
        self.t = {"id": "trad-fr-oferta-x", "oferta": os.path.join("CONSTRUCAO", "oferta-x-fr"),
                  "fluxo": "levar-idioma", "estado": "pendente", "passo": 0,
                  "entrada": {"titulo": u"Oferta X", "idioma": "fr", "modo": "traducao",
                              "origem_id": "constr-oferta-x", "origem_dir": self.origem, "origem_idioma": "pt"}}
        self.salvar(self.t)
        self.dest = os.path.join(_cfg.OFERTAS_DIR, self.t["oferta"])

    def tearDown(self):
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = self._orig

    def salvar(self, t):
        with io.open(os.path.join(_cfg.FILA_DIR, t["id"] + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))

    def existe(self, *rel): return os.path.exists(os.path.join(self.dest, *rel))
    def ler(self, *rel):
        with io.open(os.path.join(self.dest, *rel), encoding="utf-8") as f: return f.read()

    def test_copia_o_texto_da_origem(self):
        self.assertEqual(traduzir.preparar(self.t["id"]), 0)
        for rel in (("docs", "02-oferta.md"), ("docs", "08-entregavel.md"), ("src", "entregavel", "conteudo.py"),
                    ("00-origem", "01-tabelas.md"), ("pagina", "index.html"), ("pagina", "img", "01-principal-960.webp"),
                    ("persona.json",), ("persona.md",), ("ORIGEM.md",),
                    ("Entregavel", "prompts", "001-capa.txt"), ("Entregavel", "PROMPT-CODEX.txt"),
                    ("Mockups", "prompts", "01-principal.txt"), ("Bonus", "b1", "prompts", "001.txt")):
            self.assertTrue(self.existe(*rel), "/".join(rel))
        self.assertEqual(self.ler("pagina", "index.html"), u"<html lang=\"pt\"><h1>Oferta</h1></html>")

    def test_a_conferencia_e_a_rodada_antiga_dos_bumps_da_origem_nao_vem(self):
        """O passo bumps do levar-idioma refaz o 05-bumps.md na regra de hoje; a conferência da origem, copiada, seria lida
        como a da tentativa anterior dele (o prompt manda corrigir o que ela lista)."""
        for rel, txt in (("docs/05-bumps.md", u"# Bumps da origem\n"), ("docs/05-bumps-conferencia.txt", u"REPROVADO: da origem\n"),
                         ("docs/05-bumps-rodada-anterior.md", u"# Rodada antiga\n"), ("docs/sub/05-bumps-conferencia.txt", u"x\n")):
            escrever(os.path.join(self.origem, *rel.split("/")), txt)
        self.assertEqual(traduzir.preparar(self.t["id"]), 0)
        self.assertTrue(self.existe("docs", "05-bumps.md"))
        self.assertFalse(self.existe("docs", "05-bumps-conferencia.txt"))
        self.assertFalse(self.existe("docs", "05-bumps-rodada-anterior.md"))
        self.assertTrue(self.existe("docs", "sub", "05-bumps-conferencia.txt"))      # só a raiz de docs/ é pulada
        idioma = self.ler("IDIOMA.md")
        agora = idioma.split(u"## O que continua em")[0]
        self.assertIn(u"A lista de order bumps candidatos em docs/05-bumps.md", agora)
        self.assertIn(u"A exceção é o preço dos order\nbumps, que segue a moeda e o ticket desta oferta", idioma)
        self.assertIn(u"docs/05-bumps-conferencia.txt e docs/05-bumps-rodada-anterior.md", idioma.split(u"## O que não veio")[1])

    def test_nao_traz_imagem_gerada_nem_anexo(self):
        traduzir.preparar(self.t["id"])
        for rel in (("Entregavel", "saida"), ("Entregavel", "anexos"), ("Mockups", "saida"),
                    ("Bonus", "b1", "saida"), ("Bonus", "b1", "anexos")):
            self.assertFalse(self.existe(*rel), "/".join(rel))

    def test_depoimentos_nasce_vazia(self):
        traduzir.preparar(self.t["id"])
        d = os.path.join(self.dest, "Depoimentos")
        self.assertTrue(os.path.isdir(d))
        self.assertEqual(os.listdir(d), [])

    def test_idioma_md_diz_de_onde_veio_e_para_onde_vai(self):
        traduzir.preparar(self.t["id"])
        txt = self.ler("IDIOMA.md")
        d = I.dados("fr")
        for esperado in (u"oferta-x", d["idioma_nome"], d["pais"], d["moeda"], d["locale"], d["skill"],
                         I.dados("pt")["idioma_nome"], u"Depoimentos", u"saida/"):
            self.assertIn(esperado, txt, esperado)
        self.assertIn(u"Nenhum número muda", txt)

    def test_origem_md_ganha_a_linha_e_nao_duplica(self):
        traduzir.preparar(self.t["id"])
        linha = u"Traduzida de: oferta-x (%s)" % I.dados("pt")["idioma_nome"]
        self.assertIn(u"Concorrente: http://x", self.ler("ORIGEM.md"))
        self.assertEqual(self.ler("ORIGEM.md").count(linha), 1)
        traduzir.preparar(self.t["id"])
        self.assertEqual(self.ler("ORIGEM.md").count(linha), 1)

    def test_rodar_de_novo_nao_apaga_o_que_ja_foi_traduzido(self):
        traduzir.preparar(self.t["id"])
        escrever(os.path.join(self.dest, "pagina", "index.html"), u"<html lang=\"fr\"><h1>Offre</h1></html>")
        escrever(os.path.join(self.dest, "Entregavel", "saida", "001-capa.png"), u"png novo")
        escrever(os.path.join(self.dest, "docs", "10-traducao.md"), u"# Manifesto\n")
        self.assertEqual(traduzir.preparar(self.t["id"]), 0)
        self.assertEqual(self.ler("pagina", "index.html"), u"<html lang=\"fr\"><h1>Offre</h1></html>")
        self.assertEqual(self.ler("Entregavel", "saida", "001-capa.png"), u"png novo")
        self.assertTrue(self.existe("docs", "10-traducao.md"))

    def test_sem_origem_devolve_1(self):
        self.t["entrada"]["origem_dir"] = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "nao-existe")
        self.salvar(self.t)
        self.assertEqual(traduzir.preparar(self.t["id"]), 1)
        self.t["entrada"].pop("origem_dir")
        self.salvar(self.t)
        self.assertEqual(traduzir.preparar(self.t["id"]), 1)

    def test_origem_sem_pagina_pronta_devolve_1(self):
        os.remove(os.path.join(self.origem, "pagina", "index.html"))
        self.assertEqual(traduzir.preparar(self.t["id"]), 1)

    def test_idioma_vem_da_entrada_e_cai_no_padrao_quando_falta(self):
        self.t["id"] = "trad-latam-oferta-x"; self.t["entrada"]["idioma"] = "es"
        self.t["oferta"] = os.path.join("CONSTRUCAO", "oferta-x-latam")
        self.salvar(self.t)
        self.dest = os.path.join(_cfg.OFERTAS_DIR, self.t["oferta"])
        self.assertEqual(traduzir.preparar(self.t["id"]), 0)
        self.assertIn(I.dados("es")["pais"], self.ler("IDIOMA.md"))


class TestFluxoLevarIdioma(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with io.open(os.path.join(RAIZ, "fluxos", "levar-idioma.json"), encoding="utf-8") as f:
            cls.fluxo = json.load(f)
        with io.open(os.path.join(RAIZ, "fluxos", "levar-idioma.json"), encoding="utf-8") as f: cls.bruto = f.read()
        cls.construir = agente.carregar_fluxo("construir-latam")   # alias do construir-idioma depois da Task 3

    def contexto(self, cod):
        e = dict(I.variaveis(cod), codigo=cod, origem_dir="/ofertas/CONSTRUCAO/oferta-x",
                 origem_id="constr-oferta-x", origem_idioma="pt", instrucoes="", titulo=u"Oferta X")
        return {"entrada": e, "id": "trad-x", "raiz": RAIZ, "oferta_dir": "/ofertas/CONSTRUCAO/oferta-x-fr", "agente": "agente-1"}

    def test_nome_e_ordem_dos_passos(self):
        self.assertEqual(self.fluxo["nome"], "levar-idioma")
        self.assertEqual([p["nome"] for p in self.fluxo["passos"]],
                         ["preparar-traducao", "manifesto", "bumps-checkout", "bumps", "pagina", "conformar-pagina-html", "precos-pagina",
                          "entregavel-amostras", "imagens-amostra", "pacote-mockups", "pacote-depoimentos",
                          "imagens-mockups-depoimentos", "conferir-imagens", "montar-pagina",
                          "conformar-montar-pagina", "compliance", "entrega"])

    def test_comeca_pelo_traduzir_py(self):
        p = self.fluxo["passos"][0]
        self.assertEqual(p["tipo"], "script")
        self.assertEqual(p["cmd"], ["python3", "{raiz}/construcao/traduzir.py", "{id}"])
        self.assertEqual(p["saida_esperada"], ["IDIOMA.md", "pagina/index.html"])

    def test_o_vocabulario_e_pesquisa_de_verdade_e_publica_o_glossario(self):
        """Sem web nesse passo, o agente cai no dicionario: certo na gramatica, errado no mercado."""
        p = next(x for x in self.fluxo["passos"] if x["nome"] == "manifesto")["prompt"]
        for chave in (u"{pesquisa}", u"{glossario}", u"WebSearch", u"DUAS FONTES CONCORDANDO", u"publicar_skill.py"):
            self.assertIn(chave, p, chave)
        self.assertIn(u"FORA no passo de vocabulário", self.fluxo["preambulo"])

    def test_a_fase_da_pagina_roda_os_scripts_da_skill(self):
        """Sem isto, a tipografia do idioma e a lista de risco ficam por conta do olho do agente."""
        p = next(x for x in self.fluxo["passos"] if x["nome"] == "pagina")["prompt"]
        self.assertIn(u"{skill_pagina}/scripts/extrair.py", p)
        self.assertIn(u"{skill_pagina}/scripts/aplicar.py", p)
        self.assertIn(u"{origem_dir}/pagina/index.html", p)
        self.assertIn(u"pagina/pt-{lang}.json", p)
        self.assertIn(u"{locale}", p)
        self.assertIn(u"corrija sempre no JSON", p)

    def test_compliance_marca_e_nao_escreve(self):
        p = next(x for x in self.fluxo["passos"] if x["nome"] == "compliance")
        self.assertEqual(p["saida_esperada"], ["pagina/COMPLIANCE.md"])
        self.assertIn(u"não escreve o texto legal e não substitui advogado", p["prompt"])
        self.assertIn(u"{pais}", p["prompt"])
        ordem = [x["nome"] for x in self.fluxo["passos"]]
        self.assertLess(ordem.index("montar-pagina"), ordem.index("compliance"))
        self.assertLess(ordem.index("compliance"), ordem.index("entrega"))

    def test_passos_de_script_e_de_codex_sao_copia_do_construir(self):
        velho = dict((p["nome"], p) for p in self.construir["passos"])
        for nome in ("conformar-pagina-html", "precos-pagina", "imagens-amostra",
                     "imagens-mockups-depoimentos", "conferir-imagens", "conformar-montar-pagina"):
            novo = next(p for p in self.fluxo["passos"] if p["nome"] == nome)
            self.assertEqual(novo, velho[nome], nome)

    def test_todo_passo_claude_manda_seguir_a_skill_e_a_origem(self):
        claude = [p for p in self.fluxo["passos"] if p["tipo"] == "claude"]
        self.assertEqual(len(claude), 9)
        for p in claude:
            self.assertIn(u"{skill}", p["prompt"] + self.fluxo["preambulo"], p["nome"])
            self.assertTrue(p.get("saida_esperada"), p["nome"])
        junto = self.fluxo["preambulo"] + u" ".join(p["prompt"] for p in claude)
        for chave in (u"{skill}", u"{skill_pagina}", u"{skill_entregavel}", u"{origem_dir}", u"{oferta_dir}",
                      u"{idioma_nome}", u"{pais}", u"{moeda}", u"{locale}", u"{decimal}", u"{rotulos}",
                      u"{preco_basico}", u"{preco_completo}", u"{lang}"):
            self.assertIn(chave, junto, chave)

    def test_as_fases_da_skill_sao_a_ordem(self):
        for fase in (u"inventário", u"vocabulário", u"página", u"entregáveis", u"mockups", u"carga"):
            self.assertIn(fase, self.fluxo["preambulo"], fase)

    def test_as_travas_estao_escritas(self):
        junto = self.fluxo["preambulo"] + u" ".join(p.get("prompt", "") for p in self.fluxo["passos"])
        self.assertIn(u"NENHUM NÚMERO MUDA", junto)
        self.assertIn(u"lista de risco", junto)
        self.assertIn(u"sem travessão", junto)
        self.assertIn(u"30 PÁGINAS DA PRIMEIRA FASE", junto)
        self.assertIn(u"completar-entregavel", junto)
        self.assertIn(u"DEPOIMENTO NÃO SE TRADUZ", junto)
        # copy sem travessão: o único " - " permitido é o nome da pasta do arsenal de mockups
        self.assertNotIn(u" - ", junto.replace(u"ARSENAL - Mockups", u"ARSENAL"))
        for t in (u"—", u"–"): self.assertNotIn(t, junto, t)

    def test_nenhum_idioma_escrito_na_mao(self):
        for termo in (u"espanhol", u"español", u"es-MX", u"hispano", u"LATAM", u"México", u"francês",
                      u"français", u"fr-FR", u"inglês", u"English", u"en-US", u"USD", u"EUR", u"BRL", u"R$"):
            self.assertNotIn(termo, self.bruto, termo)

    def test_preenchido_nao_deixa_chave_solta(self):
        for cod in I.CODIGOS:
            c = self.contexto(cod)
            junto = agente.preencher(self.fluxo["preambulo"], c) + u" ".join(
                agente.preencher(p.get("prompt", ""), c) for p in self.fluxo["passos"])
            d = I.dados(cod)
            self.assertIn(d["idioma_nome"], junto, cod)
            self.assertIn(d["pais"], junto, cod)
            self.assertIn(d["moeda"], junto, cod)
            for chave in (u"{idioma_nome}", u"{moeda}", u"{skill}", u"{pais}", u"{origem_dir}", u"{lang}"):
                self.assertNotIn(chave, junto, cod + " " + chave)

    def test_saida_esperada_da_pagina_segue_o_idioma(self):
        p = next(x for x in self.fluxo["passos"] if x["nome"] == "pagina")
        c = self.contexto("fr")
        self.assertIn("pagina/pt-fr.json", [agente.preencher(s, c) for s in p["saida_esperada"]])


if __name__ == "__main__":
    unittest.main()
