# -*- coding: utf-8 -*-
u"""Arquivar uma oferta que ja esta no ar: apagar o intermediario e deixar o produto de pe.

Medido em 18/11/2026: /home/agentes/ofertas = 65 GB, dos quais CONSTRUCAO/ = 55 GB. PNG de
pagina de entregavel sao 43,7 GB em todo ofertas/, contra 0,1 GB de src/ + docs/, que e a
receita que gera esses PNG. A saida e reproduzivel, a receita e o PDF montado nao.

Esta suite nunca toca a raiz real de ofertas: toda oferta daqui nasce num tempfile.mkdtemp()
e o config.OFERTAS_DIR aponta para esse tmpdir enquanto o teste roda (mesmo padrao do
tests/test_apagar_construcao.py e do tests/test_lipsync.py).
"""
from __future__ import unicode_literals
import io
import json
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock

from motor import config as _cfg
from construcao import arquivar as A


def _escrever(caminho, n):
    d = os.path.dirname(caminho)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with io.open(caminho, "w", encoding="utf-8") as f:
        f.write("x" * n)


def _contar(pasta):
    u"""Quantos arquivos e quantos bytes ha debaixo de `pasta`, para comparar antes e depois."""
    n = b = 0
    for raiz, _, arqs in os.walk(pasta):
        for a in arqs:
            n += 1
            b += os.path.getsize(os.path.join(raiz, a))
    return n, b


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = tempfile.mkdtemp(), tempfile.mkdtemp()
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR

    def tearDown(self):
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = self._orig

    def oferta(self, nome="x", pdf=True):
        u"""Uma oferta sintetica com um arquivo de cada coisa que a feature olha."""
        p = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", nome)
        _escrever(os.path.join(p, "ENTREGA.md"), 10)
        _escrever(os.path.join(p, "meta.json"), 10)
        _escrever(os.path.join(p, "_qa.json"), 10)
        _escrever(os.path.join(p, "_qa.md"), 10)
        _escrever(os.path.join(p, "persona.md"), 10)
        _escrever(os.path.join(p, "src", "prompt.txt"), 20)
        _escrever(os.path.join(p, "docs", "estilo.md"), 20)
        _escrever(os.path.join(p, "pagina", "index.html"), 20)
        _escrever(os.path.join(p, "Entregavel", "01-bloco", "p1.png"), 1000)
        _escrever(os.path.join(p, "Entregavel", "01-bloco", "p2.png"), 2000)
        _escrever(os.path.join(p, "Entregavel", "p3.png"), 3000)
        _escrever(os.path.join(p, "Entregavel", "indice.json"), 7)
        _escrever(os.path.join(p, "Bonus", "b1.png"), 500)
        _escrever(os.path.join(p, "Mockups", "m1.png"), 700)
        _escrever(os.path.join(p, "Mockups", "escolha.json"), 7)
        _escrever(os.path.join(p, "Mockups", "leia.md"), 7)
        _escrever(os.path.join(p, "Depoimentos", "d1.jpg"), 600)
        _escrever(os.path.join(p, "Depoimentos", "d.json"), 7)
        _escrever(os.path.join(p, "Criativos", "takes", "a.MOV"), 900)
        _escrever(os.path.join(p, "Criativos", "03-x", "narracao_limpa.wav"), 400)
        _escrever(os.path.join(p, "Criativos", "03-x", "voz_crua.wav"), 300)
        _escrever(os.path.join(p, "Criativos", "03-x", "final.mp4"), 1100)
        if pdf:
            _escrever(os.path.join(p, "Entregavel", "livro.pdf"), 50)
        return p

    def plano(self, pasta):
        return {c["chave"]: c for c in A.planejar(pasta)}


class TestPlanejar(Base):
    def test_planejar_nao_apaga_nada(self):
        u"""O primeiro clique do painel chama planejar. Ele tem de ser leitura pura: a contagem de
        arquivos e de bytes da oferta e identica antes e depois."""
        p = self.oferta()
        antes = _contar(p)
        A.planejar(p)
        self.assertEqual(_contar(p), antes)

    def test_lista_as_sete_categorias(self):
        c = self.plano(self.oferta())
        self.assertEqual(sorted(c), sorted(["entregavel_png", "bonus_png", "mockups", "depoimentos",
                                            "takes", "wav", "criativos_finais"]))

    def test_peso_e_contagem_do_entregavel(self):
        c = self.plano(self.oferta())["entregavel_png"]
        self.assertEqual(c["arquivos"], 3)
        self.assertEqual(c["bytes"], 6000)

    def test_criativos_finais_nao_vem_marcado(self):
        u"""O final.mp4 e a peca que roda no anuncio: pode estar no ar agora. Sai so se o operador
        marcar a mao."""
        c = self.plano(self.oferta())
        self.assertFalse(c["criativos_finais"]["padrao"])
        for k in ("entregavel_png", "bonus_png", "mockups", "depoimentos", "takes", "wav"):
            self.assertTrue(c[k]["padrao"], k)

    def test_mockups_e_depoimentos_nao_contam_json_nem_md(self):
        c = self.plano(self.oferta())
        self.assertEqual(c["mockups"]["arquivos"], 1)
        self.assertEqual(c["depoimentos"]["arquivos"], 1)

    def test_wav_so_a_narracao_limpa(self):
        c = self.plano(self.oferta())["wav"]
        self.assertEqual(c["arquivos"], 1)
        self.assertEqual(c["bytes"], 400)

    def test_oferta_sem_png_nenhum_da_categoria_vazia_e_nao_levanta(self):
        p = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "vazia")
        _escrever(os.path.join(p, "ENTREGA.md"), 5)
        self.assertEqual(self.plano(p)["entregavel_png"]["arquivos"], 0)


class TestImpedimentoSemPdf(Base):
    u"""Oferta sem PDF montado: o PNG E o produto, nao e intermediario.

    E isto que protege as versoes traduzidas que ainda nao foram lancadas: elas tem Entregavel/
    cheio de PNG e nenhum livro montado ainda.
    """
    def test_planejar_marca_impedimento_nas_duas_categorias_de_png(self):
        c = self.plano(self.oferta(pdf=False))
        self.assertTrue(c["entregavel_png"]["impedimento"])
        self.assertTrue(c["bonus_png"]["impedimento"])
        self.assertIsNone(c["takes"]["impedimento"])

    def test_com_pdf_nao_ha_impedimento(self):
        c = self.plano(self.oferta(pdf=True))
        self.assertIsNone(c["entregavel_png"]["impedimento"])
        self.assertIsNone(c["bonus_png"]["impedimento"])

    def test_executar_recusa_a_categoria_impedida_e_os_png_ficam(self):
        p = self.oferta(pdf=False)
        png = os.path.join(p, "Entregavel", "01-bloco", "p1.png")
        bon = os.path.join(p, "Bonus", "b1.png")
        res = A.executar(p, ["entregavel_png", "bonus_png"])
        self.assertTrue(os.path.exists(png))
        self.assertTrue(os.path.exists(bon))
        self.assertEqual(res["arquivos"], 0)
        self.assertEqual(sorted(x["chave"] for x in res["recusadas"]), ["bonus_png", "entregavel_png"])

    def test_impedimento_nao_impede_as_outras_categorias(self):
        p = self.oferta(pdf=False)
        A.executar(p, ["entregavel_png", "takes"])
        self.assertTrue(os.path.exists(os.path.join(p, "Entregavel", "01-bloco", "p1.png")))
        self.assertFalse(os.path.exists(os.path.join(p, "Criativos", "takes", "a.MOV")))


class TestExecutar(Base):
    def test_apaga_so_a_categoria_pedida(self):
        p = self.oferta()
        A.executar(p, ["takes"])
        self.assertFalse(os.path.exists(os.path.join(p, "Criativos", "takes", "a.MOV")))
        self.assertTrue(os.path.exists(os.path.join(p, "Entregavel", "01-bloco", "p1.png")))
        self.assertTrue(os.path.exists(os.path.join(p, "Criativos", "03-x", "final.mp4")))

    def test_devolve_o_que_saiu_com_contagem_e_bytes(self):
        res = A.executar(self.oferta(), ["entregavel_png"])
        self.assertEqual(res["arquivos"], 3)
        self.assertEqual(res["bytes"], 6000)
        self.assertEqual([x["chave"] for x in res["categorias"]], ["entregavel_png"])
        self.assertEqual(res["categorias"][0]["arquivos"], 3)

    def test_o_pdf_sobrevive_ao_arquivamento_do_entregavel(self):
        u"""O livro montado e o produto. Ele mora dentro de Entregavel/, do lado dos PNG."""
        p = self.oferta()
        A.executar(p, ["entregavel_png"])
        self.assertTrue(os.path.exists(os.path.join(p, "Entregavel", "livro.pdf")))

    def test_todas_as_chaves_e_a_receita_continua_de_pe(self):
        u"""src/ + docs/ sao 0,1 GB e geram 26 GB de PNG: sem eles nao ha como regerar nada."""
        p = self.oferta()
        A.executar(p, [c["chave"] for c in A.planejar(p)])
        for rel in ("ENTREGA.md", "meta.json", "_qa.json", "_qa.md", "persona.md",
                    os.path.join("src", "prompt.txt"), os.path.join("docs", "estilo.md"),
                    os.path.join("pagina", "index.html"), os.path.join("Entregavel", "livro.pdf")):
            self.assertTrue(os.path.exists(os.path.join(p, rel)), rel)

    def test_todas_as_chaves_levam_mesmo_o_final_mp4(self):
        p = self.oferta()
        A.executar(p, [c["chave"] for c in A.planejar(p)])
        self.assertFalse(os.path.exists(os.path.join(p, "Criativos", "03-x", "final.mp4")))
        self.assertTrue(os.path.exists(os.path.join(p, "Criativos", "03-x", "voz_crua.wav")))

    def test_chave_desconhecida_e_ignorada_e_nao_apaga_nada(self):
        p = self.oferta()
        antes = _contar(p)
        res = A.executar(p, ["entregavel_pdf", "apagar_tudo", ""])
        self.assertEqual(res["arquivos"], 0)
        self.assertEqual(_contar(p)[0], antes[0] + 1)          # so o _arquivado.json novo
        self.assertTrue(os.path.exists(os.path.join(p, "Entregavel", "livro.pdf")))

    def test_lista_de_chaves_vazia_nao_apaga_nada(self):
        p = self.oferta()
        n = _contar(p)[0]
        A.executar(p, [])
        self.assertEqual(_contar(p)[0], n + 1)


class TestManifesto(Base):
    def test_escreve_o_manifesto_na_raiz_da_oferta(self):
        p = self.oferta()
        A.executar(p, ["takes"])
        with io.open(os.path.join(p, A.MANIFESTO), encoding="utf-8") as f:
            m = json.load(f)
        self.assertEqual(len(m["passadas"]), 1)
        self.assertTrue(m["passadas"][0]["quando"])
        self.assertEqual(m["passadas"][0]["categorias"][0]["chave"], "takes")
        self.assertEqual(m["passadas"][0]["bytes"], 900)

    def test_arquivar_duas_vezes_nao_levanta_e_o_manifesto_fica_com_duas_entradas(self):
        u"""A segunda passada acha zero arquivo; isso e normal, nao e erro."""
        p = self.oferta()
        A.executar(p, ["takes"])
        res = A.executar(p, ["takes"])
        self.assertEqual(res["arquivos"], 0)
        with io.open(os.path.join(p, A.MANIFESTO), encoding="utf-8") as f:
            m = json.load(f)
        self.assertEqual(len(m["passadas"]), 2)

    def test_o_manifesto_nao_e_apagado_por_uma_passada_seguinte(self):
        p = self.oferta()
        A.executar(p, ["takes"])
        A.executar(p, [c["chave"] for c in A.planejar(p)])
        self.assertTrue(os.path.exists(os.path.join(p, A.MANIFESTO)))


class TestTravaDaRaiz(Base):
    u"""Trava 1: nada fora de config.OFERTAS_DIR, com realpath antes de comparar."""

    def test_caminho_fora_da_raiz_levanta_e_nao_apaga_nada(self):
        fora = tempfile.mkdtemp()
        alvo = os.path.join(fora, "importante.txt")
        _escrever(alvo, 20)
        _escrever(os.path.join(fora, "ENTREGA.md"), 5)         # parece oferta, mas nao esta na raiz
        _escrever(os.path.join(fora, "Criativos", "takes", "a.MOV"), 900)
        with self.assertRaises(A.Recusado):
            A.executar(fora, ["takes"])
        self.assertTrue(os.path.exists(alvo))
        self.assertTrue(os.path.exists(os.path.join(fora, "Criativos", "takes", "a.MOV")))

    def test_pontinhos_nao_passam(self):
        u"""O caminho comeca com a raiz certa e sai dela por '..': so o realpath pega isso."""
        fora = tempfile.mkdtemp()
        _escrever(os.path.join(fora, "ENTREGA.md"), 5)
        _escrever(os.path.join(fora, "Criativos", "takes", "a.MOV"), 900)
        disfarce = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "..", "..",
                                os.path.basename(fora))
        with self.assertRaises(A.Recusado):
            A.executar(disfarce, ["takes"])
        self.assertTrue(os.path.exists(os.path.join(fora, "Criativos", "takes", "a.MOV")))

    def test_a_propria_raiz_de_ofertas_e_recusada(self):
        u"""Uma oferta e uma pasta DENTRO da raiz. Aceitar a raiz seria aceitar todas de uma vez."""
        _escrever(os.path.join(_cfg.OFERTAS_DIR, "ENTREGA.md"), 5)
        _escrever(os.path.join(_cfg.OFERTAS_DIR, "Criativos", "takes", "a.MOV"), 900)
        with self.assertRaises(A.Recusado):
            A.executar(_cfg.OFERTAS_DIR, ["takes"])
        self.assertTrue(os.path.exists(os.path.join(_cfg.OFERTAS_DIR, "Criativos", "takes", "a.MOV")))


class TestTravaDeOferta(Base):
    u"""Trava 2: pasta vazia ou caminho errado nao e oferta."""

    def test_pasta_sem_nada_que_pareca_oferta_levanta(self):
        p = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "nao-e-oferta")
        _escrever(os.path.join(p, "Criativos", "takes", "a.MOV"), 900)
        with self.assertRaises(A.Recusado):
            A.executar(p, ["takes"])
        self.assertTrue(os.path.exists(os.path.join(p, "Criativos", "takes", "a.MOV")))

    def test_pasta_que_nao_existe_levanta(self):
        with self.assertRaises(A.Recusado):
            A.executar(os.path.join(_cfg.OFERTAS_DIR, "nao-nasceu"), ["takes"])

    def test_basta_um_dos_tres_sinais(self):
        for sinal in ("ENTREGA.md", "meta.json", os.path.join("src", "p.txt")):
            p = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "s-" + sinal.replace(os.sep, "-"))
            _escrever(os.path.join(p, sinal), 5)
            _escrever(os.path.join(p, "Criativos", "takes", "a.MOV"), 900)
            A.executar(p, ["takes"])
            self.assertFalse(os.path.exists(os.path.join(p, "Criativos", "takes", "a.MOV")), sinal)


class TestPainel(Base):
    def ticket(self, tid="constr-x", oferta="CONSTRUCAO/x", estado="concluido", pdf=True):
        t = {"id": tid, "oferta": oferta, "fluxo": "construir-idioma", "estado": estado, "passo": 3,
             "entrada": {"titulo": "Oferta X"}}
        with io.open(os.path.join(_cfg.FILA_DIR, tid + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        return t, self.oferta(nome=oferta.split("/")[-1], pdf=pdf)

    def html(self, arquivar="", **kv):
        from painel import dados as D, telas
        self.ticket(**kv)
        with mock.patch.object(D, "contadores", return_value={}):
            return telas.construcao("constr-x", arquivar=arquivar)

    def form(self, **kv):
        d = {"acao": ["arquivar"], "id": ["constr-x"]}
        for k, v in kv.items():
            d[k] = v if isinstance(v, list) else [v]
        return d

    def test_o_primeiro_clique_e_um_link_que_so_mostra(self):
        h = self.html()
        self.assertIn("?arquivar=1", h)
        self.assertNotIn('value="arquivar"', h)

    def test_o_plano_mostra_as_caixas_o_peso_e_o_padrao(self):
        h = self.html(arquivar="1")
        self.assertIn('value="arquivar"', h)
        self.assertIn('name="chave" value="entregavel_png"', h)
        self.assertIn('data-palavra="ARQUIVAR"', h)
        self.assertIn("6,0 kB", h)

    def test_a_categoria_impedida_vem_desabilitada_com_o_motivo(self):
        h = self.html(arquivar="1", pdf=False)
        self.assertIn("disabled", h)
        self.assertIn("PDF", h)

    def test_sem_a_palavra_a_acao_nao_apaga(self):
        from painel import servidor
        _, p = self.ticket()
        self.assertIn("ARQUIVAR", servidor.acao(self.form(chave="takes")))
        self.assertTrue(os.path.exists(os.path.join(p, "Criativos", "takes", "a.MOV")))

    def test_com_a_palavra_apaga_so_as_marcadas(self):
        from painel import servidor
        _, p = self.ticket()
        f = self.form(palavra="arquivar", chave=["takes"])
        with mock.patch("painel.servidor.telegram.avisar"):
            self.assertIsNone(servidor.acao(f))
        self.assertFalse(os.path.exists(os.path.join(p, "Criativos", "takes", "a.MOV")))
        self.assertTrue(os.path.exists(os.path.join(p, "Entregavel", "01-bloco", "p1.png")))
        self.assertIn("takes", f["_aviso"][0])

    def test_sem_categoria_marcada_a_acao_reclama(self):
        from painel import servidor
        _, p = self.ticket()
        n = _contar(p)[0]
        self.assertTrue(servidor.acao(self.form(palavra="ARQUIVAR")))
        self.assertEqual(_contar(p)[0], n)

    def test_ticket_que_nao_existe(self):
        from painel import servidor
        self.assertTrue(servidor.acao({"acao": ["arquivar"], "id": ["constr-nao-existe"],
                                       "palavra": ["ARQUIVAR"], "chave": ["takes"]}))


if __name__ == "__main__":
    unittest.main()
