# -*- coding: utf-8 -*-
u"""A previa do Banco de UGC: a miniatura e o video leve que o operador olha antes de escolher a boca.

Hoje a lista do painel diz o nome do arquivo, a cena, a duracao e a resolucao, e nada da pessoa. A
duracao e a resolucao ja estao ali por medicao (26 dos 50 tem menos de 59,5 s e 14 dos 50 sao
404x720): a previa e a continuacao disso, para a escolha errada aparecer na hora e nao como ticket
falhado meia hora depois.

Esta suite nunca toca /home/agentes/ofertas: o banco de cada classe nasce num tempfile.mkdtemp() e
os videos sao gerados na hora pelo proprio ffmpeg (-f lavfi -i testsrc), nunca copiados do banco
real (mesmo padrao do tests/test_proxies.py e do tests/test_banco_ugc.py).
"""
from __future__ import unicode_literals
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import banco_ugc as B
from construcao import criativos as C
from construcao import previa_ugc as PU


def _video(caminho, largura, altura, dur=2, cor="testsrc"):
    d = os.path.dirname(caminho)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    cmd = [C.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-y",
           "-f", "lavfi", "-i", "%s=size=%dx%d:rate=10:duration=%s" % (cor, largura, altura, dur),
           "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", caminho]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode:
        raise AssertionError("ffmpeg do teste falhou: %s" % (p.stderr or b"")[-400:])


def _dimensoes(caminho):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height", "-of", "default=nw=1:nk=1", caminho],
                       capture_output=True, text=True)
    vals = [v for v in (p.stdout or "").split() if v]
    return int(vals[0]), int(vals[1])


def _arquivos(pasta):
    out = []
    for raiz, _, arqs in os.walk(pasta):
        for a in arqs:
            out.append(os.path.relpath(os.path.join(raiz, a), pasta).replace(os.sep, "/"))
    return sorted(out)


class Base(unittest.TestCase):
    u"""Banco sintetico so desta classe. `config.OFERTAS_DIR` e lido no import do motor.config, por
    isso o atributo do modulo e trocado e nao o os.environ (mesma razao do tests/test_banco_ugc.py)."""
    PASTA = u"04 - JALECO E SAUDE"

    def setUp(self):
        self._orig = B.config.OFERTAS_DIR
        B.config.OFERTAS_DIR = tempfile.mkdtemp()
        self._tmp = B.config.OFERTAS_DIR

    def tearDown(self):
        B.config.OFERTAS_DIR = self._orig
        shutil.rmtree(self._tmp, ignore_errors=True)

    def banco(self, arquivos=None):
        u"""Cria o banco com os .mp4 de verdade (minusculos) e devolve a raiz."""
        arquivos = arquivos or {u"saude-f-30-02.mp4": (1080, 1920), u"rua-m-40-04-fiverr.mp4": (404, 720)}
        for nome, (w, h) in sorted(arquivos.items()):
            _video(os.path.join(B.raiz(), self.PASTA, nome), w, h)
        B.inventario()   # o _banco.json e do banco, nao da previa: a tela ja o escreveu antes do botao
        return B.raiz()

    def quebrado(self, nome=u"casa-f-40-18.mp4"):
        u"""Um arquivo com o nome do esquema e bytes que nao sao video nenhum."""
        d = os.path.join(B.raiz(), self.PASTA)
        if not os.path.isdir(d):
            os.makedirs(d)
        with io.open(os.path.join(d, nome), "wb") as f:
            f.write(b"isto nao e um mp4" * 40)
        return nome


class TestPlano(Base):
    def test_plano_nao_gera_nada(self):
        u"""`plano` e leitura pura: nem a pasta _previa/ ele cria."""
        raiz = self.banco()
        antes = _arquivos(raiz)
        p = PU.plano()
        self.assertEqual(len(p[u"gerar"]), 4)      # dois itens por UGC: miniatura e video leve
        self.assertEqual(_arquivos(raiz), antes)
        self.assertFalse(os.path.isdir(PU.pasta()))

    def test_plano_mantem_o_que_ja_foi_gerado(self):
        self.banco()
        PU.gerar()
        p = PU.plano()
        self.assertEqual(p[u"gerar"], [])
        self.assertEqual(len(p[u"manter"]), 4)


class TestGerar(Base):
    def test_gera_miniatura_e_video_leve_para_cada_um(self):
        self.banco()
        r = PU.gerar()
        self.assertEqual(r[u"falhas"], [])
        for nome in (u"saude-f-30-02", u"rua-m-40-04-fiverr"):
            for ext in (u".jpg", u".mp4"):
                alvo = os.path.join(PU.pasta(), nome + ext)
                self.assertTrue(os.path.isfile(alvo), alvo)
                self.assertTrue(os.path.getsize(alvo) > 0, alvo)
        self.assertEqual(len(r[u"gerados"]), 4)

    def test_o_video_leve_e_mudo_e_h264_yuv420p(self):
        self.banco({u"saude-f-30-02.mp4": (1080, 1920)})
        PU.gerar()
        p = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams",
                            os.path.join(PU.pasta(), u"saude-f-30-02.mp4")],
                           capture_output=True, text=True)
        fluxos = json.loads(p.stdout or "{}").get("streams", [])
        self.assertEqual([f["codec_type"] for f in fluxos], ["video"])   # mudo: nenhum fluxo de audio
        self.assertEqual(fluxos[0]["codec_name"], "h264")
        self.assertEqual(fluxos[0]["pix_fmt"], "yuv420p")

    def test_gerar_duas_vezes_nao_refaz_nada(self):
        u"""A geracao dos 50 reais custa minutos: abrir a tela e clicar de novo nao pode recomecar."""
        self.banco()
        PU.gerar()
        r = PU.gerar()
        self.assertEqual(r[u"gerados"], [])
        self.assertEqual(len(r[u"mantidos"]), 4)

    def test_ugc_novo_entra_sem_refazer_os_outros(self):
        self.banco({u"saude-f-30-02.mp4": (1080, 1920)})
        PU.gerar()
        _video(os.path.join(B.raiz(), self.PASTA, u"casa-f-40-18.mp4"), 720, 1280)
        r = PU.gerar()
        self.assertEqual(sorted(r[u"gerados"]), [u"casa-f-40-18.jpg", u"casa-f-40-18.mp4"])
        self.assertEqual(sorted(r[u"mantidos"]), [u"saude-f-30-02.jpg", u"saude-f-30-02.mp4"])

    def test_arquivo_trocado_no_mesmo_nome_e_refeito(self):
        u"""O operador corta um UGC e sobe por cima com o mesmo nome: a previa velha mostraria uma
        pessoa que nao esta mais la."""
        self.banco({u"saude-f-30-02.mp4": (1080, 1920)})
        PU.gerar()
        _video(os.path.join(B.raiz(), self.PASTA, u"saude-f-30-02.mp4"), 540, 960, dur=3)
        r = PU.gerar()
        self.assertEqual(sorted(r[u"gerados"]), [u"saude-f-30-02.jpg", u"saude-f-30-02.mp4"])
        self.assertEqual(r[u"mantidos"], [])

    def test_a_proporcao_original_e_preservada(self):
        u"""Diferente do proxy de take, aqui NAO entra a cadeia de enquadramento do render: e a
        proporcao que decide se o UGC serve de anuncio, e um 404x720 tem de parecer o que e."""
        self.banco({u"saude-f-30-02.mp4": (1080, 1920), u"rua-m-40-04-fiverr.mp4": (404, 720)})
        PU.gerar()
        for nome, (w, h) in ((u"saude-f-30-02", (1080, 1920)), (u"rua-m-40-04-fiverr", (404, 720))):
            lw, lh = _dimensoes(os.path.join(PU.pasta(), nome + u".mp4"))
            self.assertAlmostEqual(lw / float(lh), w / float(h), delta=0.02,
                                   msg=u"%s saiu %dx%d" % (nome, lw, lh))

    def test_o_horizontal_nao_e_normalizado_para_a_tela_do_programa(self):
        u"""A cadeia FIT do render (scale com force_original_aspect_ratio + pad) faria o horizontal
        sair com a largura do vertical, de tarja a tarja, exatamente a mentira que esta previa nao
        pode contar: o operador escolhe o UGC pela proporcao."""
        self.banco({u"saude-f-30-02.mp4": (1080, 1920), u"trab-m-adulto-09.mp4": (640, 360)})
        PU.gerar()
        vert = _dimensoes(os.path.join(PU.pasta(), u"saude-f-30-02.mp4"))
        horiz = _dimensoes(os.path.join(PU.pasta(), u"trab-m-adulto-09.mp4"))
        self.assertEqual(horiz, (640, 360))
        self.assertTrue(horiz[0] > vert[0] * 2, u"vertical %dx%d, horizontal %dx%d" % (vert + horiz))

    def test_quem_nao_decodifica_vira_falha_registrada(self):
        u"""Um UGC quebrado nao pode derrubar o lote e deixar a pasta pela metade sem dizer quem foi."""
        self.banco({u"saude-f-30-02.mp4": (1080, 1920)})
        ruim = self.quebrado()
        r = PU.gerar()
        self.assertTrue(os.path.isfile(os.path.join(PU.pasta(), u"saude-f-30-02.mp4")))
        quebrados = [f[u"arquivo"] for f in r[u"falhas"]]
        self.assertIn(os.path.splitext(ruim)[0] + u".mp4", quebrados)
        with io.open(os.path.join(PU.pasta(), PU.INDICE), encoding="utf-8") as f:
            ind = json.load(f)
        self.assertTrue(ind[u"falhas"])
        self.assertNotIn(os.path.splitext(ruim)[0] + u".mp4", ind[u"itens"])

    def test_a_falha_nao_impede_a_proxima_rodada(self):
        self.banco({u"saude-f-30-02.mp4": (1080, 1920)})
        self.quebrado()
        PU.gerar()
        r = PU.gerar()
        self.assertEqual(sorted(r[u"mantidos"]), [u"saude-f-30-02.jpg", u"saude-f-30-02.mp4"])
        self.assertTrue(r[u"falhas"])


class TestCaminhoELimpar(Base):
    def test_o_caminho_do_item_e_relativo_as_ofertas(self):
        u"""E o que a rota /arq/ quer: ela serve qualquer arquivo sob OFERTAS_DIR."""
        c = PU.caminhos(u"saude-f-30-02.mp4")
        self.assertEqual(c[u"miniatura"], u"Banco de UGC/_previa/saude-f-30-02.jpg")
        self.assertEqual(c[u"video"], u"Banco de UGC/_previa/saude-f-30-02.mp4")

    def test_disponiveis_so_traz_quem_tem_os_dois_arquivos(self):
        self.banco({u"saude-f-30-02.mp4": (1080, 1920)})
        self.assertEqual(PU.disponiveis(), {})
        PU.gerar()
        self.assertEqual(list(PU.disponiveis()), [u"saude-f-30-02.mp4"])
        os.remove(os.path.join(PU.pasta(), u"saude-f-30-02.mp4"))
        self.assertEqual(PU.disponiveis(), {})

    def test_limpar_apaga_so_a_pasta_de_previa(self):
        raiz = self.banco()
        PU.gerar()
        self.assertTrue(os.path.isdir(PU.pasta()))
        PU.limpar()
        self.assertFalse(os.path.exists(PU.pasta()))
        self.assertEqual(_arquivos(raiz),
                         [u"%s/rua-m-40-04-fiverr.mp4" % self.PASTA,
                          u"%s/saude-f-30-02.mp4" % self.PASTA, u"_banco.json"])

    def test_a_pasta_de_previa_nao_entra_no_inventario_do_banco(self):
        u"""A previa mora DENTRO do banco e guarda os arquivos com o mesmo nome dos UGC: sem o
        _varrer pular as pastas com sublinhado, cada UGC aparecia duas vezes na lista do painel, uma
        delas apontando para a propria previa, e gerar() ficava refazendo os dois para sempre."""
        self.banco({u"saude-f-30-02.mp4": (1080, 1920)})
        PU.gerar()
        self.assertEqual(list(B.inventario(forcar=True)), [u"saude-f-30-02.mp4"])


class TestTela(unittest.TestCase):
    u"""A lista do painel: a miniatura de quem tem, o marcador de quem nao tem, e nada do que ja
    estava la pode sumir."""
    UGC = [{u"arquivo": u"saude-f-30-02.mp4", u"cena": u"saude", u"sexo": u"f", u"faixa": u"30",
            u"largura": 1080, u"altura": 1920, u"duracao": 60.0, u"caminho": u"/x/a.mp4"},
           {u"arquivo": u"rua-m-40-04-fiverr.mp4", u"cena": u"rua", u"sexo": u"m", u"faixa": u"40",
            u"largura": 404, u"altura": 720, u"duracao": 31.2, u"caminho": u"/x/b.mp4"}]

    def setUp(self):
        from painel import tela_criativos as T
        self.T = T
        self._listar, self._disp, self._plano = T.B.listar, T.PU.disponiveis, T.PU.plano
        T.B.listar = lambda **k: [dict(u) for u in self.UGC]
        T.PU.disponiveis = lambda: {u"saude-f-30-02.mp4": T.PU.caminhos(u"saude-f-30-02.mp4")}
        T.PU.plano = lambda: {u"gerar": [1, 2], u"manter": [], u"faltam": []}

    def tearDown(self):
        self.T.B.listar, self.T.PU.disponiveis, self.T.PU.plano = self._listar, self._disp, self._plano

    def html(self):
        return self.T._bloco_ugc({})

    def test_mostra_a_miniatura_de_quem_tem(self):
        h = self.html()
        self.assertIn(u"/arq/Banco%20de%20UGC/_previa/saude-f-30-02.jpg", h)

    def test_mostra_o_marcador_de_quem_nao_tem_sem_quebrar(self):
        h = self.html()
        self.assertIn(u'class="mini vazia"', h)
        self.assertIn(u"rua-m-40-04-fiverr.mp4", h)
        self.assertEqual(h.count(u'class="mini vazia"'), 1)

    def test_o_video_leve_nao_carrega_antes_do_mouse_chegar(self):
        u"""50 videos baixando de uma vez travam a pagina: o src entra no mouseenter."""
        h = self.html()
        self.assertIn(u'preload="none"', h)
        tag = h.split(u"<video", 1)[1].split(u">", 1)[0]
        self.assertIn(u'data-src="/arq/Banco%20de%20UGC/_previa/saude-f-30-02.mp4"', tag)
        self.assertNotIn(u' src=', tag)

    def test_o_radio_os_dados_e_a_marca_de_baixa_continuam_na_linha(self):
        u"""Cada coisa dali tem uma razao medida: sem o form= a escolha nao sai da tela, sem o
        data-seg o filtro da narracao nao esconde o curto, sem o data-cena o filtro de cena nao
        filtra e sem a classe baixa os 404x720 passam por bons."""
        h = self.html()
        self.assertIn(u'name="ugc" form="fNovo"', h)
        self.assertIn(u'data-cena="saude"', h)
        self.assertIn(u'data-seg="60"', h)
        self.assertIn(u'class="ugc baixa"', h)
        self.assertIn(u"404x720", h)

    def test_tem_o_botao_que_dispara_a_geracao(self):
        u"""A geracao leva minutos: ela nao pode rodar dentro da requisicao que o navegador espera."""
        h = self.html()
        self.assertIn(u'value="ugc_previa"', h)
        self.assertIn(u"2", h.split(u'value="ugc_previa"', 1)[1][:200])   # quantos faltam

    def test_o_css_e_o_js_da_aba_conhecem_a_previa(self):
        for pedaco in (u".ugc .mini", u".mini.vazia", u"ugcTocar"):
            self.assertIn(pedaco, self.T.CSS)


class TestAcaoDoPainel(unittest.TestCase):
    u"""O POST do botao, como o navegador manda. Sem a acao na lista ACOES_CRIATIVOS o botao
    existiria, o POST sairia, nada executaria e o operador seria mandado para outra aba (foi o que o
    servidor.py aprendeu em 07/10/2026 com uma acao que entrou em nenhuma das duas listas)."""
    TID = u"constr-77-previa"

    def setUp(self):
        from painel import servidor as S
        self.S = S
        self.fila = tempfile.mkdtemp()
        self.ofertas = tempfile.mkdtemp()
        self._cfg = (C.config.FILA_DIR, C.config.OFERTAS_DIR)
        C.config.FILA_DIR, C.config.OFERTAS_DIR = self.fila, self.ofertas
        os.makedirs(os.path.join(self.ofertas, u"CONSTRUCAO", u"77-previa"))
        with io.open(os.path.join(self.fila, self.TID + u".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"id": self.TID, u"oferta": u"CONSTRUCAO/77-previa",
                                u"fluxo": u"construir-oferta", u"estado": u"em_andamento",
                                u"entrada": {u"titulo": u"Oferta de prova da prévia"}}))
        self._disparar = PU.disparar

    def tearDown(self):
        PU.disparar = self._disparar
        C.config.FILA_DIR, C.config.OFERTAS_DIR = self._cfg

    def test_a_acao_esta_na_lista_da_aba(self):
        self.assertIn(u"ugc_previa", self.S.ACOES_CRIATIVOS)

    def test_o_post_dispara_a_geracao_e_volta_na_hora(self):
        chamadas = []
        PU.disparar = lambda: (chamadas.append(1), ({u"faltam": 7}, None))[1]
        form = {u"id": [self.TID], u"acao": [u"ugc_previa"]}
        self.assertIsNone(self.S.acao(form))
        self.assertEqual(len(chamadas), 1)
        self.assertIn(u"7", form[u"_aviso"][0])

    def test_a_recusa_do_modulo_chega_inteira_na_tela(self):
        PU.disparar = lambda: (None, u"as prévias do banco já estão sendo geradas: espere terminar")
        erro = self.S.acao({u"id": [self.TID], u"acao": [u"ugc_previa"]})
        self.assertIn(u"já estão sendo geradas", erro)


if __name__ == "__main__":
    unittest.main()
