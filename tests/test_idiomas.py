# -*- coding: utf-8 -*-
"""A tabela dos quatro idiomas: campos completos, inferência dos tickets antigos e as variáveis do prompt."""
import unittest
from construcao import idiomas as I


class TestIdiomas(unittest.TestCase):
    def test_todos_os_codigos_tem_os_mesmos_campos_preenchidos(self):
        campos = set(I.dados("pt"))
        for c in I.CODIGOS:
            d = I.dados(c)
            self.assertEqual(set(d), campos, c)
            self.assertTrue(all(d[k] for k in campos), c)
            self.assertEqual(d["codigo"], c)

    def test_sufixo_do_espanhol_continua_latam(self):
        self.assertEqual(I.dados("es")["sufixo"], "latam")
        self.assertEqual(I.por_sufixo("latam"), "es")
        self.assertEqual(I.por_sufixo("fr"), "fr")
        self.assertEqual(I.por_sufixo("nada"), "")

    def test_sufixos_nao_se_repetem(self):
        sufs = [I.dados(c)["sufixo"] for c in I.CODIGOS]
        self.assertEqual(len(set(sufs)), len(sufs))

    def test_infere_pelo_modo_das_construcoes_antigas(self):
        self.assertEqual(I.de_entrada({"modo": "latam"}), "es")
        self.assertEqual(I.de_entrada({"modo": "persona"}), "pt")
        self.assertEqual(I.de_entrada({}), "pt")
        self.assertEqual(I.de_entrada(None), "pt")

    def test_campo_idioma_manda_no_modo(self):
        self.assertEqual(I.de_entrada({"idioma": "fr", "modo": "persona"}), "fr")
        self.assertEqual(I.de_entrada({"idioma": "EN"}), "en")
        self.assertEqual(I.de_entrada({"idioma": "xx"}), "pt")

    def test_codigo_desconhecido_cai_no_portugues(self):
        self.assertEqual(I.dados("xx")["codigo"], "pt")
        self.assertEqual(I.dados("")["moeda"], "BRL")

    def test_outros_nao_inclui_o_proprio_e_mantem_a_ordem(self):
        self.assertEqual([x["codigo"] for x in I.outros("es")], ["pt", "fr", "en"])
        self.assertEqual([x["codigo"] for x in I.outros("pt")], ["es", "fr", "en"])
        self.assertEqual(len(I.outros("en")), 3)

    def test_variaveis_sao_strings_e_deixam_de_fora_o_que_nao_e_prompt(self):
        v = I.variaveis("fr")
        self.assertTrue(all(isinstance(x, str) for x in v.values()))
        self.assertEqual(v["locale"], "fr-FR")
        self.assertEqual(v["moeda"], "EUR")
        for k in ("codigo", "sufixo", "rotulo"):
            self.assertNotIn(k, v)

    def test_dados_devolve_copia(self):
        d = I.dados("es"); d["moeda"] = "XXX"
        self.assertEqual(I.dados("es")["moeda"], "USD")


    def test_limpar_gravado_tira_a_copia_da_tabela_e_deixa_o_que_e_do_ticket(self):
        e = dict(I.variaveis("pt"), codigo="pt", titulo="X", moeda="BRL", preco_basico=u"R$ 27,90",
                 preco_completo=u"R$ 37,90", pais=u"Portugal")
        limpa, ficou = I.limpar_gravado(e)
        self.assertEqual(limpa, {"titulo": "X", "moeda": "BRL", "preco_basico": u"R$ 27,90", "preco_completo": u"R$ 37,90", "pais": u"Portugal"})
        self.assertEqual(ficou, ["pais"])

    def test_limpar_gravado_tira_o_espanhol_herdado_por_uma_traducao(self):
        e = dict(I.variaveis("es"), codigo="es", idioma="fr", moeda="EUR", preco_basico=u"9,90 €", preco_completo=u"14,90 €")
        limpa, ficou = I.limpar_gravado(e)
        self.assertEqual(limpa, {"idioma": "fr", "moeda": "EUR", "preco_basico": u"9,90 €", "preco_completo": u"14,90 €"})
        self.assertEqual(ficou, [])

    def test_limpar_gravado_nao_mexe_em_entrada_sem_a_marca_do_motor(self):
        e = {"modo": "latam", "pais": u"México", "titulo": "X"}
        self.assertEqual(I.limpar_gravado(e), (e, []))

    def test_sem_rastro_nao_tira_moeda_escolhida_que_coincide_com_a_do_idioma_velho(self):
        e = dict(I.variaveis("es"), codigo="es", idioma="fr", moeda="USD")
        self.assertEqual(I.sem_rastro(e, "fr")["moeda"], "USD")
        self.assertNotIn("lang", I.sem_rastro(e, "fr"))


    def test_cta_e_preco_do_app_nos_quatro(self):
        esperado = {"pt": u"QUERO O APP AGORA", "es": u"QUIERO LA APP AHORA",
                    "fr": u"JE VEUX L'APPLI MAINTENANT", "en": u"I WANT THE APP NOW"}
        for c in I.CODIGOS:
            self.assertEqual(I.dados(c)["cta_app"], esperado[c])
        self.assertEqual(I.dados("pt")["preco_app"], u"47,90")
        self.assertEqual(I.dados("es")["preco_app"], u"19.90")
        self.assertEqual(I.dados("fr")["preco_app"], u"19,90")
        self.assertEqual(I.dados("en")["preco_app"], u"19.90")

    def test_cta_do_app_entra_nas_variaveis_do_prompt(self):
        self.assertIn("cta_app", I.variaveis("pt"))
        self.assertIn("preco_app", I.variaveis("pt"))


if __name__ == "__main__":
    unittest.main()
