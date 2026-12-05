# -*- coding: utf-8 -*-
u"""O adaptador da fonte (garimpo/fonte_meta.py): da coleta da Biblioteca ao escala_payload.json.

Por que existe: o `selecionar.py` nao foi reescrito para o formato do coletor, ele continua lendo
`offers[]` com `d`, `slug`, `url`, `titulo`, `status`, `score`, `max_days`, `advertisers[]`, `ads[]`
e `meta.data`. Quem promete esse formato e este adaptador, e e aqui que a promessa fica escrita.

O que se prova:
  - o payload sai no formato exato que o selecionar.py consome, e o selecionar.py escolhe a partir dele;
  - uma oferta e uma PAGINA DE DESTINO: duas contas apontando para a mesma pagina sao uma oferta,
    e e dai que vem o sinal de largura;
  - a heuristica de status/score do cabecalho do fonte_meta.py, caso por caso e nas bordas;
  - coleta vazia e coleta que falhou NAO sobrescrevem o payload de ontem (o garimpo escolhe com o
    dado velho e avisa, em vez de escolher com zero oferta);
  - coleta velha vira o aviso do Telegram, com a data e com quem coleta.

Nenhum teste toca a rede: o coletor e substituido por uma funcao de mentira, e o dado de entrada e
`tests/dados/biblioteca-exemplo.json`.
"""
from __future__ import unicode_literals
import io
import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from garimpo import fonte_meta as F
from garimpo import selecionar as S

EXEMPLO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados", "biblioteca-exemplo.json")


def exemplo():
    with io.open(EXEMPLO, encoding="utf-8") as f:
        return json.load(f)


def oferta(pl, dominio):
    return [o for o in pl["offers"] if o["d"] == dominio][0]


class TestFormatoDoPayload(unittest.TestCase):
    def setUp(self):
        self.pl = F.payload(exemplo())

    def test_as_chaves_sao_as_que_o_selecionar_le(self):
        for o in self.pl["offers"]:
            self.assertEqual(sorted(o), sorted(["d", "slug", "url", "titulo", "status", "score",
                                                "max_days", "advertisers", "ads"]))

    def test_meta_data_e_o_dia_da_coleta_em_aaaa_mm_dd(self):
        self.assertEqual(self.pl["meta"]["data"], "2026-12-03")

    def test_url_dominio_e_slug_batem_entre_si(self):
        o = oferta(self.pl, "cozinhadamarta.exemplo.com")
        self.assertEqual(o["slug"], "receitas-fit")
        self.assertEqual(o["url"], "https://cozinhadamarta.exemplo.com/receitas-fit")

    def test_status_e_sempre_escalando_ou_rodando(self):
        u"""A Biblioteca nao tem pagina sem anuncio: o antigo "parada" nao existe nesta fonte."""
        self.assertTrue(self.pl["offers"])
        for o in self.pl["offers"]:
            self.assertIn(o["status"], ("escalando", "rodando"))

    def test_o_selecionar_escolhe_a_partir_deste_payload(self):
        escolha, disp = S.escolher(self.pl, {})
        self.assertEqual(len(escolha), 3)
        self.assertEqual(disp["escalando"] + disp["rodando"], 3)
        self.assertEqual([c["url"] for c in escolha][0], oferta(self.pl, "cozinhadamarta.exemplo.com")["url"])

    def test_o_anuncio_vai_no_formato_do_construcao_anuncios(self):
        a = oferta(self.pl, "pay.kiwify.com.br")["ads"][0]
        self.assertEqual(sorted(a), sorted(["text", "days", "page", "fbid", "mtype", "poster", "vurl"]))
        self.assertEqual(a["fbid"], "1004")
        self.assertEqual(a["mtype"], "image")
        self.assertEqual(a["days"], 2)

    def test_a_url_do_video_sobrevive_no_vurl(self):
        a = [x for x in oferta(self.pl, "cozinhadamarta.exemplo.com")["ads"] if x["fbid"] == "1001"][0]
        self.assertEqual(a["mtype"], "video")
        self.assertIn("1001.mp4", a["vurl"])

    def test_titulo_e_o_anunciante_do_anuncio_mais_antigo(self):
        u"""A Biblioteca nao da o titulo da pagina de vendas (ela e baixada depois): o rotulo que
        existe e o anunciante, e um rotulo honesto vale mais que um chute."""
        self.assertEqual(oferta(self.pl, "cozinhadamarta.exemplo.com")["titulo"], "Cozinha da Marta")


class TestUmaOfertaEUmaPaginaDeDestino(unittest.TestCase):
    def setUp(self):
        self.pl = F.payload(exemplo())

    def test_tres_paginas_de_destino_viram_tres_ofertas(self):
        self.assertEqual(len(self.pl["offers"]), 3)

    def test_duas_contas_na_mesma_pagina_sao_uma_oferta_com_dois_anunciantes(self):
        o = oferta(self.pl, "cozinhadamarta.exemplo.com")
        self.assertEqual(o["advertisers"], ["Cozinha da Marta", "Receitas que Funcionam"])
        self.assertEqual(len(o["ads"]), 3)

    def test_query_www_e_barra_no_fim_nao_criam_oferta_repetida(self):
        u"""Os tres anuncios do exemplo apontam para a mesma pagina escrita de tres jeitos
        (com ?utm, com www., com barra no fim). Se a normalizacao falhar, viram tres ofertas."""
        self.assertEqual(len([o for o in self.pl["offers"] if o["d"] == "cozinhadamarta.exemplo.com"]), 1)

    def test_anuncio_sem_destino_externo_nao_entra(self):
        self.assertEqual(sum(len(o["ads"]) for o in self.pl["offers"]), 6)
        self.assertFalse([o for o in self.pl["offers"] if not o["d"]])

    def test_destino_que_nao_e_http_nao_vira_oferta(self):
        for ruim in ("", None, "wa.me/551199", "javascript:void(0)", "https://", "https://semponto/x"):
            self.assertEqual(F.destino(ruim), ("", "", ""), ruim)


class TestHeuristicaDeStatusEScore(unittest.TestCase):
    u"""A regra escrita no cabecalho do fonte_meta.py, caso por caso. Mudar a regra e mudar isto
    junto, de proposito: nao e para afrouxar sem perceber."""

    def test_largura_por_anunciante_e_escalando(self):
        self.assertEqual(F.derivar(10, 2, 1)[0], "escalando")

    def test_largura_por_variacao_e_escalando(self):
        self.assertEqual(F.derivar(10, 1, 3)[0], "escalando")

    def test_uma_conta_uma_variacao_e_rodando(self):
        u"""Pode ser um teste que morre amanha: chamar de escalando encheria a cota mais cara de ruido."""
        self.assertEqual(F.derivar(2, 1, 1)[0], "rodando")
        self.assertEqual(F.derivar(2, 1, 2)[0], "rodando")

    def test_largura_com_muito_tempo_no_ar_e_oferta_estabelecida_nao_subindo(self):
        self.assertEqual(F.derivar(21, 3, 9)[0], "escalando")
        self.assertEqual(F.derivar(22, 3, 9)[0], "rodando")

    def test_o_score_fica_entre_0_e_100(self):
        for dias in (0, 1, 15, 30, 400):
            for adv in (0, 1, 5, 50):
                for var in (0, 1, 10, 80):
                    s = F.derivar(dias, adv, var)[1]
                    self.assertTrue(0 <= s <= 100, (dias, adv, var, s))

    def test_cada_eixo_tem_teto_para_nao_dominar(self):
        u"""40 variacoes de uma conta nao valem mais que 10, e 90 dias no ar nao compram a primeira
        posicao: sem teto, um eixo sozinho ordenaria o lote inteiro."""
        self.assertEqual(F.derivar(5, 1, 10), F.derivar(5, 1, 40))
        self.assertEqual(F.derivar(30, 1, 1), F.derivar(90, 1, 1))

    def test_variacao_pesa_mais_que_anunciante_que_pesa_mais_que_dia(self):
        base = F.derivar(0, 0, 0)[1]
        self.assertEqual(base, 0)
        so_var = F.derivar(0, 0, 10)[1]
        so_adv = F.derivar(0, 5, 0)[1]
        so_dias = F.derivar(30, 0, 0)[1]
        self.assertEqual((so_var, so_adv, so_dias), (40, 30, 30))

    def test_o_exemplo_sai_com_os_numeros_que_a_regra_manda(self):
        pl = F.payload(exemplo())
        esperado = {
            # dominio: (status, score, max_days)
            "cozinhadamarta.exemplo.com": ("escalando", 37, 13),   # 2 contas, 3 criativos, 13 dias
            "pay.kiwify.com.br": ("rodando", 12, 2),         # 1 conta, 1 criativo, 2 dias
            "atelieexemplo.exemplo.com": ("rodando", 50, 40),  # larga, mas 40 dias: estabelecida
        }
        self.assertEqual(len(pl["offers"]), len(esperado))
        for d, (status, score, dias) in esperado.items():
            o = oferta(pl, d)
            self.assertEqual((o["status"], o["score"], o["max_days"]), (status, score, dias), d)

    def test_dia_sem_data_na_biblioteca_conta_como_zero_nao_como_9999(self):
        u"""O coletor marca 9999 quando nao conseguiu ler "Veiculacao iniciada em"; 9999 dias no ar
        viraria a oferta mais antiga do mundo e o score mais alto do lote."""
        rel = {"generatedAt": "2026-12-03T00:00:00.000Z", "keywordOrder": ["k"],
               "data": {"k": [{"id": "9", "page": "X", "days": 9999, "text": "t",
                               "dest": "https://x.exemplo.com/p", "media": None}]}}
        o = F.payload(rel)["offers"][0]
        self.assertEqual(o["max_days"], 0)
        self.assertEqual(o["status"], "rodando")


class TestColetaVaziaEColetaVelha(unittest.TestCase):
    def setUp(self):
        self.fonte = tempfile.mkdtemp()
        self.alvo = os.path.join(self.fonte, F.PAYLOAD)
        os.makedirs(os.path.dirname(self.alvo))
        self.antigo = {"meta": {"data": "2026-12-01"}, "offers": [{"d": "velha.com", "slug": "p",
                       "url": "https://velha.com/p", "titulo": "Velha", "status": "rodando",
                       "score": 9, "max_days": 3, "advertisers": ["V"], "ads": []}]}
        with io.open(self.alvo, "w", encoding="utf-8") as f:
            f.write(json.dumps(self.antigo))

    def _rodar_falhando(self, cmd, amb, cwd):
        return 1, "Error: playwright-core nao encontrado"

    def _rodar_vazio(self, cmd, amb, cwd):
        self._gravar_relatorio({"generatedAt": "2026-12-03T00:00:00.000Z", "keywordOrder": [], "data": {}})
        return 0, "ok"

    def _rodar_cheio(self, cmd, amb, cwd):
        self._gravar_relatorio(exemplo())
        return 0, "ok"

    def _gravar_relatorio(self, rel):
        p = os.path.join(self.fonte, F.SAIDA_COLETOR, "biblioteca.json")
        if not os.path.isdir(os.path.dirname(p)):
            os.makedirs(os.path.dirname(p))
        with io.open(p, "w", encoding="utf-8") as f:
            f.write(json.dumps(rel))

    def payload_gravado(self):
        with io.open(self.alvo, encoding="utf-8") as f:
            return json.load(f)

    def op(self):
        return F.opcoes("receita fit", 10, 0, 30)

    def test_coleta_que_falhou_avisa_e_nao_apaga_o_payload_de_ontem(self):
        erro = F.atualizar(self.op(), fonte=self.fonte, coletor=F.COLETOR, rodar=self._rodar_falhando)
        self.assertIn("o coletor saiu com erro 1", erro)
        self.assertEqual(self.payload_gravado(), self.antigo)

    def test_coleta_vazia_avisa_e_nao_apaga_o_payload_de_ontem(self):
        u"""Zero oferta gravada seria o garimpo apagando o estoque de ontem por causa de uma coleta
        que nao achou nada; melhor escolher com o dado velho e gritar."""
        erro = F.atualizar(self.op(), fonte=self.fonte, coletor=F.COLETOR, rodar=self._rodar_vazio)
        self.assertIn("voltou sem nenhuma oferta", erro)
        self.assertIn("GARIMPO_KEYWORDS", erro)
        self.assertEqual(self.payload_gravado(), self.antigo)

    def test_sem_palavra_chave_nao_roda_o_coletor(self):
        chamadas = []
        erro = F.atualizar(F.opcoes("", 10, 0, 30), fonte=self.fonte, coletor=F.COLETOR,
                           rodar=lambda *a: chamadas.append(a) or (0, ""))
        self.assertIn("nenhuma palavra-chave configurada", erro)
        self.assertEqual(chamadas, [])
        self.assertEqual(self.payload_gravado(), self.antigo)

    def test_coleta_boa_grava_o_payload_novo(self):
        erro = F.atualizar(self.op(), fonte=self.fonte, coletor=F.COLETOR, rodar=self._rodar_cheio)
        self.assertEqual(erro, "")
        pl = self.payload_gravado()
        self.assertEqual(len(pl["offers"]), 3)
        self.assertEqual(pl["meta"]["data"], "2026-12-03")

    def test_o_payload_e_gravado_inteiro_ou_nao_e_gravado(self):
        u"""tmp + os.replace: nunca um escala_payload.json pela metade para o selecionar.py ler."""
        F.gravar(F.payload(exemplo()), self.fonte)
        self.assertFalse(os.path.exists(self.alvo + ".tmp"))
        self.assertEqual(len(self.payload_gravado()["offers"]), 3)

    def test_coleta_velha_vira_aviso_com_a_data_e_com_quem_coleta(self):
        agora = time.mktime(time.strptime("2026-12-06", "%Y-%m-%d"))
        av = S.aviso_velho("2026-12-03", agora)
        self.assertIn("coleta velha", av)
        self.assertIn("2026-12-03", av)
        self.assertIn("3 dias", av)
        self.assertIn("coletor/coletar.js", av)

    def test_coleta_de_hoje_nao_gera_aviso(self):
        agora = time.mktime(time.strptime("2026-12-04 01:30", "%Y-%m-%d %H:%M"))
        self.assertEqual(S.aviso_velho("2026-12-03", agora), "")


class TestParametrosDaColeta(unittest.TestCase):
    def test_as_palavras_chave_vem_do_argumento_ou_do_env(self):
        self.assertEqual(F.keywords("receita fit, bordado"), ["receita fit", "bordado"])
        self.assertEqual(F.keywords(" , , "), [])
        try:
            os.environ["GARIMPO_KEYWORDS"] = "a, b"
            self.assertEqual(F.keywords(), ["a", "b"])
        finally:
            os.environ.pop("GARIMPO_KEYWORDS", None)

    def test_os_padroes_sao_25_por_palavra_e_0_a_30_dias(self):
        for k in ("GARIMPO_POR_KEYWORD", "GARIMPO_MIN_DIAS", "GARIMPO_MAX_DIAS"):
            os.environ.pop(k, None)
        op = F.opcoes("x")
        self.assertEqual((op["target"], op["min_dias"], op["max_dias"]), (25, 0, 30))

    def test_valor_bobo_no_env_cai_no_padrao_e_nao_quebra_a_coleta(self):
        try:
            os.environ["GARIMPO_POR_KEYWORD"] = "muitos"
            self.assertEqual(F.opcoes("x")["target"], 25)
        finally:
            os.environ.pop("GARIMPO_POR_KEYWORD", None)

    def test_o_comando_do_coletor_leva_as_palavras_e_os_filtros(self):
        cmd = F.comando(F.opcoes("receita fit, bordado", 7, 2, 20), coletor="/c")
        self.assertIn(os.path.join("/c", "coletar.js"), cmd)
        self.assertEqual(cmd[cmd.index("--keywords") + 1], "receita fit, bordado")
        self.assertEqual(cmd[cmd.index("--target") + 1], "7")
        self.assertEqual(cmd[cmd.index("--min-days") + 1], "2")
        self.assertEqual(cmd[cmd.index("--max-days") + 1], "20")


if __name__ == "__main__":
    unittest.main()
