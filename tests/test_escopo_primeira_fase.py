# -*- coding: utf-8 -*-
"""Primeira fase: o fluxo que monta a página e as 30 amostras não pode fazer o trabalho do entregável completo.

Por que existe: no trad-en-02 (levar-idioma) o passo pacote-depoimentos gastou a 1a tentativa traduzindo os 6 bônus
e a carga do carrossel (80 turnos) e a 2a, numa sessão nova que achou os depoimentos prontos, traduziu as 94 páginas
que faltavam, trocou o build para TODAS_AS_PAGINAS e deixou 124 prompts em Entregavel/prompts com só 30 imagens. O
conferir-imagens queimou o Codex três vezes com "faltam 94 peças". A causa foi o prompt: o preâmbulo apresentava os
passos como as fases da skill ("3 entregáveis" é o produto inteiro na skill), mandava não deixar nada do idioma de
origem no entregável e nos bônus, e o IDIOMA.md listava src/ e Bonus/ inteiros como "precisa ser traduzido". O
pacote-depoimentos do levar-idioma falhou em 18 de 26 rodadas assim, e o manifesto de toda tradução gravava em
docs/10-traducao.md o plano de traduzir e gerar o produto inteiro. Agora o escopo está escrito (preâmbulo, manifesto,
IDIOMA.md), e o motor para o fluxo, sem repetir nada, quando Entregavel/prompts passa da primeira fase sem o operador
ter liberado o completo.
"""
import io, json, os, tempfile, unittest
try:
    from unittest import mock
except ImportError:  # pragma: no cover
    import mock

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
import agente
from motor import config as _cfg, contas
from construcao import traduzir

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIMEIRA_FASE = ("construir-oferta", "construir-idioma", "levar-idioma")
FASES_LIBERADAS = ("completar-entregavel", "completar-entregavel-idioma", "produzir-bonus", "produzir-bonus-idioma")


def fluxo(nome):
    with io.open(os.path.join(RAIZ, "fluxos", nome + ".json"), encoding="utf-8") as f: return json.load(f)


def escrever(caminho, texto=u"x\n"):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with io.open(caminho, "w", encoding="utf-8") as f: f.write(texto)


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        self.t = {"id": "trad-en-oferta-x", "oferta": "CONSTRUCAO/oferta-x-en", "fluxo": "levar-idioma", "prioridade": 2,
                  "estado": "pendente", "passo": 0, "historico": [], "entrada": {"idioma": "en", "modo": "traducao"}}
        self.dest = os.path.join(_cfg.OFERTAS_DIR, self.t["oferta"])
        self.c = {"oferta_dir": self.dest}

    def tearDown(self):
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = self._orig

    def prompts(self, n, pasta=None):
        """Deixa exatamente n prompts em Entregavel/prompts da pasta (a da oferta, se nenhuma)."""
        d = os.path.join(pasta or self.dest, "Entregavel", "prompts")
        if os.path.isdir(d):
            for f in os.listdir(d): os.remove(os.path.join(d, f))
        for i in range(1, n + 1): escrever(os.path.join(d, "%03d-pagina.txt" % i))


class TestGuarda(Base):
    FL = {"primeira_fase_desde": "entregavel-amostras",
          "passos": [{"nome": "manifesto"}, {"nome": "entregavel-amostras"}, {"nome": "pacote-depoimentos"}, {"nome": "entrega"}]}

    def fora(self, passo, rodou=True, fl=None):
        return agente.fora_da_primeira_fase(fl or self.FL, dict(self.t, passo=passo), self.c, rodou)

    def test_primeira_fase_inteira_passa(self):
        self.prompts(30)
        for i in range(4):
            self.assertIsNone(self.fora(i), i)
            self.assertIsNone(self.fora(i, rodou=False), i)

    def test_passo_depois_das_amostras_com_o_entregavel_inteiro_para(self):
        self.prompts(124)
        for i in (2, 3):
            for rodou in (True, False):
                nota = self.fora(i, rodou)
                self.assertIn(u"fora do escopo", nota)
                self.assertIn(u"124 prompts", nota)
                self.assertIn(u"completar-entregavel", nota)
                # antes da página pronta o painel recusa liberar o completo: a nota não oferece esse botão como saída
                self.assertIn(u"com a página pronta", nota)
                self.assertNotIn(u"libere o entregável completo", nota)

    def test_o_proprio_passo_das_amostras_so_responde_depois_de_rodar(self):
        """Na tradução a pasta chega com as páginas todas copiadas da origem, e é ele que refaz o build na primeira fase."""
        self.prompts(124)
        self.assertIsNone(self.fora(1, rodou=False))
        self.assertIn(u"fora do escopo", self.fora(1))

    def test_antes_das_amostras_nao_conta(self):
        self.prompts(124)
        self.assertIsNone(self.fora(0))
        self.assertIsNone(self.fora(0, rodou=False))

    def test_fluxo_sem_a_marca_nao_conta(self):
        self.prompts(124)
        self.assertIsNone(self.fora(2, fl={"passos": self.FL["passos"]}))

    def test_sem_pasta_de_prompts_passa(self):
        self.assertIsNone(self.fora(2))

    def test_entregavel_completo_liberado_pelo_operador_passa(self):
        """Com o compl-* na fila a fase 2 roda na mesma pasta, às vezes enquanto a construção ainda está na entrega."""
        self.prompts(124)
        agente.salvar({"id": "compl-en-outra", "oferta": "CONSTRUCAO/outra-en", "fluxo": "completar-entregavel-idioma"})
        self.assertIn(u"fora do escopo", self.fora(2))
        agente.salvar({"id": "compl-en-oferta-x", "oferta": self.t["oferta"], "fluxo": "completar-entregavel-idioma"})
        self.assertIsNone(self.fora(2))


class TestConferirSemRepetir(Base):
    """Peça que falta na conferência não se resolve conferindo de novo: uma passada de geração só nos pacotes com buraco e a
    conferência de novo neles (bump-NN-fichas falhou no conferir-bumps com "faltam 28 peças"); se ainda faltar, o passo falha uma
    vez, sem queimar Codex."""

    def setUp(self):
        super(TestConferirSemRepetir, self).setUp()
        agente.salvar(self.t); escrever(os.path.join(self.dest, "Entregavel", "PROMPT-CODEX.txt"))
        self.chamadas, self.respostas, self.pastas_vistas = [], [], []
        def rodar_varios(pastas, **k):
            self.chamadas.append(k.get("conferir")); self.pastas_vistas.append(list(pastas))
            r = {"faltam": self.faltam, "limite": False, "minutos": 1, "texto": u""}
            if self.respostas: r.update(self.respostas.pop(0))
            return r
        for alvo, kw in ((agente, dict(carregar_fluxo=lambda nome: self.fl)), (agente.telegram, dict(avisar=lambda *a, **k: None)),
                         (agente.drive, dict(sincronizar=lambda *a, **k: None)), (agente.time, dict(sleep=lambda *a: None)),
                         (agente.codex_cli, dict(rodar_varios=rodar_varios, faltando=lambda *a, **k: True))):
            p = mock.patch.multiple(alvo, **kw); p.start(); self.addCleanup(p.stop)

    def rodar(self, conferir):
        self.fl = {"nome": "teste", "avisar_passos": False, "passos": [{"nome": "conferir", "tipo": "codex", "pasta": "Entregavel", "conferir": conferir}]}
        agente.executar(agente.carregar(self.t["id"]))
        return agente.carregar(self.t["id"])

    def test_conferencia_com_peca_faltando_falha_uma_vez_so(self):
        """A passada de geração não completou: não confere de novo nem repete o passo."""
        self.faltam = ["Entregavel/prompts/031-x.txt"] * 94
        t = self.rodar(True)
        self.assertEqual((t["estado"], len(t["historico"]), self.chamadas), ("falhou", 1, [True, False]))
        self.assertIn(u"faltam 94 peças mesmo depois de uma passada de geração", t["historico"][0]["nota"])

    def test_conferencia_com_peca_faltando_gera_e_confere_de_novo(self):
        self.faltam = []
        self.respostas = [{"faltam": ["Bumps/_capas/01/capa.png"] * 28}, {}, {}]
        t = self.rodar(True)
        self.assertEqual((t["estado"], len(t["historico"]), self.chamadas), ("concluido", 1, [True, False, True]))
        self.assertIn(u"gerado(s) de novo antes de conferir", t["historico"][0]["nota"])

    def test_geracao_extra_so_nos_pacotes_com_buraco(self):
        escrever(os.path.join(self.dest, "Bonus", "PROMPT-CODEX.txt"))
        self.fl = {"nome": "teste", "avisar_passos": False, "passos": [{"nome": "conferir", "tipo": "codex", "pastas": ["Entregavel", "Bonus"], "conferir": True}]}
        self.faltam, self.respostas = [], [{"faltam": ["Bonus/prompts/01.txt"]}]
        with mock.patch.object(agente.codex_cli, "faltando", side_effect=lambda p, so=None: p.endswith("Bonus")):
            agente.executar(agente.carregar(self.t["id"]))
        self.assertEqual(agente.carregar(self.t["id"])["estado"], "concluido")
        self.assertEqual(len(self.pastas_vistas[0]), 2)
        self.assertEqual([[os.path.basename(p) for p in ps] for ps in self.pastas_vistas[1:]], [["Bonus"], ["Bonus"]])

    def test_segunda_conferencia_ainda_com_falta_falha_uma_vez_so(self):
        self.faltam = []
        self.respostas = [{"faltam": ["x"] * 3}, {}, {"faltam": ["x"]}]
        t = self.rodar(True)
        self.assertEqual((t["estado"], len(t["historico"]), self.chamadas), ("falhou", 1, [True, False, True]))
        self.assertIn(u"faltam 1 peças mesmo depois", t["historico"][0]["nota"])

    def test_limite_na_geracao_extra_nao_falha_o_ticket(self):
        self.faltam = []
        self.respostas = [{"faltam": ["x"] * 3}, {"limite": True, "texto": u"usage limit"}]
        passo = {"nome": "conferir", "tipo": "codex", "pasta": "Entregavel", "conferir": True}
        estado, nota = agente.passo_codex(passo, {}, agente.carregar(self.t["id"]), self.c)
        self.assertEqual((estado, self.chamadas), ("limite", [True, False]))
        self.respostas = [{"faltam": ["x"]}, {"deslogado": True, "limite": True, "texto": u"login"}]
        estado, nota = agente.passo_codex(passo, {}, agente.carregar(self.t["id"]), self.c)
        self.assertEqual(estado, "limite"); self.assertIn(u"DESLOGADO", nota)

    def test_primeira_fase_estourada_nao_gera_nada(self):
        """A passada extra não gera peça fora da primeira fase: o guarda roda antes do passo e o Codex nem é chamado."""
        self.faltam = ["x"]
        with mock.patch.object(agente, "fora_da_primeira_fase", return_value=u"fora do escopo da primeira fase"):
            t = self.rodar(True)
        self.assertEqual((t["estado"], self.chamadas), ("falhou", []))

    def test_geracao_com_peca_faltando_continua_repetindo(self):
        self.faltam = ["Entregavel/prompts/031-x.txt"]
        t = self.rodar(False)
        self.assertEqual(t["estado"], "falhou")
        self.assertEqual(len(t["historico"]), 3)   # como antes: a geração pode completar numa nova tentativa

    def test_conferencia_sem_falta_passa(self):
        self.faltam = []
        self.assertEqual(self.rodar(True)["estado"], "concluido")


class TestExecutar(Base):
    """O motor inteiro, com o claude falso: o que cada passo grava é o que o teste manda."""

    def setUp(self):
        super(TestExecutar, self).setUp()
        agente.salvar(self.t)
        self.fl = {"nome": "teste", "avisar_passos": False, "preambulo": "", "primeira_fase_desde": "entregavel-amostras",
                   "passos": [{"nome": "entregavel-amostras", "tipo": "claude", "prompt": "30", "tentativas": 1},
                              {"nome": "pacote-depoimentos", "tipo": "claude", "prompt": "depoimentos"},
                              {"nome": "entrega", "tipo": "claude", "prompt": "entrega"}]}
        self.feito, self.chamados, self.prompts_vistos = {}, [], []
        for alvo, kw in ((agente, dict(carregar_fluxo=lambda nome: self.fl)), (agente.telegram, dict(avisar=lambda *a, **k: None)),
                         (agente.drive, dict(sincronizar=lambda *a, **k: None)), (agente.time, dict(sleep=lambda *a: None)),
                         (agente.claude_cli, dict(rodar=self.claude))):
            p = mock.patch.multiple(alvo, **kw); p.start(); self.addCleanup(p.stop)

    def claude(self, prompt, *a, **k):
        self.prompts_vistos.append(prompt)
        passo = prompt.strip().split(u"\n\nO MOTOR RECUSOU")[0]
        self.chamados.append(passo)
        faz = self.feito.get(passo) or []
        n, ok = faz.pop(0) if faz else (None, True)
        if n is not None: self.prompts(n)
        return {"ok": ok, "limite": False, "texto": u"pronto"}

    def rodar(self):
        agente.executar(agente.carregar(self.t["id"]))
        return agente.carregar(self.t["id"])

    def test_trad_en_02_o_passo_que_monta_o_entregavel_inteiro_para_o_fluxo_na_hora(self):
        """O passo que estourou fica ok (a saída dele está pronta); o seguinte nem roda e o fluxo para ali."""
        self.feito = {"30": [(30, True)], "depoimentos": [(124, True)]}
        t = self.rodar()
        self.assertEqual((t["estado"], t["passo"]), ("falhou", 2))
        self.assertEqual(self.chamados, ["30", "depoimentos"])          # sem repetir o passo e sem rodar a entrega
        self.assertIn(u"fora do escopo", t["historico"][-1]["nota"])
        self.assertEqual([h["ok"] for h in t["historico"]], [True, True, False])

    def test_retomar_depois_de_voltar_o_build_nao_paga_de_novo_o_passo_que_estourou(self):
        self.feito = {"30": [(30, True)], "depoimentos": [(124, True)]}
        self.rodar()
        self.prompts(30)                                                 # o operador voltou o build para a primeira fase
        t = agente.carregar(self.t["id"]); t["estado"] = "pendente"; agente.salvar(t)
        self.assertEqual(self.rodar()["estado"], "concluido")
        self.assertEqual(self.chamados, ["30", "depoimentos", "entrega"])

    def test_amostras_que_montam_o_entregavel_inteiro_repetem_sabendo_o_motivo(self):
        """trad-*-NN-apicultura e NN-poda: o build copiado da origem empacotou 94 e 127; o passo é recusado e repete."""
        self.feito = {"30": [(124, True), (30, True)]}
        t = self.rodar()
        self.assertEqual(t["estado"], "concluido")
        self.assertEqual(self.chamados, ["30", "30", "depoimentos", "entrega"])
        self.assertFalse(t["historico"][0]["ok"])
        self.assertIn(u"fora do escopo", t["historico"][0]["nota"])
        self.assertIn(u"O MOTOR RECUSOU A TENTATIVA ANTERIOR DESTE PASSO: fora do escopo", self.prompts_vistos[1])
        self.assertNotIn(u"MOTOR RECUSOU", self.prompts_vistos[0])
        self.assertNotIn(u"MOTOR RECUSOU", self.prompts_vistos[2])      # a recusa é do passo, não vaza para o seguinte
        self.assertNotIn("recusa", t)                                  # o passo deu certo: a recusa sai do ticket

    def test_amostras_que_insistem_no_entregavel_inteiro_falham_nelas(self):
        self.fl["passos"][0]["tentativas"] = 5
        self.feito = {"30": [(124, True), (124, True), (124, True)]}
        t = self.rodar()
        self.assertEqual((t["estado"], t["passo"]), ("falhou", 0))
        self.assertEqual(self.chamados, ["30", "30"])                     # a recusa de escopo repete uma vez só
        self.assertEqual(t["recusa"]["passo"], 0)                       # e fica no ticket para o retomar

    def test_pagina_fora_da_lista_do_docs_08_tambem_e_recusada(self):
        """Numa das ofertas a primeira fase é 001-024 + 029, 040, 052, 063, 075, 085: 30 prompts de 001 a 030 não servem."""
        escrever(os.path.join(self.dest, "docs", "08-entregavel.md"), u"**Primeira fase:** " + u", ".join(
            u"%03d" % n for n in list(range(1, 25)) + [29, 40, 52, 63, 75, 85]) + u"\n")
        self.feito = {"30": [(30, True), (30, True)]}
        t = self.rodar()
        self.assertEqual((t["estado"], t["passo"]), ("falhou", 0))
        self.assertIn(u"fora da lista 'Primeira fase': 025, 026, 027, 028, 030", t["historico"][-1]["nota"])

    def test_saida_que_nao_apareceu_vai_junto_na_proxima_tentativa(self):
        self.fl["passos"][0]["saida_esperada"] = ["docs/08-entregavel.md"]
        self.feito = {"30": [(30, True), (30, True)]}
        orig = self.claude
        def claude(prompt, *a, **k):
            r = orig(prompt, *a, **k)
            if len(self.chamados) == 2: escrever(os.path.join(self.dest, "docs", "08-entregavel.md"))
            return r
        with mock.patch.object(agente.claude_cli, "rodar", claude):
            t = self.rodar()
        self.assertEqual(t["estado"], "concluido")
        self.assertIn(u"saída esperada não apareceu", self.prompts_vistos[1])

    def test_a_recusa_sobrevive_ao_limite_da_conta(self):
        self.feito = {"30": [(124, True), (30, True)]}
        orig, n = self.claude, [0]
        def claude(prompt, *a, **k):
            n[0] += 1
            if n[0] == 2: self.prompts_vistos.append(prompt); return {"ok": False, "limite": True, "texto": u"limite"}
            return orig(prompt, *a, **k)
        with mock.patch.object(agente.claude_cli, "rodar", claude), mock.patch.object(agente.contas, "escolher", lambda tipo: True):
            t = self.rodar()
        self.assertEqual(t["estado"], "concluido")
        self.assertIn(u"MOTOR RECUSOU", self.prompts_vistos[1])          # a tentativa que bateu no limite
        self.assertIn(u"MOTOR RECUSOU", self.prompts_vistos[2])          # e a que rodou de verdade depois dela

    def test_o_ultimo_passo_que_estoura_falha_ele_mesmo(self):
        """Sem passo seguinte para travar, a entrega que monta o entregável inteiro não conclui o ticket."""
        self.feito = {"30": [(30, True)], "entrega": [(124, True)]}
        t = self.rodar()
        self.assertEqual((t["estado"], t["passo"]), ("falhou", 2))
        self.assertEqual(self.chamados, ["30", "depoimentos", "entrega"])
        self.assertIn(u"fora do escopo", t["historico"][-1]["nota"])

    def test_retomar_com_o_escopo_estourado_volta_para_as_amostras(self):
        """Os trad-*-01/11 parados no passo seguinte às amostras: o "Tentar de novo" refaz as amostras sabendo o motivo."""
        self.prompts(124)
        self.t.update(estado="pendente", passo=1); agente.salvar(self.t)
        self.feito = {"30": [(30, True)]}
        t = self.rodar()
        self.assertEqual(t["estado"], "concluido")
        self.assertEqual(self.chamados, ["30", "depoimentos", "entrega"])
        self.assertIn(u"O MOTOR RECUSOU A TENTATIVA ANTERIOR DESTE PASSO: fora do escopo", self.prompts_vistos[0])
        self.assertIn(u"voltou para entregavel-amostras", t["historico"][0]["nota"])

    def test_a_volta_para_as_amostras_tem_limite(self):
        self.prompts(124)
        self.t.update(estado="pendente", passo=1, voltas_amostras=2); agente.salvar(self.t)
        t = self.rodar()
        self.assertEqual((t["estado"], t["passo"]), ("falhou", 1))
        self.assertEqual(self.chamados, [])

    def test_o_fluxo_normal_passa(self):
        self.feito = {"30": [(30, True)]}
        t = self.rodar()
        self.assertEqual(t["estado"], "concluido")
        self.assertEqual(self.chamados, ["30", "depoimentos", "entrega"])

    def test_amostras_que_falham_com_a_copia_da_origem_ainda_repetem(self):
        """A pasta da tradução chega com as 124 da origem; a tentativa que morre antes do build não é escopo estourado."""
        self.prompts(124)
        self.feito = {"30": [(None, False), (30, True)]}
        t = self.rodar()
        self.assertEqual(t["estado"], "concluido")
        self.assertEqual(self.chamados, ["30", "30", "depoimentos", "entrega"])

    def test_com_o_completo_liberado_o_fluxo_segue(self):
        agente.salvar({"id": "compl-en-oferta-x", "oferta": self.t["oferta"], "fluxo": "completar-entregavel-idioma"})
        self.feito = {"30": [(30, True)], "depoimentos": [(124, True)]}
        self.assertEqual(self.rodar()["estado"], "concluido")


class TestFluxos(Base):
    def test_os_fluxos_da_primeira_fase_marcam_o_passo_das_amostras(self):
        for nome in PRIMEIRA_FASE:
            fl = fluxo(nome)
            self.assertEqual(fl.get("primeira_fase_desde"), "entregavel-amostras", nome)
            self.assertIn("entregavel-amostras", [p["nome"] for p in fl["passos"]], nome)

    def test_as_fases_que_o_operador_libera_nao_tem_a_trava(self):
        for nome in FASES_LIBERADAS: self.assertNotIn("primeira_fase_desde", fluxo(nome), nome)

    def test_levar_idioma_real_com_a_copia_da_origem(self):
        """A tradução de uma origem já completa chega com 124 prompts: nada trava até as amostras; depois, só com 30."""
        fl = fluxo("levar-idioma")
        nomes = [p["nome"] for p in fl["passos"]]
        i0 = nomes.index("entregavel-amostras")
        self.prompts(124)
        for i in range(len(nomes)):
            nota = agente.fora_da_primeira_fase(fl, dict(self.t, passo=i), self.c, rodou=False)
            self.assertEqual(nota is None, i <= i0, nomes[i])
        self.prompts(30)
        for i in range(len(nomes)):
            self.assertIsNone(agente.fora_da_primeira_fase(fl, dict(self.t, passo=i), self.c), nomes[i])

    def test_as_amostras_da_traducao_dizem_que_o_pacote_e_so_a_primeira_fase(self):
        p = next(x for x in fluxo("levar-idioma")["passos"] if x["nome"] == "entregavel-amostras")["prompt"]
        for trecho in (u"O PACOTE DESTA FASE É SÓ A PRIMEIRA FASE", u"PRIMERA_FASE quando a origem escreveu o nome no idioma dela",
                       u"sem apagar página nenhuma do conteudo.py", u"nem no idioma da origem"):
            self.assertIn(trecho, p)

    def test_lista_primeira_fase_le_o_docs_08(self):
        d = os.path.join(self.dest, "docs", "08-entregavel.md")
        self.assertIsNone(agente.lista_primeira_fase(self.dest))
        escrever(d, u"# Entregável\n**Lista de números (Primeira fase):** 001, 009, 010, 011, 012, 021\n")
        self.assertEqual(agente.lista_primeira_fase(self.dest), {1, 9, 10, 11, 12, 21})
        escrever(d, u"Nesta fase saem só as 30 páginas da primeira fase.\n")
        self.assertIsNone(agente.lista_primeira_fase(self.dest))
        # NN-fichas-en e NN-apicultura-latam: a lista quebra de linha
        escrever(d, u"**Primeira fase:** 001, 002, 003, 004, 005, 006,\n007, 008, 009, 010.\n\n**Carrossel:** 002, 005, 006, 007, 009.\n")
        self.assertEqual(agente.lista_primeira_fase(self.dest), set(range(1, 11)))
        escrever(d, u"## 4. Primeira fase: as 30 páginas desta rodada\n\ntexto\n")
        self.assertIsNone(agente.lista_primeira_fase(self.dest))
        # NN-videira-fr: rótulo com parêntese numérico; a frase de baixo tem números mas não é a lista
        escrever(d, u"**Primeira fase (30 páginas):** 001, 002, 003, 025, 038, 053\n\n"
                    u"**Como a primeira fase foi montada** (igual à origem): capa (001), as páginas 002 e 003\n")
        self.assertEqual(agente.lista_primeira_fase(self.dest), {1, 2, 3, 25, 38, 53})
        escrever(d, u"**Como a primeira fase foi montada**: capa (001), abertura (002), 003, 004 e 005\n")
        self.assertIsNone(agente.lista_primeira_fase(self.dest))

    def test_o_preambulo_da_traducao_diz_o_escopo(self):
        fl = fluxo("levar-idioma")
        pre = fl["preambulo"]
        for chave in (u"CADA PASSO FAZ SÓ O QUE O PROMPT DELE PEDE", u"30 páginas da PRIMEIRA FASE", u"completar-entregavel-idioma",
                      u"produzir-bonus-idioma", u"src/bonus/", u"rodar_codex.py", u"acabou os turnos"):
            self.assertIn(chave, pre, chave)
        # a regra de não sobrar idioma de origem vale para o que o fluxo entrega, não para o produto inteiro
        self.assertNotIn(u"(página, entregável, bônus, bumps, capas, mockups, depoimentos)", pre)
        self.assertIn(u"do que este fluxo entrega (página, as 30 páginas da primeira fase", pre)
        self.assertIn(u"3 entregáveis (neste fluxo, só as 30 páginas da primeira fase do principal)", pre)
        depo = next(p for p in fl["passos"] if p["nome"] == "pacote-depoimentos")["prompt"]
        self.assertTrue(depo.startswith(u"Este passo é só o pacote dos depoimentos"), depo[:80])
        for pasta in (u"src/", u"Entregavel/prompts/", u"Bonus/", u"Mockups/"): self.assertIn(pasta, depo.split(u"DEPOIMENTO")[0], pasta)

    def test_o_manifesto_diz_o_fluxo_de_cada_peca(self):
        """O docs/10-traducao.md que o manifesto grava é lido por todo passo seguinte: ele não pode planejar o produto
        inteiro neste fluxo (todas as traduções gravavam "as 124 imagens são geradas de novo" e os bônus na fase 3)."""
        pr = next(p for p in fluxo("levar-idioma")["passos"] if p["nome"] == "manifesto")["prompt"]
        inv = pr.split(u"(2) VOCABULÁRIO")[0]
        self.assertNotIn(u"liste toda peça que precisa sair em {idioma_nome}", inv)
        for chave in (u"QUAL FLUXO", u"ESTE FLUXO (levar-idioma)", u"só as 30 páginas da primeira fase",
                      u"completar-entregavel-idioma leva as demais páginas", u"produzir-bonus-idioma leva o miolo de cada bônus",
                      u"src/bonus/ e Bonus/", u"produzir-bumps", u"nunca escreva que este fluxo traduz"):
            self.assertIn(chave, inv, chave)
        self.assertIn(u"a lista de peças com o fluxo que leva cada uma", pr)

    def test_idioma_md_separa_o_que_e_deste_fluxo(self):
        origem = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "oferta-x")
        for rel in ("pagina/index.html", "src/entregavel/conteudo.py", "src/bonus/conteudo.py", "Bonus/b1/prompts/01.txt"):
            escrever(os.path.join(origem, rel))
        self.prompts(124, origem)
        self.t["entrada"].update(origem_dir=origem, origem_idioma="es"); agente.salvar(self.t)
        self.assertEqual(traduzir.preparar(self.t["id"]), 0)
        with io.open(os.path.join(self.dest, "IDIOMA.md"), encoding="utf-8") as f: txt = f.read()
        agora, depois = txt.split(u"## O que continua em")[0], txt.split(u"## O que continua em")[1].split(u"## O que não veio")[0]
        self.assertIn(u"só as 30 páginas da primeira fase", agora)
        self.assertIn(u"src/mockups/ e Mockups/", agora)
        for fora in (u"Bonus/", u"- docs/", u"00-origem/"): self.assertNotIn(fora, agora, fora)   # não é pendência deste fluxo
        self.assertIn(u"docs/ e ENTREGA.md", txt.split(u"de propósito")[1])
        for chave in (u"completar-entregavel-idioma", u"produzir-bonus-idioma", u"src/bonus/ e Bonus/", u"b1"):
            self.assertIn(chave, depois, chave)


class TestMemoriaAutomatica(unittest.TestCase):
    def test_o_claude_do_motor_roda_sem_memoria_automatica(self):
        """Nome e semântica conferidos no pacote instalado: CLAUDE_CODE_DISABLE_AUTO_MEMORY verdadeiro desliga."""
        env = contas.env_para("claude", {"dir": "/x/.claude-b"}, base={"PATH": "/bin"})
        self.assertEqual((env["CLAUDE_CONFIG_DIR"], env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"]), ("/x/.claude-b", "1"))
        env = contas.env_para("codex", {"dir": "/x/.codex"}, base={"PATH": "/bin"})
        self.assertNotIn("CLAUDE_CODE_DISABLE_AUTO_MEMORY", env)
        self.assertEqual(env["CODEX_HOME"], "/x/.codex")


if __name__ == "__main__":
    unittest.main()
