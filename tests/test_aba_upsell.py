# -*- coding: utf-8 -*-
u"""A aba /upsell: a tela de edição da página do app e as ações que ela dispara.

A aba existe porque o editor da casa não serve: ele pergunta o checkout do plano básico e o do
completo, calcula a economia dos seis bônus e pulsa mockups com as classes do template da casa.
Numa página de app é uma oferta, um checkout, e nenhuma dessas classes existe.

Estes testes fixam o que a aba entrega: um checkout só, os textos por bloco, a paleta que alcança
o CSS por elemento, os blocos que se escondem sem perder conteúdo, e a conferência da copy.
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

try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock

from construcao import editar_pagina_app as EA
from motor import config
from painel import dados as D, servidor, tela_pagina_app

PAGINA = u"""<!doctype html><html><head><meta charset="utf-8"><title>App</title>
<link rel="stylesheet" href="vendor/estilo.css"><script>fbq('init', '111');</script></head><body>
<div data-element_type="container" data-id="b1" class="e-con">
 <h1>Pare de fazer na mão</h1><p>O valor é uma estimativa; isto não é parecer.</p>
 <a href="https://pay.hotmart.com/VELHO">Quero</a>
</div>
<div data-element_type="container" data-id="b2" class="e-con"><h2>Depoimentos</h2></div>
</body></html>
"""
CSS = u".x{background-color:#05E79C}\n"

TICKET = {u"id": u"app-x", u"fluxo": u"projetar-upsell", u"estado": u"concluido", u"passo": 12,
          u"origem": u"constr-x", u"oferta": u"CONSTRUCAO/x",
          u"entrada": {u"titulo": u"Oferta X"}}


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR, D.DADOS)
        config.OFERTAS_DIR = tempfile.mkdtemp()
        config.FILA_DIR = tempfile.mkdtemp()
        config.LOGS_DIR = tempfile.mkdtemp()
        D.DADOS = tempfile.mkdtemp()
        self.addCleanup(self._devolver)
        self.avisos = []
        p = mock.patch.object(servidor.telegram, "avisar", lambda txt, *a, **k: self.avisos.append(txt))
        p.start()
        self.addCleanup(p.stop)
        self.pasta = os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"x")
        os.makedirs(self.pasta)
        with io.open(os.path.join(config.FILA_DIR, u"app-x.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(TICKET, ensure_ascii=False, indent=1))
        self.template = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.template, True)
        os.makedirs(os.path.join(self.template, u"vendor"))
        with io.open(os.path.join(self.template, EA.ARQ), "w", encoding="utf-8") as f:
            f.write(PAGINA)
        with io.open(os.path.join(self.template, u"vendor", u"estilo.css"), "w", encoding="utf-8") as f:
            f.write(CSS)

    def _devolver(self):
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR, D.DADOS = self._orig

    def criar(self):
        EA.criar(self.pasta, self.template)

    def acao(self, ac, **campos):
        form = {u"id": [u"app-x"], u"acao": [ac]}
        for k, v in campos.items():
            form[k] = v if isinstance(v, list) else [v]
        return servidor.acao(form), form

    def html(self):
        with io.open(EA.caminho(self.pasta), encoding="utf-8") as f:
            return f.read()


class AAbaDesenha(Base):
    def test_sem_pagina_oferece_criar(self):
        h = tela_pagina_app.editar(D.ticket(u"app-x"))
        self.assertIn(u"app_criar", h)
        self.assertNotIn(u'name="checkout"', h)

    def test_ao_lado_da_previa_ficam_tres_coisas(self):
        u"""Só o que não existe na página: a oferta, a conferência e a lista de blocos."""
        self.criar()
        h = tela_pagina_app.editar(D.ticket(u"app-x"))
        for pedaco in (u"A oferta", u"Conferência da copy", u"Blocos"):
            self.assertIn(pedaco, h, pedaco)

    def test_as_listas_inuteis_sairam(self):
        u"""Das 93 cores da página, 56 apareciam uma vez só; a lista de imagens escolhia por nome
        de arquivo; e a de textos tinha 115 campos. Nenhuma das três decide nada: o que decide é
        clicar no elemento. Se alguma voltar, este teste cai."""
        self.criar()
        h = tela_pagina_app.editar(D.ticket(u"app-x"))
        self.assertNotIn(u"Imagens e vídeos", h)
        self.assertNotIn(u'name="t_t001"', h)
        self.assertNotIn(u'class="pal"', h)

    def test_o_que_substituiu_as_listas(self):
        self.criar()
        h = tela_pagina_app.editar(D.ticket(u"app-x"))
        self.assertIn(u'id="sel"', h)
        self.assertIn(u'id="busca"', h)
        self.assertIn(u"ltTrocarImagem", h)
        self.assertIn(u'name="acao" value="app_cores"', h)

    def test_nao_pergunta_nada_do_editor_da_casa(self):
        u"""Nem dois checkouts, nem economia de bônus, nem pulso de mockup."""
        self.criar()
        h = tela_pagina_app.editar(D.ticket(u"app-x"))
        for proibido in (u'name="checkout_basico"', u'name="checkout_completo"',
                         u'name="economia_completo"', u'name="pulso_ativo"'):
            self.assertNotIn(proibido, h, proibido)

    def test_a_previa_aponta_para_a_pagina_da_oferta(self):
        self.criar()
        h = tela_pagina_app.editar(D.ticket(u"app-x"))
        self.assertIn(u"/arq/CONSTRUCAO/x/Upsell/pagina/index.html", h.replace(os.sep, u"/"))


class AsAcoes(Base):
    def test_criar_busca_o_template_na_pasta_das_skills(self):
        u"""O caminho é montado pelo config.SKILLS_DIR: se ele mudar de lugar, este teste cai."""
        raiz = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, raiz, True)
        destino = os.path.join(raiz, u"paginas-de-vendas", u"templates", u"pagina-app-consultor")
        shutil.copytree(self.template, destino)
        with mock.patch.object(config, "SKILLS_DIR", raiz):
            erro, form = self.acao(u"app_criar")
        self.assertIsNone(erro)
        self.assertTrue(EA.existe(self.pasta))
        self.assertTrue(self.avisos)

    def test_criar_duas_vezes_nao_sobrescreve(self):
        self.criar()
        with io.open(EA.caminho(self.pasta), "a", encoding="utf-8") as f:
            f.write(u"<!-- editado -->")
        raiz = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, raiz, True)
        shutil.copytree(self.template, os.path.join(raiz, u"paginas-de-vendas", u"templates", u"pagina-app-consultor"))
        with mock.patch.object(config, "SKILLS_DIR", raiz):
            erro, _ = self.acao(u"app_criar")
        self.assertIn(u"já existe", erro)
        self.assertIn(u"<!-- editado -->", self.html())

    def test_um_checkout_so(self):
        self.criar()
        erro, form = self.acao(u"app_oferta", checkout=u"https://pay.hotmart.com/NOVO")
        self.assertIsNone(erro)
        self.assertIn(u"NOVO", self.html())
        self.assertNotIn(u"VELHO", self.html())

    def test_texto_troca_pelo_par_original_e_novo(self):
        self.criar()
        d = EA.ler(self.pasta)
        alvo = [t for t in d[u"textos"] if t[u"texto"].startswith(u"Pare de")][0]
        form = {u"id": [u"app-x"], u"acao": [u"app_textos"],
                u"o_" + alvo[u"id"]: [alvo[u"texto"]], u"t_" + alvo[u"id"]: [u"Pare de anotar no papel"]}
        self.assertIsNone(servidor.acao(form))
        self.assertIn(u"Pare de anotar no papel", self.html())

    def test_cor_invalida_volta_como_erro(self):
        self.criar()
        erro, _ = self.acao(u"app_cores", c_05E79C=u"verde")
        self.assertIn(u"inválida", erro)

    def test_cor_valida_alcanca_o_css(self):
        self.criar()
        self.acao(u"app_cores", c_05E79C=u"#123456")
        with io.open(os.path.join(EA.pasta_pagina(self.pasta), u"vendor", u"estilo.css"), encoding="utf-8") as f:
            self.assertIn(u"#123456", f.read())

    def test_bloco_desmarcado_some_sem_perder_conteudo(self):
        self.criar()
        self.acao(u"app_blocos", bloco=[u"b1"])          # só b1 fica ligado
        self.assertIn(u'data-lt-off="1"', self.html())
        self.assertIn(u"Depoimentos", self.html())
        d = EA.ler(self.pasta)
        self.assertTrue([b for b in d[u"blocos"] if b[u"id"] == u"b2"][0][u"desligado"])

    def test_restaurar_sem_backup_avisa(self):
        self.criar()
        erro, _ = self.acao(u"app_restaurar")
        self.assertIn(u"original", erro)

    def test_acao_em_oferta_sem_pagina_avisa(self):
        erro, _ = self.acao(u"app_oferta", checkout=u"https://x")
        self.assertIn(u"ainda não tem", erro)


class ConformadorNoSalvar(Base):
    u"""Cada salvamento passa a pagina pelo conformador, e o que ele achou chega na aba."""

    def test_salvar_a_oferta_conforma_a_pagina(self):
        self.criar()
        erro, form = self.acao(u"app_oferta", checkout=u"https://pay.hotmart.com/NOVO")
        self.assertIsNone(erro)
        from construcao import idiomas as I
        self.assertIn(I.dados(u"pt")[u"cta_app"], self.html())

    def test_o_que_o_conformador_achou_chega_no_aviso_da_aba(self):
        self.criar()
        erro, form = self.acao(u"app_oferta", checkout=u"https://pay.hotmart.com/NOVO")
        juntos = u" ".join(form.get(u"_aviso") or [])
        self.assertIn(u"reposto", juntos)   # o aviso do conserto, nao o da desistencia

    def test_conformador_nao_derruba_a_acao_quando_aponta_erro(self):
        self.criar()
        with io.open(EA.caminho(self.pasta), "a", encoding="utf-8") as f:
            f.write(u"<p>Garantia de 7 dias.</p>")
        erro, form = self.acao(u"app_oferta", checkout=u"https://pay.hotmart.com/NOVO")
        self.assertIsNone(erro)
        self.assertIn(u"7", u" ".join(form.get(u"_aviso") or []))


class ConsertosDaRevisao(Base):
    def test_trocar_o_texto_de_um_cta_avisa_que_a_norma_repoe(self):
        u"""Achado 3: o envelope do conformador desfazia a troca de texto de um botao de checkout
        sem dizer que desfez. O texto continua fixo pela norma, mas agora a aba diz isso."""
        self.criar()
        d = EA.ler(self.pasta)
        alvo = [t for t in d[u"textos"] if t[u"texto"] == u"Quero"][0]
        form = {u"id": [u"app-x"], u"acao": [u"app_textos"],
                u"o_" + alvo[u"id"]: [alvo[u"texto"]], u"t_" + alvo[u"id"]: [u"COMPRAR AGORA"]}
        self.assertIsNone(servidor.acao(form))
        juntos = u" ".join(form.get(u"_aviso") or [])
        self.assertIn(u"norma", juntos)
        self.assertNotIn(u"COMPRAR AGORA", self.html())

    def test_texto_que_nao_e_de_cta_continua_trocando(self):
        self.criar()
        d = EA.ler(self.pasta)
        alvo = [t for t in d[u"textos"] if t[u"texto"].startswith(u"Pare de")][0]
        form = {u"id": [u"app-x"], u"acao": [u"app_textos"],
                u"o_" + alvo[u"id"]: [alvo[u"texto"]], u"t_" + alvo[u"id"]: [u"Pare de anotar"]}
        self.assertIsNone(servidor.acao(form))
        self.assertIn(u"Pare de anotar", self.html())


class EditarNaPagina(Base):
    u"""Clicar no texto da prévia e digitar por cima, em vez de caçar o campo numa lista de 115.

    Uma frase partida por `<b>` vira dois ou três campos que, soltos, não dizem nada. Na página ela
    é uma frase só, no lugar dela. O que o botão manda para o servidor é o MESMO par (original,
    novo) da lista, pela mesma ação: a edição na página é outra porta, não outro caminho.
    """

    def setUp(self):
        super().setUp()
        self.criar()
        self.h = tela_pagina_app.editar(D.ticket(u"app-x"))

    def test_a_edicao_ja_vem_ligada(self):
        u"""Não há botão de ligar: a prévia nasce editável, que é o ponto da tela."""
        self.assertIn(u"ltPreparar", self.h)
        self.assertIn(u"Salvar os textos", self.h)
        self.assertNotIn(u"ltLigar", self.h)

    def test_o_salvar_da_previa_usa_a_mesma_acao_da_lista(self):
        self.assertIn(u'name="acao" value="app_textos"', self.h)
        self.assertIn(u"ltSalvar()", self.h)

    def test_o_js_marca_o_texto_sem_tocar_no_arquivo(self):
        u"""O span é criado no documento da prévia; o arquivo só muda quando se salva."""
        self.assertIn(u"data-lt", self.h)
        with io.open(EA.caminho(self.pasta), encoding="utf-8") as f:
            self.assertNotIn(u"data-lt=", f.read())

    def test_a_busca_e_o_que_substitui_a_lista(self):
        u"""Com 115 trechos, o problema nunca foi editar: era achar. A busca salta e realça."""
        self.assertIn(u"ltAchar", self.h)
        self.assertIn(u"ltBuscar", self.h)

    def test_o_link_nao_navega_enquanto_se_edita(self):
        self.assertIn(u"preventDefault", self.h)


if __name__ == "__main__":
    unittest.main()
