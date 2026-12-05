# -*- coding: utf-8 -*-
u"""O botão "Projetar upsell em app" e o formulário de quatro campos, na tela da construção.

É aqui que o dono seleciona a dedo a oferta que vai ter upsell, que foi a decisão dele em
09/11/2026. O botão fica no grupo Produzir, ao lado de "Entregável completo" e "Material dos
bônus", e só aparece depois que a página está pronta, como os outros dois.

Formulário e não passo `humano`: o `telegram.avisar` corta a mensagem em 4000 caracteres, o painel
mostra 140 caracteres da pergunta do passo `humano` e não tem campo de resposta, e a resposta
precisaria caber numa mensagem `id: texto`. Quatro campos, um deles com sugestões clicáveis, não
passam por aí.
"""
import io
import json
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock

from motor import config
from painel import dados as D, servidor, telas


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR, D.DADOS)
        config.OFERTAS_DIR = tempfile.mkdtemp()
        config.FILA_DIR = tempfile.mkdtemp()
        config.LOGS_DIR = tempfile.mkdtemp()
        D.DADOS = tempfile.mkdtemp()
        self.addCleanup(self._devolver)
        self.pasta = os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"x")
        os.makedirs(os.path.join(self.pasta, u"pagina"))
        self.gravar(u"ENTREGA.md", u"# entrega\n")
        self.gravar(u"pagina/index.html", u"<html></html>")
        self.avisos = []
        for alvo in (servidor.telegram,):
            p = mock.patch.object(alvo, "avisar", lambda txt, *a, **k: self.avisos.append(txt))
            p.start()
            self.addCleanup(p.stop)
        self.t = self.construcao()

    def _devolver(self):
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR, D.DADOS = self._orig

    def caminho(self, tid):
        return os.path.join(config.FILA_DIR, tid + u".json")

    def gravar(self, rel, texto):
        p = os.path.join(self.pasta, rel)
        if not os.path.isdir(os.path.dirname(p)):
            os.makedirs(os.path.dirname(p))
        with io.open(p, "w", encoding="utf-8") as f:
            f.write(texto)

    def salvar(self, t):
        with io.open(self.caminho(t[u"id"]), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        return t

    def construcao(self, id_=u"constr-x", pronta=True, oferta=u"CONSTRUCAO/x"):
        u"""construcao_pronta olha o estado E o ENTREGA.md da pasta: a oferta "não pronta" precisa
        de pasta própria, senão o ENTREGA.md da outra a declara pronta assim mesmo."""
        if not pronta:
            oferta = u"CONSTRUCAO/y"
            os.makedirs(os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"y"), exist_ok=True)
        return self.salvar({u"id": id_, u"oferta": oferta, u"fluxo": u"construir-oferta",
                            u"estado": u"concluido" if pronta else u"em_andamento", u"passo": 22,
                            u"entrada": {u"titulo": u"Guias de Acesso", u"idioma": u"pt"}})

    def ticket_bump(self, nomes):
        return self.salvar({u"id": u"bump-x", u"oferta": u"CONSTRUCAO/x", u"fluxo": u"produzir-bumps",
                            u"estado": u"concluido", u"passo": 7,
                            u"entrada": {u"bumps_escolhidos": [{u"n": i, u"nome": n, u"origem": u"nosso"}
                                                               for i, n in enumerate(nomes, 1)]}})

    def ticket_app(self, estado=u"em_andamento", passo=4):
        return self.salvar({u"id": u"app-x", u"oferta": u"CONSTRUCAO/x", u"fluxo": u"projetar-upsell",
                            u"estado": estado, u"passo": passo, u"origem": u"constr-x",
                            u"entrada": {u"titulo": u"Guias de Acesso"}})

    def form(self, **kw):
        base = {u"id": [u"constr-x"], u"acao": [u"projetar_upsell"],
                u"app_faz": [u"informa o órgão, clica e recebe o laudo"], u"mercados": [u"BR"],
                u"regras_fixas": [u""], u"forma_venda": [u"pagamento único"]}
        for k, v in kw.items():
            base[k] = v if isinstance(v, list) else [v]
        return base


class TestAAcao(Base):
    def test_a_acao_cria_o_ticket(self):
        erro = servidor.acao(self.form())
        self.assertIsNone(erro)
        self.assertIsNotNone(D.ticket(u"app-x"))

    def test_o_aviso_diz_o_id_do_ticket(self):
        f = self.form()
        servidor.acao(f)
        self.assertIn(u"app-x", f[u"_aviso"][0])

    def test_o_erro_volta_para_a_tela_em_vez_de_derrubar(self):
        erro = servidor.acao(self.form(app_faz=u""))
        self.assertIn(u"o que o app faz", erro)
        self.assertIsNone(D.ticket(u"app-x"))

    def test_avisa_no_telegram_como_as_outras_fases(self):
        servidor.acao(self.form())
        self.assertTrue(any(u"app-x" in a for a in self.avisos), self.avisos)


class TestATela(Base):
    u"""telas.construcao recebe o ID do ticket, não o ticket. Conferido em painel/telas.py:767."""

    def test_o_botao_aparece_quando_a_pagina_esta_pronta(self):
        self.assertIn(u'value="projetar_upsell"', telas.construcao(u"constr-x"))

    def test_o_botao_nao_aparece_antes_da_pagina(self):
        self.construcao(id_=u"constr-y", pronta=False)
        self.assertNotIn(u'value="projetar_upsell"', telas.construcao(u"constr-y"))

    def test_o_formulario_tem_os_quatro_campos(self):
        h = telas.construcao(u"constr-x")
        for campo in (u'name="app_faz"', u'name="mercados"', u'name="regras_fixas"', u'name="forma_venda"'):
            self.assertIn(campo, h)

    def test_os_bumps_da_oferta_aparecem_como_sugestao(self):
        self.ticket_bump([u"Mapa dos Cortes com Osso"])
        self.assertIn(u"Mapa dos Cortes com Osso", telas.construcao(u"constr-x"))

    def test_oferta_sem_bump_nenhum_abre_o_formulario_assim_mesmo(self):
        u"""Das 111 pastas, só 32 têm Bumps/ e só 23 têm ticket bump-."""
        self.assertIn(u'name="app_faz"', telas.construcao(u"constr-x"))

    def test_com_o_ticket_rodando_o_formulario_da_lugar_ao_estado(self):
        self.ticket_app(estado=u"em_andamento", passo=4)
        h = telas.construcao(u"constr-x")
        self.assertNotIn(u'name="app_faz"', h)
        self.assertIn(u"app-x", h)

    def test_pronto_mostra_o_link_da_concepcao(self):
        u"""O nome é o que o fluxo escreve de verdade: Upsell/CONCEPCAO.md, sem o nome do produto.
        A revisão de 09/11/2026 achou o link procurando "CONCEPCAO-", que o fluxo nunca produz."""
        self.ticket_app(estado=u"concluido", passo=12)
        self.gravar(u"Upsell/CONCEPCAO.md", u"# CONCEPÇÃO\n")
        self.assertIn(u"CONCEPCAO.md", telas.construcao(u"constr-x"))

    def test_o_nome_antigo_com_o_produto_tambem_vale(self):
        u"""Se alguém renomear à mão para CONCEPCAO-SonoVidro.md, o link continua aparecendo."""
        self.ticket_app(estado=u"concluido", passo=12)
        self.gravar(u"Upsell/CONCEPCAO-SonoVidro.md", u"# CONCEPÇÃO\n")
        self.assertIn(u"CONCEPCAO-SonoVidro.md", telas.construcao(u"constr-x"))

    def test_o_mercado_da_oferta_ja_vem_marcado(self):
        u"""A oferta em francês tinha BR marcado fixo, e o passo das normas pesquisaria o CFMV por
        três horas para um produto que vai ser vendido na França."""
        self.salvar({u"id": u"trad-fr-x", u"oferta": u"CONSTRUCAO/x", u"fluxo": u"construir-oferta",
                     u"estado": u"concluido", u"passo": 22,
                     u"entrada": {u"titulo": u"Guias de Acesso", u"idioma": u"fr"}})
        h = telas.construcao(u"trad-fr-x")
        self.assertIn(u'value="FR" checked', h)
        self.assertNotIn(u'value="BR" checked', h)

    def test_a_oferta_em_portugues_continua_com_br_marcado(self):
        h = telas.construcao(u"constr-x")
        self.assertIn(u'value="BR" checked', h)
        self.assertNotIn(u'value="FR" checked', h)

    def test_bumps_md_fora_de_utf8_nao_derruba_a_tela(self):
        u"""O erro subia pelo bumps_sugeridos e devolvia 500 na tela inteira da oferta, não só no
        bloco do upsell. O padrão da casa para ler arquivo de oferta engole byte inválido."""
        import os as _os
        _os.makedirs(_os.path.join(self.pasta, u"docs"), exist_ok=True)
        with open(_os.path.join(self.pasta, u"docs", u"05-bumps.md"), "wb") as f:
            f.write(b"## Bumps nossos\n\n### ORDER BUMP 1: \"caf\xe9 com leite\"\n")
        self.assertIn(u'name="app_faz"', telas.construcao(u"constr-x"))

    def test_a_tela_do_ticket_esperando_voce_nao_manda_abrir_a_pagina(self):
        u"""Nenhum fluxo de produção usava o passo humano até esta fase. O chip mostrava a string
        crua "aguardando_humano" e a ação principal caía em "Abrir a página", sem uma palavra sobre
        a pergunta que espera resposta."""
        self.ticket_app(estado=u"aguardando_humano", passo=2)
        h = telas.construcao(u"app-x")
        self.assertNotIn(u"aguardando_humano", h)
        self.assertIn(u"esperando você", h)
        self.assertNotIn(u"Abrir a página", h)


if __name__ == "__main__":
    unittest.main()
