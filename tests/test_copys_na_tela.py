# -*- coding: utf-8 -*-
u"""A lista de copys escritas, e o ritmo das seções da aba Criativos.

Por que existe (16/11/2026): fechada, cada copy era uma linha igual à outra, "Copy 1" a "Copy 5",
com o mesmo ícone repetido. Para escolher entre cinco era preciso abrir as cinco, e o aviso do
`conferir()` morava DENTRO do corpo fechado, então copy com problema parecia copy limpa. No lote real
da oferta das Cartilhas de Poda de Fruteiras a Copy 3 tem 647 palavras, mais de três minutos de narração
contra trinta segundos das irmãs, e daquela lista não dava para saber.

Agora a linha fechada responde as três perguntas que se faz ao olhar: o que ela diz (o gancho), quanto
dura (palavras e tempo) e se tem problema (o ponto).

O ritmo em palavras por segundo não é chute: foi medido em 16/11/2026 nos 24 criativos que tinham
copy e duração de MP4 em disco. Mediana 2,944; o mais lento 2,61 e o mais rápido 3,93.
"""
import io, os, shutil, sys, tempfile, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from construcao import copy_criativo as CC
from painel import tela_criativos as TC

LOTE = u"""# Copys de criativo 01: +100 Cartilhas de Poda de Fruteiras em Pomar Pequeno

Modo: Copy focando em produto. Pedido: 5 modelos, 5 copys.

## Copy 1

Que ideia brilhante, sério! Pegaram a tela do poda de formação e legendaram sinal por sinal. Fica
tudo ao lado de onde a sonda encosta no animal.

**Modelo:** 03-cantinho-do-estudante, oferta saudebem.exemplo.com

## Copy 2

Compre agora por R$ 47 e leve tudo.

**Modelo:** 28-obra-descomplicada, oferta mapa-visual-arquitetura
"""


class Ritmo(unittest.TestCase):
    def test_o_ritmo_e_o_medido_e_nao_um_numero_redondo(self):
        self.assertAlmostEqual(CC.RITMO, 2.94, places=2)

    def test_tamanho_devolve_palavras_e_segundos(self):
        pal, seg = CC.tamanho(u"uma duas três quatro cinco seis")
        self.assertEqual(pal, 6)
        self.assertAlmostEqual(seg, 6 / CC.RITMO, places=2)

    def test_copy_vazia_nao_quebra(self):
        self.assertEqual(CC.tamanho(u""), (0, 0.0))

    def test_relogio_em_segundos_ate_um_minuto(self):
        self.assertEqual(CC.relogio(40.2), u"40 s")

    def test_relogio_passa_a_minutos_depois_de_60(self):
        self.assertEqual(CC.relogio(194.0), u"3 m 14 s")

    def test_a_copy_de_647_palavras_aparece_em_minutos(self):
        u"""O caso real que a lista de hoje esconde."""
        pal, seg = CC.tamanho(u" ".join([u"palavra"] * 647))
        self.assertEqual(pal, 647)
        self.assertTrue(CC.relogio(seg).startswith(u"3 m"))


class Gancho(unittest.TestCase):
    def test_e_a_primeira_frase(self):
        g = CC.gancho(u"Madrugada de plantão, chega um cão. O oxigênio está ligado.")
        self.assertEqual(g, u"Madrugada de plantão, chega um cão.")

    def test_frase_comprida_e_cortada_com_reticencias(self):
        g = CC.gancho(u"a" * 200)
        self.assertTrue(len(g) <= 100)
        self.assertTrue(g.endswith(u"..."))

    def test_sem_ponto_final_devolve_o_que_tem(self):
        self.assertEqual(CC.gancho(u"sem ponto nenhum aqui"), u"sem ponto nenhum aqui")

    def test_vazio_nao_quebra(self):
        self.assertEqual(CC.gancho(u""), u"")


class Lista(unittest.TestCase):
    def setUp(self):
        self.od = tempfile.mkdtemp()
        d = os.path.join(self.od, "Criativos", "_copy")
        os.makedirs(d)
        with io.open(os.path.join(d, "copys-01.md"), "w", encoding="utf-8") as f:
            f.write(LOTE)

    def tearDown(self):
        shutil.rmtree(self.od, ignore_errors=True)

    def html(self):
        return TC._copys_escritas(self.od)

    def test_a_linha_fechada_traz_o_gancho(self):
        self.assertIn(u"Que ideia brilhante", self.html())

    def test_a_linha_fechada_traz_palavras_e_tempo(self):
        h = self.html()
        self.assertIn(u"pal", h)
        self.assertIn(u" s<", h + u"<")

    def test_a_copy_com_problema_ganha_o_ponto_na_linha_fechada(self):
        u"""A Copy 2 narra preço, que o conferir() reprova. Hoje isso só aparecia abrindo."""
        h = self.html()
        self.assertIn(u"pt av", h)

    def test_o_botao_usar_fica_na_propria_linha(self):
        u"""Escolher não pode exigir abrir."""
        h = self.html()
        i_linha = h.find(u"Que ideia brilhante")
        i_usar = h.find(u"usarCopy", i_linha)
        i_prox = h.find(u"Compre agora", i_linha)
        self.assertTrue(0 < i_usar < i_prox, u"o usar da Copy 1 tem de vir antes da Copy 2")

    def test_o_cabecalho_do_lote_nao_vira_copy(self):
        h = self.html()
        self.assertIn(u"sobre este lote", h)

    def test_sem_lote_nenhum_devolve_vazio(self):
        vazio = tempfile.mkdtemp()
        try:
            self.assertEqual(TC._copys_escritas(vazio), u"")
        finally:
            shutil.rmtree(vazio, ignore_errors=True)


class Secoes(unittest.TestCase):
    def test_a_secao_tem_titulo_contador_e_regua(self):
        h = TC._secao(u"<i></i>", u"Takes da oferta", 10)
        self.assertIn(u"Takes da oferta", h)
        self.assertIn(u">10<", h)
        self.assertIn(u"regua", h)

    def test_secao_sem_contador_nao_desenha_o_chip(self):
        h = TC._secao(u"<i></i>", u"Novo criativo", None)
        self.assertNotIn(u"conta", h)

    def test_contador_zero_aparece(self):
        u"""Zero take é informação, não ausência de informação."""
        self.assertIn(u">0<", TC._secao(u"<i></i>", u"Takes da oferta", 0))


class TemposDoTicket(unittest.TestCase):
    TK = {"historico": [
        {"nome": "inventario", "inicio": "2026-11-16 14:51:52", "fim": "2026-11-16 14:51:52", "ok": True},
        {"nome": "renderizar", "inicio": "2026-11-16 15:02:17", "fim": "2026-11-16 15:06:03", "ok": True},
        {"nome": "entrega", "inicio": "2026-11-16 15:06:12", "fim": "2026-11-16 15:06:12", "ok": True}]}

    def test_devolve_inicio_fim_e_minutos(self):
        ini, fim, mins = TC._tempos_do_ticket(self.TK)
        self.assertEqual(ini, u"14:51")
        self.assertEqual(fim, u"15:06")
        self.assertAlmostEqual(mins, 14.3, places=1)

    def test_ticket_sem_historico_nao_quebra(self):
        self.assertEqual(TC._tempos_do_ticket({}), (None, None, 0.0))

    def test_ticket_nenhum_nao_quebra(self):
        self.assertEqual(TC._tempos_do_ticket(None), (None, None, 0.0))

    def test_hora_estragada_no_historico_nao_derruba_a_aba(self):
        self.assertEqual(TC._tempos_do_ticket({"historico": [{"inicio": "ontem", "fim": "hoje"}]}),
                         (None, None, 0.0))


if __name__ == "__main__":
    unittest.main()
