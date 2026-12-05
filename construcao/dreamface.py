# -*- coding: utf-8 -*-
u"""O driver do app web do DreamFace, medido nos testes de 16/11 e 17/11.

O caminho, na ordem: abrir /avatar, escrever o UGC no input de arquivo DE VÍDEO (o que tem image/ no
accept), ESPERAR O <video> APARECER (é o que diz que o site terminou de processar o UGC), CLICAR NA
ABA AUDIO e conferir que ela ficou com data-state="true", escrever a narração no input de arquivo DE
ÁUDIO (o que tem .mp3 no accept), apertar Generate, achar o cartão em /creation pelo NOME DO ARQUIVO
DE ÁUDIO e baixar a URL assinada do elemento <video>.

A árvore de acessibilidade do site é pobre: quase todo controle é um <button> sem nome. Por isso os
seletores estão TODOS na tabela SELETORES, e em lugar nenhum mais: é ela que quebra quando mudam o
site, e o conserto tem de ser de dez minutos.

Os dois input[type=file] da tela do avatar vêm em ORDEM INSTÁVEL (medido em 17/11). Por isso os
seletores são por accept, nunca por posição: com `.first`/`.last`, em parte das rodadas o MP3 ia por
cima do input do vídeo, o UGC era substituído pelo áudio, o trabalho nunca ficava válido e o passo
esperava 900 s por um cartão que não existia. O input de áudio é display:none, e set_input_files
funciona nele assim mesmo: o driver não clica nele nem espera visibilidade.

A classe das abas (Text, Audio, Bulk Mode) tem hash de build, então a aba Audio é achada pelo texto
exato dentro de um nó com data-state, e o clique é CONFERIDO pelo data-state="true".

O agente NÃO toca no Animate Effect nem na Resolution: com vídeo na entrada o efeito já vira Video
Lipsync sozinho, e o Photo Lipsync Pro recusa seleção porque é só para foto.

O import do playwright mora DENTRO de abrir(), de propósito: o criativo_passo importa este módulo, e
um import no topo faria a suíte inteira exigir playwright instalado.
"""
import os
import json
import time

SELETORES = {
    u"url_avatar": u"https://www.dreamfaceapp.com/avatar",
    u"url_criacoes": u"https://www.dreamfaceapp.com/creation",
    # os dois accept abaixo foram copiados do DOM vivo em 17/11; a ordem dos inputs na página varia
    u"entrada_video": u"input[type=file][accept*='image/']",
    u"entrada_audio": u"input[type=file][accept*='.mp3']",
    u"aba_audio": u"div[data-state]:text-is('Audio')",
    u"gerar": u"button:has-text('Generate')",
    u"cartao": u"[class*='card']",
    u"video": u"video",
}

# Medido em 16/11 num perfil recem-criado: a barra lateral (Home, Canvas, Creations, API) aparece
# IGUAL para visitante anonimo. O que separa os dois estados e o par abaixo: "log in / sign up" so
# existe deslogado, e "animate effect" prova que a tela do avatar carregou de verdade.
MARCA_DESLOGADO = u"log in / sign up"
MARCA_DA_TELA = u"animate effect"

# a chamada que o clique no Generate dispara. Ela e assincrona, e sair da pagina antes de
# ela responder CANCELA a criacao do trabalho (medido em 17/11, quatro vezes).
MARCA_SUBMISSAO = u"task/v2/submit"

# o que o site escreve no corpo quando aceita de verdade (status_msg). Qualquer outra coisa e
# recusa dele, com HTTP 200 do mesmo jeito.
MARCA_SUCESSO = u"success"

TETO_AUDIO = 180.0

# Teto da espera pelo <video> depois de mandar o UGC. Esperar N segundos fixos e contar sorte era o
# defeito antigo: o que prova que o site terminou de processar o UGC e existir um <video> na pagina.
TETO_VIDEO_PRONTO = 180.0

# De quanto em quanto o laco de espera volta a olhar a lista de criacoes. Era 15000 para um
# trabalho que fica pronto em ~48 s (medido em 18/11): no pior caso o passo passava 15 s olhando
# para um cartao que ja estava pronto, 31% do tempo do trabalho. A volta custa um reload de
# /creation, entao 5 s sao umas 9 recarregadas na vida de um trabalho em vez de 3.
ESPIA_CARTAO = 5000


class SessaoExpirada(Exception):
    u"""O navegador abriu numa página de login: o operador precisa entrar pelo VNC."""


class TrabalhoNaoSubmetido(Exception):
    u"""O clique aconteceu mas o site nao confirmou a criacao do trabalho."""


class CaptchaNaFrente(Exception):
    u"""Captcha o agente não resolve: o ticket falha chamando o operador."""


class AbaAudioNaoAbriu(Exception):
    u"""A aba Audio não ficou ativa depois do clique: o seletor dela mudou.

    Seguir adiante escreveria o MP3 com a aba Text na frente, o áudio se perderia em silêncio e o
    passo gastaria os 900 s de esperar() por um trabalho que nunca ia existir.
    """


class TrabalhoBloqueado(Exception):
    u"""O cartão DESTE trabalho diz que o conteúdo foi reprovado pelo content safety do site."""


MARCAS_DE_CAPTCHA = (u"verify you are human", u"recaptcha", u"hcaptcha", u"i'm not a robot",
                     u"verifique que você é humano")

# HIPÓTESE, não medição. Nenhum cartão bloqueado de verdade foi visto ainda: as marcas abaixo são o
# vocabulário que o site usa no banner e o que os concorrentes escrevem no cartão. Quando o texto
# real aparecer, o conserto é editar estas duas tuplas, e só.
MARCAS_DE_BLOQUEIO = (u"blocked", u"bloqueado", u"content safety", u"violat", u"appeal",
                      u"rejected", u"not allowed")
# "queuing" e "tasks ahead" medidos em 17/11: a fila mostra "Queuing..." com "90 tasks
# ahead" por varios minutos, e sem essas duas marcas o cartao na fila passava por pronto.
MARCAS_DE_PROCESSAMENTO = (u"processing", u"generating", u"queuing", u"in queue",
                           u"queued", u"tasks ahead", u"pending", u"waiting", u"%")


def conferir_sessao(texto, url, exigir_tela=True):
    u"""Deslogado é o que se prova; logado é o que sobra, e só com a tela do avatar na frente.

    `exigir_tela` sai em /creation, que é outra página e não tem o Animate Effect.
    """
    baixo = (texto or u"").lower()
    if MARCA_DESLOGADO in baixo:
        raise SessaoExpirada(u"sem sessão no DreamFace (parou em %s). Logue pelo VNC." % url)
    if exigir_tela and MARCA_DA_TELA not in baixo:
        raise RuntimeError(u"a tela do avatar não carregou como esperado (parou em %s)" % url)


def conferir_captcha(texto):
    u"""Captcha na frente vira erro próprio, e não espera de 900 s.

    Sem isto o driver segue clicando num formulário bloqueado e o passo morre dizendo que o cartão não
    ficou pronto, o que manda o operador procurar seletor errado em vez de ir ao VNC.
    """
    baixo = (texto or u"").lower()
    for marca in MARCAS_DE_CAPTCHA:
        if marca in baixo:
            raise CaptchaNaFrente(u"captcha na frente no DreamFace. Resolva pelo VNC e retome.")


def estado_do_cartao(texto):
    u"""O estado de UM cartão de /creation: "pronto", "bloqueado" ou "processando".

    SÓ RECEBE O innerText DO CARTÃO DO NOSSO TRABALHO, nunca o corpo da página. O /creation mostra
    um banner fixo ("Following a model upgrade, we've strengthened our content safety checks. You can
    appeal if your content has been blocked."), e esse banner aparece SEMPRE, logado, com ou sem
    bloqueio nenhum. Procurar essas palavras na página seria um detector de falso positivo: é o erro
    já cometido neste módulo com a palavra "Creations", que também existe para visitante anônimo.

    AS MARCAS DE BLOQUEIO SÃO HIPÓTESE. Nenhum cartão bloqueado de verdade foi visto: elas saíram do
    vocabulário do banner, não de medição. Por isso o fim por tempo esgotado do esperar() continua
    sendo a rede de verdade, e esta função é pura, para o conserto ser de um minuto quando o texto
    real do cartão aparecer.

    Cartão sem texto é cartão que ainda não renderizou, então conta como "processando".
    """
    baixo = (texto or u"").lower()
    for marca in MARCAS_DE_BLOQUEIO:
        if marca in baixo:
            return u"bloqueado"
    if not baixo.strip():
        return u"processando"
    for marca in MARCAS_DE_PROCESSAMENTO:
        if marca in baixo:
            return u"processando"
    return u"pronto"


def titulo_do_cartao(texto):
    u"""O título de um cartão de /creation é a primeira linha não vazia do innerText dele.

    O innerText inteiro traz também o rótulo do efeito, a duração e os botões. Casar o nome do áudio
    contra esse texto todo não acha nada, e o passo ficaria os 900 s esperando em todo criativo.
    """
    for linha in (texto or u"").splitlines():
        if linha.strip():
            return linha.strip()
    return u""


def _chave(titulo):
    return os.path.splitext((titulo or u"").strip())[0].lower()


def _linhas(cartao):
    u"""As linhas do cartao, titulo incluido. O dublê antigo so tinha titulo."""
    texto = cartao.get(u"texto")
    if texto is None:
        texto = cartao.get(u"titulo") or u""
    return [l for l in texto.splitlines() if l.strip()]


def escolher_cartao(cartoes, nome):
    u"""O cartao deste trabalho, em QUALQUER fase. Entre iguais, o MAIS NOVO.

    O casamento e por LINHA do cartao, nao pelo titulo, e isso foi medido em 17/11 depois de
    tres esperas de 900 s por nada. O titulo do cartao MUDA durante a vida do trabalho:

        Queuing...    | 90 tasks ahead | Jumped 76 spots | narracao.mp3 | 2026-11-17 19:48:06
        Generating... | narracao.mp3 | 2026-11-17 19:48:06
        narracao.mp3  | 2026-11-17 19:48:06

    So na ultima fase o titulo e o nome do arquivo. Procurar pelo titulo faz o driver nao
    enxergar o proprio trabalho enquanto ele esta na fila, que e justamente quando ele precisa
    esperar. O nome do arquivo, esse, esta no texto nas tres fases, e numa linha so dele.

    A comparacao continua sendo de igualdade de linha, nunca "comeca com": ugc-05-03 e
    ugc-05-030 sao trabalhos diferentes e um nao pode casar com o outro.
    """
    alvo = _chave(nome)
    iguais = [c for c in cartoes if alvo in [_chave(l) for l in _linhas(c)]]
    return min(iguais, key=lambda c: c.get(u"ordem", 0)) if iguais else None


def veredito_da_submissao(corpo):
    u"""(ok, razao) do corpo que o submit devolve. (True, u"") quando nao da para julgar.

    Medido em 18/11, e custou 15 minutos de espera por um trabalho que nunca nasceu. A retomada
    clicou no Generate, o submit devolveu HTTP 200, e o cartao jamais apareceu em /creation:
    conferido na lista ao vivo depois, o t2 simplesmente nao existe. O site responde 200 e poe o
    veredito no corpo:

        {"status_code":"THS12140000000","status_msg":"Success","data":{"animate_image_id":...}}

    Olhar so o status do HTTP e chamar de submetido o que o site recusou, e depois esperar 900 s
    por um cartao que ninguem criou, sem uma linha dizendo por que.

    A duvida nunca vira recusa: corpo que nao e JSON, corpo ilegivel ou JSON sem status_msg
    passam. Inventar falha aqui seria jogar fora um trabalho que pode ter nascido.
    """
    try:
        d = json.loads(corpo or u"")
    except Exception:
        return True, u""
    if not isinstance(d, dict):
        return True, u""
    msg = d.get(u"status_msg")
    if not msg:
        return True, u""
    if msg.strip().lower() == MARCA_SUCESSO:
        return True, msg
    return False, u"%s (%s)" % (msg, d.get(u"status_code") or u"sem codigo")

class Driver(object):
    def __init__(self, perfil, registro=None):
        self.perfil = perfil
        self.registro = registro if registro is not None else []
        self.inicio = time.time()
        self._pw = self._ctx = self.pagina = None

    def registrar(self, acao, **dados):
        linha = {u"acao": acao, u"segundos": round(time.time() - self.inicio, 2)}
        linha.update(dados)
        self.registro.append(linha)
        return linha

    def _conferir_pagina(self, exigir_tela=True):
        u"""As duas paradas que não são defeito de seletor: sessão caída e captcha."""
        texto = self.pagina.inner_text(u"body")
        conferir_captcha(texto)
        conferir_sessao(texto, self.pagina.url, exigir_tela)

    def _esperar_habilitado(self, seletor, segundos):
        u"""Espera um controle sair do estado desabilitado, em vez de sleep fixo.

        O upload de um UGC de 60 s em 1080x1920 passa de 5 s em dia ruim de banda, e um is_disabled()
        logo depois do sleep transformava lentidão em ticket falhado com mensagem enganosa.
        """
        limite = time.time() + segundos
        alvo = self.pagina.locator(seletor).last
        while time.time() < limite:
            try:
                if not alvo.is_disabled():
                    return alvo
            except Exception:
                pass
            self.pagina.wait_for_timeout(1000)
        return None

    def abrir(self):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        self._ctx = self._pw.chromium.launch_persistent_context(self.perfil, headless=True)
        self.pagina = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()
        self.pagina.goto(SELETORES[u"url_avatar"], wait_until=u"networkidle", timeout=90000)
        self._conferir_pagina()
        self.registrar(u"abrir", url=self.pagina.url)
        return self

    def _src_da_previa(self):
        u"""O endereco do material que a previa central mostra agora, ou vazio."""
        videos = self.pagina.locator(SELETORES[u"video"])
        if not videos.count():
            return u""
        return videos.first.evaluate(u"e => e.currentSrc || e.src") or u""

    def _esperar_ugc_na_tela(self, antes, teto):
        u"""Espera a previa central TROCAR de material: e o fim do processamento do UGC.

        Segunda versao desta espera, e a primeira estava errada de um jeito caro. Ela so
        conferia se existia algum <video> na pagina e saia em 0,04 s, porque a previa central
        JA E um <video> antes de qualquer envio. Com ela a narracao era mandada com o UGC
        ainda subindo, o trabalho nascia invalido e o cartao nunca aparecia: 900 s de espera
        por nada, duas vezes, em 17/11. A contagem de <video> da pagina nunca muda, e sempre
        1; o que muda e o src, que passa a apontar para o material novo cerca de 3 s depois.
        """
        limite = time.time() + teto
        while time.time() < limite:
            self.pagina.wait_for_timeout(2000)
            agora = self._src_da_previa()
            if agora and agora != antes:
                self.registrar(u"ugc_processado", material=agora[-44:])
                return agora
        raise RuntimeError(
            u"o DreamFace nao terminou de processar o UGC em %d s: a previa continua em %s"
            % (int(teto), antes or u"vazio"))

    def enviar(self, video, audio, teto_video=None):
        antes = self._src_da_previa()
        self.pagina.locator(SELETORES[u"entrada_video"]).first.set_input_files(video)
        self.registrar(u"enviar_video", arquivo=os.path.basename(video))
        self._esperar_ugc_na_tela(
            antes, TETO_VIDEO_PRONTO if teto_video is None else teto_video)

        aba = self.pagina.locator(SELETORES[u"aba_audio"]).first
        aba.click()
        self.pagina.wait_for_timeout(1500)
        if aba.get_attribute(u"data-state") != u"true":
            raise AbaAudioNaoAbriu(u"a aba Audio não ficou ativa (data-state != true): o seletor "
                                   u"'aba_audio' mudou")
        self.registrar(u"aba_audio")

        entradas = self.pagina.locator(SELETORES[u"entrada_audio"])
        if not entradas.count():
            raise AbaAudioNaoAbriu(u"não achei o input de áudio pelo accept: o seletor "
                                   u"'entrada_audio' mudou")
        entradas.first.set_input_files(audio)
        self.registrar(u"enviar_audio", arquivo=os.path.basename(audio))
        return self

    def gerar(self, espera=120, espera_submissao=60000):
        u"""Aperta o Generate e SO VOLTA quando o site confirma que o trabalho foi criado.

        Medido em 17/11, e custou quatro esperas de 900 s por nada. O clique no Generate dispara
        uma chamada assincrona (dw-server/task/v2/submit). O esperar() logo em seguida navegava
        para /creation, e sair da pagina CANCELA essa chamada: o trabalho nunca nascia, e o
        passo ficava esperando um cartao que ninguem criou. O mesmo caminho, com 25 s de pausa
        depois do clique, criava o trabalho sempre.

        Esperar a resposta, em vez de dormir um numero de segundos, tem outra vantagem: a
        resposta E a prova de que o trabalho existe, e o status dela vai para o diario.
        """
        botao = self._esperar_habilitado(SELETORES[u"gerar"], espera)
        if botao is None:
            self._conferir_pagina()
            raise RuntimeError(u"Generate continuou desabilitado por %d s: algum dos dois "
                               u"arquivos nao entrou" % espera)
        try:
            with self.pagina.expect_response(
                    lambda r: MARCA_SUBMISSAO in r.url,
                    timeout=espera_submissao) as resposta:
                botao.click()
            r = resposta.value
        except TrabalhoNaoSubmetido:
            raise
        except Exception as ex:
            raise TrabalhoNaoSubmetido(
                u"cliquei no Generate e o site nao confirmou a criacao do trabalho (%s). "
                u"Sem essa confirmacao o cartao nunca aparece em /creation. %s"
                % (MARCA_SUBMISSAO, str(ex)[:120]))
        status = getattr(r, u"status", 0)
        try:
            corpo = r.text()
        except Exception:
            corpo = u""
        ok, razao = veredito_da_submissao(corpo)
        self.registrar(u"gerar", submissao=status, veredito=razao)
        if status >= 400:
            raise TrabalhoNaoSubmetido(
                u"o site recusou a criacao do trabalho: HTTP %d em %s" % (status, MARCA_SUBMISSAO))
        if not ok:
            raise TrabalhoNaoSubmetido(
                u"o site respondeu 200 mas RECUSOU o trabalho no corpo: %s. O cartao nao vai "
                u"aparecer em /creation." % razao)
        return self

    def _cartoes(self):
        textos = self.pagina.locator(SELETORES[u"cartao"]).all_inner_texts()
        return [{u"titulo": titulo_do_cartao(t), u"texto": t, u"ordem": i}
                for i, t in enumerate(textos)]

    def _ir_para_criacoes(self):
        u"""A ida para /creation, aguentando a navegacao ser cancelada. Devolve se chegou.

        Medido em 17/11, com o trabalho JA gerando: depois do Generate o proprio site muda de
        pagina, e o nosso goto no meio disso volta net::ERR_ABORTED. Antes isso derrubava o passo
        inteiro e jogava fora um trabalho que estava pronto do outro lado.

        O wait_until e domcontentloaded de proposito: com networkidle a espera nao assenta nunca,
        porque as chamadas de analytics da pagina falham em laco e a rede nao fica ociosa.
        """
        try:
            self.pagina.goto(SELETORES[u"url_criacoes"], wait_until=u"domcontentloaded",
                             timeout=90000)
            return True
        except Exception as ex:
            self.registrar(u"navegacao_abortada", razao=str(ex)[:120])
            return False

    def _esperar_cartoes(self, teto=30000):
        u"""Espera a lista de /creation renderizar antes de ler cartao nenhum.

        Medido em 17/11. A ida para /creation passou a usar domcontentloaded (o networkidle
        nunca assenta nessa pagina), e com isso sumiu a espera implicita que existia antes: os
        cartoes chegam por XHR DEPOIS do domcontentloaded. Sem esta espera, _cartoes() devolvia
        lista vazia em toda volta do laco, e o passo nao enxergava um trabalho que estava la,
        pronto, com o nome certo. Foram 900 s de espera com o cartao na tela o tempo todo.
        """
        try:
            self.pagina.wait_for_selector(SELETORES[u"cartao"], timeout=teto)
        except Exception as ex:
            self.registrar(u"lista_nao_renderizou", razao=str(ex)[:120])
            return False
        self.pagina.wait_for_timeout(2000)
        return True

    def esperar(self, nome, timeout=900):
        u"""Espera o cartão deste áudio ficar pronto e devolve a URL assinada do vídeo."""
        limite = time.time() + timeout
        while time.time() < limite:
            if not self._ir_para_criacoes():
                self.pagina.wait_for_timeout(5000)
                continue
            self._conferir_pagina(exigir_tela=False)
            if not self._esperar_cartoes():
                self.pagina.wait_for_timeout(5000)
                continue
            c = escolher_cartao(self._cartoes(), nome)
            if c is not None:
                # o estado sai do texto DO CARTÃO: o aviso de content safety do /creation é banner
                # fixo da página e aparece sempre, com ou sem bloqueio
                estado = estado_do_cartao(c.get(u"texto"))
                if estado == u"bloqueado":
                    self.registrar(u"bloqueado", cartao=c.get(u"titulo"))
                    raise TrabalhoBloqueado(
                        u"o DreamFace reprovou o trabalho %s no content safety (lido no cartão). "
                        u"Confira em /creation e troque o UGC ou a narração." % nome)
                if estado == u"pronto":
                    self.pagina.locator(SELETORES[u"cartao"]).nth(c[u"ordem"]).click()
                    self.pagina.wait_for_timeout(3000)
                    videos = self.pagina.locator(SELETORES[u"video"])
                    url = videos.first.evaluate(u"e => e.currentSrc || e.src") if videos.count() else u""
                    if url:
                        self.registrar(u"pronto", espera=round(time.time() - self.inicio, 2))
                        return url
                    self.pagina.keyboard.press(u"Escape")
            self.pagina.wait_for_timeout(ESPIA_CARTAO)
        raise RuntimeError(u"o cartão %s não ficou pronto em %d s" % (nome, timeout))

    def baixar(self, url, destino):
        r = self.pagina.request.get(url, timeout=180000)
        if not r.ok:
            raise RuntimeError(u"download falhou: HTTP %d" % r.status)
        with open(destino, "wb") as f:
            f.write(r.body())
        self.registrar(u"baixar", bytes=os.path.getsize(destino))
        return destino

    def foto_da_falha(self, caminho):
        # print SÓ DA VIEWPORT, de propósito. O print de página inteira redimensiona a viewport, o
        # app re-renderiza, PERDE O ÁUDIO e o Generate volta a desabilitar (medido três vezes em
        # 17/11). Quem puser o full_page de volta desfaz justamente o estado que o print foi
        # registrar; tem um teste vigiando isto.
        try:
            if self.pagina:
                self.pagina.screenshot(path=caminho)
                self.registrar(u"falha", screenshot=os.path.basename(caminho))
        except Exception:
            pass

    def fechar(self):
        for fechar in (getattr(self._ctx, u"close", None), getattr(self._pw, u"stop", None)):
            if fechar:
                try:
                    fechar()
                except Exception:
                    pass
