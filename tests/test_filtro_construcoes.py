# -*- coding: utf-8 -*-
"""Filtrar as construções pelo que ainda falta: entregável completo, bônus e order bumps.

A tela de Construções lista tudo junto e o operador precisava abrir cartão por cartão para saber quem
está devendo o quê. Com dezenas de ofertas isso não se faz.

As três decisões que este arquivo prende, porque são elas que fazem o filtro servir para cobrar:

1. Só CONCLUÍDO conta como feito no entregável e nos bônus. Oferta com o ticket rodando ainda está
   devendo, e se contasse como feita sumiria justamente da lista que existe para achá-la.
2. Nos order bumps quem manda é o arquivo em disco (PDF em Bumps/), não o ticket. É o PDF que diz se
   o bump existe para rodar no checkout, e essa é a pergunta do operador. Oferta sem ticket nenhum
   mas com os PDFs lá conta como feita.
3. Os filtros se somam: "sem entregável" mais "sem bônus" é quem deve as duas coisas, não a união.
"""
import io, json, os, shutil, sys, tempfile, unittest

FILA = tempfile.mkdtemp()
OFERTAS = tempfile.mkdtemp()
for k, v in (("FILA_DIR", FILA), ("OFERTAS_DIR", OFERTAS), ("LOGS_DIR", tempfile.mkdtemp())):
    os.environ[k] = v
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from painel import dados as D


def pastas_limpas():
    """Refaz as pastas e REPÕE as variáveis: outro arquivo do pacote troca FILA_DIR e OFERTAS_DIR no
    setUp dele, e sem isto o teste lia a fila de outro módulo (passava sozinho e falhava no pacote)."""
    os.environ["FILA_DIR"], os.environ["OFERTAS_DIR"] = FILA, OFERTAS
    # o motor.config resolve as pastas no IMPORT, entao repor so o ambiente nao muda nada depois que
    # outro modulo do pacote ja importou: quem vale e o atributo do modulo
    from motor import config
    config.FILA_DIR, config.OFERTAS_DIR = FILA, OFERTAS
    for d in (FILA, OFERTAS):
        for x in os.listdir(d):
            p = os.path.join(d, x)
            if os.path.isdir(p): shutil.rmtree(p)
            else: os.remove(p)


def ticket(id_, oferta, estado="concluido", **entrada):
    t = {"id": id_, "oferta": oferta, "fluxo": "x", "estado": estado, "passo": 0,
         "entrada": dict({"titulo": id_}, **entrada), "historico": []}
    with io.open(os.path.join(FILA, id_ + ".json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(t, ensure_ascii=False))
    return t


def com_pdf_de_bump(oferta, quantos=1):
    for i in range(quantos):
        d = os.path.join(OFERTAS, oferta, "Bumps", "%02d-bump" % (i + 1))
        os.makedirs(d)
        io.open(os.path.join(d, "material.pdf"), "w").write(u"%PDF-1.4")


class TestFasesFeitas(unittest.TestCase):
    def setUp(self):
        pastas_limpas()

    def feito(self, t):
        return D.fases_feitas(t)

    def test_oferta_crua_nao_tem_nada(self):
        t = ticket("constr-a", "a")
        self.assertEqual(self.feito(t), {"compl": False, "bonus": False, "bump": False})

    def test_entregavel_e_bonus_concluidos_contam(self):
        t = ticket("constr-b", "b"); ticket("compl-b", "b"); ticket("bonus-b", "b")
        f = self.feito(t)
        self.assertTrue(f["compl"]); self.assertTrue(f["bonus"])

    def test_entregavel_rodando_ainda_nao_conta(self):
        """É o caso que mais importa: se contasse, a oferta sumia da lista de quem está devendo."""
        t = ticket("constr-c", "c"); ticket("compl-c", "c", estado="em_andamento")
        self.assertFalse(self.feito(t)["compl"])

    def test_entregavel_que_falhou_nao_conta(self):
        t = ticket("constr-d", "d"); ticket("compl-d", "d", estado="falhou")
        self.assertFalse(self.feito(t)["compl"])

    def test_bump_conta_pelo_pdf_e_nao_pelo_ticket(self):
        t = ticket("constr-e", "e"); com_pdf_de_bump("e", 3)
        self.assertTrue(self.feito(t)["bump"])

    def test_bump_com_ticket_concluido_mas_sem_pdf_nao_conta(self):
        """Ticket concluído sem arquivo é promessa: no checkout não roda bump nenhum."""
        t = ticket("constr-f", "f"); ticket("bump-f", "f")
        self.assertFalse(self.feito(t)["bump"])

    def test_a_traducao_tem_as_fases_dela(self):
        """trad-fr-x -> compl-fr-x: o sufixo do idioma viaja junto, como nas outras fases."""
        t = ticket("trad-fr-g", "g-fr", idioma="fr"); ticket("compl-fr-g", "g-fr")
        self.assertTrue(self.feito(t)["compl"])


class TestFiltro(unittest.TestCase):
    def setUp(self):
        pastas_limpas()
        # completa: tem tudo. meia: só entregável. nada: nada.
        self.completa = ticket("constr-completa", "completa")
        ticket("compl-completa", "completa"); ticket("bonus-completa", "completa"); com_pdf_de_bump("completa")
        self.meia = ticket("constr-meia", "meia"); ticket("compl-meia", "meia")
        self.nada = ticket("constr-nada", "nada")

    def ids(self, **filtros):
        ts = [self.completa, self.meia, self.nada]
        return sorted(t["id"] for t in D.filtrar_fases(ts, **filtros))

    def test_sem_filtro_vem_tudo(self):
        self.assertEqual(self.ids(), ["constr-completa", "constr-meia", "constr-nada"])

    def test_sem_entregavel(self):
        self.assertEqual(self.ids(compl="sem"), ["constr-nada"])

    def test_com_entregavel(self):
        self.assertEqual(self.ids(compl="com"), ["constr-completa", "constr-meia"])

    def test_os_filtros_se_somam(self):
        """'sem bônus' e 'sem bump' é quem deve as duas, não a união das duas listas."""
        self.assertEqual(self.ids(bonus="sem", bump="sem"), ["constr-meia", "constr-nada"])
        self.assertEqual(self.ids(compl="com", bonus="sem"), ["constr-meia"])

    def test_valor_desconhecido_nao_filtra_nada(self):
        """Parâmetro estranho na URL não pode esvaziar a tela sem explicação."""
        self.assertEqual(self.ids(compl="talvez"), ["constr-completa", "constr-meia", "constr-nada"])


class TestTela(unittest.TestCase):
    def test_a_tela_aceita_os_tres_filtros_e_mostra_a_barra(self):
        pastas_limpas()
        from painel import telas
        html = telas.construcoes(compl="sem", bonus="", bump="")
        self.assertIn(u'name="compl"', html)
        self.assertIn(u'name="bonus"', html)
        self.assertIn(u'name="bump"', html)
        self.assertIn(u'value="sem" selected', html)

    def test_a_rota_passa_os_filtros_da_url(self):
        import io as _io
        fonte = _io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                      "painel", "servidor.py"), encoding="utf-8").read()
        self.assertIn(u'telas.construcoes(', fonte)
        i = fonte.index(u'telas.construcoes(')
        self.assertIn(u'compl', fonte[i:i + 200])


class TestBuscaPorNome(unittest.TestCase):
    def setUp(self):
        pastas_limpas()
        self.ts = [ticket("constr-a", "a", titulo=u"Cartilhas de Poda de Pêssego"),
                   ticket("trad-fr-a", "a-fr", titulo=u"Cartilhas de Poda de Pessego (FRANCÊS)"),
                   ticket("constr-b", "b", titulo=u"80 Figueiras de Vaso")]

    def ids(self, q):
        return sorted(t["id"] for t in D.buscar_nome(self.ts, q))

    def test_sem_texto_vem_tudo(self):
        self.assertEqual(self.ids(u""), ["constr-a", "constr-b", "trad-fr-a"])
        self.assertEqual(self.ids(u"   "), ["constr-a", "constr-b", "trad-fr-a"])

    def test_acha_pelo_titulo(self):
        self.assertEqual(self.ids(u"figueira"), ["constr-b"])

    def test_o_acento_nao_atrapalha_dos_dois_lados(self):
        """Ninguém digita acento com pressa, e o título às vezes vem sem ele."""
        self.assertEqual(self.ids(u"figueira"), ["constr-b"])
        self.assertEqual(self.ids(u"pessego"), ["constr-a", "trad-fr-a"])
        self.assertEqual(self.ids(u"PÊSSEGO"), ["constr-a", "trad-fr-a"])

    def test_acha_pelo_id(self):
        """É o id que aparece nos caminhos e nos logs; é o que o operador tem na mão."""
        self.assertEqual(self.ids(u"trad-fr"), ["trad-fr-a"])

    def test_as_palavras_se_somam_em_qualquer_ordem(self):
        self.assertEqual(self.ids(u"pessego frances"), ["trad-fr-a"])
        self.assertEqual(self.ids(u"frances pessego"), ["trad-fr-a"])

    def test_nada_encontrado_devolve_lista_vazia(self):
        self.assertEqual(self.ids(u"jacaré"), [])

    def test_a_busca_se_soma_aos_filtros(self):
        """Quem digita um nome e escolhe "sem bônus" quer as duas coisas."""
        ticket("compl-a", "a")
        so_com = D.filtrar_fases(self.ts, compl="com")
        self.assertEqual(sorted(t["id"] for t in D.buscar_nome(so_com, u"pessego")), ["constr-a"])


class TestTelaBusca(unittest.TestCase):
    def test_a_caixa_de_busca_aparece_com_o_que_foi_digitado(self):
        pastas_limpas()
        from painel import telas
        html = telas.construcoes(q=u"figueira")
        self.assertIn(u'name="q"', html)
        self.assertIn(u'value="figueira"', html)

    def test_o_vazio_diz_o_que_foi_procurado(self):
        pastas_limpas()
        ticket("constr-z", "z", titulo=u"Outra coisa")
        from painel import telas
        self.assertIn(u"jacare", telas.construcoes(q=u"jacare"))

    def test_o_limpar_so_aparece_quando_ha_filtro(self):
        pastas_limpas()
        from painel import telas
        self.assertNotIn(u">limpar<", telas.construcoes())
        self.assertIn(u">limpar<", telas.construcoes(q=u"x"))

    def test_a_rota_passa_o_texto_da_url(self):
        fonte = io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                     "painel", "servidor.py"), encoding="utf-8").read()
        i = fonte.index(u"telas.construcoes(")
        self.assertIn(u'q=(q.get("q")', fonte[i:i + 300])


if __name__ == "__main__":
    unittest.main()
