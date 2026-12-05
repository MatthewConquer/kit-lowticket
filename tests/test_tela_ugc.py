# -*- coding: utf-8 -*-
u"""A escolha do UGC: da seção na aba até o ticket na fila.

Mostrar os UGC não basta. Enquanto a escolha não chegar ao meta.json e ao fluxo certo, o passo de lip
sync morre em "o meta.json não diz qual UGC usar" e o único caminho de uso é editar JSON na mão.
"""
import io
import json
import os
import re
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from painel import tela_criativos as T
from construcao import criativos as C

# copy de tamanho real: o criar() recusa texto curto antes de chegar na regra dos takes, e com uma
# frase solta estes testes passariam pelo motivo errado
COPY = (u"Se você cuida de fruteiras e ainda abre o manual no meio do pomar, isto é para você. "
        u"São cem fichas de dose pronta, uma por fármaco, com o peso do animal já calculado e o "
        u"tempo de carência em destaque. Você abre, lê e aplica, sem conta de cabeça e sem erro "
        u"de vírgula. Baixe agora e leve no bolso, em qualquer propriedade que você visitar.")


class TestBlocoUgc(unittest.TestCase):
    def setUp(self):
        self.original = T.B.listar
        T.B.listar = lambda **k: [
            {u"arquivo": u"saude-f-30-02.mp4", u"cena": u"saude", u"sexo": u"f", u"faixa": u"30",
             u"largura": 1080, u"altura": 1920, u"duracao": 60.0, u"caminho": u"/x/a.mp4"},
            {u"arquivo": u"rua-m-40-04-fiverr.mp4", u"cena": u"rua", u"sexo": u"m", u"faixa": u"40",
             u"largura": 404, u"altura": 720, u"duracao": 31.2, u"caminho": u"/x/b.mp4"}]

    def tearDown(self):
        T.B.listar = self.original

    def test_mostra_a_duracao_de_cada_um(self):
        u"""Sem a duração à vista o operador escolhe um UGC curto e só descobre quando o ticket falha."""
        html = T._bloco_ugc({})
        self.assertIn(u"60 s", html)
        self.assertIn(u"31 s", html)

    def test_marca_o_de_resolucao_baixa(self):
        u"""14 dos 50 são 404x720, pequenos demais para anúncio. A marca é o que avisa antes."""
        html = T._bloco_ugc({})
        self.assertIn(u"404x720", html)
        self.assertIn(u'class="ugc baixa"', html)

    def test_so_marca_quem_e_pequeno(self):
        html = T._bloco_ugc({})
        self.assertEqual(html.count(u'class="ugc baixa"'), 1)

    def test_cada_ugc_vira_uma_opcao_com_o_nome_do_arquivo(self):
        html = T._bloco_ugc({})
        self.assertIn(u"saude-f-30-02.mp4", html)
        self.assertIn(u"rua-m-40-04-fiverr.mp4", html)

    def test_a_escolha_entra_no_formulario_de_novo_criativo(self):
        u"""O rádio fica FORA do <form id="fNovo">, então sem o atributo form= o navegador não o
        submete e a escolha do operador nunca sai da tela."""
        html = T._bloco_ugc({})
        self.assertIn(u'form="fNovo"', html)
        self.assertEqual(html.count(u'name="ugc"'), html.count(u'form="fNovo"'))

    def test_da_para_desmarcar_e_voltar_ao_criativo_de_takes(self):
        u"""Sem uma opção 'nenhum', marcar um UGC por engano é irreversível sem recarregar a página."""
        html = T._bloco_ugc({})
        self.assertIn(u'value=""', html)

    def test_a_duracao_vai_no_dado_para_o_filtro_da_narracao(self):
        u"""A regra 1 do spec manda esconder o que não cabe na narração escolhida. Quem sabe o tamanho
        da narração é a caixa de copy, no navegador, então a duração tem de viajar no HTML."""
        html = T._bloco_ugc({})
        self.assertIn(u'data-seg="60"', html)
        self.assertIn(u'data-seg="31"', html)

    def test_traz_os_filtros_do_vocabulario(self):
        html = T._bloco_ugc({})
        for cena in (u"rua", u"carro", u"colo", u"saude", u"casa", u"trab"):
            self.assertIn(u'data-cena="%s"' % cena, html)

    def test_banco_vazio_nao_quebra_a_tela(self):
        T.B.listar = lambda **k: []
        html = T._bloco_ugc({})
        self.assertIn(u"nenhum UGC", html)


class TestEstiloEComportamento(unittest.TestCase):
    u"""Marcação sem CSS e sem JS é decoração: os filtros não filtram e a marca de baixa é invisível."""
    def test_o_css_da_aba_conhece_as_classes_novas(self):
        for classe in (u".ugc", u".ugc-lista", u".ugc-filtros"):
            self.assertIn(classe, T.CSS)

    def test_existe_a_funcao_que_filtra(self):
        self.assertIn(u"filtrarUgc", T.CSS)


class TestCriarComUgc(unittest.TestCase):
    u"""O criativo de UGC usa outro fluxo e não depende de takes: a boca vem do banco, não da câmera."""
    def setUp(self):
        self.ofertas = tempfile.mkdtemp()
        self.fila = tempfile.mkdtemp()
        self.c_ofertas, self.c_fila = C.config.OFERTAS_DIR, C.config.FILA_DIR
        C.config.OFERTAS_DIR, C.config.FILA_DIR = self.ofertas, self.fila
        self.od = os.path.join(self.ofertas, u"CONSTRUCAO", u"05-teste")
        os.makedirs(self.od)
        self.ticket = {u"id": u"constr-05-teste", u"oferta": u"CONSTRUCAO/05-teste", u"entrada": {}}

    def tearDown(self):
        C.config.OFERTAS_DIR, C.config.FILA_DIR = self.c_ofertas, self.c_fila

    def _ticket_criado(self, tid):
        with io.open(os.path.join(self.fila, tid + u".json"), encoding="utf-8") as f:
            return json.load(f)

    def _meta(self, tid):
        rel = self._ticket_criado(tid)[u"entrada"][u"criativo"]
        with io.open(os.path.join(self.od, rel, u"meta.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_sem_takes_e_sem_ugc_continua_recusando(self):
        tid, erro = C.criar(self.od, self.ticket, u"t", COPY, voz=u"v1")
        self.assertIsNone(tid)
        self.assertIn(u"take", erro)

    def test_com_ugc_nao_precisa_de_takes(self):
        u"""Um talking head não tem take nenhum: exigir takes impediria o criativo de UGC de nascer."""
        tid, erro = C.criar(self.od, self.ticket, u"t", COPY, voz=u"v1",
                            ugc=u"saude-f-30-02.mp4")
        self.assertIsNone(erro)
        self.assertTrue(tid)

    def test_o_ugc_escolhido_vai_para_o_meta(self):
        tid, _ = C.criar(self.od, self.ticket, u"t", COPY, voz=u"v1",
                         ugc=u"saude-f-30-02.mp4")
        self.assertEqual(self._meta(tid)[u"ugc"], u"saude-f-30-02.mp4")

    def test_o_ticket_vai_para_o_fluxo_de_ugc(self):
        tid, _ = C.criar(self.od, self.ticket, u"t", COPY, voz=u"v1",
                         ugc=u"saude-f-30-02.mp4")
        self.assertEqual(self._ticket_criado(tid)[u"fluxo"], u"produzir-ugc")


class TestServidorPassaOUgc(unittest.TestCase):
    def test_a_acao_de_novo_criativo_le_o_campo_ugc(self):
        u"""Sem isto o formulário manda o campo e o servidor joga fora, calado."""
        import io as _io
        from painel import servidor
        with _io.open(servidor.__file__, encoding="utf-8") as f:
            txt = f.read()
        self.assertIn(u'f1("ugc")', txt)


class TestPostDeNovoCriativo(unittest.TestCase):
    u"""O POST de verdade, como o navegador manda: do formulário ao ticket na fila.

    O teste acima lê o código-fonte, e isso aceita qualquer coisa que tenha a letra certa. Este
    chama a ação com os mesmos nomes de campo do formulário, que é o que foi clicado em 17/11/2026
    (POST urlencoded em /acao, painel próprio na 8391): é ele que pega o dia em que o `ugc` sair da
    chamada de C.criar e o ticket voltar calado para o fluxo de takes.
    """
    TID = u"constr-99-post"

    def setUp(self):
        from painel import servidor as S
        self.S = S
        self.ofertas = tempfile.mkdtemp()
        self.fila = tempfile.mkdtemp()
        self.c_ofertas, self.c_fila = C.config.OFERTAS_DIR, C.config.FILA_DIR
        C.config.OFERTAS_DIR, C.config.FILA_DIR = self.ofertas, self.fila
        self.od = os.path.join(self.ofertas, u"CONSTRUCAO", u"99-post")
        os.makedirs(self.od)
        with io.open(os.path.join(self.fila, self.TID + u".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"id": self.TID, u"oferta": u"CONSTRUCAO/99-post",
                                u"fluxo": u"construir-oferta", u"estado": u"em_andamento",
                                u"entrada": {u"titulo": u"Oferta de prova do UGC"}}))
        self.avisar = S.telegram.avisar
        S.telegram.avisar = lambda *a, **k: None   # a suíte não fala com o Telegram

    def tearDown(self):
        self.S.telegram.avisar = self.avisar
        C.config.OFERTAS_DIR, C.config.FILA_DIR = self.c_ofertas, self.c_fila

    def _com_um_take(self):
        d = os.path.join(self.od, u"Criativos", u"takes")
        os.makedirs(d)
        with io.open(os.path.join(d, u"take-01.mp4"), "wb") as f:
            f.write(b"\x00" * 16)

    def _postar(self, **extra):
        form = {u"id": [self.TID], u"acao": [u"novo_criativo"], u"copy_1": [COPY],
                u"voz": [u""], u"velocidade": [u"1"], u"legenda": [u"padrao"], u"modo": [u"1"],
                u"hook_take": [u""], u"modo_copy": [u"manual"], u"ugc": [u""]}
        form.update(dict((k, [v]) for k, v in extra.items()))
        erro = self.S.acao(form)
        self.assertIsNone(erro, erro)
        return form

    def _ticket_unico(self):
        nomes = [f for f in os.listdir(self.fila) if f.startswith(u"criat-")]
        self.assertEqual(len(nomes), 1, nomes)
        with io.open(os.path.join(self.fila, nomes[0]), encoding="utf-8") as f:
            return json.load(f)

    def _meta(self, tk):
        with io.open(os.path.join(self.od, tk[u"entrada"][u"criativo"], u"meta.json"),
                     encoding="utf-8") as f:
            return json.load(f)

    def test_com_ugc_o_ticket_cai_no_fluxo_de_ugc(self):
        self._postar(ugc=u"saude-f-30-02.mp4")
        self.assertEqual(self._ticket_unico()[u"fluxo"], u"produzir-ugc")

    def test_com_ugc_o_meta_guarda_o_arquivo_escolhido(self):
        self._postar(ugc=u"saude-f-30-02.mp4")
        self.assertEqual(self._meta(self._ticket_unico())[u"ugc"], u"saude-f-30-02.mp4")

    def test_com_ugc_o_aviso_diz_que_o_criativo_entrou(self):
        form = self._postar(ugc=u"saude-f-30-02.mp4")
        self.assertIn(u"criativo na fila", form[u"_aviso"][0])

    def test_sem_ugc_continua_no_fluxo_de_takes(self):
        self._com_um_take()
        self._postar()
        tk = self._ticket_unico()
        self.assertEqual(tk[u"fluxo"], u"produzir-criativos")
        self.assertEqual(self._meta(tk)[u"ugc"], u"")


class TestBotaoDeProduzirComUgc(unittest.TestCase):
    u"""Mostrar os UGC não serve de nada se o botão que manda o criativo estiver desabilitado.

    Clicado em 17/11/2026, numa oferta sem take nenhum, que é exatamente o caso do criativo de UGC:
    a seção aparecia com os 50 rádios, e o "Produzir criativo(s)" vinha com `disabled` mais o aviso
    "precisa de takes antes", porque a condição era (takes E vozes). A escolha do operador não tinha
    como sair da tela: o POST desta suíte só passava porque era mandado à mão, sem o botão.
    """
    UGC = [{u"arquivo": u"saude-f-30-02.mp4", u"cena": u"saude", u"sexo": u"f", u"faixa": u"30",
            u"largura": 1080, u"altura": 1920, u"duracao": 60.0, u"caminho": u"/x/a.mp4"}]

    def setUp(self):
        self.ofertas = tempfile.mkdtemp()
        self.fila = tempfile.mkdtemp()
        self.c_ofertas, self.c_fila = C.config.OFERTAS_DIR, C.config.FILA_DIR
        C.config.OFERTAS_DIR, C.config.FILA_DIR = self.ofertas, self.fila
        self.od = os.path.join(self.ofertas, u"CONSTRUCAO", u"99-sem-takes")
        os.makedirs(self.od)
        self.t = {u"id": u"constr-99-sem-takes", u"oferta": u"CONSTRUCAO/99-sem-takes",
                  u"entrada": {u"titulo": u"Oferta sem takes"}}
        self.b_listar, self.c_vozes = T.B.listar, T.C.vozes
        T.B.listar = lambda **k: list(self.UGC)
        T.C.vozes = lambda: [{u"id": u"v1", u"nome": u"Voz de teste"}]

    def tearDown(self):
        T.B.listar, T.C.vozes = self.b_listar, self.c_vozes
        C.config.OFERTAS_DIR, C.config.FILA_DIR = self.c_ofertas, self.c_fila

    def _botao(self, html=None):
        m = re.search(r'name="acao" value="novo_criativo"([^>]*)>', html or T.tela(self.t))
        self.assertTrue(m, u"a aba não trouxe o botão de novo criativo")
        return m.group(1)

    def _ao_lado_do_botao(self):
        u"""O trecho logo depois do botão de produzir, onde mora o aviso que explica o disabled.

        O recorte é necessário: o botão de ESCREVER A COPY tem um aviso de takes próprio, e aquele
        continua certo (copy_criativo.py recusa sem takes, UGC ou não)."""
        return T.tela(self.t).split(u"Produzir criativo(s)</button>", 1)[1][:300]

    def test_sem_take_nenhum_e_com_ugc_no_banco_o_botao_funciona(self):
        self.assertNotIn(u"disabled", self._botao())

    def test_sem_take_e_sem_ugc_o_botao_continua_desabilitado(self):
        u"""Sem take e sem banco não há criativo possível: o botão tem de continuar travado."""
        T.B.listar = lambda **k: []
        self.assertIn(u"disabled", self._botao())

    def test_sem_voz_o_botao_continua_desabilitado(self):
        u"""O UGC não dispensa a narração: sem voz registrada o criativo não nasce."""
        T.C.vozes = lambda: []
        self.assertIn(u"disabled", self._botao())

    def test_o_aviso_de_takes_sai_de_cena_quando_o_banco_tem_ugc(self):
        self.assertNotIn(u"precisa de takes", self._ao_lado_do_botao())

    def test_sem_ugc_o_aviso_de_takes_fica(self):
        T.B.listar = lambda **k: []
        self.assertIn(u"precisa de takes", self._ao_lado_do_botao())

    def test_a_secao_de_ugc_e_o_botao_leem_o_banco_uma_vez_so(self):
        u"""Duas leituras do banco são dois inventários: a tela já é a parte lenta do painel."""
        contas = []
        T.B.listar = lambda **k: (contas.append(1), list(self.UGC))[1]
        T.tela(self.t)
        self.assertEqual(len(contas), 1)


if __name__ == "__main__":
    unittest.main()
