# -*- coding: utf-8 -*-
"""Depoimento não se traduz: na tradução, o bloco da origem nunca fica na página.

A pasta da tradução nasce da cópia da origem, e a página chega com o bloco de depoimentos DELA: fotos da
ORIGEM em pagina/img/depoimento-N.webp, o mesmo nome das fotos novas. O conformar só inseria o bloco quando
a página não tinha nenhum, então o bloco herdado ficava, e o passo da página tinha trocado os nomes por
"Julien Mercier, Lille" e "Travis Boyd, Phoenix" em cima das fotos do banco (NN-fichas-de-poda -fr e -en). Só
saía certo quando o agente do montar-pagina percebia e refazia à mão.
"""
import io, json, os, shutil, subprocess, sys, tempfile, time, unittest
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
from construcao import depoimentos_pagina as DP
from construcao import conformar_pagina as CP

TEMPLATE = (u'<!doctype html>\n<html lang="pt"><head><style>:root{--white:#fff}body{margin:0}</style></head><body>\n'
            u'<section class="hero">hero</section>\n<section class="white" id="planos">planos</section>\n'
            u'<footer>fim</footer></body></html>\n')
ORIGEM = {"titulo": u"LO QUE DICEN", "subtitulo": u"", "aviso": u"",
          "itens": [{"foto": "D01.png", "nome": u"Rodrigo Lazcano", "relacao": u"Técnico, Monterrey, México",
                     "fala": u"Me ayudó con los controles del taller."}]}
NOVOS = {"titulo": u"CE QU'ILS EN DISENT", "subtitulo": u"", "aviso": u"",
         "itens": [{"foto": "D01.png", "nome": u"Pascal Guérin", "relacao": u"Technicien, Amiens, France",
                    "fala": u"Les fiches m'ont fait gagner du temps à l'atelier."}]}
AZUL, VERMELHO = (20, 40, 220), (220, 30, 30)


def gravar(p, txt):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with io.open(p, "w", encoding="utf-8") as f: f.write(txt)


def ler(p):
    with io.open(p, encoding="utf-8") as f: return f.read()


def foto(p, cor, fmt):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    Image.new("RGB", (400, 500), cor).save(p, fmt)


def cor_de(p):
    return Image.open(p).convert("RGB").getpixel((10, 10))


class Base(unittest.TestCase):
    def setUp(self):
        self.raiz = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.raiz, True)
        self.tpl = os.path.join(self.raiz, "template.html"); gravar(self.tpl, TEMPLATE)
        # a origem: página LATAM com o bloco de depoimentos dela e a foto mexicana
        self.origem = os.path.join(self.raiz, "CONSTRUCAO", "02-fichas-latam")
        foto(os.path.join(self.origem, "pagina", "img", "depoimento-1.webp"), VERMELHO, "WEBP")
        foto(os.path.join(self.origem, "pagina", "img", "estrelas.webp"), (250, 200, 0), "WEBP")
        bloco = DP.montar_html(ORIGEM, [("depoimento-1.webp", 500)], "es").replace(
            u'<span class="stars">', u'<img src="img/estrelas.webp"><span class="stars">', 1)
        gravar(os.path.join(self.origem, "pagina", "index.html"),
               u'<!doctype html>\n<html lang="es"><head><style>body{margin:0}</style></head><body>\n'
               u'<section class="hero"><img src="img/estrelas.webp">hero</section>\n'
               u'<section class="white" id="planos">planos</section>\n' + bloco + u'<footer>fim</footer></body></html>\n')
        # a tradução: cópia da página (com data, como o copytree da skill) e o passo da página inventando nomes
        self.trad = self.origem + "-fr"
        shutil.copytree(os.path.join(self.origem, "pagina"), os.path.join(self.trad, "pagina"))
        os.makedirs(os.path.join(self.trad, "Depoimentos"))
        gravar(os.path.join(self.trad, "IDIOMA.md"), u"# Idioma desta oferta\n\nTraduzida de: 02-fichas-latam (espanhol)\n"
               u"Pasta de origem: %s (só leitura, nada foi gravado lá)\n" % self.origem)
        gravar(os.path.join(self.trad, "ORIGEM.md"), u"# Origem\n\nTraduzida de: 02-fichas-latam (espanhol)\n")
        self.pagina = os.path.join(self.trad, "pagina", "index.html")
        gravar(self.pagina, ler(self.pagina).replace(u'lang="es"', u'lang="fr"').replace(u"Rodrigo Lazcano", u"Julien Mercier")
               .replace(u"Técnico, Monterrey, México", u"Technicien, Lille"))

    def novos(self, com_foto=True):
        gravar(os.path.join(self.trad, "Depoimentos", "depoimentos.json"), json.dumps(NOVOS, ensure_ascii=False))
        if com_foto: foto(os.path.join(self.trad, "Depoimentos", "saida", "D01.png"), AZUL, "PNG")

    def conformar(self):
        return CP.conformar(self.trad, self.tpl)


class TestOrigemDaTraducao(Base):
    def test_le_a_pasta_do_idioma_md_mesmo_com_comentario_depois(self):
        self.assertEqual(DP.origem_da_traducao(self.trad), self.origem)

    def test_construcao_comum_nao_e_traducao(self):
        self.assertIsNone(DP.origem_da_traducao(self.origem))

    def test_pasta_absoluta_que_nao_existe_cai_na_irma(self):
        gravar(os.path.join(self.trad, "IDIOMA.md"), u"Traduzida de: 02-fichas-latam (espanhol)\nPasta de origem: C:\\Users\\x\n")
        self.assertEqual(DP.origem_da_traducao(self.trad), self.origem)

    def test_no_origem_md_vale_a_linha_mais_nova(self):
        os.remove(os.path.join(self.trad, "IDIOMA.md"))
        gravar(os.path.join(self.trad, "ORIGEM.md"), u"Traduzida de: outra-latam (português)\n\nTraduzida de: 02-fichas-latam (espanhol)\n")
        self.assertEqual(DP.origem_da_traducao(self.trad), self.origem)


class TestConformarNaTraducao(Base):
    def test_sem_depoimentos_novos_o_bloco_da_origem_sai(self):
        """Passo conformar-pagina-html: Depoimentos/ ainda vazia, nome inventado em cima de foto mexicana não fica."""
        av = self.conformar()
        h = ler(self.pagina)
        self.assertNotIn(u'id="depoimentos"', h)
        self.assertNotIn(u"Julien Mercier", h)
        self.assertNotIn(u"depoimento-1.webp", h)
        self.assertTrue(any(u"bloco da origem retirado" in a for a in av), av)
        self.assertFalse(any(a.startswith(CP.ERRO_DEPOIMENTO) for a in av), av)

    def test_com_depoimentos_novos_o_bloco_e_refeito_com_a_foto_nova(self):
        """Passo conformar-montar-pagina: o bloco herdado (que o conformar antes deixava) vira o do depoimentos.json."""
        self.novos()
        # a foto da origem copiada com data mais nova que a D01.png não pode ser aproveitada
        velha = os.path.join(self.trad, "pagina", "img", "depoimento-1.webp")
        t = time.time() + 3600; os.utime(velha, (t, t))
        av = self.conformar()
        h = ler(self.pagina)
        self.assertIn(u"Pascal Guérin", h)
        self.assertIn(u"Technicien, Amiens, France", h)
        self.assertNotIn(u"Julien Mercier", h)
        self.assertEqual(h.count(u'id="depoimentos"'), 1)
        self.assertIn(u'src="img/depoimento-1.webp"', h)
        r, g, b = cor_de(velha)
        self.assertGreater(b, 150); self.assertLess(r, 90)   # azul da D01.png, não o vermelho da origem
        self.assertFalse(any(a.startswith(CP.ERRO_DEPOIMENTO) for a in av), av)
        self.assertEqual(DP.fotos_da_origem(self.trad, h, self.origem), [])

    def test_frances_cita_entre_aspas_francesas(self):
        self.novos(); self.conformar()
        self.assertIn(u"«\u00a0Les fiches m'ont fait gagner du temps à l'atelier.\u00a0»", ler(self.pagina).replace(u"&#x27;", u"'"))

    def test_fala_com_aspa_no_json_nao_dobra(self):
        d = json.loads(json.dumps(NOVOS)); d["itens"][0]["fala"] = u"“Les fiches m'ont aidé.”"
        h = DP.montar_html(d, [None], "en")
        self.assertIn(u"“Les fiches m'ont aidé.”", h)
        self.assertNotIn(u"““", h)

    def test_sem_a_foto_nova_o_card_fica_sem_foto_e_nao_com_a_da_origem(self):
        self.novos(com_foto=False)
        av = self.conformar()
        h = ler(self.pagina)
        self.assertIn(u"Pascal Guérin", h)
        self.assertNotIn(u"depoimento-1.webp", h)
        self.assertTrue(any(u"card sem foto" in a for a in av), av)

    def test_refazer_duas_vezes_da_a_mesma_pagina(self):
        self.novos(); self.conformar(); uma = ler(self.pagina)
        self.conformar()
        self.assertEqual(ler(self.pagina), uma)

    def test_foto_da_origem_em_outro_ponto_da_pagina_falha_o_passo(self):
        """A trava: foto de depoimento da origem na página, com qualquer nome, faz o script sair com 1."""
        self.novos()
        shutil.copy(os.path.join(self.origem, "pagina", "img", "depoimento-1.webp"), os.path.join(self.trad, "pagina", "img", "cliente.webp"))
        gravar(self.pagina, ler(self.pagina).replace(u"hero</section>", u'<img src="img/cliente.webp?v=2">hero</section>', 1))
        av = self.conformar()
        erros = [a for a in av if a.startswith(CP.ERRO_DEPOIMENTO)]
        self.assertEqual(len(erros), 1, av)
        self.assertIn(u"img/cliente.webp", erros[0])
        p = subprocess.run([sys.executable, os.path.join(RAIZ, "construcao", "conformar_pagina.py"), self.trad, "--template", self.tpl],
                           capture_output=True, text=True, cwd=RAIZ)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn(CP.ERRO_DEPOIMENTO, p.stdout)

    def test_imagem_que_a_origem_usa_fora_do_bloco_nao_e_foto_de_depoimento(self):
        """As estrelas aparecem no bloco e no hero da origem: são enfeite, não gente, e continuam no hero."""
        self.novos()
        av = self.conformar()
        self.assertIn(u'src="img/estrelas.webp"', ler(self.pagina))
        self.assertFalse(any(a.startswith(CP.ERRO_DEPOIMENTO) for a in av), av)

    def test_script_sai_com_zero_quando_esta_tudo_certo(self):
        self.novos()
        p = subprocess.run([sys.executable, os.path.join(RAIZ, "construcao", "conformar_pagina.py"), self.trad, "--template", self.tpl],
                           capture_output=True, text=True, cwd=RAIZ)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


class TestConstrucaoComumNaoMuda(Base):
    def test_bloco_que_ja_existe_fica_como_esta(self):
        """Fora da tradução o bloco existente é do operador: o conformar continua sem refazer."""
        gravar(os.path.join(self.origem, "Depoimentos", "depoimentos.json"), json.dumps(NOVOS, ensure_ascii=False))
        velha = os.path.join(self.origem, "pagina", "img", "depoimento-1.webp")
        antes = DP._hash(velha)
        av = CP.conformar(self.origem, self.tpl)
        h = ler(os.path.join(self.origem, "pagina", "index.html"))
        self.assertIn(u"Rodrigo Lazcano", h)
        self.assertNotIn(u"Pascal Guérin", h)
        self.assertEqual(DP._hash(velha), antes)
        self.assertFalse(any(u"depoimentos" in a for a in av), av)


class TestFluxoLevarIdioma(unittest.TestCase):
    def test_montar_pagina_deixa_o_bloco_para_o_conformar_que_vem_depois(self):
        with io.open(os.path.join(RAIZ, "fluxos", "levar-idioma.json"), encoding="utf-8") as f: fluxo = json.load(f)
        nomes = [p["nome"] for p in fluxo["passos"]]
        i = nomes.index("montar-pagina")
        self.assertEqual(nomes[i + 1], "conformar-montar-pagina")
        self.assertIn("{raiz}/construcao/conformar_pagina.py", fluxo["passos"][i + 1]["cmd"])
        self.assertIn(u'refaz a seção id="depoimentos"', fluxo["passos"][i]["prompt"])
        self.assertIn(u"DEPOIMENTO NÃO SE TRADUZ", fluxo["passos"][nomes.index("pagina")]["prompt"])


if __name__ == "__main__":
    unittest.main()
