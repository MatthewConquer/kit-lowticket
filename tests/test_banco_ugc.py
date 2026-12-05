# -*- coding: utf-8 -*-
u"""O banco de UGC da casa: ler o nome, medir uma vez, filtrar sem reler."""
import io
import json
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import banco_ugc as B


def banco_falso(nomes_por_pasta, medidas=None):
    u"""Cria as pastas e os .mp4 vazios, e grava o _banco.json com as medidas dadas."""
    raiz = B.raiz()
    inv = {}
    for pasta, nomes in nomes_por_pasta.items():
        d = os.path.join(raiz, pasta)
        if not os.path.isdir(d):
            os.makedirs(d)
        for nome in nomes:
            with io.open(os.path.join(d, nome), "w", encoding="utf-8") as f:
                f.write(u"")
            p = B.partes(nome) or {}
            m = (medidas or {}).get(nome, (1080, 1920, 60.0))
            st = os.stat(os.path.join(d, nome))
            inv[nome] = {u"pasta": pasta, u"cena": p.get(u"cena"), u"sexo": p.get(u"sexo"),
                         u"faixa": p.get(u"faixa"), u"largura": m[0], u"altura": m[1],
                         u"duracao": m[2], u"mtime": int(st.st_mtime), u"tam": st.st_size}
    with io.open(os.path.join(raiz, u"_banco.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(inv, ensure_ascii=False))
    return inv


class TestNome(unittest.TestCase):
    def test_le_cena_sexo_faixa(self):
        p = B.partes(u"saude-f-30-02.mp4")
        self.assertEqual((p[u"cena"], p[u"sexo"], p[u"faixa"], p[u"n"]), (u"saude", u"f", u"30", u"02"))

    def test_le_faixa_por_palavra(self):
        self.assertEqual(B.partes(u"casa-f-adulto-07.mp4")[u"faixa"], u"adulto")

    def test_le_a_marca_do_fiverr(self):
        self.assertTrue(B.partes(u"rua-m-40-04-fiverr.mp4")[u"marca"])
        self.assertFalse(B.partes(u"rua-m-40-04.mp4")[u"marca"])

    def test_recusa_nome_fora_do_esquema(self):
        self.assertIsNone(B.partes(u"WhatsApp Video 2026.mp4"))


class BancoLimpo(unittest.TestCase):
    u"""Cada classe começa com um banco vazio só dela.

    `config.OFERTAS_DIR` é lido no import do motor.config, então mexer em os.environ depois disso não
    muda nada: sem trocar o atributo do módulo, todas as classes dividiriam uma pasta e a segunda veria
    os arquivos da primeira.
    """
    def setUp(self):
        self.ofertas_antigo = B.config.OFERTAS_DIR
        B.config.OFERTAS_DIR = tempfile.mkdtemp()

    def tearDown(self):
        B.config.OFERTAS_DIR = self.ofertas_antigo


class TestListar(BancoLimpo):
    def setUp(self):
        BancoLimpo.setUp(self)
        banco_falso(
            {u"01 - RUA E EXTERNO": [u"rua-f-jovem-02.mp4", u"rua-m-40-04-fiverr.mp4"],
             u"04 - JALECO E SAUDE": [u"saude-f-30-02.mp4"]},
            medidas={u"rua-f-jovem-02.mp4": (1080, 1920, 24.6),
                     u"rua-m-40-04-fiverr.mp4": (404, 720, 31.2),
                     u"saude-f-30-02.mp4": (1080, 1920, 60.0)})

    def test_lista_tudo_em_ordem(self):
        self.assertEqual([i[u"arquivo"] for i in B.listar()],
                         [u"rua-f-jovem-02.mp4", u"rua-m-40-04-fiverr.mp4", u"saude-f-30-02.mp4"])

    def test_filtra_por_cena_e_sexo(self):
        self.assertEqual([i[u"arquivo"] for i in B.listar(cena=u"rua", sexo=u"f")],
                         [u"rua-f-jovem-02.mp4"])

    def test_minimo_corta_os_curtos(self):
        u"""A regra que protege o lip sync: narração de 40 s só aceita UGC de 40 s para cima."""
        self.assertEqual([i[u"arquivo"] for i in B.listar(minimo_s=40.0)], [u"saude-f-30-02.mp4"])

    def test_item_traz_o_caminho_que_existe(self):
        item = B.achar(u"saude-f-30-02.mp4")
        self.assertTrue(os.path.exists(item[u"caminho"]))

    def test_achar_devolve_nada_para_quem_sumiu(self):
        self.assertIsNone(B.achar(u"saude-f-30-99.mp4"))


class TestInventario(BancoLimpo):
    def test_nao_remede_o_que_ja_esta_no_cache(self):
        u"""ffprobe nos 50 leva dezenas de segundos: medir de novo a cada tela é inaceitável."""
        banco_falso({u"05 - EM CASA": [u"casa-f-40-18.mp4"]})
        chamadas = []
        original = B._medir
        B._medir = lambda c: (chamadas.append(c), (1, 1, 1.0))[1]
        try:
            B.inventario()
        finally:
            B._medir = original
        self.assertEqual(chamadas, [])

    def test_mede_o_arquivo_novo_e_guarda(self):
        banco_falso({u"05 - EM CASA": [u"casa-f-40-18.mp4"]})
        d = os.path.join(B.raiz(), u"05 - EM CASA")
        with io.open(os.path.join(d, u"casa-m-50-05.mp4"), "w", encoding="utf-8") as f:
            f.write(u"")
        original = B._medir
        B._medir = lambda c: (720, 1280, 42.5)
        try:
            inv = B.inventario()
        finally:
            B._medir = original
        self.assertEqual(inv[u"casa-m-50-05.mp4"][u"duracao"], 42.5)
        with io.open(os.path.join(B.raiz(), u"_banco.json"), encoding="utf-8") as f:
            self.assertIn(u"casa-m-50-05.mp4", json.load(f))


class TestCacheQueEnvelhece(BancoLimpo):
    u"""O cache guarda duração e resolução. Se o arquivo mudar e o cache não perceber, o passo aprova
    um par impossível com um número velho."""
    def test_arquivo_trocado_e_remedido(self):
        u"""O operador corta um UGC de 60 s para 28 s e sobe por cima com o mesmo nome. Com o cache
        velho, conferir_par aprova 28 s de vídeo para 45 s de narração."""
        banco_falso({u"05 - EM CASA": [u"casa-f-40-18.mp4"]},
                    medidas={u"casa-f-40-18.mp4": (1080, 1920, 60.0)})
        caminho = os.path.join(B.raiz(), u"05 - EM CASA", u"casa-f-40-18.mp4")
        with io.open(caminho, "w", encoding="utf-8") as f:
            f.write(u"outro conteúdo, outro tamanho")
        original = B._medir
        B._medir = lambda c: (1080, 1920, 28.0)
        try:
            inv = B.inventario()
        finally:
            B._medir = original
        self.assertEqual(inv[u"casa-f-40-18.mp4"][u"duracao"], 28.0)


if __name__ == "__main__":
    unittest.main()
