# -*- coding: utf-8 -*-
u"""O que o driver do DreamFace decide sem navegador nenhum.

Três modos de falha conhecidos moram aqui: ler o título errado do cartão, pegar o cartão velho numa
retomada, e escrever arquivo numa página de login achando que é o formulário.

A partir de 17/11 mora aqui também o que foi medido contra o site vivo: os dois input[type=file] da
tela do avatar vêm em ORDEM INSTÁVEL (o que os separa é o accept), a aba Audio só está aberta quando
tem data-state="true", o UGC só acabou de processar quando existe um <video> na página, e o print de
falha não pode ser full_page porque redimensionar a viewport re-renderiza o app e perde o áudio.
"""
import os
import re
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import dreamface as D


class TestTituloDoCartao(unittest.TestCase):
    u"""O cartão em /creation não é só o título: o innerText traz rótulo, duração e botões junto.

    Casar o nome do áudio contra o texto INTEIRO não acha nada, e o passo ficaria esperando os 900 s
    em todo criativo. O título é a primeira linha não vazia, como o teste de 16/11 mostrou.
    """
    def test_pega_a_primeira_linha(self):
        self.assertEqual(D.titulo_do_cartao(u"ugc-05-03-t1.mp3\nVideo Lipsync\n00:42\nDownload"),
                         u"ugc-05-03-t1.mp3")

    def test_pula_linha_vazia_no_comeco(self):
        self.assertEqual(D.titulo_do_cartao(u"\n  \nugc-05-03-t1.mp3\n00:42"), u"ugc-05-03-t1.mp3")

    def test_texto_vazio_vira_vazio(self):
        self.assertEqual(D.titulo_do_cartao(u"   \n\n"), u"")


class TestEscolherCartao(unittest.TestCase):
    def test_acha_pelo_nome_do_audio(self):
        cartoes = [{u"titulo": u"outro.mp3", u"ordem": 0},
                   {u"titulo": u"ugc-05-03.mp3", u"ordem": 1}]
        self.assertEqual(D.escolher_cartao(cartoes, u"ugc-05-03.mp3")[u"ordem"], 1)

    def test_entre_iguais_pega_o_mais_novo(self):
        cartoes = [{u"titulo": u"ugc-05-03.mp3", u"ordem": 0},
                   {u"titulo": u"ugc-05-03.mp3", u"ordem": 7}]
        self.assertEqual(D.escolher_cartao(cartoes, u"ugc-05-03.mp3")[u"ordem"], 0)

    def test_sem_cartao_devolve_nada(self):
        self.assertIsNone(D.escolher_cartao([{u"titulo": u"outro.mp3", u"ordem": 0}], u"ugc-05-03.mp3"))

    def test_ignora_extensao_e_espaco(self):
        cartoes = [{u"titulo": u" ugc-05-03 ", u"ordem": 0}]
        self.assertIsNotNone(D.escolher_cartao(cartoes, u"ugc-05-03.mp3"))

    def test_nome_parecido_nao_serve(self):
        u"""ugc-05-03 e ugc-05-030 são trabalhos diferentes: casar por 'começa com' entregaria o errado."""
        cartoes = [{u"titulo": u"ugc-05-030.mp3", u"ordem": 0}]
        self.assertIsNone(D.escolher_cartao(cartoes, u"ugc-05-03.mp3"))

    def test_cartao_com_texto_inteiro_tambem_casa(self):
        u"""É o formato real de /creation, e o que fazia o passo nunca achar o próprio trabalho."""
        cartoes = [{u"titulo": D.titulo_do_cartao(u"ugc-05-03-t1.mp3\nVideo Lipsync\n00:42"), u"ordem": 0}]
        self.assertIsNotNone(D.escolher_cartao(cartoes, u"ugc-05-03-t1.mp3"))


class TestCaptcha(unittest.TestCase):
    u"""Captcha o agente não resolve. Sem detectar, ele segue clicando e espera 900 s por um cartão
    que nunca vem, e a queixa final manda o operador procurar seletor em vez de ir ao VNC."""
    def test_marca_de_captcha_vira_erro_proprio(self):
        with self.assertRaises(D.CaptchaNaFrente):
            D.conferir_captcha(u"Verify you are human")

    def test_recaptcha_tambem(self):
        with self.assertRaises(D.CaptchaNaFrente):
            D.conferir_captcha(u"algo antes\nrecaptcha\nalgo depois")

    def test_pagina_normal_passa(self):
        D.conferir_captcha(u"Generate avatar videos with just one photo")


class TestRegistro(unittest.TestCase):
    def test_guarda_o_que_fez_em_ordem(self):
        d = D.Driver.__new__(D.Driver)
        d.registro, d.inicio = [], 0.0
        d.registrar(u"abrir", url=u"/avatar")
        d.registrar(u"enviar", arquivo=u"x.mp4")
        self.assertEqual([l[u"acao"] for l in d.registro], [u"abrir", u"enviar"])
        self.assertEqual(d.registro[1][u"arquivo"], u"x.mp4")
        self.assertIn(u"segundos", d.registro[0])


DESLOGADO = (u"Upgrade Pro Home Canvas Agent Avatar Video Image All Tools Creations API "
             u"Log in / Sign up Generate avatar videos with just one photo Photos/Videos "
             u"Want Avatar to Say Text Audio Animate Effect Video Lipsync Resolution Generate")

LOGADO = (u"Upgrade Pro Home Canvas Agent Avatar Video Image All Tools Creations API 5 Pro "
          u"Generate avatar videos with just one photo Photos/Videos Want Avatar to Say "
          u"Text Audio Animate Effect Video Lipsync Resolution Generate")


class TestSessao(unittest.TestCase):
    u"""A barra lateral com "Creations" aparece para VISITANTE ANÔNIMO também.

    Medido em 16/11 no perfil recém-criado: a página devolve Home, Canvas, Creations, API e ainda
    "Log in / Sign up" junto. Usar "Creations" como marca de logado deu falso positivo e o script de
    login disse "sessão gravada" sem ninguém ter logado. A marca confiável é a do contrário.
    """
    def test_log_in_sign_up_na_pagina_e_sessao_caida(self):
        with self.assertRaises(D.SessaoExpirada):
            D.conferir_sessao(DESLOGADO, u"https://www.dreamfaceapp.com/avatar")

    def test_pagina_logada_passa(self):
        D.conferir_sessao(LOGADO, u"https://www.dreamfaceapp.com/avatar")

    def test_creations_sozinho_nao_prova_nada(self):
        u"""O erro exato de 16/11: a barra lateral existe nos dois estados."""
        self.assertIn(u"Creations", DESLOGADO)
        with self.assertRaises(D.SessaoExpirada):
            D.conferir_sessao(DESLOGADO, u"https://www.dreamfaceapp.com/avatar")

    def test_pagina_que_nem_carregou_nao_passa_por_logada(self):
        u"""Sem a marca da própria tela do avatar, ausência de "Log in" só diz que não há página."""
        with self.assertRaises(Exception):
            D.conferir_sessao(u"502 Bad Gateway", u"https://www.dreamfaceapp.com/avatar")

    def test_a_queixa_diz_onde_parou(self):
        u"""O operador precisa saber em que página caiu para decidir se reloga ou se o site mudou."""
        try:
            D.conferir_sessao(DESLOGADO, u"https://www.dreamfaceapp.com/avatar")
        except D.SessaoExpirada as ex:
            self.assertIn(u"/avatar", str(ex))

    def test_a_pagina_de_criacoes_nao_precisa_da_tela_do_avatar(self):
        u"""/creation é outra página e não tem Animate Effect. Exigir a marca ali faria o laço de
        espera morrer em toda volta."""
        D.conferir_sessao(u"My Creations Web Works App Works Recent 7 Days",
                          u"https://www.dreamfaceapp.com/creation", exigir_tela=False)

    def test_criacoes_deslogada_continua_sendo_sessao_caida(self):
        D.conferir_sessao  # usada abaixo
        with self.assertRaises(D.SessaoExpirada):
            D.conferir_sessao(u"My Creations Log in / Sign up",
                              u"https://www.dreamfaceapp.com/creation", exigir_tela=False)


class TestImportarNaoExigePlaywright(unittest.TestCase):
    def test_o_modulo_importa_sem_playwright_instalado(self):
        u"""Se o import do playwright fosse no topo, a suíte inteira passaria a exigi-lo instalado,
        porque criativo_passo importa este módulo."""
        import io
        with io.open(D.__file__, encoding="utf-8") as f:
            linhas = [l.strip() for l in f
                      if l.lstrip().startswith(u"from playwright") or l.lstrip().startswith(u"import playwright")]
        self.assertEqual(linhas, [u"from playwright.sync_api import sync_playwright"],
                         u"o import tem de existir, indentado dentro de abrir(), e em nenhum outro lugar")
        with io.open(D.__file__, encoding="utf-8") as f:
            topo = [l for l in f if l.startswith(u"from playwright") or l.startswith(u"import playwright")]
        self.assertEqual(topo, [])


# ---------------------------------------------------------------------------------------------
# O dublê da página. Os accept abaixo são os MEDIDOS no site vivo em 17/11, letra por letra, e o
# `locator` resolve de verdade o pedaço entre aspas do seletor de accept: é isso que prova que os
# seletores do driver separam os dois input[type=file] mesmo quando a ORDEM deles vira.
# ---------------------------------------------------------------------------------------------
ACCEPT_VIDEO = u"image/jpeg,image/png,image/jpg,.jpg,.jpeg,.png,video/*,.heic"
ACCEPT_AUDIO = u".mp3,.wav,.ogg,.aac,.flac,.webm,.mp4"

BANNER_DO_SITE = (u"Following a model upgrade, we've strengthened our content safety checks. "
                  u"You can appeal if your content has been blocked.")


class EntradaFalsa(object):
    def __init__(self, accept):
        self.accept, self.arquivos = accept, []

    def set_input_files(self, caminho):
        self.arquivos.append(caminho)


class AbaFalsa(object):
    def __init__(self, nome, obedece=True):
        self.nome, self.obedece = nome, obedece
        self.estado, self.cliques = u"false", 0

    def click(self):
        self.cliques += 1
        if self.obedece:
            self.estado = u"true"

    def get_attribute(self, atributo):
        return self.estado if atributo == u"data-state" else None


class BotaoFalso(object):
    def __init__(self, desabilitado=False):
        self.desabilitado, self.cliques = desabilitado, 0

    def is_disabled(self):
        return self.desabilitado

    def click(self):
        self.cliques += 1


class VideoFalso(object):
    def __init__(self, url=u"https://exemplo/assinada.mp4"):
        self.url = url

    def evaluate(self, _js):
        return self.url


class CartaoFalso(object):
    def __init__(self, texto):
        self.texto, self.cliques = texto, 0

    def click(self):
        self.cliques += 1


class ListaFalsa(object):
    def __init__(self, itens):
        self.itens = list(itens)

    @property
    def first(self):
        return self.itens[0]

    @property
    def last(self):
        return self.itens[-1]

    def nth(self, i):
        return self.itens[i]

    def count(self):
        return len(self.itens)

    def all_inner_texts(self):
        return [i.texto for i in self.itens]


class TecladoFalso(object):
    def __init__(self):
        self.teclas = []

    def press(self, tecla):
        self.teclas.append(tecla)


class RespostaFalsa(object):
    def __init__(self, url, status=200):
        self.url, self.status = url, status

class ConfirmacaoSempre(object):
    u"""A submissao confirmada, que e o caso normal do site."""
    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False

    @property
    def value(self):
        return RespostaFalsa(u"https://www.dreamfaceapp.com/dw-server/task/v2/submit", 200)

class PaginaFalsa(object):
    def __init__(self, entradas=None, abas=None, cartoes=None, videos=None,
                 video_depois_de=0, corpo=None, url=u"https://www.dreamfaceapp.com/avatar"):
        # ordem embaralhada de propósito: o áudio vem ANTES do vídeo, que é o caso que quebrava
        self.entradas = entradas if entradas is not None else [EntradaFalsa(ACCEPT_AUDIO),
                                                               EntradaFalsa(ACCEPT_VIDEO)]
        self.abas = abas if abas is not None else [AbaFalsa(u"Text"), AbaFalsa(u"Audio"),
                                                   AbaFalsa(u"Bulk Mode")]
        self.cartoes = list(cartoes or [])
        self.videos = list(videos or [])
        self.botao = BotaoFalso()
        self.video_depois_de = video_depois_de
        self.esperas = 0
        self.corpo = corpo if corpo is not None else LOGADO
        self.url = url
        self.visitas = []
        self.keyboard = TecladoFalso()

    def locator(self, seletor):
        if seletor.startswith(u"input[type=file]"):
            achado = re.search(r"accept\*='([^']+)'", seletor)
            if achado is None:
                raise AssertionError(u"o seletor de input tem de distinguir pelo accept: %s" % seletor)
            pedaco = achado.group(1)
            return ListaFalsa([e for e in self.entradas if pedaco in e.accept])
        if seletor.startswith(u"div[data-state]"):
            achado = re.search(r":text-is\('([^']+)'\)", seletor)
            if achado is None:
                raise AssertionError(u"o seletor da aba tem de casar o texto exato: %s" % seletor)
            return ListaFalsa([a for a in self.abas if a.nome == achado.group(1)])
        if seletor == u"video":
            return ListaFalsa(self.videos)
        if u"Generate" in seletor:
            return ListaFalsa([self.botao])
        if u"card" in seletor:
            return ListaFalsa(self.cartoes)
        raise AssertionError(u"seletor não previsto no dublê: %s" % seletor)

    def wait_for_timeout(self, _ms):
        self.esperas += 1
        if self.video_depois_de and self.esperas >= self.video_depois_de and not self.videos:
            self.videos.append(VideoFalso())

    def inner_text(self, _seletor):
        return self.corpo

    def goto(self, url, **_k):
        self.visitas.append(url)
        self.url = url

    def screenshot(self, **argumentos):
        self.print_feito = argumentos
        return b""

    def expect_response(self, filtro, timeout=None):
        u"""O site confirma a criacao do trabalho; o dublê basico tambem."""
        return ConfirmacaoSempre()

    def wait_for_selector(self, _seletor, timeout=None):
        return self.cartoes[0] if self.cartoes else None


def driver_com(pagina):
    u"""Um Driver com a página trocada pelo dublê, sem abrir navegador nenhum."""
    d = D.Driver.__new__(D.Driver)
    d.perfil, d.registro, d.inicio = u"/tmp/perfil", [], 0.0
    d._pw = d._ctx = None
    d.pagina = pagina
    return d


class TestDoisInputsDeArquivo(unittest.TestCase):
    u"""Medido em 17/11 contra o site vivo: há exatamente dois input[type=file] na tela do avatar e a
    ORDEM DELES NÃO É ESTÁVEL. Com `.first` e `.last`, em parte das rodadas o MP3 ia por cima do input
    do vídeo: o UGC era substituído pelo áudio, o trabalho nunca ficava válido e o passo esperava
    900 s por um cartão que não existia. O que separa os dois é o accept."""
    def setUp(self):
        self.pagina = PaginaFalsa(video_depois_de=1)
        self.d = driver_com(self.pagina)

    def test_o_video_vai_no_input_de_imagem_video(self):
        self.d.enviar(u"/t/ugc.mp4", u"/t/narracao.mp3")
        de_video = [e for e in self.pagina.entradas if e.accept == ACCEPT_VIDEO]
        self.assertEqual(de_video[0].arquivos, [u"/t/ugc.mp4"])

    def test_o_audio_vai_no_input_de_mp3(self):
        self.d.enviar(u"/t/ugc.mp4", u"/t/narracao.mp3")
        de_audio = [e for e in self.pagina.entradas if e.accept == ACCEPT_AUDIO]
        self.assertEqual(de_audio[0].arquivos, [u"/t/narracao.mp3"])

    def test_nenhum_input_recebe_os_dois_arquivos(self):
        u"""O defeito exato: o mp3 escrito POR CIMA do input do vídeo, trocando o UGC pelo áudio."""
        self.d.enviar(u"/t/ugc.mp4", u"/t/narracao.mp3")
        for e in self.pagina.entradas:
            self.assertEqual(len(e.arquivos), 1, u"um input recebeu os dois arquivos")

    def test_a_ordem_invertida_dos_inputs_nao_muda_nada(self):
        u"""Mesma tela, ordem trocada: é o que o site faz entre rodadas."""
        pagina = PaginaFalsa(entradas=[EntradaFalsa(ACCEPT_VIDEO), EntradaFalsa(ACCEPT_AUDIO)],
                             video_depois_de=1)
        driver_com(pagina).enviar(u"/t/ugc.mp4", u"/t/narracao.mp3")
        self.assertEqual(pagina.entradas[0].arquivos, [u"/t/ugc.mp4"])
        self.assertEqual(pagina.entradas[1].arquivos, [u"/t/narracao.mp3"])

    def test_os_seletores_sao_os_accept_medidos(self):
        u"""Se alguém voltar para posição (.first/.last), este teste cai junto com o de cima."""
        self.assertEqual(D.SELETORES[u"entrada_video"], u"input[type=file][accept*='image/']")
        self.assertEqual(D.SELETORES[u"entrada_audio"], u"input[type=file][accept*='.mp3']")

    def test_input_de_audio_escondido_recebe_arquivo_igual(self):
        u"""O input de áudio é display:none e set_input_files funciona nele assim mesmo (provado em
        17/11). O driver não pode tentar clicar nem esperar visibilidade."""
        self.d.enviar(u"/t/ugc.mp4", u"/t/narracao.mp3")
        de_audio = [e for e in self.pagina.entradas if e.accept == ACCEPT_AUDIO]
        self.assertEqual(de_audio[0].arquivos, [u"/t/narracao.mp3"])


class TestAbaAudio(unittest.TestCase):
    u"""A aba é <div class="_tab_...">Audio</div>, irmã de Text e Bulk Mode, e carrega
    data-state="true" quando ativa. A classe tem hash de build, então o seletor é pelo texto exato.
    Abrir a aba é obrigatório: sem ela o áudio não entra."""
    def test_clica_na_aba_audio(self):
        pagina = PaginaFalsa(video_depois_de=1)
        driver_com(pagina).enviar(u"/t/ugc.mp4", u"/t/narracao.mp3")
        audio = [a for a in pagina.abas if a.nome == u"Audio"][0]
        self.assertEqual(audio.cliques, 1)

    def test_nao_clica_na_aba_errada(self):
        u"""text=Audio casava em qualquer nó com a palavra, inclusive no rótulo "Want Avatar to Say"."""
        pagina = PaginaFalsa(video_depois_de=1)
        driver_com(pagina).enviar(u"/t/ugc.mp4", u"/t/narracao.mp3")
        for aba in pagina.abas:
            if aba.nome != u"Audio":
                self.assertEqual(aba.cliques, 0)

    def test_aba_que_nao_virou_data_state_true_vira_erro_proprio(self):
        u"""Se o clique não ativa a aba, o seletor mudou. Seguir adiante gasta os 900 s do esperar()."""
        pagina = PaginaFalsa(abas=[AbaFalsa(u"Audio", obedece=False)], video_depois_de=1)
        with self.assertRaises(D.AbaAudioNaoAbriu):
            driver_com(pagina).enviar(u"/t/ugc.mp4", u"/t/narracao.mp3")

    def test_a_queixa_da_aba_fala_de_seletor(self):
        pagina = PaginaFalsa(abas=[AbaFalsa(u"Audio", obedece=False)], video_depois_de=1)
        try:
            driver_com(pagina).enviar(u"/t/ugc.mp4", u"/t/narracao.mp3")
        except D.AbaAudioNaoAbriu as ex:
            self.assertIn(u"aba_audio", str(ex))

    def test_aba_que_nao_abriu_nao_recebe_o_mp3(self):
        u"""Escrever o áudio com a aba Text na frente perde o arquivo em silêncio."""
        pagina = PaginaFalsa(abas=[AbaFalsa(u"Audio", obedece=False)], video_depois_de=1)
        try:
            driver_com(pagina).enviar(u"/t/ugc.mp4", u"/t/narracao.mp3")
        except D.AbaAudioNaoAbriu:
            pass
        de_audio = [e for e in pagina.entradas if e.accept == ACCEPT_AUDIO]
        self.assertEqual(de_audio[0].arquivos, [])

    def test_o_seletor_da_aba_nao_usa_a_classe_com_hash(self):
        self.assertEqual(D.SELETORES[u"aba_audio"], u"div[data-state]:text-is('Audio')")
        self.assertNotIn(u"_tab_", D.SELETORES[u"aba_audio"])


class TestEsperarOVideoAparecer(unittest.TestCase):
    u"""Esperar N segundos depois de mandar o vídeo é contar sorte, e abrir a aba Audio antes de o
    UGC processar derruba a tela de volta para o Text, perdendo a narração sem erro nenhum.

    ATENÇÃO: a primeira versão desta classe dizia que o sinal era "existir um <video> na página".
    Isso estava errado e custou três esperas de 900 s em 17/11: a prévia central JÁ É um <video>
    antes de qualquer envio, então a espera saía na hora. O sinal de verdade é o src da prévia
    TROCAR, e quem guarda essa lição por inteiro é a classe TestEsperarOUgcProcessar.
    """
    def test_so_clica_na_aba_depois_do_video_existir(self):
        pagina = PaginaFalsa(video_depois_de=3)
        driver_com(pagina).enviar(u"/t/ugc.mp4", u"/t/narracao.mp3")
        self.assertTrue(pagina.videos, u"o <video> tinha de existir antes da aba")
        self.assertGreaterEqual(pagina.esperas, 3, u"não esperou o processamento, foi direto")

    def test_video_que_nunca_aparece_vira_queixa_clara(self):
        pagina = PaginaFalsa()          # nenhum <video> jamais
        with self.assertRaises(RuntimeError) as caixa:
            driver_com(pagina).enviar(u"/t/ugc.mp4", u"/t/narracao.mp3", teto_video=0.0)
        # a queixa fala do UGC e do material em que a prévia travou, não de "video":
        # existir <video> nunca foi o sinal, e a mensagem não pode sugerir que era
        self.assertIn(u"ugc", str(caixa.exception).lower())

    def test_nao_manda_o_audio_se_o_video_nao_processou(self):
        pagina = PaginaFalsa()
        try:
            driver_com(pagina).enviar(u"/t/ugc.mp4", u"/t/narracao.mp3", teto_video=0.0)
        except RuntimeError:
            pass
        de_audio = [e for e in pagina.entradas if e.accept == ACCEPT_AUDIO]
        self.assertEqual(de_audio[0].arquivos, [])

    def test_o_teto_do_processamento_e_configuravel(self):
        self.assertEqual(D.TETO_VIDEO_PRONTO, 180.0)

    def test_registra_que_o_ugc_processou(self):
        u"""O registro é o que o operador lê depois: precisa dizer que o <video> apareceu."""
        pagina = PaginaFalsa(video_depois_de=1)
        d = driver_com(pagina)
        d.enviar(u"/t/ugc.mp4", u"/t/narracao.mp3")
        self.assertIn(u"ugc_processado", [l[u"acao"] for l in d.registro])


class TestEstadoDoCartao(unittest.TestCase):
    u"""O bloqueio é lido NO CARTÃO DO NOSSO TRABALHO, nunca na página: o aviso de content safety é
    banner fixo de /creation e aparece sempre, com ou sem bloqueio."""
    def test_cartao_normal_esta_pronto(self):
        self.assertEqual(D.estado_do_cartao(u"ugc-05-03-t1.mp3\nVideo Lipsync\n00:42\nDownload"),
                         u"pronto")

    def test_cartao_bloqueado(self):
        self.assertEqual(D.estado_do_cartao(u"ugc-05-03-t1.mp3\nBlocked\nAppeal"), u"bloqueado")

    def test_cartao_processando(self):
        self.assertEqual(D.estado_do_cartao(u"ugc-05-03-t1.mp3\nProcessing 42%"), u"processando")

    def test_bloqueio_ganha_de_processando(self):
        u"""Um cartão que diz as duas coisas não pode ficar em espera: o trabalho já morreu."""
        self.assertEqual(D.estado_do_cartao(u"ugc.mp3\nProcessing\nContent blocked"), u"bloqueado")

    def test_texto_vazio_nao_e_bloqueio(self):
        u"""Cartão sem texto é cartão que ainda não renderizou, não trabalho reprovado."""
        self.assertEqual(D.estado_do_cartao(u""), u"processando")

    def test_nao_e_sensivel_a_caixa(self):
        self.assertEqual(D.estado_do_cartao(u"ugc.mp3\nCONTENT SAFETY"), u"bloqueado")

    def test_as_marcas_moram_numa_constante(self):
        u"""Quando o texto real de um cartão bloqueado aparecer, o conserto é editar a constante."""
        self.assertTrue(D.MARCAS_DE_BLOQUEIO)
        self.assertTrue(D.MARCAS_DE_PROCESSAMENTO)

    def test_o_banner_da_pagina_mostra_por_que_a_funcao_e_de_cartao(self):
        u"""O banner carrega "blocked" e "appeal". Rodar esta função no corpo da página seria um
        detector de falso positivo, o erro já cometido com a palavra "Creations"."""
        self.assertEqual(D.estado_do_cartao(BANNER_DO_SITE), u"bloqueado")


def cartoes_prontos(nome=u"ugc-05-03-t1.mp3"):
    return [CartaoFalso(u"%s\nVideo Lipsync\n00:42\nDownload" % nome)]


class TestEsperarUsaOEstadoDoCartao(unittest.TestCase):
    def test_cartao_pronto_devolve_a_url_assinada(self):
        pagina = PaginaFalsa(cartoes=cartoes_prontos(), videos=[VideoFalso()],
                             corpo=u"My Creations " + BANNER_DO_SITE,
                             url=u"https://www.dreamfaceapp.com/creation")
        self.assertEqual(driver_com(pagina).esperar(u"ugc-05-03-t1.mp3", timeout=5),
                         u"https://exemplo/assinada.mp4")

    def test_o_banner_do_site_sozinho_nao_bloqueia_nada(self):
        u"""O aviso de content safety está SEMPRE em /creation, logado, com ou sem bloqueio."""
        pagina = PaginaFalsa(cartoes=cartoes_prontos(), videos=[VideoFalso()],
                             corpo=u"My Creations " + BANNER_DO_SITE,
                             url=u"https://www.dreamfaceapp.com/creation")
        driver_com(pagina).esperar(u"ugc-05-03-t1.mp3", timeout=5)   # não levanta

    def test_cartao_bloqueado_aborta_em_vez_de_gastar_os_900_s(self):
        pagina = PaginaFalsa(cartoes=[CartaoFalso(u"ugc-05-03-t1.mp3\nBlocked\nAppeal")],
                             corpo=u"My Creations " + BANNER_DO_SITE,
                             url=u"https://www.dreamfaceapp.com/creation")
        with self.assertRaises(D.TrabalhoBloqueado):
            driver_com(pagina).esperar(u"ugc-05-03-t1.mp3", timeout=5)

    def test_cartao_bloqueado_nao_e_clicado(self):
        cartao = CartaoFalso(u"ugc-05-03-t1.mp3\nBlocked")
        pagina = PaginaFalsa(cartoes=[cartao], corpo=u"My Creations",
                             url=u"https://www.dreamfaceapp.com/creation")
        try:
            driver_com(pagina).esperar(u"ugc-05-03-t1.mp3", timeout=5)
        except D.TrabalhoBloqueado:
            pass
        self.assertEqual(cartao.cliques, 0)

    def test_cartao_processando_continua_esperando_e_morre_no_teto(self):
        u"""O fim por tempo esgotado continua sendo a rede: as marcas de bloqueio são hipótese."""
        pagina = PaginaFalsa(cartoes=[CartaoFalso(u"ugc-05-03-t1.mp3\nProcessing 10%")],
                             corpo=u"My Creations", url=u"https://www.dreamfaceapp.com/creation")
        with self.assertRaises(RuntimeError) as caixa:
            driver_com(pagina).esperar(u"ugc-05-03-t1.mp3", timeout=0.0)
        self.assertNotIsInstance(caixa.exception, D.TrabalhoBloqueado)

    def test_a_queixa_do_bloqueio_nomeia_o_trabalho(self):
        pagina = PaginaFalsa(cartoes=[CartaoFalso(u"ugc-05-03-t1.mp3\nBlocked")],
                             corpo=u"My Creations", url=u"https://www.dreamfaceapp.com/creation")
        try:
            driver_com(pagina).esperar(u"ugc-05-03-t1.mp3", timeout=5)
        except D.TrabalhoBloqueado as ex:
            self.assertIn(u"ugc-05-03-t1", str(ex))

    def test_cartao_de_outro_trabalho_bloqueado_nao_derruba_o_nosso(self):
        u"""Bloqueio é do NOSSO cartão. O vizinho reprovado é problema de outro ticket."""
        pagina = PaginaFalsa(cartoes=[CartaoFalso(u"outro.mp3\nBlocked\nAppeal")] + cartoes_prontos(),
                             videos=[VideoFalso()], corpo=u"My Creations",
                             url=u"https://www.dreamfaceapp.com/creation")
        self.assertEqual(driver_com(pagina).esperar(u"ugc-05-03-t1.mp3", timeout=5),
                         u"https://exemplo/assinada.mp4")

    def test_o_bloqueio_fica_no_registro(self):
        pagina = PaginaFalsa(cartoes=[CartaoFalso(u"ugc-05-03-t1.mp3\nBlocked")],
                             corpo=u"My Creations", url=u"https://www.dreamfaceapp.com/creation")
        d = driver_com(pagina)
        try:
            d.esperar(u"ugc-05-03-t1.mp3", timeout=5)
        except D.TrabalhoBloqueado:
            pass
        self.assertIn(u"bloqueado", [l[u"acao"] for l in d.registro])


class TestFotoDaFalha(unittest.TestCase):
    u"""Medido três vezes em 17/11: page.screenshot(full_page=True) redimensiona a viewport, o app
    re-renderiza, PERDE O ÁUDIO e o Generate volta a desabilitar. O print de falha não pode desfazer
    o estado da página que ele foi tirar para explicar."""
    def test_o_print_nao_e_de_pagina_inteira(self):
        pagina = PaginaFalsa()
        driver_com(pagina).foto_da_falha(u"/tmp/falha.png")
        self.assertNotIn(u"full_page", pagina.print_feito)

    def test_o_print_continua_sendo_tirado(self):
        pagina = PaginaFalsa()
        d = driver_com(pagina)
        d.foto_da_falha(u"/tmp/falha.png")
        self.assertEqual(pagina.print_feito.get(u"path"), u"/tmp/falha.png")
        self.assertIn(u"falha", [l[u"acao"] for l in d.registro])

    def test_o_codigo_nao_tem_full_page_em_lugar_nenhum(self):
        u"""Vigia para ninguém pôr de volta achando que print maior ajuda a depurar."""
        import io
        with io.open(D.__file__, encoding="utf-8") as f:
            codigo = f.read()
        linhas = [l for l in codigo.splitlines()
                  if u"full_page" in l and not l.strip().startswith(u"#")]
        self.assertEqual(linhas, [])

    def test_sem_pagina_nao_estoura(self):
        d = driver_com(None)
        d.foto_da_falha(u"/tmp/falha.png")


class TestGerar(unittest.TestCase):
    def test_clica_no_generate_quando_habilita(self):
        pagina = PaginaFalsa()
        driver_com(pagina).gerar(espera=5)
        self.assertEqual(pagina.botao.cliques, 1)

    def test_generate_que_nao_habilita_vira_queixa(self):
        pagina = PaginaFalsa()
        pagina.botao.desabilitado = True
        with self.assertRaises(RuntimeError):
            driver_com(pagina).gerar(espera=0)


if __name__ == "__main__":
    unittest.main()


NOVA_LINHA = chr(10)


class PaginaQueAborta(PaginaFalsa):
    u"""Dublê da página cujo goto é cancelado nas primeiras N tentativas."""
    def __init__(self, abortar=1, **k):
        PaginaFalsa.__init__(self, **k)
        self.abortar = abortar
        self.tentativas_de_ir = 0
        self.argumentos_do_goto = []

    def goto(self, url, **k):
        self.tentativas_de_ir += 1
        self.argumentos_do_goto.append(k)
        if self.tentativas_de_ir <= self.abortar:
            raise RuntimeError(u"Page.goto: net::ERR_ABORTED at " + url)
        PaginaFalsa.goto(self, url, **k)


class TestIdaParaCriacoes(unittest.TestCase):
    u"""Medido em 17/11: o Generate funcionou, o trabalho entrou, e o passo morreu na ida para
    /creation com net::ERR_ABORTED, porque o proprio site navega depois do Generate e cancela a
    nossa navegacao. Derrubar o passo ali joga fora um trabalho que ja esta gerando."""

    def _pagina_com_cartao(self, abortar):
        texto = NOVA_LINHA.join([u"ugc-05-03-t1.mp3", u"Video Lipsync", u"00:42"])
        cartao = CartaoFalso(texto)
        return PaginaQueAborta(abortar=abortar, cartoes=[cartao], videos=[VideoFalso()],
                               corpo=u"My Creations")

    def test_navegacao_cancelada_nao_derruba_a_espera(self):
        p = self._pagina_com_cartao(abortar=1)
        d = driver_com(p)
        self.assertTrue(d.esperar(u"ugc-05-03-t1.mp3", timeout=60))

    def test_a_navegacao_cancelada_fica_no_registro(self):
        u"""Sem isso o operador le um diario em que nada aconteceu entre o gerar e o pronto."""
        p = self._pagina_com_cartao(abortar=1)
        d = driver_com(p)
        d.esperar(u"ugc-05-03-t1.mp3", timeout=60)
        self.assertIn(u"navegacao_abortada", [l[u"acao"] for l in d.registro])

    def test_nao_espera_a_rede_ficar_ociosa(self):
        u"""networkidle nao assenta nesta pagina: as chamadas de analytics falham em laco."""
        p = self._pagina_com_cartao(abortar=0)
        d = driver_com(p)
        d.esperar(u"ugc-05-03-t1.mp3", timeout=60)
        self.assertEqual([k.get(u"wait_until") for k in p.argumentos_do_goto],
                         [u"domcontentloaded"])

    def test_cancelamento_sem_fim_termina_no_teto_e_nao_em_laco_cego(self):
        p = self._pagina_com_cartao(abortar=10 ** 6)
        d = driver_com(p)
        with self.assertRaises(RuntimeError):
            d.esperar(u"ugc-05-03-t1.mp3", timeout=0.1)


class PreviaFalsa(object):
    u"""A previa central: um <video> que ja existe antes de qualquer envio."""
    def __init__(self, url):
        self.url = url

    def evaluate(self, _js):
        return self.url


class PaginaComPrevia(PaginaFalsa):
    def __init__(self, antes=u"material/velho.mp4", depois=u"material/novo.mp4",
                 trocar_em=3, **k):
        PaginaFalsa.__init__(self, videos=[PreviaFalsa(antes)], **k)
        self.depois, self.trocar_em = depois, trocar_em

    def wait_for_timeout(self, ms):
        PaginaFalsa.wait_for_timeout(self, ms)
        if self.trocar_em and self.esperas >= self.trocar_em:
            self.videos[0].url = self.depois


class TestEsperarOUgcProcessar(unittest.TestCase):
    u"""Medido em 17/11, depois de o passo falhar DUAS vezes com 900 s de espera por nada.

    A pagina do avatar ja tem um <video> antes de qualquer envio: e a previa central. Esperar
    por "existe um video" sai em 0,04 s, a narracao entra com o UGC ainda subindo e o trabalho
    nasce invalido. O sinal verdadeiro e o src da previa trocar de material.
    """
    def _audio(self, p):
        return [e for e in p.entradas if u".mp3" in e.accept][0]

    def test_video_que_ja_existia_nao_conta_como_processado(self):
        p = PaginaComPrevia(trocar_em=0)
        d = driver_com(p)
        with self.assertRaises(RuntimeError):
            d.enviar(u"/tmp/ugc.mp4", u"/tmp/narracao.mp3", teto_video=0.1)

    def test_a_narracao_nao_entra_com_o_ugc_ainda_subindo(self):
        p = PaginaComPrevia(trocar_em=0)
        d = driver_com(p)
        try:
            d.enviar(u"/tmp/ugc.mp4", u"/tmp/narracao.mp3", teto_video=0.1)
        except RuntimeError:
            pass
        self.assertEqual(self._audio(p).arquivos, [])

    def test_espera_a_previa_trocar_antes_de_seguir(self):
        p = PaginaComPrevia(trocar_em=3)
        d = driver_com(p)
        d.enviar(u"/tmp/ugc.mp4", u"/tmp/narracao.mp3")
        self.assertEqual(self._audio(p).arquivos, [u"/tmp/narracao.mp3"])
        self.assertGreaterEqual(p.esperas, 3)

    def test_o_material_novo_fica_no_registro(self):
        p = PaginaComPrevia(trocar_em=2)
        d = driver_com(p)
        d.enviar(u"/tmp/ugc.mp4", u"/tmp/narracao.mp3")
        linhas = [l for l in d.registro if l[u"acao"] == u"ugc_processado"]
        self.assertEqual(len(linhas), 1)
        self.assertIn(u"novo.mp4", linhas[0][u"material"])

    def test_a_queixa_diz_o_material_em_que_a_previa_travou(self):
        p = PaginaComPrevia(antes=u"material/travado.mp4", trocar_em=0)
        d = driver_com(p)
        try:
            d.enviar(u"/tmp/ugc.mp4", u"/tmp/narracao.mp3", teto_video=0.1)
            self.fail(u"tinha de reclamar")
        except RuntimeError as ex:
            self.assertIn(u"travado.mp4", str(ex))


FILA = NOVA_LINHA.join([u"Queuing...", u"90 tasks ahead", u"Jumped 76 spots",
                        u"ugc-05-03-t1.mp3", u"2026-11-17 19:48:06"])
GERANDO = NOVA_LINHA.join([u"Generating...", u"ugc-05-03-t1.mp3", u"2026-11-17 19:48:06"])
TERMINADO = NOVA_LINHA.join([u"ugc-05-03-t1.mp3", u"2026-11-17 19:48:06"])


class TestCartaoEmTodasAsFases(unittest.TestCase):
    u"""Medido em 17/11, seguindo um trabalho de verdade do envio ate o fim.

    O titulo do cartao muda: Queuing..., depois Generating..., e so no fim o nome do arquivo.
    Procurar pelo titulo faz o driver nao achar o proprio trabalho enquanto ele esta na fila,
    que e exatamente quando ele precisa esperar. Foram tres esperas de 900 s por nada.
    """
    def _cartao(self, texto, ordem=0):
        return {u"titulo": D.titulo_do_cartao(texto), u"texto": texto, u"ordem": ordem}

    def test_acha_o_trabalho_na_fila(self):
        achado = D.escolher_cartao([self._cartao(FILA)], u"ugc-05-03-t1.mp3")
        self.assertIsNotNone(achado)

    def test_acha_o_trabalho_gerando(self):
        achado = D.escolher_cartao([self._cartao(GERANDO)], u"ugc-05-03-t1.mp3")
        self.assertIsNotNone(achado)

    def test_acha_o_trabalho_terminado(self):
        achado = D.escolher_cartao([self._cartao(TERMINADO)], u"ugc-05-03-t1.mp3")
        self.assertIsNotNone(achado)

    def test_nome_parecido_continua_nao_servindo(self):
        texto = NOVA_LINHA.join([u"Queuing...", u"ugc-05-030-t1.mp3"])
        self.assertIsNone(D.escolher_cartao([self._cartao(texto)], u"ugc-05-03-t1.mp3"))

    def test_nao_casa_com_pedaco_de_linha(self):
        texto = NOVA_LINHA.join([u"Queuing...", u"copia de ugc-05-03-t1.mp3 do outro"])
        self.assertIsNone(D.escolher_cartao([self._cartao(texto)], u"ugc-05-03-t1.mp3"))

    def test_entre_dois_do_mesmo_nome_pega_o_mais_novo(self):
        cartoes = [self._cartao(FILA, ordem=0), self._cartao(TERMINADO, ordem=5)]
        self.assertEqual(D.escolher_cartao(cartoes, u"ugc-05-03-t1.mp3")[u"ordem"], 0)

    def test_trabalho_de_outra_pessoa_nao_e_o_nosso(self):
        outro = NOVA_LINHA.join([u"Generating...", u"prova.mp3"])
        self.assertIsNone(D.escolher_cartao([self._cartao(outro)], u"ugc-05-03-t1.mp3"))


class TestEstadoNaFila(unittest.TestCase):
    u"""Queuing... classificado como pronto fazia o driver clicar num cartao sem video e
    desistir dele. Medido: a fila mostra Queuing... e N tasks ahead por varios minutos."""
    def test_fila_e_processando(self):
        self.assertEqual(D.estado_do_cartao(FILA), u"processando")

    def test_tarefas_na_frente_e_processando(self):
        self.assertEqual(D.estado_do_cartao(u"Queuing..."), u"processando")

    def test_gerando_continua_processando(self):
        self.assertEqual(D.estado_do_cartao(GERANDO), u"processando")

    def test_terminado_e_pronto(self):
        self.assertEqual(D.estado_do_cartao(TERMINADO), u"pronto")



class EsperaDeResposta(object):
    u"""O with do expect_response: a resposta so existe depois que o clique acontece."""
    def __init__(self, pagina, filtro):
        self.pagina, self.filtro, self._valor = pagina, filtro, None

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False

    @property
    def value(self):
        for r in self.pagina.respostas:
            if self.filtro(r):
                return r
        raise RuntimeError(u"Timeout: nenhuma resposta casou")


class BotaoQueSubmete(BotaoFalso):
    def __init__(self, pagina):
        BotaoFalso.__init__(self)
        self.pagina = pagina

    def click(self):
        BotaoFalso.click(self)
        self.pagina._ao_clicar()


class PaginaQueSubmete(PaginaFalsa):
    u"""Dublê que so registra a resposta de submissao SE o clique acontecer."""
    def __init__(self, status=200, responde=True, **k):
        PaginaFalsa.__init__(self, **k)
        self.respostas = []
        self.status, self.responde = status, responde
        self.botao = BotaoQueSubmete(self)

    def _ao_clicar(self):
        if self.responde:
            self.respostas.append(RespostaFalsa(
                u"https://www.dreamfaceapp.com/dw-server/task/v2/submit", self.status))

    def expect_response(self, filtro, timeout=None):
        return EsperaDeResposta(self, filtro)


class TestGerarEsperaASubmissao(unittest.TestCase):
    u"""Medido em 17/11, depois de QUATRO esperas de 900 s por nada.

    O clique no Generate dispara dw-server/task/v2/submit de forma assincrona. O esperar()
    navegava para /creation em seguida, e sair da pagina cancela essa chamada: o trabalho nunca
    era criado. O mesmo caminho com uma pausa depois do clique criava o trabalho todas as vezes.
    """
    def test_so_volta_depois_da_confirmacao(self):
        p = PaginaQueSubmete()
        d = driver_com(p)
        d.gerar()
        self.assertEqual(p.botao.cliques, 1)
        linhas = [l for l in d.registro if l[u"acao"] == u"gerar"]
        self.assertEqual(linhas[0][u"submissao"], 200)

    def test_sem_confirmacao_e_erro_proprio(self):
        u"""O defeito exato: clicar, sair da pagina e achar que submeteu."""
        p = PaginaQueSubmete(responde=False)
        d = driver_com(p)
        with self.assertRaises(D.TrabalhoNaoSubmetido):
            d.gerar()

    def test_a_queixa_diz_que_o_trabalho_nao_nasceu(self):
        p = PaginaQueSubmete(responde=False)
        try:
            driver_com(p).gerar()
            self.fail(u"tinha de reclamar")
        except D.TrabalhoNaoSubmetido as ex:
            self.assertIn(u"submit", str(ex))

    def test_recusa_do_site_nao_passa_por_sucesso(self):
        p = PaginaQueSubmete(status=500)
        with self.assertRaises(D.TrabalhoNaoSubmetido):
            driver_com(p).gerar()

    def test_a_marca_da_submissao_e_constante(self):
        self.assertEqual(D.MARCA_SUBMISSAO, u"task/v2/submit")

    def test_generate_desabilitado_continua_sendo_outro_erro(self):
        p = PaginaQueSubmete()
        p.botao.desabilitado = True
        with self.assertRaises(RuntimeError) as caixa:
            driver_com(p).gerar(espera=0.0)
        self.assertNotIsInstance(caixa.exception, D.TrabalhoNaoSubmetido)


class PaginaQueRenderizaDepois(PaginaFalsa):
    u"""Os cartoes de /creation chegam por XHR, depois do domcontentloaded."""
    def __init__(self, cartoes_depois, **k):
        PaginaFalsa.__init__(self, **k)
        self.guardados = list(cartoes_depois)
        self.esperou_a_lista = False

    def wait_for_selector(self, _seletor, timeout=None):
        self.esperou_a_lista = True
        self.cartoes = list(self.guardados)
        return self.cartoes[0] if self.cartoes else None


class TestEsperarAListaRenderizar(unittest.TestCase):
    u"""Medido em 17/11: o trabalho estava criado, o cartao estava la com o nome exato, e o
    passo esperou 900 s sem ver nada. Com domcontentloaded a lista chega depois, por XHR, e ler
    os cartoes na hora devolve lista vazia em toda volta do laco."""
    def _cartao(self, nome):
        texto = NOVA_LINHA.join([nome, u"2026-11-17 20:19:25"])
        return CartaoFalso(texto)

    def test_acha_o_cartao_que_so_renderiza_depois(self):
        p = PaginaQueRenderizaDepois([self._cartao(u"ugc-05-03-t1.mp3")],
                                     videos=[VideoFalso()], corpo=u"My Creations")
        d = driver_com(p)
        self.assertTrue(d.esperar(u"ugc-05-03-t1.mp3", timeout=60))

    def test_espera_a_lista_antes_de_ler_os_cartoes(self):
        p = PaginaQueRenderizaDepois([self._cartao(u"ugc-05-03-t1.mp3")],
                                     videos=[VideoFalso()], corpo=u"My Creations")
        d = driver_com(p)
        d.esperar(u"ugc-05-03-t1.mp3", timeout=60)
        self.assertTrue(p.esperou_a_lista)

    def test_lista_vazia_termina_no_teto_e_nao_em_laco_cego(self):
        p = PaginaFalsa(corpo=u"My Creations")   # nenhum cartao jamais
        d = driver_com(p)
        with self.assertRaises(RuntimeError):
            d.esperar(u"ugc-05-03-t1.mp3", timeout=0.1)

class RespostaComCorpo(RespostaFalsa):
    u"""A resposta de verdade: 200 no HTTP e o veredito no corpo."""
    def __init__(self, corpo, url=None, status=200):
        RespostaFalsa.__init__(self, url or u"https://x/dw-server/task/v2/submit", status)
        self._corpo = corpo

    def text(self):
        if self._corpo is None:
            raise RuntimeError(u"corpo ilegivel")
        return self._corpo


class PaginaComCorpo(PaginaQueSubmete):
    def __init__(self, corpo, **k):
        PaginaQueSubmete.__init__(self, **k)
        self.corpo = corpo

    def _ao_clicar(self):
        self.respostas.append(RespostaComCorpo(self.corpo, status=self.status))


SUCESSO = u'{"status_code":"THS12140000000","status_msg":"Success",'\
          u'"data":{"animate_image_id":"f09139d5","demo_animate":false}}'


class TestOCorpoDaSubmissao(unittest.TestCase):
    u"""Medido em 18/11, e custou 15 minutos de espera por um trabalho que nunca nasceu.

    O submit da retomada devolveu HTTP 200 e o cartao nunca apareceu em /creation: conferido na
    lista ao vivo depois, o t2 nao existe. O site responde 200 e poe o veredito NO CORPO
    (status_code/status_msg). Olhar so o status do HTTP e chamar de submetido o que o site
    recusou, e depois esperar 900 s por um cartao que ninguem criou.
    """
    def test_sucesso_passa(self):
        d = driver_com(PaginaComCorpo(SUCESSO))
        d.gerar()
        linhas = [l for l in d.registro if l[u"acao"] == u"gerar"]
        self.assertEqual(linhas[0][u"submissao"], 200)

    def test_recusa_no_corpo_nao_passa_por_sucesso(self):
        corpo = u'{"status_code":"THS12140000999","status_msg":"Insufficient credits"}'
        with self.assertRaises(D.TrabalhoNaoSubmetido):
            driver_com(PaginaComCorpo(corpo)).gerar()

    def test_a_queixa_repete_a_razao_do_site(self):
        u"""Quem le o diario precisa da frase DELES: e a unica pista do que houve."""
        corpo = u'{"status_code":"THS12140000999","status_msg":"Insufficient credits"}'
        try:
            driver_com(PaginaComCorpo(corpo)).gerar()
            self.fail(u"tinha de reclamar")
        except D.TrabalhoNaoSubmetido as ex:
            self.assertIn(u"Insufficient credits", str(ex))

    def test_o_codigo_do_site_tambem_entra_na_queixa(self):
        corpo = u'{"status_code":"THS12140000999","status_msg":"Insufficient credits"}'
        try:
            driver_com(PaginaComCorpo(corpo)).gerar()
            self.fail(u"tinha de reclamar")
        except D.TrabalhoNaoSubmetido as ex:
            self.assertIn(u"THS12140000999", str(ex))

    def test_corpo_que_nao_e_json_nao_inventa_falha(self):
        u"""Nao sabemos ler: isso nao e motivo para recusar um trabalho que pode ter nascido."""
        driver_com(PaginaComCorpo(u"<html>qualquer coisa</html>")).gerar()

    def test_corpo_ilegivel_nao_inventa_falha(self):
        driver_com(PaginaComCorpo(None)).gerar()

    def test_corpo_json_sem_status_msg_nao_inventa_falha(self):
        driver_com(PaginaComCorpo(u'{"data":{"animate_image_id":"x"}}')).gerar()

    def test_o_veredito_do_site_vai_para_o_diario(self):
        u"""O diario e o que o operador le: sem o status_msg la, a razao se perde."""
        d = driver_com(PaginaComCorpo(SUCESSO))
        d.gerar()
        linhas = [l for l in d.registro if l[u"acao"] == u"gerar"]
        self.assertEqual(linhas[0][u"veredito"], u"Success")

    def test_http_de_erro_continua_recusando(self):
        with self.assertRaises(D.TrabalhoNaoSubmetido):
            driver_com(PaginaComCorpo(SUCESSO, status=500)).gerar()


class TestOLacoDaEspera(unittest.TestCase):
    u"""De quanto em quanto o laco de espera volta a olhar a lista de criacoes."""
    def test_a_espia_do_cartao_e_de_cinco_segundos(self):
        u"""Era 15 s para um trabalho que fica pronto em ~48 s (medido em 18/11): no pior caso
        o passo ficava 15 s olhando para um cartao que ja estava pronto, 31% do tempo total do
        trabalho. A volta do laco custa um reload de /creation, entao 5 s sao 9 recarregadas na
        vida de um trabalho em vez de 3."""
        self.assertEqual(D.ESPIA_CARTAO, 5000)

    def test_a_espia_e_menor_que_o_trabalho_mais_rapido_medido(self):
        u"""48 s foi o mais rapido medido: a espia tem de caber nele com folga, senao o ganho
        de paralelismo vai todo para a espera."""
        self.assertLess(D.ESPIA_CARTAO / 1000.0, 48.0 / 4)
