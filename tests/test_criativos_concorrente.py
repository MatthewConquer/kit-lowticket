# -*- coding: utf-8 -*-
"""A copy dos criativos em vídeo do concorrente: top 5 por tempo no ar, um por vídeo, só a fala.

Sem rede e sem whisper: quem baixa e quem transcreve entram por parâmetro.
"""
import io, json, os, tempfile, unittest
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
from construcao import criativos_concorrente as C

# A URL e MONTADA a partir da constante do codigo de producao, nunca escrita com o host
# literal: o teste tem de exercitar o host que o `_RX_CDN` reconhece de verdade (senao
# `caminho_video` devolve a URL inteira e o teste mede outra coisa), e ao mesmo tempo nao
# pode guardar host de entrega de midia dentro de `tests/`.
CDN = "https://" + C.HOST_CDN_META + "/o1/v/t2/f2/m412/%s.mp4?efg=token&_nc_gid=x"


def ad(n, dias, video=True, texto=u"mesma legenda"):
    a = {"n": n, "texto": texto, "dias": dias, "anunciante": u"Página X", "fbid": u"fb%02d" % n, "tipo": "video"}
    a["video"] = (CDN % ("V%02d" % n)) if video else u""
    return a


class Abridor(object):
    """Um urlopen de mentira: devolve bytes e conta quem foi baixado."""

    def __init__(self, erro_em=()):
        self.baixados, self.erro_em = [], set(erro_em)

    def __call__(self, url):
        self.baixados.append(url)
        if any(e in url for e in self.erro_em): raise IOError("403 de mentira")
        corpo = b"video de mentira"

        class R(object):
            def read(self): return corpo
            def __enter__(self): return self
            def __exit__(self, *a): return False
        return R()


class Modelo(object):
    """Um WhisperModel de mentira, com a fala que a gente quiser."""

    def __init__(self, falas=None, duracao=90.0):
        self.falas = falas or [(0.0, 5.0, u"Peguei o chamado que tira o sono"),
                               (5.0, 60.0, u"E olha o que está escrito na verificação 017"),
                               (60.0, 90.0, u"O link fica aqui embaixo")]
        self.duracao, self.chamadas = duracao, []

    def transcribe(self, caminho, **kw):
        self.chamadas.append(caminho)
        seg = type("S", (), {})
        segs = []
        for ini, fim, txt in self.falas:
            s = seg(); s.start, s.end, s.text = ini, fim, txt
            segs.append(s)
        info = seg(); info.duration = self.duracao
        return segs, info


class TestCandidatos(unittest.TestCase):
    def test_pega_os_cinco_que_mais_tempo_estao_no_ar(self):
        ads = [ad(i, dias=i) for i in range(1, 13)]
        c = C.candidatos(ads)
        self.assertEqual([x["dias"] for x in c], [12, 11, 10, 9, 8])

    def test_um_por_video_mesmo_com_o_texto_igual(self):
        """A oferta real roda doze vídeos com a mesma legenda: todos são criativos diferentes."""
        ads = [ad(i, dias=30 - i) for i in range(1, 13)]
        self.assertEqual(len(C.candidatos(ads, n=12)), 12)

    def test_o_mesmo_video_em_dois_links_conta_uma_vez(self):
        a1, a2 = ad(1, dias=10), ad(1, dias=40)
        a2["video"] = a2["video"].replace("efg=token", "efg=OUTRO")
        c = C.candidatos([a1, a2])
        self.assertEqual(len(c), 1)
        self.assertEqual(c[0]["dias"], 40)

    def test_anuncio_sem_video_fica_de_fora(self):
        self.assertEqual(C.candidatos([ad(1, dias=9, video=False)]), [])

    def test_menos_de_cinco_devolve_o_que_tem(self):
        self.assertEqual(len(C.candidatos([ad(1, dias=9), ad(2, dias=3)])), 2)

    def test_caminho_do_video_ignora_a_query(self):
        self.assertEqual(C.caminho_video(CDN % "ABC"), "/o1/v/t2/f2/m412/ABC.mp4")
        self.assertEqual(C.caminho_video(""), "")
        self.assertEqual(C.caminho_video("https://outro.com/a.mp4?x=1"), "https://outro.com/a.mp4")


class TestColetar(unittest.TestCase):
    def setUp(self):
        self.od = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.od, "00-origem"))
        self.abrir, self.modelo = Abridor(), Modelo()
        self.quieto = lambda s: None

    def coletar(self, ads, **kw):
        return C.coletar(self.od, ads=ads, abrir=self.abrir, carregar=lambda: self.modelo, log=self.quieto, **kw)

    def lido(self):
        with io.open(os.path.join(self.od, "00-origem", "criativos.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_grava_a_fala_de_cada_criativo(self):
        out = self.coletar([ad(i, dias=20 - i) for i in range(1, 8)])
        self.assertEqual(len(out), 5)
        self.assertEqual([c["n"] for c in out], [1, 2, 3, 4, 5])
        self.assertEqual(len(self.lido()), 5)
        for i in range(1, 6):
            p = os.path.join(self.od, "00-origem", "criativos", "%02d-fala.txt" % i)
            self.assertTrue(os.path.exists(p), p)
        self.assertEqual(out[0]["falas"][0]["texto"], u"Peguei o chamado que tira o sono")
        self.assertEqual(out[0]["duracao"], 90.0)

    def test_o_video_nao_fica_no_disco(self):
        self.coletar([ad(1, dias=9)])
        sobra = [f for _, _, fs in os.walk(self.od) for f in fs if f.endswith(".mp4")]
        self.assertEqual(sobra, [])

    def test_a_fala_legivel_tem_tempo_e_ficha(self):
        self.coletar([ad(1, dias=33)])
        with io.open(os.path.join(self.od, "00-origem", "criativos", "01-fala.txt"), encoding="utf-8") as f:
            t = f.read()
        self.assertIn(u"33 dias no ar", t)
        self.assertIn(u"[000.0 - 005.0] Peguei o chamado", t)
        self.assertIn(u"fbid fb01", t)

    def test_rodar_de_novo_nao_baixa_de_novo(self):
        self.coletar([ad(1, dias=9)])
        n = len(self.abrir.baixados)
        self.coletar([ad(1, dias=9)])
        self.assertEqual(len(self.abrir.baixados), n)
        self.assertEqual(len(self.lido()), 1)

    def test_video_que_nao_baixa_nao_derruba_os_outros(self):
        self.abrir = Abridor(erro_em=["V01"])
        out = self.coletar([ad(1, dias=30), ad(2, dias=20)])
        self.assertEqual([c["fbid"] for c in out], [u"fb02"])
        self.assertEqual(len(self.lido()), 1)

    def test_sem_anuncio_com_video_grava_lista_vazia(self):
        self.assertEqual(self.coletar([ad(1, dias=5, video=False)]), [])
        self.assertEqual(self.lido(), [])

    def test_le_o_anuncios_json_quando_ninguem_passa_a_lista(self):
        p = os.path.join(self.od, "00-origem", "anuncios.json")
        with io.open(p, "w", encoding="utf-8") as f:
            f.write(json.dumps([ad(1, dias=12), ad(2, dias=4)], ensure_ascii=False))
        out = C.coletar(self.od, abrir=self.abrir, carregar=lambda: self.modelo, log=self.quieto)
        self.assertEqual([c["dias"] for c in out], [12, 4])

    def test_oferta_sem_anuncios_json_nao_levanta(self):
        self.assertEqual(C.coletar(self.od, abrir=self.abrir, carregar=lambda: self.modelo, log=self.quieto), [])


if __name__ == "__main__":
    unittest.main()
