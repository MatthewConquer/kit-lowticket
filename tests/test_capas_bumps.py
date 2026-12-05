# -*- coding: utf-8 -*-
"""A capa de order bump só dos bumps escolhidos (decisão do operador D5, 28/09/2026).

Antes, o pacote-mockups da construção fazia a capa 1:1 de todo bump de docs/05-bumps.md, e o levar-idioma traduzia as
da origem. Com a regra nova, o 05-bumps.md é a lista de candidatos (os do concorrente mais os 3 nossos) e o operador
escolhe no painel: capa para todos de saída é Codex jogado fora. A capa passou para o produzir-bumps, só dos marcados:
o passo capas-bumps monta Bumps/_capas/, o Codex gera junto com as páginas dos bumps, e construcao/capas_bumps.py leva
cada uma para Bumps/<pasta>/capa.jpg. As capas antigas (Mockups/saida e Mockups/otimizadas) ficam onde estão.

O que se prova aqui: nenhum fluxo de construção ou de tradução faz capa de bump; o produzir-bumps faz, só dos
escolhidos; a otimização, o PDF, a área de membros, a tradução, o grupo de WhatsApp e o painel acham a capa nova, nunca
confundem o pacote _capas com um bump e nunca pegam a capa antiga de outro bump só porque o número bate."""
import io, json, os, re, shutil, subprocess, sys, tempfile, time, unittest
os.environ["FILA_DIR"] = tempfile.mkdtemp(); os.environ["OFERTAS_DIR"] = tempfile.mkdtemp(); os.environ["LOGS_DIR"] = tempfile.mkdtemp()
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock
from motor import codex_cli, config as _cfg
from construcao import capas_bumps as CAP, gerar_pdfs, traduzir
from painel import dados as D, telas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(RAIZ, "construcao", "capas_bumps.py")
PDFS = os.path.join(RAIZ, "construcao", "gerar_pdfs.py")


def fluxo(nome):
    with io.open(os.path.join(RAIZ, "fluxos", nome + ".json"), encoding="utf-8") as f: return json.load(f)


def passo(nome_fluxo, nome):
    return next(p for p in fluxo(nome_fluxo)["passos"] if p["nome"] == nome)


def imagem(caminho, lado=64, cor="navy", modo="RGB", ruido=False):
    from PIL import Image
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    if ruido:                                                  # ruído não comprime: o PNG passa de 1 MB com folga
        im = Image.frombytes("RGB", (lado, lado), os.urandom(lado * lado * 3))
    else:
        im = Image.new(modo, (lado, lado), cor if modo == "RGB" else (200, 30, 30, 128))
    im.save(caminho)
    return caminho


def arquivo(caminho, conteudo=b"x"):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with io.open(caminho, "wb") as f: f.write(conteudo)
    return caminho


# ---------- os fluxos: capa de bump só no produzir-bumps ----------
class TestFluxos(unittest.TestCase):
    def test_a_traducao_nao_leva_nem_traduz_capa_de_bump(self):
        fl = fluxo("levar-idioma")
        pre = fl["preambulo"]
        self.assertNotIn(u"capas dos bônus e dos bumps", pre)
        self.assertIn(u"o material e a capa de cada order bump (fluxo produzir-bumps, só dos bumps que o operador marcar nesta oferta)", pre)
        man = passo("levar-idioma", "manifesto")["prompt"]
        self.assertNotIn(u"as capas dos order bumps de docs/05-bumps.md", man)
        self.assertIn(u"o FLUXO produzir-bumps leva o material e a capa de cada order bump que o operador marcar nesta oferta", man)
        mock_ = passo("levar-idioma", "pacote-mockups")["prompt"]
        self.assertNotIn(u"também saem em {idioma_nome}", mock_)
        self.assertIn(u"NENHUMA CAPA DE ORDER BUMP NESTE PACOTE", mock_)
        self.assertIn(u"sai da fonte e do build: não traduza, não gere", mock_)
        carga = passo("levar-idioma", "montar-pagina")["prompt"]
        self.assertNotIn(u"Mockups/otimizadas", carga)
        self.assertNotIn(u"(5)", carga)
        self.assertIn(u"(3) Depoimentos:", carga)
        self.assertIn(u"(4) Confira:", carga)

    def test_o_produzir_bumps_faz_a_capa_so_dos_escolhidos(self):
        fl = fluxo("produzir-bumps")
        nomes = [p["nome"] for p in fl["passos"]]
        # o pacote das capas antes do Codex (que gera as páginas e as capas juntas); a otimização depois dos PDFs
        self.assertLess(nomes.index("capas-bumps"), nomes.index("imagens-bumps"))
        self.assertLess(nomes.index("gerar-pdfs"), nomes.index("otimizar-capas"))
        self.assertLess(nomes.index("otimizar-capas"), nomes.index("entrega"))
        capas = passo("produzir-bumps", "capas-bumps")
        self.assertEqual(capas["tipo"], "claude")
        self.assertEqual(capas["saida_esperada"], ["Bumps/_capas/PROMPT-CODEX.txt"])
        for chave in (u"CAPAS DOS ORDER BUMPS ESCOLHIDOS, e só deles: {bumps_texto}", u"nenhuma para bump que ele não marcou",
                      u"Bumps/_capas/", u"CAPA 1:1", u"saida/<pasta do bump>.png", u"Bumps/<pasta>/capa.jpg",
                      u"Não mexa em Mockups/"):
            self.assertIn(chave, capas["prompt"], chave)
        ot = passo("produzir-bumps", "otimizar-capas")
        self.assertEqual((ot["tipo"], ot["cmd"]), ("script", ["python3", "{raiz}/construcao/capas_bumps.py", "{oferta_dir}"]))
        self.assertTrue(os.path.exists(SCRIPT))
        ent = passo("produzir-bumps", "entregavel-bumps")["prompt"]
        self.assertIn(u"com o nome exato que a lista acima dá a cada um", ent)   # a pasta casa com o SALVE COMO da capa
        self.assertIn(u"Bumps/_capas é das capas", ent)
        self.assertIn(u"Bumps/<pasta>/capa.jpg", passo("produzir-bumps", "entrega")["prompt"])
        for n in ("imagens-bumps", "conferir-bumps"):              # o operador lê na linha do tempo que as capas saem ali
            self.assertIn(u"as páginas e as capas dos order bumps", passo("produzir-bumps", n)["aviso"], n)

    def test_o_codex_dos_bumps_ja_pega_o_pacote_das_capas(self):
        """Bumps/* do imagens-bumps e do conferir-bumps inclui Bumps/_capas: as capas não precisam de passo de Codex próprio."""
        od = tempfile.mkdtemp()
        for p in ("Bumps/01-kit/PROMPT-CODEX.txt", "Bumps/_capas/PROMPT-CODEX.txt"): arquivo(os.path.join(od, p))
        self.assertEqual(passo("produzir-bumps", "imagens-bumps")["pastas"], ["Bumps/*"])
        self.assertEqual(passo("produzir-bumps", "conferir-bumps")["pastas"], ["Bumps/*"])
        self.assertIn(os.path.join(od, "Bumps", "_capas"), codex_cli.expandir(od, ["Bumps/*"]))

    def test_o_fluxo_de_exemplo_nao_poe_bump_no_pacote_de_mockups(self):
        t = next(p for p in fluxo("_exemplo")["passos"] if p["nome"] == "pacote-mockups")["prompt"]
        self.assertNotIn(u"bônus, bumps e completo", t)
        self.assertIn(u"sai no produzir-bumps, só dos escolhidos", t)


# ---------- construcao/capas_bumps.py: a otimização ----------
class TestOtimizar(unittest.TestCase):
    def setUp(self):
        self.od = tempfile.mkdtemp()
        for b in ("01-kit-de-registro", "04-diagnostico-para-switch"):
            os.makedirs(os.path.join(self.od, "Bumps", b, "saida"))
        self.saida = os.path.join(self.od, "Bumps", "_capas", "saida")

    def capa(self, b): return os.path.join(self.od, "Bumps", b, "capa.jpg")

    def test_leva_cada_capa_para_a_pasta_do_bump_em_jpg_de_menos_de_1_mb(self):
        from PIL import Image
        grande = imagem(os.path.join(self.saida, "01-kit-de-registro.png"), lado=2400, ruido=True)
        self.assertGreater(os.path.getsize(grande), 1000 * 1000)
        imagem(os.path.join(self.saida, "04-diagnostico-para-switch.png"), lado=512, modo="RGBA")
        r = CAP.otimizar(self.od)
        self.assertEqual(r, {"feitas": [self.capa("01-kit-de-registro"), self.capa("04-diagnostico-para-switch")],
                             "sem_capa": [], "sem_pasta": []})
        for b, lado in (("01-kit-de-registro", 1080), ("04-diagnostico-para-switch", 512)):
            self.assertLess(os.path.getsize(self.capa(b)), 1000 * 1000, b)
            with Image.open(self.capa(b)) as im:
                self.assertEqual((im.format, im.mode, im.size), ("JPEG", "RGB", (lado, lado)), b)   # a transparente virou opaca
        self.assertEqual(sorted(os.listdir(os.path.join(self.od, "Bumps", "01-kit-de-registro"))), ["capa.jpg", "saida"])

    def test_a_capa_pesada_perde_qualidade_antes_de_perder_tamanho(self):
        from PIL import Image
        imagem(os.path.join(self.saida, "01-kit-de-registro.png"), lado=1080, ruido=True)   # ~950 KB em JPEG 90
        with mock.patch.object(CAP, "LIMITE", 500 * 1000):
            CAP.otimizar(self.od)
        self.assertLess(os.path.getsize(self.capa("01-kit-de-registro")), 500 * 1000)
        with Image.open(self.capa("01-kit-de-registro")) as im: self.assertEqual(im.size, (1080, 1080))
        # e, se nem a qualidade mais baixa cabe, encolhe até caber
        os.remove(self.capa("01-kit-de-registro"))
        with mock.patch.object(CAP, "LIMITE", 100 * 1000):
            CAP.otimizar(self.od)
        self.assertLess(os.path.getsize(self.capa("01-kit-de-registro")), 100 * 1000)
        with Image.open(self.capa("01-kit-de-registro")) as im: self.assertLess(im.size[0], 1080)

    def test_a_transparencia_vira_fundo_branco_e_nao_preto(self):
        from PIL import Image
        imagem(os.path.join(self.saida, "01-kit-de-registro.png"), lado=64, modo="RGBA")   # (200, 30, 30) com alfa 128
        CAP.otimizar(self.od)
        with Image.open(self.capa("01-kit-de-registro")) as im: r, g, b = im.getpixel((32, 32))
        self.assertGreater(min(g, b), 120, (r, g, b))              # misturado com branco: rosado, e não o vermelho puro

    def test_rodar_de_novo_nao_refaz_a_capa_em_dia(self):
        imagem(os.path.join(self.saida, "01-kit-de-registro.png"))
        CAP.otimizar(self.od)
        velho = time.time() - 60
        os.utime(os.path.join(self.saida, "01-kit-de-registro.png"), (velho - 60, velho - 60))
        os.utime(self.capa("01-kit-de-registro"), (velho, velho))
        CAP.otimizar(self.od)
        self.assertEqual(int(os.path.getmtime(self.capa("01-kit-de-registro"))), int(velho))

    def test_bump_sem_capa_e_capa_sem_bump_sao_listados(self):
        imagem(os.path.join(self.saida, "01-kit-de-registro.png"))
        imagem(os.path.join(self.saida, "99-sobrou.png"))
        imagem(os.path.join(self.saida, "_04-diagnostico-para-switch.png"))    # reprovada na conferência: não vale
        r = CAP.otimizar(self.od)
        self.assertEqual(r["sem_capa"], ["04-diagnostico-para-switch"])
        self.assertEqual(r["sem_pasta"], ["99-sobrou.png"])
        self.assertFalse(os.path.exists(self.capa("04-diagnostico-para-switch")))

    def test_capa_com_o_nome_antigo_casa_pelo_nome_do_bump(self):
        """O agente às vezes repete o nome da construção antiga ('09-bump-1-<slug>'): casa pelo slug, se for um só."""
        imagem(os.path.join(self.saida, "09-bump-1-kit-de-registro.png"))
        r = CAP.otimizar(self.od)
        self.assertEqual((r["feitas"], r["sem_capa"], r["sem_pasta"]),
                         ([self.capa("01-kit-de-registro")], ["04-diagnostico-para-switch"], []))

    def test_as_capas_antigas_da_construcao_nao_sao_tocadas(self):
        antigas = [imagem(os.path.join(self.od, "Mockups", "otimizadas", "09-bump-1-kit-de-registro.webp")),
                   imagem(os.path.join(self.od, "Mockups", "saida", "09-bump-1-kit-de-registro.png"))]
        antes = [(os.path.getmtime(p), os.path.getsize(p)) for p in antigas]
        imagem(os.path.join(self.saida, "01-kit-de-registro.png"), cor="green")
        CAP.otimizar(self.od)
        self.assertEqual([(os.path.getmtime(p), os.path.getsize(p)) for p in antigas], antes)
        self.assertEqual(CAP.capa(self.od, "01-kit-de-registro"), self.capa("01-kit-de-registro"))

    def test_linha_de_comando(self):
        imagem(os.path.join(self.saida, "01-kit-de-registro.png"))
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, SCRIPT, self.od], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(u"capa: Bumps/01-kit-de-registro/capa.jpg", r.stdout)
        self.assertIn(u"bump sem capa: Bumps/04-diagnostico-para-switch", r.stdout)       # a entrega lista a falta
        vazio = tempfile.mkdtemp()
        self.assertEqual(subprocess.run([sys.executable, SCRIPT, vazio], capture_output=True, env=env).returncode, 1)
        self.assertEqual(subprocess.run([sys.executable, SCRIPT], capture_output=True, env=env).returncode, 2)


# ---------- quem lê a capa: construcao/capas_bumps.capa, a área de membros e o PDF ----------
class TestLeitores(unittest.TestCase):
    def setUp(self):
        self.od = tempfile.mkdtemp()

    def test_pastas_de_bump_deixam_o_pacote_das_capas_de_fora(self):
        for p in ("Bumps/01-kit/x.pdf", "Bumps/_capas/PROMPT-CODEX.txt", "Bumps/.tmp/x", "Bumps/PROMPT-CODEX.txt"):
            arquivo(os.path.join(self.od, p))
        self.assertEqual(CAP.pastas(self.od), ["01-kit"])
        self.assertEqual(CAP.pastas(tempfile.mkdtemp()), [])

    def test_a_capa_nova_vem_antes_da_antiga(self):
        nova = imagem(os.path.join(self.od, "Bumps", "01-kit", "capa.jpg"))
        imagem(os.path.join(self.od, "Mockups", "otimizadas", "09-bump-1-kit.webp"))
        self.assertEqual(CAP.capa(self.od, "01-kit"), nova)

    def test_a_capa_antiga_vale_pelo_nome_e_nunca_so_pelo_numero(self):
        """Refeito o 05-bumps.md, o bump 1 de hoje não é o bump 1 da capa antiga: a área de membros publicava a capa do
        'Kit de Registro' no 'Diagnóstico para Switch'. Pelo nome, a capa antiga serve ao mesmo bump em outro número."""
        od = os.path.join(self.od, "Mockups", "otimizadas")
        imagem(os.path.join(od, "09-bump-1-kit-de-registro.webp"))
        placas = imagem(os.path.join(od, "10-bump-2-placas-e-avisos.jpg"))
        self.assertIsNone(CAP.capa(self.od, "1-diagnostico-para-switch"))
        self.assertEqual(CAP.capa(self.od, "05-placas-e-avisos"), placas)

    def test_o_pacote_das_capas_nao_vira_pdf(self):
        imagem(os.path.join(self.od, "Bumps", "_capas", "saida", "01-kit.png"))
        imagem(os.path.join(self.od, "Bumps", "01-kit", "saida", "001.png"))
        feitos = gerar_pdfs.gerar(self.od)
        self.assertEqual([os.path.relpath(p, self.od) for p in feitos], [os.path.join("Bumps", "01-kit", "01-kit.pdf")])
        self.assertEqual([f for f in os.listdir(os.path.join(self.od, "Bumps", "_capas")) if f.endswith(".pdf")], [])

    def test_a_pagina_de_order_bump_com_o_prefixo_ob_vira_pdf(self):
        """O build.py que o agente escreve para cada oferta nomeia a pagina de order bump OBN-PP-slug.png, "OB" de
        order bump, e documenta isso no proprio cabecalho; o fluxo produzir-bumps nao dita prefixo nenhum. O
        RX_PAGINA so aceitava B\d+- (o prefixo dos BONUS), entao _paginas() devolvia lista vazia e o laco de gerar()
        pulava a pasta no `if not pags: continue`, calado. Em 24/10/2026 quatro ofertas tinham dez bumps com 166
        imagens geradas e zero PDF: o passo gerar-pdfs terminava em zero segundo, gravava ok=true e so citava o PDF do
        Entregavel, e o painel dizia "order bumps: prontos (0)" com a razao certa, porque bumps_prontos() procura PDF
        na pasta do bump e nao havia nenhum."""
        for n in ("OB1-01-como-usar.png", "OB1-02-indice.png", "OB1-03-ultima.png"):
            imagem(os.path.join(self.od, "Bumps", "01-kit", "saida", n))
        feitos = gerar_pdfs.gerar(self.od)
        self.assertEqual([os.path.relpath(p, self.od) for p in feitos],
                         [os.path.join("Bumps", "01-kit", "01-kit.pdf")])

    def test_as_paginas_do_bump_entram_em_ordem_numerica_e_nao_alfabetica(self):
        """99 antes de 100. _paginas tira o numero da pagina com (?:B\d+-)?\d+ e ordena por ele; se o prefixo nao for
        reconhecido, a chave vira o nome do arquivo inteiro e a ordem passa a ser alfabetica, que poe OB1-100 antes de
        OB1-99 e monta o PDF com as paginas trocadas. Consertar so o RX_PAGINA faz o PDF sair, na ordem errada."""
        d = os.path.join(self.od, "Bumps", "01-kit", "saida")
        for n in ("OB1-100-cem.png", "OB1-99-noventa-e-nove.png", "OB1-01-um.png"):
            imagem(os.path.join(d, n))
        self.assertEqual([os.path.basename(p) for p in gerar_pdfs._paginas(d)],
                         ["OB1-01-um.png", "OB1-99-noventa-e-nove.png", "OB1-100-cem.png"])

    def test_o_prefixo_de_bonus_continua_valendo(self):
        """Nao quebrar o que ja funcionava: o B\d+- dos bonus."""
        d = os.path.join(self.od, "Bonus", "01-guia", "saida")
        for n in ("B1-02-dois.png", "B1-01-um.png"):
            imagem(os.path.join(d, n))
        self.assertEqual([os.path.basename(p) for p in gerar_pdfs._paginas(d)],
                         ["B1-01-um.png", "B1-02-dois.png"])

    def test_a_pasta_com_imagem_e_sem_pagina_reconhecida_e_denunciada(self):
        """O que deixou o prefixo OB passar em quatro ofertas: quando _paginas() nao reconhece nada, gerar() pula a
        pasta no `if not pags: continue` e devolve a lista de PDFs feitos sem dizer o que ficou para tras, entao o
        passo (tipo: script) saia 0 e o historico gravava ok=true em zero segundo. Imagem em saida/ e nenhuma pagina
        reconhecida e sempre defeito: ou o nome esta fora da convencao, ou a convencao mudou e o leitor nao sabe.
        Vale para o Entregavel tambem, que tem exatamente a mesma falha silenciosa."""
        imagem(os.path.join(self.od, "Entregavel", "saida", "pagina-sem-numero.png"))
        imagem(os.path.join(self.od, "Bonus", "02-guia", "saida", "capa.webp"))
        imagem(os.path.join(self.od, "Bumps", "01-kit", "saida", "foto.png"))
        imagem(os.path.join(self.od, "Bumps", "01-kit", "saida", "outra.png"))
        self.assertEqual(gerar_pdfs.mudas(self.od),
                         [("Entregavel", 1), (os.path.join("Bonus", "02-guia"), 1),
                          (os.path.join("Bumps", "01-kit"), 2)])

    def test_quem_tem_pagina_reconhecida_nao_e_denunciado(self):
        imagem(os.path.join(self.od, "Bumps", "01-kit", "saida", "OB1-01-um.png"))
        imagem(os.path.join(self.od, "Bonus", "02-guia", "saida", "B2-01-um.png"))
        imagem(os.path.join(self.od, "Entregavel", "saida", "001-capa.png"))
        self.assertEqual(gerar_pdfs.mudas(self.od), [])

    def test_a_pagina_reprovada_sozinha_nao_e_denunciada(self):
        """saida/_reprovadas/ e onde a conferencia poe o que nao passou, e _paginas ja ignora pasta com _. Uma pasta
        onde TUDO foi reprovado ainda nao tem PDF por um motivo legitimo: denunciar ai seria alarme falso, e alarme
        falso e o que faz o operador desligar o alarme."""
        imagem(os.path.join(self.od, "Bumps", "01-kit", "saida", "_reprovadas", "OB1-01-um.png"))
        imagem(os.path.join(self.od, "Bumps", "01-kit", "saida", "_tmp.png"))
        self.assertEqual(gerar_pdfs.mudas(self.od), [])

    def test_o_pacote_das_capas_nunca_e_denunciado(self):
        """Bumps/_capas tem imagem em saida/ e nunca vira PDF, de proposito."""
        imagem(os.path.join(self.od, "Bumps", "_capas", "saida", "qualquer-nome.png"))
        self.assertEqual(gerar_pdfs.mudas(self.od), [])

    def test_a_linha_de_comando_falha_quando_uma_pasta_fica_muda(self):
        """O passo e "tipo": "script" no fluxo, entao quem decide ok ou falhou e o codigo de saida, e o stdout vira a
        nota do historico. Sem isso o operador so descobre a perda abrindo a pasta."""
        imagem(os.path.join(self.od, "Bumps", "01-kit", "saida", "OB1-01-um.png"))
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, PDFS, self.od], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        imagem(os.path.join(self.od, "Bumps", "02-outro", "saida", "foto-sem-numero.png"))
        r = subprocess.run([sys.executable, PDFS, self.od], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(os.path.join("Bumps", "02-outro"), r.stdout)
        self.assertIn(u"OB1-01", r.stdout)                     # diz qual e a convencao, nao so que deu errado


# ---------- a tradução e o painel ----------
class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR, D.DADOS, os.environ.get("OFERTAS_DIR"), os.environ.get("FILA_DIR"))
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, D.DADOS = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR
        self.addCleanup(self.voltar)

    def voltar(self):
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, D.DADOS, oe, fe = self._orig
        for k, v in (("OFERTAS_DIR", oe), ("FILA_DIR", fe)):
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v

    def gravar(self, t):
        with io.open(os.path.join(_cfg.FILA_DIR, t["id"] + ".json"), "w", encoding="utf-8") as f: f.write(json.dumps(t, ensure_ascii=False))
        return t


class TestTraducao(Base):
    def test_a_traducao_nao_herda_as_capas_de_bump_da_origem(self):
        """As capas otimizadas da origem estão no idioma dela e são dos bumps dela: na tradução, o grupo e a área de
        membros as tomariam como capas desta oferta. A capa de bump da tradução sai no produzir-bumps dela."""
        origem = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "oferta-x")
        arquivo(os.path.join(origem, "pagina", "index.html"), b'<html lang="pt"></html>')
        arquivo(os.path.join(origem, "Mockups", "prompts", "01-principal.txt"))
        imagem(os.path.join(origem, "Mockups", "otimizadas", "09-bump-1-kit.webp"))
        self.gravar({"id": "trad-fr-oferta-x", "oferta": os.path.join("CONSTRUCAO", "oferta-x-fr"), "fluxo": "levar-idioma",
                     "estado": "pendente", "passo": 0, "entrada": {"idioma": "fr", "origem_dir": origem, "origem_idioma": "pt"}})
        self.assertEqual(traduzir.preparar("trad-fr-oferta-x"), 0)
        dest = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "oferta-x-fr")
        self.assertTrue(os.path.exists(os.path.join(dest, "Mockups", "prompts", "01-principal.txt")))
        self.assertFalse(os.path.exists(os.path.join(dest, "Mockups", "otimizadas")))
        self.assertTrue(os.path.exists(os.path.join(origem, "Mockups", "otimizadas", "09-bump-1-kit.webp")))   # a da origem fica
        with io.open(os.path.join(dest, "IDIOMA.md"), encoding="utf-8") as f: txt = f.read()
        self.assertNotIn(u"capas dos bônus e dos bumps", txt)
        agora = txt.split(u"## O que continua em")[0]
        self.assertIn(u"Peça de order bump que veio da origem sai da fonte e do build", agora)
        depois = txt.split(u"## O que continua em")[1].split(u"## O que fica em")[0]
        self.assertIn(u"O material e a capa de cada order bump, só dos que o operador marcar nesta oferta: fluxo produzir-bumps", depois)
        self.assertIn(u"- Mockups/otimizadas/: as capas de order bump da origem", txt.split(u"## O que não veio")[1])


class TestPainel(Base):
    def html(self, tid):
        with mock.patch.object(D, "contadores", return_value={}):
            return telas.construcao(tid)

    def test_a_pagina_da_oferta_mostra_as_capas_dos_bumps_escolhidos(self):
        pasta = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "x")
        os.makedirs(os.path.join(pasta, "docs"))
        self.gravar({"id": "constr-x", "oferta": "CONSTRUCAO/x", "fluxo": "construir-oferta", "estado": "concluido", "passo": 9,
                     "entrada": {"titulo": u"Oferta X"}})
        self.assertNotIn(u"Capas dos order bumps", self.html("constr-x"))
        imagem(os.path.join(pasta, "Bumps", "_capas", "saida", "01-kit-de-registro.png"))
        h = self.html("constr-x")
        self.assertIn(u"Capas dos order bumps", h)
        self.assertIn(u"CONSTRUCAO/x/Bumps/_capas/saida/01-kit-de-registro.png", h)


if __name__ == "__main__":
    unittest.main()
