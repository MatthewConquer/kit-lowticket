# -*- coding: utf-8 -*-
u"""A busca por "criativos de ofertas parecidas com a minha", que é o que o banco existe para servir.

O fluxo que o operador descreveu: ele pede uma remessa de criativos de produto para uma oferta nova; a
busca acha no banco os criativos das ofertas mais parecidas com a dele, e a copy nova é modelada em
cima dessas, uma a uma. O banco guarda a copy inteira de cada criativo; o índice guarda o que torna
"parecida" uma pergunta respondível: formato (o que o entregável É), nicho, persona.

Duas coisas que a busca precisa fazer e que não são óbvias:

1. AGRUPAR POR OFERTA. O banco tem algumas centenas de criativos de algumas dezenas de anunciantes, e um deles
   responde por boa parte do total. Pontuar
   criativo por criativo e devolver os 20 melhores devolve 20 criativos do mesmo anunciante, o que não
   é "ofertas parecidas", é uma oferta repetida. A busca pontua OFERTAS e só depois lista os criativos
   de cada uma.

2. NÃO OFERECER DEMONSTRAÇÃO COMO MODELO. Quatro criativos do banco têm, no lugar da copy, a saída do
   produto (um apicultor gravando o reels que o produto ensina a fazer). Modelar copy em cima
   deles é copiar o exemplo, não o anúncio.
"""
import io
import json
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from manutencao import buscar_modelo as BM


def linha(slug, formato, nicho, persona, anunciante, destino, palavras=150,
          narracao=u"copy", gancho=u"gancho qualquer", volume=u"", momento=u""):
    return {u"slug": slug, u"formato": formato, u"nicho": nicho, u"persona": persona,
            u"anunciante": anunciante, u"destino": destino, u"palavras": palavras,
            u"narracao": narracao, u"gancho": gancho, u"volume": volume, u"momento": momento,
            u"promessa": u"promessa", u"oferta_chama": u"", u"preco_falado": False,
            u"onde": u"fontes", u"dias_no_ar": 30, u"duracao": 45.0, u"takes": 8}


INDICE = [
    # uma oferta de fichas de diagnóstico em refrigeração, com muitos criativos
    linha(u"a1", u"fichas de diagnostico por sintoma", u"refrigeracao, ar-condicionado split",
          u"tecnico que atende na casa do cliente", u"Nestor Pomarez", u"pomarexemplo.exemplo.com"),
    linha(u"a2", u"fichas de diagnostico por sintoma", u"refrigeracao, ar-condicionado split",
          u"tecnico de refrigeracao", u"Nestor Pomarez", u"pomarexemplo.exemplo.com"),
    linha(u"a3", u"fichas de diagnostico por sintoma", u"eletrica residencial",
          u"eletricista que atende chamado", u"Nestor Pomarez", u"pomarexemplo.exemplo.com"),
    # uma oferta de mapas visuais para estudante de engenharia
    linha(u"b1", u"mapas visuais de formulas", u"engenharia civil",
          u"estudante de graduacao", u"Enxerto Exemplar", u"enxertoexemplar.exemplo.com"),
    # uma oferta de cartilhas de poda pomar: o vizinho mais perto de uma oferta vet
    linha(u"c1", u"cartilhas de poda com epoca e corte", u"pomar de citros",
          u"podador que cuida de citros", u"Cantinho do Estudante", u"cantinhoestudante.exemplo.com"),
    linha(u"c2", u"cartilhas de poda com epoca e corte", u"pomar de citros",
          u"podador de campo", u"Cantinho do Estudante", u"cantinhoestudante.exemplo.com"),
    # demonstração: a narração é a saída do produto, não a venda
    linha(u"d1", u"metodo de reels", u"Instagram para apicultor",
          u"apicultor que vende mel", u"Olavo Colmeano", u"apiarioexemplo.exemplo.com",
          narracao=u"demonstracao"),
    linha(u"d2", u"metodo de reels", u"Instagram para apicultor",
          u"apicultor que vende mel", u"Olavo Colmeano", u"apiarioexemplo.exemplo.com",
          palavras=0, narracao=u"ausente"),
]


class Base(unittest.TestCase):
    def setUp(self):
        self.raiz = tempfile.mkdtemp()
        with io.open(os.path.join(self.raiz, u"indice.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(INDICE, ensure_ascii=False))


class TestOfertas(Base):
    def test_agrupa_criativo_por_oferta(self):
        ofs = BM.ofertas(INDICE)
        self.assertEqual(len(ofs), 4)
        por = {o[u"destino"]: o for o in ofs}
        self.assertEqual(por[u"pomarexemplo.exemplo.com"][u"criativos"], 3)
        self.assertEqual(por[u"cantinhoestudante.exemplo.com"][u"criativos"], 2)

    def test_a_oferta_carrega_o_vocabulario_dos_criativos_dela(self):
        por = {o[u"destino"]: o for o in BM.ofertas(INDICE)}
        o = por[u"pomarexemplo.exemplo.com"]
        self.assertIn(u"fichas de diagnostico por sintoma", o[u"formatos"])
        self.assertEqual(sorted(o[u"nichos"]),
                         [u"eletrica residencial", u"refrigeracao, ar-condicionado split"])


class TestBuscar(Base):
    def test_acha_a_oferta_do_mesmo_formato(self):
        r = BM.buscar(self.raiz, formato=u"cartilhas de poda",
                      nicho=u"pomar de videiras", persona=u"podador de campo")
        self.assertEqual(r[0][u"destino"], u"cantinhoestudante.exemplo.com")

    def test_formato_pesa_mais_que_nicho(self):
        u"""Modelar copy é modelar como se fala de um FORMATO. Nicho igual com formato diferente ensina
        menos do que formato igual em outro nicho."""
        r = BM.buscar(self.raiz, formato=u"fichas de diagnostico por sintoma",
                      nicho=u"pomar de citros", persona=u"podador")
        self.assertEqual(r[0][u"destino"], u"pomarexemplo.exemplo.com")

    def test_nao_devolve_a_mesma_oferta_duas_vezes(self):
        r = BM.buscar(self.raiz, formato=u"fichas de diagnostico", nicho=u"refrigeracao",
                      persona=u"tecnico")
        self.assertEqual(len(r), len({o[u"destino"] for o in r}))

    def test_oferta_sem_nada_em_comum_fica_de_fora(self):
        r = BM.buscar(self.raiz, formato=u"moldes de croche", nicho=u"artesanato",
                      persona=u"artesa")
        self.assertEqual(r, [])

    def test_persona_sozinha_nao_faz_oferta_parecida(self):
        u"""Na primeira busca real, quatro ofertas entraram com nota 0,20 porque a palavra "atende"
        aparecia na persona delas e na do pedido. Persona em comum com formato e nicho diferentes nao
        ensina copy nenhuma: o que se modela e como se fala do FORMATO."""
        r = BM.buscar(self.raiz, formato=u"planilha de orcamento", nicho=u"marcenaria",
                      persona=u"tecnico que atende na casa do cliente")
        self.assertEqual(r, [])

    def test_formato_ou_nicho_em_comum_basta(self):
        r = BM.buscar(self.raiz, formato=u"nada a ver", nicho=u"engenharia civil", persona=u"ninguem")
        self.assertEqual([o[u"destino"] for o in r], [u"enxertoexemplar.exemplo.com"])

    def test_o_resultado_diz_por_que_cada_oferta_entrou(self):
        u"""Sem o porquê eu não consigo defender a escolha do modelo, nem ver quando ela está errada."""
        r = BM.buscar(self.raiz, formato=u"cartilhas de poda",
                      nicho=u"pomar de videiras", persona=u"podador de campo")
        self.assertIn(u"cartilhas", r[0][u"porque"])
        self.assertIn(u"pomar", r[0][u"porque"])


class TestCopysDistintas(Base):
    u"""Criativo nao e copy. Uma oferta do banco tem 7 criativos e 4 deles abrem com a mesma
    frase e tem as mesmas 92 palavras: e um texto so, montado com edicoes diferentes. Contar 7 copys
    ali faz o banco parecer mais rico do que e, e me faz achar que tenho 7 modelos quando tenho 3."""

    IGUAIS = [
        linha(u"e1", u"mapas visuais", u"engenharia civil", u"estudante", u"Obra", u"obra.site",
              palavras=92, gancho=u"Você olha uma questão de engenharia civil, reconhece o assunto,"),
        linha(u"e2", u"mapas visuais", u"engenharia civil", u"estudante", u"Obra", u"obra.site",
              palavras=92, gancho=u"Você olha uma questão de engenharia civil, reconhece o assunto,"),
        linha(u"e3", u"mapas visuais", u"engenharia civil", u"estudante", u"Obra", u"obra.site",
              palavras=175, gancho=u"Se você faz engenharia civil, olha isso aqui!"),
    ]

    def test_conta_copy_distinta_pelo_gancho_e_pelo_tamanho(self):
        o = BM.ofertas(self.IGUAIS)[0]
        self.assertEqual(o[u"criativos"], 3)
        self.assertEqual(o[u"copys"], 2)

    def test_criativo_repetido_nao_aparece_duas_vezes_entre_os_modelos(self):
        u"""Para modelar eu quero um de cada copy, nao as quatro edicoes da mesma."""
        with io.open(os.path.join(self.raiz, u"indice.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(self.IGUAIS, ensure_ascii=False))
        ms = BM.modelos(self.raiz, u"obra.site", uma_por_copy=True)
        self.assertEqual([m[u"slug"] for m in ms], [u"e1", u"e3"])

    def test_todas_as_edicoes_se_pedidas(self):
        with io.open(os.path.join(self.raiz, u"indice.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(self.IGUAIS, ensure_ascii=False))
        self.assertEqual(len(BM.modelos(self.raiz, u"obra.site")), 3)


class TestModelos(Base):
    def test_lista_os_criativos_da_oferta_com_a_copy_para_modelar(self):
        ms = BM.modelos(self.raiz, u"cantinhoestudante.exemplo.com")
        self.assertEqual([m[u"slug"] for m in ms], [u"c1", u"c2"])
        self.assertTrue(all(m[u"palavras"] for m in ms))

    def test_demonstracao_nao_entra_como_modelo(self):
        u"""A narração desses é a saída do produto: modelar em cima dela copia o exemplo."""
        ms = BM.modelos(self.raiz, u"apiarioexemplo.exemplo.com")
        self.assertEqual(ms, [])

    def test_demonstracao_aparece_se_pedida_de_proposito(self):
        ms = BM.modelos(self.raiz, u"apiarioexemplo.exemplo.com", so_copy=False)
        self.assertEqual([m[u"slug"] for m in ms], [u"d1", u"d2"])


class TestVocabulario(Base):
    def test_mostra_o_que_o_banco_cobre(self):
        u"""É como eu respondo "o banco tem oferta parecida com a sua?" sem reler o banco inteiro."""
        v = BM.vocabulario(self.raiz)
        self.assertEqual(v[u"ofertas"], 4)
        self.assertEqual(v[u"criativos"], 8)
        self.assertIn(u"engenharia civil", [n for n, _ in v[u"nichos"]])
        self.assertEqual(v[u"nichos"][0][1], 2)   # o nicho mais coberto vem primeiro


if __name__ == "__main__":
    unittest.main()
