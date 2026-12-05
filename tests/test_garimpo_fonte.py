# -*- coding: utf-8 -*-
u"""Garimpo diario (garimpo/selecionar.py) com a fonte nova: quando coleta, lote curto e 2a rodada.

Este arquivo substitui o que provava o clone git da fonte antiga (ramo que o clone seguia, fetch que
falhava calado, reset do clone). Nada disso existe mais: a fonte e a Biblioteca de Anuncios, coletada
pelo `coletor/` na propria rodada, e o que pode dar errado mudou de lugar. O que se prova aqui:

  - `--fonte meta` (o padrao) coleta antes de escolher; `--sem-coleta` nao coleta; `--dry` nao
    coleta e nao cria nada (ele mostra a escolha a partir do payload que ja esta gravado);
  - `--fonte` desconhecida vira aviso, e o garimpo segue com o payload que tem em vez de morrer;
  - coleta que falhou vira motivo no aviso do Telegram e o lote sai com o payload de ontem;
  - payload ilegivel nao derruba o garimpo antes de ele conseguir avisar;
  - lote curto diz quantas vieram e por que; sem nenhuma concepcao nova nao nasce lote vazio no
    painel; rodar de novo no mesmo dia nao sobrescreve nada (so completa com --completar, numerando
    depois do ultimo);
  - e o painel so chama de lote a pasta com nome de data.

Nenhum teste toca a rede: a coleta e substituida por uma funcao de mentira e o payload e escrito a mao.
"""
from __future__ import unicode_literals
import contextlib, io, json, os, tempfile, time, unittest
from unittest import mock
from motor import config as _cfg
from garimpo import selecionar as S
from painel import dados as D


def ler(p):
    with io.open(p, encoding="utf-8") as f: return f.read()


def ler_json(p):
    return json.loads(ler(p))


def gravar(p, texto):
    with io.open(p, "w", encoding="utf-8") as f: f.write(texto)


def payload(fonte, data, offers=()):
    u"""O escala_payload.json que o adaptador teria gravado."""
    d = os.path.join(fonte, "02-dados")
    if not os.path.isdir(d): os.makedirs(d)
    gravar(os.path.join(d, "escala_payload.json"),
           json.dumps({"meta": {"data": data, "fonte": "biblioteca-meta-ads"}, "offers": list(offers)}))


def oferta(i, status="rodando"):
    return {"d": "site%d.com" % i, "slug": "p", "url": "https://site%d.com/p" % i, "titulo": u"Oferta %d" % i,
            "status": status, "score": 5, "max_days": 4, "advertisers": [u"Anunciante %d" % i], "ads": []}


class Base(unittest.TestCase):
    u"""Fila, ofertas, painel, avaliadas e FONTE em pasta temporaria; Telegram e coleta de mentira."""

    def setUp(self):
        self._orig = (_cfg.FILA_DIR, _cfg.OFERTAS_DIR, S.DADOS, S.AVALIADAS, S.FONTE)
        _cfg.FILA_DIR, _cfg.OFERTAS_DIR, S.DADOS = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        S.AVALIADAS = os.path.join(tempfile.mkdtemp(), "avaliadas.json")
        S.FONTE = tempfile.mkdtemp()
        self.lote = time.strftime("%Y-%m-%d")
        self.avisos = []
        self.coletas = []
        self.erro_da_coleta = u""
        self._aviso = mock.patch.object(S.telegram, "avisar", side_effect=self.avisos.append); self._aviso.start()
        self._coleta = mock.patch.object(S.fonte_meta, "atualizar", side_effect=self._coletar); self._coleta.start()

    def tearDown(self):
        self._coleta.stop(); self._aviso.stop()
        _cfg.FILA_DIR, _cfg.OFERTAS_DIR, S.DADOS, S.AVALIADAS, S.FONTE = self._orig

    def _coletar(self, *a, **kw):
        self.coletas.append(kw.get("fonte"))
        return self.erro_da_coleta

    def payload(self, offers, data=None):
        payload(S.FONTE, data or self.lote, offers)

    def rodar(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            S.main(list(args))

    def tickets(self):
        return sorted(f for f in os.listdir(_cfg.FILA_DIR) if f.startswith(self.lote))


class TestQuandoOGarimpoColeta(Base):
    def test_fonte_meta_e_o_padrao_e_coleta_antes_de_escolher(self):
        self.payload([oferta(1)])
        self.rodar()
        self.assertEqual(self.coletas, [S.FONTE])
        self.assertEqual(len(self.tickets()), 1)

    def test_fonte_meta_explicita_e_a_mesma_coisa(self):
        self.payload([oferta(1)])
        self.rodar("--fonte", "meta")
        self.assertEqual(self.coletas, [S.FONTE])

    def test_sem_coleta_usa_o_payload_que_ja_esta_gravado(self):
        self.payload([oferta(1)])
        self.rodar("--sem-coleta")
        self.assertEqual(self.coletas, [])
        self.assertEqual(len(self.tickets()), 1)

    def test_dry_nao_coleta_e_nao_cria_nada(self):
        u"""--dry nao mexe em NADA, nem na fonte: coletar seria a rodada "so para ver" gastando uma
        coleta e sobrescrevendo o payload que a pessoa esta olhando."""
        self.payload([oferta(1), oferta(2)])
        self.rodar("--fonte", "meta", "--dry")
        self.assertEqual(self.coletas, [])
        self.assertEqual(self.tickets(), [])
        self.assertEqual(self.avisos, [])
        self.assertFalse(os.path.exists(os.path.join(S.DADOS, self.lote)))

    def test_fonte_desconhecida_avisa_e_o_lote_sai_com_o_payload_que_tem(self):
        self.payload([oferta(1)])
        self.rodar("--fonte", "spy-qualquer-coisa")
        self.assertEqual(self.coletas, [])
        self.assertEqual(len(self.tickets()), 1)
        self.assertIn(u"fonte desconhecida", self.avisos[0])

    def test_coleta_que_falhou_vira_motivo_no_aviso_e_o_lote_sai_com_o_payload_de_ontem(self):
        self.erro_da_coleta = u"o coletor saiu com erro 1: playwright-core nao encontrado"
        self.payload([oferta(1), oferta(2)], data="2026-09-01")
        self.rodar()
        self.assertEqual(len(self.tickets()), 2)
        self.assertIn(u"não consegui coletar na Biblioteca de Anúncios", self.avisos[0])
        self.assertIn(u"playwright-core", self.avisos[0])
        self.assertIn(u"coleta velha", self.avisos[0])

    def test_payload_ilegivel_nao_derruba_o_garimpo_antes_de_avisar(self):
        u"""Melhor um aviso dizendo que nao veio nada do que um traceback em logs/garimpo.out que
        ninguem le: o Telegram e o unico lugar onde a pessoa olha de manha."""
        d = os.path.join(S.FONTE, "02-dados"); os.makedirs(d)
        gravar(os.path.join(d, "escala_payload.json"), u"{isto nao e json")
        self.rodar()
        self.assertEqual(self.tickets(), [])
        self.assertEqual(len(self.avisos), 1)
        self.assertIn(u"nenhuma concepção nova, lote não criado", self.avisos[0])

    def test_payload_que_nem_existe_tambem_so_avisa(self):
        self.rodar()
        self.assertEqual(self.tickets(), [])
        self.assertIn(u"nenhuma concepção nova", self.avisos[0])


class TestLoteDoDia(Base):
    def test_sem_nenhuma_nova_nao_cria_lote_vazio(self):
        self.payload([oferta(1), oferta(2)])
        gravar(S.AVALIADAS, json.dumps({S.norm(oferta(i)["url"]): {"lote": "x", "id": "x"} for i in (1, 2)}))
        self.rodar()
        self.assertFalse(os.path.exists(os.path.join(S.DADOS, self.lote)))
        self.assertEqual(self.tickets(), [])
        self.assertEqual(len(self.avisos), 1)
        self.assertIn(u"nenhuma concepção nova, lote não criado", self.avisos[0])
        self.assertIn(u"acabou o estoque de ofertas novas", self.avisos[0])

    def test_lote_curto_diz_quantas_e_por_que(self):
        self.payload([oferta(1), oferta(2), oferta(3)], data="2026-09-01")
        self.rodar()
        self.assertEqual(len(self.tickets()), 3)
        self.assertIn(u"só 3 de %d concepções" % sum(S.COTAS.values()), self.avisos[0])
        self.assertIn(u"só trouxe 3 com anúncio no ar ainda não avaliadas", self.avisos[0])
        self.assertIn(u"coleta velha: os dados da Biblioteca são de 2026-09-01", self.avisos[0])

    def test_lote_curto_com_a_coleta_em_dia_manda_ampliar_a_busca(self):
        u"""Sem problema nenhum na coleta, a falta e de palavra-chave ou de janela de dias: o aviso
        tem de dizer o que a pessoa pode MEXER, senao ele so repete que veio pouco."""
        self.payload([oferta(1)])
        self.rodar()
        self.assertIn(u"a coleta está em dia", self.avisos[0])
        self.assertIn(u"GARIMPO_KEYWORDS", self.avisos[0])

    def test_segunda_rodada_do_dia_nao_sobrescreve_e_completar_continua_a_numeracao(self):
        self.payload([oferta(1), oferta(2), oferta(3)])
        self.rodar()
        primeiros = self.tickets()
        self.assertEqual([t[11:13] for t in primeiros], ["01", "02", "03"])
        conteudo = {t: ler(os.path.join(_cfg.FILA_DIR, t)) for t in primeiros}
        arq_lote = os.path.join(S.DADOS, self.lote, "_lote.json")
        info = ler_json(arq_lote); info["resumo_enviado"] = "2026-09-27 01:42"
        gravar(arq_lote, json.dumps(info))
        self.payload([oferta(i) for i in range(1, 6)])          # a coleta nova trouxe mais 2
        self.rodar()                                            # reboot + timer Persistent: nada muda
        self.assertEqual(self.tickets(), primeiros)
        self.assertEqual(ler_json(arq_lote), info)
        self.assertEqual(len(self.avisos), 1)
        self.rodar("--completar")
        novos = [t for t in self.tickets() if t not in primeiros]
        self.assertEqual([t[11:13] for t in novos], ["04", "05"])
        for t in primeiros:
            self.assertEqual(ler(os.path.join(_cfg.FILA_DIR, t)), conteudo[t])
        info2 = ler_json(arq_lote)
        self.assertEqual(info2["ids"], [t[:-5] for t in primeiros + novos])
        self.assertNotIn("resumo_enviado", info2); self.assertIn("completado", info2)
        self.assertIn(u"a mais no lote (que já tinha 3)", self.avisos[-1])

    def test_oferta_manual_do_dia_nao_bloqueia_o_lote(self):
        gravar(os.path.join(_cfg.FILA_DIR, "%s-m01-manual.json" % self.lote), u"{}")
        self.payload([oferta(1)])
        self.rodar()
        self.assertIn("%s-01-oferta-1.json" % self.lote, self.tickets())

    def test_o_ticket_leva_os_campos_da_fonte_para_o_fluxo(self):
        self.payload([oferta(1, "escalando")])
        self.rodar()
        t = ler_json(os.path.join(_cfg.FILA_DIR, self.tickets()[0]))
        en = t["entrada"]
        self.assertEqual(en["status"], "escalando")
        self.assertEqual(en["dias"], 4)
        self.assertEqual(en["anunciantes"], [u"Anunciante 1"])
        self.assertEqual(t["fluxo"], S.FLUXO)


class TestLotesDoPainel(unittest.TestCase):
    def setUp(self):
        self._orig = (D.DADOS, _cfg.RAIZ, _cfg.FILA_DIR)
        D.DADOS = tempfile.mkdtemp()
        for n in ("2026-09-26", "2026-09-25", "vozes", "motor-marca", "legendas", "funil"): os.makedirs(os.path.join(D.DADOS, n))
        gravar(os.path.join(D.DADOS, "_contas.json"), u"{}")

    def tearDown(self):
        D.DADOS, _cfg.RAIZ, _cfg.FILA_DIR = self._orig

    def test_so_pastas_de_lote(self):
        u"""vozes/funil/legendas/motor-marca abriam o Garimpo vazio e escondiam as concepcoes."""
        self.assertEqual(D.lotes(), ["2026-09-26", "2026-09-25"])

    def test_hoje_do_telegram_mostra_o_ultimo_lote_de_verdade(self):
        import telegram_bot
        _cfg.RAIZ, _cfg.FILA_DIR = tempfile.mkdtemp(), tempfile.mkdtemp()   # hoje sem lote nem ticket
        self.assertIn(u"último: 2026-09-26", telegram_bot.cmd_hoje())


if __name__ == "__main__":
    unittest.main()
