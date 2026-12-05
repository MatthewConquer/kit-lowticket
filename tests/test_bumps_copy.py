# -*- coding: utf-8 -*-
"""A copy do checkout de cada order bump (regra do operador de 28/09/2026, R1): todo bump gerado, o do concorrente
modelado e o nosso, sai com a copy que o comprador lê na caixa do bump, no molde da caixa do checkout dele que o
operador mostrou: a chamada da caixa de seleção ('QUERO +40 DE ENXERTIA'), o nome, o preço, a abertura ('Aproveite e
leve também:'), dois parágrafos curtos (o que é e cobre, a dor que tira) e o fechamento ('Adicione por apenas
<preço>.'), no idioma da oferta. O passo bumps dos quatro fluxos pede o bloco, e construcao/bumps.py --conferir
cobra (--idioma liga): o que falta volta ao agente uma vez, e depois o fluxo segue com o aviso. Nenhum teste abre
socket nem chama o Claude."""
import contextlib, io, json, os, subprocess, sys, tempfile, unittest
os.environ["FILA_DIR"] = tempfile.mkdtemp(); os.environ["OFERTAS_DIR"] = tempfile.mkdtemp(); os.environ["LOGS_DIR"] = tempfile.mkdtemp()
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from construcao import bumps as B
from manutencao import bumps_do_operador as BO

PT = {"chamada": u"QUERO +40 DE MACIEIRAS", "abertura": u"Aproveite e leve também:",
      "p1": u"Mais 40 cartilhas visuais de macieiras, no mesmo formato do principal.",
      "p2": u"Chega de adivinhar o corte no pomar.", "fecho": u"Adicione por apenas %s."}
FR = {"chamada": u"JE VEUX +40 FICHES", "abertura": u"Profitez-en et emportez aussi :",
      "p1": u"40 fiches visuelles de plus, dans le même format que le principal.",
      "p2": u"Fini de deviner la panne sur l'établi.", "fecho": u"Ajoutez-le pour seulement %s."}
NOMES = (u"Cartilhas Visuais de Macieiras", u"Cartilhas Visuais de Pereiras", u"Cartilhas Visuais de Videiras")


def bloco(nome, preco, f, **troca):
    campos = [(u"Chamada", f["chamada"]), (u"Nome", nome), (u"Preço", preco), (u"Abertura", f["abertura"]),
              (u"Parágrafo 1", f["p1"]), (u"Parágrafo 2", f["p2"]), (u"Fechamento", f["fecho"] % preco)]
    campos = [(r, troca.get(r, v)) for r, v in campos if troca.get(r, v) is not None]
    return u"**Copy do checkout:**\n" + u"".join(u"- %s: %s\n" % c for c in campos) + u"\n"


def md(f=PT, preco=u"R$ 9,90", copy=True, **troca):
    """Três nossos (o concorrente sem bump); `troca` muda um campo da copy do bump 1 (None tira o campo)."""
    out = u"# 05 · Order bumps\n\n## Bumps do concorrente\n\nSem order bump no checkout dele.\n\n## Bumps nossos\n\n"
    for n, nome in enumerate(NOMES, 1):
        out += u'### ORDER BUMP %d: "%s"\n**Preço: %s**\n**Origem do bump: nosso**\n' % (n, nome, preco)
        if copy: out += bloco(nome, preco, f, **(troca if n == 1 else {}))
        out += u"\nDescrição interna do bump %d.\n\n**Objeção que resolve:** tempo.\n\n" % n
    return out


class Base(unittest.TestCase):
    def pasta(self, texto):
        p = tempfile.mkdtemp()
        os.makedirs(os.path.join(p, "docs"))
        with io.open(B.caminho(p), "w", encoding="utf-8") as f: f.write(texto)
        with contextlib.redirect_stdout(io.StringIO()):
            BO.gravar(p, {"sem_bump": True, "bumps": []})             # o operador conferiu: ele não tem bump
        return p

    def graves(self, texto, idioma=u"pt", basico=u"R$ 27,90", moeda=u"BRL"):
        ds = B.divergencias(self.pasta(texto), estrito=True, basico=basico, moeda=moeda, idioma=idioma)
        return [d["texto"] for d in ds if not d["aviso"]]

    def avisos(self, texto, idioma=u"pt"):
        ds = B.divergencias(self.pasta(texto), estrito=True, basico=u"R$ 27,90", moeda=u"BRL", idioma=idioma)
        return [d["texto"] for d in ds if d["aviso"]]


class TestLeitura(Base):
    def test_le_os_sete_campos_de_cada_bump(self):
        bs = B.ler(self.pasta(md()))
        self.assertEqual(len(bs), 3)
        c = bs[0]["copy"]
        self.assertEqual(c, {"chamada": u"QUERO +40 DE MACIEIRAS", "nome": NOMES[0], "preco": u"R$ 9,90",
                             "abertura": u"Aproveite e leve também:", "paragrafo1": PT["p1"], "paragrafo2": PT["p2"],
                             "fechamento": u"Adicione por apenas R$ 9,90."})
        self.assertEqual(bs[0]["nome"], NOMES[0])                           # o cabeçalho continua o nome do bump

    def test_o_markdown_que_varia_sem_mudar_o_sentido(self):
        t = md().replace(u"- Chamada: ", u"* **Chamada da caixa de seleção:** ").replace(u"- Abertura: ", u"- Linha de abertura: ")
        t = t.replace(u"- Chamada da caixa", u"x")                           # só o bump 1 muda de forma
        c = B.ler(self.pasta(t))[0]["copy"]
        self.assertEqual((c["chamada"], c["abertura"]), (u"QUERO +40 DE MACIEIRAS", u"Aproveite e leve também:"))

    def test_documento_de_antes_da_regra_nao_tem_copy(self):
        self.assertIsNone(B.ler(self.pasta(md(copy=False)))[0]["copy"])


class TestConferencia(Base):
    def test_a_copy_completa_passa(self):
        self.assertEqual(self.graves(md()), [])
        self.assertEqual(self.avisos(md()), [])

    def test_sem_a_copy_reprova_e_diz_o_formato(self):
        g = self.graves(md(copy=False))
        self.assertEqual(len(g), 1)
        self.assertIn(u"bump 1, 2, 3 sem a copy do checkout", g[0])
        self.assertIn(u"'**Copy do checkout:**'", g[0])
        self.assertIn(u"'- Fechamento: ...'", g[0])

    def test_sem_o_idioma_o_documento_de_antes_continua_conferido_como_era(self):
        self.assertEqual(self.graves(md(copy=False), idioma=None), [])

    def test_campo_que_falta(self):
        g = self.graves(md(**{u"Parágrafo 2": None, u"Abertura": None}))
        self.assertEqual(g, [u"bump 1: a copy do checkout não tem Abertura, Parágrafo 2 (%s)" % B._FORMATO_COPY])

    def test_preco_da_copy_diferente_do_bump(self):
        g = self.graves(md(**{u"Preço": u"R$ 12,90"}))
        self.assertIn(u"bump 1: o preço da copy do checkout (R$ 12,90) não é o preço do bump (R$ 9,90)", g)

    def test_fechamento_sem_o_preco(self):
        g = self.graves(md(**{u"Fechamento": u"Adicione agora mesmo."}))
        self.assertEqual(len(g), 1)
        self.assertIn(u"bump 1: o fechamento da copy do checkout não traz o preço do bump", g[0])

    def test_travessao_na_copy(self):
        g = self.graves(md(**{u"Parágrafo 1": u"Mais 40 diagnósticos — no mesmo formato."}))
        self.assertEqual(g, [u"bump 1: travessão na copy do checkout (Parágrafo 1): troque por vírgula, dois-pontos ou parênteses"])

    def test_em_frances_a_copy_em_frances_passa(self):
        self.assertEqual(self.graves(md(FR, u"4,90 €"), idioma=u"fr", basico=u"9,90 €", moeda=u"EUR"), [])

    def test_em_frances_a_frase_de_exemplo_em_portugues_reprova(self):
        t = md(FR, u"4,90 €", **{u"Chamada": u"QUERO +40 DIAGNÓSTICOS", u"Abertura": u"Aproveite e leve também:"})
        g = self.graves(t, idioma=u"fr", basico=u"9,90 €", moeda=u"EUR")
        self.assertEqual(len(g), 1)
        self.assertIn(u"bump 1: a copy do checkout está em português (Chamada, Abertura) e esta oferta é em francês", g[0])

    def test_em_frances_o_fechamento_de_exemplo_em_portugues_reprova(self):
        g = self.graves(md(FR, u"4,90 €", **{u"Fechamento": u"Adicione por apenas 4,90 €."}),
                        idioma=u"fr", basico=u"9,90 €", moeda=u"EUR")
        self.assertEqual(len(g), 1)
        self.assertIn(u"bump 1: a copy do checkout está em português (Fechamento) e esta oferta é em francês", g[0])

    def test_em_espanhol_o_fechamento_com_apenas_passa(self):
        # "apenas" também é espanhol: só "adicione" marca o fechamento de exemplo
        self.assertEqual(self.graves(md(FR, u"4,90 €", **{u"Fechamento": u"Agrégalo por apenas 4,90 €."}),
                                     idioma=u"fr", basico=u"9,90 €", moeda=u"EUR"), [])

    def test_em_portugues_a_mesma_frase_passa(self):
        self.assertEqual(self.graves(md(**{u"Chamada": u"QUERO +40 DIAGNÓSTICOS"})), [])

    def test_o_que_so_avisa(self):
        a = self.avisos(md(**{u"Nome": u"Outro nome", u"Chamada": u"Quero +40 de macieiras",
                             u"Parágrafo 1": u"x" * (B.PARAGRAFO_CURTO + 1)}))
        self.assertEqual(len(a), 3, a)
        self.assertIn(u"bump 1: o nome na copy do checkout (“Outro nome”) não é o do cabeçalho", a[0])
        self.assertIn(u"a chamada da caixa de seleção sai em maiúsculas", a[1])
        self.assertIn(u"Parágrafo 1 da copy do checkout passa de %d caracteres" % B.PARAGRAFO_CURTO, a[2])
        self.assertEqual(self.graves(md(**{u"Nome": u"Outro nome"})), [])      # aviso não reprova

    def test_o_script_do_passo_recebe_o_idioma(self):
        p = self.pasta(md(copy=False))
        cmd = [sys.executable, os.path.join(RAIZ, "construcao", "bumps.py"), "--conferir", p, "--basico", u"R$ 27,90", "--moeda", "BRL"]
        self.assertEqual(subprocess.call(cmd, stdout=subprocess.DEVNULL), 0)          # sem --idioma: como era
        self.assertEqual(subprocess.call(cmd + ["--idioma", "pt"], stdout=subprocess.DEVNULL), 1)
        with io.open(os.path.join(p, B.CONFERENCIA), encoding="utf-8") as f: conf = f.read()
        self.assertIn(u"Copy do checkout de cada bump: chamada, nome, preço, abertura, dois parágrafos e fechamento, em português do Brasil", conf)
        self.assertIn(u"sem a copy do checkout", conf)
        self.assertEqual(subprocess.call(cmd + ["--idioma", "pt", "--x", "y"], stdout=subprocess.DEVNULL), 2)


class TestFluxos(unittest.TestCase):
    """O passo bumps dos quatro fluxos pede o bloco no molde da caixa dele e passa o idioma para a conferência."""
    FLUXOS = ("construir-oferta", "construir-idioma", "levar-idioma", "refazer-bumps")

    def passo(self, nome):
        with io.open(os.path.join(RAIZ, "fluxos", nome + ".json"), encoding="utf-8") as f:
            return next(p for p in json.load(f)["passos"] if p["nome"] == "bumps")

    def test_o_prompt_pede_a_copy_no_molde_do_checkout_dele(self):
        for nome in self.FLUXOS:
            p = self.passo(nome)["prompt"]
            for trecho in (u"'**Copy do checkout:**'", u"'- Chamada: '", u"'QUERO +40 DE ENXERTIA'", u"'- Nome: '", u"'- Preço: '",
                           u"'- Abertura: '", u"'Aproveite e leve também:'", u"'- Parágrafo 1: '", u"'- Parágrafo 2: '",
                           u"'- Fechamento: '", u"'Adicione por apenas <preço>.'", u"sai em {idioma_nome}, sem travessão",
                           u"a descrição, a objeção que ele resolve e a especificação do entregável (os campos internos"):
                self.assertIn(trecho, p, (nome, trecho))

    def test_a_conferencia_recebe_o_idioma_da_oferta(self):
        for nome in self.FLUXOS:
            c = self.passo(nome)["conferir"]
            self.assertEqual(c[:4], ["python3", "{raiz}/construcao/bumps.py", "--conferir", "{oferta_dir}"], nome)
            self.assertEqual(c[-2:], ["--idioma", "{lang}"], nome)


if __name__ == "__main__":
    unittest.main()
