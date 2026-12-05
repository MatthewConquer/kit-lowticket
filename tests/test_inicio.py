# -*- coding: utf-8 -*-
"""O Início como painel de entrada: o inventário de espera, o cartão em destaque, a faixa de cinco
números e a lista de um tipo por vez.

Desenho: docs/superpowers/specs/2026-11-06-inicio-painel-de-entrada-design.md
Plano:   docs/superpowers/plans/2026-11-06-inicio-painel-de-entrada.md

O defeito que motivou tudo: o subtítulo dizia 122 coisas esperando e a tela mostrava 90, porque a
lista tinha teto (`esperando[:30]`) e o contador não. Agora o número e a lista saem do MESMO
levantamento, então não podem discordar.
"""
import io, json, os, unittest

from tests.test_refazer_bumps import Base
from motor import config as _cfg
from painel import dados as D, tela_contas, telas

CHAVES = ("perguntas", "bumps", "estilos", "paginas", "concepcoes")


class BaseI(Base):
    def ticket_aguardando_humano(self, id_=u"constr-x", pergunta=u"A oferta tem dois preços; qual vale?"):
        return self.gravar({"id": id_, "oferta": "CONSTRUCAO/x", "estado": "aguardando_humano",
                            "humano": {"pergunta": pergunta}})

    def ticket_aguardando_estilo(self, id_=u"constr-y"):
        return self.gravar({"id": id_, "oferta": "CONSTRUCAO/y", "estado": "aguardando_estilo",
                            "entrada": {"titulo": u"Oferta Y"}})

    def concepcao_esperando(self, lote=u"2026-11-01", n=1):
        """Registros de garimpo aprovados na triagem e sem decisão: o que o Início chama de concepção."""
        d = os.path.join(D.DADOS, lote)
        os.makedirs(d, exist_ok=True)
        for i in range(n):
            r = {"id": u"c%d" % i, "aprovado_triagem": True, "nota": 8.0,
                 "entrada": {"titulo": u"Concorrente %d" % i, "status": "escalando"},
                 "modelagens": [{"n": 1, "headline": u"Uma dor, um nome"}]}
            with io.open(os.path.join(d, u"c%d.json" % i), "w", encoding="utf-8") as f:
                f.write(json.dumps(r, ensure_ascii=False))


class TestInventario(BaseI):
    def test_cinco_tipos_na_ordem_de_prioridade(self):
        inv = telas.inventario_de_espera()
        self.assertEqual([x["chave"] for x in inv], list(CHAVES))

    def test_a_soma_bate_com_o_contador_do_painel(self):
        """O defeito que motivou tudo: o subtítulo dizia 122 e a tela mostrava 90."""
        self.ticket_aguardando_humano(); self.ticket_aguardando_estilo(); self.concepcao_esperando(n=34)
        inv = telas.inventario_de_espera()
        self.assertEqual(sum(x["n"] for x in inv), D.contadores()["inbox"])

    def test_cada_tipo_traz_os_itens_inteiros_sem_teto(self):
        self.concepcao_esperando(n=34)
        for x in telas.inventario_de_espera():
            self.assertEqual(len(x["itens"]), x["n"], x["chave"])

    def test_so_os_tres_primeiros_travam(self):
        trava = {x["chave"]: x["trava"] for x in telas.inventario_de_espera()}
        self.assertTrue(trava["perguntas"]); self.assertTrue(trava["bumps"]); self.assertTrue(trava["estilos"])
        self.assertFalse(trava["paginas"]); self.assertFalse(trava["concepcoes"])


class TestDestaque(BaseI):
    def test_com_pergunta_aberta_ela_e_o_destaque(self):
        self.ticket_aguardando_humano()
        self.assertIn(u"Um agente está parado", telas.inicio())

    def test_a_pergunta_ganha_do_monte_de_concepcoes(self):
        """A prioridade não é a quantidade, é o que está travado."""
        self.ticket_aguardando_humano(); self.concepcao_esperando(n=62)
        html = telas.inicio()
        self.assertIn(u"Um agente está parado", html)
        self.assertNotIn(u"Nada travado agora", html)

    def test_sem_nada_travado_diz_isso_e_aponta_o_proximo(self):
        self.assertIn(u"Nada travado agora", telas.inicio())

    def test_so_concepcoes_nao_trava_e_o_destaque_aponta_o_monte(self):
        self.concepcao_esperando(n=62)
        html = telas.inicio()
        self.assertIn(u"Nada travado agora", html)
        self.assertIn(u"62", html)

    def test_numero_zerado_fica_apagado_e_sem_link(self):
        """A ausência também é informação: o zero aparece, mas não é clicável."""
        html = telas.inicio()
        self.assertIn(u"perguntas de agente", html)
        self.assertIn(u'class="num apagado"', html)
        self.assertNotIn(u"tipo=perguntas", html)

    def test_numero_com_itens_e_clicavel(self):
        self.ticket_aguardando_humano()
        self.assertIn(u"tipo=perguntas", telas.inicio())

    def test_a_lista_mostra_um_tipo_por_vez_inteiro(self):
        """Com um tipo que mora aqui; concepções e páginas têm casa e só ganham o link."""
        for i in range(34):
            self.ticket_aguardando_estilo(u"constr-e%d" % i)
        inv = {x["chave"]: x for x in telas.inventario_de_espera()}
        html = telas.inicio(tipo=u"estilos")
        self.assertIn(u"%d de %d na tela" % (inv["estilos"]["n"], inv["estilos"]["n"]), html)
        self.assertEqual(34, inv["estilos"]["n"])

    def test_tipo_inventado_cai_no_padrao_e_nao_estoura(self):
        self.assertTrue(telas.inicio(tipo=u"banana"))
        self.assertTrue(telas.inicio(tipo=u""))

    def test_os_dois_que_tem_casa_apontam_para_ela(self):
        """Concepções e páginas não são copiadas para cá: a lista leva para o lugar que faz melhor."""
        self.concepcao_esperando(n=3)
        self.assertIn(u"/garimpo", telas.inicio(tipo=u"concepcoes"))


# uma conta como o painel a ve de verdade: as duas barras, o plano, as redefinicoes e o carimbo
CONTA = {"tipo": "codex", "id": "b", "nome": u"Codex B", "situacao": "livre", "rodando": 0,
         "uso": {"cinco_h": 12.0, "reset_5h": u"2026-11-06T22:00:00+00:00",
                 "semana": 40.0, "reset_semana": u"2026-11-12T03:00:00+00:00",
                 "janela_semana_seg": 604800, "plano": u"Plus", "email": u"x@y.z",
                 "redefinicoes": {"disponiveis": 1}, "quando_txt": u"19:07:11"}}


class TestContasNoInicio(BaseI):
    """O bloco da coluna da direita: tres linhas por conta, uma barra so.

    O teste traz o uso na mao em vez de chamar K.resumo(), que le as contas de verdade do servidor:
    o que esta sendo afirmado e o DESENHO da linha, e ele nao pode depender de quantas contas estao
    logadas na hora de rodar a suite.
    """
    def test_uma_barra_por_conta_e_sem_carimbo_de_segundos(self):
        html = tela_contas.linha_inicio(CONTA)
        self.assertNotRegex(html, r"\d{2}:\d{2}:\d{2}")   # o "lido às 19:07:11"
        self.assertIn(u"zera", html)
        self.assertEqual(1, html.count(u'class="barra"'))   # a da semana; a de 5 horas saiu

    def test_a_linha_diz_o_nome_o_plano_e_o_restante(self):
        html = tela_contas.linha_inicio(CONTA)
        self.assertIn(u"Codex B", html)
        self.assertIn(u"Plus", html)
        self.assertIn(u"60% restante", html)                # 100 - 40 de semana

    def test_conta_sem_uso_diz_que_esta_consultando_e_nao_estoura(self):
        self.assertIn(u"consultando", tela_contas.linha_inicio(dict(CONTA, uso={})))

    def test_o_bloco_usa_a_linha_curta(self):
        """Se o bloco voltar a usar a linha inteira, as duas barras voltam com ela."""
        html = tela_contas.bloco_inicio()
        self.assertNotIn(u"5 horas", html)


def _lista(html):
    """So o pedaco da coluna da esquerda, sem as construcoes da direita."""
    a = html.find(u'class="list"')
    if a < 0: return u""
    return html[a:html.index(u'class="lado"')]


class TestSemTeto(BaseI):
    """O teste antigo comparava n com len(itens), e n E len(itens): nao podia falhar nunca.

    O que precisa ser afirmado e outra coisa: quantos itens a TELA desenha. Era ali que o teto
    estava (esperando[:30]) e era ali que o numero e a lista discordavam.
    """
    def test_a_tela_desenha_um_item_por_item_do_inventario(self):
        for i in range(34):
            self.ticket_aguardando_estilo(u"constr-e%d" % i)
        html = telas.inicio(tipo=u"estilos")
        self.assertIn(u"34 de 34 na tela", html)
        self.assertEqual(34, _lista(html).count(u'class="item"'))

    def test_o_subtitulo_sai_do_mesmo_inventario_que_a_faixa(self):
        """O 124 em cima da faixa vinha de uma segunda varredura: duas contas que podiam divergir."""
        self.ticket_aguardando_humano(); self.ticket_aguardando_estilo(); self.concepcao_esperando(n=7)
        html = telas.inicio()
        soma = sum(x["n"] for x in telas.inventario_de_espera())
        self.assertIn(u"%d coisas esperando voc\u00ea" % soma, html)


class TestNaoCopiaOQueTemCasa(BaseI):
    """O desenho: os dois tipos que tem casa ganham um link para ela EM VEZ de serem copiados."""

    def test_a_faixa_das_concepcoes_leva_ao_garimpo_e_nao_a_uma_copia(self):
        self.concepcao_esperando(n=62)
        html = telas.inicio()
        self.assertIn(u'href="/garimpo', html)
        self.assertNotIn(u"tipo=concepcoes", html)

    def test_a_faixa_das_paginas_leva_as_construcoes(self):
        html = telas.inicio()
        self.assertNotIn(u"tipo=paginas", html)

    def test_pedir_concepcoes_na_url_nao_desenha_as_62_aqui(self):
        """Quem chegar com o endereco antigo nao leva a lista de trabalho de volta para a entrada."""
        self.concepcao_esperando(n=62)
        self.assertEqual(0, _lista(telas.inicio(tipo=u"concepcoes")).count(u'class="item"'))


class TestPreviaDaOferta(unittest.TestCase):
    """O CSS que o painel injeta no documento da OFERTA nao pode usar token do painel."""

    def test_o_contorno_do_realce_nao_depende_de_token_que_nao_existe_la(self):
        from painel import tela_pagina
        trecho = tela_pagina.CSS[tela_pagina.CSS.index(u"__pvhl{"):][:260]
        self.assertNotIn(u"var(--", trecho)


if __name__ == "__main__":
    unittest.main()
