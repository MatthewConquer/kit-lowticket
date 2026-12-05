# -*- coding: utf-8 -*-
"""Quando a página de uma oferta conta como pronta (painel/dados.construcao_pronta) e o que isso libera.

O passo 0 da tradução (construcao/traduzir.py) copia a pagina/ inteira da origem, IMAGENS.md junto, e o
painel lia esse arquivo como "página montada": a tradução no passo 5 já liberava entregável completo, bônus,
order bumps e levar para outro idioma. Na tradução vale o motor ter passado do conformar-montar-pagina, o portão
da página traduzida (refaz os depoimentos e falha se sobrar foto da origem); na construção continua valendo o
arquivo, que só o montar-pagina e a entrega escrevem. Essas ações também só saem da construção ou da tradução,
nunca de um derivado (compl-/bonus-)."""
import io, json, os, tempfile, unittest
os.environ["FILA_DIR"] = tempfile.mkdtemp(); os.environ["OFERTAS_DIR"] = tempfile.mkdtemp(); os.environ["LOGS_DIR"] = tempfile.mkdtemp()
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock
from motor import config as _cfg
from painel import dados as D, servidor, telas

BUMPS = u"""# 05 · Order Bumps

### ORDER BUMP 1 · "Kit da Coluna" [RESOLUÇÃO DE DOR]
**Preço: 4,90 €**

**O que é:**
PDF de 10 páginas.
"""
ACOES = ("entregavel_completo", "produzir_bonus", "levar_idioma", "produzir_bumps")


def indice(fluxo, nome):
    return [p["nome"] for p in D.fluxo(fluxo)["passos"]].index(nome)


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR, D.DADOS)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR
        D.DADOS = tempfile.mkdtemp()
        self._aviso = mock.patch.object(servidor.telegram, "avisar"); self._aviso.start()
        self.montar = indice("levar-idioma", "montar-pagina"); self.portao = indice("levar-idioma", "conformar-montar-pagina")

    def tearDown(self):
        self._aviso.stop()
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR, D.DADOS = self._orig

    def gravar(self, t, arquivos=("pagina/IMAGENS.md",)):
        with io.open(os.path.join(_cfg.FILA_DIR, t["id"] + ".json"), "w", encoding="utf-8") as f: f.write(json.dumps(t, ensure_ascii=False))
        pasta = D.pasta_oferta(t); os.makedirs(pasta, exist_ok=True)
        for rel in arquivos:
            p = os.path.join(pasta, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
            with io.open(p, "w", encoding="utf-8") as f: f.write(BUMPS if rel.endswith("05-bumps.md") else u"x")
        return t

    def origem(self):
        return self.gravar({"id": "constr-x-latam", "oferta": "CONSTRUCAO/x-latam", "fluxo": "construir-idioma", "estado": "concluido", "passo": 26,
                            "entrada": {"titulo": u"Oferta X", "modo": "latam", "idioma": "es"}}, ("ENTREGA.md", "pagina/IMAGENS.md"))

    def traducao(self, passo, estado="em_andamento", arquivos=("pagina/IMAGENS.md", "pagina/index.html", "docs/05-bumps.md")):
        """Como o passo 0 deixa a pasta: a pagina/ da origem copiada, IMAGENS.md incluso, e o docs/ dela."""
        self.origem()
        return self.gravar({"id": "trad-fr-x-latam", "oferta": "CONSTRUCAO/x-latam-fr", "fluxo": "levar-idioma", "estado": estado, "passo": passo,
                            "origem": "constr-x-latam", "entrada": {"titulo": u"Oferta X (FRANCÊS)", "idioma": "fr", "modo": "traducao",
                                                                    "origem_id": "constr-x-latam", "origem_idioma": "es"}}, arquivos)

    def construcao(self, estado="em_andamento", arquivos=()):
        return self.gravar({"id": "constr-y", "oferta": "CONSTRUCAO/y", "fluxo": "construir-oferta", "estado": estado, "passo": 4,
                            "entrada": {"titulo": u"Oferta Y"}}, arquivos)

    def existe(self, tid): return os.path.exists(os.path.join(_cfg.FILA_DIR, tid + ".json"))


class TestPronta(Base):
    def test_traducao_no_meio_do_fluxo_nao_esta_pronta_mesmo_com_o_imagens_copiado(self):
        # o trad-fr-02 de verdade: passo 5, em andamento, com o IMAGENS.md que veio da origem
        t = self.traducao(5)
        self.assertTrue(os.path.exists(os.path.join(D.pasta_oferta(t), "pagina", "IMAGENS.md")))
        self.assertFalse(D.construcao_pronta(t))

    def test_traducao_rodando_o_montar_pagina_ainda_nao_esta_pronta(self):
        self.assertFalse(D.construcao_pronta(self.traducao(self.montar)))

    def test_traducao_que_falhou_no_montar_pagina_nao_esta_pronta(self):
        self.assertFalse(D.construcao_pronta(self.traducao(self.montar, estado="falhou")))

    def test_o_conformar_vem_logo_depois_do_montar_pagina(self):
        self.assertEqual(self.portao, self.montar + 1)

    def test_traducao_rodando_o_conformar_da_pagina_montada_nao_esta_pronta(self):
        self.assertFalse(D.construcao_pronta(self.traducao(self.portao)))

    def test_traducao_que_falhou_no_conformar_da_pagina_montada_nao_esta_pronta(self):
        # o conformar sai com 1 quando a página ainda mostra foto de depoimento da origem
        t = self.traducao(self.portao, estado="falhou")
        t["historico"] = [{"passo": self.montar, "nome": "montar-pagina", "ok": True, "nota": ""},
                          {"passo": self.portao, "nome": "conformar-montar-pagina", "ok": False, "nota": u"ERRO depoimentos: foto da origem"}]
        self.assertFalse(D.construcao_pronta(self.gravar(t)))

    def test_traducao_depois_do_conformar_da_pagina_montada_esta_pronta(self):
        self.assertTrue(D.construcao_pronta(self.traducao(self.portao + 1)))
        self.assertTrue(D.construcao_pronta(self.traducao(self.portao + 1, estado="falhou")))
        self.assertTrue(D.construcao_pronta(self.traducao(self.portao + 2, estado="pausado")))

    def test_fluxo_sem_o_conformar_usa_o_montar_pagina(self):
        passos = {"passos": [{"nome": "preparar-traducao"}, {"nome": "montar-pagina"}, {"nome": "entrega"}]}
        with mock.patch.object(D, "fluxo", return_value=passos):
            self.assertFalse(D.construcao_pronta({"id": "trad-fr-z", "fluxo": "levar-idioma", "passo": 1, "estado": "em_andamento"}))
            self.assertTrue(D.construcao_pronta({"id": "trad-fr-z", "fluxo": "levar-idioma", "passo": 2, "estado": "em_andamento"}))

    def test_traducao_concluida_esta_pronta(self):
        self.assertTrue(D.construcao_pronta(self.traducao(15, estado="concluido")))

    def test_traducao_reconhecida_pelo_id_ou_pelo_fluxo(self):
        self.assertTrue(D.eh_traducao({"id": "trad-fr-x", "fluxo": "levar-idioma"}))
        self.assertTrue(D.eh_traducao({"id": "trad-en-x"}))
        self.assertTrue(D.eh_traducao({"id": "outro", "fluxo": "levar-idioma"}))
        self.assertFalse(D.eh_traducao({"id": "constr-x-fr", "fluxo": "construir-idioma"}))
        # a fase 2 da tradução herda entrada.modo "traducao", mas não é tradução: a pasta dela já foi montada
        self.assertFalse(D.eh_traducao({"id": "compl-fr-x", "fluxo": "completar-entregavel-idioma", "entrada": {"modo": "traducao"}}))

    def test_ticket_sem_fluxo_nao_quebra(self):
        self.assertFalse(D.passou_do_passo({"id": "trad-fr-z", "fluxo": None, "passo": 30}, "montar-pagina"))
        self.assertFalse(D.construcao_pronta({"id": "trad-fr-z", "oferta": "CONSTRUCAO/z-fr", "fluxo": None, "passo": None, "estado": "em_andamento"}))

    def test_construcao_segue_valendo_o_arquivo(self):
        self.assertFalse(D.construcao_pronta(self.construcao()))
        self.assertTrue(D.construcao_pronta(self.construcao(arquivos=("pagina/IMAGENS.md",))))
        self.assertTrue(D.construcao_pronta(self.construcao(arquivos=("ENTREGA.md",))))
        self.assertTrue(D.construcao_pronta(self.construcao(estado="concluido")))

    def test_no_fluxo_de_construcao_o_imagens_so_nasce_no_montar_pagina(self):
        # a regra antiga só vale porque nenhum passo antes do montar-pagina escreve o IMAGENS.md
        for nome in ("construir-oferta", "construir-idioma"):
            passos = D.fluxo(nome)["passos"]; i = indice(nome, "montar-pagina")
            self.assertIn("pagina/IMAGENS.md", passos[i].get("saida_esperada", []), nome)
            for p in passos[:i]:
                self.assertNotIn("IMAGENS.md", json.dumps(p.get("saida_esperada", []) + p.get("cmd", [])), (nome, p["nome"]))


class TestTela(Base):
    def html(self, tid="trad-fr-x-latam"):
        with mock.patch.object(D, "contadores", return_value={}):
            return telas.construcao(tid)

    def test_traducao_no_meio_do_fluxo_sai_com_tudo_desabilitado(self):
        self.traducao(5); h = self.html()
        for ac in ACOES:
            self.assertNotIn(u'value="%s"' % ac, h, ac)
        self.assertIn(u"(depois da página)", h)
        self.assertIn(u"depois que a página desta oferta ficar pronta", h)

    def test_traducao_no_conformar_da_pagina_montada_sai_com_tudo_desabilitado(self):
        self.traducao(self.portao, estado="falhou"); h = self.html()
        for ac in ACOES:
            self.assertNotIn(u'value="%s"' % ac, h, ac)

    def test_traducao_depois_do_conformar_da_pagina_montada_libera_os_botoes(self):
        self.traducao(self.portao + 1); h = self.html()
        for ac in ACOES:
            self.assertIn(u'value="%s"' % ac, h, ac)

    def test_na_lista_a_traducao_parada_nao_diz_pronta(self):
        t = self.traducao(5, estado="pausado")
        self.assertNotIn(u"pronta para a sua verificação", telas._item_construcao(t))


class TestAcao(Base):
    def form(self, ac, tid="trad-fr-x-latam", **kv):
        f = {"acao": [ac], "id": [tid]}
        f.update({k: (v if isinstance(v, list) else [v]) for k, v in kv.items()})
        return f

    def test_traducao_no_meio_do_fluxo_recusa_as_fases_2_e_3(self):
        self.traducao(5)
        for ac, novo in (("entregavel_completo", "compl-fr-x-latam"), ("produzir_bonus", "bonus-fr-x-latam")):
            self.assertIn(u"ainda não está pronta", servidor.acao(self.form(ac)) or u"", ac)
            self.assertFalse(self.existe(novo), novo)

    def test_traducao_no_meio_do_fluxo_recusa_levar_para_outro_idioma_e_bumps(self):
        self.traducao(5)
        self.assertIn(u"ainda não está pronta", servidor.acao(self.form("levar_idioma", idioma="en")) or u"")
        self.assertFalse(self.existe("trad-en-x-latam"))
        self.assertIn(u"ainda não está pronta", servidor.acao(self.form("produzir_bumps", bumps=["1"])) or u"")
        self.assertFalse(self.existe("bump-fr-x-latam"))

    def test_traducao_que_falhou_no_conformar_da_pagina_montada_recusa_tudo(self):
        self.traducao(self.portao, estado="falhou")
        for ac, novo, kv in (("entregavel_completo", "compl-fr-x-latam", {}), ("produzir_bonus", "bonus-fr-x-latam", {}),
                             ("levar_idioma", "trad-en-x-latam", {"idioma": "en"}), ("produzir_bumps", "bump-fr-x-latam", {"bumps": ["1"]})):
            self.assertIn(u"ainda não está pronta", servidor.acao(self.form(ac, **kv)) or u"", ac)
            self.assertFalse(self.existe(novo), novo)

    def derivado(self):
        """O compl- de uma tradução pronta: mesma pasta, entrada herdada (modo traducao), IMAGENS.md na pasta."""
        t = self.traducao(15, estado="concluido")
        return self.gravar({"id": "compl-fr-x-latam", "oferta": t["oferta"], "fluxo": "completar-entregavel-idioma", "estado": "concluido",
                            "passo": 5, "origem": t["id"], "entrada": dict(t["entrada"])})

    def test_derivado_recusa_levar_para_outro_idioma_bumps_e_fases(self):
        self.derivado()
        # antes, levar_idioma daqui criava trad-en-fr-x-latam (slug_base de compl-fr-x-latam é fr-x-latam)
        for ac, novo, kv in (("levar_idioma", "trad-en-fr-x-latam", {"idioma": "en"}), ("produzir_bumps", "bump-fr-x-latam", {"bumps": ["1"]}),
                             ("entregavel_completo", "compl-x-latam", {}), ("produzir_bonus", "bonus-x-latam", {})):
            r = servidor.acao(self.form(ac, tid="compl-fr-x-latam", **kv)) or u""
            self.assertIn(u"abra trad-fr-x-latam", r, ac)
            self.assertFalse(self.existe(novo), novo)
        self.assertFalse(self.existe("trad-en-x-latam"))

    def test_derivado_ainda_pausa_e_retoma(self):
        t = self.derivado(); t["estado"] = "falhou"; self.gravar(t)
        self.assertIsNone(servidor.acao(self.form("retomar", tid="compl-fr-x-latam")))
        self.assertEqual(D.ticket("compl-fr-x-latam")["estado"], "pendente")

    def test_construcao_sem_pagina_recusa_as_fases_2_e_3(self):
        self.construcao()
        for ac, novo in (("entregavel_completo", "compl-y"), ("produzir_bonus", "bonus-y")):
            self.assertIn(u"ainda não está pronta", servidor.acao(self.form(ac, tid="constr-y")) or u"", ac)
            self.assertFalse(self.existe(novo), novo)

    def test_traducao_pronta_cria_as_fases_pelo_fluxo_de_idioma(self):
        self.traducao(15, estado="concluido")
        self.assertIsNone(servidor.acao(self.form("entregavel_completo")))
        self.assertIsNone(servidor.acao(self.form("produzir_bonus")))
        with io.open(os.path.join(_cfg.FILA_DIR, "compl-fr-x-latam.json"), encoding="utf-8") as f: c = json.load(f)
        with io.open(os.path.join(_cfg.FILA_DIR, "bonus-fr-x-latam.json"), encoding="utf-8") as f: b = json.load(f)
        self.assertEqual((c["fluxo"], c["origem"], c["estado"]), ("completar-entregavel-idioma", "trad-fr-x-latam", "pendente"))
        self.assertEqual(b["fluxo"], "produzir-bonus-idioma")

    def test_construcao_com_a_pagina_montada_continua_criando_as_fases(self):
        self.construcao(arquivos=("pagina/IMAGENS.md",))
        self.assertIsNone(servidor.acao(self.form("entregavel_completo", tid="constr-y")))
        self.assertTrue(self.existe("compl-y"))


if __name__ == "__main__":
    unittest.main()
