# -*- coding: utf-8 -*-
"""A versão em pt-BR dos order bumps para o operador (pedido de 29/09/2026): numa oferta que não é em português, o nome
e a copy do checkout de cada bump chegam traduzidos no docs/05-bumps-ptbr.json, que o painel mostra com o original
embaixo. O leitor (construcao/bumps.py: com_ptbr, divergencias_ptbr, completo_ptbr, modelo_ptbr, --conferir-ptbr), o
passo bumps dos quatro fluxos que também grava o arquivo (e só avisa quando ele falta), o fluxo traduzir-bumps-ptbr para
as ofertas prontas, o script manutencao/bumps_ptbr.py que enfileira um tbump-* por pasta, e o prefixo novo no painel
e no despachante.

Por que existe: o operador analisa os bumps das ofertas -latam, -en e -fr lendo espanhol, inglês e francês, e pediu
para ver tudo em português sem ter de traduzir."""
import contextlib, io, json, os, subprocess, sys, unittest
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock
from tests.test_refazer_bumps import Base
import agente, despachante
from motor import config as _cfg
from construcao import bumps as B
from manutencao import bumps_ptbr as BP
from painel import dados as D, telas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# uma oferta em inglês: o bump 1 com a copy do checkout nos sete campos, o 2 com a copy corrida de antes do molde
MD_EN = u"""# 05 · Order bumps

## Bumps do concorrente

Concorrente: não conferido (sem checkout).

## Bumps nossos

### ORDER BUMP 1: "Fig Tree Guides"
**Preço: $4.90**
**Origem do bump: nosso**

**Copy do checkout:**
- Chamada: I WANT THE FIG TREES TOO
- Nome: Fig Tree Guides
- Preço: $4.90
- Abertura: Grab this one too:
- Parágrafo 1: Forty fig tree cases, in the grower's own words.
- Parágrafo 2: Stop turning potted figs away.
- Fechamento: Add it for just $4.90.

### ORDER BUMP 2: "Pear Tree Guides"
**Preço: $3.90**
**Origem do bump: nosso**

**Copy do checkout (EN, pronta para colar)**

> Pear trees come in too. Same method, built for them. Add it for $3.90.
"""

PTBR_1 = {"n": 1, "original": u"Fig Tree Guides", "nome": u"Cartilha de Figueiras de Vaso", "chamada": u"QUERO AS FIGUEIRAS TAMBÉM",
          "abertura": u"Leve este também:", "paragrafo_1": u"Quarenta casos de figueira, nas palavras do produtor.",
          "paragrafo_2": u"Pare de recusar figueira de vaso.", "fechamento": u"Adicione por apenas $4.90."}
PTBR_2 = {"n": 2, "original": u"Pear Tree Guides", "nome": u"Cartilha de Pereiras de Quintal",
          "copy_corrida": u"Pereiras de quintal também chegam. O mesmo método, feito para elas. Adicione por $3.90."}


class BaseP(Base):
    def oferta(self, nome=u"x-latam-en", md=MD_EN, ptbr=None):
        p = self.pasta(nome, md)
        if ptbr is not None: self.sidecar(p, ptbr)
        return p

    def sidecar(self, p, conteudo):
        with io.open(os.path.join(p, B.PTBR), "w", encoding="utf-8") as f:
            f.write(conteudo if isinstance(conteudo, str) else json.dumps(conteudo, ensure_ascii=False))

    def completo(self):
        return {"idioma": "en", "bumps": {"01-fig-tree-guides": dict(PTBR_1), "02-pear-tree-guides": dict(PTBR_2)}}


# ---------- construcao/bumps.py: o leitor ----------
class TestLeitor(BaseP):
    def test_cada_bump_leva_a_traducao_pela_chave(self):
        bs = B.com_ptbr(self.oferta(ptbr=self.completo()))
        self.assertEqual([b["id"] for b in bs], ["01-fig-tree-guides", "02-pear-tree-guides"])
        self.assertEqual(bs[0]["ptbr"]["nome"], u"Cartilha de Figueiras de Vaso")
        self.assertEqual(bs[0]["ptbr"]["paragrafo_2"], u"Pare de recusar figueira de vaso.")
        self.assertEqual(bs[1]["ptbr"]["copy_corrida"], PTBR_2["copy_corrida"])
        self.assertEqual(bs[0]["nome"], u"Fig Tree Guides")                 # o original continua onde estava

    def test_sem_o_arquivo_ou_com_json_quebrado_o_bump_fica_sem_traducao(self):
        self.assertEqual([b["ptbr"] for b in B.com_ptbr(self.oferta())], [None, None])
        p = self.oferta(u"y-en", ptbr=u"{isto não é json")
        self.assertEqual([b["ptbr"] for b in B.com_ptbr(p)], [None, None])

    def test_chave_com_outro_slug_casa_pelo_nome_original(self):
        d = {"bumps": {"1-figueira": dict(PTBR_1), "bump-2": dict(PTBR_2)}}
        bs = B.com_ptbr(self.oferta(ptbr=d))
        self.assertEqual([b["ptbr"]["nome"] for b in bs], [PTBR_1["nome"], PTBR_2["nome"]])

    def test_entrada_de_outra_rodada_nao_vale(self):
        # a mesma chave, mas o "original" é de um bump que não existe mais; e o número contradiz o nome original
        velho = dict(PTBR_1, original=u"Potted Fig Pack")
        d = {"bumps": {"01-fig-tree-guides": velho, "x": dict(PTBR_2, n=7)}}
        p = self.oferta(ptbr=d)
        self.assertEqual([b["ptbr"] for b in B.com_ptbr(p)], [None, None])
        self.assertFalse(B.completo_ptbr(p))

    def test_completo_so_com_todos_os_campos_de_todos_os_bumps(self):
        self.assertTrue(B.completo_ptbr(self.oferta(ptbr=self.completo())))
        d = self.completo(); d["bumps"]["01-fig-tree-guides"]["abertura"] = u" "
        self.assertFalse(B.completo_ptbr(self.oferta(u"y-en", ptbr=d)))
        d = self.completo(); del d["bumps"]["02-pear-tree-guides"]
        self.assertFalse(B.completo_ptbr(self.oferta(u"z-en", ptbr=d)))
        self.assertFalse(B.completo_ptbr(self.oferta(u"w-en", md=u"# nada\n", ptbr=self.completo())))

    def test_o_que_falta_em_portugues_e_nada(self):
        self.assertEqual(B.divergencias_ptbr(self.oferta(), "pt"), [])
        self.assertEqual(B.divergencias_ptbr(self.oferta(u"y-en"), ""), [])          # sem idioma vale português
        self.assertTrue(B.precisa_ptbr("es") and B.precisa_ptbr("fr") and B.precisa_ptbr("en"))

    def test_o_que_falta_diz_as_chaves(self):
        p = self.oferta()
        ds = B.divergencias_ptbr(p, "en")
        self.assertEqual(len(ds), 1)
        self.assertIn(u"docs/05-bumps-ptbr.json não existe", ds[0])
        self.assertIn(u"01-fig-tree-guides, 02-pear-tree-guides", ds[0])
        self.sidecar(p, u"[1, 2")
        self.assertIn(u"não é um JSON válido", B.divergencias_ptbr(p, "en")[0])
        d = self.completo(); d["bumps"]["01-fig-tree-guides"]["chamada"] = u""; del d["bumps"]["02-pear-tree-guides"]
        d["bumps"]["09-velho"] = {"original": u"Velho"}
        self.sidecar(p, d)
        ds = B.divergencias_ptbr(p, "en")
        self.assertIn(u"bump 2 sem a versão em pt-BR", ds[0])
        self.assertIn(u"02-pear-tree-guides", ds[0])
        self.assertIn(u"bump 1: a versão em pt-BR não tem chamada", ds[1])
        self.assertIn(u"09-velho", ds[2])
        self.sidecar(p, self.completo())
        self.assertEqual(B.divergencias_ptbr(p, "en"), [])

    def test_o_modelo_traz_a_chave_e_o_original_de_cada_campo(self):
        m = B.modelo_ptbr(self.oferta(), "en")
        self.assertEqual(m["idioma"], "en")
        self.assertEqual(list(m["bumps"]), ["01-fig-tree-guides", "02-pear-tree-guides"])
        um, dois = m["bumps"]["01-fig-tree-guides"], m["bumps"]["02-pear-tree-guides"]
        self.assertEqual([k for k in um if k not in ("n", "original", "_original")],
                         ["nome", "chamada", "abertura", "paragrafo_1", "paragrafo_2", "fechamento"])
        self.assertEqual(um["_original"]["chamada"], u"I WANT THE FIG TREES TOO")
        self.assertEqual(um["_original"]["fechamento"], u"Add it for just $4.90.")
        self.assertEqual([k for k in dois if k not in ("n", "original", "_original")], ["nome", "copy_corrida"])
        self.assertIn(u"Pear trees come in too.", dois["_original"]["copy_corrida"])
        self.assertEqual((dois["n"], dois["original"]), (2, u"Pear Tree Guides"))

    def test_o_modelo_preenchido_passa(self):
        """O que o agente do fluxo faz: preenche o modelo, tira o _original e grava. Com "_original" esquecido também vale."""
        p = self.oferta()
        m = B.modelo_ptbr(p, "en")
        for k, e in m["bumps"].items():
            for campo in list(e):
                if campo not in ("n", "original", "_original"): e[campo] = u"tradução de " + e["_original"][campo]
        self.sidecar(p, m)
        self.assertTrue(B.completo_ptbr(p))
        self.assertEqual(B.divergencias_ptbr(p, "en"), [])


# ---------- a linha de comando ----------
class TestLinhaDeComando(BaseP):
    def rodar(self, *args):
        r = subprocess.run([sys.executable, os.path.join(RAIZ, "construcao", "bumps.py")] + list(args),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return r.returncode, r.stdout.decode("utf-8")

    def test_conferir_ptbr_reprova_o_que_falta_e_aprova_o_completo(self):
        p = self.oferta()
        rc, out = self.rodar("--conferir-ptbr", p, "--idioma", "en")
        self.assertEqual(rc, 1)
        self.assertIn(u"REPROVADO", out)
        self.assertIn(u"01-fig-tree-guides", out)
        self.sidecar(p, self.completo())
        self.assertEqual(self.rodar("--conferir-ptbr", p, "--idioma", "en")[0], 0)

    def test_conferir_ptbr_em_portugues_nao_tem_o_que_traduzir(self):
        rc, out = self.rodar("--conferir-ptbr", self.oferta(u"x"), "--idioma", "pt")
        self.assertEqual(rc, 0)
        self.assertIn(u"nada a traduzir", out)

    def test_modelo_ptbr_imprime_json(self):
        rc, out = self.rodar("--modelo-ptbr", self.oferta(), "--idioma", "en")
        self.assertEqual(rc, 0)
        self.assertEqual(list(json.loads(out)["bumps"]), ["01-fig-tree-guides", "02-pear-tree-guides"])

    def test_opcao_errada_sai_com_2(self):
        self.assertEqual(self.rodar("--modelo-ptbr", self.oferta(), "--moeda", "USD")[0], 2)


# ---------- o passo bumps: grava a versão em pt-BR e a conferência só avisa ----------
class TestPassoBumps(BaseP):
    def conferir(self, p, idioma):
        out = io.StringIO()
        with mock.patch.object(B, "divergencias", return_value=[]), contextlib.redirect_stdout(out):
            rc = B.conferir(p, idioma=idioma)
        with io.open(os.path.join(p, B.CONFERENCIA), encoding="utf-8") as f: return rc, f.read()

    def test_sem_a_versao_em_ptbr_avisa_e_nao_reprova(self):
        rc, txt = self.conferir(self.oferta(), "en")
        self.assertEqual(rc, 0)
        self.assertIn(u"OK: nada a corrigir.", txt)
        self.assertIn(u"Avisos (não reprovam):\n- docs/05-bumps-ptbr.json não existe", txt)

    def test_completa_ou_em_portugues_nao_avisa(self):
        self.assertNotIn(u"05-bumps-ptbr", self.conferir(self.oferta(ptbr=self.completo()), "en")[1])
        self.assertNotIn(u"05-bumps-ptbr", self.conferir(self.oferta(u"x"), "pt")[1])

    def contexto(self, idioma):
        return agente.contexto({"id": "x", "oferta": "CONSTRUCAO/x", "entrada": {"idioma": idioma}})

    def test_o_prompt_dos_quatro_fluxos_pede_o_arquivo_so_fora_do_portugues(self):
        for nome in ("construir-oferta", "construir-idioma", "levar-idioma", "refazer-bumps"):
            fl = D.fluxo(nome)
            p = next(x for x in fl["passos"] if x["nome"] == "bumps")
            self.assertTrue(p["prompt"].endswith(u" {bumps_ptbr}"), nome)
            self.assertEqual(p["saida_esperada"], ["docs/05-bumps.md"], nome)        # faltar o arquivo não reprova
            en = agente.preencher(p["prompt"], self.contexto("en"))
            self.assertNotIn(u"{bumps_ptbr}", en)
            for chave in (u"grave também docs/05-bumps-ptbr.json", u"a única exceção à regra de gravar só o docs/05-bumps.md",
                          u"\"paragrafo_1\"", u"\"copy_corrida\"", u"--modelo-ptbr . --idioma en", u"a conferência só avisa",
                          u"esta oferta é em inglês"):
                self.assertIn(chave, en, (nome, chave))
            pt = agente.preencher(p["prompt"], self.contexto("pt"))
            self.assertIn(u"Esta oferta é em português: não grave docs/05-bumps-ptbr.json", pt)
            self.assertNotIn(u"grave também docs/05-bumps-ptbr.json", pt)

    def test_o_refazer_deixa_gravar_o_arquivo_fora_do_portugues(self):
        pre = D.fluxo("refazer-bumps")["preambulo"]
        self.assertIn(u"o único arquivo que você grava é docs/05-bumps.md (e, numa oferta que não é em português, a versão em "
                      u"pt-BR dele para o operador, docs/05-bumps-ptbr.json)", pre)
        self.assertIn(u"não crie pastas nem arquivos além do docs/05-bumps.md e, numa oferta que não é em português, do "
                      u"docs/05-bumps-ptbr.json", pre)

    def test_a_instrucao_nao_vai_para_o_ticket(self):
        t = {"id": "x", "oferta": "CONSTRUCAO/x", "entrada": {"idioma": "fr"}}
        agente.contexto(t)
        self.assertNotIn("bumps_ptbr", t["entrada"])


# ---------- o fluxo traduzir-bumps-ptbr ----------
class TestFluxo(BaseP):
    def test_um_passo_claude_curto_que_grava_so_o_arquivo(self):
        fl = D.fluxo("traduzir-bumps-ptbr")
        self.assertEqual(fl["nome"], "traduzir-bumps-ptbr")
        self.assertFalse(fl["avisar_passos"])
        self.assertEqual([(p["nome"], p["tipo"]) for p in fl["passos"]], [("bumps-ptbr", "claude")])
        p = fl["passos"][0]
        self.assertLessEqual(p["max_turnos"], 10)
        self.assertEqual((p["saida_esperada"], p["saida_nova"]), (["docs/05-bumps-ptbr.json"], ["docs/05-bumps-ptbr.json"]))
        self.assertEqual(p["conferir"], ["python3", "{raiz}/construcao/bumps.py", "--conferir-ptbr", "{oferta_dir}", "--idioma", "{lang}"])
        self.assertIn(u"O único arquivo que você grava é docs/05-bumps-ptbr.json", fl["preambulo"])
        with io.open(os.path.join(_cfg.FLUXOS_DIR, "traduzir-bumps-ptbr.json"), encoding="utf-8") as f: junto = f.read()
        for travessao in (u"—", u"–", u" - "):
            self.assertNotIn(travessao, junto, travessao)

    def claude(self, prompt, pasta, **k):
        """O agente de mentira: roda o modelo do prompt e grava a tradução, como o de verdade faria."""
        self.prompts.append(prompt)
        m = B.modelo_ptbr(pasta, "en")
        for e in m["bumps"].values():
            orig = e.pop("_original")
            for campo in orig: e[campo] = u"(pt) " + orig[campo]
        self.sidecar(pasta, m)
        return {"ok": True, "limite": False, "texto": u"pronto"}

    def test_ponta_a_ponta(self):
        self.prompts = []
        for alvo, kw in ((agente.drive, dict(sincronizar=lambda *a, **k: None)), (agente.time, dict(sleep=lambda *a: None)),
                         (agente.claude_cli, dict(rodar=self.claude))):
            p = mock.patch.multiple(alvo, **kw); p.start(); self.addCleanup(p.stop)
        pasta = self.oferta()
        self.gravar({"id": "trad-en-x-latam", "oferta": "CONSTRUCAO/x-latam-en", "fluxo": "levar-idioma",
                     "entrada": {"titulo": u"Oferta X (INGLÊS)", "idioma": "en", "moeda": "USD"}})
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(BP.main(["--enfileirar"]), 0)
        agente.executar(agente.carregar("tbump-en-x-latam"))
        t = agente.carregar("tbump-en-x-latam")
        self.assertEqual(t["estado"], "concluido", t.get("historico"))
        self.assertEqual(len(self.prompts), 1)
        self.assertIn(u"--modelo-ptbr . --idioma en", self.prompts[0])
        self.assertIn(u"está em inglês", self.prompts[0])
        self.assertTrue(B.completo_ptbr(pasta))
        with io.open(os.path.join(pasta, "docs", "05-bumps.md"), encoding="utf-8") as f: self.assertEqual(f.read(), MD_EN)


# ---------- manutencao/bumps_ptbr.py ----------
class TestScript(BaseP):
    def rodar(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = BP.main(list(args))
        return rc, out.getvalue()

    def montar(self):
        """Uma construção em português, a -latam (espanhol) com a tradução -en dela, uma -fr sem ticket, uma -en já completa
        e uma -en cuja construção ainda não passou do passo bumps."""
        self.constr("a")
        self.constr("b-latam", md=u"# 05 · Order bumps\n\nNenhum bump ainda.\n", entrada={"titulo": u"Oferta B", "modo": "latam"})
        self.oferta(u"b-latam-en")
        self.gravar({"id": "trad-en-b-latam", "oferta": "CONSTRUCAO/b-latam-en", "fluxo": "levar-idioma", "origem": "constr-b-latam",
                     "entrada": {"titulo": u"Oferta B (INGLÊS)", "idioma": "en", "modo": "traducao", "moeda": "USD",
                                 "instrucoes": u"da construção"}})
        self.oferta(u"c-sem-ticket-fr")
        self.oferta(u"d-latam-en", ptbr=self.completo())
        self.oferta(u"e-latam-en")
        self.gravar({"id": "trad-en-e-latam", "oferta": "CONSTRUCAO/e-latam-en", "fluxo": "levar-idioma", "estado": "em_andamento",
                     "passo": 0, "entrada": {"titulo": u"Oferta E", "idioma": "en"}})

    def situacoes(self, *filtro):
        return dict((r["nome"], r["situacao"]) for r in BP.candidatas(filtro))

    def test_a_lista_nao_grava_nada(self):
        self.montar()
        antes = sorted(os.listdir(_cfg.FILA_DIR))
        rc, out = self.rodar()
        self.assertEqual(rc, 0)
        self.assertEqual(sorted(os.listdir(_cfg.FILA_DIR)), antes)
        self.assertEqual(self.situacoes(), {"a": u"português", "b-latam": u"sem bump", "b-latam-en": u"enfileirar",
                                            "c-sem-ticket-fr": u"enfileirar", "d-latam-en": u"completa", "e-latam-en": u"ocupada"})
        self.assertIn(u"[ocupada] tbump-en-e-latam", out)
        self.assertIn(u"trad-en-e-latam em_andamento", out)
        self.assertIn(u"resumo: 6 pasta(s): 2 a enfileirar", out)

    def test_enfileirar_grava_um_ticket_por_pasta(self):
        self.montar()
        rc, out = self.rodar("--enfileirar")
        self.assertEqual(rc, 0)
        t = self.salvo("tbump-en-b-latam")
        self.assertEqual((t["fluxo"], t["prioridade"], t["estado"], t["passo"], t["origem"], t["oferta"]),
                         ("traduzir-bumps-ptbr", 5, "pendente", 0, "trad-en-b-latam", "CONSTRUCAO/b-latam-en"))
        self.assertEqual(t["entrada"]["idioma"], "en")
        self.assertNotIn("instrucoes", t["entrada"])
        s = self.salvo("tbump-c-sem-ticket-fr")
        self.assertEqual((s["entrada"]["idioma"], s.get("origem")), ("fr", None))
        for nao in ("tbump-a", "tbump-d-latam-en", "tbump-en-e-latam", "tbump-en-d-latam"):
            self.assertIsNone(self.salvo(nao), nao)
        self.assertIn(u"gravados: 2", out)

    def test_nunca_sobrescreve(self):
        self.montar()
        self.gravar({"id": "tbump-en-b-latam", "oferta": "CONSTRUCAO/b-latam-en", "fluxo": "traduzir-bumps-ptbr", "estado": "falhou"})
        rc, out = self.rodar("--enfileirar")
        self.assertEqual(self.salvo("tbump-en-b-latam")["estado"], "falhou")
        self.assertIn(u"[já na fila] tbump-en-b-latam", out)

    def test_filtro_e_pular(self):
        self.montar()
        self.assertEqual(set(self.situacoes("latam-en")), {"b-latam-en", "d-latam-en", "e-latam-en"})
        regs = BP.candidatas((), ("b-latam", "sem-ticket"))
        self.assertEqual([r["nome"] for r in regs], ["a", "d-latam-en", "e-latam-en"])
        rc, out = self.rodar("--pular", "b-latam", "c-sem", "--enfileirar")
        self.assertEqual(rc, 0)
        self.assertIsNone(self.salvo("tbump-en-b-latam"))
        self.assertIsNone(self.salvo("tbump-c-sem-ticket-fr"))

    def test_rbump_na_fila_segura_a_pasta(self):
        self.oferta(u"f-latam-en")
        self.rbump("rbump-f-latam-en", "CONSTRUCAO/f-latam-en")
        self.assertEqual(self.situacoes()["f-latam-en"], u"ocupada")
        self.rbump("rbump-f-latam-en", "CONSTRUCAO/f-latam-en", estado="concluido", passo=3)
        self.assertEqual(self.situacoes()["f-latam-en"], u"enfileirar")

    def test_argumentos(self):
        self.assertEqual(self.rodar("--sei-la")[0], 2)
        self.assertEqual(self.rodar("--pular")[0], 2)
        with mock.patch.object(BP.RB, "_dono_ok", return_value=False):
            self.assertEqual(self.rodar("--enfileirar")[0], 2)


# ---------- o prefixo novo: painel e despachante ----------
class TestPrefixo(BaseP):
    def test_o_tbump_e_derivado_da_oferta_e_nunca_raiz(self):
        self.assertFalse(D.eh_raiz("tbump-x"))
        self.assertTrue(D.eh_traduzir_bumps("tbump-fr-x-latam"))
        self.assertEqual(D.slug_base("tbump-fr-x-latam"), "x-latam")
        self.assertEqual(D.id_derivado(D.TRADUZIR_BUMPS, "trad-fr-x-latam"), "tbump-fr-x-latam")
        t = self.constr("x")
        self.gravar({"id": "tbump-x", "oferta": "CONSTRUCAO/x", "fluxo": "traduzir-bumps-ptbr", "estado": "pendente", "origem": "constr-x"})
        d = D.derivados(t)
        self.assertEqual(d["tbump"]["id"], "tbump-x")
        self.assertEqual(D.fases_liberadas(d), [])                  # não tira do 'Esperando você' a oferta que ninguém verificou

    def test_a_fila_e_o_cartao_dizem_o_que_o_tbump_e(self):
        t = self.gravar({"id": "tbump-en-x", "oferta": "CONSTRUCAO/x-en", "fluxo": "traduzir-bumps-ptbr", "estado": "pendente"})
        self.assertIn(u"Order bumps em pt-BR", telas._linha_fila(0, t, 1))
        self.assertIn(u"bumps em pt-BR na fila", telas._fases_da(self.constr("x"), [t]))

    def test_o_prefixo_e_o_mesmo_nos_tres_lugares(self):
        self.assertEqual(despachante.PREFIXO_TRADUZIR, D.TRADUZIR_BUMPS)
        self.assertEqual(BP.PREFIXO, D.TRADUZIR_BUMPS)


class TestDespachante(BaseP):
    def setUp(self):
        super(TestDespachante, self).setUp()
        self.subidos, self.travados = [], set()
        despachante.vivos.clear()
        for nome, valor in (("subir", lambda t: self.subidos.append(t["id"])), ("travado_por_outro", lambda t: t["id"] in self.travados),
                            ("mem_disponivel_mb", lambda: 99999)):
            p = mock.patch.object(despachante, nome, valor); p.start(); self.addCleanup(p.stop)
        p = mock.patch.object(despachante.time, "sleep", lambda s: None); p.start(); self.addCleanup(p.stop)
        for nome in ("MAX_AGENTES", "MAX_CONSTRUCOES"):
            p = mock.patch.object(despachante, nome, 5); p.start(); self.addCleanup(p.stop)

    def tbump(self, id_, oferta, estado="pendente"):
        return self.gravar({"id": id_, "oferta": oferta, "fluxo": "traduzir-bumps-ptbr", "estado": estado, "passo": 0, "prioridade": 5})

    def test_sobe_um_tbump_por_vez_e_nao_disputa_com_o_rbump(self):
        for n in ("a", "b"): self.tbump("tbump-" + n, "CONSTRUCAO/" + n)
        self.rbump("rbump-c", "CONSTRUCAO/c")
        despachante.ciclo()
        self.assertEqual(sorted(self.subidos), ["rbump-c", "tbump-a"])

    def test_um_tbump_rodando_segura_o_proximo(self):
        self.tbump("tbump-a", "CONSTRUCAO/a", estado="em_andamento"); self.travados.add("tbump-a")
        self.tbump("tbump-b", "CONSTRUCAO/b")
        despachante.ciclo()
        self.assertEqual(self.subidos, [])

    def test_espera_outro_agente_na_mesma_pasta(self):
        self.gravar({"id": "bump-a", "oferta": "CONSTRUCAO/a", "estado": "em_andamento"}); self.travados.add("bump-a")
        self.tbump("tbump-a", "CONSTRUCAO/a"); self.tbump("tbump-b", "CONSTRUCAO/b")
        despachante.ciclo()
        self.assertEqual(self.subidos, ["tbump-b"])


if __name__ == "__main__":
    unittest.main()
