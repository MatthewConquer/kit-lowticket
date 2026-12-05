# -*- coding: utf-8 -*-
"""Os bumps do concorrente informados pelo operador (29/09/2026): manutencao/bumps_do_operador.py grava o que ele viu
no checkout dele, e o _bumps.json sai com "confianca": "operador"; o passo bumps, a conferência e o painel tratam isso
como o que o extrator lê, e o painel diz "informados por você".

Por que existe: a Kirvano responde 403 com o desafio do Cloudflare (macieira, videira, pomar, figueira), e o código não
passa por proteção contra robô. O operador mandou os prints: o NN-poda-de-fruteiras tem dois bumps ('+40
Cartilhas Visuais de Enxertia e Muda' e '+50 Cartilhas Visuais de Citros', R$ 12,90 cada); figueira, macieira
e videira não têm nenhum. Sem isso o fato era "inacessivel", o painel dizia "não conferido" e a conferência reprovava
qualquer bump dele no documento. Nenhum teste abre socket."""
import contextlib, io, json, os, re, shutil, subprocess, sys, tempfile, unittest
os.environ["FILA_DIR"] = tempfile.mkdtemp(); os.environ["OFERTAS_DIR"] = tempfile.mkdtemp(); os.environ["LOGS_DIR"] = tempfile.mkdtemp()
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock
import agente
from motor import config as _cfg
from construcao import bumps as B, checkout_bumps as CB, checkout_concorrente as CC
from manutencao import bumps_do_operador as BO, refazer_bumps as RB
from painel import dados as D, telas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENXERTIA = u"+40 Cartilhas Visuais de Enxertia e Muda"
CITROS = u"+50 Cartilhas Visuais de Citros"
CHAVE_ENXERTIA = u"operador:40-cartilhas-visuais-de-enxertia-e-muda"
CHAVE_CITROS = u"operador:50-cartilhas-visuais-de-citros"
COPY_ENXERTIA = (u"Aproveite e leve também: 40 fichas visuais para acertar a enxertia e a muda do pomar do cliente. "
             u"Chega de perder a safra por causa do pegamento. Adicione por apenas R$ 12,90.")
DOIS = {"bumps": [{"nome": ENXERTIA, "preco": u"R$ 12,90", "chamada": u"QUERO +40 DE ENXERTIA", "descricao": COPY_ENXERTIA},
                  {"nome": CITROS, "preco": u"R$ 12,90", "chamada": u"QUERO +50 DE CITROS"}]}


def nossos(moeda=u"R$ ", inicio=3, preco=u"9,90"):
    return u"\n## Bumps nossos\n\n" + u"".join(
        u'### ORDER BUMP %d: "%s"\n**Preço: %s%s**\n**Origem do bump: nosso**\n\nA mesma cartilha visual, para %s.\n\n'
        % (n, nome, moeda, preco, alvo) for n, (nome, alvo) in enumerate((
            (u"Cartilhas Visuais de Macieiras", u"macieiras"), (u"Cartilhas Visuais de Pereiras", u"pereiras"),
            (u"Cartilhas Visuais de Videiras", u"videiras")), inicio))


def md_com_os_dele(moeda=u"R$ ", preco=u"12,90", nossos_preco=u"9,90"):
    return (u"# 05 · Order bumps\n\n## Bumps do concorrente\n\n"
            u'### ORDER BUMP 1: "+40 Cartilhas de Enxertia"\n**Preço: %s%s**\n**Origem do bump: concorrente (%s)**\n\n'
            u"Original dele: “%s”, R$ 12,90.\n\n"
            u'### ORDER BUMP 2: "+50 Cartilhas de Citros"\n**Preço: %s%s**\n**Origem do bump: concorrente (%s)**\n\n'
            u"Original dele: “%s”, R$ 12,90.\n" % (moeda, preco, CHAVE_ENXERTIA, ENXERTIA, moeda, preco, CHAVE_CITROS, CITROS)
            ) + nossos(moeda, 3, nossos_preco)

# a copy do checkout de cada bump (regra do operador de 28/09/2026), no molde da caixa do checkout dele: o passo bumps
# escreve o bloco depois das linhas de preço e de origem, e a conferência de hoje cobra
_RX_BUMP_COM_ORIGEM = re.compile(u'(### ORDER BUMP \\d+: "([^"]+)"\n\\*\\*Preço: ([^*]+)\\*\\*\n\\*\\*Origem do bump: [^\n]*\n)')
COPY_PT = {"chamada": u"QUERO ESTE TAMBÉM", "abertura": u"Aproveite e leve também:",
           "p1": u"O mesmo formato da cartilha principal, para mais uma fruteira.",
           "p2": u"Chega de adivinhar o corte no pomar.", "fecho": u"Adicione por apenas %s."}


def com_copy(md, frases):
    """O documento com a copy do checkout em cada bump, nas frases do idioma (o preço de cada um entra no fechamento)."""
    return _RX_BUMP_COM_ORIGEM.sub(lambda m: m.group(1) + (
        u"**Copy do checkout:**\n- Chamada: %s\n- Nome: %s\n- Preço: %s\n- Abertura: %s\n- Parágrafo 1: %s\n"
        u"- Parágrafo 2: %s\n- Fechamento: %s\n\n" % (frases["chamada"], m.group(2), m.group(3), frases["abertura"],
                                                          frases["p1"], frases["p2"], frases["fecho"] % m.group(3))), md)



def md_so_nossos():
    return u"# 05 · Order bumps\n\n## Bumps do concorrente\n\nConcorrente: não conferido (HTTP 403).\n" + nossos(u"R$ ", 1)


def checkout_403(pasta):
    """O que o bumps-checkout grava quando a Kirvano responde 403: o _lista.txt com o motivo, nenhum HTML."""
    d = os.path.join(pasta, "00-origem", "checkout")
    os.makedirs(d, exist_ok=True)
    with io.open(os.path.join(d, "_lista.txt"), "w", encoding="utf-8") as f:
        f.write(u"01\thttps://pay.kirvano.com/a\t(não veio)\tHTTP 403 (Forbidden)\n"
                u"02\thttps://pay.kirvano.com/b\t(não veio)\tHTTP 403 (Forbidden)\n")


def operador(pasta, entrada):
    """O _bumps_operador.json como o script grava (sem passar pela linha de comando)."""
    d = os.path.join(pasta, "00-origem", "checkout")
    os.makedirs(d, exist_ok=True)
    e = dict(entrada, bumps=[BO._bump(b) for b in entrada.get("bumps") or []])
    with io.open(os.path.join(d, CB.OPERADOR), "w", encoding="utf-8") as f: f.write(json.dumps(BO.conteudo(e), ensure_ascii=False))


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR, D.DADOS, os.environ.get("OFERTAS_DIR"), os.environ.get("FILA_DIR"))
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR
        D.DADOS = tempfile.mkdtemp()
        self.addCleanup(self.voltar)

    def voltar(self):
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR, D.DADOS, oe, fe = self._orig
        for k, v in (("OFERTAS_DIR", oe), ("FILA_DIR", fe)):
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v

    def pasta(self, nome, md=None):
        p = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", nome)
        os.makedirs(os.path.join(p, "docs"), exist_ok=True)
        if md is not None:
            with io.open(B.caminho(p), "w", encoding="utf-8") as f: f.write(md)
        return p

    def gravar(self, t):
        t = dict({"fluxo": "construir-oferta", "estado": "concluido", "passo": 9, "prioridade": 2, "entrada": {"titulo": u"Oferta"}}, **t)
        with io.open(os.path.join(_cfg.FILA_DIR, t["id"] + ".json"), "w", encoding="utf-8") as f: f.write(json.dumps(t, ensure_ascii=False))
        return t

    def rodar(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = BO.main(list(args))
        return rc, out.getvalue()


# ---------- o fato: construcao/checkout_bumps.py ----------
class TestFato(Base):
    def test_o_que_o_operador_informou_vale_sobre_o_403(self):
        p = self.pasta("pomar"); checkout_403(p)
        self.assertEqual(CB.consolidar(p)["estado"], u"inacessivel")          # o que o código sozinho consegue
        operador(p, DOIS)
        f = CB.gravar(p)
        self.assertEqual((f["estado"], f["total"], f["fonte"], f["motivo"]), (u"ok", 2, u"operador", CB.MOTIVO_OPERADOR))
        self.assertEqual([b["chave"] for b in f["bumps"]], [CHAVE_ENXERTIA, CHAVE_CITROS])
        rede = f["bumps"][0]
        self.assertEqual((rede["nome"], rede["preco"], rede["moeda"], rede["confianca"], rede["chamada"], rede["n"], rede["ativo"]),
                         (ENXERTIA, 12.9, u"BRL", u"operador", u"QUERO +40 DE ENXERTIA", 1, True))
        self.assertEqual(rede["descricao"], COPY_ENXERTIA)
        self.assertEqual((f["bumps"][1]["chamada"], f["bumps"][1]["descricao"]), (u"QUERO +50 DE CITROS", u""))
        # o que o código viu continua no fato, para conferir: os dois links da Kirvano e o 403
        self.assertEqual(len(f["checkouts"]), 2)
        self.assertEqual(f["codigo"]["estado"], u"inacessivel")
        self.assertIn(u"HTTP 403", f["codigo"]["motivo"])
        self.assertEqual(CB.ler(p)["fonte"], u"operador")

    def test_sem_bump_conferido_pelo_operador(self):
        p = self.pasta("videira"); checkout_403(p)
        operador(p, {"sem_bump": True, "bumps": []})
        f = CB.gravar(p)
        self.assertEqual((f["estado"], f["total"], f["motivo"]), (u"sem_bump", 0, u"conferido pelo operador no checkout"))
        self.assertFalse(B.nao_conferido(f))

    def test_o_bumps_checkout_de_novo_nao_perde_o_do_operador(self):
        """O refazer-bumps e o levar-idioma rodam o bumps-checkout (--reusar) antes do passo bumps: relê o fato."""
        p = self.pasta("pomar"); checkout_403(p); operador(p, DOIS)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(CC.reusar(p, baixador=lambda url: self.fail(u"foi à rede: %s" % url)), 0)
        self.assertEqual((CB.ler(p)["estado"], CB.ler(p)["total"], CB.ler(p)["fonte"]), (u"ok", 2, u"operador"))
        self.assertIn(u"informados pelo operador a partir do checkout dele (o código leu: inacessivel", out.getvalue())

    def test_extrator_quebrado_nao_apaga_o_do_operador(self):
        p = self.pasta("pomar"); d = os.path.join(p, "00-origem", "checkout"); os.makedirs(d)
        with io.open(os.path.join(d, "01-pay.cakto.com.br.html"), "w", encoding="utf-8") as f: f.write(u"<html></html>")
        operador(p, DOIS)
        with mock.patch.dict(CB.EXTRATORES, {"cakto": mock.Mock(side_effect=KeyError("bumps"))}):
            f = CB.gravar(p)
        self.assertEqual((f["estado"], f["total"], f["codigo"]["estado"]), (u"ok", 2, u"erro_extrator"))
        with mock.patch.object(CB, "_pelo_codigo", side_effect=RuntimeError("quebrou")):
            self.assertEqual(CB.gravar(p)["fonte"], u"operador")

    def test_contagem_diferente_da_do_codigo_vira_aviso_e_o_operador_vale(self):
        p = self.pasta("x"); d = os.path.join(p, "00-origem", "checkout"); os.makedirs(d)
        for n in ("01", "02"):
            shutil.copy(os.path.join(RAIZ, "tests", "dados", "checkout", "cakto-%s.html" % n), os.path.join(d, "%s-pay.cakto.com.br.html" % n))
        operador(p, DOIS)
        f = CB.gravar(p)
        self.assertEqual(f["total"], 2)
        self.assertIn(u"o código leu 3 bump(s) no checkout salvo e você informou 2: vale o que você informou", f["avisos"])

    def test_sem_o_arquivo_do_operador_o_fato_e_o_de_sempre(self):
        p = self.pasta("x"); checkout_403(p)
        f = CB.gravar(p)
        self.assertNotIn("fonte", f)
        self.assertEqual(f["estado"], u"inacessivel")


# ---------- a tradução: o mesmo fato do concorrente ----------
class TestTraducao(Base):
    def montar(self, origem_informada=True):
        origem = self.pasta("pomar-latam"); checkout_403(origem)
        if origem_informada: operador(origem, DOIS)
        CB.gravar(origem)
        self.gravar({"id": "constr-pomar-latam", "oferta": "CONSTRUCAO/pomar-latam"})
        destino = self.pasta("pomar-latam-fr"); checkout_403(destino); CB.gravar(destino)
        self.gravar({"id": "trad-fr-pomar-latam", "oferta": "CONSTRUCAO/pomar-latam-fr", "fluxo": "levar-idioma", "origem": "constr-pomar-latam",
                     "entrada": {"idioma": "fr", "modo": "traducao", "origem_dir": "/home/agentes/ofertas/CONSTRUCAO/pomar-latam"}})
        return origem, destino

    def test_a_traducao_com_checkout_salvo_herda_o_que_o_operador_informou_na_origem(self):
        origem, destino = self.montar()
        self.assertEqual(CB.ler(destino)["estado"], u"inacessivel")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            CC.reusar(destino, baixador=lambda url: self.fail(url))
        self.assertIn(u"os bumps dele que o operador informou na origem", out.getvalue())
        f = CB.ler(destino)
        self.assertEqual((f["estado"], f["fonte"], [b["chave"] for b in f["bumps"]]), (u"ok", u"operador", [CHAVE_ENXERTIA, CHAVE_CITROS]))
        self.assertEqual(f["bumps"][0]["moeda"], u"BRL")                   # o preço é o dele; o passo bumps modela em euro

    def test_a_traducao_que_ja_tem_o_seu_fica_com_o_seu(self):
        origem, destino = self.montar()
        operador(destino, {"sem_bump": True, "bumps": []})
        with contextlib.redirect_stdout(io.StringIO()):
            CC.reusar(destino, baixador=lambda url: self.fail(url))
        self.assertEqual(CB.ler(destino)["estado"], u"sem_bump")

    def test_sem_nada_informado_na_origem_nada_muda(self):
        origem, destino = self.montar(origem_informada=False)
        with contextlib.redirect_stdout(io.StringIO()):
            CC.reusar(destino, baixador=lambda url: self.fail(url))
        self.assertIsNone(CB.ler_operador(destino))
        self.assertEqual(CB.ler(destino)["estado"], u"inacessivel")


# ---------- a conferência e o painel ----------
class TestConferencia(Base):
    def test_os_dois_dele_mais_os_tres_nossos_passam(self):
        p = self.pasta("pomar", md_com_os_dele()); checkout_403(p); operador(p, DOIS); CB.gravar(p)
        graves = [d["texto"] for d in B.divergencias(p, estrito=True, basico=u"R$ 27,90", moeda=u"BRL") if not d["aviso"]]
        self.assertEqual(graves, [])
        self.assertEqual([(b["origem"], b["chave"]) for b in B.ler(p)][:2], [(u"concorrente", CHAVE_ENXERTIA), (u"concorrente", CHAVE_CITROS)])

    def test_so_os_nossos_reprova_quando_o_operador_viu_bump_dele(self):
        p = self.pasta("pomar", md_so_nossos()); checkout_403(p)
        CB.gravar(p)
        self.assertEqual([d for d in B.divergencias(p, estrito=True) if not d["aviso"]], [])   # 403: só os nossos, passa
        operador(p, DOIS); CB.gravar(p)
        graves = u" | ".join(d["texto"] for d in B.divergencias(p, estrito=True) if not d["aviso"])
        self.assertIn(u"o checkout dele tem 2 bumps e o 05-bumps.md não usa nenhum", graves)
        self.assertIn(u"bump do concorrente fora do 05-bumps.md: “%s” (%s)" % (ENXERTIA, CHAVE_ENXERTIA), graves)

    def test_bump_dele_no_documento_reprova_quando_o_operador_disse_que_ele_nao_tem(self):
        p = self.pasta("videira", md_com_os_dele()); checkout_403(p)
        operador(p, {"sem_bump": True, "bumps": []}); CB.gravar(p)
        graves = u" | ".join(d["texto"] for d in B.divergencias(p, estrito=True) if not d["aviso"])
        self.assertIn(u"Concorrente: sem order bump no checkout (informado por você), mas o 05-bumps.md tem 2 bump(s) do concorrente", graves)

    def test_a_traducao_em_dolar_modela_o_preco_dele(self):
        """A -latam vende em dólar: o bump dele sai em US$, abaixo da metade do básico, e a conferência não cobra o R$ dele."""
        p = self.pasta("pomar-latam", md_com_os_dele(u"US$ ", u"4.90", u"3.90")); checkout_403(p); operador(p, DOIS); CB.gravar(p)
        self.assertEqual([d["texto"] for d in B.divergencias(p, estrito=True, basico=u"US$ 9.90", moeda=u"USD") if not d["aviso"]], [])


class TestPainel(Base):
    def html(self, md, entrada):
        p = self.pasta("pomar", md); checkout_403(p)
        if entrada is not None: operador(p, entrada)
        CB.gravar(p)
        self.gravar({"id": "constr-pomar", "oferta": "CONSTRUCAO/pomar", "entrada": {"titulo": u"Hardware", "modo": "persona"}})
        with mock.patch.object(D, "contadores", return_value={}):
            return telas.construcao("constr-pomar")

    def test_o_cartao_diz_informados_por_voce(self):
        h = self.html(md_com_os_dele(), DOIS)
        self.assertIn(u"Concorrente: 2 bumps ativos no checkout (kirvano, informados por você)", h)
        self.assertIn(u"Do concorrente (2 no checkout dele, informados por você)", h)
        self.assertIn(u"dele: “%s” R$ 12,90 · informado por você · “QUERO +40 DE ENXERTIA”" % ENXERTIA, h)
        self.assertNotIn(u"não conferido", h)
        self.assertNotIn(u"não bate com o checkout dele", h)
        caixas = re.findall(u'<input type="checkbox" name="bumps" value="([^"]*)"[^>]*>', h)
        self.assertEqual(len(caixas), 5)
        self.assertNotIn(u" checked", h[h.index(u"Order bumps"):h.index(u'data-tab="progresso"')])

    def test_sem_bump_informado_por_voce(self):
        h = self.html(u"# 05 · Order bumps\n\n## Bumps do concorrente\n\nO concorrente não tem order bump.\n" + nossos(u"R$ ", 1),
                      {"sem_bump": True, "bumps": []})
        self.assertIn(u"Concorrente: sem order bump no checkout (informado por você)", h)
        self.assertIn(u"Do concorrente (sem order bump no checkout dele, informado por você)", h)
        self.assertIn(u"Criados por nós (3)", h)

    def test_sem_o_operador_continua_nao_conferido(self):
        h = self.html(md_so_nossos(), None)
        self.assertIn(u"Do concorrente (não conferido)", h)
        self.assertNotIn(u"informados por você", h)


class TestFluxos(unittest.TestCase):
    def test_todo_passo_bumps_trata_o_operador_como_o_extrator(self):
        for nome in ("construir-oferta", "construir-idioma", "levar-idioma", "refazer-bumps"):
            with io.open(os.path.join(_cfg.FLUXOS_DIR, nome + ".json"), encoding="utf-8") as f: fl = json.load(f)
            t = next(p for p in fl["passos"] if p["nome"] == "bumps")["prompt"]
            self.assertIn(u'Os itens com "confianca": "operador" também valem como estão', t, nome)
            self.assertIn(u'a copy da caixa dele está em "descricao" e a chamada da caixa de seleção em "chamada"', t, nome)
            self.assertIn(u"'conferido pelo operador no checkout' é fato do mesmo jeito", t, nome)
            self.assertIn(u"extraiu por código dos checkouts dele (ou do que o operador informou deles)", t, nome)


# ---------- manutencao/bumps_do_operador.py ----------
class TestScript(Base):
    def tres(self):
        for nome in ("05-pomar-latam", "05-pomar-latam-en", "05-pomar-latam-fr", "10-figueira-latam"):
            checkout_403(self.pasta(nome))
        return [os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", n) for n in ("05-pomar-latam", "05-pomar-latam-en", "05-pomar-latam-fr")]

    def args_dois(self):
        return ["--bump", ENXERTIA, "--preco", u"R$ 12,90", "--chamada", u"QUERO +40 DE ENXERTIA", "--descricao", COPY_ENXERTIA,
                "--bump", CITROS, "--preco", u"R$ 12,90", "--chamada", u"QUERO +50 DE CITROS"]

    def test_sem_gravar_so_mostra(self):
        ps = self.tres()
        rc, out = self.rodar("05-pomar-latam", *self.args_dois())
        self.assertEqual(rc, 0, out)
        self.assertIn(u"informado: 2 bump(s) no checkout dele", out)
        self.assertIn(u"1. “%s” R$ 12,90 · chamada “QUERO +40 DE ENXERTIA”" % ENXERTIA, out)
        self.assertIn(u"sem a copy do checkout dele (--descricao)", out)                # o segundo veio sem a copy
        self.assertIn(u"com o que você informou: _bumps.json: estado ok, 2 bump(s) ativo(s)", out)
        self.assertIn(u"nada foi gravado: confira e rode de novo com --gravar", out)
        for p in ps:
            self.assertIsNone(CB.ler_operador(p))
            self.assertIsNone(CB.ler(p))

    def test_gravar_pega_a_oferta_e_as_traducoes_dela(self):
        ps = self.tres()
        rc, out = self.rodar("05-pomar-latam", *(self.args_dois() + ["--obs", u"prints de 28/09/2026", "--gravar"]))
        self.assertEqual(rc, 0, out)
        for p in ps:
            f = CB.ler(p)
            self.assertEqual((f["estado"], f["fonte"], [b["chave"] for b in f["bumps"]]), (u"ok", u"operador", [CHAVE_ENXERTIA, CHAVE_CITROS]), p)
            self.assertEqual(CB.ler_operador(p)["obs"], u"prints de 28/09/2026")
        self.assertIsNone(CB.ler_operador(os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "10-figueira-latam")))
        self.assertEqual(out.count(u"gravado: "), 3)

    def test_sem_bump(self):
        self.tres()
        rc, out = self.rodar("10-figueira", "--sem-bump", "--gravar")
        self.assertEqual(rc, 0, out)
        f = CB.ler(os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "10-figueira-latam"))
        self.assertEqual((f["estado"], f["motivo"]), (u"sem_bump", u"conferido pelo operador no checkout"))

    def test_pelo_json(self):
        ps = self.tres()
        arq = os.path.join(tempfile.mkdtemp(), "pomar.json")
        with io.open(arq, "w", encoding="utf-8") as f:
            f.write(json.dumps([{"nome": ENXERTIA, "preco": 13.0, "moeda": "BRL", "chamada": u"QUERO +40 DE ENXERTIA"}], ensure_ascii=False))
        rc, out = self.rodar(ps[0], "--json", arq, "--gravar")
        self.assertEqual(rc, 0, out)
        self.assertEqual([b["nome"] for b in CB.ler(ps[0])["bumps"]], [ENXERTIA])
        self.assertIsNone(CB.ler(ps[1]))                                     # o caminho pega só aquela pasta

    def test_de_novo_com_outro_conteudo_guarda_o_de_antes(self):
        ps = self.tres()
        self.rodar("05-pomar-latam-fr", "--sem-bump", "--gravar")
        rc, out = self.rodar("05-pomar-latam-fr", *(self.args_dois() + ["--gravar"]))
        self.assertEqual(rc, 0, out)
        d = os.path.join(ps[2], "00-origem", "checkout")
        antigos = [f for f in os.listdir(d) if f.startswith(u"_bumps_operador-")]
        self.assertEqual(len(antigos), 1)
        with io.open(os.path.join(d, antigos[0]), encoding="utf-8") as f: self.assertTrue(json.load(f)["sem_bump"])
        self.assertEqual(CB.ler(ps[2])["total"], 2)

    def test_erros_saem_com_2_e_nao_gravam(self):
        ps = self.tres()
        for args in ((u"05-pomar-latam", u"--bump", ENXERTIA, u"--preco", u"12,90", u"--gravar"),       # preço sem moeda
                     (u"05-pomar-latam", u"--bump", ENXERTIA, u"--gravar"),                             # sem preço
                     (u"05-pomar-latam", u"--preco", u"R$ 12,90", u"--gravar"),                     # campo antes do --bump
                     (u"05-pomar-latam", u"--gravar"),                                              # nada a gravar
                     (u"05-pomar-latam", u"--sem-bump", u"--bump", ENXERTIA, u"--preco", u"R$ 1", u"--gravar"),
                     (u"nao-existe", u"--sem-bump", u"--gravar"),
                     (u"05-pomar-latam", u"--apagar"),
                     (u"--sem-bump", u"--gravar")):
            rc, out = self.rodar(*args)
            self.assertEqual(rc, 2, (args, out))
        for p in ps:
            self.assertIsNone(CB.ler_operador(p))

    def test_quem_nao_e_dono_da_pasta_nao_grava(self):
        ps = self.tres()
        with mock.patch.object(BO.os, "geteuid", lambda: os.stat(ps[0]).st_uid + 1, create=True):
            rc, out = self.rodar("05-pomar-latam", "--sem-bump", "--gravar")
        self.assertEqual(rc, 2)
        self.assertIn(u"rode como o dono das pastas", out)
        self.assertIsNone(CB.ler_operador(ps[0]))

    def test_pela_linha_de_comando(self):
        ps = self.tres()
        s = subprocess.run([sys.executable, os.path.join(RAIZ, "manutencao", "bumps_do_operador.py"), "10-figueira", "--sem-bump", "--gravar"],
                           capture_output=True, text=True, encoding="utf-8", env=dict(os.environ))
        self.assertEqual(s.returncode, 0, s.stdout + s.stderr)
        self.assertIn(u"_bumps.json: estado sem_bump, 0 bump(s) ativo(s), conferido pelo operador no checkout", s.stdout)


# ---------- o refazer-bumps inteiro, com o motor de verdade e o claude de mentira ----------
class TestPontaAPonta(Base):
    """O NN-poda-de-fruteiras: a Kirvano deu 403, o operador informou os dois bumps dele. O rbump relê o checkout
    salvo sem ir à rede, o fato continua o do operador, e o documento com os dois dele mais os três nossos passa."""

    def setUp(self):
        super(TestPontaAPonta, self).setUp()
        self.prompts = []
        for alvo, kw in ((agente.drive, dict(sincronizar=lambda *a, **k: None)), (agente.time, dict(sleep=lambda *a: None)),
                         (agente.claude_cli, dict(rodar=self.claude)), (agente.telegram, dict(avisar=lambda *a, **k: None))):
            p = mock.patch.multiple(alvo, **kw); p.start(); self.addCleanup(p.stop)
        self.dir = self.pasta("pomar", md_so_nossos()); checkout_403(self.dir); CB.gravar(self.dir)
        self.gravar({"id": "constr-pomar", "oferta": "CONSTRUCAO/pomar"})
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(BO.main(["pomar", "--json", self.json(), "--gravar"]), 0)
            RB.main(["--enfileirar", "pomar"])

    def json(self):
        arq = os.path.join(tempfile.mkdtemp(), "pomar.json")
        with io.open(arq, "w", encoding="utf-8") as f: f.write(json.dumps(DOIS, ensure_ascii=False))
        return arq

    def claude(self, prompt, pasta, **k):
        self.prompts.append(prompt)
        self.fato_na_hora = CB.ler(pasta)
        with io.open(B.caminho(pasta), "w", encoding="utf-8") as f: f.write(com_copy(md_com_os_dele(), COPY_PT))
        return {"ok": True, "limite": False, "texto": u"pronto"}

    def test_o_rbump_modela_os_dois_que_o_operador_viu(self):
        agente.executar(agente.carregar("rbump-pomar"))
        t = agente.carregar("rbump-pomar")
        self.assertEqual(t["estado"], "concluido", t.get("historico"))
        self.assertEqual(len(self.prompts), 1)                              # a conferência aprovou de primeira
        self.assertEqual((self.fato_na_hora["fonte"], self.fato_na_hora["total"]), (u"operador", 2))
        with io.open(os.path.join(self.dir, B.CONFERENCIA), encoding="utf-8") as f: conf = f.read()
        self.assertIn(u"Concorrente: 2 bumps ativos no checkout (kirvano, informados por você)", conf)
        self.assertIn(u"OK: nada a corrigir.", conf)
        self.assertIn(u'"confianca": "operador"', self.prompts[0])


if __name__ == "__main__":
    unittest.main()
