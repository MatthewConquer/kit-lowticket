# -*- coding: utf-8 -*-
u"""Os tres campos que escolhem a copy a ser modelada, e a sugestao que vem da triagem.

Por que existe: a busca no Banco de Estruturas pesa formato 3, nicho 2 e persona 1, e tem um portao
que exige que formato OU nicho casem. Com o nicho vazio, tudo decide pelo formato: na oferta
`02-atlas-de-poda-de-fruteiras-b05` isso dava seis ofertas empatadas em 0,50, todas
casando so pela palavra "visuais", e as copys de um material de poda de fruteiras sairiam
modeladas em anuncio de conserto de computador e de engenharia civil. E falha calada: o aviso do
codigo so dispara quando a busca nao acha NADA.

Medido em 16/11/2026: das 113 ofertas de CONSTRUCAO, nicho e persona vinham vazios em 50 (44%),
porque a deducao tirava o nicho de um lugar so, o pedaco da headline depois de "para". Headline que
nomeia o publico dentro do produto ("Poda de Fruteiras em Pomar Pequeno") nao tem esse pedaco.

O dado existe no disco: a triagem da concepcao que originou a oferta, copiada em
`<oferta>/00-origem/triagem.json` (110 das 113). Mas ela descreve o CONCORRENTE. Na oferta acima o
concorrente era poda de fruteiras de de horta e a modelagem levou para pomar: o
nicho da triagem, ali, esta errado para a oferta.

Por isso a triagem NAO preenche o campo: ela vira sugestao clicavel ao lado dele. O campo segue vazio
e segue em `faltam`, que e o que mantem a pressao de revisar, e o dado fica a um clique.

Duas regras que os testes fixam:
  - a headline SEMPRE ganha: havendo valor dela, nem se oferece sugestao;
  - o subnicho nao entra. A nota da busca e |termos que casaram| / |termos pedidos|, entao texto
    comprido dilui a nota em vez de subir.
"""
import io, json, os, shutil, sys, tempfile, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from construcao import copy_criativo as CC
from painel import tela_criativos as TC

TRIAGEM = {
    "nicho": u"Agro: manejo de horta na prática",
    "subnicho": u"Ultrassonografia musculoesquelética (USG MSK): consulta rápida de varredura",
    "persona": u"Produtor que já faz o ciclo de poda na rotina",
}
SEM_PARA = u"+100 Cartilhas de Poda de Fruteiras em Pomar Pequeno"


class Base(unittest.TestCase):
    def setUp(self):
        self.od = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.od, ignore_errors=True)

    def persona(self, **campos):
        with io.open(os.path.join(self.od, "persona.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(campos, ensure_ascii=False))

    def triagem(self, conteudo=TRIAGEM, cru=None):
        d = os.path.join(self.od, "00-origem")
        os.makedirs(d, exist_ok=True)
        with io.open(os.path.join(d, "triagem.json"), "w", encoding="utf-8") as f:
            f.write(cru if cru is not None else json.dumps(conteudo, ensure_ascii=False))


class Nicho(Base):
    def test_a_headline_com_para_continua_mandando(self):
        self.persona(headline=u"+100 Fichas Visuais para mecânicos de linha pesada")
        self.triagem()
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"nicho"], u"mecânicos de linha pesada")
        self.assertIn(u"persona.json", s[u"de_onde"][u"nicho"])
        self.assertNotIn(u"nicho", s[u"sugestoes"])

    def test_sem_para_na_headline_a_triagem_vira_sugestao_e_nao_preenchimento(self):
        self.persona(headline=SEM_PARA)
        self.triagem()
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"nicho"], u"")
        self.assertIn(u"nicho", s[u"faltam"])
        self.assertEqual(s[u"sugestoes"][u"nicho"], TRIAGEM["nicho"])

    def test_o_de_onde_continua_pedindo_que_o_operador_escreva(self):
        u"""Campo vazio mostra '(a oferta não respondeu: escreva)'. A sugestão não pode apagar isso."""
        self.persona(headline=SEM_PARA)
        self.triagem()
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"de_onde"][u"nicho"], u"")

    def test_o_subnicho_nao_entra_na_sugestao(self):
        self.persona(headline=SEM_PARA)
        self.triagem()
        s = CC.sugerir(self.od)
        self.assertNotIn(u"musculoesquelética", s[u"sugestoes"][u"nicho"])

    def test_sem_triagem_nenhuma_nao_ha_sugestao(self):
        self.persona(headline=SEM_PARA)
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"sugestoes"], {})
        self.assertIn(u"nicho", s[u"faltam"])

    def test_triagem_quebrada_nao_derruba_a_aba(self):
        self.persona(headline=SEM_PARA)
        self.triagem(cru=u"{isto nao e json")
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"sugestoes"], {})

    def test_triagem_sem_o_campo_nicho_nao_sugere_nicho(self):
        self.persona(headline=SEM_PARA)
        self.triagem({"subnicho": u"só o subnicho", "persona": u"alguém"})
        s = CC.sugerir(self.od)
        self.assertNotIn(u"nicho", s[u"sugestoes"])


class Persona(Base):
    def test_quem_compra_continua_mandando(self):
        self.persona(headline=u"+100 Fichas", quem_compra=u"eletricista de manutenção predial")
        self.triagem()
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"persona"], u"eletricista de manutenção predial")
        self.assertNotIn(u"persona", s[u"sugestoes"])

    def test_sem_quem_compra_a_triagem_vira_sugestao(self):
        self.persona(headline=u"+100 Fichas")
        self.triagem()
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"persona"], u"")
        self.assertEqual(s[u"sugestoes"][u"persona"], TRIAGEM["persona"])

    def test_quem_compra_que_fala_da_modelagem_tambem_ganha_sugestao(self):
        u"""'mesma persona do concorrente' não é termo de busca: o campo fica vazio e a triagem ajuda."""
        self.persona(headline=u"+100 Fichas", quem_compra=u"a mesma persona do concorrente")
        self.triagem()
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"persona"], u"")
        self.assertEqual(s[u"sugestoes"][u"persona"], TRIAGEM["persona"])


class NaTela(Base):
    u"""A sugestão só serve se chegar na tela como um clique, e sem preencher o campo sozinha."""

    def html(self):
        return TC._bloco_copy(None, self.od, True)

    def test_o_botao_aparece_com_o_valor_da_triagem(self):
        self.persona(headline=SEM_PARA)
        self.triagem()
        h = self.html()
        self.assertIn(u"usarSug(this)", h)
        self.assertIn(u'data-c="nicho"', h)
        self.assertIn(u"manejo de horta", h)

    def test_o_campo_continua_vazio_na_tela(self):
        self.persona(headline=SEM_PARA)
        self.triagem()
        h = self.html()
        self.assertIn(u'name="busca_nicho" value=""', h)

    def test_sem_sugestao_nao_sobra_botao(self):
        self.persona(headline=u"+100 Fichas Visuais para mecânicos de linha pesada")
        h = self.html()
        self.assertNotIn(u"usarSug(this)", h)

    def test_a_tela_diz_que_o_valor_e_do_concorrente(self):
        self.persona(headline=SEM_PARA)
        self.triagem()
        h = self.html()
        self.assertIn(u"concorrente", h)


class Formato(Base):
    def test_o_formato_nao_muda(self):
        u"""O formato nunca faltou nas 113 ofertas medidas: a triagem não tem o que acrescentar."""
        self.persona(headline=SEM_PARA)
        self.triagem()
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"formato"], u"Cartilhas de Poda de Fruteiras em Pomar Pequeno")
        self.assertNotIn(u"formato", s[u"sugestoes"])


if __name__ == "__main__":
    unittest.main()
