# -*- coding: utf-8 -*-
u"""O pedido de copy de criativo: quais copys do banco servem de modelo para esta oferta.

A copy de criativo deixou de nascer na construção (modelada no vídeo do concorrente) e passou a
nascer na aba Criativos, depois dos takes e com um modo escolhido. Este módulo é a parte que se
decide por código, para a escolha do modelo ser legível e repetível:

  sugerir()  lê os arquivos da oferta e propõe os três campos da busca, para o operador conferir.
             Campo que os arquivos não respondem volta vazio: o operador preenche. Chute dentro de
             um campo que parece preenchido é pior do que campo em branco, porque ninguém revisa.

  pedido()   roda a busca no banco do modo escolhido e escolhe UMA copy do banco por criativo a
             escrever, em rodízio entre as ofertas parecidas: cinco copys da mesma oferta soariam
             todas como o mesmo anunciante, e o que se quer é o mesmo FORMATO em vozes diferentes.

O modo "manual" não tem pedido nenhum: o operador traz a copy dele. A copy de um criativo vem de um
modo só, nunca dos dois, então o modo fica gravado no criativo.
"""
import io
import json
import os
import shutil
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import copy_criativo as CC


def banco_falso(raiz, linhas):
    u"""Um banco com indice.json e um copy.md por criativo, como o de verdade."""
    if not os.path.isdir(os.path.join(raiz, u"fontes")):
        os.makedirs(os.path.join(raiz, u"fontes"))
    with io.open(os.path.join(raiz, u"indice.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(linhas, ensure_ascii=False))
    for l in linhas:
        d = os.path.join(raiz, u"fontes", l[u"slug"])
        if not os.path.isdir(d):
            os.makedirs(d)
        with io.open(os.path.join(d, u"copy.md"), "w", encoding="utf-8") as f:
            f.write(u"# %s\n\n## A narração, de corrido\n\n%s\n" % (l[u"slug"], l.get(u"_fala") or u"fala"))


def linha(slug, formato, nicho, persona, destino, palavras=150, gancho=None, fala=u"a fala inteira"):
    return {u"slug": slug, u"formato": formato, u"nicho": nicho, u"persona": persona,
            u"destino": destino, u"anunciante": destino.split(u".")[0], u"palavras": palavras,
            u"narracao": u"copy", u"gancho": gancho or (u"gancho de " + slug), u"volume": u"",
            u"momento": u"", u"promessa": u"promessa", u"oferta_chama": u"", u"preco_falado": False,
            u"onde": u"fontes", u"_fala": fala}


INDICE = [
    linha(u"a1", u"cartilhas de poda", u"pomar de citros", u"podador", u"pomar.exemplo.com"),
    linha(u"a2", u"cartilhas de poda", u"pomar de citros", u"podador", u"pomar.exemplo.com", palavras=128),
    linha(u"a3", u"cartilhas de poda", u"pomar de citros", u"podador", u"pomar.exemplo.com", palavras=99),
    linha(u"b1", u"cartilhas de enxertia", u"pomar de videiras", u"podador de campo", u"videira.exemplo.com"),
    linha(u"b2", u"cartilhas de enxertia", u"pomar de videiras", u"podador de campo", u"videira.exemplo.com", palavras=140),
    linha(u"c1", u"mapas visuais de formulas", u"engenharia civil", u"estudante", u"eng.site"),
]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bancos = {}
        for modo in (u"produto", u"storytelling"):
            r = os.path.join(self.tmp, u"banco-" + modo)
            os.makedirs(r)
            banco_falso(r, INDICE)
            self.bancos[modo] = r
        self.oferta = os.path.join(self.tmp, u"oferta")
        os.makedirs(os.path.join(self.oferta, u"docs"))

    def pedir(self, **kw):
        kw.setdefault(u"modo", u"produto")
        kw.setdefault(u"formato", u"cartilhas de poda")
        kw.setdefault(u"nicho", u"pomar de quintal")
        kw.setdefault(u"persona", u"podador de quintal")
        kw.setdefault(u"quantas", 5)
        kw.setdefault(u"bancos", self.bancos)
        return CC.pedido(self.oferta, **kw)


class TestModos(unittest.TestCase):
    def test_sao_tres_e_manual_e_um_deles(self):
        chaves = [k for k, _ in CC.MODOS]
        self.assertEqual(chaves, [u"produto", u"storytelling", u"manual"])

    def test_manual_nao_usa_banco(self):
        self.assertFalse(CC.usa_banco(u"manual"))
        self.assertTrue(CC.usa_banco(u"produto"))
        self.assertTrue(CC.usa_banco(u"storytelling"))


class TestSugerir(Base):
    def test_tira_formato_e_nicho_da_headline_da_persona(self):
        with io.open(os.path.join(self.oferta, u"persona.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"headline": u"+100 Cartilhas de Poda para o Pomar de Quintal",
                                u"quem_compra": u"podador de quintal que cuida de limoeiro e laranjeira"}, ensure_ascii=False))
        s = CC.sugerir(self.oferta)
        self.assertIn(u"Cartilhas", s[u"formato"])
        self.assertIn(u"Pomar de Quintal", s[u"nicho"] + s[u"formato"])
        self.assertIn(u"podador", s[u"persona"])

    def test_campo_que_a_oferta_nao_responde_volta_vazio(self):
        u"""Chute dentro de um campo que parece preenchido é pior do que campo em branco."""
        s = CC.sugerir(self.oferta)
        self.assertEqual((s[u"formato"], s[u"nicho"], s[u"persona"]), (u"", u"", u""))
        self.assertTrue(s[u"faltam"])

    def test_nota_de_modelagem_nao_vira_persona(self):
        u"""Em oferta de idioma o quem_compra responde sobre a LOCALIZACAO, nao sobre quem compra:
        "a mesma persona do concorrente, no mercado americano". Como termo de busca isso nao acha
        nada e, pior, parece preenchido, entao ninguem o revisa. Melhor vazio com a razao escrita."""
        for nota in (u"a mesma persona do concorrente, no mercado americano",
                     u"Levar para o LATAM (espanhol)",
                     u"a mesma persona do concorrente"):
            with io.open(os.path.join(self.oferta, u"persona.json"), "w", encoding="utf-8") as f:
                f.write(json.dumps({u"quem_compra": nota}, ensure_ascii=False))
            s = CC.sugerir(self.oferta)
            self.assertEqual(s[u"persona"], u"", nota)
            self.assertIn(u"persona", s[u"faltam"], nota)
            self.assertIn(u"modelagem", s[u"de_onde"][u"persona"], nota)

    def test_persona_de_verdade_passa(self):
        with io.open(os.path.join(self.oferta, u"persona.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"quem_compra": u"apicultor que extrai mel no próprio quintal"},
                               ensure_ascii=False))
        s = CC.sugerir(self.oferta)
        self.assertIn(u"apicultor", s[u"persona"])

    def test_apelido_curto_e_marcado_como_apelido(self):
        u"""persona.json.headline as vezes e a headline de venda e as vezes e o apelido que o operador
        digitou ("Macieira", "Figueira"). Quem le o campo precisa saber em qual dos dois esta."""
        with io.open(os.path.join(self.oferta, u"persona.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"headline": u"Geladeira"}, ensure_ascii=False))
        s = CC.sugerir(self.oferta)
        self.assertEqual(s[u"formato"], u"Geladeira")
        self.assertIn(u"apelido", s[u"de_onde"][u"formato"])

    def test_headline_de_venda_nao_e_marcada_como_apelido(self):
        with io.open(os.path.join(self.oferta, u"persona.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"headline": u"+120 Fichas Visuais de Diagnóstico em Controles e Videogames"},
                               ensure_ascii=False))
        s = CC.sugerir(self.oferta)
        self.assertNotIn(u"apelido", s[u"de_onde"][u"formato"])

    def test_diz_de_onde_tirou_cada_campo(self):
        with io.open(os.path.join(self.oferta, u"persona.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"headline": u"+100 Mapas Visuais de Bioquímica"}, ensure_ascii=False))
        s = CC.sugerir(self.oferta)
        self.assertIn(u"persona.json", s[u"de_onde"][u"formato"])


class TestQuemCompraEmLista(Base):
    u"""A persona.json guarda quem_compra como TEXTO em 97 ofertas e como LISTA em 12, uma linha por
    situação de vida. sugerir() chamava .strip() direto e estourava com AttributeError. Como a aba de
    criativos monta a busca por aqui ao desenhar, a aba inteira dessas 12 não abria: descoberto em
    07/11/2026 ao enfileirar as copys do teste dos cinco criativos, na primeira oferta da lista.
    """

    def persona(self, **kv):
        with io.open(os.path.join(self.oferta, u"persona.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(kv, ensure_ascii=False))

    def test_a_lista_vira_termos_de_busca_sem_perder_nenhuma(self):
        self.persona(headline=u"100 RDS Visuais para Frotas",
                     quem_compra=[u"gestor de frota", u"técnico de segurança do trabalho"])
        s = CC.sugerir(self.oferta)
        self.assertIn(u"gestor de frota", s[u"persona"])
        self.assertIn(u"técnico de segurança", s[u"persona"])

    def test_texto_continua_como_era(self):
        self.persona(headline=u"100 RDS Visuais para Frotas", quem_compra=u"gestor de frota")
        self.assertEqual(CC.sugerir(self.oferta)[u"persona"], u"gestor de frota")

    def test_lista_vazia_nao_inventa_persona(self):
        self.persona(headline=u"100 RDS Visuais para Frotas", quem_compra=[])
        s = CC.sugerir(self.oferta)
        self.assertEqual(s[u"persona"], u"")
        self.assertIn(u"persona", s[u"faltam"])

    def test_headline_em_lista_tambem_nao_derruba(self):
        self.persona(headline=[u"100 RDS Visuais para Frotas"], quem_compra=u"gestor de frota")
        self.assertIn(u"RDS", CC.sugerir(self.oferta)[u"formato"])

    def test_nota_de_modelagem_dentro_da_lista_continua_barrada(self):
        u"""Lista não é brecha: o que vale para o texto vale para a lista inteira."""
        self.persona(headline=u"100 RDS Visuais para Frotas",
                     quem_compra=[u"a mesma persona do concorrente, no mercado hispano"])
        self.assertEqual(CC.sugerir(self.oferta)[u"persona"], u"")


class TestPedido(Base):
    def test_escolhe_uma_copy_do_banco_por_criativo(self):
        p = self.pedir(quantas=3)
        self.assertEqual(len(p[u"modelos"]), 3)
        self.assertEqual(len({m[u"slug"] for m in p[u"modelos"]}), 3)

    def test_rodizio_entre_as_ofertas_em_vez_de_cinco_da_mesma(self):
        u"""Cinco copys da mesma oferta soariam todas como o mesmo anunciante."""
        p = self.pedir(quantas=4)
        destinos = [m[u"destino"] for m in p[u"modelos"]]
        self.assertEqual(destinos[:2], [u"pomar.exemplo.com", u"videira.exemplo.com"])
        self.assertLessEqual(destinos.count(u"pomar.exemplo.com"), 2)

    def test_cada_modelo_traz_a_copy_inteira_para_ler(self):
        p = self.pedir(quantas=1)
        m = p[u"modelos"][0]
        self.assertTrue(m[u"copy_md"].endswith(u"copy.md"))
        self.assertTrue(os.path.exists(m[u"copy_md"]))
        self.assertIn(u"palavras", m)

    def test_diz_quando_o_banco_nao_tem_modelo_suficiente(self):
        u"""Pedir 5 e achar 3 vira uma frase, nunca um quinto inventado."""
        p = self.pedir(quantas=99)
        self.assertLess(len(p[u"modelos"]), 99)
        self.assertIn(u"99", p[u"aviso"])
        self.assertIn(str(len(p[u"modelos"])), p[u"aviso"])

    def test_sem_nada_parecido_no_banco_o_pedido_vem_vazio_e_explicado(self):
        p = self.pedir(formato=u"moldes de croche", nicho=u"artesanato", persona=u"artesa")
        self.assertEqual(p[u"modelos"], [])
        self.assertTrue(p[u"aviso"])

    def test_o_pedido_diz_por_que_cada_oferta_entrou(self):
        p = self.pedir(quantas=2)
        self.assertTrue(all(m[u"porque"] for m in p[u"modelos"]))

    def test_modo_manual_nao_faz_pedido(self):
        p = self.pedir(modo=u"manual")
        self.assertEqual(p[u"modelos"], [])
        self.assertIn(u"manual", p[u"aviso"].lower())

    def test_o_pedido_guarda_o_modo_e_os_campos_da_busca(self):
        p = self.pedir(quantas=2)
        self.assertEqual(p[u"modo"], u"produto")
        self.assertEqual(p[u"busca"][u"formato"], u"cartilhas de poda")

    def test_o_tamanho_alvo_vem_do_modelo_e_nao_de_media_do_banco(self):
        u"""A mediana por oferta vai de 72 a 315 palavras: mirar na média do banco erra nas duas pontas."""
        p = self.pedir(quantas=3)
        for m in p[u"modelos"]:
            self.assertEqual(m[u"palavras_alvo"], m[u"palavras"])


LIMPA = (u"Se você faz estágio de enfermagem e trava ao lado do leito, olha isso. "
         u"Você abre na tela um cartão ilustrado com o passo a passo daquela etapa. "
         u"Então clique agora em Saiba Mais aqui embaixo e garanta o seu acesso.")


class TestConferirACopy(unittest.TestCase):
    u"""Duas regras da casa, decididas depois do primeiro lote de dez criativos: a copy do vídeo não
    fala de valor (o preço mora na página, onde dá para conferir contra o checkout, e na narração
    gravada ele envelhece junto com o anúncio) e toda copy fecha com um CTA claro, verbo de ação mais
    destino. A conferência APONTA: quem reescreve é o agente ou o operador."""

    def test_copy_limpa_e_com_cta_nao_tem_problema(self):
        self.assertEqual(CC.conferir(LIMPA), [])

    def test_preco_em_reais_e_apontado(self):
        p = CC.conferir(LIMPA.replace(u"Então clique", u"Tudo isso sai por R$ 27,90. Então clique"))
        self.assertEqual(len(p), 1, p)
        self.assertIn(u"valor", p[0].lower())
        self.assertIn(u"R$", p[0])

    def test_preco_colado_no_numero_tambem_e_apontado(self):
        u"""R$27,90 sem espaço é o mesmo preço: a busca não pode depender do espaço."""
        p = CC.conferir(LIMPA.replace(u"Então clique", u"Sai por R$27,90. Então clique"))
        self.assertEqual(len(p), 1, p)

    def test_comparativo_de_valor_e_apontado(self):
        u"""Foi o que apareceu no lote de dez: 'sai por menos que um almoço na estrada'."""
        p = CC.conferir(LIMPA.replace(u"Então clique",
                                      u"Sai por menos que um almoço na estrada. Então clique"))
        self.assertEqual(len(p), 1, p)
        self.assertIn(u"valor", p[0].lower())

    def test_a_palavra_valor_e_apontada(self):
        p = CC.conferir(LIMPA.replace(u"Então clique", u"E o melhor é o valor dessa pasta. Então clique"))
        self.assertEqual(len(p), 1, p)

    def test_quanto_custa_e_apontado(self):
        p = CC.conferir(LIMPA.replace(u"Então clique", u"O melhor é quanto custa levar isso. Então clique"))
        self.assertEqual(len(p), 1, p)

    def test_gratis_e_mencao_de_valor(self):
        p = CC.conferir(LIMPA.replace(u"Então clique", u"E os seis bônus vão de graça. Então clique"))
        self.assertEqual(len(p), 1, p)

    def test_aponta_os_trechos_e_nao_so_a_regra(self):
        u"""O operador precisa saber QUAL frase reescrever, senão lê a copy inteira de novo."""
        p = CC.conferir(LIMPA.replace(u"Então clique", u"Sai por R$ 27,90, com desconto. Então clique"))
        self.assertEqual(len(p), 1, p)
        self.assertIn(u"R$", p[0])
        self.assertIn(u"desconto", p[0].lower())

    def test_valor_tecnico_do_componente_nao_e_mencao_de_valor(self):
        u"""Da copy de Mapas de Diagnóstico: 'meço o resistor pelo valor impresso'. Valor de resistor
        não é preço, e o nicho inteiro fala assim."""
        self.assertEqual(CC.conferir(LIMPA.replace(
            u"olha isso", u"meço o resistor pelo valor impresso")), [])

    def test_valor_esperado_da_medicao_nao_e_mencao_de_valor(self):
        self.assertEqual(CC.conferir(LIMPA.replace(
            u"olha isso", u"você mede com o valor esperado do lado")), [])

    def test_casos_reais_nao_e_mencao_de_valor(self):
        u"""'reais' sozinho é adjetivo antes de ser moeda: o que faz dele preço é o número na frente."""
        self.assertEqual(CC.conferir(LIMPA.replace(
            u"olha isso", u"são fichas com casos reais do plantão")), [])

    def test_preco_em_reais_escrito_por_extenso_e_apontado(self):
        p = CC.conferir(LIMPA.replace(u"Então clique", u"Tudo isso por 27 reais. Então clique"))
        self.assertEqual(len(p), 1, p)
        self.assertIn(u"27 reais", p[0])

    def test_o_melhor_e_o_valor_e_apontado(self):
        u"""Da copy de RDS, e é a frase que o operador apontou: 'E o melhor é o valor dessa pasta'."""
        p = CC.conferir(LIMPA.replace(u"Então clique", u"E o melhor é o valor dessa pasta. Então clique"))
        self.assertEqual(len(p), 1, p)

    def test_valorizar_nao_e_mencao_de_valor(self):
        u"""Palavra que só CONTÉM 'valor' não é preço: aviso falso é aviso que ninguém lê."""
        self.assertEqual(CC.conferir(LIMPA.replace(u"olha isso", u"isso valoriza o seu plantão")), [])

    def test_copy_sem_cta_e_apontada(self):
        p = CC.conferir(u"Você abre na tela o cartão daquela etapa. "
                        u"São mais de 120 guias, com a cena desenhada e o que observar.")
        self.assertEqual(len(p), 1, p)
        self.assertIn(u"CTA", p[0])

    def test_cta_sem_destino_e_apontado(self):
        u"""'Garanta o seu' não diz onde clicar: verbo sem destino não é CTA claro."""
        p = CC.conferir(u"Você abre na tela o cartão daquela etapa. Então garanta o seu agora.")
        self.assertEqual(len(p), 1, p)
        self.assertIn(u"destino", p[0].lower())

    def test_cta_no_meio_nao_vale_pelo_fecho(self):
        u"""É o fim do criativo que manda a pessoa agir; CTA no meio deixa o fecho sem passo seguinte."""
        p = CC.conferir(u"Clique agora em Saiba Mais para ver. "
                        u"São mais de 120 guias, com a cena desenhada. "
                        u"E a ficha fica com você para sempre.")
        self.assertEqual(len(p), 1, p)
        self.assertIn(u"CTA", p[0])

    def test_toque_no_botao_aqui_embaixo_vale_como_cta(self):
        self.assertEqual(CC.conferir(u"Você abre na tela o cartão daquela etapa. "
                                     u"Toque no botão aqui embaixo e comece hoje."), [])

    def test_aponta_as_duas_regras_de_uma_vez(self):
        p = CC.conferir(u"Você abre o cartão daquela etapa. Tudo isso por R$ 27,90.")
        self.assertEqual(len(p), 2, p)

    def test_copy_vazia_nao_quebra(self):
        self.assertEqual(len(CC.conferir(u"")), 1)
        self.assertEqual(len(CC.conferir(None)), 1)


class TestGravar(Base):
    def test_grava_o_pedido_na_pasta_da_oferta(self):
        p = self.pedir(quantas=2)
        caminho = CC.gravar(self.oferta, p)
        self.assertTrue(os.path.exists(caminho))
        with io.open(caminho, encoding="utf-8") as f:
            lido = json.load(f)
        self.assertEqual(len(lido[u"modelos"]), 2)

    def test_rodada_nova_nao_apaga_a_anterior(self):
        a = CC.gravar(self.oferta, self.pedir(quantas=1))
        b = CC.gravar(self.oferta, self.pedir(quantas=2))
        self.assertNotEqual(a, b)
        self.assertTrue(os.path.exists(a))


if __name__ == "__main__":
    unittest.main()
