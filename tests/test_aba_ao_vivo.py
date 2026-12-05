# -*- coding: utf-8 -*-
u"""O lado do servidor que deixa a aba Criativos se atualizar sem recarregar.

Três peças pequenas, cada uma com uma razão:

  quer_json(form)   o POST veio por fetch da própria aba, então a resposta é JSON e o navegador não
                    navega. Sem isto, o fetch recebe a página inteira de volta e não há como saber se
                    deu certo sem raspar HTML.

  bloco_copys(t)    o pedaço da tela que mostra as copys escritas, isolado, para o navegador buscar só
                    ele quando a assinatura mudar. Antes só existia dentro da função que desenha a
                    página inteira.

  os dois juntos    é o que troca o location.reload() por uma troca de pedaço.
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

from motor import config
from painel import servidor
from painel import tela_criativos as TC

# O cabeçalho que o agente escreve antes das copys, seguido de duas copys. É o formato real do
# Criativos/_copy/copys-NN.md.
LOTE_COM_CABECALHO = u"""# Copys de criativo, lote 01

**Oferta:** 120 Diagnosticos de Refrigerador.
**Modo:** Copy focando em produto.

---

## Copy 1

a primeira copy

**Modelo:** veio de tal

## Copy 2

a segunda copy
"""


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR)
        config.OFERTAS_DIR = tempfile.mkdtemp()
        config.FILA_DIR = tempfile.mkdtemp()
        config.LOGS_DIR = tempfile.mkdtemp()
        self.addCleanup(self._devolver)
        self.id = u"constr-aovivo"
        self.t = {u"id": self.id, u"oferta": u"CONSTRUCAO/aovivo", u"fluxo": u"construir-oferta",
                  u"estado": u"concluido", u"passo": 0, u"entrada": {u"titulo": u"Oferta"}}
        with io.open(os.path.join(config.FILA_DIR, self.id + u".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(self.t, ensure_ascii=False))
        self.pasta = os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"aovivo")
        os.makedirs(os.path.join(self.pasta, u"Criativos"))

    def _devolver(self):
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = self._orig

    def escrever_copys(self, texto=None, n=1):
        d = os.path.join(self.pasta, u"Criativos", u"_copy")
        if not os.path.isdir(d):
            os.makedirs(d)
        with io.open(os.path.join(d, u"copys-%02d.md" % n), "w", encoding="utf-8") as f:
            f.write(texto or u"## Copy 1\n\nprimeira copy escrita\n\n## Copy 2\n\nsegunda copy\n")


class TestQuerJson(unittest.TestCase):
    def test_form_marcado_pede_json(self):
        self.assertTrue(servidor.quer_json({u"_json": [u"1"]}))

    def test_form_normal_navega_como_sempre(self):
        u"""O formulário sem JavaScript continua postando e sendo redirecionado: o caminho antigo fica."""
        self.assertFalse(servidor.quer_json({}))
        self.assertFalse(servidor.quer_json({u"_json": [u""]}))
        self.assertFalse(servidor.quer_json({u"_json": [u"0"]}))


class TestBlocoCopys(Base):
    def test_sem_copy_escrita_o_bloco_vem_vazio(self):
        self.assertEqual(TC.bloco_copys(self.t).strip(), u"")

    def test_com_copy_escrita_o_bloco_traz_cada_uma(self):
        self.escrever_copys()
        h = TC.bloco_copys(self.t)
        self.assertIn(u"Copy 1", h)
        self.assertIn(u"Copy 2", h)
        self.assertIn(u"primeira copy escrita", h)

    def test_o_bloco_diz_de_qual_lote_veio(self):
        u"""Com mais de um lote escrito, saber qual está na tela evita olhar o lote errado."""
        self.escrever_copys()
        self.assertIn(u"copys-01.md", TC.bloco_copys(self.t))

    def test_o_bloco_tem_o_botao_que_joga_na_caixa(self):
        self.escrever_copys()
        self.assertIn(u"usarCopy(", TC.bloco_copys(self.t))

    def test_o_mesmo_bloco_aparece_na_tela_inteira(self):
        u"""Um desenho só: se a tela e o pedaço divergirem, o que entra ao vivo fica diferente do que
        aparece ao recarregar, e o operador não sabe em qual acreditar."""
        self.escrever_copys()
        os.makedirs(os.path.join(self.pasta, u"Criativos", u"takes"))
        with io.open(os.path.join(self.pasta, u"Criativos", u"takes", u"t.mp4"), "wb") as f:
            f.write(b"v")
        self.assertIn(TC.bloco_copys(self.t).strip()[:200], TC.tela(self.t))


class TestCabecalhoNaoEhCopy(Base):
    u"""O arquivo que o agente escreve começa com um cabeçalho: a oferta, o modo, os números usados e
    a conferência de sobreposição. Ele era partido junto com as copys e virava a primeira delas, com
    botão de colar e tudo: quem clicasse mandava o cabeçalho para a caixa da narração."""

    def test_o_cabecalho_nao_entra_como_copy(self):
        self.escrever_copys(LOTE_COM_CABECALHO)
        self.assertEqual(TC.bloco_copys(self.t).count(u"usarCopy("), 2,
                         u"o cabeçalho ganhou botão de colar")

    def test_o_cabecalho_continua_a_vista(self):
        u"""Ele diz quais números foram usados e que a sobreposição foi conferida: não se joga fora."""
        self.escrever_copys(LOTE_COM_CABECALHO)
        self.assertIn(u"Copy focando em produto", TC.bloco_copys(self.t))

    def test_o_botao_cola_so_a_narracao(self):
        u"""A seção traz a copy, o modelo e a tabela frase a frase. Só a copy é narrada."""
        self.escrever_copys(LOTE_COM_CABECALHO)
        h = TC.bloco_copys(self.t)
        self.assertIn(u"a primeira copy", h)
        i = h.find(u"usarCopy(")
        j = h.find(u")", i)
        self.assertNotIn(u"Modelo", h[i:j], u"o botão está colando o bloco de procedência junto")

    def test_arquivo_sem_cabecalho_tambem_funciona(self):
        self.escrever_copys(u"## Copy 1\n\nsó a copy\n")
        self.assertEqual(TC.bloco_copys(self.t).count(u"usarCopy("), 1)


class TestAvisoDeRegraNaCopy(Base):
    u"""A copy escrita passa pelo conferidor antes de o operador clicar em "usar esta": menção de
    valor e falta de CTA aparecem do lado da copy, não num relatório que ninguém abre."""

    def test_copy_com_preco_avisa_na_tela(self):
        self.escrever_copys(u"## Copy 1\n\nO cartão daquela etapa. Sai por R$ 27,90.\n")
        h = TC.bloco_copys(self.t)
        self.assertIn(u"R$ 27,90", h)
        self.assertIn(u"valor", h.lower())

    def test_copy_sem_cta_avisa_na_tela(self):
        self.escrever_copys(u"## Copy 1\n\nSão mais de 120 guias, com a cena desenhada.\n")
        self.assertIn(u"CTA", TC.bloco_copys(self.t))

    def test_copy_limpa_nao_ganha_aviso(self):
        self.escrever_copys(u"## Copy 1\n\nO cartão daquela etapa. "
                            u"Clique agora em Saiba Mais aqui embaixo.\n")
        h = TC.bloco_copys(self.t)
        self.assertNotIn(u"CTA", h)
        self.assertNotIn(u"menção de valor", h)

    def test_o_aviso_nao_tira_o_botao_de_usar(self):
        u"""A copy com problema continua colável: quem decide reescrever ou usar é o operador."""
        self.escrever_copys(u"## Copy 1\n\nSai por R$ 27,90.\n")
        self.assertIn(u"usarCopy(", TC.bloco_copys(self.t))

    def test_o_cabecalho_do_lote_nao_e_conferido(self):
        u"""O cabeçalho diz quais números foram usados, preço inclusive: não é copy narrada."""
        self.escrever_copys(u"Lote de produto, preço da oferta R$ 27,90 conferido.\n\n"
                            u"## Copy 1\n\nO cartão daquela etapa. "
                            u"Clique agora em Saiba Mais aqui embaixo.\n")
        h = TC.bloco_copys(self.t)
        self.assertNotIn(u"menção de valor", h)


def _dentro(h, ident):
    u"""O HTML de dentro da div com este id, contando a profundidade das tags.

    Testar por posicao no texto nao serve: o que importa e a arvore, nao se o atributo vem antes ou
    depois do outro."""
    i = h.find(u'id="%s"' % ident)
    if i < 0:
        return u""
    ini = h.index(u">", i) + 1
    prof, j = 1, ini
    while j < len(h):
        a, f = h.find(u"<div", j), h.find(u"</div", j)
        if f < 0:
            return h[ini:]
        if 0 <= a < f:
            prof += 1
            j = a + 4
        else:
            prof -= 1
            if prof == 0:
                return h[ini:f]
            j = f + 5
    return h[ini:]


def _regra(h, seletor):
    u"""O corpo da regra CSS deste seletor, como a tela manda para o navegador."""
    i = h.find(seletor + u"{")
    return h[i + len(seletor) + 1:h.index(u"}", i)] if i >= 0 else u""


class TestBarraQueAcompanha(Base):
    u"""O clique precisa dar sinal ONDE o operador esta, nao no alto da pagina.

    A tela de criativos tem 93 KB de HTML. A faixa de estado e o aviso ficavam no byte 37 mil, e os
    dois botoes de gerar no 67 mil e no 77 mil: o unico retorno do clique era desenhado 30 a 40 KB
    ACIMA do botao apertado, fora da vista. O botao piscava "enviando..." por uma fracao de segundo e
    voltava, e da altura em que o operador estava nada tinha acontecido.

    A barra e fixa na janela por isso: de qualquer altura da pagina, ela aparece no mesmo lugar."""

    def tela(self):
        import os as _os
        _os.makedirs(_os.path.join(self.pasta, u"Criativos", u"takes"))
        with io.open(_os.path.join(self.pasta, u"Criativos", u"takes", u"t.mp4"), "wb") as f:
            f.write(b"v")
        return TC.tela(self.t)

    def test_a_barra_e_fixa_na_janela(self):
        self.assertIn(u"position:fixed", _regra(self.tela(), u"#barraAb"))

    def test_a_barra_fica_no_pe_da_janela(self):
        u"""No alto ela cobriria o cabecalho e as caixas de copy, que e onde se digita."""
        self.assertIn(u"bottom:0", _regra(self.tela(), u"#barraAb"))

    def test_a_barra_comeca_escondida(self):
        u"""Sem nada rodando e sem aviso, ela nao come um pedaco da janela."""
        self.assertIn(u"display:none", _regra(self.tela(), u"#barraAb"))

    def test_o_aviso_do_clique_fica_dentro_da_barra(self):
        h = self.tela()
        self.assertIn(u'id="avisoAb"', _dentro(h, u"barraAb"))

    def test_a_linha_do_que_esta_rodando_fica_dentro_da_barra(self):
        h = self.tela()
        self.assertIn(u'id="vivosAb"', _dentro(h, u"barraAb"))

    def test_a_faixa_do_historico_continua_no_corpo(self):
        u"""A faixa com os ultimos oito tickets da oferta e outra coisa, e nao sai do lugar."""
        self.assertIn(u'id="faixaAb"', self.tela())

    def test_a_barra_acende_com_um_valor_e_nao_com_o_vazio(self):
        u"""Achado num banco de provas com o JS rodando, em 09/11/2026: a barra nunca aparecia.

        A regra #barraAb tem display:none, que e como ela comeca escondida. Mandar
        `b.style.display=''` nao a acende: apagar o estilo em linha devolve o comando ao CSS, e a regra
        esconde de novo. O valor tem de ser explicito. Nenhum teste do HTML pega isso, porque o HTML
        esta certo nos dois casos; so quem roda o script ve."""
        h = self.tela()
        self.assertIn(u"display:none", _regra(h, u"#barraAb"))
        self.assertIn(u"display=tem?'block'", h)
        self.assertNotIn(u"display=tem?''", h)

    def test_a_barra_nao_engole_a_faixa(self):
        h = self.tela()
        self.assertNotIn(u'id="faixaAb"', _dentro(h, u"barraAb"))


class TestODecorridoUsaORelogioDaVPS(Base):
    u"""O `desde` de cada ticket vem do servidor, e o navegador do operador pode estar fora de hora.

    Sem corrigir pela hora da VPS, o decorrido sai errado por exatamente essa diferenca, e um passo
    pode aparecer comecando no futuro."""

    def tela(self):
        import os as _os
        _os.makedirs(_os.path.join(self.pasta, u"Criativos", u"takes"))
        with io.open(_os.path.join(self.pasta, u"Criativos", u"takes", u"t.mp4"), "wb") as f:
            f.write(b"v")
        return TC.tela(self.t)

    def test_a_tela_guarda_a_diferenca_entre_os_relogios(self):
        self.assertIn(u"j.agora", self.tela())

    def test_o_decorrido_e_contado_com_a_diferenca(self):
        self.assertIn(u"AB.dt", self.tela())


class TestLotesEmOrdem(Base):
    def test_mostra_o_lote_mais_novo(self):
        self.escrever_copys(u"## Copy 1\n\nlote velho\n", n=1)
        self.escrever_copys(u"## Copy 1\n\nlote novo\n", n=2)
        h = TC.bloco_copys(self.t)
        self.assertIn(u"lote novo", h)
        self.assertIn(u"copys-02.md", h)


if __name__ == "__main__":
    unittest.main()
