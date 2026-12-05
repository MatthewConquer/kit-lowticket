# -*- coding: utf-8 -*-
u"""A tela de uma construção: cabeçalho, faixa de números e as ações em grupos.

Por que existe: a tela tinha doze botões do mesmo peso em três fileiras, o título quebrava em duas linhas
antes de qualquer informação, os números do que foi produzido ficavam soltos no canto, e o bloco "Levar para
outro idioma" dividia uma linha flex com os três botões de idioma. Nessa divisão o texto colapsava para uns
30 px e saía UMA PALAVRA POR LINHA (07/11/2026, visto em 1440 de largura).

O desenho aprovado: uma ação principal que muda com o estado, seis grupos de rótulo fixo à esquerda e botões
à direita, a faixa de cinco números do Início, e o caminho da pasta fora da linha de estado.
"""
import io, json, os, re, tempfile, unittest
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock
from motor import config as _cfg
from painel import dados as D, telas, ui

TITULO = u"Atlas de Poda de Fruteiras - Kit Completo"
HEADLINE = u"50 Fichas de Poda para Fruteiras de Pomar de Quintal"
# <div class="gp2 ..."><div class="lbl"><b>ROTULO</b><span>SUB</span></div><div class="bts">BOTOES</div></div>
RX_GRUPO = re.compile(u'<div class="gp2[^"]*"><div class="lbl"><b>(.*?)</b><span>(.*?)</span></div>'
                      u'<div class="bts">(.*?)</div></div>', re.S)


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = tempfile.mkdtemp(), tempfile.mkdtemp()
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR

    def tearDown(self):
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = self._orig

    def oferta(self, estado="concluido", pagina=True, idioma=True):
        oferta = "CONSTRUCAO/x"
        t = {"id": "constr-x", "oferta": oferta, "fluxo": "construir-oferta", "estado": estado, "passo": 22,
             "entrada": {"titulo": TITULO, "status": "escalando", "idioma": "pt",
                         "modelagem": {"n": 1, "rank": u"A1", "nome": u"POMAR DE QUINTAL", "headline": HEADLINE},
                         "estilos": {"entregavel": u"exemplo/ficha-de-poda", "mockup_principal": u"concorrente",
                                     "mockup_bonus": u"concorrente", "mockup_completo": u"concorrente"}}}
        with io.open(os.path.join(_cfg.FILA_DIR, "constr-x.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        lat = os.path.join(_cfg.FILA_DIR, "constr-x-latam.json")
        if os.path.exists(lat): os.remove(lat)     # a mesma pasta serve varias chamadas no mesmo teste
        if idioma:
            # o nome que o fluxo construir-idioma da: <id da oferta>-<sufixo do idioma>
            v = dict(t, id="constr-x-latam", oferta=oferta + "-latam", estado="concluido", passo=24)
            v["entrada"] = dict(t["entrada"], idioma="es")
            with io.open(os.path.join(_cfg.FILA_DIR, "constr-x-latam.json"), "w", encoding="utf-8") as f:
                f.write(json.dumps(v, ensure_ascii=False))
        p = os.path.join(_cfg.OFERTAS_DIR, *oferta.split("/"))
        os.makedirs(os.path.join(p, "docs"), exist_ok=True)
        with io.open(os.path.join(p, "docs", "01-concepcao.md"), "w", encoding="utf-8") as f: f.write(u"# oi\n")
        if pagina:
            os.makedirs(os.path.join(p, "pagina"), exist_ok=True)
            with io.open(os.path.join(p, "pagina", "index.html"), "w", encoding="utf-8") as f: f.write(u"<html></html>")
        return t, p

    def html(self, **kv):
        self.oferta(**kv)
        with mock.patch.object(D, "contadores", return_value={}):
            return telas.construcao("constr-x")

    def grupos(self, h=None):
        h = self.html() if h is None else h
        return dict((m.group(1), m.group(3)) for m in RX_GRUPO.finditer(h))

    def subs(self, h=None):
        h = self.html() if h is None else h
        return dict((m.group(1), m.group(2)) for m in RX_GRUPO.finditer(h))


class TestOTextoEspremido(Base):
    u"""O defeito que começou tudo: o texto do grupo de idiomas não divide mais linha com os botões."""

    def test_o_texto_dos_idiomas_fica_na_coluna_do_rotulo(self):
        self.assertIn(u"30 primeiras", self.subs()[u"Levar para"])

    def test_a_coluna_do_rotulo_tem_largura_propria(self):
        u"""150 px fixos: é isso que impede o colapso, e não o texto ser curto."""
        self.assertRegex(ui.CSS, u"\\.gp2\\{[^}]*grid-template-columns:150px minmax\\(0,1fr\\)")

    def test_nenhum_cartao_usa_mais_o_cabecalho_que_colapsa(self):
        u"""<div class="row"><div class="grow"> com os botões num irmão flex era o molde do defeito."""
        self.assertNotIn(u'<div class="row"><div class="grow">', self.html())

    def test_o_cabecalho_de_cartao_virou_grade_de_duas_colunas(self):
        self.assertRegex(ui.CSS, u"\\.cabcard\\{[^}]*grid-template-columns:minmax\\(0,1fr\\) auto")


class TestCabecalho(Base):
    def test_o_titulo_cabe_em_uma_linha_e_guarda_o_nome_inteiro(self):
        self.assertIn(u'<h1 class="uma-linha" title="%s">' % TITULO, self.html())

    def test_a_linha_de_estado_nao_tem_headline_nem_caminho(self):
        est = re.search(u'<div class="estado">(.*?)</div><div class="barra"', self.html(), re.S).group(1)
        self.assertIn(u"concluída", est)
        self.assertRegex(est, u"\\d+ de \\d+ passos")
        self.assertNotIn(u"50 Fichas", est)
        self.assertNotIn(u"CONSTRUCAO/", est)

    def test_a_headline_e_o_caminho_descem_para_a_ficha(self):
        f = re.search(u'<p class="ficha">(.*?)</p>', self.html(), re.S).group(1)
        self.assertIn(u"50 Fichas", f)
        self.assertIn(u"CONSTRUCAO/x", f)

    def test_o_olho_diz_de_qual_persona_e(self):
        self.assertIn(u"A1", re.search(u'<div class="olho"><i></i><span>(.*?)</span>', self.html()).group(1))


class TestFaixaDeNumeros(Base):
    def test_cinco_numeros_e_o_quinto_e_idiomas(self):
        rots = re.findall(u'<span class="rot">([^<]+)</span>', self.html())
        self.assertEqual(rots, [u"mockups", u"páginas", u"depoimentos", u"bônus", u"idiomas"])

    def test_conta_os_idiomas_que_a_oferta_ja_tem(self):
        u"""O idioma da própria oferta conta: sem tradução nenhuma ela já existe em um."""
        self.assertIn(u'<span class="num">2</span><span class="rot">idiomas</span>', self.html())
        self.assertIn(u'<span class="num">1</span><span class="rot">idiomas</span>', self.html(idioma=False))

    def test_o_mockup_vem_antes_da_faixa(self):
        u"""O mockup fica na coluna da esquerda e os numeros na direita, encostados embaixo."""
        m = re.search(u'<div class="meio">(.*?)<div class="faixa">', self.html(), re.S)
        self.assertTrue(m, u"a faixa tem de vir depois do mockup")
        self.assertRegex(m.group(1), u'class="(capa2|empty)"')

    def test_a_coluna_do_mockup_e_a_primeira(self):
        self.assertRegex(ui.CSS, u"\\.meio\\{[^}]*grid-template-columns:268px minmax\\(0,1fr\\)")
        self.assertRegex(ui.CSS, u"\\.meio \\.faixa\\{[^}]*align-self:end")

    def test_zero_sai_apagado_como_no_inicio(self):
        self.assertIn(u'<span class="num apagado">0</span><span class="rot">bônus</span>', self.html())


class TestAcoesEmGrupos(Base):
    def test_os_oito_grupos_na_ordem(self):
        u"""O "Upsell em app" entrou em 09/11/2026, depois de Produzir: é a fase que vem quando a
        oferta já vende, e fica longe do grupo que apaga a construção.

        O "Arquivar" entrou em 18/11/2026, logo antes de "Encerrar": ele também destrói arquivo,
        mas destrói só o intermediário, e o produto fica. O par vizinho é de propósito, para quem
        quer liberar disco achar primeiro o que não perde nada."""
        self.assertEqual(list(self.grupos()),
                         [u"Página", u"Produzir", u"Upsell em app", u"Levar para", u"Estilos",
                          u"Arquivos", u"Arquivar", u"Encerrar"])

    def test_uma_acao_principal_so(self):
        self.assertEqual(self.html().count(u'class="btn p big"'), 1)

    def test_a_acao_principal_muda_com_o_estado(self):
        for estado, rotulo in ((u"concluido", u"Abrir a página"), (u"falhou", u"Tentar de novo"),
                               (u"em_andamento", u"Pausar"), (u"aguardando_estilo", u"Escolher os estilos")):
            with self.subTest(estado=estado):
                h = self.html(estado=estado)
                self.assertIn(rotulo, re.search(u'class="btn p big"[^>]*>(.*?)</(?:a|button)>', h, re.S).group(1))

    def test_apagar_fica_sozinho_no_ultimo_grupo(self):
        g = self.grupos()
        self.assertIn(u"Apagar", g[u"Encerrar"])
        for nome, bts in g.items():
            if nome != u"Encerrar":
                self.assertNotIn(u"Apagar", bts, nome)

    def test_o_grupo_de_encerrar_sai_marcado(self):
        self.assertIn(u'<div class="gp2 fim">', self.html())

    def test_os_idiomas_ja_feitos_viram_link_no_grupo(self):
        u"""Versão pronta vira link. Antes a tela oferecia "levar para o LATAM" numa oferta que já tinha a
        LATAM, porque versoes() só conhecia o batismo do levar-idioma (07/11/2026)."""
        g = self.grupos()[u"Levar para"]
        self.assertIn(u"/construcao/constr-x-latam", g)
        self.assertNotIn(u"Levar para o LATAM", g)

    def test_o_estado_da_versao_sai_em_palavra_de_gente(self):
        u"""O arquivo guarda "concluido"; a tela mostrava isso cru, sem acento."""
        self.assertIn(u"LATAM: pronta", self.grupos()[u"Levar para"])

    def test_sem_versao_nenhuma_oferece_os_tres_idiomas(self):
        g = self.grupos(self.html(idioma=False))[u"Levar para"]
        for x in (u"LATAM", u"franc", u"ingl"):
            self.assertIn(x, g)

    def test_sem_pagina_pronta_nao_oferece_os_grupos_que_dependem_dela(self):
        g = self.grupos(self.html(pagina=False))
        self.assertNotIn(u"Carrossel", g.get(u"Página", u""))


class TestTodosOsEstados(Base):
    def test_a_tela_responde_em_todo_estado(self):
        for estado in ("pendente", "em_andamento", "concluido", "falhou", "pausado", "cancelado", "aguardando_estilo"):
            with self.subTest(estado=estado):
                self.assertIn(u"</html>", self.html(estado=estado))


if __name__ == "__main__":
    unittest.main()
