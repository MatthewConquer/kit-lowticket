# -*- coding: utf-8 -*-
u"""As regras do passo de lip sync, e o caminho de sucesso inteiro com um driver de mentira.

Abrir o Chromium custa segundos e uma vaga do semáforo. Recusar o par depois disso seria desperdício
visível no painel, e o operador só descobriria o motivo lendo log. Por isso tudo que dá para recusar
é recusado antes.
"""
import io
import json
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import criativo_passo as P


class TestConferirPar(unittest.TestCase):
    def test_par_que_serve_nao_tem_queixa(self):
        self.assertEqual(P.conferir_par(60.0, 42.3), u"")

    def test_ugc_curto_demais_diz_os_dois_numeros(self):
        u"""26 dos 50 UGC têm menos de 59,5 s: isso acontece na primeira semana de uso."""
        q = P.conferir_par(21.6, 40.0)
        self.assertIn(u"21,6", q)
        self.assertIn(u"40,0", q)

    def test_empate_passa(self):
        self.assertEqual(P.conferir_par(42.0, 42.0), u"")

    def test_tolera_meio_quadro(self):
        self.assertEqual(P.conferir_par(59.98, 60.0), u"")

    def test_audio_acima_do_teto_do_app(self):
        q = P.conferir_par(300.0, 190.0)
        self.assertIn(u"180", q)

    def test_audio_sem_duracao_e_recusa_e_nao_aprovacao(self):
        u"""ffprobe devolve 0.0 para arquivo truncado ou sem stream. Com 0, tanto o teto de 180 s
        quanto a regra do UGC curto ficariam sem efeito, e o passo abriria o navegador à toa."""
        self.assertNotEqual(P.conferir_par(60.0, 0.0), u"")

    def test_ugc_sem_duracao_tambem_e_recusa(self):
        self.assertNotEqual(P.conferir_par(0.0, 30.0), u"")


class TestNomeDoJob(unittest.TestCase):
    def test_junta_oferta_criativo_e_tentativa(self):
        n = P.nome_do_job(u"/ofertas/CONSTRUCAO/05-diagnosticos",
                          u"/ofertas/CONSTRUCAO/05-diagnosticos/Criativos/03-mix-hook", 1)
        self.assertEqual(n, u"ugc-05-diagnosticos-03-mix-hook-t1.mp3")

    def test_dois_criativos_da_mesma_oferta_nao_colidem(self):
        a = P.nome_do_job(u"/o/05-x", u"/o/05-x/Criativos/03-um", 1)
        b = P.nome_do_job(u"/o/05-x", u"/o/05-x/Criativos/04-outro", 1)
        self.assertNotEqual(a, b)

    def test_duas_ofertas_com_o_mesmo_criativo_nao_colidem(self):
        a = P.nome_do_job(u"/o/05-x", u"/o/05-x/Criativos/03-um", 1)
        b = P.nome_do_job(u"/o/11-y", u"/o/11-y/Criativos/03-um", 1)
        self.assertNotEqual(a, b)

    def test_duas_tentativas_do_mesmo_criativo_nao_colidem(self):
        u"""O que protege a retomada: com nome repetido, a primeira volta do laço acha o cartão PRONTO
        da tentativa anterior e baixa a narração velha, sem erro nenhum."""
        a = P.nome_do_job(u"/o/05-x", u"/o/05-x/Criativos/03-um", 1)
        b = P.nome_do_job(u"/o/05-x", u"/o/05-x/Criativos/03-um", 2)
        self.assertNotEqual(a, b)


class BaseDoPasso(unittest.TestCase):
    def setUp(self):
        self.od = tempfile.mkdtemp()
        self.cd = os.path.join(self.od, u"Criativos", u"03-teste")
        os.makedirs(self.cd)
        self.ugc = os.path.join(self.od, u"saude-f-30-02.mp4")
        with io.open(self.ugc, "w", encoding="utf-8") as f:
            f.write(u"")
        self.abriu = []
        self.originais = (P.D.Driver, P.B.achar, P._dur, P.B._medir, P.sh)
        P.D.Driver = lambda *a, **k: self.abriu.append(1)
        P.B.achar = lambda nome: ({u"caminho": self.ugc, u"duracao": 60.0}
                                  if nome == u"saude-f-30-02.mp4" else None)
        P._dur = lambda caminho: 30.0
        P.B._medir = lambda caminho: (810, 1440, 29.9)

    def tearDown(self):
        P.D.Driver, P.B.achar, P._dur, P.B._medir, P.sh = self.originais

    def _meta(self, **campos):
        with io.open(os.path.join(self.cd, u"meta.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(campos, ensure_ascii=False))

    def _narracao(self):
        with io.open(os.path.join(self.cd, u"narracao_limpa.wav"), "w", encoding="utf-8") as f:
            f.write(u"x")

    def _json_do_passo(self):
        with io.open(os.path.join(self.cd, u"_lipsync.json"), encoding="utf-8") as f:
            return json.load(f)


class TestPassoRecusaAntesDoNavegador(BaseDoPasso):
    u"""Cada recusa tem de acontecer pelo SEU motivo, com o banco respondendo normalmente.

    Sem o banco fingido, todos estes testes passariam por "UGC fora do banco", e o dia em que a regra
    de duração quebrasse ninguém saberia.
    """
    def test_sem_campo_ugc_no_meta(self):
        self._meta(nome=u"teste")
        self._narracao()
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        self.assertEqual(self.abriu, [])

    def test_ugc_que_sumiu_do_banco(self):
        self._meta(ugc=u"saude-f-30-99.mp4")
        self._narracao()
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        self.assertEqual(self.abriu, [])

    def test_sem_narracao_limpa(self):
        self._meta(ugc=u"saude-f-30-02.mp4")
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        self.assertEqual(self.abriu, [])

    def test_ugc_curto_demais_nao_chega_a_abrir_o_navegador(self):
        P.B.achar = lambda nome: {u"caminho": self.ugc, u"duracao": 21.6}
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        self.assertEqual(self.abriu, [])

    def test_narracao_acima_do_teto_nao_chega_a_abrir_o_navegador(self):
        P._dur = lambda caminho: 190.0
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        self.assertEqual(self.abriu, [])

    def test_ugc_pronto_nao_refaz(self):
        self._meta(ugc=u"saude-f-30-02.mp4")
        with io.open(os.path.join(self.cd, u"ugc.mp4"), "w", encoding="utf-8") as f:
            f.write(u"x")
        self.assertEqual(P.p_lipsync(self.od, self.cd), 0)
        self.assertEqual(self.abriu, [])


class DriverFalso(object):
    u"""O driver do DreamFace sem DreamFace: grava o que recebeu e escreve um arquivo no destino."""
    ultimo = None

    def __init__(self, perfil, registro=None):
        self.perfil = perfil
        self.registro = registro if registro is not None else []
        self.fechou, self.foto = False, None
        self.video = self.audio = self.nome = None
        DriverFalso.ultimo = self

    def abrir(self):
        self.registro.append({u"acao": u"abrir"})
        return self

    def enviar(self, video, audio):
        self.video, self.audio = video, audio
        return self

    def gerar(self):
        return self

    def esperar(self, nome, timeout=900):
        self.nome = nome
        return u"https://exemplo/assinada.mp4"

    def baixar(self, url, destino):
        with io.open(destino, "w", encoding="utf-8") as f:
            f.write(u"video bruto")
        return destino

    def foto_da_falha(self, caminho):
        self.foto = caminho

    def fechar(self):
        self.fechou = True


class TestCaminhoDeSucesso(BaseDoPasso):
    u"""O trecho que nenhum teste cobria, e onde moram quatro defeitos de uma vez: sobra de lixo,
    finally que esconde exceção, json sem a resolução, e saída parcial que a retomada aceita."""
    def setUp(self):
        BaseDoPasso.setUp(self)
        P.D.Driver = DriverFalso
        self.comandos = []

        def sh_falso(*cmd):
            self.comandos.append(cmd)
            with io.open(cmd[-1], "w", encoding="utf-8") as f:
                f.write(u"saida")
            return 0
        P.sh = sh_falso
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()

    def test_entrega_o_ugc_mp4(self):
        self.assertEqual(P.p_lipsync(self.od, self.cd), 0)
        self.assertTrue(os.path.exists(os.path.join(self.cd, u"ugc.mp4")))

    def test_o_audio_do_mp4_final_e_o_nosso_wav(self):
        u"""Do MP4 deles vem só o vídeo. O áudio é o wav de onde saíram os tempos da legenda."""
        P.p_lipsync(self.od, self.cd)
        mux = self.comandos[-1]
        self.assertIn(u"-c:v", mux)
        self.assertEqual(mux[mux.index(u"-c:v") + 1], u"copy")
        self.assertIn(os.path.join(self.cd, u"narracao_limpa.wav"), mux)
        self.assertEqual(mux[mux.index(u"-map") + 1], u"0:v:0")

    def test_nao_deixa_lixo_na_pasta(self):
        P.p_lipsync(self.od, self.cd)
        sobrou = [f for f in os.listdir(self.cd) if f.startswith(u"_ugc_bruto") or f.endswith(u".mp3")]
        self.assertEqual(sobrou, [])

    def test_fecha_o_navegador(self):
        u"""Chromium de perfil persistente que fica vivo come RAM dos 7 GB e prende o lock do perfil."""
        P.p_lipsync(self.od, self.cd)
        self.assertTrue(DriverFalso.ultimo.fechou)

    def test_o_json_guarda_a_resolucao_que_saiu(self):
        u"""O plano e o spec justificam não reescalonar dizendo que a resolução fica registrada aqui.
        É o dado de que o agente auditor precisa."""
        P.p_lipsync(self.od, self.cd)
        d = self._json_do_passo()
        self.assertEqual(d[u"largura"], 810)
        self.assertEqual(d[u"altura"], 1440)

    def test_o_json_guarda_o_ugc_e_o_job(self):
        P.p_lipsync(self.od, self.cd)
        d = self._json_do_passo()
        self.assertEqual(d[u"ugc"], u"saude-f-30-02.mp4")
        self.assertIn(u"-t1.mp3", d[u"job"])

    def test_a_segunda_tentativa_usa_outro_nome_de_job(self):
        u"""Primeira tentativa falhou e deixou o _lipsync.json. A retomada não pode repetir o nome,
        senão acha o cartão pronto da tentativa anterior e baixa a narração velha."""
        P.p_lipsync(self.od, self.cd)
        primeiro = self._json_do_passo()[u"job"]
        os.remove(os.path.join(self.cd, u"ugc.mp4"))
        P.p_lipsync(self.od, self.cd)
        self.assertNotEqual(self._json_do_passo()[u"job"], primeiro)


class TestMuxQueFalha(BaseDoPasso):
    def setUp(self):
        BaseDoPasso.setUp(self)
        P.D.Driver = DriverFalso
        self.chamadas = []

        def sh_falso(*cmd):
            self.chamadas.append(cmd)
            with io.open(cmd[-1], "w", encoding="utf-8") as f:
                f.write(u"pedaco")
            return 0 if len(self.chamadas) == 1 else 1   # o mp3 passa, o mux falha
        P.sh = sh_falso
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()

    def test_nao_deixa_ugc_mp4_pela_metade(self):
        u"""ffmpeg com -y já escreveu cabeçalho quando falha no meio. Se o arquivo parcial ficar, a
        retomada diz 'ugc.mp4 já existe' e o ENTREGA.md aponta para um MP4 corrompido."""
        self.assertNotEqual(P.p_lipsync(self.od, self.cd), 0)
        self.assertFalse(os.path.exists(os.path.join(self.cd, u"ugc.mp4")))


class TestSessaoExpiradaNoMeio(BaseDoPasso):
    def setUp(self):
        BaseDoPasso.setUp(self)

        class DriverQueExpira(DriverFalso):
            def abrir(self):
                raise P.D.SessaoExpirada(u"sem sessão (parou em /auth)")
        P.D.Driver = DriverQueExpira
        P.sh = lambda *cmd: (io.open(cmd[-1], "w", encoding="utf-8").close(), 0)[1]
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()

    def test_falha_fecha_o_navegador_e_nao_deixa_o_mp3(self):
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        self.assertTrue(DriverFalso.ultimo.fechou)
        sobrou = [f for f in os.listdir(self.cd) if f.endswith(u".mp3")]
        self.assertEqual(sobrou, [])


class TestRegistrado(unittest.TestCase):
    def test_lipsync_esta_entre_os_passos_pesados(self):
        u"""Chromium e ffmpeg nos mesmos 7 GB: sem o semáforo, dois tickets derrubam o painel."""
        self.assertIn(u"lipsync", P.PASSOS)
        self.assertIn(u"lipsync", P.PESADOS)

    def test_o_dreamface_tem_vaga_propria_e_nao_de_uma_so(self):
        u"""PESADOS limita a 3 passos de midia, nao a 1 lip sync, e a vaga do DreamFace parou
        de ser 1: medido em 18/11, dois Chromium no MESMO perfil abriram juntos, os dois
        logados, e a conta aceita trabalhos concorrentes."""
        self.assertEqual(P.VAGAS_DREAMFACE, 3)


class TestRetomada(BaseDoPasso):
    u"""A falha silenciosa mais cara deste passo.

    Dois cartões com o MESMO nome em /creation e a primeira volta do laço de espera acha o cartão
    PRONTO da tentativa ANTERIOR: o passo baixa o vídeo da narração velha, muxa o wav novo por cima e
    devolve 0. Nada no log, nada no painel, um criativo com a boca de outro texto.
    """
    def setUp(self):
        BaseDoPasso.setUp(self)
        P.D.Driver = DriverFalso

        def sh_falso(*cmd):
            with io.open(cmd[-1], "w", encoding="utf-8") as f:
                f.write(u"saida")
            return 0
        P.sh = sh_falso
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()

    def _diario_anterior(self, tentativa):
        u"""O que uma tentativa que falhou deixa no disco."""
        with io.open(os.path.join(self.cd, u"_lipsync.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"ugc": u"saude-f-30-02.mp4",
                                u"job": u"ugc-x-y-t%d.mp3" % tentativa,
                                u"tentativa": tentativa, u"largura": 0, u"altura": 0,
                                u"erro": u"caiu antes", u"passos": []}, ensure_ascii=False))

    def test_com_diario_anterior_a_tentativa_sobe(self):
        self._diario_anterior(1)
        self.assertEqual(P.p_lipsync(self.od, self.cd), 0)
        self.assertEqual(self._json_do_passo()[u"tentativa"], 2)

    def test_com_diario_anterior_o_nome_do_job_muda(self):
        self._diario_anterior(1)
        P.p_lipsync(self.od, self.cd)
        self.assertTrue(self._json_do_passo()[u"job"].endswith(u"-t2.mp3"))

    def test_o_nome_que_vai_ao_SITE_e_o_da_tentativa_nova(self):
        u"""O diário dizer t2 não basta: quem acha o cartão é o nome que foi ao site. Se o passo
        anotasse t2 e mandasse t1, a falha silenciosa continuaria inteira."""
        self._diario_anterior(1)
        P.p_lipsync(self.od, self.cd)
        self.assertTrue(DriverFalso.ultimo.nome.endswith(u"-t2.mp3"))
        self.assertEqual(os.path.basename(DriverFalso.ultimo.audio), DriverFalso.ultimo.nome)

    def test_a_terceira_tentativa_tambem_sobe(self):
        self._diario_anterior(2)
        P.p_lipsync(self.od, self.cd)
        self.assertTrue(DriverFalso.ultimo.nome.endswith(u"-t3.mp3"))

    def test_diario_quebrado_nao_trava_a_retomada(self):
        u"""O _lipsync.json pode estar pela metade (a máquina caiu gravando). Travar aqui deixaria o
        ticket preso para sempre; o certo é começar do t1."""
        with io.open(os.path.join(self.cd, u"_lipsync.json"), "w", encoding="utf-8") as f:
            f.write(u'{"tentativa": "duas"')
        P.p_lipsync(self.od, self.cd)
        self.assertTrue(DriverFalso.ultimo.nome.endswith(u"-t1.mp3"))

    def test_recusa_nao_queima_numero_de_tentativa(self):
        u"""Uma recusa de par não abre o navegador nem cria cartão. Se ela subisse o contador, o
        número do diário pararia de contar tentativas de verdade."""
        P._dur = lambda caminho: 190.0
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        P._dur = lambda caminho: 30.0
        P.p_lipsync(self.od, self.cd)
        self.assertTrue(DriverFalso.ultimo.nome.endswith(u"-t1.mp3"))


class TestAudioRemontado(BaseDoPasso):
    u"""O áudio entregue é SEMPRE o nosso narracao_limpa.wav.

    O DreamFace devolve o MP4 com o áudio recodificado por eles. Usar aquele áudio desloca os tempos
    das palavras de transcricao.json, que é de onde saem as legendas e os cortes: a legenda anda
    sozinha no vídeo entregue.
    """
    def setUp(self):
        BaseDoPasso.setUp(self)
        P.D.Driver = DriverFalso
        self.comandos = []

        def sh_falso(*cmd):
            self.comandos.append(cmd)
            with io.open(cmd[-1], "w", encoding="utf-8") as f:
                f.write(u"saida")
            return 0
        P.sh = sh_falso
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()

    def _mux(self):
        P.p_lipsync(self.od, self.cd)
        return self.comandos[-1]

    def test_entra_o_video_deles_e_o_nosso_wav_nessa_ordem(self):
        mux = self._mux()
        entradas = [mux[i + 1] for i, a in enumerate(mux) if a == u"-i"]
        self.assertEqual(entradas, [os.path.join(self.cd, u"_ugc_bruto.mp4"),
                                    os.path.join(self.cd, u"narracao_limpa.wav")])

    def test_mapeia_video_da_entrada_0_e_audio_da_entrada_1(self):
        u"""Sem os dois -map o ffmpeg escolhe uma trilha por conta e pode entregar o áudio deles."""
        mux = self._mux()
        mapas = [mux[i + 1] for i, a in enumerate(mux) if a == u"-map"]
        self.assertEqual(mapas, [u"0:v:0", u"1:a:0"])

    def test_o_mp3_que_dirigiu_a_boca_nao_entra_no_mux(self):
        u"""O mp3 é só o que o site precisa para mover a boca: é o wav recomprimido e não serve de
        master."""
        mux = self._mux()
        self.assertEqual([a for a in mux if a.endswith(u".mp3")], [])

    def test_nao_reescalona_o_video(self):
        u"""A resolução de saída é a do UGC. Reescalonar aqui custaria um encode e amassaria a
        imagem; o registro da resolução no _lipsync.json é o que torna isso auditável."""
        mux = self._mux()
        for proibido in (u"-vf", u"-s", u"-filter:v", u"-filter_complex"):
            self.assertNotIn(proibido, mux)
        self.assertIn(u"-c:v", mux)
        self.assertEqual(mux[mux.index(u"-c:v") + 1], u"copy")


class TestMuxQueFalhaLimpaTudo(BaseDoPasso):
    u"""ffmpeg que morre no meio deixa um MP4 com cabeçalho e sem o resto."""
    def setUp(self):
        BaseDoPasso.setUp(self)
        P.D.Driver = DriverFalso
        self.chamadas = []

        def sh_falso(*cmd):
            self.chamadas.append(cmd)
            with io.open(cmd[-1], "w", encoding="utf-8") as f:
                f.write(u"pedaco")
            return 0 if len(self.chamadas) == 1 else 1
        P.sh = sh_falso
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()

    def test_apaga_a_saida_parcial(self):
        self.assertNotEqual(P.p_lipsync(self.od, self.cd), 0)
        self.assertFalse(os.path.exists(os.path.join(self.cd, u"ugc.mp4")))

    def test_apaga_o_bruto_e_o_mp3(self):
        u"""Lixo que fica faz a retomada medir e muxar sobras de outra tentativa."""
        P.p_lipsync(self.od, self.cd)
        sobrou = [f for f in os.listdir(self.cd)
                  if f.startswith(u"_ugc_bruto") or f.endswith(u".mp3")]
        self.assertEqual(sobrou, [])

    def test_grava_o_diario_com_a_razao(self):
        P.p_lipsync(self.od, self.cd)
        self.assertNotEqual(self._json_do_passo()[u"erro"], u"")


class TestResolucaoRegistrada(BaseDoPasso):
    u"""608x1080 entrou e 608x1080 saiu, medido em 16/11. O número vem do ARQUIVO ENTREGUE."""
    def setUp(self):
        BaseDoPasso.setUp(self)
        P.D.Driver = DriverFalso
        # o banco sabe outra resolução de propósito: anotar a do banco em vez da do arquivo entregue
        # é exatamente o defeito que esconderia um reescalonamento do site
        P.B.achar = lambda nome: {u"caminho": self.ugc, u"duracao": 60.0,
                                  u"largura": 404, u"altura": 720}
        P.B._medir = lambda caminho: (608, 1080, 41.2)

        def sh_falso(*cmd):
            with io.open(cmd[-1], "w", encoding="utf-8") as f:
                f.write(u"saida")
            return 0
        P.sh = sh_falso
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()

    def test_guarda_a_resolucao_do_arquivo_entregue(self):
        self.assertEqual(P.p_lipsync(self.od, self.cd), 0)
        d = self._json_do_passo()
        self.assertEqual((d[u"largura"], d[u"altura"]), (608, 1080))

    def test_mede_o_ugc_mp4_e_nao_o_bruto(self):
        medidos = []
        P.B._medir = lambda caminho: (medidos.append(caminho), (608, 1080, 41.2))[1]
        P.p_lipsync(self.od, self.cd)
        self.assertEqual(medidos, [os.path.join(self.cd, u"ugc.mp4")])


class TestTrabalhoBloqueado(BaseDoPasso):
    u"""O site barra o cartão pela checagem de conteúdo dele.

    Não é sessão e não é seletor: relogar pelo VNC não resolve nada. O que resolve é trocar o UGC (ou
    a narração) e retomar, e a mensagem tem de dizer isso, senão o operador gasta a madrugada no VNC.
    """
    def setUp(self):
        BaseDoPasso.setUp(self)
        # o driver é de outro agente e pode ainda não exportar a exceção. O teste usa a classe REAL
        # quando ela existe e uma igual enquanto não existe, para passar a valer sozinho no dia em
        # que o driver chegar.
        self.injetada = not hasattr(P.D, u"TrabalhoBloqueado")
        if self.injetada:
            class TrabalhoBloqueado(Exception):
                pass
            P.D.TrabalhoBloqueado = TrabalhoBloqueado

        class DriverQueBloqueia(DriverFalso):
            def esperar(self, nome, timeout=900):
                self.nome = nome
                raise P.D.TrabalhoBloqueado(u"cartão bloqueado pela checagem de conteúdo")
        P.D.Driver = DriverQueBloqueia
        P.sh = lambda *cmd: (io.open(cmd[-1], "w", encoding="utf-8").close(), 0)[1]
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()

    def tearDown(self):
        if self.injetada:
            delattr(P.D, u"TrabalhoBloqueado")
        BaseDoPasso.tearDown(self)

    def test_falha_com_1(self):
        u"""O motor não tem pausa por código de saída: agente.py trata todo rc != 0 como falhou."""
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)

    def test_nao_e_tratado_como_falha_generica(self):
        u"""Antes do except próprio isto caía no Exception e dizia 'lip sync falhou', que manda o
        operador procurar seletor quebrado."""
        P.p_lipsync(self.od, self.cd)
        self.assertNotIn(u"lip sync falhou", self._json_do_passo()[u"erro"])

    def test_a_mensagem_manda_trocar_o_ugc(self):
        P.p_lipsync(self.od, self.cd)
        erro = self._json_do_passo()[u"erro"].lower()
        self.assertIn(u"ugc", erro)
        self.assertIn(u"troque", erro)
        self.assertIn(u"retome", erro)

    def test_a_mensagem_nao_manda_relogar_nem_olhar_seletor(self):
        P.p_lipsync(self.od, self.cd)
        erro = self._json_do_passo()[u"erro"].lower()
        for enganosa in (u"sess", u"seletor", u"captcha", u"vnc"):
            self.assertNotIn(enganosa, erro)

    def test_grava_o_diario_com_o_ugc_e_o_job(self):
        P.p_lipsync(self.od, self.cd)
        d = self._json_do_passo()
        self.assertEqual(d[u"ugc"], u"saude-f-30-02.mp4")
        self.assertIn(u"-t1.mp3", d[u"job"])

    def test_limpa_os_arquivos_pela_metade(self):
        P.p_lipsync(self.od, self.cd)
        sobrou = [f for f in os.listdir(self.cd)
                  if f.startswith(u"_ugc_bruto") or f.endswith(u".mp3")]
        self.assertEqual(sobrou, [])
        self.assertFalse(os.path.exists(os.path.join(self.cd, u"ugc.mp4")))

    def test_fecha_o_navegador(self):
        P.p_lipsync(self.od, self.cd)
        self.assertTrue(DriverFalso.ultimo.fechou)

    def test_a_retomada_depois_do_bloqueio_usa_outro_job(self):
        u"""O operador troca o UGC no meta.json e manda retomar: cartão novo, nome novo."""
        P.p_lipsync(self.od, self.cd)
        P.p_lipsync(self.od, self.cd)
        self.assertTrue(DriverFalso.ultimo.nome.endswith(u"-t2.mp3"))


class TestDiarioEmTodaFalha(BaseDoPasso):
    u"""Sem _lipsync.json, a retomada lê o diário de OUTRA tentativa e acredita nele."""
    def setUp(self):
        BaseDoPasso.setUp(self)
        P.D.Driver = DriverFalso
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()
        P.sh = lambda *cmd: (io.open(cmd[-1], "w", encoding="utf-8").close(), 0)[1]

    def _erro(self):
        with io.open(os.path.join(self.cd, u"_lipsync.json"), encoding="utf-8") as f:
            return json.load(f)[u"erro"]

    def test_meta_sem_campo_ugc(self):
        self._meta(nome=u"teste")
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        self.assertNotEqual(self._erro(), u"")

    def test_ugc_fora_do_banco(self):
        self._meta(ugc=u"saude-f-30-99.mp4")
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        self.assertIn(u"saude-f-30-99.mp4", self._erro())

    def test_sem_narracao_limpa(self):
        os.remove(os.path.join(self.cd, u"narracao_limpa.wav"))
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        self.assertIn(u"narracao_limpa.wav", self._erro())

    def test_par_recusado_grava_os_dois_numeros(self):
        P.B.achar = lambda nome: {u"caminho": self.ugc, u"duracao": 21.6}
        P._dur = lambda caminho: 40.0
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        erro = self._erro()
        self.assertIn(u"21,6", erro)
        self.assertIn(u"40,0", erro)

    def test_mp3_que_nao_sai_grava_e_limpa(self):
        P.sh = lambda *cmd: 1
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        self.assertNotEqual(self._erro(), u"")
        sobrou = [f for f in os.listdir(self.cd) if f.endswith(u".mp3")]
        self.assertEqual(sobrou, [])

    def test_sessao_expirada_grava_o_diario(self):
        class DriverQueExpira(DriverFalso):
            def abrir(self):
                raise P.D.SessaoExpirada(u"sem sessão (parou em /auth)")
        P.D.Driver = DriverQueExpira
        P.sh = lambda *cmd: (io.open(cmd[-1], "w", encoding="utf-8").close(), 0)[1]
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        self.assertIn(u"SESS", self._erro().upper())


class TestQueixaDoParDizOsDoisNumeros(unittest.TestCase):
    u"""O operador decide com os dois números na frente: o que ele tem e o que o passo exige. Queixa
    que diz só o limite ("passa do teto") faz voltar ao terminal para medir o arquivo."""
    def test_teto_diz_a_narracao_e_o_limite(self):
        q = P.conferir_par(300.0, 190.0)
        self.assertIn(u"190", q)
        self.assertIn(u"180", q)

    def test_ugc_curto_diz_o_video_e_a_narracao(self):
        q = P.conferir_par(21.6, 40.0)
        self.assertIn(u"21,6", q)
        self.assertIn(u"40,0", q)

    def test_sem_medida_diz_os_dois_numeros(self):
        q = P.conferir_par(60.0, 0.0)
        self.assertIn(u"60", q)
        self.assertIn(u"0", q)


class TestSemAExcecaoNoDriver(BaseDoPasso):
    u"""O driver e de outro agente: D.TrabalhoBloqueado pode nao existir ainda.

    O passo resolve a classe do bloqueio na hora da excecao, com guarda. Se ele a resolvesse no
    import, ou sem guarda, o modulo inteiro quebraria enquanto a excecao nao chegasse, e com ele os
    outros sete passos do criativo. E uma falha qualquer tem de continuar caindo no tratamento
    generico em vez de virar AttributeError.
    """
    def setUp(self):
        BaseDoPasso.setUp(self)
        self.tinha = getattr(P.D, u"TrabalhoBloqueado", None)
        if self.tinha is not None:
            delattr(P.D, u"TrabalhoBloqueado")

        class DriverQueQuebra(DriverFalso):
            def esperar(self, nome, timeout=900):
                raise RuntimeError(u"o seletor do cartao nao achou nada")
        P.D.Driver = DriverQueQuebra
        P.sh = lambda *cmd: (io.open(cmd[-1], "w", encoding="utf-8").close(), 0)[1]
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()

    def tearDown(self):
        if self.tinha is not None:
            P.D.TrabalhoBloqueado = self.tinha
        BaseDoPasso.tearDown(self)

    def test_falha_qualquer_continua_tratada(self):
        self.assertEqual(P.p_lipsync(self.od, self.cd), 1)
        self.assertIn(u"lip sync falhou", self._json_do_passo()[u"erro"])

    def test_limpa_e_fecha_mesmo_assim(self):
        P.p_lipsync(self.od, self.cd)
        self.assertTrue(DriverFalso.ultimo.fechou)
        sobrou = [f for f in os.listdir(self.cd)
                  if f.startswith(u"_ugc_bruto") or f.endswith(u".mp3")]
        self.assertEqual(sobrou, [])

class TestOMasterChegaInteiro(BaseDoPasso):
    u"""Medido em 18/11, na rodada nascida do painel: o wav tinha 6,880 s e o audio entregue
    ficou com 6,757 s. O video que o DreamFace devolve sai uns 0,1 s mais curto que o audio que
    mandamos, e o -shortest corta essa sobra DO NOSSO MASTER. A regra 5 do design diz o
    contrario, e diz por que: os tempos da legenda saem desse mesmo arquivo, entao 100 ms de
    corte sao 100 ms de legenda apontando para depois do fim do audio."""
    def _rodar(self):
        self.comandos = []

        def sh_falso(*cmd):
            self.comandos.append(list(cmd))
            io.open(cmd[-1], "w", encoding="utf-8").close()
            return 0

        P.sh = sh_falso
        P.D.Driver = DriverFalso
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()
        self.assertEqual(P.p_lipsync(self.od, self.cd), 0)
        return [c for c in self.comandos if c and c[0] == u"ffmpeg"]

    def test_o_mux_nao_usa_shortest(self):
        mux = [c for c in self._rodar() if u"-map" in c][-1]
        self.assertNotIn(u"-shortest", mux)

    def test_o_mux_continua_mapeando_o_video_deles_e_o_nosso_audio(self):
        u"""Tirar o -shortest nao pode levar embora o que a regra 5 exige de verdade."""
        mux = [c for c in self._rodar() if u"-map" in c][-1]
        self.assertIn(u"0:v:0", mux)
        self.assertIn(u"1:a:0", mux)
        self.assertIn(u"copy", mux)

    def test_a_razao_esta_escrita_no_codigo(self):
        u"""Sem o porque escrito, a primeira limpeza de codigo poe o -shortest de volta."""
        with io.open(P.__file__.replace(u".pyc", u".py"), encoding="utf-8") as f:
            txt = f.read()
        self.assertIn(u"shortest", txt)


class TestEntregaDoFluxoDeUgc(unittest.TestCase):
    u"""Medido em 18/11: a linha do ENTREGA.md saiu "Criativos/06-ugc-pelo-painel/final.mp4
    (0.0 s)". O fluxo de UGC nao tem passo de renderizacao nem de validacao, entao final.mp4 e
    _qa.json nao existem: o operador clica numa linha que aponta para nada e le uma duracao que
    nao e de arquivo nenhum."""
    def setUp(self):
        self.od = tempfile.mkdtemp()
        self.cd = os.path.join(self.od, u"Criativos", u"06-ugc")
        os.makedirs(self.cd)
        self.dur = P._dur
        P._dur = lambda caminho: 6.88

    def tearDown(self):
        P._dur = self.dur

    def _meta(self, **campos):
        with io.open(os.path.join(self.cd, u"meta.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(campos, ensure_ascii=False))

    def _arquivo(self, nome):
        with io.open(os.path.join(self.cd, nome), "w", encoding="utf-8") as f:
            f.write(u"x")

    def _qa(self, **campos):
        with io.open(os.path.join(self.cd, u"_qa.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(campos, ensure_ascii=False))

    def _linha(self):
        self.assertEqual(P.p_entrega(self.od, self.cd), 0)
        with io.open(os.path.join(self.od, u"ENTREGA.md"), encoding="utf-8") as f:
            return f.read().strip().splitlines()[-1]

    def test_aponta_para_o_ugc_mp4_quando_e_o_que_existe(self):
        self._meta(nome=u"ugc pelo painel")
        self._arquivo(u"ugc.mp4")
        self.assertIn(u"/ugc.mp4", self._linha())

    def test_nao_aponta_para_um_final_mp4_que_nao_existe(self):
        self._meta(nome=u"ugc pelo painel")
        self._arquivo(u"ugc.mp4")
        self.assertNotIn(u"final.mp4", self._linha())

    def test_a_duracao_vem_do_arquivo_quando_nao_houve_qa(self):
        self._meta(nome=u"ugc pelo painel")
        self._arquivo(u"ugc.mp4")
        self.assertIn(u"6.9 s", self._linha())

    def test_o_fluxo_de_takes_continua_apontando_para_o_final_mp4(self):
        u"""A correcao nao pode trocar o nome do arquivo de quem renderiza de verdade."""
        self._meta(nome=u"criativo de takes")
        self._arquivo(u"final.mp4")
        self._qa(duracao=15.0)
        linha = self._linha()
        self.assertIn(u"/final.mp4", linha)
        self.assertIn(u"15.0 s", linha)

    def test_o_qa_tem_precedencia_sobre_a_medida_do_arquivo(self):
        u"""Quem passou pelo QA tem a duracao conferida la; medir de novo e trocar o certo pelo
        parecido."""
        self._meta(nome=u"criativo de takes")
        self._arquivo(u"final.mp4")
        self._qa(duracao=15.0)
        self.assertNotIn(u"6.9 s", self._linha())

    def test_sem_arquivo_nenhum_a_linha_ainda_sai(self):
        u"""O passo nao pode explodir: o ENTREGA.md e o que o operador le para saber o que houve."""
        self._meta(nome=u"criativo sem nada")
        self.assertIn(u"criativo sem nada", self._linha())

class TestFotoDaFalhaVelha(BaseDoPasso):
    u"""Medido em 18/11: a tentativa 2 falhou e deixou _lipsync-falha.png; a tentativa 3 deu certo
    e a foto continuou la, ao lado de um ugc.mp4 bom. Quem abre a pasta le uma falha que nao
    existe mais, e o diario diz erro vazio: duas fontes contando historias diferentes."""
    def setUp(self):
        BaseDoPasso.setUp(self)
        P.D.Driver = DriverFalso
        P.sh = lambda *cmd: (io.open(cmd[-1], "w", encoding="utf-8").close(), 0)[1]
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()
        self.foto = os.path.join(self.cd, u"_lipsync-falha.png")
        with io.open(self.foto, "w", encoding="utf-8") as f:
            f.write(u"foto da tentativa que falhou")

    def test_a_volta_que_da_certo_apaga_a_foto_velha(self):
        self.assertEqual(P.p_lipsync(self.od, self.cd), 0)
        self.assertFalse(os.path.exists(self.foto))

    def test_a_volta_que_falha_mantem_a_foto_da_vez(self):
        u"""Apagar a foto da falha DESTA volta seria jogar fora a unica pista que ela deixa."""
        P.sh = lambda *cmd: 1
        self.assertNotEqual(P.p_lipsync(self.od, self.cd), 0)
        self.assertTrue(os.path.exists(self.foto))


class TestPerfilPorVaga(unittest.TestCase):
    u"""Um diretorio de perfil de navegador por vaga do semaforo.

    Dois Chromium no mesmo perfil ABREM (medido em 18/11, os dois logados, os dois leram a
    pagina), e e isso que derrubou o VAGAS_DREAMFACE = 1. Mas duas escritas no mesmo perfil
    persistente podem corromper a sessao com o tempo, e um diretorio por vaga custa nada.
    """
    def test_a_vaga_zero_usa_o_perfil_que_existe_hoje(self):
        u"""O /home/agentes/.dreamface-perfil ja esta logado: a primeira vaga nunca precisa de
        nada, e e por isso que o sufixo comeca na vaga 1."""
        self.assertEqual(P.perfil_da_vaga(0), P.PERFIL_DREAMFACE)
        self.assertEqual(P.perfil_da_vaga(0), u"/home/agentes/.dreamface-perfil")

    def test_a_vaga_n_tem_perfil_diferente_da_vaga_m(self):
        perfis = [P.perfil_da_vaga(i) for i in range(3)]
        self.assertEqual(len(set(perfis)), 3)

    def test_o_perfil_da_vaga_nasce_do_perfil_base(self):
        self.assertTrue(P.perfil_da_vaga(2).startswith(P.PERFIL_DREAMFACE))
        self.assertTrue(P.perfil_da_vaga(2).endswith(u"-2"))

    def test_perfil_que_nao_existe_vira_queixa_com_o_caminho(self):
        u"""O agente nao loga sozinho: a falha diz QUAL diretorio precisa de login pelo VNC."""
        q = P.queixa_do_perfil(u"/home/agentes/.dreamface-perfil-9", 9)
        self.assertIn(u"/home/agentes/.dreamface-perfil-9", q)
        self.assertIn(u"logue", q.lower())

    def test_a_vaga_zero_nao_e_conferida(self):
        u"""A vaga 0 nunca reclama de perfil: o diretorio dela e o do operador, e quem decide se
        a sessao dele caiu e o driver, com a SessaoExpirada."""
        self.assertEqual(P.queixa_do_perfil(u"/perfil/que/nao/existe", 0), u"")

    def test_perfil_que_existe_nao_tem_queixa(self):
        self.assertEqual(P.queixa_do_perfil(tempfile.mkdtemp(), 1), u"")

    def test_o_indice_sai_do_arquivo_da_vaga(self):
        u"""O semaforo nomeia as vagas vaga-0, vaga-1, ...: e dai que sai o perfil."""
        class VagaFalsa(object):
            lock = u"/logs/semaforos/dreamface/vaga-2"
        self.assertEqual(P.indice_da_vaga(VagaFalsa()), 2)

    def test_vaga_sem_lock_cai_na_zero(self):
        u"""Nunca deve acontecer, e se acontecer o perfil certo e o que esta logado."""
        class VagaSemLock(object):
            lock = None
        self.assertEqual(P.indice_da_vaga(VagaSemLock()), 0)

    def test_as_vagas_vem_do_ambiente(self):
        u"""O teto mora no ambiente (agentes.env) porque quem mede a conta do DreamFace e o
        operador, nao o codigo."""
        import importlib
        velho = os.environ.get("VAGAS_DREAMFACE")
        self.addCleanup(lambda: (os.environ.__setitem__("VAGAS_DREAMFACE", velho)
                                 if velho is not None else os.environ.pop("VAGAS_DREAMFACE", None),
                                 importlib.reload(P)))
        os.environ["VAGAS_DREAMFACE"] = "7"
        importlib.reload(P)
        self.assertEqual(P.VAGAS_DREAMFACE, 7)


class TestOPerfilChegaNoDriver(BaseDoPasso):
    u"""A ligacao que importa: a vaga que o semaforo deu decide o perfil que o Chromium abre."""
    def setUp(self):
        BaseDoPasso.setUp(self)
        P.D.Driver = DriverFalso
        P.sh = lambda *cmd: (io.open(cmd[-1], "w", encoding="utf-8").close(), 0)[1]
        self._meta(ugc=u"saude-f-30-02.mp4")
        self._narracao()

    def test_o_driver_abre_no_perfil_da_vaga(self):
        self.assertEqual(P.p_lipsync(self.od, self.cd), 0)
        self.assertEqual(DriverFalso.ultimo.perfil, P.perfil_da_vaga(0))


if __name__ == "__main__":
    unittest.main()
