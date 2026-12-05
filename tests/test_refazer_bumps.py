# -*- coding: utf-8 -*-
"""Refazer os order bumps das ofertas já construídas na regra do operador de 28/09/2026 (os ativos do concorrente
mais exatamente 3 nossos): o script manutencao/refazer_bumps.py, que enfileira um ticket rbump-* por oferta, o fluxo
refazer-bumps (guardar o documento antigo, reaproveitar o checkout salvo, o passo bumps no idioma da oferta, a
conferência), o bumps-checkout que só vai à rede quando nada está salvo, e o que o painel e o despachante fazem com
o prefixo novo.

Por que existe: as 36 ofertas prontas têm o 05-bumps.md de regras antigas (a rodada da skill, só nossos; ou só os do
concorrente, sem os nossos), e as traduções -en/-fr herdaram o da origem, no idioma dela. O operador decidiu refazer
todas e depois escolher à mão, bump a bump, no painel."""
import contextlib, io, json, os, re, shutil, subprocess, sys, tempfile, time, unittest
os.environ["FILA_DIR"] = tempfile.mkdtemp(); os.environ["OFERTAS_DIR"] = tempfile.mkdtemp(); os.environ["LOGS_DIR"] = tempfile.mkdtemp()
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock
import agente, despachante
from motor import config as _cfg
from construcao import bumps as B, checkout_bumps as CB, checkout_concorrente as CC
from manutencao import refazer_bumps as RB
from painel import dados as D, servidor, telas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKOUTS = os.path.join(RAIZ, "tests", "dados", "checkout")

# a rodada da skill (tudo nosso, antes de o passo ler o checkout): o que a maioria das ofertas prontas tem hoje
LEGADO = u"""# 05 · Order Bumps

Rodada da skill gerador-orderbumps-mvt.

### ORDER BUMP 1 · "Checklist do Pátio" [DOR]
**Preço: R$ 9,90**

### ORDER BUMP 2 · "Planilha de Presença" [OBJEÇÃO]
**Preço: R$ 12,90**
"""


def md_d1_fr():
    """O 05-bumps.md de uma tradução francesa na regra de hoje: os 3 do checkout Cakto da fixture, em francês e em
    euro, mais os 3 nossos, todos abaixo da metade do básico (9,90 €)."""
    dele = ((u"Kit d'affiches pour le tableau", u"3,90", u"cakto:ofrt001"), (u"500 phrases pour ouvrir la réunion", u"2,90", u"cakto:ofrt002"),
            (u"Questions et quiz de sécurité", u"2,50", u"cakto:ofrt003"))
    nossos = ((u"Bibliothèque de sécurité pour le BTP", u"4,90"), (u"Bibliothèque de sécurité pour l'agroalimentaire", u"4,50"),
              (u"Bibliothèque de sécurité pour le transport", u"3,90"))
    return (u"# 05 · Order bumps\n\n## Bumps do concorrente\n\n" + u"".join(
        u'### ORDER BUMP %d: "%s"\n**Preço: %s €**\n**Origem do bump: concorrente (%s)**\n\nLe même bump, en français.\n\n' % (n, nome, p, k)
        for n, (nome, p, k) in enumerate(dele, 1)) + u"## Bumps nossos\n\n" + u"".join(
        u'### ORDER BUMP %d: "%s"\n**Preço: %s €**\n**Origem do bump: nosso**\n\nLa même bibliothèque, pour un autre secteur.\n\n' % (n, nome, p)
        for n, (nome, p) in enumerate(nossos, 4)))

# a copy do checkout de cada bump (regra do operador de 28/09/2026), no molde da caixa do checkout dele: o passo bumps
# escreve o bloco depois das linhas de preço e de origem, e a conferência de hoje cobra
_RX_BUMP_COM_ORIGEM = re.compile(u'(### ORDER BUMP \\d+: "([^"]+)"\n\\*\\*Preço: ([^*]+)\\*\\*\n\\*\\*Origem do bump: [^\n]*\n)')
COPY_FR = {"chamada": u"JE LE VEUX AUSSI", "abertura": u"Profitez-en et emportez aussi :",
           "p1": u"Le même format que le kit principal, pour un nouveau sujet.",
           "p2": u"Plus besoin de tout préparer à la main avant la réunion.", "fecho": u"Ajoutez-le pour seulement %s."}


def com_copy(md, frases):
    """O documento com a copy do checkout em cada bump, nas frases do idioma (o preço de cada um entra no fechamento)."""
    return _RX_BUMP_COM_ORIGEM.sub(lambda m: m.group(1) + (
        u"**Copy do checkout:**\n- Chamada: %s\n- Nome: %s\n- Preço: %s\n- Abertura: %s\n- Parágrafo 1: %s\n"
        u"- Parágrafo 2: %s\n- Fechamento: %s\n\n" % (frases["chamada"], m.group(2), m.group(3), frases["abertura"],
                                                          frases["p1"], frases["p2"], frases["fecho"] % m.group(3))), md)



def salvar_checkout_cakto(pasta):
    """O checkout Cakto real (3 bumps ativos) salvo como o bumps-checkout salva: os HTML e o _lista.txt."""
    d = os.path.join(pasta, "00-origem", "checkout")
    os.makedirs(d, exist_ok=True)
    linhas = []
    for i, n in enumerate(("01", "02"), 1):
        shutil.copy(os.path.join(CHECKOUTS, "cakto-%s.html" % n), os.path.join(d, "%s-pay.cakto.com.br.html" % n))
        linhas.append(u"%s\thttps://pay.cakto.com.br/x%d\t%s-pay.cakto.com.br.html\t1 bytes" % (n, i, n))
    with io.open(os.path.join(d, "_lista.txt"), "w", encoding="utf-8") as f: f.write(u"\n".join(linhas) + u"\n")


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR, D.DADOS, os.environ.get("OFERTAS_DIR"), os.environ.get("FILA_DIR"))
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        # os passos script e a conferência rodam em outro processo, que lê a fila e as ofertas do ambiente
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR
        D.DADOS = tempfile.mkdtemp()
        self.avisos = []
        for alvo in (servidor.telegram, agente.telegram, despachante.telegram):
            p = mock.patch.object(alvo, "avisar", self.avisos.append); p.start(); self.addCleanup(p.stop)
        self.addCleanup(self.voltar)

    def voltar(self):
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR, D.DADOS, oe, fe = self._orig
        for k, v in (("OFERTAS_DIR", oe), ("FILA_DIR", fe)):
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v

    def pasta(self, nome, md=LEGADO, pronta=True):
        p = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", nome)
        os.makedirs(os.path.join(p, "docs"), exist_ok=True)
        if md is not None:
            with io.open(os.path.join(p, "docs", "05-bumps.md"), "w", encoding="utf-8") as f: f.write(md)
        if pronta:
            os.makedirs(os.path.join(p, "pagina"), exist_ok=True)
            with io.open(os.path.join(p, "pagina", "IMAGENS.md"), "w", encoding="utf-8") as f: f.write(u"x")
        return p

    def gravar(self, t):
        t = dict({"fluxo": "construir-oferta", "estado": "concluido", "passo": 9, "prioridade": 2, "entrada": {"titulo": u"Oferta " + t["id"]}}, **t)
        with io.open(os.path.join(_cfg.FILA_DIR, t["id"] + ".json"), "w", encoding="utf-8") as f: f.write(json.dumps(t, ensure_ascii=False))
        return t

    def salvo(self, tid):
        p = os.path.join(_cfg.FILA_DIR, tid + ".json")
        if not os.path.exists(p): return None
        with io.open(p, encoding="utf-8") as f: return json.load(f)

    def constr(self, nome, md=LEGADO, **kw):
        self.pasta(nome, md)
        return self.gravar(dict({"id": "constr-" + nome, "oferta": "CONSTRUCAO/" + nome}, **kw))

    def rbump(self, id_, oferta, estado="pendente", origem=None, **kw):
        t = {"id": id_, "oferta": oferta, "fluxo": "refazer-bumps", "estado": estado, "passo": 0, "prioridade": 5}
        if origem: t["origem"] = origem
        t.update(kw)
        return self.gravar(t)

    def html(self, tid):
        with mock.patch.object(D, "contadores", return_value={}):
            return telas.construcao(tid)

    def caixas(self, h):
        return [(m.group(1), u" checked" in m.group(0)) for m in re.finditer(u'<input type="checkbox" name="bumps" value="([^"]*)"[^>]*>', h)]


# ---------- painel/dados.py: o prefixo novo ----------
class TestDados(Base):
    def test_o_rbump_e_derivado_da_oferta_e_nunca_raiz(self):
        self.assertFalse(D.eh_raiz("rbump-x"))
        self.assertFalse(D.eh_raiz("rbump-fr-x"))
        self.assertTrue(D.eh_refazer("rbump-fr-x"))
        self.assertFalse(D.eh_refazer("bump-x"))
        self.assertEqual(D.id_derivado(D.REFAZER_BUMPS, "constr-x"), "rbump-x")
        self.assertEqual(D.id_derivado(D.REFAZER_BUMPS, "trad-fr-x"), "rbump-fr-x")
        self.constr("x"); self.rbump("rbump-x", "CONSTRUCAO/x", origem="constr-x")
        self.assertEqual(D.derivados({"id": "constr-x"})["rbump"]["id"], "rbump-x")
        self.assertIsNone(D.derivados({"id": "trad-fr-x"})["rbump"])

    def test_slug_base_do_derivado_perde_o_prefixo_e_o_idioma(self):
        self.assertEqual(D.slug_base("rbump-x"), "x")
        self.assertEqual(D.slug_base("rbump-fr-abc-latam"), "abc-latam")
        self.assertEqual(D.slug_base("rbump-abc-latam"), "abc-latam")
        self.assertEqual(D.slug_base("compl-en-abc"), "abc")
        self.assertEqual(D.slug_base("trad-fr-abc-latam"), "abc-latam")      # o que já valia continua
        self.assertEqual(D.slug_base("constr-abc-latam"), "abc-latam")

    def test_o_rbump_nao_tira_do_esperando_voce_a_oferta_que_ninguem_verificou(self):
        """Contado como fase liberada, o rbump na fila fazia a oferta pronta sumir do 'Esperando você'."""
        self.constr("x")
        self.assertEqual(D.contadores()["inbox"], 1)
        self.rbump("rbump-x", "CONSTRUCAO/x", origem="constr-x")
        self.assertEqual(D.contadores()["inbox"], 1)
        self.assertEqual(D.fases_liberadas(D.derivados(D.ticket("constr-x"))), [])

    def test_bumps_refeitos_esperam_a_escolha_do_operador(self):
        self.constr("x"); self.gravar({"id": "compl-x", "oferta": "CONSTRUCAO/x", "origem": "constr-x"})
        self.rbump("rbump-x", "CONSTRUCAO/x", estado="em_andamento", origem="constr-x")
        self.assertEqual(D.bumps_a_escolher(), [])
        self.assertEqual(D.contadores()["inbox"], 0)
        self.rbump("rbump-x", "CONSTRUCAO/x", estado="concluido", origem="constr-x")
        self.assertEqual([(r["id"], o["id"]) for r, o in D.bumps_a_escolher()], [("rbump-x", "constr-x")])
        self.assertEqual(D.contadores()["inbox"], 1)
        self.gravar({"id": "bump-x", "oferta": "CONSTRUCAO/x", "fluxo": "produzir-bumps", "estado": "pendente", "origem": "constr-x"})
        self.assertEqual(D.bumps_a_escolher(), [])

    def test_rbump_sem_oferta_na_fila_escolhe_nele_mesmo(self):
        self.pasta("sem-ticket"); self.rbump("rbump-sem-ticket", "CONSTRUCAO/sem-ticket", estado="concluido")
        self.assertEqual([(r["id"], o) for r, o in D.bumps_a_escolher()], [("rbump-sem-ticket", None)])

    def test_refazendo_so_enquanto_o_rbump_nao_terminou(self):
        t = self.constr("x")
        self.assertIsNone(D.refazendo_bumps(t))
        for est, esperado in (("pendente", True), ("em_andamento", True), ("pausado", True), ("falhou", True),
                              ("concluido", False), ("cancelado", False)):
            self.rbump("rbump-x", "CONSTRUCAO/x", estado=est, origem="constr-x")
            self.assertEqual(bool(D.refazendo_bumps(t)), esperado, est)
        self.assertIsNone(D.refazendo_bumps(D.ticket("rbump-x")))           # cancelado
        self.rbump("rbump-x", "CONSTRUCAO/x", estado="pendente", origem="constr-x")
        self.assertEqual(D.refazendo_bumps(D.ticket("rbump-x"))["id"], "rbump-x")    # na página dele, vale ele mesmo


class TestLinhaDoTempo(Base):
    def rbump_com_historico(self, nota):
        self.pasta("x")
        return self.rbump("rbump-x", "CONSTRUCAO/x", estado="concluido", origem="constr-x", passo=3, historico=[
            {"passo": 0, "nome": "guardar-bumps-antigos", "inicio": "2026-09-28 10:00:00", "fim": "2026-09-28 10:00:01", "ok": True, "nota": "guardado"},
            {"passo": 1, "nome": "bumps-checkout", "inicio": "2026-09-28 10:00:01", "fim": "2026-09-28 10:00:02", "ok": True, "nota": "salvo"},
            {"passo": 2, "nome": "bumps", "inicio": "2026-09-28 10:00:02", "fim": "2026-09-28 10:20:00", "ok": False, "nota": u"conferência reprovou: X"},
            {"passo": 2, "nome": "bumps", "inicio": "2026-09-28 10:21:00", "fim": "2026-09-28 10:40:00", "ok": True, "nota": nota}])

    def test_o_fluxo_do_rbump_tem_os_tres_passos(self):
        tl = D.linha_do_tempo(self.rbump_com_historico(u"pronto"))
        self.assertEqual([p["nome"] for p in tl], ["guardar-bumps-antigos", "bumps-checkout", "bumps"])
        self.assertEqual([p["estado"] for p in tl], ["ok", "ok", "ok"])
        self.assertFalse(any(p["fluxo_antigo"] or p["alerta"] for p in tl))

    def test_o_passo_que_seguiu_com_a_conferencia_reprovada_mostra_as_divergencias(self):
        """D3: a conferência reprovada duas vezes não derruba o passo; a nota com as divergências aparece na tela."""
        with mock.patch.object(agente, "salvar", lambda t: None):
            _, nota = agente.conferencia_reprovada({"nome": "bumps"}, {"id": "rbump-x", "passo": 2, "conferencia": {"passo": 2}},
                                                   u"REPROVADO: o 05-bumps.md tem 2 bumps nossos", True)
        self.assertTrue(nota.startswith(D.NOTA_CONFERENCIA), nota)          # a mesma frase do motor
        tl = D.linha_do_tempo(self.rbump_com_historico(nota))
        self.assertTrue(tl[2]["alerta"])
        self.assertIn(u"o 05-bumps.md tem 2 bumps nossos", self.html("rbump-x"))


# ---------- o cartão dos bumps e as telas ----------
class TestTelas(Base):
    def test_enquanto_refaz_a_escolha_espera(self):
        self.constr("x"); self.rbump("rbump-x", "CONSTRUCAO/x", origem="constr-x")
        h = self.html("constr-x")
        self.assertIn(u"Os bumps desta oferta estão sendo refeitos na regra nova (rbump-x: pendente, passo 1)", h)
        self.assertIn(u'href="/construcao/rbump-x"', h)
        self.assertNotIn(u'value="produzir_bumps"', h)
        self.assertEqual([m for _, m in self.caixas(h)], [False, False])     # o documento antigo aparece, desmarcado
        self.rbump("rbump-x", "CONSTRUCAO/x", estado="concluido", origem="constr-x")
        h = self.html("constr-x")
        self.assertNotIn(u"sendo refeitos", h)
        self.assertIn(u'value="produzir_bumps"', h)

    def test_rbump_com_oferta_manda_escolher_na_oferta(self):
        self.constr("x"); self.rbump("rbump-x", "CONSTRUCAO/x", estado="concluido", origem="constr-x")
        h = self.html("rbump-x")
        self.assertIn(u'<a class="btn p" href="/construcao/constr-x">', h)
        self.assertIn(u"Escolher na oferta", h)
        self.assertNotIn(u'value="produzir_bumps"', h)

    def test_a_fila_diz_o_que_o_rbump_e(self):
        self.pasta("x"); t = self.rbump("rbump-x", "CONSTRUCAO/x", origem="constr-x")
        self.assertIn(u"Refazer os order bumps · ", telas._linha_fila(1, t, 1))

    def test_construcoes_mostra_o_rbump_como_fase_e_o_sem_oferta_como_item(self):
        self.constr("x"); self.rbump("rbump-x", "CONSTRUCAO/x", origem="constr-x")
        self.pasta("sem-ticket"); self.rbump("rbump-sem-ticket", "CONSTRUCAO/sem-ticket")
        with mock.patch.object(D, "contadores", return_value={}):
            h = telas.construcoes()
        self.assertIn(u"refazer bumps na fila", h)
        self.assertNotIn(u'href="/construcao/rbump-x"', h)                   # fase da oferta, não item
        self.assertIn(u'href="/construcao/rbump-sem-ticket"', h)

    def test_inicio_junta_os_rbumps_da_fila_e_lista_os_que_esperam_escolha(self):
        self.constr("x"); self.gravar({"id": "compl-x", "oferta": "CONSTRUCAO/x", "origem": "constr-x"})
        self.rbump("rbump-x", "CONSTRUCAO/x", estado="concluido", origem="constr-x")
        for n in ("a", "b", "c"):
            self.constr(n); self.gravar({"id": "compl-" + n, "oferta": "CONSTRUCAO/" + n, "origem": "constr-" + n})
            self.rbump("rbump-" + n, "CONSTRUCAO/" + n, origem="constr-" + n)
        from painel import tela_contas
        with mock.patch.object(tela_contas, "bloco_inicio", return_value=u""):      # as contas de verdade ficam de fora
            h = telas.inicio()
        self.assertIn(u"order bumps refeitos na regra nova (os do concorrente e os 3 nossos), esperando a sua escolha", h)
        self.assertIn(u'href="/construcao/constr-x"', h)
        self.assertIn(u"order bumps para refazer na regra nova", h)
        self.assertEqual(h.count(u"/construcao/rbump-"), 0)                  # uma linha só para os três da fila


# ---------- painel/servidor.py ----------
class TestAcao(Base):
    def form(self, tid, bumps):
        return {"acao": ["produzir_bumps"], "id": [tid], "bumps": list(bumps)}

    def test_nao_produz_enquanto_os_bumps_sao_refeitos(self):
        self.constr("x"); self.rbump("rbump-x", "CONSTRUCAO/x", estado="em_andamento", origem="constr-x")
        r = servidor.acao(self.form("constr-x", ["01-checklist-do-patio"]))
        self.assertIn(u"sendo refeitos na regra nova (rbump-x: em_andamento)", r)
        self.assertIsNone(self.salvo("bump-x"))

    def test_depois_de_refeitos_produz_o_marcado(self):
        self.constr("x"); self.rbump("rbump-x", "CONSTRUCAO/x", estado="concluido", origem="constr-x")
        self.assertIsNone(servidor.acao(self.form("constr-x", ["01-checklist-do-patio"])))
        self.assertEqual([b["nome"] for b in self.salvo("bump-x")["entrada"]["bumps_escolhidos"]], [u"Checklist do Pátio"])

    def test_rbump_com_oferta_recusa_e_manda_para_ela(self):
        self.constr("x"); self.rbump("rbump-x", "CONSTRUCAO/x", estado="concluido", origem="constr-x")
        self.assertIn(u"abra constr-x", servidor.acao(self.form("rbump-x", ["01-checklist-do-patio"])))
        self.assertIsNone(self.salvo("bump-x"))

    def test_rbump_de_pasta_sem_oferta_so_produz_depois_de_terminar(self):
        """A pasta sem ticket de oferta escolhe na página do rbump; antes de ele terminar, o documento é o antigo."""
        self.pasta("sem-ticket")
        self.rbump("rbump-sem-ticket", "CONSTRUCAO/sem-ticket", estado="pendente", entrada={"titulo": u"sem ticket"})
        self.assertIn(u"sendo refeitos na regra nova (rbump-sem-ticket: pendente)", servidor.acao(self.form("rbump-sem-ticket", ["02-planilha-de-presenca"])))
        self.assertIsNone(self.salvo("bump-sem-ticket"))
        h = self.html("rbump-sem-ticket")
        self.assertNotIn(u'value="produzir_bumps"', h)
        self.assertIn(u"a escolha abre quando os bumps forem refeitos", h)

    def test_rbump_de_pasta_sem_oferta_produz_nele(self):
        self.pasta("sem-ticket")
        self.rbump("rbump-sem-ticket", "CONSTRUCAO/sem-ticket", estado="concluido", entrada={"titulo": u"sem ticket"})
        self.assertIsNone(servidor.acao(self.form("rbump-sem-ticket", ["02-planilha-de-presenca"])))
        t = self.salvo("bump-sem-ticket")
        self.assertEqual((t["origem"], t["fluxo"]), ("rbump-sem-ticket", "produzir-bumps"))


# ---------- despachante.py ----------
class TestDespachante(Base):
    def setUp(self):
        super(TestDespachante, self).setUp()
        self.subidos, self.travados = [], set()
        despachante.vivos.clear()
        for nome, valor in (("subir", lambda t: self.subidos.append(t["id"])), ("travado_por_outro", lambda t: t["id"] in self.travados),
                            ("mem_disponivel_mb", lambda: 99999)):
            p = mock.patch.object(despachante, nome, valor); p.start(); self.addCleanup(p.stop)
        p = mock.patch.object(despachante.time, "sleep", lambda s: None); p.start(); self.addCleanup(p.stop)

    def test_o_prefixo_e_o_mesmo_nos_tres_lugares(self):
        self.assertEqual(despachante.PREFIXO_REFAZER, D.REFAZER_BUMPS)
        self.assertEqual(RB.PREFIXO, D.REFAZER_BUMPS)

    def test_sobe_um_rbump_por_vez(self):
        for n in ("a", "b", "c"): self.rbump("rbump-" + n, "CONSTRUCAO/" + n)
        despachante.ciclo()
        self.assertEqual(self.subidos, ["rbump-a"])

    def test_um_rbump_rodando_segura_os_outros_e_deixa_a_vaga_para_a_construcao(self):
        # com vaga sobrando no teto global e no das construções, o que segura o segundo rbump é o MAX_REFAZER
        for nome in ("MAX_AGENTES", "MAX_CONSTRUCOES"):
            p = mock.patch.object(despachante, nome, 3); p.start(); self.addCleanup(p.stop)
        self.rbump("rbump-a", "CONSTRUCAO/a", estado="em_andamento"); self.travados.add("rbump-a")
        self.rbump("rbump-b", "CONSTRUCAO/b")
        self.gravar({"id": "constr-c", "oferta": "CONSTRUCAO/c", "estado": "pendente", "passo": 0})
        despachante.ciclo()
        self.assertEqual(self.subidos, ["constr-c"])

    def test_construcao_vai_antes_do_rbump(self):
        self.rbump("rbump-a", "CONSTRUCAO/a")
        self.gravar({"id": "constr-z", "oferta": "CONSTRUCAO/z", "estado": "pendente", "passo": 0})
        despachante.ciclo()
        self.assertEqual(self.subidos, ["constr-z", "rbump-a"])

    def test_rbump_espera_outro_agente_na_mesma_pasta(self):
        self.gravar({"id": "compl-a", "oferta": "CONSTRUCAO/a", "estado": "em_andamento"}); self.travados.add("compl-a")
        self.rbump("rbump-a", "CONSTRUCAO/a"); self.rbump("rbump-b", "CONSTRUCAO/b")
        despachante.ciclo()
        self.assertEqual(self.subidos, ["rbump-b"])


# ---------- construcao/checkout_concorrente.py --reusar ----------
class TestReusar(Base):
    def baixador(self, url):
        self.visitas.append(url)
        with io.open(os.path.join(CHECKOUTS, "cakto-01.html"), encoding="utf-8") as f: return f.read()

    def setUp(self):
        super(TestReusar, self).setUp()
        self.visitas = []

    def traducao(self, origem_salva=True):
        origem = self.pasta("x-latam")
        if origem_salva: salvar_checkout_cakto(origem)
        self.gravar({"id": "constr-x-latam", "oferta": "CONSTRUCAO/x-latam"})
        destino = self.pasta("x-latam-fr")
        # o caminho gravado pelo levar_idioma é absoluto e de outra máquina: vale a pasta de mesmo nome em OFERTAS_DIR
        self.gravar({"id": "trad-fr-x-latam", "oferta": "CONSTRUCAO/x-latam-fr", "fluxo": "levar-idioma", "origem": "constr-x-latam",
                     "entrada": {"idioma": "fr", "modo": "traducao", "origem_dir": "/home/agentes/ofertas/CONSTRUCAO/x-latam"}})
        return origem, destino

    def test_checkout_salvo_na_pasta_nao_vai_a_rede_e_rele_o_fato(self):
        p = self.pasta("x"); salvar_checkout_cakto(p)
        self.assertIsNone(CB.ler(p))
        self.assertEqual(CC.reusar(p, self.baixador), 0)
        self.assertEqual(self.visitas, [])
        self.assertEqual((CB.ler(p)["estado"], CB.ler(p)["total"]), ("ok", 3))

    def test_checkout_que_so_teve_403_tambem_conta_como_salvo(self):
        p = self.pasta("x"); d = os.path.join(p, "00-origem", "checkout"); os.makedirs(d)
        with io.open(os.path.join(d, "_lista.txt"), "w", encoding="utf-8") as f:
            f.write(u"01\thttps://pay.kirvano.com/1\t(não veio)\tHTTP 403 (Forbidden)\n")
        with io.open(os.path.join(p, "00-origem", "pagina.html"), "w", encoding="utf-8") as f:
            f.write(u'<a href="https://pay.cakto.com.br/abc">comprar</a>')
        CC.reusar(p, self.baixador)
        self.assertEqual(self.visitas, [])
        self.assertEqual(CB.ler(p)["estado"], "inacessivel")

    def test_traducao_copia_o_checkout_da_origem(self):
        origem, destino = self.traducao()
        self.assertEqual(CC.origens(destino), [origem])
        self.assertEqual(CC.reusar(destino, self.baixador), 0)
        self.assertEqual(self.visitas, [])
        self.assertTrue(CC.salvo(destino))
        self.assertEqual([b["chave"] for b in CB.ler(destino)["bumps"]], [u"cakto:ofrt001", u"cakto:ofrt002", u"cakto:ofrt003"])

    def test_nada_salvo_em_lugar_nenhum_vai_a_rede(self):
        origem, destino = self.traducao(origem_salva=False)
        os.makedirs(os.path.join(destino, "00-origem"), exist_ok=True)
        with io.open(os.path.join(destino, "00-origem", "pagina.html"), "w", encoding="utf-8") as f:
            f.write(u'<a href="https://pay.cakto.com.br/abc">comprar</a>')
        CC.reusar(destino, self.baixador)
        self.assertEqual(self.visitas, [u"https://pay.cakto.com.br/abc"])
        self.assertTrue(CC.salvo(destino))

    def test_pela_linha_de_comando(self):
        p = self.pasta("x"); salvar_checkout_cakto(p)
        s = subprocess.run([sys.executable, os.path.join(RAIZ, "construcao", "checkout_concorrente.py"), "--reusar", p],
                           capture_output=True, text=True, encoding="utf-8", env=dict(os.environ))
        self.assertEqual(s.returncode, 0, s.stderr)
        self.assertIn(u"nenhum link visitado, só o fato relido", s.stdout)
        self.assertIn(u"_bumps.json: estado ok, 3 bump(s) ativo(s)", s.stdout)


# ---------- manutencao/refazer_bumps.py ----------
class TestScript(Base):
    def rodar(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = RB.main(list(args))
        return rc, out.getvalue()

    def montar(self):
        """Uma construção pt com checkout salvo, a -latam dela e a tradução -fr da -latam, uma pasta sem ticket, uma
        oferta com a construção ainda rodando, e uma pasta sem 05-bumps.md."""
        self.constr("a")
        salvar_checkout_cakto(os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "a"))
        self.constr("b-latam", entrada={"titulo": u"Oferta B", "modo": "latam"})
        origem = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "b-latam", "00-origem")
        os.makedirs(origem)
        with io.open(os.path.join(origem, "pagina.html"), "w", encoding="utf-8") as f:
            f.write(u'<a href="https://pay.kirvano.com/abc">comprar</a>')
        self.pasta("b-latam-fr")
        self.gravar({"id": "trad-fr-b-latam", "oferta": "CONSTRUCAO/b-latam-fr", "fluxo": "levar-idioma", "origem": "constr-b-latam",
                     "entrada": {"titulo": u"Oferta B (FRANCÊS)", "idioma": "fr", "modo": "traducao", "moeda": "EUR",
                                 "preco_basico": u"9,90 €", "origem_dir": "/home/agentes/ofertas/CONSTRUCAO/b-latam"}})
        self.pasta("c-sem-ticket-fr")
        self.constr("d", estado="em_andamento")
        self.constr("e", md=None)

    def arquivos_da_fila(self):
        return sorted(os.listdir(_cfg.FILA_DIR))

    def test_a_lista_nao_grava_nada_e_conta_as_ofertas(self):
        self.montar(); antes = self.arquivos_da_fila()
        rc, out = self.rodar()
        self.assertEqual(rc, 0)
        self.assertEqual(self.arquivos_da_fila(), antes)
        self.assertIn(u"5 pasta(s) com docs/05-bumps.md", out)
        self.assertIn(u"(só a lista: nada é gravado; --enfileirar grava os tickets)", out)
        for linha in (u"[enfileirar] rbump-a | CONSTRUCAO/a | oferta: constr-a | português do Brasil, BRL, básico R$ 27,90",
                      u"[enfileirar] rbump-b-latam | CONSTRUCAO/b-latam | oferta: constr-b-latam | espanhol, USD, básico US$ 9.90",
                      u"[enfileirar] rbump-fr-b-latam | CONSTRUCAO/b-latam-fr | oferta: trad-fr-b-latam | francês, EUR, básico 9,90 €",
                      u"[enfileirar] rbump-c-sem-ticket-fr | CONSTRUCAO/c-sem-ticket-fr | oferta: (sem ticket) | francês, EUR, básico 9,90 €",
                      u"[ocupada] rbump-d | CONSTRUCAO/d | oferta: constr-d"):
            self.assertIn(linha, out)
        self.assertNotIn(u"CONSTRUCAO/e ", out)
        self.assertIn(u"checkout: salvo aqui: ok, 3 bump(s) ativo(s)", out)
        self.assertIn(u"checkout: sem pagina.html do concorrente: não conferido, só os 3 nossos", out)
        self.assertIn(u"05-bumps.md hoje: legado, 2 bump(s): 0 do concorrente, 2 nossos; conferência de hoje: reprova", out)
        self.assertIn(u"fora desta vez, outro ticket mexe nesta pasta: constr-d em_andamento", out)
        self.assertIn(u"resumo: 5 oferta(s): 4 a enfileirar, 0 já na fila, 0 já na regra, 1 ocupada(s)", out)
        # a origem antes da tradução: a tradução copia o checkout que o rbump da origem salvar
        self.assertLess(out.index(u"rbump-b-latam |"), out.index(u"rbump-fr-b-latam |"))

    def test_a_traducao_copia_da_origem_quando_a_origem_vem_antes(self):
        self.montar()
        _, out = self.rodar()
        self.assertIn(u"copia da origem b-latam depois do rbump-b-latam (que visita 1 link(s): kirvano)", out)
        self.assertIn(u"rede: 1 link(s) (kirvano); kirvano responde 403: deve sair não conferido, só os 3 nossos", out)
        salvar_checkout_cakto(os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "b-latam"))
        _, out = self.rodar()
        self.assertIn(u"copia da origem b-latam: ok, 3 bump(s) ativo(s)", out)

    def test_enfileirar_grava_um_ticket_por_oferta_com_a_entrada_dela(self):
        self.montar()
        rc, out = self.rodar("--enfileirar")
        self.assertEqual(rc, 0, out)
        self.assertIn(u"gravados: 4", out)
        a = self.salvo("rbump-a")
        self.assertEqual((a["fluxo"], a["prioridade"], a["estado"], a["passo"], a["origem"], a["oferta"]),
                         ("refazer-bumps", 5, "pendente", 0, "constr-a", os.path.join("CONSTRUCAO", "a")))
        self.assertEqual(a["entrada"], self.salvo("constr-a")["entrada"])
        fr = self.salvo("rbump-fr-b-latam")
        self.assertEqual((fr["origem"], fr["entrada"]["idioma"], fr["entrada"]["preco_basico"]), ("trad-fr-b-latam", "fr", u"9,90 €"))
        self.assertEqual(fr["entrada"]["origem_dir"], "/home/agentes/ofertas/CONSTRUCAO/b-latam")
        sem = self.salvo("rbump-c-sem-ticket-fr")
        self.assertNotIn("origem", sem)
        self.assertEqual((sem["entrada"]["idioma"], sem["entrada"]["moeda"], sem["entrada"]["preco_basico"]), ("fr", "EUR", u"9,90 €"))
        self.assertIsNone(self.salvo("rbump-d"))                            # ocupada
        self.assertIsNone(self.salvo("rbump-e"))                            # sem 05-bumps.md

    def test_nunca_sobrescreve(self):
        self.montar()
        velho = self.rbump("rbump-a", "CONSTRUCAO/a", estado="concluido", origem="constr-a", passo=3)
        rc, out = self.rodar("--enfileirar")
        self.assertIn(u"[já na fila] rbump-a", out)
        self.assertIn(u"rbump-a já existe (concluido, passo 3): não é sobrescrito", out)
        self.assertEqual(self.salvo("rbump-a"), velho)
        self.assertIn(u"gravados: 3", out)
        _, out = self.rodar("--enfileirar")                                 # rodar de novo não grava nada
        self.assertIn(u"gravados: 0", out)
        # o arquivo que aparece entre a lista e a gravação também não é sobrescrito
        r = [x for x in RB.candidatas() if x["id"] == "rbump-a"][0]
        self.assertFalse(RB.gravar(r))

    def test_so_as_pastas_do_filtro(self):
        self.montar()
        _, out = self.rodar("b-latam")
        self.assertIn(u"2 pasta(s)", out)
        self.assertNotIn(u"rbump-a |", out)

    def test_quem_nao_e_dono_da_fila_nao_enfileira(self):
        self.montar(); antes = self.arquivos_da_fila()
        with mock.patch.object(RB.os, "geteuid", lambda: os.stat(_cfg.FILA_DIR).st_uid + 1, create=True):
            rc, out = self.rodar("--enfileirar")
        self.assertEqual(rc, 2)
        self.assertIn(u"rode como o dono da fila", out)
        self.assertEqual(self.arquivos_da_fila(), antes)

    def test_opcao_desconhecida_sai_com_2(self):
        self.assertEqual(self.rodar("--aplicar")[0], 2)
        self.assertEqual(self.rodar("--guardar")[0], 2)

    def test_guardar_copia_o_antigo_uma_vez_e_apaga_a_conferencia_velha(self):
        p = self.pasta("a")
        conf = os.path.join(p, "docs", "05-bumps-conferencia.txt")
        with io.open(conf, "w", encoding="utf-8") as f: f.write(u"REPROVADO: da rodada de antes\n")
        self.assertEqual(self.rodar("--guardar", p)[0], 0)
        anterior = os.path.join(p, "docs", "05-bumps-rodada-anterior.md")
        with io.open(anterior, encoding="utf-8") as f: self.assertEqual(f.read(), LEGADO)
        self.assertFalse(os.path.exists(conf))
        with io.open(B.caminho(p), "w", encoding="utf-8") as f: f.write(u"refeito")
        _, out = self.rodar("--guardar", p)
        self.assertIn(u"já existia: mantido", out)
        with io.open(anterior, encoding="utf-8") as f: self.assertEqual(f.read(), LEGADO)


# ---------- fluxos/refazer-bumps.json ----------
class TestFluxo(unittest.TestCase):
    def fluxo(self, nome):
        with io.open(os.path.join(_cfg.FLUXOS_DIR, nome + ".json"), encoding="utf-8") as f: return json.load(f)

    def test_os_tres_passos(self):
        fl = self.fluxo("refazer-bumps")
        self.assertEqual(fl["nome"], "refazer-bumps")
        self.assertFalse(fl["avisar_passos"])                               # dezenas de tickets: só o CONCLUÍDO de cada
        self.assertEqual([p["nome"] for p in fl["passos"]], ["guardar-bumps-antigos", "bumps-checkout", "bumps"])
        g, c, b = fl["passos"]
        # a rodada (29/09/2026): sem ela na entrada, o {rodada} cru é a primeira rodada (guardar só na primeira vez)
        self.assertEqual(g["cmd"], ["python3", "{raiz}/manutencao/refazer_bumps.py", "--guardar", "{oferta_dir}", "--rodada", "{rodada}"])
        self.assertEqual(c["cmd"], ["python3", "{raiz}/construcao/checkout_concorrente.py", "--reusar", "{oferta_dir}"])
        idioma = next(p for p in self.fluxo("construir-idioma")["passos"] if p["nome"] == "bumps")
        self.assertEqual(b["conferir"], idioma["conferir"])                  # a mesma conferência, com o teto do básico
        self.assertEqual((b["saida_esperada"], b["saida_nova"]), (["docs/05-bumps.md"], ["docs/05-bumps.md"]))
        self.assertNotIn("aviso", b)

    def test_o_prompt_e_o_do_passo_bumps_no_idioma_da_oferta(self):
        fl = self.fluxo("refazer-bumps"); p = fl["passos"][2]["prompt"]
        for chave in (u"MAIS exatamente 3 nossos", u"a contagem e os nomes de lá são a verdade", u"OFERTA PRINCIPAL NOVA",
                      u"o principal é a cartilha de poda de macieira, e o bump nosso é a cartilha de poda de videira",
                      u"Não serve complemento genérico: checklist, planilha acessória, brinde, bônus de conveniência",
                      u"'Concorrente: não conferido'", u"'## Bumps do concorrente'", u"'## Bumps nossos'",
                      u"**Origem do bump: nosso**", u"traduzido para {idioma_nome} quando o checkout dele está em outra língua",
                      u"em {moeda} com decimal por {decimal}", u"Na mesma moeda do _bumps.json, o preço é o dele",
                      u"a da rodada antiga foi apagada no primeiro passo", u"Reescreva docs/05-bumps.md inteiro, e só ele (fora a versão em pt-BR abaixo, quando houver). {bumps_ptbr}"):
            self.assertIn(chave, p, chave)
        pre = fl["preambulo"]
        for chave in (u"o único arquivo que você grava é docs/05-bumps.md", u"não crie capa nem pacote de imagem de bump",
                      u"docs/05-bumps-rodada-anterior.md", u"IDIOMA DA OFERTA: {idioma_nome}", u"plano básico {preco_basico}",
                      u"moeda {moeda}", u"os order bumps ficam abaixo da metade do básico", u"docs/02-oferta.md", u"docs/04-bonus.md"):
            self.assertIn(chave, pre, chave)
        junto = json.dumps(fl, ensure_ascii=False)
        for travessao in (u"—", u"–", u" - "):
            self.assertNotIn(travessao, junto, travessao)


# ---------- o fluxo inteiro, com o motor de verdade e o claude de mentira ----------
class TestPontaAPonta(Base):
    """Uma tradução francesa herdou o 05-bumps.md da origem espanhola (a rodada da skill) e uma conferência velha;
    a origem tem o checkout Cakto salvo. O rbump dela guarda o antigo, copia o checkout da origem sem ir à rede,
    manda o prompt em francês e em euro, e a conferência aprova o documento na regra de hoje."""

    def setUp(self):
        super(TestPontaAPonta, self).setUp()
        self.prompts = []
        for alvo, kw in ((agente.drive, dict(sincronizar=lambda *a, **k: None)), (agente.time, dict(sleep=lambda *a: None)),
                         (agente.claude_cli, dict(rodar=self.claude))):
            p = mock.patch.multiple(alvo, **kw); p.start(); self.addCleanup(p.stop)
        origem = self.pasta("x-latam"); salvar_checkout_cakto(origem)
        self.gravar({"id": "constr-x-latam", "oferta": "CONSTRUCAO/x-latam", "entrada": {"titulo": u"Oferta X", "modo": "latam"}})
        self.dir = self.pasta("x-latam-fr")
        with io.open(os.path.join(self.dir, "docs", "05-bumps-conferencia.txt"), "w", encoding="utf-8") as f:
            f.write(u"REPROVADO: corrija o bump 9 da rodada antiga\n")
        self.gravar({"id": "trad-fr-x-latam", "oferta": "CONSTRUCAO/x-latam-fr", "fluxo": "levar-idioma", "origem": "constr-x-latam",
                     "entrada": {"titulo": u"Oferta X (FRANCÊS)", "idioma": "fr", "modo": "traducao", "moeda": "EUR",
                                 "preco_basico": u"9,90 €", "preco_completo": u"14,90 €",
                                 "origem_dir": "/home/agentes/ofertas/CONSTRUCAO/x-latam"}})
        with contextlib.redirect_stdout(io.StringIO()):
            RB.main(["--enfileirar", "x-latam-fr"])

    def claude(self, prompt, pasta, **k):
        self.prompts.append(prompt)
        # o agente leu a conferência? a velha já não pode estar lá
        self.conferencia_na_hora = os.path.exists(os.path.join(pasta, "docs", "05-bumps-conferencia.txt"))
        with io.open(os.path.join(pasta, "docs", "05-bumps.md"), "w", encoding="utf-8") as f: f.write(com_copy(md_d1_fr(), COPY_FR))
        return {"ok": True, "limite": False, "texto": u"pronto"}

    def test_refaz_na_regra_de_hoje_sem_ir_a_rede(self):
        agente.executar(agente.carregar("rbump-fr-x-latam"))
        t = agente.carregar("rbump-fr-x-latam")
        self.assertEqual(t["estado"], "concluido", t.get("historico"))
        self.assertEqual([(h["nome"], h["ok"]) for h in t["historico"]],
                         [("guardar-bumps-antigos", True), ("bumps-checkout", True), ("bumps", True)])
        self.assertEqual(len(self.prompts), 1)                              # a conferência aprovou de primeira
        self.assertFalse(self.conferencia_na_hora)
        with io.open(os.path.join(self.dir, "docs", "05-bumps-rodada-anterior.md"), encoding="utf-8") as f: self.assertEqual(f.read(), LEGADO)
        with io.open(agente.log_ticket(t), encoding="utf-8") as f: log = f.read()
        self.assertIn(u"checkout copiado da origem", log)
        self.assertIn(u"nenhum link visitado", log)
        self.assertEqual(CB.ler(self.dir)["total"], 3)
        with io.open(os.path.join(self.dir, "docs", "05-bumps-conferencia.txt"), encoding="utf-8") as f: conf = f.read()
        self.assertIn(u"OK: nada a corrigir.", conf)
        self.assertIn(u"Nesta oferta: 3 do concorrente, 3 nossos", conf)
        self.assertIn(u"Teto de cada bump: abaixo de 4,95 € (a metade do plano básico, 9,90 €)", conf)
        p = self.prompts[0]
        self.assertIn(u"IDIOMA DA OFERTA: francês (França, tratamento vous)", p)
        self.assertIn(u"plano básico 9,90 €", p)
        self.assertIn(u"em EUR com decimal por virgula", p)
        self.assertIn(u"traduzido para francês quando o checkout dele está em outra língua", p)
        self.assertNotIn(u"{idioma_nome}", p)
        self.assertNotIn(u"{moeda}", p)
        self.assertEqual([b["origem"] for b in B.ler(self.dir)], [u"concorrente"] * 3 + [u"nosso"] * 3)


# ---------- a revisão do passo 3 ----------
class TestRevisaoScript(Base):
    rodar = TestScript.rodar

    def test_ocupada_em_todo_estado_em_que_outro_ticket_ainda_mexe_na_pasta(self):
        for estado in RB.OCUPADO:
            self.constr("o-" + estado.replace("_", "-"), estado=estado)
        for estado in ("concluido", "falhou", "cancelado"):
            self.constr("l-" + estado, estado=estado)
        regs = dict((r["nome"], r["situacao"]) for r in RB.candidatas())
        for estado in ("pendente", "em_andamento", "pausado", "aguardando_humano", "aguardando_estilo"):
            self.assertEqual(regs["o-" + estado.replace("_", "-")], u"ocupada", estado)
        for estado in ("concluido", "falhou", "cancelado"):
            self.assertEqual(regs["l-" + estado], u"enfileirar", estado)

    def test_oferta_ja_na_regra_de_hoje_fica_de_fora(self):
        """A construção ou a tradução feita depois da regra nova já passa na conferência: rodar a manutenção de novo não
        pode dar a ela um rbump que só gastaria uma rodada do Claude."""
        self.constr("certa-fr", md=com_copy(md_d1_fr(), COPY_FR), entrada={"titulo": u"Certa", "idioma": "fr", "moeda": "EUR",
                                                         "preco_basico": u"9,90 €", "preco_completo": u"14,90 €"})
        salvar_checkout_cakto(os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "certa-fr"))
        CB.gravar(os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "certa-fr"))
        self.constr("velha")
        rc, out = self.rodar("--enfileirar")
        self.assertEqual(rc, 0, out)
        self.assertIn(u"[já na regra] rbump-certa-fr | CONSTRUCAO/certa-fr", out)
        self.assertIn(u"o 05-bumps.md de hoje já passa na conferência (a regra de 28/09/2026): nada a refazer", out)
        self.assertIn(u"2 oferta(s): 1 a enfileirar, 0 já na fila, 1 já na regra, 0 ocupada(s)", out)
        self.assertIsNone(self.salvo("rbump-certa-fr"))
        self.assertIsNotNone(self.salvo("rbump-velha"))

    def test_documento_sem_a_copy_do_checkout_nao_fica_de_fora(self):
        """A listagem confere no idioma da oferta, como o passo bumps: sem o bloco de copy o documento não está na
        regra de hoje e ganha o rbump (antes aparecia 'conferência de hoje: passa' e ficava de fora)."""
        self.constr("sem-copy-fr", md=md_d1_fr(), entrada={"titulo": u"Sem copy", "idioma": "fr", "moeda": "EUR",
                                                            "preco_basico": u"9,90 €", "preco_completo": u"14,90 €"})
        salvar_checkout_cakto(os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "sem-copy-fr"))
        CB.gravar(os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "sem-copy-fr"))
        rc, out = self.rodar("--enfileirar")
        self.assertEqual(rc, 0, out)
        self.assertNotIn(u"[já na regra] rbump-sem-copy-fr", out)
        self.assertIn(u"1 oferta(s): 1 a enfileirar, 0 já na fila, 0 já na regra, 0 ocupada(s)", out)
        self.assertIsNotNone(self.salvo("rbump-sem-copy-fr"))


class TestRevisaoTelas(Base):
    def test_o_rbump_nao_oferece_levar_para_outro_idioma(self):
        """O servidor recusa levar_idioma de um derivado; o cartão com os botões ativos na página do rbump só gerava a
        recusa (e, no rbump sem oferta, mandava abrir uma construção que não existe)."""
        self.constr("x"); self.rbump("rbump-x", "CONSTRUCAO/x", estado="concluido", origem="constr-x")
        self.pasta("orfa"); self.rbump("rbump-orfa", "CONSTRUCAO/orfa", estado="concluido")
        self.assertIn(u'value="levar_idioma"', self.html("constr-x"))
        for tid in ("rbump-x", "rbump-orfa"):
            h = self.html(tid)
            self.assertNotIn(u'value="levar_idioma"', h, tid)
            self.assertNotIn(u"Levar para outro idioma", h, tid)
        self.gravar({"id": "bump-x", "oferta": "CONSTRUCAO/x", "fluxo": "produzir-bumps", "origem": "constr-x"})
        self.assertNotIn(u"Levar para outro idioma", self.html("bump-x"))


class TestRevisaoTelegram(Base):
    def test_o_fila_junta_os_rbump_numa_linha(self):
        import telegram_bot
        self.constr("x", estado="em_andamento")
        for i in range(36):
            self.rbump("rbump-oferta-%02d" % i, "CONSTRUCAO/o%d" % i,
                       estado="em_andamento" if i == 0 else ("falhou" if i == 1 else ("concluido" if i < 6 else "pendente")))
        txt = telegram_bot.cmd_fila()
        self.assertIn(u"constr-x: em_andamento, passo 9", txt)
        self.assertIn(u"refazer bumps (36 rbump): 4 concluido, 1 em_andamento, 1 falhou, 30 pendente", txt)
        self.assertIn(u"   rbump-oferta-00: em_andamento, passo 0", txt)
        self.assertIn(u"   rbump-oferta-01: falhou, passo 0", txt)
        self.assertNotIn(u"rbump-oferta-10", txt)
        self.assertLess(len(txt), 600)


FLUXOS_BUMPS = ("construir-oferta", "construir-idioma", "refazer-bumps", "levar-idioma")


class TestRevisaoFluxos(unittest.TestCase):
    def fluxo(self, nome):
        with io.open(os.path.join(_cfg.FLUXOS_DIR, nome + ".json"), encoding="utf-8") as f: return json.load(f)

    def passo(self, fluxo, nome):
        return next(p for p in self.fluxo(fluxo)["passos"] if p["nome"] == nome)

    def test_todo_passo_bumps_afasta_a_skill_antiga(self):
        """A gerador-orderbumps-mvt está instalada para o agentes e se dispara com 'criar order bumps'; a regra dela
        (bump como ferramenta, checklist ou planilha, de 5 a 8 ideias, R$ 7,90 a 19,90) contraria a do operador, e a
        conferência não pega complemento genérico."""
        for a in FLUXOS_BUMPS:
            t = self.passo(a, "bumps")["prompt"]
            self.assertIn(u"Não use a skill gerador-orderbumps-mvt, nem para tirar ideia", t, a)
            self.assertEqual(t.count(u"gerador-orderbumps-mvt"), 1, a)
        self.assertIn(u"Não use a skill gerador-orderbumps-mvt", self.passo("produzir-bumps", "entregavel-bumps")["prompt"])

    def test_todo_passo_bumps_diz_o_teto_o_parcial_e_o_que_nao_vale_da_oferta(self):
        for a in FLUXOS_BUMPS:
            t = self.passo(a, "bumps")["prompt"]
            self.assertNotIn(u"baixe para o teto do preâmbulo", t, a)       # dava margem a gravar a metade exata, que reprova
            self.assertIn(u"baixe para um valor ABAIXO da metade do plano básico (a metade exata já reprova)", t, a)
            self.assertIn(u"O estado \"parcial\" com a lista \"bumps\" vazia é o mesmo caso, 'Concorrente: não conferido'", t, a)
            self.assertIn(u"O que docs/02-oferta.md e docs/03-validacao.md dizem sobre order bump (que ele não tem bump, ou uma "
                          u"lista de bumps sugeridos) foi escrito antes de o checkout dele ser lido e não vale", t, a)

    def test_a_traducao_refaz_a_lista_de_bumps_no_idioma_e_na_moeda_dela(self):
        """Uma tradução feita depois do deploy herdava o 05-bumps.md da origem, no idioma, na moeda e no teto dela, e
        nenhum passo o refazia: a regra de 28/09 vale para toda oferta."""
        fl = self.fluxo("levar-idioma"); nomes = [p["nome"] for p in fl["passos"]]
        self.assertEqual(nomes[nomes.index("manifesto") + 1:nomes.index("manifesto") + 3], ["bumps-checkout", "bumps"])
        self.assertLess(nomes.index("bumps"), nomes.index("pagina"))
        c, b = self.passo("levar-idioma", "bumps-checkout"), self.passo("levar-idioma", "bumps")
        self.assertEqual(c["cmd"], ["python3", "{raiz}/construcao/checkout_concorrente.py", "--reusar", "{oferta_dir}"])
        self.assertEqual(b["conferir"], self.passo("construir-idioma", "bumps")["conferir"])
        self.assertEqual((b["saida_esperada"], b["saida_nova"]), (["docs/05-bumps.md"], True))
        for chave in (u"ORDER BUMPS DESTA OFERTA, EM {idioma_nome}", u"MAIS exatamente 3 nossos", u"OFERTA PRINCIPAL NOVA",
                      u"O docs/05-bumps.md que veio da origem está no idioma, na moeda e no ticket dela: reescreva-o inteiro",
                      u"os dele pela mesma chave, e os 3 nossos traduzidos com os termos de docs/10-traducao.md",
                      u"O PREÇO DOS BUMPS é a exceção à regra de que nenhum número muda", u"em {moeda} com decimal por {decimal}",
                      u"(a da origem não vem na cópia)", u"não crie capa nem pacote de imagem de bump"):
            self.assertIn(chave, b["prompt"], chave)
        self.assertNotIn(u"a da rodada antiga foi apagada no primeiro passo", b["prompt"])
        pre = fl["preambulo"]
        for chave in (u"a lista de order bumps candidatos (docs/05-bumps.md, refeita no passo bumps)",
                      u"o preço dos order bumps é a exceção", u"fora o docs/05-bumps.md, que o passo bumps reescreve em {idioma_nome}"):
            self.assertIn(chave, pre, chave)
        self.assertIn(u"a lista de order bumps candidatos (docs/05-bumps.md", self.passo("levar-idioma", "manifesto")["prompt"])


class TestRevisaoProduzirBumpsIdioma(unittest.TestCase):
    """D5 levou a capa de bump para o produzir-bumps, e o preâmbulo dele mandava tudo em espanhol quando o ORIGEM.md
    diz 'Modo: latam': as 12 traduções -en/-fr herdaram essa linha da origem e sairiam em espanhol."""

    def preencher(self, entrada):
        fl = agente.carregar_fluxo("produzir-bumps")
        c = agente.contexto({"id": "bump-x", "oferta": "CONSTRUCAO/x", "entrada": dict(entrada, bumps_texto=u'1. "A"')})
        capas = next(p for p in fl["passos"] if p["nome"] == "capas-bumps")["prompt"]
        return agente.preencher(fl["preambulo"], c), agente.preencher(capas, c)

    def test_o_idioma_e_o_do_ticket(self):
        for entrada, nome, fora in (({"idioma": "fr", "modo": "traducao", "moeda": "EUR"}, u"francês", u"espanhol"),
                                    ({"idioma": "en", "modo": "traducao", "moeda": "USD"}, u"inglês", u"espanhol"),
                                    ({"modo": "latam"}, u"espanhol", u"francês"),
                                    ({"modo": "persona"}, u"português do Brasil", u"espanhol")):
            pre, capas = self.preencher(entrada)
            self.assertIn(u"IDIOMA DESTA OFERTA: %s" % nome, pre, entrada)
            self.assertIn(u"sai em %s" % nome, pre, entrada)
            self.assertIn(u"em %s, o idioma desta oferta" % nome, capas, entrada)
            self.assertNotIn(fora, pre + capas, entrada)
            self.assertNotIn(u"a oferta é LATAM", pre, entrada)
        self.assertIn(u"decimal por virgula", self.preencher({"idioma": "fr"})[0])
        self.assertIn(u"español (México)", self.preencher({"modo": "latam"})[0])


class TestRevisaoTraducaoPontaAPonta(Base):
    """A tradução nova, com o motor de verdade e o claude de mentira: o traduzir.py não traz a conferência da origem,
    o bumps-checkout relê o checkout que veio junto com o 00-origem (sem rede), o prompt sai em francês e em euro, e a
    conferência aprova o documento na regra de hoje."""

    def setUp(self):
        super(TestRevisaoTraducaoPontaAPonta, self).setUp()
        self.prompts = []
        for alvo, kw in ((agente.drive, dict(sincronizar=lambda *a, **k: None)), (agente.time, dict(sleep=lambda *a: None)),
                         (agente.claude_cli, dict(rodar=self.claude))):
            p = mock.patch.multiple(alvo, **kw); p.start(); self.addCleanup(p.stop)
        self.origem = self.pasta("x-latam"); salvar_checkout_cakto(self.origem); CB.gravar(self.origem)
        with io.open(os.path.join(self.origem, "pagina", "index.html"), "w", encoding="utf-8") as f: f.write(u'<html lang="es"></html>')
        for rel in ("05-bumps-conferencia.txt", "05-bumps-rodada-anterior.md"):
            with io.open(os.path.join(self.origem, "docs", rel), "w", encoding="utf-8") as f: f.write(u"REPROVADO: da origem\n")
        self.gravar({"id": "constr-x-latam", "oferta": "CONSTRUCAO/x-latam", "entrada": {"titulo": u"Oferta X", "modo": "latam"}})
        self.gravar({"id": "trad-fr-x-latam", "oferta": "CONSTRUCAO/x-latam-fr", "fluxo": "levar-idioma", "origem": "constr-x-latam",
                     "estado": "pendente", "passo": 0,
                     "entrada": {"titulo": u"Oferta X (FRANCÊS)", "idioma": "fr", "modo": "traducao", "moeda": "EUR",
                                 "preco_basico": u"9,90 €", "preco_completo": u"14,90 €", "origem_idioma": "es",
                                 "origem_dir": self.origem}})
        # o levar-idioma até o passo bumps (o resto é página, imagem e Codex, que o teste não roda)
        fl = agente.carregar_fluxo("levar-idioma")
        fl["passos"] = [p for p in fl["passos"] if p["nome"] in ("preparar-traducao", "bumps-checkout", "bumps")]
        fl.pop("primeira_fase_desde", None)
        p = mock.patch.object(agente, "carregar_fluxo", return_value=fl); p.start(); self.addCleanup(p.stop)
        self.dir = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "x-latam-fr")

    def claude(self, prompt, pasta, **k):
        self.prompts.append(prompt)
        self.conferencia_na_hora = os.path.exists(os.path.join(pasta, "docs", "05-bumps-conferencia.txt"))
        with io.open(os.path.join(pasta, "docs", "05-bumps.md"), "w", encoding="utf-8") as f: f.write(com_copy(md_d1_fr(), COPY_FR))
        return {"ok": True, "limite": False, "texto": u"pronto"}

    def test_a_traducao_sai_com_os_bumps_na_regra_de_hoje(self):
        agente.executar(agente.carregar("trad-fr-x-latam"))
        t = agente.carregar("trad-fr-x-latam")
        self.assertEqual(t["estado"], "concluido", t.get("historico"))
        self.assertEqual([(h["nome"], h["ok"]) for h in t["historico"]],
                         [("preparar-traducao", True), ("bumps-checkout", True), ("bumps", True)])
        self.assertEqual(len(self.prompts), 1)
        self.assertFalse(self.conferencia_na_hora)                           # a da origem não veio
        self.assertFalse(os.path.exists(os.path.join(self.dir, "docs", "05-bumps-rodada-anterior.md")))
        with io.open(agente.log_ticket(t), encoding="utf-8") as f: log = f.read()
        self.assertIn(u"checkout já salvo", log)
        self.assertIn(u"nenhum link visitado", log)
        with io.open(os.path.join(self.dir, "docs", "05-bumps-conferencia.txt"), encoding="utf-8") as f: conf = f.read()
        self.assertIn(u"OK: nada a corrigir.", conf)
        self.assertIn(u"Teto de cada bump: abaixo de 4,95 € (a metade do plano básico, 9,90 €)", conf)
        p = self.prompts[0]
        for chave in (u"ORDER BUMPS DESTA OFERTA, EM francês", u"plano básico 9,90 €", u"em EUR com decimal por virgula",
                      u"levados para França quando dependem do país de origem"):
            self.assertIn(chave, p, chave)
        self.assertEqual([b["origem"] for b in B.ler(self.dir)], [u"concorrente"] * 3 + [u"nosso"] * 3)

    def test_o_documento_da_origem_copiado_sem_mexer_nao_passa(self):
        """saida_nova: o 05-bumps.md igual ao da origem é cópia, não o passo feito."""
        def copia(prompt, pasta, **k):
            self.prompts.append(prompt)
            return {"ok": True, "limite": False, "texto": u"pronto"}
        with mock.patch.object(agente.claude_cli, "rodar", copia):
            agente.executar(agente.carregar("trad-fr-x-latam"))
        t = agente.carregar("trad-fr-x-latam")
        self.assertEqual(t["estado"], "falhou")
        self.assertEqual(t["historico"][-1]["nome"], "bumps")


# ---------- a rodada nova (29/09/2026): --de-novo, com as instruções do operador para cada oferta ----------
FR = {"titulo": u"Oferta X", "idioma": "fr", "moeda": "EUR", "preco_basico": u"9,90 €", "preco_completo": u"14,90 €",
      "instrucoes": u"o principal se chama Kit X"}


class TestRodadaNova(Base):
    """Os 15 rbump de 28/09 já concluíram, e o operador quer rodar de novo 5 ofertas: nas 4 da Kirvano ele informou o
    checkout, e em cada uma diz se os 3 nossos ficam ('mantenha exatamente os 3 nossos da rodada anterior') ou saem
    novos. Sem --de-novo o rbump concluído é 'já na fila' para sempre, e o preâmbulo não tinha como receber o pedido."""
    rodar = TestScript.rodar

    def montar(self, nome="x-fr", estado="concluido", **kw):
        self.constr(nome, md=md_d1_fr(), entrada=dict(FR))
        salvar_checkout_cakto(os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", nome)); CB.gravar(os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", nome))
        return self.rbump("rbump-" + nome, "CONSTRUCAO/" + nome, estado=estado, origem="constr-" + nome, passo=3,
                          entrada=dict(FR), historico=[{"passo": 2, "nome": "bumps", "ok": True, "nota": u"feito"}], **kw)

    def arquivados(self):
        d = os.path.join(_cfg.FILA_DIR, RB.ARQUIVO_FILA)
        return sorted(os.listdir(d)) if os.path.isdir(d) else []

    def test_de_novo_pede_os_trechos_e_um_pedido_so(self):
        self.montar()
        for args in (("--de-novo",), ("--de-novo", "--enfileirar", "--manter-nossos"), ("--de-novo", "x-fr", "--manter-nossos", "--nossos-novos"),
                     ("--de-novo", "x-fr", "--instrucoes"), ("--de-novo", "x-fr", "--instrucoes", "--enfileirar")):
            rc, out = self.rodar(*args)
            self.assertEqual(rc, 2, (args, out))
        self.assertEqual(self.salvo("rbump-x-fr")["estado"], "concluido")
        self.assertEqual(self.arquivados(), [])

    def test_sem_de_novo_o_concluido_fica_como_esta(self):
        velho = self.montar()
        rc, out = self.rodar("x-fr", "--manter-nossos", "--enfileirar")
        self.assertIn(u"[já na fila] rbump-x-fr", out)
        self.assertEqual(self.salvo("rbump-x-fr"), velho)

    def test_a_lista_diz_o_que_vai_acontecer_e_nao_grava(self):
        self.montar(); antes = sorted(os.listdir(_cfg.FILA_DIR))
        rc, out = self.rodar("--de-novo", "x-fr", "--manter-nossos")
        self.assertEqual(rc, 0, out)
        self.assertIn(u"[refazer] rbump-x-fr | CONSTRUCAO/x-fr | oferta: constr-x-fr", out)
        self.assertIn(u"rbump-x-fr concluido (passo 3) vai para fila/_arquivo/ e o novo entra na rodada 2", out)
        self.assertIn(u"instruções do operador para esta rodada: mantenha exatamente os 3 bumps nossos da rodada anterior", out)
        self.assertIn(u"1 a refazer, 0 rodando", out)
        self.assertEqual(sorted(os.listdir(_cfg.FILA_DIR)), antes)

    def test_enfileirar_arquiva_o_velho_e_grava_o_novo_com_o_pedido(self):
        """O documento de hoje já passa na conferência ('já na regra'): com --de-novo roda assim mesmo, é o pedido dele."""
        velho = self.montar()
        rc, out = self.rodar("--de-novo", "x-fr", "--manter-nossos", "--enfileirar")
        self.assertEqual(rc, 0, out)
        self.assertIn(u"gravados: 1", out)
        arq = self.arquivados()
        self.assertEqual(len(arq), 1)
        self.assertTrue(arq[0].startswith(u"rbump-x-fr.") and arq[0].endswith(u".json"), arq)
        with io.open(os.path.join(_cfg.FILA_DIR, RB.ARQUIVO_FILA, arq[0]), encoding="utf-8") as f: self.assertEqual(json.load(f), velho)
        t = self.salvo("rbump-x-fr")
        self.assertEqual((t["estado"], t["passo"], t["fluxo"], t["prioridade"], t["origem"]), ("pendente", 0, "refazer-bumps", 5, "constr-x-fr"))
        self.assertNotIn("historico", t)
        self.assertEqual(t["refeito_de"], u"_arquivo/" + arq[0])
        en = t["entrada"]
        self.assertEqual((en["rodada"], en["idioma"], en["preco_basico"], en["instrucoes_rodada"]), (2, "fr", u"9,90 €", RB.MANTER_NOSSOS))
        self.assertTrue(en["instrucoes"].startswith(u"PARA ESTA RODADA DOS BUMPS (rodada 2), o operador pediu: mantenha exatamente "
                                                    u"os 3 bumps nossos da rodada anterior (docs/05-bumps-rodada-anterior.md)"), en["instrucoes"])
        self.assertIn(u"DA CONSTRUÇÃO DESTA OFERTA: o principal se chama Kit X", en["instrucoes"])
        # a fila (despachante, painel, bot) enxerga um ticket só: o arquivado mora numa pasta
        self.assertEqual([x["id"] for x in D.tickets(D.REFAZER_BUMPS)], ["rbump-x-fr"])
        self.assertEqual([x["id"] for x in despachante.tickets() if x["id"].startswith("rbump-")], ["rbump-x-fr"])
        # rodar de novo não mexe no que acabou de entrar
        _, out = self.rodar("--de-novo", "x-fr", "--manter-nossos", "--enfileirar")
        self.assertIn(u"[já na fila] rbump-x-fr", out)
        self.assertEqual(len(self.arquivados()), 1)
        # terminada a rodada 2, a 3 leva o outro pedido e as instruções da 2 não passam para ela
        t["estado"] = "concluido"; self.gravar(t)
        _, out = self.rodar("--de-novo", "x-fr", "--nossos-novos", "--enfileirar")
        en = self.salvo("rbump-x-fr")["entrada"]
        self.assertEqual((en["rodada"], en["instrucoes_rodada"]), (3, RB.NOSSOS_NOVOS))
        self.assertNotIn(u"mantenha exatamente", en["instrucoes"])
        self.assertIn(u"gere 3 bumps nossos novos, distantes dos bumps do concorrente", en["instrucoes"])
        self.assertEqual(len(self.arquivados()), 2)

    def test_instrucoes_livres_e_pasta_sem_ticket_da_oferta(self):
        self.pasta("orfa-fr", md=md_d1_fr())
        self.rbump("rbump-orfa-fr", "CONSTRUCAO/orfa-fr", estado="falhou", passo=2,
                   entrada={"titulo": u"orfa", "idioma": "fr", "moeda": "EUR", "preco_basico": u"9,90 €", "rodada": 2,
                            "instrucoes": u"PARA ESTA RODADA DOS BUMPS (rodada 2), o operador pediu: velho.", "instrucoes_rodada": u"velho"})
        rc, out = self.rodar("--de-novo", "orfa", "--instrucoes", u"use o nome Kit Z nos três nossos", "--enfileirar")
        self.assertEqual(rc, 0, out)
        en = self.salvo("rbump-orfa-fr")["entrada"]
        self.assertEqual(en["rodada"], 3)
        self.assertEqual(en["instrucoes"], u"PARA ESTA RODADA DOS BUMPS (rodada 3), o operador pediu: use o nome Kit Z nos três nossos.")
        self.assertEqual((en["idioma"], en["preco_basico"]), ("fr", u"9,90 €"))

    def test_rodando_e_recusado_e_nada_e_arquivado(self):
        a = self.montar("a-fr", estado="em_andamento")
        b = self.montar("b-fr")
        with io.open(os.path.join(_cfg.FILA_DIR, "rbump-b-fr.json.lock"), "w") as f: f.write(u"agente-2 %d" % os.getpid())
        rc, out = self.rodar("--de-novo", "a-fr", "b-fr", "--manter-nossos", "--enfileirar")
        self.assertEqual(rc, 0, out)
        self.assertIn(u"[rodando] rbump-a-fr", out)
        self.assertIn(u"[rodando] rbump-b-fr", out)
        self.assertIn(u"recusado, rode de novo quando ele terminar", out)
        self.assertIn(u"0 a refazer, 2 rodando (recusadas)", out)
        self.assertEqual((self.salvo("rbump-a-fr"), self.salvo("rbump-b-fr")), (a, b))
        self.assertEqual(self.arquivados(), [])

    def test_refazer_rele_o_ticket_antes_de_arquivar(self):
        self.montar()
        r = [x for x in RB.candidatas(["x-fr"], de_novo=True) if x["id"] == "rbump-x-fr"][0]
        self.assertEqual(r["situacao"], u"refazer")
        t = self.salvo("rbump-x-fr"); t["estado"] = "em_andamento"; self.gravar(t)      # o despachante pegou no meio do caminho
        ok, txt = RB.refazer(r)
        self.assertFalse(ok)
        self.assertIn(u"recusado: rbump-x-fr está em_andamento", txt)
        self.assertEqual(self.arquivados(), [])

    def test_na_fila_fica_como_esta(self):
        velho = self.montar(estado="pendente")
        _, out = self.rodar("--de-novo", "x-fr", "--manter-nossos", "--enfileirar")
        self.assertIn(u"[já na fila] rbump-x-fr", out)
        self.assertEqual(self.salvo("rbump-x-fr"), velho)

    def test_a_oferta_e_as_traducoes_andam_juntas(self):
        """O operador (29/09/2026): a que está com a produção dos bumps rodando fica de fora, e as que estão junto dela
        também (a oferta e as traduções -en e -fr)."""
        for nome, tid in (("h-latam", "constr-h-latam"), ("h-latam-en", "trad-en-h-latam"), ("h-latam-fr", "trad-fr-h-latam")):
            self.pasta(nome, md=md_d1_fr())
            self.gravar({"id": tid, "oferta": "CONSTRUCAO/" + nome, "entrada": dict(FR)})
            self.rbump(D.id_derivado(D.REFAZER_BUMPS, tid), "CONSTRUCAO/" + nome, estado="concluido", origem=tid, passo=3)
        self.gravar({"id": "bump-en-h-latam", "oferta": "CONSTRUCAO/h-latam-en", "fluxo": "produzir-bumps", "estado": "em_andamento",
                     "passo": 0, "origem": "trad-en-h-latam"})
        self.montar("k-fr")
        rc, out = self.rodar("--de-novo", "h-latam", "k-fr", "--manter-nossos", "--enfileirar")
        self.assertEqual(rc, 0, out)
        self.assertIn(u"[ocupada] rbump-en-h-latam", out)
        self.assertIn(u"fora desta vez, outro ticket mexe nesta pasta: bump-en-h-latam em_andamento", out)
        for tid in ("rbump-h-latam", "rbump-fr-h-latam"):
            self.assertIn(u"[ocupada] %s" % tid, out)
            self.assertEqual(self.salvo(tid)["estado"], "concluido", tid)
        self.assertIn(u"junto com a oferta em produção: bump-en-h-latam em_andamento (a oferta e as traduções dela andam juntas)", out)
        self.assertIn(u"[refazer] rbump-k-fr", out)
        self.assertEqual([a.split(u".")[0] for a in self.arquivados()], [u"rbump-k-fr"])

    def test_guardar_na_rodada_nova_guarda_o_que_a_rodada_de_antes_entregou(self):
        p = self.pasta("a")
        docs = lambda n: os.path.join(p, "docs", n)
        ler = lambda n: io.open(docs(n), encoding="utf-8").read()
        self.assertEqual(self.rodar("--guardar", p)[0], 0)                                  # a rodada 1 (28/09)
        self.assertEqual(ler("05-bumps-rodada-anterior.md"), LEGADO)
        with io.open(B.caminho(p), "w", encoding="utf-8") as f: f.write(u"RODADA 1")
        rc, out = self.rodar("--guardar", p, "--rodada", "2")
        self.assertEqual(rc, 0, out)
        self.assertEqual(ler("05-bumps-rodada-anterior.md"), u"RODADA 1")                  # é dela que o operador fala
        self.assertEqual(ler("05-bumps-antes-da-rodada-2.md"), u"RODADA 1")
        self.assertEqual(ler("05-bumps-antes-da-rodada-1.md"), LEGADO)                     # a cópia de antes não se perde
        # a retomada do mesmo ticket depois de o passo bumps ter começado a reescrever: a cópia não troca
        with io.open(B.caminho(p), "w", encoding="utf-8") as f: f.write(u"refeito pela metade")
        rc, out = self.rodar("--guardar", p, "--rodada", "2")
        self.assertIn(u"já é o documento de antes da rodada 2: mantido", out)
        self.assertEqual(ler("05-bumps-rodada-anterior.md"), u"RODADA 1")
        # o {rodada} cru (ticket sem a rodada na entrada) é a primeira rodada: só na primeira vez
        rc, out = self.rodar("--guardar", p, "--rodada", "{rodada}")
        self.assertIn(u"já existia: mantido", out)
        self.assertEqual(ler("05-bumps-rodada-anterior.md"), u"RODADA 1")
        self.assertEqual(sorted(f for f in os.listdir(os.path.join(p, "docs")) if f.startswith(u"05-bumps")),
                         [u"05-bumps-antes-da-rodada-1.md", u"05-bumps-antes-da-rodada-2.md", u"05-bumps-rodada-anterior.md", u"05-bumps.md"])
        self.assertEqual(self.rodar("--guardar", p, "--rodada")[0], 2)

    def test_o_preambulo_recebe_o_pedido_da_rodada(self):
        with io.open(os.path.join(_cfg.FLUXOS_DIR, "refazer-bumps.json"), encoding="utf-8") as f: pre = json.load(f)["preambulo"]
        self.assertIn(u"INSTRUÇÕES DO OPERADOR: {instrucoes} (o que ele pediu PARA ESTA RODADA DOS BUMPS, quando houver, vale acima", pre)
        self.assertIn(u"sem tirar a regra: os bumps dele pelo _bumps.json e exatamente 3 nossos", pre)
        self.assertIn(u"ou se as instruções do operador para esta rodada mandarem mantê-lo", pre)
        self.assertNotIn(u"INSTRUÇÕES QUE O OPERADOR DEU NA CONSTRUÇÃO DESTA OFERTA", pre)


class TestRodadaNovaPontaAPonta(Base):
    """A rodada 2 de uma oferta que a rodada 1 já deixou na regra: o operador manda manter os 3 nossos. O guardar põe o
    documento da rodada 1 no 05-bumps-rodada-anterior.md, e o prompt do passo bumps leva o pedido dele."""

    def setUp(self):
        super(TestRodadaNovaPontaAPonta, self).setUp()
        self.prompts, self.anterior_na_hora = [], None
        for alvo, kw in ((agente.drive, dict(sincronizar=lambda *a, **k: None)), (agente.time, dict(sleep=lambda *a: None)),
                         (agente.claude_cli, dict(rodar=self.claude))):
            p = mock.patch.multiple(alvo, **kw); p.start(); self.addCleanup(p.stop)
        self.dir = self.pasta("x-fr", md=md_d1_fr())
        with io.open(os.path.join(self.dir, "docs", "05-bumps-rodada-anterior.md"), "w", encoding="utf-8") as f: f.write(LEGADO)
        salvar_checkout_cakto(self.dir); CB.gravar(self.dir)
        self.gravar({"id": "constr-x-fr", "oferta": "CONSTRUCAO/x-fr", "entrada": dict(FR)})
        self.rbump("rbump-x-fr", "CONSTRUCAO/x-fr", estado="concluido", origem="constr-x-fr", passo=3, entrada=dict(FR))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(RB.main(["--de-novo", "x-fr", "--manter-nossos", "--enfileirar"]), 0)

    def claude(self, prompt, pasta, **k):
        self.prompts.append(prompt)
        with io.open(os.path.join(pasta, "docs", "05-bumps-rodada-anterior.md"), encoding="utf-8") as f: self.anterior_na_hora = f.read()
        with io.open(os.path.join(pasta, "docs", "05-bumps.md"), "w", encoding="utf-8") as f: f.write(com_copy(md_d1_fr(), COPY_FR))
        return {"ok": True, "limite": False, "texto": u"pronto"}

    def test_a_rodada_2_mantem_os_nossos_da_rodada_1(self):
        agente.executar(agente.carregar("rbump-x-fr"))
        t = agente.carregar("rbump-x-fr")
        self.assertEqual(t["estado"], "concluido", t.get("historico"))
        self.assertIn(u"guardado: docs/05-bumps-rodada-anterior.md (o documento da rodada 1, para a rodada 2)", t["historico"][0]["nota"])
        self.assertEqual(self.anterior_na_hora, md_d1_fr())
        self.assertEqual(len(self.prompts), 1)
        p = self.prompts[0]
        self.assertIn(u"INSTRUÇÕES DO OPERADOR: PARA ESTA RODADA DOS BUMPS (rodada 2), o operador pediu: mantenha exatamente os 3 "
                      u"bumps nossos da rodada anterior (docs/05-bumps-rodada-anterior.md)", p)
        self.assertIn(u"DA CONSTRUÇÃO DESTA OFERTA: o principal se chama Kit X", p)
        self.assertNotIn(u"{instrucoes}", p)
        with io.open(agente.log_ticket(t), encoding="utf-8") as f: self.assertIn(u"--rodada 2", f.read())
        with io.open(os.path.join(self.dir, "docs", "05-bumps-antes-da-rodada-1.md"), encoding="utf-8") as f: self.assertEqual(f.read(), LEGADO)


if __name__ == "__main__":
    unittest.main()
