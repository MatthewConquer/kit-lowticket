# -*- coding: utf-8 -*-
"""O anúncio do concorrente chega inteiro na construção (construcao/anuncios.py).

O que se prova aqui: o texto vem sem corte e sem duplicata, o criativo vira arquivo a partir do base64
que já veio no payload (sem rede nenhuma), base64 quebrado não derruba o garimpo, rodar de novo não
duplica arquivo nem linha, e o ORIGEM.md passa a listar os anúncios um a um, com o texto inteiro.
"""
import base64, io, json, os, tempfile, unittest
from motor import config as _cfg
from construcao import anuncios, preparar
from garimpo import selecionar

JPEG = b"\xff\xd8\xff\xe0" + b"criativo de mentira"
B64 = base64.b64encode(JPEG).decode("ascii")
POSTER = u"data:image/jpeg;base64," + B64
CHAVES = ["anunciante", "dias", "fbid", "n", "poster", "texto", "tipo", "video"]


def ad(text, days=10, page=u"Página do Concorrente", fbid=u"111", mtype=u"image", poster=POSTER, vurl=u""):
    return {"text": text, "days": days, "page": page, "fbid": fbid, "mtype": mtype, "poster": poster, "vurl": vurl}


def ler_json(p):
    with io.open(p, encoding="utf-8") as f: return json.load(f)


class TestLimparEDeduplicar(unittest.TestCase):
    def test_limpar_normaliza_espacos_e_tira_o_corte(self):
        self.assertEqual(anuncios.limpar(u"  uma   copy\n\nquebrada  ...  "), u"uma copy quebrada")
        self.assertEqual(anuncios.limpar(u"copy cortada…"), u"copy cortada")
        self.assertEqual(anuncios.limpar(None), u"")

    def test_dedupe_mantem_um_de_cada_texto(self):
        seis_iguais = [ad(u"o mesmo texto", days=d) for d in (3, 3, 3, 3, 3, 3)]
        self.assertEqual(len(anuncios.deduplicar(seis_iguais)), 1)

    def test_dedupe_fica_com_o_de_mais_dias_no_ar(self):
        ls = anuncios.deduplicar([ad(u"texto A", days=5), ad(u"texto B", days=1), ad(u"texto A", days=40)])
        self.assertEqual([a["text"] for a in ls], [u"texto A", u"texto B"])   # a ordem do payload não muda
        self.assertEqual(ls[0]["days"], 40)

    def test_dedupe_ignora_anuncio_sem_texto(self):
        self.assertEqual(anuncios.deduplicar([ad(u""), ad(None), ad(u"   ")]), [])


class TestGravar(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def test_chaves_do_anuncio_gravado(self):
        ls = anuncios.gravar(self.d, [ad(u"copy inteira do anúncio dele", days=37, page=u"Casa X", fbid=u"908", vurl=u"https://v/1.mp4")])
        self.assertEqual(len(ls), 1)
        self.assertEqual(sorted(ls[0].keys()), CHAVES)
        self.assertEqual(ls[0], {"n": 1, "texto": u"copy inteira do anúncio dele", "dias": 37, "anunciante": u"Casa X",
                                 "fbid": u"908", "tipo": u"image", "poster": u"01-poster.jpg", "video": u"https://v/1.mp4"})
        self.assertEqual(ler_json(os.path.join(self.d, "anuncios.json")), ls)

    def test_poster_vira_arquivo_a_partir_do_base64(self):
        anuncios.gravar(self.d, [ad(u"um"), ad(u"dois")])
        with io.open(os.path.join(self.d, "anuncios", "02-poster.jpg"), "rb") as f:
            self.assertEqual(f.read(), JPEG)

    def test_base64_quebrado_ou_ausente_nao_levanta(self):
        ls = anuncios.gravar(self.d, [ad(u"quebrado", poster=u"data:image/jpeg;base64,$$$ isso não é base64 $$$"),
                                      ad(u"sem poster", poster=u""),
                                      ad(u"sem a chave nenhuma", poster=None)])
        self.assertEqual([a["poster"] for a in ls], [u"", u"", u""])
        self.assertFalse(os.path.isdir(os.path.join(self.d, "anuncios")))
        self.assertEqual(len(ler_json(os.path.join(self.d, "anuncios.json"))), 3)

    def test_gravar_de_novo_nao_duplica_arquivo_nem_linha(self):
        ads = [ad(u"um"), ad(u"dois"), ad(u"um")]
        primeira = anuncios.gravar(self.d, ads)
        segunda = anuncios.gravar(self.d, ads)
        self.assertEqual(primeira, segunda)
        self.assertEqual(len(ler_json(os.path.join(self.d, "anuncios.json"))), 2)
        self.assertEqual(sorted(os.listdir(os.path.join(self.d, "anuncios"))), ["01-poster.jpg", "02-poster.jpg"])

    def test_sem_anuncio_grava_lista_vazia(self):
        self.assertEqual(anuncios.gravar(self.d, []), [])
        self.assertEqual(ler_json(os.path.join(self.d, "anuncios.json")), [])


class TestMarkdown(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def test_texto_inteiro_numerado_com_o_arquivo_do_poster(self):
        longo = u"gancho. " * 200
        ls = anuncios.gravar(self.d, [ad(longo, days=37, page=u"Casa X", fbid=u"908"),
                                      ad(u"o segundo anúncio", mtype=u"video", vurl=u"https://v/2.mp4")])
        md = anuncios.markdown(ls)
        self.assertIn(u"## Anúncios do concorrente", md)
        self.assertIn(u"### Anúncio 1", md)
        self.assertIn(u"### Anúncio 2", md)
        self.assertIn(anuncios.limpar(longo), md)                  # o texto inteiro, sem corte
        self.assertIn(u"anuncios/01-poster.jpg", md)
        self.assertIn(u"37", md)
        self.assertIn(u"Casa X", md)
        self.assertIn(u"908", md)
        self.assertIn(u"https://v/2.mp4", md)

    def test_sem_anuncio_diz_que_nao_tem(self):
        self.assertIn(u"sem anúncio", anuncios.markdown([]))

    def test_anuncio_sem_poster_nao_cita_arquivo(self):
        ls = anuncios.gravar(self.d, [ad(u"sem imagem", poster=u"")])
        self.assertNotIn(u"anuncios/01-poster.jpg", anuncios.markdown(ls))


class TestGarimpoGuardaOAnuncioInteiro(unittest.TestCase):
    def test_candidatos_guarda_os_dicionarios_sem_duplicata(self):
        esc = {"offers": [{"d": "ex.com", "slug": "o", "titulo": u"Oferta", "status": "escalando", "score": 9,
                           "max_days": 40, "advertisers": [],
                           "ads": [ad(u"o mesmo texto", days=3) for _ in range(6)] + [ad(u"outro texto", days=9)]}]}
        com_ads = selecionar.candidatos(esc)
        ads = list(com_ads.values())[0]["anuncios"]
        self.assertEqual([a["text"] for a in ads], [u"o mesmo texto", u"outro texto"])
        self.assertEqual(ads[0]["poster"], POSTER)                 # o dicionário inteiro do payload, não só o texto


class TestPrepararLevaOsAnunciosParaAConstrucao(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.concepcao = tempfile.mkdtemp()
        with io.open(os.path.join(self.concepcao, "01-tabelas.md"), "w", encoding="utf-8") as f: f.write(u"# tabelas\n")

    def tearDown(self):
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = self._orig

    def ticket(self, **entrada):
        en = {"concepcao_dir": self.concepcao, "url_concorrente": "https://ex.com/o", "titulo": u"Oferta",
              "modelagem": {"n": 1, "headline": u"uma headline"}}
        en.update(entrada)
        t = {"id": "constr-x", "oferta": os.path.join("CONSTRUCAO", "x"), "entrada": en}
        with io.open(os.path.join(_cfg.FILA_DIR, "constr-x.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        return os.path.join(_cfg.OFERTAS_DIR, t["oferta"])

    def test_copia_o_json_e_os_posters_e_escreve_a_secao(self):
        ls = anuncios.gravar(self.concepcao, [ad(u"a copy inteira dele", days=37, fbid=u"908")])
        dest = self.ticket(anuncios_txt=anuncios.markdown(ls))
        self.assertEqual(preparar.main("constr-x"), 0)
        self.assertTrue(os.path.exists(os.path.join(dest, "00-origem", "anuncios.json")))
        self.assertTrue(os.path.exists(os.path.join(dest, "00-origem", "anuncios", "01-poster.jpg")))
        with io.open(os.path.join(dest, "ORIGEM.md"), encoding="utf-8") as f: origem = f.read()
        self.assertIn(u"### Anúncio 1", origem)
        self.assertIn(u"a copy inteira dele", origem)
        self.assertIn(u"anuncios/01-poster.jpg", origem)
        self.assertEqual(origem.count(u"## Anúncios do concorrente"), 1)

    def test_ticket_antigo_com_anuncios_txt_achatado_continua_valendo(self):
        dest = self.ticket(anuncios_txt=u"primeiro texto ||| segundo texto")
        self.assertEqual(preparar.main("constr-x"), 0)
        with io.open(os.path.join(dest, "ORIGEM.md"), encoding="utf-8") as f: origem = f.read()
        self.assertIn(u"## Anúncios do concorrente", origem)
        self.assertIn(u"primeiro texto\n\nsegundo texto", origem)


if __name__ == "__main__":
    unittest.main()
