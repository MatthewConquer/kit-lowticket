# -*- coding: utf-8 -*-
"""A trava contra modelagem por recorte, no passo modelar do avaliar-concepcao.

O operador, em 07/11/2026, olhando a concepção dos Guias de Poda: "nós ENFRAQUECEMOS a oferta. A
oferta original já atende a todos os públicos, as nossas modelagens pegavam um recorte menor do
mesmo, não existe vantagem aqui".

A regra que a skill tier-de-persona já tinha e não estava sendo cumprida: TROQUE O VALOR DO SLOT da
headline, nunca acrescente um qualificador ao público. Pomar virou Apiário porque o valor do slot
"ofício" trocou. Poda virou "para produtores de viveiro" porque alguém grudou uma locução no fim e
chamou de modelagem: sai o mesmo produto para um quarto do público.

As duas fixtures são reais, tiradas de modelagens.json que o sistema gerou:
    RUIM  NN-guias-visuais-de-poda-enxertia-e-muda-, do lote 2026-11-05
    BOM   NN-colmeias-latam, que virou flores, poda e enxertia
"""
import io, json, os, subprocess, sys, tempfile, unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from garimpo import conferir_modelagens as C


def persona(n, headline, **kw):
    """Uma persona completa; os testes trocam só o que estão medindo."""
    base = {"n": n, "rank": "A%d" % n, "nome": "N%d" % n, "headline": headline,
            "quem_compra": "quem compra", "volume": "1 milhão [aproximado]", "dor": "a dor",
            "traducao_mecanismo": "o mecanismo", "bonus_natural": "um bônus",
            "ajuste_linguagem": "a linguagem", "ponto_fraco": "o ponto fraco", "vantagem": "a vantagem",
            "slot": "objeto", "valor_original": "colmeias", "valor_novo": "macieiras",
            "o_que_muda_no_entregavel": "as 120 fichas mudam de fruteira: sintomas, mudas e épocas de macieira"}
    base.update(kw)
    return base


# ---- as duas fixtures reais ----
PODA = [persona(1, u"GUIAS VISUAIS DE PODA, ENXERTIA E MUDAS PARA REVISAR ÉPOCAS, CORTES E CALDAS SEM CONFUSÃO NA SAFRA DE VERÃO E DE OUTONO",
                slot=u"público", valor_original=u"produtores de pomar", valor_novo=u"produtores de horta"),
       persona(2, u"GUIAS VISUAIS DE PODA, ENXERTIA E MUDAS PARA REVISAR ÉPOCAS, CORTES E CALDAS SEM CONFUSÃO NA SAFRA DE INVERNO",
                slot=u"público", valor_original=u"produtores de pomar", valor_novo=u"produtores de viveiro"),
       persona(3, u"GUIAS VISUAIS DE PODA, ENXERTIA E MUDAS PARA REVISAR ÉPOCAS, CORTES E CALDAS SEM CONFUSÃO NA SAFRA DA GEADA",
                slot=u"público", valor_original=u"produtores de pomar", valor_novo=u"viveiristas"),
       persona(4, u"GUIAS VISUAIS DE PODA, ENXERTIA E MUDAS PARA REVISAR ÉPOCAS, CORTES E CALDAS SEM CONFUSÃO NA SAFRA DO VIVEIRO",
                slot=u"público", valor_original=u"produtores de pomar", valor_novo=u"podadores de quintal")]

COLMEIAS = [persona(1, u"+120 fichas de diagnóstico de macieiras por sintoma para acertar a muda certa antes de trocar",
                 valor_novo=u"macieiras", o_que_muda_no_entregavel=u"as 120 fichas trocam de fruteira: outros sintomas, outras mudas"),
         persona(2, u"+120 fichas de diagnóstico de videiras por sintoma para acertar a muda certa antes de trocar",
                 valor_novo=u"videiras", o_que_muda_no_entregavel=u"as fichas viram videira e parreira: poda verde, esporão, raleio"),
         persona(3, u"+120 fichas de diagnóstico de figueiras por sintoma para acertar a muda certa antes de trocar",
                 valor_novo=u"figueiras", o_que_muda_no_entregavel=u"as fichas viram figueira: broto, estaca, caldas, rega")]


class TestOsDoisCasosReais(unittest.TestCase):
    def test_a_poda_e_reprovada(self):
        """O caso que motivou a trava: quatro recortes do mesmo público."""
        self.assertTrue(C.conferir(PODA))

    def test_as_colmeias_passam(self):
        """O caso bom: o valor do slot troca de verdade, e o conteúdo da ficha muda com ele."""
        self.assertEqual([], C.conferir(COLMEIAS))


class TestORabo(unittest.TestCase):
    """A assinatura do recorte: as headlines dividem o começo e mudam só o fim."""

    def test_prefixo_longo_entre_duas_reprova(self):
        m = C.conferir(PODA)
        self.assertTrue(any(u"começo" in x for x in m), m)

    def test_o_valor_trocando_no_meio_da_frase_nao_reprova(self):
        """Nas colmeias o prefixo comum é um terço da frase: é onde o valor do slot vive."""
        self.assertFalse(any(u"começo" in x for x in C.conferir(COLMEIAS)))

    def test_uma_persona_so_nao_tem_com_quem_dividir_prefixo(self):
        self.assertEqual([], C.conferir(COLMEIAS[:1]))


class TestOQualificador(unittest.TestCase):
    def test_valor_novo_igual_ao_original(self):
        m = C.conferir([persona(1, u"fichas de colmeias", valor_novo=u"colmeias")])
        self.assertTrue(any(u"mesmo valor" in x for x in m), m)

    def test_valor_novo_que_contem_o_original(self):
        """"colmeias" virando "colmeias de serra" é estreitar, não trocar."""
        m = C.conferir([persona(1, u"fichas de colmeias de serra", valor_novo=u"colmeias de serra")])
        self.assertTrue(any(u"qualificador" in x for x in m), m)


class TestOValorAntigoQueSobrou(unittest.TestCase):
    def test_a_headline_que_repete_o_assunto_do_original(self):
        """A poda honesta: declarando o assunto como slot, a headline nova ainda diz poda e enxertia."""
        m = C.conferir([persona(1, u"GUIAS VISUAIS DE PODA, ENXERTIA E MUDAS PARA A SAFRA DE INVERNO",
                                slot=u"assunto", valor_original=u"poda, enxertia e mudas de fruteira",
                                valor_novo=u"irrigação de pomar")])
        self.assertTrue(any(u"continua na headline" in x for x in m), m)

    def test_trocar_o_assunto_de_verdade_passa(self):
        m = C.conferir([persona(1, u"GUIAS VISUAIS DE IRRIGAÇÃO DE POMAR PARA FECHAR A LÂMINA DA SAFRA SEM ERRAR RATEIO",
                                slot=u"assunto", valor_original=u"poda, enxertia e mudas de fruteira",
                                valor_novo=u"irrigação de pomar",
                                o_que_muda_no_entregavel=u"as 69 guias viram irrigação: lâmina, turno de rega, gotão, pressão")])
        self.assertEqual([], m)


class TestADeclaracao(unittest.TestCase):
    def test_persona_sem_os_campos_novos(self):
        p = persona(1, u"fichas de macieiras")
        for k in ("slot", "valor_original", "valor_novo", "o_que_muda_no_entregavel"): p.pop(k)
        m = C.conferir([p])
        self.assertTrue(any(u"não declarou" in x for x in m), m)

    def test_o_que_muda_no_entregavel_vazio(self):
        m = C.conferir([persona(1, u"fichas de macieiras", o_que_muda_no_entregavel=u"")])
        self.assertTrue(any(u"não declarou" in x for x in m), m)

    def test_so_o_titulo_e_os_exemplos_nao_e_mudanca(self):
        """Se o entregável sai com as mesmas páginas, não houve modelagem.

        A afirmação é sobre comportamento, não sobre a redação da mensagem: ela reprova, e cita de
        volta o que a persona declarou, que é o que o agente precisa ler para consertar.
        """
        for texto in (u"o título e os exemplos", u"apenas a capa", u"só a linguagem e o nome"):
            m = C.conferir([persona(1, u"fichas de macieiras", o_que_muda_no_entregavel=texto)])
            self.assertTrue(any(texto in x for x in m), (texto, m))

    def test_mudanca_de_verdade_no_entregavel_passa(self):
        """A contraprova: sem ela, reprovar tudo passaria no teste de cima."""
        self.assertEqual([], C.conferir([persona(1, u"fichas de macieiras",
                                                 o_que_muda_no_entregavel=u"as 120 fichas trocam de fruteira: outros sintomas, outras mudas")]))


class TestALinhaDeComando(unittest.TestCase):
    """É assim que o motor chama: conferir do passo claude, pelo código de saída."""

    def escrever(self, personas, nome="modelagens.json"):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, nome), "w", encoding="utf-8") as f:
            json.dump(personas, f, ensure_ascii=False)
        return d

    def rodar(self, pasta):
        return subprocess.run([sys.executable, os.path.join(RAIZ, "garimpo", "conferir_modelagens.py"), pasta],
                              capture_output=True, text=True, encoding="utf-8")

    def test_caso_bom_sai_com_zero(self):
        r = self.rodar(self.escrever(COLMEIAS))
        self.assertEqual(0, r.returncode, r.stdout + r.stderr)

    def test_caso_ruim_sai_diferente_de_zero_e_diz_o_motivo(self):
        r = self.rodar(self.escrever(PODA))
        self.assertNotEqual(0, r.returncode)
        self.assertIn(u"recorte", (r.stdout + r.stderr).lower())

    def test_acha_o_arquivo_tambem_em_00_origem(self):
        """Na construção ele vive em 00-origem/; no garimpo, na raiz da pasta."""
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, "00-origem"))
        with open(os.path.join(d, "00-origem", "modelagens.json"), "w", encoding="utf-8") as f:
            json.dump(COLMEIAS, f, ensure_ascii=False)
        self.assertEqual(0, self.rodar(d).returncode)

    def test_sem_arquivo_reprova_em_vez_de_estourar(self):
        r = self.rodar(tempfile.mkdtemp())
        self.assertNotEqual(0, r.returncode)
        self.assertIn(u"modelagens.json", r.stdout + r.stderr)

    def test_zero_personas_reprova(self):
        """O passo tem que entregar alguma coisa, ou dizer no .md por que não entregou."""
        r = self.rodar(self.escrever([]))
        self.assertNotEqual(0, r.returncode)


class TestOCartaoDoPainel(unittest.TestCase):
    """A troca tem de aparecer onde o operador decide, senão ele só vê a headline, que é justamente
    o lugar onde o recorte se disfarça de modelagem."""

    def cartao(self, m):
        import os, tempfile
        for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"): os.environ.setdefault(k, tempfile.mkdtemp())
        from painel import telas
        return telas._persona({"id": "c1"}, m)

    def test_mostra_a_troca_do_slot(self):
        html = self.cartao(COLMEIAS[0])
        self.assertIn(u"<dt>Troca</dt>", html)
        self.assertIn(u"colmeias", html)
        self.assertIn(u"macieiras", html)

    def test_mostra_o_que_muda_no_entregavel(self):
        self.assertIn(u"Muda no entreg\u00e1vel", self.cartao(COLMEIAS[0]))

    def test_persona_antiga_sem_os_campos_nao_quebra(self):
        """As concepções que já estão no painel foram geradas antes da regra."""
        m = dict(COLMEIAS[0])
        for k in ("slot", "valor_original", "valor_novo", "o_que_muda_no_entregavel"): m.pop(k)
        html = self.cartao(m)
        self.assertNotIn(u"<dt>Troca</dt>", html)
        self.assertIn(u"Quem compra", html)


class TestRepublicarNaoPerdeAprovacao(unittest.TestCase):
    """Regerar as modelagens republica a concepção, e republicar apagava as aprovações.

    O publicar.py preservava decisao e ideias_descartadas e reescrevia o resto. A lista aprovacoes
    ficava de fora: numa concepção com duas personas aprovadas, a segunda sumia, porque o
    _aprovacoes do painel só reconstrói a que está em decisao.
    """
    def test_as_aprovacoes_sobrevivem(self):
        import re
        fonte = io.open(os.path.join(RAIZ, "painel", "publicar.py"), encoding="utf-8").read()
        trecho = fonte[fonte.index("antigo = ler_json"):fonte.index("io.open(arq,")]
        self.assertIn("aprovacoes", trecho)
        self.assertIn("decisao", trecho)
        self.assertIn("ideias_descartadas", trecho)


if __name__ == "__main__":
    unittest.main()
