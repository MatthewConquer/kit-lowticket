# -*- coding: utf-8 -*-
"""Baixar o material dos order bumps de uma oferta pelo painel (pedido do operador de 29/09/2026: "não vejo opção de
baixar o bump da oferta"). No cartão Order bumps da oferta, os bumps já produzidos aparecem com os links do PDF e da
capa, um botão "Baixar todos os bumps (.zip)" (por bump: PDF, capa.jpg e a copy do checkout em .txt no idioma da oferta,
mais a versão em pt-BR quando a oferta não é em português) e um link discreto para o zip com as páginas em imagem
(saida/, centenas de PNG: fora do zip padrão). O zip é montado num temporário em disco e enviado em blocos, só com
arquivos de dentro da pasta da oferta. E o nome e a copy de cada bump aparecem em pt-BR no cartão, com o original menor."""
import http.client, io, json, os, tempfile, threading, unittest, zipfile
from unittest import mock
from http.server import ThreadingHTTPServer
from tests.test_fila_bumps import BaseF
from tests.test_bumps_ptbr import MD_EN, PTBR_1, PTBR_2
from motor import config as _cfg
from construcao import bumps as B
from painel import dados as D, telas, servidor

SIDECAR = {"idioma": "en", "bumps": {"01-fig-tree-guides": dict(PTBR_1), "02-pear-tree-guides": dict(PTBR_2)}}


class BaseZ(BaseF):
    def pasta_x(self):
        return os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "x-latam-en")

    def pronto(self, bid, conteudo=b"%PDF-1.4 x", paginas=0):
        """Um bump produzido de verdade: o PDF (com o nome da pasta), a capa e, se pedido, páginas em saida/."""
        d = os.path.join(self.pasta_x(), "Bumps", bid)
        os.makedirs(os.path.join(d, "saida"), exist_ok=True)
        with open(os.path.join(d, bid + ".pdf"), "wb") as f: f.write(conteudo)
        with open(os.path.join(d, "capa.jpg"), "wb") as f: f.write(b"\xff\xd8jpg")
        for i in range(paginas):
            with open(os.path.join(d, "saida", "p%03d.png" % i), "wb") as f: f.write(b"\x89PNG%d" % i)
        with open(os.path.join(d, "PROMPT-CODEX.txt"), "w") as f: f.write("x")
        return d

    def nomes(self, paginas=False, t="trad-en-x-latam"):
        return [n for n, _ in servidor.arquivos_zip_bumps(D.ticket(t), paginas)]


# ---------- painel/dados.py ----------
class TestCopyTxt(BaseZ):
    def test_a_copy_no_idioma_da_oferta_um_campo_por_linha(self):
        self.oferta_en()
        b1, b2 = B.ler(self.pasta_x())
        txt = D.copy_checkout_txt(b1)
        self.assertIn(u"Order bump 1: Fig Tree Guides\nPreço: $4.90\n", txt)
        self.assertIn(u"Chamada: I WANT THE FIG TREES TOO\n", txt)
        self.assertIn(u"Parágrafo 2: Stop turning potted figs away.\n", txt)
        self.assertIn(u"Pear trees come in too.", D.copy_checkout_txt(b2))   # documento antigo: o parágrafo corrido

    def test_a_versao_em_ptbr_vem_do_sidecar(self):
        self.oferta_en(ptbr=SIDECAR)
        b1, b2 = B.com_ptbr(self.pasta_x())
        txt = D.copy_checkout_txt(b1, ptbr=True)
        self.assertIn(u"Order bump 1: Cartilha de Figueiras de Vaso\nOriginal: Fig Tree Guides\n", txt)
        self.assertIn(u"Chamada: QUERO AS FIGUEIRAS TAMBÉM\n", txt)
        self.assertIn(u"Parágrafo 1: Quarenta casos", txt)
        # só o nome traduzido não é a copy: o parágrafo corrido entra junto
        self.assertIn(u"Nome: Cartilha de Pereiras de Quintal\nPereiras de quintal também chegam.", D.copy_checkout_txt(b2, ptbr=True))

    def test_sem_traducao_nao_ha_versao_em_ptbr(self):
        self.oferta_en()
        self.assertIsNone(D.copy_checkout_txt(B.com_ptbr(self.pasta_x())[0], ptbr=True))
        self.assertIsNone(D.copy_checkout_txt(B.com_ptbr(self.pasta_x(), bumps=[{"n": 1, "nome": u"X", "ptbr": {"nome": u"Xis"}}])[0], ptbr=True))


class TestParaBaixar(BaseZ):
    def test_casa_pela_pasta_e_pelo_slug_quando_o_numero_mudou(self):
        self.oferta_en(ptbr=SIDECAR)
        self.pronto("01-fig-tree-guides"); self.pronto("05-pear-tree-guides"); self.pronto("03-de-outra-rodada")
        self.produzido("04-sem-pdf", pdf=False)
        xs = D.bumps_para_baixar(D.ticket("trad-en-x-latam"))
        self.assertEqual([x["id"] for x in xs], ["01-fig-tree-guides", "03-de-outra-rodada", "05-pear-tree-guides"])
        self.assertEqual(xs[0]["bump"]["ptbr"]["nome"], PTBR_1["nome"])
        self.assertIsNone(xs[1]["bump"])
        self.assertEqual(xs[2]["bump"]["nome"], u"Pear Tree Guides")


# ---------- painel/servidor.py: o que vai no zip ----------
class TestArquivosZip(BaseZ):
    def test_padrao_pdf_capa_e_a_copy_nos_dois_idiomas_sem_as_paginas(self):
        self.oferta_en(ptbr=SIDECAR); self.pronto("01-fig-tree-guides", paginas=3)
        d = u"Bumps-x-latam-en/01-fig-tree-guides/"
        self.assertEqual(self.nomes(), [d + "01-fig-tree-guides.pdf", d + "capa.jpg", d + "copy-do-checkout-en.txt", d + "copy-do-checkout-pt-BR.txt"])
        com = self.nomes(paginas=True)
        self.assertEqual([n for n in com if "/saida/" in n], [d + "saida/p000.png", d + "saida/p001.png", d + "saida/p002.png"])

    def test_sem_sidecar_so_a_copy_original(self):
        self.oferta_en(); self.pronto("01-fig-tree-guides")
        self.assertFalse([n for n in self.nomes() if "pt-BR" in n])

    def test_oferta_em_portugues_nao_leva_a_versao_ptbr(self):
        self.oferta_en(ptbr=SIDECAR); self.pronto("01-fig-tree-guides")
        self.gravar({"id": "constr-x-br", "oferta": "CONSTRUCAO/x-latam-en", "entrada": {"titulo": u"Figueira", "idioma": "pt"}})
        ns = self.nomes(t="constr-x-br")
        self.assertIn(u"Bumps-x-latam-en/01-fig-tree-guides/copy-do-checkout-pt.txt", ns)
        self.assertFalse([n for n in ns if "pt-BR" in n])

    def test_nada_de_fora_da_pasta_da_oferta(self):
        self.oferta_en(); d = self.pronto("01-fig-tree-guides")
        fora = os.path.join(tempfile.mkdtemp(), "segredo.png")
        with open(fora, "wb") as f: f.write(b"segredo")
        os.symlink(fora, os.path.join(d, "saida", "zz.png"))
        os.remove(os.path.join(d, "capa.jpg")); os.symlink(fora, os.path.join(d, "capa.jpg"))
        ns = self.nomes(paginas=True)
        self.assertFalse([n for n in ns if n.endswith(("zz.png", "capa.jpg"))])
        self.assertIn(u"Bumps-x-latam-en/01-fig-tree-guides/01-fig-tree-guides.pdf", ns)
        # oferta apontando para fora de OFERTAS_DIR (ou para ele mesmo), mesmo com bump produzido lá: nada
        fora_dir = tempfile.mkdtemp()
        for base in (fora_dir, _cfg.OFERTAS_DIR):
            os.makedirs(os.path.join(base, "Bumps", "01-a"))
            with open(os.path.join(base, "Bumps", "01-a", "01-a.pdf"), "wb") as f: f.write(b"%PDF")
        self.gravar({"id": "constr-fuga", "oferta": "../" + os.path.basename(fora_dir), "entrada": {"titulo": u"x"}})
        self.gravar({"id": "constr-raiz", "oferta": "", "entrada": {"titulo": u"x"}})
        self.assertTrue(D.bumps_prontos(D.pasta_oferta(D.ticket("constr-fuga"))))   # o bump de fora existe
        self.assertEqual(self.nomes(t="constr-fuga"), []); self.assertEqual(self.nomes(t="constr-raiz"), [])


# ---------- painel/servidor.py: as rotas ----------
class TestRotas(BaseZ):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(servidor.H, "_auth", lambda self: True); p.start(); self.addCleanup(p.stop)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), servidor.H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close); self.addCleanup(self.srv.shutdown)

    def get(self, caminho, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=20)
        c.request("GET", caminho, headers=headers or {}); r = c.getresponse(); corpo = r.read(); c.close()
        return r, corpo

    def test_zip_padrao_e_com_paginas(self):
        self.oferta_en(ptbr=SIDECAR); self.pronto("01-fig-tree-guides", conteudo=b"%PDF" + os.urandom(3 << 20), paginas=2)
        r, corpo = self.get("/zip-bumps/trad-en-x-latam")
        self.assertEqual(r.status, 200); self.assertEqual(r.getheader("Content-Type"), "application/zip")
        self.assertEqual(int(r.getheader("Content-Length")), len(corpo))
        self.assertIn('filename="bumps-x-latam-en.zip"', r.getheader("Content-Disposition"))
        z = zipfile.ZipFile(io.BytesIO(corpo))
        self.assertIsNone(z.testzip())
        self.assertEqual(len(z.namelist()), 4)
        self.assertIn(u"QUERO AS FIGUEIRAS", z.read(u"Bumps-x-latam-en/01-fig-tree-guides/copy-do-checkout-pt-BR.txt").decode("utf-8"))
        r, corpo = self.get("/zip-bumps/trad-en-x-latam?paginas=1")
        self.assertIn("com-paginas", r.getheader("Content-Disposition"))
        self.assertEqual(len(zipfile.ZipFile(io.BytesIO(corpo)).namelist()), 6)

    def test_sem_bump_produzido_ou_ticket_inexistente_404(self):
        self.oferta_en()
        self.assertEqual(self.get("/zip-bumps/trad-en-x-latam")[0].status, 404)
        self.assertEqual(self.get("/zip-bumps/..%2F..%2Fetc")[0].status, 404)

    def test_pdf_do_bump_vai_em_blocos_com_range(self):
        self.oferta_en(); self.pronto("01-fig-tree-guides", conteudo=b"%PDF-1.4 abcdef")
        rel = "/arq/CONSTRUCAO/x-latam-en/Bumps/01-fig-tree-guides/01-fig-tree-guides.pdf"
        r, corpo = self.get(rel)
        self.assertEqual((r.status, r.getheader("Accept-Ranges"), corpo), (200, "bytes", b"%PDF-1.4 abcdef"))
        r, corpo = self.get(rel, {"Range": "bytes=0-3"})
        self.assertEqual((r.status, corpo), (206, b"%PDF"))


# ---------- painel/telas.py: o cartão ----------
class TestCartao(BaseZ):
    def test_material_produzido_com_zip_links_e_paginas(self):
        self.oferta_en(); self.pronto("01-fig-tree-guides", paginas=2); self.pronto("02-pear-tree-guides")
        h = telas.construcao("trad-en-x-latam")
        self.assertIn(u"Material produzido (2)", h)
        self.assertIn(u'<a class="btn p" href="/zip-bumps/trad-en-x-latam">', h)
        self.assertIn(u"Baixar todos os bumps (.zip,", h)
        self.assertIn(u'href="/zip-bumps/trad-en-x-latam?paginas=1"', h)
        self.assertIn(u'href="/arq/CONSTRUCAO/x-latam-en/Bumps/01-fig-tree-guides/01-fig-tree-guides.pdf" target="_blank">PDF (', h)
        self.assertIn(u'href="/arq/CONSTRUCAO/x-latam-en/Bumps/02-pear-tree-guides/capa.jpg" download>capa</a>', h)

    def test_sem_paginas_nao_ha_o_link_das_imagens_e_sem_bump_nao_ha_secao(self):
        self.oferta_en()
        self.assertNotIn(u"Material produzido", telas.construcao("trad-en-x-latam"))
        self.pronto("01-fig-tree-guides")
        h = telas.construcao("trad-en-x-latam")
        self.assertIn(u"Material produzido (1)", h); self.assertNotIn(u"?paginas=1", h)

    def test_nome_e_copy_em_ptbr_com_o_original_menor(self):
        self.oferta_en(ptbr=SIDECAR); self.pronto("01-fig-tree-guides")
        h = telas.construcao("trad-en-x-latam")
        # na escolha e no material produzido
        self.assertEqual(h.count(u'Cartilha de Figueiras de Vaso <small style="opacity:.7;font-weight:400">(Fig Tree Guides)</small>'), 2)
        self.assertIn(u"☐ QUERO AS FIGUEIRAS TAMBÉM", h)
        self.assertIn(u'original: <div class="m" style="margin-top:4px;font-size:13px;line-height:1.4;font-weight:700">☐ I WANT THE FIG TREES TOO', h)
        self.assertIn(u"Pereiras de quintal também chegam.", h)

    def test_producao_nova_avisa_que_o_material_pode_ser_da_rodada_anterior(self):
        self.oferta_en(); self.pronto("01-fig-tree-guides")
        self.assertNotIn(u"rodada anterior", telas.construcao("trad-en-x-latam"))
        self.bump(estado="em_andamento", passo=2)
        self.assertIn(u"Uma produção nova dos order bumps está em andamento", telas.construcao("trad-en-x-latam"))
        self.bump(estado="pendente")
        self.assertIn(u"Uma produção nova dos order bumps está na fila", telas.construcao("trad-en-x-latam"))
        self.bump(estado="concluido", passo=7)
        self.assertNotIn(u"rodada anterior", telas.construcao("trad-en-x-latam"))

    def test_sem_traducao_fica_como_antes(self):
        self.oferta_en(); self.pronto("01-fig-tree-guides")
        h = telas.construcao("trad-en-x-latam")
        self.assertNotIn(u"original: ", h); self.assertNotIn(u"(Fig Tree Guides)</small>", h)
        self.assertIn(u"☐ I WANT THE FIG TREES TOO", h)


if __name__ == "__main__":
    unittest.main()
