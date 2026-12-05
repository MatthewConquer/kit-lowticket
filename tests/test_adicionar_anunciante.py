# -*- coding: utf-8 -*-
u"""A tela /adicionar e a busca dela, depois que a fonte do garimpo passou a ser só a Biblioteca de Anúncios.

A busca desta tela era POR OPERADOR: um número que vinha de um painel de espionagem de terceiro, cujos
apelidos o operador copiava do `localStorage` daquele painel pelo console do navegador (F12). Esse painel saiu
do kit e a fonte passou a ser o `fonte_meta` do garimpo com o `coletor`, que monta o payload a partir da Biblioteca
de Anúncios da Meta. O `payload()` NUNCA grava a chave `op`, e é dela que `selecionar.candidatos` tira o campo
`operador` — então a busca por operador devolvia lista vazia SEMPRE, inclusive com o apelido cadastrado batendo
exatamente com um anunciante presente na coleta. Era feature morta numa tela que o usuário do kit vai usar, e
mandava ele buscar o dado num painel que o kit não tem.

O que a Biblioteca entrega de verdade, e o `payload()` grava de fato, é o ANUNCIANTE (`advertisers`, a página
que empurra o anúncio). A busca passou a ser por ele. Os testes abaixo guardam as duas metades:

  - TestBuscaPorAnunciante: o dado existe de ponta a ponta (relatório do coletor -> `fonte_meta.payload` ->
    `selecionar.candidatos` -> `adicionar.buscar`) e a busca acha a oferta. É a prova de que a feature está
    viva, e não só sem menção ao painel antigo.
  - TestNadaDoPainelAntigo / TestSemCampoMorto: remoção afirmada pela ausência, no molde do
    `test_remocao_subsistema.py`. Cada um destes foi visto FALHANDO com o código de antes.
"""
import io, json, os, re, sys, tempfile, unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from garimpo import adicionar as A, fonte_meta as F, selecionar as S
from painel import dados as D, servidor, telas


def fonte(*partes):
    with io.open(os.path.join(RAIZ, *partes), encoding="utf-8") as f: return f.read()


MEUS = (("painel", "telas.py"), ("painel", "servidor.py"), ("garimpo", "adicionar.py"),
        ("docs", "systemd", "garimpo.timer"))


def relatorio():
    u"""O consolidado do coletor com duas páginas de destino e três anunciantes."""
    return {"generatedAt": "2026-12-04T00:00:00.000Z", "keywordOrder": ["emagrecer"],
            "data": {"emagrecer": [
                {"id": "1", "page": u"Sra. Marta Oficial", "days": 9, "text": u"anuncio um",
                 "dest": "https://ofertaboa.example/vsl", "media": None},
                {"id": "2", "page": u"Receitas da Marta", "days": 7, "text": u"anuncio dois",
                 "dest": "https://ofertaboa.example/vsl", "media": None},
                {"id": "3", "page": u"Outro Anunciante", "days": 4, "text": u"anuncio tres",
                 "dest": "https://outraoferta.example/p", "media": None},
            ]}}


class BaseFonte(unittest.TestCase):
    u"""Aponta a fonte e o estado do garimpo para pastas temporárias, com o payload já gravado."""

    def setUp(self):
        self._orig = (S.FONTE, S.ESTADO, S.AVALIADAS)
        self.addCleanup(self.voltar)
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "02-dados"))
        self.payload = F.payload(relatorio())
        with io.open(os.path.join(d, "02-dados", "escala_payload.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(self.payload, ensure_ascii=False))
        S.FONTE = d
        S.ESTADO = os.path.join(d, "estado")
        S.AVALIADAS = os.path.join(S.ESTADO, "avaliadas.json")

    def voltar(self):
        S.FONTE, S.ESTADO, S.AVALIADAS = self._orig


class TestOPayloadNaoTemOperador(BaseFonte):
    u"""A razão de a busca por operador ter morrido: o campo que ela filtrava nunca é preenchido."""

    def test_nenhuma_oferta_do_payload_tem_a_chave_op(self):
        self.assertTrue(self.payload["offers"])
        for o in self.payload["offers"]:
            self.assertNotIn("op", o, o["url"])

    def test_o_candidato_tem_anunciantes_e_nao_tem_operador(self):
        for v in S.candidatos(self.payload).values():
            self.assertTrue(v["anunciantes"], v["url"])
            self.assertEqual(v.get("operador", ""), u"")


class TestBuscaPorAnunciante(BaseFonte):
    def test_acha_a_oferta_pelo_nome_do_anunciante(self):
        cands, aviso = A.buscar(u"Sra. Marta Oficial")
        self.assertEqual(aviso, u"")
        self.assertEqual([c["url"] for c in cands], ["https://ofertaboa.example/vsl"])

    def test_pedaco_do_nome_basta_e_sem_acento_tambem(self):
        for termo in (u"marta", u"MARTA", u"Receitas"):
            with self.subTest(termo=termo):
                cands, aviso = A.buscar(termo)
                self.assertEqual(aviso, u"")
                self.assertEqual([c["url"] for c in cands], ["https://ofertaboa.example/vsl"], termo)

    def test_um_anunciante_que_empurra_duas_paginas_devolve_as_duas(self):
        rel = relatorio()
        rel["data"]["emagrecer"][2]["page"] = u"Sra. Marta Oficial"
        with io.open(os.path.join(S.FONTE, "02-dados", "escala_payload.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(F.payload(rel), ensure_ascii=False))
        cands, aviso = A.buscar(u"Sra. Marta Oficial")
        self.assertEqual(aviso, u"")
        self.assertEqual(sorted(c["url"] for c in cands),
                         ["https://ofertaboa.example/vsl", "https://outraoferta.example/p"])

    def test_anunciante_que_nao_existe_avisa_sem_falar_de_operador(self):
        cands, aviso = A.buscar(u"Ninguem")
        self.assertEqual(cands, [])
        self.assertIn(u"anunciante", aviso)
        self.assertNotIn(u"operador", aviso)

    def test_a_url_continua_achando_a_oferta_da_coleta(self):
        cands, aviso = A.buscar(u"ofertaboa.example/vsl")
        self.assertEqual(aviso, u"")
        self.assertEqual(cands[0]["status_fonte"], self.payload["offers"][0]["status"])
        self.assertEqual(cands[0]["status"], "manual")

    def test_url_fora_da_coleta_continua_virando_candidato(self):
        cands, aviso = A.buscar(u"https://naoesta.example/x")
        self.assertEqual(aviso, u"")
        self.assertEqual((cands[0]["url"], cands[0]["anunciantes"]), ("https://naoesta.example/x", []))

    def test_nome_com_ponto_nao_e_confundido_com_dominio(self):
        u"""'Sra. Marta' tem ponto. Se 'tem ponto' decidisse, a busca cairia no caminho de URL e
        tentaria baixar https://Sra. Marta, achando nada."""
        self.assertFalse(A.eh_url(u"Sra. Marta Oficial"))
        self.assertFalse(A.eh_url(u"Receitas da Marta"))
        for u in (u"ofertaboa.example", u"ofertaboa.example/vsl", u"https://ofertaboa.example/vsl", u"www.ofertaboa.example"):
            self.assertTrue(A.eh_url(u), u)

    def test_termo_vazio_avisa_sem_falar_de_operador(self):
        cands, aviso = A.buscar(u"")
        self.assertEqual(cands, [])
        self.assertIn(u"anunciante", aviso)
        self.assertNotIn(u"operador", aviso)


class TestEntradaDoTicket(BaseFonte):
    def test_o_ticket_nao_leva_mais_campo_de_operador(self):
        from motor import config as _cfg
        orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR, D.DADOS, _cfg.RAIZ)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, D.DADOS = (tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp())
        _cfg.RAIZ = tempfile.mkdtemp()
        try:
            cands, _ = A.buscar(u"Sra. Marta Oficial")
            id_, erro = A.adicionar(cands[0])
            self.assertEqual(erro, u"")
            with io.open(os.path.join(_cfg.FILA_DIR, id_ + ".json"), encoding="utf-8") as f:
                en = json.load(f)["entrada"]
            self.assertNotIn("operador", en)
            self.assertNotIn("operador_nome", en)
            self.assertEqual(en["anunciantes"], [u"Sra. Marta Oficial", u"Receitas da Marta"])
        finally:
            _cfg.OFERTAS_DIR, _cfg.FILA_DIR, D.DADOS, _cfg.RAIZ = orig


class TestNadaDoPainelAntigo(unittest.TestCase):
    u"""Nenhum resquício do painel de terceiro nos arquivos desta frente."""

    def test_nem_hub_nem_radar_nem_localstorage_nos_meus_arquivos(self):
        for partes in MEUS:
            texto = fonte(*partes)
            for palavra in (u"hub", u"radar", u"localStorage", u"radar_op_names"):
                with self.subTest(arquivo="/".join(partes), palavra=palavra):
                    self.assertNotRegex(texto, u"(?i)" + re.escape(palavra))

    def test_ninguem_manda_abrir_o_console_do_navegador(self):
        for partes in MEUS:
            texto = fonte(*partes)
            for palavra in (u"F12", u"console("):
                with self.subTest(arquivo="/".join(partes), palavra=palavra):
                    self.assertNotIn(palavra, texto)

    def test_o_garimpo_nao_oferece_mais_cadastro_de_apelido_de_operador(self):
        for nome in ("nomes", "salvar_nomes", "OPERADORES"):
            with self.subTest(nome=nome):
                self.assertFalse(hasattr(A, nome), nome)

    def test_a_acao_salvar_operadores_nao_existe_mais(self):
        self.assertNotIn(u'ac == "salvar_operadores"', fonte("painel", "servidor.py"))

    def test_o_timer_nao_justifica_mais_o_horario_por_publicacao_de_terceiro(self):
        t = fonte("docs", "systemd", "garimpo.timer")
        self.assertNotIn(u"publica por volta", t)
        self.assertIn(u"livre", t)
        self.assertIn(u"Biblioteca de An\u00fancios", t)


class TestSemCampoMorto(BaseFonte):
    u"""A tela não mostra rótulo cujo dado não existe, nem manda buscar dado fora do kit."""

    def setUp(self):
        BaseFonte.setUp(self)
        self._dados = D.DADOS
        from motor import config as _cfg
        self._fila = _cfg.FILA_DIR
        D.DADOS, _cfg.FILA_DIR = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.addCleanup(self.voltar_painel)

    def voltar_painel(self):
        from motor import config as _cfg
        D.DADOS, _cfg.FILA_DIR = self._dados, self._fila

    def html(self, q=u""):
        res, aviso = A.buscar(q) if q else ([], u"")
        return telas.adicionar(q, res, aviso)

    def test_a_tela_abre_e_o_subtitulo_fala_de_anunciante(self):
        h = self.html()
        self.assertIn(u"Biblioteca de An\u00fancios", h)
        self.assertNotIn(u"operador", h)

    def test_o_campo_de_busca_pede_url_ou_anunciante(self):
        self.assertIn(u'placeholder="URL da p\u00e1gina ou nome do anunciante"', self.html())

    def test_o_resultado_mostra_o_anunciante_de_verdade(self):
        h = self.html(u"Sra. Marta Oficial")
        self.assertIn(u"Sra. Marta Oficial", h)
        self.assertNotIn(u"operador ?", h)
        self.assertNotIn(u"operador", h)

    def test_a_tela_nao_tem_mais_o_formulario_de_apelidos(self):
        h = self.html()
        for marca in (u'value="salvar_operadores"', u'name="texto"', u"Salvar nomes"):
            self.assertNotIn(marca, h, marca)

    def test_a_tela_da_concepcao_nao_tem_mais_a_tag_de_operador(self):
        lote = u"2026-12-04"
        p = os.path.join(D.DADOS, lote); os.makedirs(p, exist_ok=True)
        r = {"id": u"2026-12-04-c1", "nota": 8.0, "aprovado_triagem": True,
             "entrada": {"titulo": u"Oferta", "url": u"https://ofertaboa.example/vsl", "status": "escalando",
                         "score": 61, "dias": 9, "anunciantes": [u"Sra. Marta Oficial"]},
             "triagem": {"motivo": u"ok", "nicho": u"saude", "subnicho": u"x", "preco": u"R$ 37"}}
        with io.open(os.path.join(p, u"2026-12-04-c1.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False))
        h = telas.concepcao(u"2026-12-04-c1")
        self.assertIsNotNone(h)
        self.assertNotIn(u"operador", h)
        self.assertIn(u"Sra. Marta Oficial", h)

    def test_sem_anunciante_a_tag_nem_aparece(self):
        u"""Rótulo órfão é pior que rótulo ausente: sem o dado, a tag não sai."""
        lote = u"2026-12-04"
        p = os.path.join(D.DADOS, lote); os.makedirs(p, exist_ok=True)
        r = {"id": u"2026-12-04-c2", "nota": 7.0,
             "entrada": {"titulo": u"Oferta", "url": u"https://x.example/", "status": "manual", "score": 0,
                         "dias": 0, "anunciantes": []},
             "triagem": {}}
        with io.open(os.path.join(p, u"2026-12-04-c2.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False))
        h = telas.concepcao(u"2026-12-04-c2")
        self.assertIsNotNone(h)
        self.assertEqual(h.count(u'class="tag">'), h.count(u'class="tag">score'))


class TestRotaViva(unittest.TestCase):
    def test_a_acao_desconhecida_salvar_operadores_nao_quebra_o_servidor(self):
        u"""Ela saiu; o POST antigo tem de ser recusado com texto, nunca com exceção."""
        erro = servidor.acao({"acao": ["salvar_operadores"], "texto": [u'{"61":"X"}']})
        self.assertTrue(erro)
        self.assertIsInstance(erro, str)


if __name__ == "__main__":
    unittest.main()
