# -*- coding: utf-8 -*-
u"""O estado ao vivo da aba Criativos: o que está rodando e o que já saiu.

O operador clica em gerar e quer acompanhar na mesma tela. Hoje a aba só vigia a puxada do Drive, e
termina com location.reload(): a página inteira volta do zero, perde o scroll e o que estava digitado
nas caixas. Para os tickets de copy e de criativo não há acompanhamento nenhum.

Este é o lado do servidor: uma função que diz, num objeto só, o que a tela precisa saber para se
atualizar em pedaço, sem recarregar.

A assinatura existe para o navegador saber QUANDO buscar um bloco de novo. Sem ela, ou se busca o
bloco toda vez (desperdício) ou não se busca nunca (resultado que não aparece).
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
from construcao import criativos as C


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR)
        config.OFERTAS_DIR = tempfile.mkdtemp()
        config.FILA_DIR = tempfile.mkdtemp()
        config.LOGS_DIR = tempfile.mkdtemp()
        self.addCleanup(self._devolver)
        self.pasta = os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"x")
        os.makedirs(os.path.join(self.pasta, u"Criativos"))

    def _devolver(self):
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = self._orig

    def ticket(self, tid, estado=u"em_andamento", passo=0, oferta=u"CONSTRUCAO/x", fluxo=None,
               criativo=u"", historico=None):
        t = {u"id": tid, u"oferta": oferta, u"estado": estado, u"passo": passo,
             u"fluxo": fluxo or (u"escrever-copy-criativo" if tid.startswith(u"copy-")
                                 else u"produzir-criativos"),
             u"entrada": ({u"criativo": criativo} if criativo else {})}
        if historico is not None:
            t[u"historico"] = historico
        with io.open(os.path.join(config.FILA_DIR, tid + u".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        return t

    def copys(self, n=1):
        d = os.path.join(self.pasta, u"Criativos", u"_copy")
        if not os.path.isdir(d):
            os.makedirs(d)
        with io.open(os.path.join(d, u"copys-%02d.md" % n), "w", encoding="utf-8") as f:
            f.write(u"## Copy 1\n\ntexto\n")


class TestQuemAparece(Base):
    def test_pega_os_tickets_de_copy_e_de_criativo(self):
        self.ticket(u"copy-x-01")
        self.ticket(u"criat-x-01", criativo=u"Criativos/01-um")
        e = C.estado_da_aba(self.pasta)
        self.assertEqual(sorted(t[u"id"] for t in e[u"tickets"]), [u"copy-x-01", u"criat-x-01"])

    def test_diz_o_tipo_de_cada_um(self):
        self.ticket(u"copy-x-01")
        self.ticket(u"criat-x-01", criativo=u"Criativos/01-um")
        tipos = {t[u"id"]: t[u"tipo"] for t in C.estado_da_aba(self.pasta)[u"tickets"]}
        self.assertEqual(tipos, {u"copy-x-01": u"copy", u"criat-x-01": u"criativo"})

    def test_ticket_de_outra_oferta_fica_de_fora(self):
        u"""A fila e uma so para todas as ofertas: sem este filtro a aba mostraria o trabalho alheio."""
        self.ticket(u"copy-x-01")
        self.ticket(u"copy-y-01", oferta=u"CONSTRUCAO/y")
        e = C.estado_da_aba(self.pasta)
        self.assertEqual([t[u"id"] for t in e[u"tickets"]], [u"copy-x-01"])

    def test_ticket_de_construcao_nao_e_da_aba(self):
        self.ticket(u"constr-x", fluxo=u"construir-oferta")
        self.assertEqual(C.estado_da_aba(self.pasta)[u"tickets"], [])


class TestRodando(Base):
    def test_rodando_quando_ha_ticket_vivo(self):
        self.ticket(u"copy-x-01", estado=u"em_andamento")
        self.assertTrue(C.estado_da_aba(self.pasta)[u"rodando"])

    def test_pendente_tambem_conta_como_vivo(self):
        u"""Na fila e antes de comecar, mas o operador precisa ver que o clique dele pegou."""
        self.ticket(u"copy-x-01", estado=u"pendente")
        self.assertTrue(C.estado_da_aba(self.pasta)[u"rodando"])

    def test_nada_vivo_para_de_rodar(self):
        u"""E o que faz o navegador parar de pedir: hoje ele conta ate 720 ticks e recarrega."""
        self.ticket(u"copy-x-01", estado=u"concluido")
        self.ticket(u"criat-x-01", estado=u"falhou", criativo=u"Criativos/01-um")
        self.assertFalse(C.estado_da_aba(self.pasta)[u"rodando"])

    def test_a_puxada_do_drive_tambem_segura_o_rodando(self):
        d = C.takes_dir(self.pasta)
        os.makedirs(d)
        with io.open(os.path.join(d, u"_puxar.log"), "w", encoding="utf-8") as f:
            f.write(u"$ rclone copy\nbaixando...\n")
        e = C.estado_da_aba(self.pasta)
        self.assertTrue(e[u"rodando"])
        self.assertTrue(e[u"puxada"][u"rodando"])


class TestPasso(Base):
    def test_diz_em_que_passo_esta_pelo_nome(self):
        u"""\"em andamento\" sozinho nao diz nada quando o fluxo tem varios passos."""
        self.ticket(u"criat-x-01", passo=1, criativo=u"Criativos/01-um")
        t = C.estado_da_aba(self.pasta)[u"tickets"][0]
        self.assertTrue(t[u"passo_nome"], u"nao resolveu o nome do passo pelo fluxo")

    def test_passo_fora_da_lista_nao_quebra(self):
        u"""Fluxo que encolheu deixa ticket apontando para passo que nao existe mais."""
        self.ticket(u"copy-x-01", passo=99)
        t = C.estado_da_aba(self.pasta)[u"tickets"][0]
        self.assertEqual(t[u"passo_nome"], u"")

    def test_fluxo_que_nao_existe_nao_quebra(self):
        self.ticket(u"copy-x-01", fluxo=u"fluxo-que-nao-existe")
        self.assertEqual(C.estado_da_aba(self.pasta)[u"tickets"][0][u"passo_nome"], u"")


def _passo(nome, ini, fim, ok=True, n=0):
    u"""Uma linha do historico como o agente.py grava: ele a escreve no FIM do passo."""
    return {u"passo": n, u"nome": nome, u"inicio": ini, u"fim": fim, u"ok": ok, u"nota": u""}


class TestAndamentoDoPasso(Base):
    u"""O nome do passo sozinho nao diz se ele vai acabar em 10 segundos ou em 4 minutos.

    A timeline leva 253 s e o render 168 s (docs/criativos-tempos.md), e o agente so grava no ticket
    quando o passo TERMINA. Entre um registro e o outro a tela mostra o mesmo rotulo parado por
    minutos, e de onde o operador esta nao da para distinguir isso de nada ter acontecido.

    O que falta e o eixo do tempo: em que passo de quantos, ha quanto tempo nele, e quanto esse passo
    costuma levar nos tickets que ja acabaram."""

    def test_diz_o_passo_em_que_esta_e_quantos_sao(self):
        self.ticket(u"criat-x-01", passo=1, criativo=u"Criativos/01-um")
        t = C.estado_da_aba(self.pasta)[u"tickets"][0]
        self.assertEqual(t[u"passo_n"], 2, u"o numero que o operador le comeca em 1")
        self.assertGreater(t[u"passos"], 2, u"o total vem do fluxo")

    def test_fluxo_que_nao_existe_nao_tem_total(self):
        self.ticket(u"copy-x-01", fluxo=u"fluxo-que-nao-existe")
        self.assertEqual(C.estado_da_aba(self.pasta)[u"tickets"][0][u"passos"], 0)

    def test_o_desde_e_o_fim_do_passo_anterior(self):
        u"""O agente grava a linha do historico quando o passo acaba: o fim do ultimo e o inicio deste."""
        import datetime
        fim = u"2026-11-08 18:53:58"
        self.ticket(u"criat-x-01", passo=4, criativo=u"Criativos/01-um",
                    historico=[_passo(u"ler-takes", u"2026-11-08 18:51:53", fim, n=3)])
        t = C.estado_da_aba(self.pasta)[u"tickets"][0]
        self.assertEqual(int(t[u"desde"]),
                         int(datetime.datetime.strptime(fim, u"%Y-%m-%d %H:%M:%S").timestamp()))

    def test_sem_historico_o_desde_e_o_arquivo(self):
        u"""Ticket que acabou de entrar na fila: o relogio dele comeca quando o arquivo foi escrito."""
        import os as _os
        self.ticket(u"copy-x-01", estado=u"pendente")
        arq = _os.path.join(config.FILA_DIR, u"copy-x-01.json")
        t = C.estado_da_aba(self.pasta)[u"tickets"][0]
        self.assertAlmostEqual(t[u"desde"], _os.path.getmtime(arq), delta=2)

    def test_o_tipico_do_passo_vem_dos_tickets_que_acabaram(self):
        u"""Mediana, nao media: um passo que travou e repetiu nao pode puxar a conta sozinho."""
        self.ticket(u"criat-x-01", passo=4, criativo=u"Criativos/01-um")
        for i, (ini, fim) in enumerate(((u"2026-11-01 10:00:00", u"2026-11-01 10:00:10"),
                                        (u"2026-11-02 10:00:00", u"2026-11-02 10:00:20")), 2):
            self.ticket(u"criat-x-%02d" % i, estado=u"concluido", criativo=u"Criativos/0%d-x" % i,
                        historico=[_passo(u"timeline", ini, fim, n=4)])
        vivo = [t for t in C.estado_da_aba(self.pasta)[u"tickets"] if t[u"vivo"]][0]
        self.assertEqual(vivo[u"passo_nome"], u"timeline")
        self.assertEqual(vivo[u"tipico"], 15)

    def test_o_tipico_esquece_as_amostras_velhas(self):
        u"""Senao o numero carrega para sempre o mundo de antes de uma otimizacao.

        A timeline tem mediana de 933 s em todo o historico e 253 s medidos depois dos consertos de
        08/11/2026: a diferenca e o lote de dez de 07/11, em que a maquina estava saturada. Um tempo
        tipico que nao esquece anuncia quatro vezes o que o passo leva hoje.

        As velhas aqui estao em MAIORIA, que e o caso que a mediana sozinha nao resolve: com dez
        amostras de 600 s e cinco de 10 s, a mediana de tudo e 600 s."""
        self.ticket(u"criat-x-01", passo=4, criativo=u"Criativos/01-um")
        velhas = [_passo(u"timeline", u"2026-10-%02d 10:00:00" % d, u"2026-10-%02d 10:10:00" % d, n=4)
                  for d in range(1, 11)]                                  # 10 amostras de 600 s
        novas = [_passo(u"timeline", u"2026-11-%02d 10:00:00" % d, u"2026-11-%02d 10:00:10" % d, n=4)
                 for d in range(1, 6)]                                    # 5 amostras de 10 s
        self.ticket(u"criat-x-02", estado=u"concluido", criativo=u"Criativos/02-x",
                    historico=velhas + novas)
        vivo = [t for t in C.estado_da_aba(self.pasta)[u"tickets"] if t[u"vivo"]][0]
        self.assertEqual(vivo[u"tipico"], 10)

    def test_a_janela_do_tipico_cabe_numa_tarde_de_trabalho(self):
        u"""O numero tem de acompanhar a maquina depois de um conserto, nao daqui a um mes.

        Cinco criativos e o que o operador poe para rodar de uma vez, entao a janela fecha no mesmo
        dia em que algo muda. Mais larga, demora a esquecer; mais estreita, um passo que travou uma
        vez vira a previsao."""
        self.assertEqual(C.AMOSTRAS_TIPICO, 5)

    def test_passo_sem_amostra_nenhuma_nao_inventa_tipico(self):
        self.ticket(u"criat-x-01", passo=4, criativo=u"Criativos/01-um")
        self.assertIsNone(C.estado_da_aba(self.pasta)[u"tickets"][0][u"tipico"])

    def test_passo_que_falhou_nao_entra_na_conta(self):
        u"""Passo que estourou em 2 s nao e o tempo dele: e o tempo de quebrar."""
        self.ticket(u"criat-x-01", passo=4, criativo=u"Criativos/01-um")
        self.ticket(u"criat-x-02", estado=u"falhou", criativo=u"Criativos/02-x",
                    historico=[_passo(u"timeline", u"2026-11-01 10:00:00", u"2026-11-01 10:00:02",
                                      ok=False, n=4)])
        self.assertIsNone(C.estado_da_aba(self.pasta)[u"tickets"][0][u"tipico"])

    def test_historico_estragado_nao_quebra_a_tela(self):
        u"""Relogio sem formato, campo ausente, fim antes do inicio: a tela continua respondendo."""
        self.ticket(u"criat-x-01", passo=4, criativo=u"Criativos/01-um",
                    historico=[{u"nome": u"timeline", u"inicio": u"ontem", u"fim": None, u"ok": True},
                               {u"nome": u"timeline", u"ok": True},
                               _passo(u"timeline", u"2026-11-01 10:00:10", u"2026-11-01 10:00:00", n=4)])
        t = C.estado_da_aba(self.pasta)[u"tickets"][0]
        self.assertIsNone(t[u"tipico"])
        self.assertTrue(t[u"desde"] > 0)


class TestORelogioDoServidor(Base):
    u"""O decorrido tem de ser contado com o relogio da VPS.

    O navegador do operador pode estar minutos adiantado ou atrasado, e o `desde` vem de la. Sem o
    relogio do servidor na resposta, o decorrido sai errado por exatamente essa diferenca, e um passo
    pode aparecer comecando no futuro."""

    def test_o_estado_traz_a_hora_do_servidor(self):
        import time as _t
        self.assertAlmostEqual(C.estado_da_aba(self.pasta)[u"agora"], _t.time(), delta=5)


class TestAssinatura(Base):
    u"""A assinatura diz ao navegador QUANDO buscar um bloco de novo."""

    def test_muda_quando_uma_copy_fica_pronta(self):
        self.ticket(u"copy-x-01")
        antes = C.estado_da_aba(self.pasta)[u"assinatura"]
        self.copys(1)
        self.assertNotEqual(C.estado_da_aba(self.pasta)[u"assinatura"], antes)

    def test_nao_muda_sozinha(self):
        u"""Se mudasse a cada pedido, o navegador buscaria os blocos para sempre."""
        self.copys(1)
        self.assertEqual(C.estado_da_aba(self.pasta)[u"assinatura"],
                         C.estado_da_aba(self.pasta)[u"assinatura"])

    def test_muda_quando_um_video_fica_pronto(self):
        d = os.path.join(self.pasta, u"Criativos", u"01-um")
        os.makedirs(d)
        antes = C.estado_da_aba(self.pasta)[u"assinatura"]
        with io.open(os.path.join(d, u"final.mp4"), "wb") as f:
            f.write(b"video")
        self.assertNotEqual(C.estado_da_aba(self.pasta)[u"assinatura"], antes)

    def test_muda_quando_um_lote_novo_de_copy_entra(self):
        self.copys(1)
        antes = C.estado_da_aba(self.pasta)[u"assinatura"]
        self.copys(2)
        self.assertNotEqual(C.estado_da_aba(self.pasta)[u"assinatura"], antes)


class TestDuasAssinaturas(Base):
    u"""Copy e video mudam a tela de jeitos diferentes, entao sao duas assinaturas.

    O bloco das copys o navegador troca sozinho, porque e texto e nao tem formulario dentro. A secao
    dos videos tem player, formulario de trocar take e de trocar legenda: trocar aquilo por fetch e
    risco sem ganho, entao ali o navegador so avisa que ha coisa nova. Com uma assinatura so, o aviso
    de video apareceria toda vez que uma copy ficasse pronta."""

    def test_copy_pronta_mexe_so_na_assinatura_das_copys(self):
        a = C.estado_da_aba(self.pasta)[u"assinaturas"]
        self.copys(1)
        b = C.estado_da_aba(self.pasta)[u"assinaturas"]
        self.assertNotEqual(b[u"copys"], a[u"copys"])
        self.assertEqual(b[u"videos"], a[u"videos"])

    def test_video_pronto_mexe_so_na_assinatura_dos_videos(self):
        self.copys(1)
        a = C.estado_da_aba(self.pasta)[u"assinaturas"]
        d = os.path.join(self.pasta, u"Criativos", u"01-um")
        os.makedirs(d)
        with io.open(os.path.join(d, u"final.mp4"), "wb") as f:
            f.write(b"video")
        b = C.estado_da_aba(self.pasta)[u"assinaturas"]
        self.assertNotEqual(b[u"videos"], a[u"videos"])
        self.assertEqual(b[u"copys"], a[u"copys"])


class TestSemNada(Base):
    def test_oferta_sem_criativo_nenhum_responde_vazio_sem_quebrar(self):
        e = C.estado_da_aba(self.pasta)
        self.assertEqual(e[u"tickets"], [])
        self.assertFalse(e[u"rodando"])
        self.assertTrue(u"assinatura" in e)


if __name__ == "__main__":
    unittest.main()
