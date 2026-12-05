# -*- coding: utf-8 -*-
u"""Conferente do kit: portão de ANTES de publicar, com um modo para a árvore já instalada.

    python check_kit.py              confere tudo e devolve PASSOU ou REPROVOU
    python check_kit.py --lista      lista as conferências e sai
    python check_kit.py --raiz DIR   confere OUTRA árvore (para comparar o kit com a base de origem)
    python check_kit.py --publicar   força o modo pacote: resíduo de instalação volta a reprovar
    python check_kit.py --instalado  força o modo instalação: resíduo esperado do instalador não reprova

Por que existe: este repositório é a versão distribuível de um sistema que nasceu dentro de uma
operação com dados, marcas e integrações particulares. Um arquivo esquecido não é um detalhe de
estilo: é oferta alheia, segredo ou dependência que ninguém de fora consegue satisfazer. Cada
conferência abaixo existe porque o risco dela é real, e nenhuma pode ser afrouxada para fechar a
conta: se uma reprova, conserte o kit, não a conferência.

O QUE ELE É, para não contradizer o instalador. Ele é o portão do PACOTE: a pergunta que responde é
"isto pode ser publicado?". Só que o `conferencia/provar.sh` o roda DEPOIS do `instalar.sh`, e aí a
árvore tem coisa que o próprio instalador pôs (o `painel/dados/_contas.json` copiado do molde, o
`coletor/node_modules` do npm install). Reprovar por causa delas é mandar quem instalou procurar
vazamento onde não tem. Então ele tem DOIS modos (ver `_modo()`): no modo `pacote` resíduo de
instalação reprova, porque num pacote ele não deveria existir; no modo `instalacao` o resíduo
ESPERADO é relatado como resíduo e não conta, e só ele — conteúdo de operação de verdade (lote de
garimpo em `painel/dados/`, `_contas.json` diferente do molde, env preenchido) reprova nos dois.
A tolerância do modo `instalacao` só vale porque o `.gitignore` mantém esses caminhos fora do
pacote; é a conferência 11 que garante isso, e sem ela a tolerância seria um buraco.

Sai com código 0 se passou, 1 se reprovou. Não acessa a rede e não escreve nada.
"""
from __future__ import print_function, unicode_literals

import io
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))

# Extensões que a gente lê como texto. O resto (imagem, fonte, binário) não entra na varredura.
TEXTO = (".ps1", ".py", ".json", ".md", ".txt", ".sh", ".service", ".timer", ".js", ".mjs", ".cjs",
         ".html", ".css", ".yml", ".yaml", ".cfg", ".ini", ".env", ".exemplo")

# Pastas que a varredura nunca abre.
# `estatico` saiu daqui: ele pulava 624 KB por causa de UM arquivo de fornecedor
# (`vis-timeline.min.js`, 549 KB). Os outros 59 KB são nossos (`editor.js`, `editor_mais.js`) e
# nunca tinham sido varridos. Pular biblioteca de terceiro é certo; pular a pasta inteira por causa
# dela é pular o que é nosso de carona -- e pasta é nome, não forma. Agora o filtro é por FORMA, em
# `_e_minificado_de_fornecedor`, e vale em qualquer pasta.
PULAR_DIR = {".git", "__pycache__", "node_modules", ".pytest_cache", "logs"}

# O que não pode existir em caixa nenhuma, e o motivo de cada um.
PROIBIDO = [
    (r"spyhub", u"fonte de garimpo particular do dono: o kit garimpa só na Biblioteca de Anúncios"),
    (r"dinasty", u"dashboard particular do dono, fora do pacote"),
    (r"matthewconquer", u"repositório privado do dono: o kit não clona repositório de ninguém"),
    (r"dr\s*labs", u"marca do dono"),
    (r"lt\s*labs", u"marca do dono"),
    (r"flashcards[- ]equinos", u"template de página de uma oferta do dono: conteúdo, não método"),
]

# Segredo de verdade tem forma. Cada padrão abaixo já vazou em algum repositório público do mundo.
SEGREDOS = [
    (r"\b\d{9,12}:[A-Za-z0-9_-]{30,}\b", u"token de bot do Telegram"),
    (r"\bsk-[A-Za-z0-9]{16,}\b", u"chave de API no formato sk-"),
    (r"\bgh[pousr]_[A-Za-z0-9]{20,}\b", u"token do GitHub"),
    (r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b", u"token do Slack"),
    (r"\bAKIA[0-9A-Z]{16}\b", u"chave da AWS"),
    (r"\bey[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b", u"JWT"),
]

# Arquivo e pasta que carregam dado de operação: no kit, só o exemplo.
DADO_DE_OPERACAO = [
    ("agentes.env", u"o env preenchido nunca vai para o git; o molde é o agentes.env.exemplo"),
    ("logs", u"log de execução de uma operação real"),
    (os.path.join("painel", "dados"), u"resultado do garimpo de uma operação real"),
    (os.path.join("garimpo", "estado"), u"histórico de concepções já avaliadas"),
    (os.path.join("docs", "marca"), u"logotipo do dono"),
    ("dinasty", u"integração particular"),
    (os.path.join("coletor", "node_modules"), u"dependência instalada: o INSTALAR.md manda rodar npm install"),
]

# Os quatro passos que o usuário exigiu do INSTALAR.md, cada um com as palavras que provam a seção.
PASSOS_INSTALAR = [
    (u"contas Claude e Codex", (r"logar-conta", r"codex")),
    (u"compra e preparo da VPS", (r"vps", r"ubuntu")),
    (u"Tailscale", (r"tailscale", r"painel_bind")),
    (u"garimpo por Meta Ads", (r"biblioteca de an", r"--fonte meta")),
]

PAGINAS_BONS_VIZINHOS = u"""\
Nada aqui mede gosto nem estilo: mede o que, se estiver errado, publica dado de outra pessoa,
entrega um sistema que não sobe, ou obriga quem instalou a ter um repositório privado que não é dele.
"""


_RX_MINIFICADO = re.compile(r"\.min\.(js|css|mjs)$", re.I)


def _e_minificado_de_fornecedor(nome, p):
    u"""Biblioteca de terceiro, minificada: varrer não diz nada sobre o kit e enche de falso.

    Pede as DUAS coisas, e a segunda é o que impede o apelido de virar esconderijo: o nome tem de
    terminar em `.min.js`/`.min.css`, E o arquivo tem de ser minificado de verdade, medido pela
    linha média. Um arquivo nosso que alguém chame de `.min.js` tem linha curta, não passa por aqui
    e continua sendo varrido.
    """
    if not _RX_MINIFICADO.search(nome):
        return False
    txt = _ler(p)
    if not txt:
        return False
    return (len(txt) / float(txt.count(chr(10)) + 1)) > 200.0


def _arquivos():
    u"""Todo arquivo de texto do kit, com o caminho relativo."""
    for base, dirs, nomes in os.walk(RAIZ):
        dirs[:] = [d for d in dirs if d not in PULAR_DIR]
        for n in nomes:
            if n.lower().endswith(TEXTO) or n == "agentes.env.exemplo":
                p = os.path.join(base, n)
                if _e_minificado_de_fornecedor(n, p):
                    continue
                yield os.path.relpath(p, RAIZ).replace("\\", "/"), p


def _ler(p):
    try:
        with io.open(p, encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception as ex:                      # arquivo ilegível é falha de conferência, não silêncio
        return u"<<ERRO AO LER: %s>>" % ex


#  Isenções das varreduras de palavra proibida e de segredo. CADA UMA é um lugar onde a marca do
#  dono pode estar escrita sem o conferente ver, então cada uma carrega, aqui do lado, por que o
#  arquivo PRECISA citar a palavra e por que isentá-lo não esconde vazamento. Se não der para
#  escrever as duas coisas, a isenção não existe: conserte o arquivo.
#
#  Historicamente eram três, e uma delas escondia vazamento de verdade: `tests/test_ui_painel.py`
#  trazia as duas marcas do dono LITERAIS para travar o painel, e ia publicada assim. A trava não
#  precisava do literal — hoje ela MONTA o que proíbe a partir do PROIBIDO acima, em tempo de
#  execução, e o arquivo saiu daqui. `tests/test_regras_pagina.py` também saiu: ele não cita palavra
#  proibida nenhuma, a isenção era pura inércia, e isenção inútil é esconderijo de graça.
GUARDAS = {
    "check_kit.py": u"as listas de padrões deste arquivo. Cada palavra proibida aparece nele na "
                    u"POSIÇÃO DE PADRÃO -- o primeiro literal de uma entrada de lista --, e é só "
                    u"desse trecho que a isenção vale: o resto deste arquivo é varrido como "
                    u"qualquer outro, prosa e comentário inclusive. Quem lê a lista lê tudo o que "
                    u"está isento na mesma tela, então nada se esconde nela.",
}

# A isenção vale por LINHA, e só na POSIÇÃO DE PADRÃO -- o primeiro literal de uma entrada
# `("...", u"motivo")` de uma das listas acima.
#
# Valia por ARQUIVO, e isso tirava as 78 KB deste conferente de DEZ conferências: segredo ou domínio
# de oferta real colado no meio dele não seria visto por ninguém, porque o único arquivo que o
# conferente não lê é ele mesmo. Antes de trocar, foi MEDIDO quanto a isenção precisa cobrir: sem
# isenção nenhuma o arquivo acusa QUATRO linhas -- três entradas de PROIBIDO e uma de
# DADO_DE_OPERACAO --, todas na posição de padrão. Buraco de 78 KB para cobrir 4 linhas.
#
# E o que a isenção NÃO cobre já pegou coisa na primeira rodada: as minhas próprias linhas de
# prosa, que tinham nomeado as palavras proibidas em vez de descrevê-las, e um comentário
# antigo da conferência 15 que escrevia o caminho de release por extenso. Nenhum dos três era
# vazamento de dado do dono, e nenhum dos três teria sido visto enquanto a isenção fosse do
# arquivo inteiro.
#
# `dr\s*labs` e `lt\s*labs` não se acusam porque o padrão não contém a palavra literal -- a lista já
# era escrita com esse cuidado, e por isso não entram na conta.
# As duas cascas em que uma entrada de lista guarda o padrão: `("...", u"motivo")` e
# `(re.compile(r"..."), u"motivo")`. O `[,)]` no fim é o que deixa a segunda passar -- ali o que
# fecha o literal é o parêntese do `re.compile`, não a vírgula da tupla.
_RX_POSICAO_DE_PADRAO = re.compile(
    r"""^\s*\(\s*(?:re\.compile\(\s*)?r?(?P<q>["'])(?P<pad>(?:[^"'\\]|\\.)*?)(?P=q)\s*[,)]""")


def _e_o_conferente(rel):
    u"""Este arquivo não é código de produção.

    Colher host, variável de ambiente ou caminho DELE mede o conferente, não o kit -- é o mesmo
    motivo por que `tests/` e `docs/` ficam fora dessas colheitas. Nada a ver com a isenção do
    GUARDAS, que é por linha e mora em `_isenta`: confundir as duas foi o que criou o buraco.
    """
    return rel == "check_kit.py"


def _isenta(rel, txt, ini):
    u"""O achado que começa em `ini` cai num trecho que o GUARDAS isenta?"""
    if rel not in GUARDAS:
        return False
    nl = txt.rfind(chr(10), 0, ini) + 1
    fim = txt.find(chr(10), ini)
    linha = txt[nl:fim if fim != -1 else len(txt)]
    m = _RX_POSICAO_DE_PADRAO.match(linha)
    if not m:
        return False
    return m.start("pad") <= (ini - nl) < m.end("pad")


def _linhas_isentas(rel):
    u"""Quais linhas a isenção de fato cobre hoje. Vazio = isenção morta (conferência 10)."""
    if rel not in GUARDAS:
        return []
    p = os.path.join(RAIZ, rel.replace("/", os.sep))
    if not os.path.exists(p):
        return []
    txt = _ler(p)
    achadas = set()
    for pares, flags in ((PROIBIDO, re.I), (SEGREDOS, 0)):
        for pad, _motivo in pares:
            for m in re.finditer(pad, txt, flags):
                if _isenta(rel, txt, m.start()):
                    achadas.add(txt[:m.start()].count(chr(10)) + 1)
    return sorted(achadas)


def conf_proibido(falhas):
    u"""1. Nenhuma marca, fonte ou repositório particular do dono sobrou no kit.

    Esta conferência lê TODO arquivo, este inclusive: só o trecho na posição de padrão é isento
    (`_isenta`). Antes ela pulava este arquivo inteiro, e era o único lugar do kit onde uma marca
    do dono podia ficar sem ninguém ver.
    """
    for rel, p in _arquivos():
        txt = _ler(p)
        for padrao, motivo in PROIBIDO:
            for m in re.finditer(padrao, txt, re.I):
                if _isenta(rel, txt, m.start()):
                    continue
                linha = txt[:m.start()].count("\n") + 1
                falhas.append(u"%s:%d contém %r (%s)" % (rel, linha, m.group(0), motivo))


def conf_segredos(falhas):
    u"""2. Nenhum segredo com forma de segredo, em nenhum arquivo -- este inclusive."""
    for rel, p in _arquivos():
        txt = _ler(p)
        for padrao, oque in SEGREDOS:
            for m in re.finditer(padrao, txt):
                if _isenta(rel, txt, m.start()):
                    continue
                linha = txt[:m.start()].count("\n") + 1
                falhas.append(u"%s:%d parece %s" % (rel, linha, oque))


# ------------------------------------------------------------------ pacote ou instalação
#
# Resíduo que o PRÓPRIO `instalar.sh` cria dentro da raiz, e por onde ele o cria:
#   - `painel/dados/_contas.json`  (instalar.sh:186) copiado de `manutencao/_contas.exemplo.json`
#   - `coletor/node_modules/`      (instalar.sh:216) do `npm install` que o INSTALAR.md manda rodar
# Em pacote nenhum dos dois deveria existir. Numa árvore instalada os dois EXISTEM por desenho, e é
# por isso que a presença de um deles é também como se detecta que a árvore está instalada.
RESIDUO_DE_INSTALACAO = (os.path.join("painel", "dados", "_contas.json"),
                         os.path.join("coletor", "node_modules"))

# O molde de onde o instalador copia o _contas.json. Igual ao molde = resíduo; diferente = contas de
# alguém de verdade, e aí reprova nos dois modos.
MOLDE_DAS_CONTAS = os.path.join("manutencao", "_contas.exemplo.json")


def _modo(argv=None):
    u"""`pacote` ou `instalacao`, com `--publicar`/`--instalado` mandando mais que a detecção."""
    argv = sys.argv if argv is None else argv
    if "--publicar" in argv:
        return "pacote"
    if "--instalado" in argv:
        return "instalacao"
    for alvo in RESIDUO_DE_INSTALACAO:
        if os.path.exists(os.path.join(RAIZ, alvo)):
            return "instalacao"
    return "pacote"


def _residuo_esperado(rel, modo):
    u"""O arquivo `rel` é resíduo que o instalador cria, e estamos numa árvore instalada?

    Só isto é tolerado, e só no modo `instalacao`. Um LOTE de garimpo em `painel/dados/`, um log em
    `logs/` ou um ticket em `fila/` não é resíduo de instalação: o instalador cria essas pastas
    VAZIAS (instalar.sh:163) e nunca põe conteúdo nelas. Quem decide se o `_contas.json` é o molde
    ou contas de verdade é a conferência logo abaixo, que roda nos dois modos.
    """
    if modo != "instalacao":
        return False
    return rel == "painel/dados/_contas.json" or rel.startswith("coletor/node_modules/")


def _igual_ao_molde(p):
    molde = os.path.join(RAIZ, MOLDE_DAS_CONTAS)
    if not os.path.exists(molde):
        return False
    try:
        with io.open(p, "rb") as a, io.open(molde, "rb") as b:
            return a.read() == b.read()
    except Exception:
        return False


def conf_dado_de_operacao(falhas):
    u"""3. Nenhum dado de uma operação real viajando junto (resíduo do instalador não é dado)."""
    modo = _modo()
    contas = os.path.join("painel", "dados", "_contas.json")
    for alvo, motivo in DADO_DE_OPERACAO:
        p = os.path.join(RAIZ, alvo)
        if not os.path.exists(p):
            continue
        if os.path.isdir(p):
            # Pasta VAZIA não é dado: `logs/`, `painel/dados/` e `garimpo/estado/` nascem na
            # primeira rodada da suíte, e o git não versiona pasta vazia. O que não pode viajar é
            # CONTEÚDO: log de execução, lote do garimpo, histórico de concepções avaliadas.
            dentro = []
            for base, _d, nomes in os.walk(p):
                for n in nomes:
                    dentro.append(os.path.relpath(os.path.join(base, n), RAIZ).replace("\\", "/"))
            if not dentro:
                continue
            # Separa o que o instalador pôs do que é dado de operação, UM A UM: dizer "resultado do
            # garimpo de uma operação real" de um molde que o instalador acabou de copiar é
            # diagnóstico errado, e manda quem instalou procurar vazamento onde não tem.
            residuo = [r for r in dentro if _residuo_esperado(r, modo)]
            dado = sorted(set(dentro) - set(residuo))
            if dado:
                falhas.append(u"%s tem %d arquivo(s) que não são resíduo de instalação: %s (%s)"
                              % (alvo, len(dado), ", ".join(dado[:4]), motivo))
            if residuo and modo == "pacote":
                falhas.append(u"%s tem resíduo de instalação (%s): num PACOTE isso não existe; "
                              u"se a árvore está instalada, rode com --instalado"
                              % (alvo, ", ".join(sorted(residuo)[:4])))
        else:
            if _residuo_esperado(alvo.replace("\\", "/"), modo):
                continue
            falhas.append(u"%s existe no kit (%s)" % (alvo, motivo))
    p = os.path.join(RAIZ, contas)
    if os.path.exists(p) and not _igual_ao_molde(p):
        falhas.append(u"painel/dados/_contas.json NÃO é o molde do manutencao/_contas.exemplo.json: "
                      u"é o arquivo de contas de uma operação de verdade (nomes e estado de conta)")
    fila = os.path.join(RAIZ, "fila")
    if os.path.isdir(fila):
        sobra = [n for n in os.listdir(fila) if n not in ("_exemplo.json",)]
        if sobra:
            falhas.append(u"fila/ tem ticket de operação real: %s" % ", ".join(sorted(sobra)[:5]))


def conf_fluxos_validos(falhas):
    u"""4. Todo fluxo é JSON válido e tem preâmbulo e passos: fluxo quebrado mata o agente na rodada."""
    d = os.path.join(RAIZ, "fluxos")
    if not os.path.isdir(d):
        falhas.append(u"fluxos/ não existe: sem fluxo o motor não faz nada")
        return
    for n in sorted(os.listdir(d)):
        if not n.endswith(".json"):
            continue
        try:
            with io.open(os.path.join(d, n), encoding="utf-8") as f:
                j = json.load(f)
        except Exception as ex:
            falhas.append(u"fluxos/%s não é JSON válido: %s" % (n, ex))
            continue
        if n.startswith("_"):
            continue
        if not j.get("passos"):
            falhas.append(u"fluxos/%s não tem passos" % n)


# ------------------------------------------------------------------ o env das skills
#
# _ENV_DAS_SKILLS — por que `skills/` segue regra diferente do motor nesta conferência.
#
# O `agentes.env.exemplo` é o molde do ambiente do MOTOR: o que o systemd carrega para o
# despachante, o painel e o garimpo. O que mata o ticket no servidor é o motor subir sem uma
# variável que ele exige — e aí a regra estrita vale inteira.
#
# Script de skill não é módulo do motor: o agente o roda como programa (`python scripts/x.py`),
# e as variáveis dele são afinação da própria skill (modelo do Codex, threads do Whisper,
# teto do cache de vídeo). Declarar as 12 no molde do motor faria o contrário do que a
# conferência 5 quer: `motor/config.py` faz `setdefault` em TODA linha do env, então declarar
# uma dessas VAZIA injeta string vazia e `int(os.environ.get("X", "3"))` estoura no import.
#
# ENTÃO A REGRA AQUI É OUTRA, E NÃO É FROUXA: dentro de `skills/`, ou a variável está no
# molde, ou a leitura tem SAÍDA na mesma linha — valor padrão (`get("X", "2")`) ou alternativa
# (`get("X") or <outra coisa>`). Leitura sem saída nenhuma reprova, com arquivo e linha. O que
# a conferência 5 persegue é a falha silenciosa por variável que ninguém sabia preencher; uma
# leitura com saída não tem como ser essa falha. As variáveis que o motor comparte com a skill
# (`OFERTAS_DIR`, `SKILLS_DIR`, `FONTE_DIR`) continuam declaradas no molde, pela regra estrita.


def conf_env_completo(falhas):
    u"""5. Toda variável que o código lê está no molde do env, e o molde não traz valor preenchido.

    Sem isto, quem instalou descobre a variável que faltava pelo ticket morrendo no servidor.
    """
    exemplo = os.path.join(RAIZ, "agentes.env.exemplo")
    if not os.path.exists(exemplo):
        falhas.append(u"agentes.env.exemplo não existe: ninguém sabe o que preencher")
        return
    txt = _ler(exemplo)
    declaradas, com_valor = set(), []
    for linha in txt.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, _, valor = linha.partition("=")
        declaradas.add(chave.strip())
        if valor.strip() and chave.strip() not in _ENV_COM_PADRAO:
            com_valor.append(chave.strip())
    usadas, sem_saida = set(), []
    for rel, p in _arquivos():
        if not rel.endswith(".py") or rel.startswith("tests/") or _e_o_conferente(rel):
            continue
        em_skill = rel.startswith("skills/")
        for linha_n, linha in enumerate(_ler(p).splitlines(), 1):
            for m in re.finditer(r"""(?:os\.environ\.get|os\.getenv)\(\s*["']([A-Z][A-Z0-9_]{2,})["'](\s*,)?""", linha):
                nome, tem_padrao = m.group(1), bool(m.group(2))
                if not em_skill:
                    usadas.add(nome)        # motor: a regra estrita, toda variável declarada no molde
                    continue
                # Dentro de `skills/` a regra é OUTRA, e está escrita em _ENV_DAS_SKILLS abaixo.
                if nome in declaradas or tem_padrao or re.search(r"\)\s*or\s+\S", linha[m.start():]):
                    continue
                sem_saida.append(u"%s:%d lê %s sem padrão nem alternativa, e o molde não a declara"
                                 % (rel, linha_n, nome))
    faltando = sorted(usadas - declaradas - _ENV_DO_SISTEMA)
    if faltando:
        falhas.append(u"o código lê variáveis que o agentes.env.exemplo não declara: %s" % ", ".join(faltando))
    falhas.extend(sem_saida)
    for c in com_valor:
        falhas.append(u"agentes.env.exemplo traz %s já preenchido: o molde vai para o git" % c)


# Variáveis que o padrão do código resolve e o molde pode trazer preenchidas.
#
# Não é frouxidão, é o contrário: `motor/config.py:29` faz `os.environ.setdefault(k, v)` em TODA
# linha `k=v` do env, então declarar uma dessas VAZIA injeta string vazia no ambiente, e quem a lê
# com `int(os.environ.get("X", "3"))` estoura `ValueError` no import do módulo. Com MAX_MIDIA ou
# POSTOS_CODEX nesse estado o despachante morre na subida e o systemd o reinicia em laço: o pior
# modo de falha do sistema, causado pelo molde do env. Então, para estas, o molde traz valor.
_ENV_COM_PADRAO = {"DRIVE_PASTA", "OFERTAS_DIR", "SKILLS_DIR", "FONTE_DIR", "MODELO_CODEX",
                   "RACIOCINIO_CODEX", "PAINEL_USUARIO", "PAINEL_PORTA", "PAINEL_URL", "PAINEL_BIND",
                   "MAX_AGENTES", "MAX_CONSTRUCOES", "MAX_GARIMPO", "MAX_CODEX", "LOTE_CODEX",
                   "MEM_MINIMA_MB", "DISCO_MINIMO_GB", "MAX_REFAZER", "MAX_TRADUZIR_BUMPS",
                   "MAX_UGC", "MAX_REVISAO", "CICLO_S",
                   # Estouram `int('')` se declaradas vazias (ver o comentário acima).
                   "MAX_MIDIA", "POSTOS_CODEX", "CODEX_DIAS_IMAGENS", "VAGAS_DREAMFACE",
                   "PROXY_FFMPEG",
                   # Viram nome, caminho ou argumento vazio, que falha longe de onde foi causado.
                   "FFMPEG_THREADS", "AGENTE_NOME", "FLUXO_CONSTRUCAO", "DREAMFACE_PERFIL"}
# Variáveis do sistema operacional e das ferramentas, que não são configuração nossa.
_ENV_DO_SISTEMA = {"HOME", "PATH", "TMPDIR", "TEMP", "TMP", "USERPROFILE", "APPDATA", "LANG",
                   "PYTHONPATH", "CLAUDE_CONFIG_DIR", "CODEX_HOME", "SHELL", "USER", "LOGNAME",
                   "SYSTEMROOT", "COMSPEC", "PROGRAMFILES", "LOCALAPPDATA"}


def conf_instalar(falhas):
    u"""6. O INSTALAR.md cobre os quatro passos, e não manda ninguém a outra fonte de garimpo."""
    p = os.path.join(RAIZ, "INSTALAR.md")
    if not os.path.exists(p):
        falhas.append(u"INSTALAR.md não existe: o kit sem ele é um repositório que ninguém sobe")
        return
    txt = _ler(p).lower()
    for nome, palavras in PASSOS_INSTALAR:
        faltam = [w for w in palavras if not re.search(w, txt)]
        if faltam:
            falhas.append(u"INSTALAR.md não cobre %s (não achei: %s)" % (nome, ", ".join(faltam)))
    if not os.path.exists(os.path.join(RAIZ, "README.md")):
        falhas.append(u"README.md não existe: é a primeira coisa que alguém lê no link")


def conf_skills_declaradas(falhas):
    u"""7. O que a doc diz sobre as skills é o que o pacote tem.

    O fluxo manda o agente usar `~/.claude/skills/<nome>`, e o `instalar.sh` liga `skills/<nome>` do
    kit para lá. Antes da decisão de 04/12 o kit não trazia skill nenhuma, e a conferência só
    cobrava que cada nome estivesse CITADO no md — o que deixou a doc afirmar, com `ls` e `find`
    colados, que "o kit não traz skill nenhuma" depois de 24 delas terem entrado. Doc que mente
    sobre o pacote é pior que doc que falta: quem instalou vai buscar por convite o que já está no
    disco dele, e desiste no passo que ele acha que está travado.

    Então aqui são TRÊS cobranças, e as duas primeiras amarram a doc no disco:

      a) toda skill que um fluxo exige EXISTE como `skills/<nome>/` no kit (ou, não existindo, o md
         diz com essas palavras que ela não vem);
      b) toda pasta de `skills/` está DECLARADA no md — skill embarcada que ninguém documentou
         ninguém sabe que tem, e ela vai publicada sem ter sido lida por ninguém;
      c) o md não afirma mais que o pacote vem sem skill, enquanto `skills/` tiver pasta dentro.
    """
    lista = os.path.join(RAIZ, "docs", "SKILLS-NECESSARIAS.md")
    dir_skills = os.path.join(RAIZ, "skills")
    embarcadas = set()
    if os.path.isdir(dir_skills):
        embarcadas = {n for n in os.listdir(dir_skills)
                      if os.path.isdir(os.path.join(dir_skills, n)) and not n.startswith((".", "_"))}
    citadas = set()
    d = os.path.join(RAIZ, "fluxos")
    if os.path.isdir(d):
        for n in os.listdir(d):
            if n.endswith(".json"):
                corpo = _ler(os.path.join(d, n))
                for m in re.finditer(r"skills/([a-z0-9][a-z0-9-]{2,})", corpo):
                    citadas.add(m.group(1))
                # Os fluxos nomeiam skill por NOME NU na maioria dos prompts ("Rode a skill
                # validador-checklist-100k"), inclusive os tres do passo `validar`, que e justo o
                # passo que esta confereencia existe para proteger. So o regex de caminho via 8 de
                # 20: tirar uma skill do pacote nao reprovava nada.
                for nome in embarcadas:
                    if re.search(r"skills?\s+`?" + re.escape(nome) + r"`?\b", corpo, re.I):
                        citadas.add(nome)
    # PISO: se ha fluxo e ha skill embarcada, `citadas` NAO pode sair vazia. Saiu vazia uma vez,
    # por um regex morto (`\\s` numa raw string), e a confereencia passou `ok` enxergando 0 de 20
    # -- tirar `validador-checklist-100k` do pacote nao reprovava nada, que e o oposto do que ela
    # existe para fazer. Conferente que nao acha nada tem de REPROVAR, nao passar: contador zerado
    # e indistinguivel de arvore limpa, e quem le o verde nao tem como saber qual dos dois e.
    if embarcadas and os.path.isdir(d) and not citadas:
        falhas.append(u"nenhuma skill citada pelos %d fluxo(s), com %d skill(s) no pacote: isso nao "
                      u"acontece numa arvore sadia, entao o reconhecimento desta confereencia esta "
                      u"quebrado — conserte-o antes de confiar neste `ok`"
                      % (len([n for n in os.listdir(d) if n.endswith(".json")]), len(embarcadas)))
        return
    if not citadas and not embarcadas:
        return
    if not os.path.exists(lista):
        falhas.append(u"docs/SKILLS-NECESSARIAS.md não existe, e o kit tem %d skills e os fluxos "
                      u"exigem %d" % (len(embarcadas), len(citadas)))
        return
    txt = _ler(lista)

    # (a) skill exigida por fluxo e que o kit não traz: o md tem de DIZER que ela não vem
    for s in sorted(citadas - embarcadas):
        if s not in txt:
            falhas.append(u"skill citada por fluxo e não declarada em docs/SKILLS-NECESSARIAS.md: %s" % s)
        elif not re.search(r"%s[^\n]{0,400}(não vem|nao vem|você escreve|voce escreve)" % re.escape(s), txt):
            falhas.append(u"skill %s é exigida por fluxo, NÃO existe em skills/ e o md não diz que "
                          u"ela não vem: quem instalou descobre no passo travado" % s)

    # (b) skill embarcada e não documentada
    for s in sorted(embarcadas):
        if s not in txt:
            falhas.append(u"skills/%s vai no pacote e não está declarada em "
                          u"docs/SKILLS-NECESSARIAS.md: skill publicada sem ninguém ter lido" % s)

    # (c) a doc não pode negar o que está no disco
    if embarcadas:
        # TODO .md e .txt da raiz mais `docs/`, e por REGEX, nao por frase literal. A versao
        # anterior varria tres arquivos e casava frase exata, e errou das duas formas de uma vez:
        # o `LEIA-ME.txt` -- que o README manda ler -- dizia "Nenhuma skill vem NESTE pacote", uma
        # palavra fora da lista, num arquivo fora da lista. Meia-regra duas vezes.
        docs = [n for n in sorted(os.listdir(RAIZ)) if n.lower().endswith((".md", ".txt"))]
        d = os.path.join(RAIZ, "docs")
        if os.path.isdir(d):
            docs += ["docs/" + n for n in sorted(os.listdir(d)) if n.lower().endswith((".md", ".txt"))]
        nega = re.compile(u"(?:nenhuma\\s+skill\\s+vem|n\u00e3o\\s+traz\\s+skill|nao\\s+traz\\s+skill|"
                          u"n\u00e3o\\s+existe\\s+pasta\\s+.?skills|nao\\s+existe\\s+pasta\\s+.?skills|"
                          u"n\u00e3o\\s+vem\\s+\\*{0,2}nenhuma\\*{0,2}\\s+no\\s+pacote)", re.I)
        for rel in docs:
            p = os.path.join(RAIZ, *rel.split("/"))
            if not os.path.isfile(p):
                continue
            corpo = _ler(p)
            m = nega.search(corpo)
            if m:
                linha = corpo[:m.start()].count(chr(10)) + 1
                falhas.append(u"%s:%d diz %r, e skills/ tem %d pasta(s): a doc mente sobre o "
                              u"pacote" % (rel, linha, m.group(0), len(embarcadas)))


def conf_importa(falhas):
    u"""8. Todo módulo do kit importa. Import quebrado é o painel ou o agente morrendo na subida.

    Com `--raiz` apontada para FORA desta árvore (comparar o kit com a base de origem) esta
    conferência não roda: importar é executar, e a base de origem é só leitura — nem um `__pycache__`
    pode nascer lá. As conferências de vazamento, que são o motivo da comparação, não importam nada.
    """
    import importlib
    import py_compile
    import shutil
    import tempfile
    import traceback
    tmp_pyc = tempfile.mkdtemp()
    if RAIZ != os.path.dirname(os.path.abspath(__file__)):
        print(u"      (pulada: --raiz fora desta árvore; importar é executar código de outra árvore)")
        return
    sys.path.insert(0, RAIZ)
    anterior = os.getcwd()
    os.chdir(RAIZ)
    try:
        for rel, _p in sorted(_arquivos()):
            if not rel.endswith(".py"):
                continue
            if rel.startswith("skills/"):
                # Skill não é módulo do motor: o agente a roda como PROGRAMA, e importar um
                # programa executa o que está no corpo dele — `scripts/renderizar.py` monta
                # argparse no import e aborta o conferente com "arguments are required". Então
                # aqui a prova é COMPILAR, que garante o mesmo que interessa (o arquivo é
                # Python válido na versão do kit) sem rodar uma linha.
                try:
                    # `cfile` num temporário, nunca ao lado do fonte: compilar não pode deixar
                    # resíduo dentro do kit (`os.devnull` no Windows é `nul`, que o py_compile recusa).
                    py_compile.compile(_p, cfile=os.path.join(tmp_pyc, "x.pyc"), doraise=True)
                except Exception:
                    linha = traceback.format_exc().strip().splitlines()[-1]
                    falhas.append(u"%s não compila: %s" % (rel, linha))
                continue
            if rel.startswith(("tests/", "coletor/")) or "/_" in rel or rel.startswith("_"):
                continue
            mod = rel[:-3].replace("/", ".")
            if mod in ("check_kit", "rodar_testes", "instalar"):
                continue
            try:
                importlib.import_module(mod)
            except Exception:
                linha = traceback.format_exc().strip().splitlines()[-1]
                falhas.append(u"%s não importa: %s" % (rel, linha))
    finally:
        os.chdir(anterior)
        shutil.rmtree(tmp_pyc, ignore_errors=True)


# ------------------------------------------------------------------ dado de oferta em teste/fixture
#
# POR QUE ESTA CONFERÊNCIA EXISTE. A varredura 1 procura PALAVRA: ela só acha o que já está na lista
# PROIBIDO. `tests/dados/checkout/` chegou aqui com seis capturas verbatim de checkout de ofertas
# reais — título, descrição, nome e preço de order bump, id de produto no gateway, host de CDN, nome
# de vendedor — e NADA daquilo casava com uma palavra da lista, então o conferente passou num pacote
# com oferta de outra pessoa dentro. Acrescentar os nomes daquelas ofertas à lista PROIBIDO não
# conserta nada: a próxima captura traz outros nomes, e a falha foi exatamente depender de alguém
# lembrar de acrescentar.
#
# ENTÃO O CRITÉRIO AQUI NÃO É DE PALAVRA, É DE FORMA. Um teste e uma fixture são ficção: tudo neles
# foi inventado para o teste. Dado real tem forma que ficção não tem nenhuma razão de ter:
#
#   a) DOMÍNIO. Ficção usa domínio reservado para ficção (RFC 2606/6761 e o `exemplo` do nosso
#      idioma). Host de verdade não é reservado. Exceção necessária: o endpoint da PLATAFORMA
#      (pay.hotmart.com, pay.cakto.com.br) aparece no teste porque o código fala com ele — e essa
#      permissão é COLHIDA DO PRÓPRIO CÓDIGO de produção do kit (`_hosts_do_codigo`), não escrita
#      numa lista aqui. Host de entrega de mídia NÃO herda essa permissão (ver ROTULO_DE_CDN):
#      `cdn-checkout.cakto.com.br` não é endpoint, é a capa do produto de alguém.
#   b) E-MAIL. Pessoa não se inventa: o domínio tem de ser de ficção, sem herança do código.
#   c) IDENTIFICADOR DE GATEWAY. UUID e ObjectId de 24 hex são opacos. Ficção não precisa de opaco:
#      ela usa placeholder que se LÊ como placeholder. Então o teste é de entropia, não de valor
#      (ver `_id_sintetico`): poucos caracteres distintos, ou repetição, ou sequência.
#   d) PREÇO. Ao lado de chave de preço do schema do gateway, centavos não-redondos (17,90 / 12,99 /
#      59,97) são precificação psicológica: isso é preço praticado por alguém, não número inventado.
#   e) AUTODECLARAÇÃO. Arquivo que diz de si mesmo que é captura de material real ("trecho real
#      aparado de GARIMPO/...") entrega o vazamento pela própria procedência — e o caminho do
#      garimpo citado no comentário já é dado do dono.
#
# Nenhum dos cinco depende de uma lista de nomes. Os NOMES DE CHAVE em (d) são o schema publicado do
# gateway, não nomes de oferta: uma chave nova no schema não vira vazamento silencioso, porque (a),
# (b) e (c) varrem o arquivo inteiro sem olhar chave.

# Rótulos que tornam um domínio reservado para ficção. RFC 2606 (example.*, .test, .invalid),
# RFC 6761 (.localhost, .local) e o `exemplo`/`ejemplo` que o kit usa em português e espanhol.
DOMINIO_DE_FICCAO = ("example", "exemplo", "ejemplo", "test", "teste", "invalid", "localhost", "local")

# Primeira etiqueta que denuncia host de ENTREGA DE MÍDIA. Um host destes carrega arquivo de alguém
# (capa, vídeo do anúncio, imagem do produto), então ele não herda a permissão do domínio da
# plataforma: tem de casar o host inteiro com o que o código usa, ou ser de ficção.
ROTULO_DE_CDN = ("cdn", "scontent", "video", "img", "image", "media", "static", "assets", "s3",
                 "storage", "files", "uploads", "thumb", "stream")

# Sufixos de segundo nível: para achar o domínio registrável de `pay.cakto.com.br`.
SEGUNDO_NIVEL = ("com", "net", "org", "gov", "edu", "co", "ind", "adv", "art")

# Chaves de preço do schema dos gateways e do construtor de página.
CHAVE_DE_PRECO = ("price", "amount", "value", "preco", "valor", "referenceprice", "orderbump_price",
                  "orderbump_all_discount", "installment_fee", "discount", "full_price")

# O arquivo que diz de si mesmo que e captura de material real. So expressoes sobre a
# PROCEDENCIA dele: `pagina real` e `checkout real` sairam da lista porque aparecem em prosa
# comum do kit (`uma pagina real do entregavel`), e falha falsa no lugar de vazamento e o pior
# resultado possivel. O caminho do garimpo e casado com a DATA e em caixa alta, senao pega o
# modulo `garimpo/`, que todo teste de garimpo cita. O segundo item do par diz se respeita caixa.
# `verbatim` tambem saiu: e palavra de prosa ("seis capturas verbatim" descreve o problema,
# nao declara a procedencia de um arquivo), e pegava justamente o texto que explica a
# conferencia no teste dela. Declaracao de procedencia e frase, nao palavra solta.
# As tres primeiras aceitam plural e feminino, e a de procedencia aceita a contracao: a versao
# anterior era `aparado\s+de`, e o arquivo dizia "trechos aparadOS DOS docs/... reais". Uma
# letra a mais e a declaracao passava batido, e foi assim que seis fixtures que se declaram
# material real atravessaram tres varreduras. Padrao que depende da flexao da palavra nao e
# forma, e meia-regra.
AUTODECLARA_CAPTURA = ((r"trech[oa]s?\s+(?:\w+\s+){0,3}?rea(?:l|is)", False),
                       (r"captur(?:a|as|ado|ados|ada|adas)\s+rea(?:l|is)", False),
                       (r"captur(?:ado|ados|ada|adas)\s+d[eoa]s?", False),
                       (r"aparad[oa]s?\s+d[eoa]s?", False),
                       (r"GARIMPO/\d{4}-\d{2}-\d{2}", True))

# TLD que o kit pode plausivelmente citar. Serve para ACHAR host escrito sem `http://` (e assim
# que o codigo guarda os endpoints, e e assim que um dominio vaza dentro de um teste) sem
# confundir com caminho de modulo: `motor.contas` e `os.path` nao terminam em TLD. Ampliar e
# barato e nao e lista de nomes: e a borda do que conta como dominio.
TLD = ("com", "br", "net", "org", "io", "co", "me", "app", "dev", "online", "site", "store",
       "shop", "xyz", "info", "tv", "ai", "cloud", "link", "page", "pages", "digital", "club",
       "live", "run", "es", "mx", "pt", "fr", "de", "uk", "us")
_URL = re.compile(r"(?:https?:)?//([A-Za-z0-9][A-Za-z0-9._-]*\.[A-Za-z]{2,})")
_HOST_NU = re.compile(r"\b([a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.(?:%s))\b" % "|".join(TLD))
_MAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")
_UUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_OBJECTID = re.compile(r"\b[0-9a-f]{24}\b")
_PRECO = re.compile(r"""["']?(%s)["']?\s*:\s*["']?(\d{1,6})[.,](\d{1,2})\b"""
                    % "|".join(CHAVE_DE_PRECO), re.I)


# `marca@2x.png` tem a forma de e-mail e `logo.min.css` a de dominio. Extensao de arquivo no
# ultimo rotulo nao e TLD, e confundir as duas poe falha falsa no lugar de vazamento.
EXT_DE_ARQUIVO = ("png", "jpg", "jpeg", "gif", "webp", "svg", "ico", "css", "js", "mjs", "cjs",
                  "json", "html", "htm", "py", "pyc", "md", "txt", "csv", "mp3", "mp4", "mov",
                  "webm", "pdf", "zip", "gz", "woff", "woff2", "ttf", "otf", "srt", "vtt",
                  "env", "sh", "yml", "yaml", "log", "exemplo", "service", "timer")


def _e_arquivo(host):
    u"""O ultimo rotulo e extensao de arquivo, nao TLD."""
    return host.lower().rstrip(".").split(".")[-1] in EXT_DE_ARQUIVO


def _e_chamada(txt, fim):
    u"""O que casou e chamada de metodo, nao host?

    `.run`, `.app`, `.dev`, `.page` e `.br` sao TLD de verdade, entao `subprocess.run`, `state.pages`
    e `tag.br` casam o regex de host nu. A diferenca de forma e o parenteses: metodo vem seguido de
    `(`. Era o conferente lendo codigo como endereco, e so ficou visivel quando a permissao larga
    parou de esconder -- que e o argumento de sempre contra permissao larga."""
    resto = txt[fim:fim + 2].lstrip()
    return resto[:1] == "("


def _varre_hosts(txt):
    u"""Todo host do texto: com esquema (https://x) e nu ("pay.exemplo.com"), em ordem.

    Chamada de metodo nao entra: ver `_e_chamada`."""
    for rx in (_URL, _HOST_NU):
        for m in rx.finditer(txt):
            if rx is _HOST_NU and _e_chamada(txt, m.end()):
                continue
            yield m


def _registravel(host):
    labs = host.lower().rstrip(".").split(".")
    if len(labs) >= 3 and labs[-2] in SEGUNDO_NIVEL:
        return ".".join(labs[-3:])
    return ".".join(labs[-2:])


def _host_de_ficcao(host):
    h = host.lower().rstrip(".")
    if h == "localhost" or re.match(r"^\d+\.\d+\.\d+\.\d+$", h):
        return True
    return any(l in DOMINIO_DE_FICCAO for l in h.split("."))


# O que faz uma linha FALAR com um host: um verbo de rede, ou um nome de constante que declara
# endereco. Fora disso, o host e mencao -- e mencao nao e permissao.
_RX_PEDE_REDE = re.compile(
    r"(?:fetch\s*\(|requests\.|urlopen|urllib|httpx|axios|page\.goto|new\s+URL\s*\(|"
    r"curl\s|Invoke-RestMethod|Invoke-WebRequest|http\.get|https?://)"
    r"|(?:^|[^A-Za-z0-9_])(?:[A-Z][A-Z0-9_]*_)?(?:URL|URLS|ENDPOINT|ENDPOINTS|API|APIS|BASE|"
    r"HOST|HOSTS|DOMINIO|DOMINIOS|SITE)\b")


def _hosts_do_codigo():
    u"""Os hosts que o CÓDIGO de produção do kit usa como endpoint — a permissão, colhida, não escrita.

    De propósito não lê `tests/`, `docs/` nem ESTE arquivo: a permissão vem de quem FALA com o
    host, não de quem o menciona — e o conferente não fala com host nenhum, só escreve sobre eles.
    A exclusão deste arquivo entrou depois de um juiz de fora medir o avesso: os domínios reais que
    a prosa da regra do rótulo curto citava como exemplo estavam ENTRANDO na lista de permitidos, e
    com isso o arquivo que proíbe o host era quem o liberava, inclusive dentro de `tests/`.

    Lado fraco que FICA, dito aqui para ninguém se enganar: um host novo posto no código de
    produção passa a valer no teste automaticamente. Quem cuida disso é a conferência 1 (palavra
    proibida), a 13 (forma, no kit inteiro menos `tests/`) e a revisão humana de um diff de código,
    que é bem mais curto que um HTML capturado.
    """
    achados = set()
    for rel, p in _arquivos():
        # `rel.startswith("tests/")` nao bastava: o coletor tem a suite DELE em `coletor/tests/`,
        # e ela era lida como codigo de producao. Foi por ali que `pages.dev`, `alpha.pages.dev` e
        # `sub.example.pages.dev` entraram na lista de permitidos -- de um teste, nao de um
        # endpoint. Agora vale qualquer pasta `tests/`, em qualquer nivel.
        if ("tests/" in rel or rel.startswith(("docs/", "coletor/node_modules/"))
                or _e_o_conferente(rel)
                or not rel.endswith((".py", ".js", ".mjs", ".cjs", ".ps1"))):
            continue
        # So linha que FALA com o host, ou que declara um endereco num nome de constante. Lista de
        # palavras-chave de classificacao nao e permissao, e era por ali que as plataformas de
        # hospedagem entravam inteiras. A declaracao costuma ser uma TUPLA MULTILINHA, entao a
        # janela segue enquanto o parenteses nao fechar: so a primeira linha tem o nome.
        aberto, restam = 0, 0
        for linha in _ler(p).splitlines():
            if restam <= 0 and not _RX_PEDE_REDE.search(linha):
                aberto = 0
                continue
            if _RX_PEDE_REDE.search(linha):
                # a declaracao costuma ser tupla ou lista multilinha, e so a primeira linha tem o
                # nome; a janela acompanha ate fechar, mas no MAXIMO 8 linhas. Sem esse teto ela
                # corria solta e engolia a lista de palavras-chave do coletor, que foi como
                # `pages.dev` e `vercel.app` entraram na permissao da primeira vez.
                aberto, restam = 0, 8
            for m in _varre_hosts(linha):
                if not _e_arquivo(m.group(1)):
                    achados.add(m.group(1).lower())
            aberto += linha.count("(") + linha.count("[") - linha.count(")") - linha.count("]")
            restam = (restam - 1) if aberto > 0 else 0
    return achados


# Host em que NENHUM rotulo passa de 5 caracteres nao identifica o negocio de ninguem:
# `vet.site`,
# `boi.site`, `ex.com` e `outro.com` sao o talao de rascunho dos testes, nao a pagina de uma
# pessoa. Dominio de oferta de verdade tem nome, e nome e comprido porque precisa dizer o que
# vende, e por isso os exemplos aqui sao INVENTADOS: `cozinhadamarta.exemplo.com`,
# `consertacerto.exemplo.com`, `atelielinhafina.exemplo.com`. Entao o rotulo
# curto passa, e o comprido so passa se for reservado para ficcao ou se o codigo falar com ele.
#
# Isto e uma folga medida, nao um afrouxamento: cabe nela um dominio real de nome curto, e por
# isso as outras quatro regras (id de gateway, preco, host de midia, autodeclaracao) continuam
# valendo no mesmo arquivo. Sem a folga, 50 placeholders do proprio kit viravam falha falsa, e
# conferente que grita em cima de nada e conferente que ninguem le.
ROTULO_CURTO = 5


def _rotulo_de_rascunho(host):
    u"""Nenhum rotulo do host, fora o TLD, e comprido o bastante para identificar alguem?

    Mede o MAIOR rotulo, nao o registravel, porque sufixo publico composto (`pages.dev`,
    `com.br`) desloca qual rotulo e o nome: em `atelielinhafina.pages.dev` o nome do negocio
    e o primeiro, e em `pay.kirvano.com` e o do meio. Medir o maior acerta nos dois sem
    precisar da lista de sufixos publicos do mundo. O TLD fica de fora da conta porque ele e
    comprido por conta propria (`online`, `digital`) e nao diz nada de quem e o dono."""
    labs = host.lower().rstrip(".").split(".")[:-1]
    return bool(labs) and max(len(l) for l in labs) <= ROTULO_CURTO


def _host_permitido(host, do_codigo):
    if _host_de_ficcao(host):
        return True
    h = host.lower().rstrip(".")
    if h in do_codigo:
        return True
    primeiro = h.split(".")[0]
    if any(primeiro.startswith(r) for r in ROTULO_DE_CDN):
        return False          # CDN não herda: tem de casar o host inteiro, e não casou
    if _rotulo_de_rascunho(h):
        return True
    # A liberacao por dominio registravel FICA, mas so porque o buraco foi fechado na COLHEITA.
    # Antes, `pages.dev` e `vercel.app` entravam na lista de permitidos vindos de uma lista de
    # PALAVRAS-CHAVE do coletor, e dai o registravel liberava toda pagina hospedada naqueles
    # sufixos -- que e onde pagina de low ticket mora. Com a colheita exigindo contexto de rede,
    # o que entra sao endpoints de verdade (`pay.hotmart.com`, `pay.cakto.com.br`), e liberar
    # `payment.hotmart.com` ou `static.xx.fbcdn.net` por registravel e a resposta certa: e a
    # mesma plataforma com que o codigo fala. Medido depois do conserto:
    # `ofertareal.pages.dev` e `meusite.vercel.app` NAO passam.
    # E com UMA restricao de forma, que e o que fecha o buraco de vez: um host colhido NU -- igual
    # ao proprio registravel dele, sem subdominio -- libera SO A SI MESMO. Plataforma com que o
    # codigo realmente fala aparece com subdominio (`pay.hotmart.com`, `api.elevenlabs.io`,
    # `fonts.googleapis.com`); sufixo publico de hospedagem aparece nu, porque o que se cita e o
    # sufixo, nao um endereco. Entao `pages.dev` citado nu nao libera `ofertareal.pages.dev`, e
    # `pay.hotmart.com` libera `payment.hotmart.com`, que e a mesma plataforma.
    nus = {x for x in do_codigo if _registravel(x) == x}
    reg = {_registravel(x) for x in do_codigo if x not in nus}
    return _registravel(h) in reg


def _id_sintetico(t):
    u"""O identificador se LÊ como placeholder? (poucos distintos, repetição ou sequência)"""
    nu = t.lower().replace("-", "")
    if len(set(nu)) <= 6:
        return True
    if re.search(r"(.)\1{3,}", nu):
        return True
    return bool(re.search(r"123456|abcdef|0{3,}|deadbeef", nu))


def _arquivos_de_teste():
    u"""Todo arquivo de texto de `tests/`, fixture inclusa.

    `.html` e `.json` ja estao em TEXTO, entao as fixtures de `tests/dados/` entram aqui pela
    mesma porta dos `.py`: a conferencia nao pode depender de alguem lembrar de incluir a
    pasta de fixtures, que foi exatamente onde o vazamento morou."""
    for rel, p in _arquivos():
        if rel.startswith("tests/"):
            yield rel, p


def conf_dado_de_oferta(falhas):
    u"""9. Nenhum dado de oferta real em arquivo de teste ou fixture (ver o bloco acima o porquê)."""
    do_codigo = _hosts_do_codigo()
    for rel, p in _arquivos_de_teste():
        if _e_o_conferente(rel):
            continue
        bruto = _ler(p)
        # JSON embutido em HTML vem com as aspas escapadas: desescapa para a varredura ver os pares
        # chave/valor como eles são.
        txt = bruto.replace(chr(92) + '"', '"')

        def linha_de(pos):
            return txt[:pos].count("\n") + 1

        vistos = set()
        for m in _varre_hosts(txt):
            host = m.group(1)
            if host.lower() in vistos or _e_arquivo(host) or _host_permitido(host, do_codigo):
                continue
            vistos.add(host.lower())
            e_cdn = any(host.lower().split(".")[0].startswith(r) for r in ROTULO_DE_CDN)
            falhas.append(u"%s:%d aponta para %s: %s" % (
                rel, linha_de(m.start()), host,
                u"host de entrega de mídia de verdade (arquivo de alguém)" if e_cdn
                else u"domínio real; em teste só domínio reservado para ficção (example/exemplo/test/invalid)"))
        for m in _MAIL.finditer(txt):
            dom = m.group(1)
            # `marca@2x.png` nao e e-mail, e nome de arquivo; `x@y.z` e o
            # placeholder de sempre, e um rotulo de uma letra nao e a caixa de
            # ninguem. O que a regra persegue e e-mail de pessoa de verdade.
            if _e_arquivo(dom) or _host_de_ficcao(dom) or _rotulo_de_rascunho(dom) or ("@" + dom.lower()) in vistos:
                continue
            vistos.add("@" + dom.lower())
            falhas.append(u"%s:%d tem e-mail em %s: e-mail de teste só em domínio de ficção"
                          % (rel, linha_de(m.start()), dom))
        for rx, oque in ((_UUID, u"UUID de produto/oferta no gateway"),
                         (_OBJECTID, u"ObjectId de 24 hex (id de produto/oferta)")):
            for m in rx.finditer(txt):
                t = m.group(0)
                if _id_sintetico(t) or t.lower() in vistos:
                    continue
                vistos.add(t.lower())
                falhas.append(u"%s:%d tem %s (%s): id real; em teste o id tem de se ler como "
                              u"placeholder (repetição ou sequência)" % (rel, linha_de(m.start()), t, oque))
        for m in _PRECO.finditer(txt):
            centavos = m.group(3)
            if centavos.rstrip("0") == "":
                continue
            falhas.append(u"%s:%d tem %s=%s,%s: centavos não-redondos ao lado de chave de preço são "
                          u"precificação de oferta real; ficção usa valor redondo"
                          % (rel, linha_de(m.start()), m.group(1), m.group(2), centavos))
        for padrao, caixa in AUTODECLARA_CAPTURA:
            m = re.search(padrao, bruto, 0 if caixa else re.I)
            if not m:
                continue
            # A declaracao so acusa quando o que foi capturado e MATERIAL, e nao codigo do proprio
            # kit. `tests/test_camada_movimento.py` diz que os golden "foram capturados do
            # compor.py", que e modulo daqui: isso e procedencia honesta de um valor de ouro, e
            # reprovar ali seria proibir o teste de dizer de onde o numero dele veio. O que denuncia
            # material de alguem e a vizinhanca: a palavra `real`/`reais` colada na frase, ou o
            # caminho do garimpo, que por si so ja e dado do dono.
            volta = bruto[max(0, m.start() - 120):m.end() + 120]
            if not (re.search(r"rea(?:l|is)", volta, re.I) or re.search(r"GARIMPO/", volta)):
                continue
            falhas.append(u"%s:%d se declara captura de material real (%r): fixture e ficcao, e o "
                          u"caminho do garimpo citado ja e dado do dono"
                          % (rel, bruto[:m.start()].count(chr(10)) + 1, m.group(0)))


def conf_isencoes_vivas(falhas):
    u"""10. Toda isenção do GUARDAS ainda é necessária, e nenhuma cobre arquivo de dado.

    Por que existe: uma das três isenções originais escondia a marca do dono num arquivo publicado, e
    outra não cobria nada (inércia). Isenção que não é mais necessária é esconderijo de graça: o
    próximo que puser palavra proibida naquele arquivo não ouve nada do conferente.
    """
    for rel in sorted(GUARDAS):
        p = os.path.join(RAIZ, rel.replace("/", os.sep))
        if not os.path.exists(p):
            falhas.append(u"GUARDAS isenta %s, que não existe mais: tire a isenção" % rel)
            continue
        if not GUARDAS[rel].strip():
            falhas.append(u"GUARDAS isenta %s sem motivo escrito" % rel)
        if rel.startswith("tests/dados/") or "/dados/" in rel:
            falhas.append(u"GUARDAS isenta %s, que é arquivo de DADO: dado nunca precisa citar a "
                          u"palavra proibida, e isentá-lo esconde vazamento" % rel)
        txt = _ler(p)
        cita = any(re.search(pad, txt, re.I) for pad, _m in PROIBIDO) \
            or any(re.search(pad, txt) for pad, _o in SEGREDOS)
        if not cita:
            falhas.append(u"GUARDAS isenta %s, que não cita palavra proibida nem segredo nenhum: a "
                          u"isenção não serve para nada e abre um buraco" % rel)
            continue
        # PISO: a isenção é por LINHA, então ela tem de cobrir alguma. Cobrindo zero, ou ela está
        # morta, ou a forma da posição de padrão mudou e a isenção parou de valer sem ninguém ver --
        # e nos dois casos o certo é reprovar, não passar. Contador zerado é indistinguível de
        # árvore limpa, e nesta história isso já se disfarçou de verde três vezes.
        cobertas = _linhas_isentas(rel)
        if not cobertas:
            falhas.append(u"GUARDAS isenta %s, mas a isenção não cobre LINHA nenhuma: ou o arquivo "
                          u"deixou de citar na posição de padrão (tire a isenção), ou o "
                          u"reconhecimento de `_isenta` quebrou (conserte-o)" % rel)


# Caminhos que o `.gitignore` TEM de cobrir. Dois riscos, e os dois publicam dado de outra pessoa:
# quem instalou e depois publica o próprio fork comita o estado da operação dele; e é só porque
# estes caminhos ficam fora do pacote que o modo `instalacao` pode tolerar o resíduo do instalador.
# As duas ultimas entraram depois de um juiz de fora notar que a doc mandava descompactar o
# acervo em `~/.claude/skills`, onde a secao 7b do instalador ja deixou um LINK para dentro do
# kit: o `unzip` segue o link e grava o conteudo na arvore do clone git, e o `git pull` que o
# agente faz a cada ciclo passa a dar conflito. A doc foi acertada para descompactar num
# temporario, mas alguem vai descompactar por cima assim mesmo, e o kit tem de aguentar.
GITIGNORE_OBRIGATORIO = ("agentes.env", "logs/", "painel/dados/", "garimpo/estado/",
                         "coletor/node_modules/", "coletor/saida/", "fila/",
                         "skills/*/templates/", "skills/*/estilos/")


def conf_gitignore(falhas):
    u"""11. O .gitignore cobre o estado de execução e o resíduo de instalação."""
    p = os.path.join(RAIZ, ".gitignore")
    if not os.path.exists(p):
        falhas.append(u".gitignore não existe: o primeiro commit de quem instalou leva o estado da "
                      u"operação dele (env preenchido, logs, lotes do garimpo)")
        return
    linhas = [l.strip() for l in _ler(p).splitlines() if l.strip() and not l.startswith("#")]
    for alvo in GITIGNORE_OBRIGATORIO:
        nu = alvo.rstrip("/")
        if not any(l.rstrip("/") == nu or l.startswith(nu + "/") for l in linhas):
            falhas.append(u"o .gitignore não cobre %s: quem instalou e publicar o fork comita o "
                          u"estado da operação dele, e o modo --instalado deixa de ser seguro" % alvo)


# ------------------------------------------------------------------ fixture servida como produto
#
# Achado medindo o kit, e e um risco de outra familia: `painel/editor.py` MONTA o caminho de
# `tests/dados/edicao-exemplo.json` (`os.path.join(..., "tests", "dados", ...)`) e serve aquele
# arquivo como o exemplo do editor. Entao a fixture nao e fixture: ela e conteudo publicado. E
# ninguem aplicou nela a regua de conteudo -- ela foi julgada, quando foi, pela regua frouxa de
# "e so um teste". Foi assim que uma oferta inteira do dono (slug, narracao e texto do
# entregavel) ficou no pacote com cara de dado de teste.
#
# A regra, entao: codigo de producao nao carrega arquivo de `tests/`. Quem precisa de exemplo
# publica o exemplo como conteudo do kit, num lugar onde ele seja conferido como conteudo.
# So pega a STRING com aspas (`"tests"`, `"tests/..."`), nao a mencao em comentario ou
# docstring: dizer onde esta a trava (`# fixado em tests/test_limpar.py`) e documentacao boa, e
# reprovar por causa dela seria falha falsa em cima de dezenas de comentarios uteis.
_CARREGA_TESTS = re.compile(r"""["']tests["'/]""")


def conf_fixture_nao_e_conteudo(falhas):
    u"""12. Nenhum arquivo de `tests/` e carregado pelo codigo de producao."""
    for rel, p in _arquivos():
        if rel.startswith(("tests/", "conferencia/", "coletor/node_modules/")) or not rel.endswith((".py", ".js", ".mjs", ".cjs")):
            continue
        if _e_o_conferente(rel) or rel in ("rodar_testes.py",):
            continue
        txt = _ler(p)
        for m in _CARREGA_TESTS.finditer(txt):
            linha = txt[:m.start()].count("\n") + 1
            falhas.append(u"%s:%d carrega arquivo de tests/: fixture servida pelo codigo vira "
                          u"conteudo publicado, e e julgada pela regua de teste, que e a frouxa"
                          % (rel, linha))


# ------------------------------------------------- acervo da operacao no kit (tudo menos tests/)
#
# POR QUE ESTA CONFERENCIA EXISTE. Em 04/12 as 24 skills de metodo entraram no pacote, e com elas uma
# superficie que o conferente nao cobria. As conferencias de antes olhavam `tests/` (a 9) e PALAVRA
# (a 1): um auditor humano leu os 190 arquivos de `skills/` e achou DOZE blocos de vazamento que
# nenhuma das duas pegava - o inventario da carteira com id de checkout e de pixel, os dois sistemas
# do dono nomeados, logs com o slug de treze ofertas, nome de depoente real, e o tamanho do disco da
# maquina dele. Nada daquilo casava com uma palavra da lista PROIBIDO, e nada daquilo morava em
# `tests/`.
#
# Consertar os doze e metade do trabalho: a proxima skill que alguem acrescentar vaza do mesmo jeito,
# em silencio. Entao vale aqui o padrao que resolveu `tests/`: o criterio e FORMA, nao lista de nomes.
# Skill e METODO - como se faz. Acervo e o que a operacao FEZ, e acervo tem forma que metodo nao tem
# nenhuma razao de ter:
#
#   a) CAMINHO DE MAQUINA DE PESSOA. A pasta de usuario de um Windows ou de um Mac, um disco pessoal,
#      um disco do Windows montado no WSL. Metodo fala em `$OFERTAS_DIR`, `~/` ou caminho relativo;
#      caminho absoluto na maquina de alguem so existe porque foi copiado de uma sessao de trabalho.
#   b) SLUG DE OFERTA NUMERADA. `02-atlas-visual-de-alguma-coisa-latam-fr`: numero de ordem na
#      carteira, nome da oferta, e sufixo de pais ou idioma. E a forma do log de producao, e a LISTA
#      desses slugs e o catalogo de nichos de quem produziu.
#   c) IDENTIFICADOR DE GATEWAY. UUID, ObjectId de 24 hex, e o token que vem depois de `off=` ou de
#      `pay.<host>/`. Metodo cita o ENDPOINT da plataforma (e a conferencia 1 cuida da marca); id de
#      produto, de oferta ou de pixel e conta de alguem.
#   d) TAMANHO DE DISCO OU DE CARTEIRA DE QUEM ESCREVEU. "154 GB", "31 GB livres", "113 criativos",
#      "15 ofertas". Metodo diz quanto UMA peca ocupa e deixa a conta para quem instalou; numero
#      absoluto de GB ou de ofertas e medicao da maquina e do negocio de outra pessoa.
#   e) ATRIBUICAO DE DEPOIMENTO, e SO ela. Nome de PESSOA nao tem forma que o separe de um nome
#      proprio composto nas linguas deste kit, e isto foi MEDIDO aqui, tres vezes, antes de virar
#      esta linha:
#        1. "um nome perto de palavra de prova social" acusou `Arsenal de Mockups` e `Reino Unido`;
#        2. "dois nomes na mesma janela" acusou titulo de markdown, porque um titulo em Title Case
#           produz varios bigramas Maiuscula+Maiuscula de uma vez;
#        3. "rol de nomes separados so por barra ou virgula" - que era a forma do vazamento de
#           verdade, `depoimentos reais <nome>/<nome>/<nome>` - acusou `Dor Principal, Desejo
#           Principal, Pensamento Interno` (lista de campos de uma tabela) e `Pack Complet / Pack
#           Essentiel` (nomes de plano num glossario). Mesma forma, conteudo oposto.
#      Entao esta conferencia NAO persegue nome de pessoa, e isso esta dito aqui para ninguem se
#      enganar e achar que ela cobre: nome de depoente segue sendo trabalho da conferencia 1
#      (palavra proibida, quando o nome e conhecido) e de um leitor humano, que foi quem achou este
#      vazamento. O que sobra com forma limpa, e o que esta aqui, e a ASSINATURA: um nome logo
#      depois de travessao ou meio-ponto no comeco da linha, do jeito que se assina um depoimento.
#      Ela se desliga em arquivo que declara o exemplo como inventado, que e o conserto certo e nao
#      um escape.
#   f) HOST DE ENTREGA DE MIDIA. So ele, e NAO "dominio real" como na conferencia 9. A diferenca
#      e o que cada arvore e: em `tests/` tudo e ficcao, entao qualquer host de verdade sobra; em
#      `skills/` o metodo PRECISA citar fonte publica de pesquisa (um portal de governo, um forum,
#      um site de video) - proibir isso seria proibir o metodo. O que e propriedade de alguem e o
#      host que ENTREGA ARQUIVO: capa, video do anuncio, imagem de produto. Host de pagamento com
#      id de conta cai na regra (c), que e mais precisa.
#
# O QUE ESTA CONFERENCIA NAO PEGA, dito aqui para ninguem se enganar e achar que ela cobre tudo:
# nome de oferta ou de nicho SOLTO na prosa ("validado em Usinagem") nao tem forma nenhuma - sao duas
# palavras em portugues, iguais a qualquer outra. Isso continua sendo trabalho da conferencia 1
# (palavra proibida) e de um leitor humano. O que esta conferencia garante e que o acervo nao entre
# pelas seis formas acima, que foram por onde ele entrou.

_BARRA = chr(92)

_CAMINHO_DE_PESSOA = [
    (re.compile(r"[A-Za-z]:[\\/]{1,2}Users[\\/]{1,2}[A-Za-z0-9 ._-]{2,}[\\/]"),
     u"caminho na pasta de usuario de uma maquina Windows"),
    (re.compile(r"[D-Zd-z]:[\\/]{1,2}(?:Downloads|Documentos|Documents|Desktop|OneDrive)"),
     u"caminho de pasta pessoal num disco Windows"),
    (re.compile(r"/Users/[a-z0-9._-]{2,}/"), u"caminho na pasta de usuario de um Mac"),
    (re.compile(r"/mnt/[c-z]/"), u"caminho de disco do Windows montado no WSL"),
]

# Slug de producao: numero de ordem, nome com pelo menos dois pedacos, e sufixo de pais ou idioma.
_SLUG_DE_OFERTA = re.compile(
    r"(?<![a-z0-9-])m?\d{2,3}-(?:[a-z0-9]+-){2,}(?:latam|br|pt|es|en|fr|us|gb|au|ca|mx)(?![a-z0-9])")

# Token de oferta ou de produto dentro do link do gateway.
_ID_DE_GATEWAY = [
    (re.compile(r"\b(?:off|offer|offerCode|produto|product_id)=([A-Za-z0-9]{6,})"),
     u"codigo de oferta no link do checkout"),
    (re.compile(r"pay\.[a-z0-9.-]+/([A-Za-z0-9]{8,})"),
     u"codigo de produto no link do checkout"),
]

# Numero absoluto que mede a maquina ou a carteira de quem escreveu. A palavra de medicao tem de
# estar COLADA no numero (80 caracteres para GB, 60 para contagem), e nao em qualquer lugar do
# paragrafo: metodo tambem fala em GB e em quantidade, mas numa CONTA derivada ("8 GB dao uns 17
# criativos"), e acusar essa conta seria proibir o metodo de explicar o proprio teto. O que
# denuncia medicao de maquina alheia e a palavra que so faz sentido olhando UM disco: quanto esta
# livre, quanto esta usado, a porcentagem. E o que denuncia carteira alheia e o possessivo.
_TAMANHO_DA_OPERACAO = [
    (re.compile(r"\b\d{2,4}\s?(?:GB|TB)\b"), 80,
     u"tamanho de disco da maquina de quem escreveu",
     (u"livres", u"livre no", u"usado", u"ocupado", u"% us", u"parti\u00e7\u00e3o", u"particao")),
    (re.compile(r"\b\d{2,4}\s+(?:criativos|ofertas|ocorrencias|ocorr\u00eancias)\b"), 60,
     u"tamanho da carteira de quem escreveu",
     (u"carteira", u"nossas", u"nossos", u"temos", u"da opera\u00e7\u00e3o", u"da operacao",
      u"sa\u00edram", u"sairam")),
]

# O que conta como nome: duas palavras em maiuscula, com um conector opcional no meio.
_UM_NOME = (u"[A-Z\u00c0-\u00dd][a-z\u00e0-\u00ff]{2,}"
            u"(?:\\s+(?:d[aeo]s?|e|del|de la)\\s+[A-Z\u00c0-\u00dd][a-z\u00e0-\u00ff]{2,})?"
            u"\\s+[A-Z\u00c0-\u00dd][a-z\u00e0-\u00ff]{2,}")

# A ATRIBUICAO: o nome logo depois do travessao, do meio-ponto ou do hifen no comeco da linha.
# O HIFEN SIMPLES saiu do conjunto. Assinatura de depoimento usa travessao ou meio-ponto;
# hifen no comeco da linha e marcador de lista em markdown e PARAMETRO em PowerShell --
# `- Method Get` virava "nome de depoente" assim que `.ps1` entrou na varredura. A regra
# perseguia a forma errada, e era falha falsa no lugar de vazamento.
_ATRIBUICAO = re.compile(u"(?m)^\\s*[\\u2014\\u2013\\u00b7]\\s*(" + _UM_NOME + u")\\s*(?:[,\\u00b7]|$)")

# Palavra que declara o exemplo como inventado: num arquivo que diz isso, nome proprio e personagem.
_DECLARA_FICCAO = (u"ficticio", u"fict\u00edcio", u"ficticia", u"fict\u00edcia", u"ficticios",
                   u"fict\u00edcios", u"inventado", u"inventada", u"inventados", u"inventadas",
                   u"ficcao", u"fic\u00e7\u00e3o")


def _arquivos_fora_de_tests():
    u"""Todo arquivo de texto do kit menos `tests/`.

    O escopo ja foi so `skills/`, e era um erro de desenho: as duas conferencias de forma (a 9 e
    esta) herdaram cada uma o escopo do incidente que as criou -- a 9 nasceu de um vazamento em
    `tests/`, esta nasceu de um vazamento em `skills/` -- e com isso `motor/`, `construcao/`,
    `painel/`, `manutencao/`, `garimpo/`, `agente.py` e `despachante.py`, que sao a maior parte do
    pacote, nao passavam por varredura de forma nenhuma. Um juiz de fora rodou esta conferencia
    solta no resto da arvore e achou DOZE vazamentos de verdade (tamanho do disco do dono, contagem
    da carteira dele, slugs de oferta dele), todos em docstring e comentario de codigo de producao.

    `tests/` continua de fora, e so ele: la manda a conferencia 9, que e MAIS severa (naquela arvore
    tudo e ficcao, entao ela exige dominio reservado e id que se leia como placeholder). Duas
    conferencias na mesma arvore so fariam o mesmo achado aparecer duas vezes."""
    for rel, p in _arquivos():
        if not rel.startswith("tests/"):
            yield rel, p


def conf_acervo_em_skills(falhas):
    u"""13. Nenhum acervo da operacao no kit, fora de `tests/` (ver o bloco acima o porque)."""
    do_codigo = _hosts_do_codigo()
    # PISO, pelo mesmo motivo da 7: uma varredura que nao abriu arquivo nenhum sai `ok` e e
    # indistinguivel de uma arvore limpa. Se o filtro de arquivos quebrar -- e ele ja quebrou,
    # quando `tests/` passou a ser casado em qualquer nivel --, isto avisa em vez de mentir.
    _vistos = 0
    for rel, p in _arquivos_fora_de_tests():
        # Este arquivo guarda as FORMAS como padrao, em varios formatos, e parte dos achados desta
        # conferencia e por arquivo e nao por linha -- `_isenta` nao se aplica a eles. Fica de fora
        # inteiro, mas o buraco antigo fechou: as conferencias 1, 2 e 15 agora LEEM este arquivo,
        # entao marca do dono, segredo e endereco de pacote colados aqui sao acusados.
        if _e_o_conferente(rel):
            continue
        _vistos += 1
        txt = _ler(p)
        baixo = txt.lower()
        declara_ficcao = any(x in baixo for x in _DECLARA_FICCAO)
        vistos = set()

        def linha_de(pos, _t=txt):
            return _t[:pos].count(chr(10)) + 1

        # (a) caminho de maquina de pessoa - um achado por arquivo basta para mandar consertar
        for rx, oque in _CAMINHO_DE_PESSOA:
            m = rx.search(txt)
            if m:
                falhas.append(u"%s:%d tem '%s': %s. Metodo usa $OFERTAS_DIR, ~/ ou caminho relativo"
                              % (rel, linha_de(m.start()), m.group(0)[:60], oque))
                break

        # (b) slug de oferta numerada com sufixo de pais ou idioma
        achados = []
        for m in _SLUG_DE_OFERTA.finditer(txt):
            if m.group(0) not in achados:
                achados.append(m.group(0))
        if achados:
            falhas.append(u"%s tem %d slug(s) de oferta de producao (%s%s): a lista deles e o "
                          u"catalogo de nichos de quem produziu, nao metodo"
                          % (rel, len(achados), u", ".join(achados[:3]),
                             u", ..." if len(achados) > 3 else u""))

        # (c) identificador de gateway
        for rx, oque in _ID_DE_GATEWAY:
            for m in rx.finditer(txt):
                t = m.group(1)
                if _id_sintetico(t) or t.lower() in vistos:
                    continue
                vistos.add(t.lower())
                falhas.append(u"%s:%d tem %s (%s): id de conta de alguem; num exemplo ele tem de se "
                              u"ler como placeholder" % (rel, linha_de(m.start()), oque, t))
        for rx, oque in ((_UUID, u"UUID de produto/oferta no gateway"),
                         (_OBJECTID, u"ObjectId de 24 hex (id de produto, oferta ou pixel)")):
            for m in rx.finditer(txt):
                t = m.group(0)
                if _id_sintetico(t) or t.lower() in vistos:
                    continue
                vistos.add(t.lower())
                falhas.append(u"%s:%d tem %s (%s): id de conta de alguem; num exemplo ele tem de se "
                              u"ler como placeholder" % (rel, linha_de(m.start()), oque, t))

        # (d) tamanho de disco ou de carteira de quem escreveu
        for rx, janela, oque, perto in _TAMANHO_DA_OPERACAO:
            achou = False
            for m in rx.finditer(txt):
                volta = baixo[max(0, m.start() - janela):m.end() + janela]
                if not any(x in volta for x in perto):
                    continue
                falhas.append(u"%s:%d diz '%s': %s. Metodo diz quanto UMA peca ocupa e deixa a conta "
                              u"para quem instalou" % (rel, linha_de(m.start()), m.group(0), oque))
                achou = True
                break
            if achou:
                continue

        # (e) depoente com nome proprio, em arquivo que nao declara o exemplo como inventado
        if not declara_ficcao:
            for m in _ATRIBUICAO.finditer(txt):
                falhas.append(u"%s:%d assina '%s': nome de depoente, e este arquivo nao diz que o "
                              u"exemplo e ficticio" % (rel, linha_de(m.start()), m.group(1)))
                break

        # (f) host de entrega de midia
        for m in _varre_hosts(txt):
            host = m.group(1)
            if host.lower() in vistos or _e_arquivo(host):
                continue
            if not any(host.lower().split(".")[0].startswith(r) for r in ROTULO_DE_CDN):
                continue                       # fonte publica de pesquisa: o metodo precisa citar
            if _host_permitido(host, do_codigo):
                continue
            vistos.add(host.lower())
            falhas.append(u"%s:%d aponta para %s: host de entrega de midia de verdade (arquivo de "
                          u"alguem). Num exemplo, o arquivo e de ficcao ou nao tem host"
                          % (rel, linha_de(m.start()), host))
    if not _vistos:
        falhas.append(u"esta confereencia nao abriu NENHUM arquivo: o filtro dela quebrou, e um "
                      u"`ok` daqui nao quer dizer nada")


# ------------------------------------------------- o que o codigo procura dentro de SKILLS_DIR
#
# POR QUE ESTA CONFERENCIA EXISTE. Um juiz de fora achou o defeito que todas as treze anteriores
# deixaram passar, e ele nao era vazamento: era o kit NAO FUNCIONAR. O `instalar.sh` liga as skills
# em `~/.claude/skills`, que e onde a CLI do Claude procura; mas `SKILLS_DIR` vinha com
# `~/skills` no molde do ambiente e no padrao do `motor/config.py`. Os dois caminhos eram
# plausiveis, cada arquivo sozinho estava certo, e nada no pacote comparava um com o outro.
#
# O resultado era o pior tipo de falha: a CLI ACHAVA a skill (o link estava la) e o motor NAO
# achava o script dela. `motor/codex_cli.py` chamava `[sys.executable, config.RODAR_CODEX, pasta]`
# sobre um arquivo inexistente, o interpretador saia com "can't open file", e TODO passo de imagem
# morria -- duas fases depois do passo que o operador estava olhando, com uma mensagem que nao diz
# o motivo. A Conferencia final do INSTALAR.md conferia `ls ~/.claude/skills | wc -l`, que era
# justamente o lado que estava certo.
#
# A FORMA QUE PEGA ISSO: todo caminho que o codigo de producao monta a partir de `SKILLS_DIR` nomeia
# uma skill e um arquivo dentro dela. Ou esse arquivo EXISTE em `skills/<nome>/...`, ou o codigo tem
# SAIDA para a ausencia dele -- a mesma forma que ja vale para o env dentro de `skills/`. Caminho
# que nao existe e que NINGUEM guarda e o que mata o passo sem dizer o motivo, e so isso reprova.
#
# A saida existe de verdade em pelo menos um lugar, e e por isso que a regra tem esta metade:
# `painel/estilos.py` monta o `catalogo.md` do arsenal, que NAO vem no pacote de proposito (e o
# catalogo do acervo, que a FASE A da skill cria), e guarda a ausencia com `os.path.exists` antes
# de ler. Ali o passo nao morre: a tela so fica sem as descricoes. Exigir o arquivo seria exigir o
# conteudo dentro do pacote, que e justamente o que o dono decidiu tirar.
#
# Esta conferencia nao mede diretorio nenhum da maquina: ela compara o que o CODIGO pede com o que o
# PACOTE tem. Por isso vale igual antes e depois de instalar, e vale rodada de dentro de qualquer
# pasta.

# `os.path.join(config.SKILLS_DIR, "a", "b", ...)` e a forma; os pedacos vem entre aspas.
_CAMINHO_EM_SKILLS = re.compile(
    r"""os\.path\.join\(\s*(?:config\.)?SKILLS_DIR\s*,\s*((?:u?["'][^"']+["']\s*,?\s*)+)\)""")
_PEDACO = re.compile(r"""u?["']([^"']+)["']""")


def _tem_saida_para_a_ausencia(txt, m):
    u"""O arquivo guarda a ausencia deste caminho?

    Duas formas, as duas comuns e as duas honestas: ou o `os.path.join` esta DENTRO de um teste de
    existencia, ou ele foi atribuido a um NOME e esse nome aparece dentro de um teste de existencia
    em algum lugar do mesmo arquivo. Nao vale guarda noutro arquivo: quem le o caminho e quem tem
    de saber que ele pode faltar."""
    testes = ("os.path.exists(", "os.path.isfile(", "os.path.isdir(")
    # (1) a montagem esta dentro do proprio teste
    antes = txt[max(0, m.start() - 40):m.start()]
    if any(x in antes for x in testes):
        return True
    # (2) a montagem foi atribuida a um nome, e o nome e testado em algum lugar do arquivo
    linha_ini = txt.rfind(chr(10), 0, m.start()) + 1
    atrib = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", txt[linha_ini:m.start()])
    if atrib:
        nome = atrib.group(1)
        if any((x + nome) in txt for x in testes):
            return True
        # (3) a guarda esta sobre um caminho DERIVADO da constante. `construcao/app_upsell.py`
        # monta `TEMPLATES` e guarda `os.path.join(TEMPLATES, template)` -- a saida existe e e a
        # certa, so nao esta sobre o nome original. Exigir a guarda no nome exato poria falha
        # falsa no lugar de defeito, que e o pior resultado de uma confereencia.
        for d in re.finditer(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*os\.path\.join\(\s*" + re.escape(nome), txt):
            if any((x + d.group(1)) in txt for x in testes):
                return True
        # (4) o caminho e entregue a uma funcao cujo SUCESSO e conferido na linha seguinte
        # (`ok, recado = EA.criar(pasta, template)` e logo abaixo `if not ok: return recado`).
        # Delegar a guarda e saida legitima: quem instalou recebe o recado, nao um traceback.
        depois = txt[m.end():m.end() + 400]
        if re.search(r"\b" + re.escape(nome) + r"\b", depois) and re.search(
                r"(?:if\s+not\s+ok|,\s*recado\s*=|except|if\s+not\s+[a-z_]+\s*:)", depois):
            return True
    return False


def conf_skills_dir_resolve(falhas):
    u"""14. Todo caminho que o codigo monta sob `SKILLS_DIR` existe em `skills/` (bloco acima)."""
    dir_skills = os.path.join(RAIZ, "skills")
    if not os.path.isdir(dir_skills):
        return                      # kit sem skills embarcadas: a confereencia 7 ja cobra isso

    # (a) o padrao do codigo e o do molde tem de ser O MESMO lugar, e o mesmo que o instalador liga
    padroes = {}
    cfg = os.path.join(RAIZ, "motor", "config.py")
    if os.path.exists(cfg):
        m = re.search(r"""SKILLS_DIR\s*=\s*os\.environ\.get\(["']SKILLS_DIR["']\)\s*or\s*"""
                      r"""os\.path\.join\(HOME\s*,\s*((?:u?["'][^"']+["']\s*,?\s*)+)\)""", _ler(cfg))
        if m:
            padroes["motor/config.py"] = "/".join(_PEDACO.findall(m.group(1)))
    molde = os.path.join(RAIZ, "agentes.env.exemplo")
    if os.path.exists(molde):
        m = re.search(r"(?m)^SKILLS_DIR=(\S+)\s*$", _ler(molde))
        if m:
            v = m.group(1).rstrip("/")
            padroes["agentes.env.exemplo"] = v.split("/home/agentes/")[-1] if "/home/agentes/" in v else v
    # O instalador liga as skills no diretorio de CADA conta do Claude (secao 7b), e o caminho fixo
    # mora no molde das contas, nao no script. Entao a comparacao se faz com o molde: o `dir` da
    # primeira conta mais `/skills` e para onde o instalador liga.
    contas = os.path.join(RAIZ, "manutencao", "_contas.exemplo.json")
    inst = os.path.join(RAIZ, "instalar.sh")
    if os.path.exists(contas) and os.path.exists(inst) and "/skills/$_n" in _ler(inst):
        try:
            prim = ((json.loads(_ler(contas)).get("claude") or [{}])[0] or {}).get("dir") or ""
        except Exception:
            prim = ""
        if prim:
            v = prim.rstrip("/") + "/skills"
            padroes["instalar.sh (secao 7b) + _contas.exemplo.json"] = (
                v.split("/home/agentes/")[-1] if "/home/agentes/" in v else v)
    if len(set(padroes.values())) > 1:
        falhas.append(u"SKILLS_DIR aponta para lugares DIFERENTES: %s. A CLI acha a skill por um "
                      u"caminho e o motor procura o script dela por outro, e o passo morre sem "
                      u"dizer o motivo"
                      % u"; ".join(u"%s -> ~/%s" % (k, v) for k, v in sorted(padroes.items())))

    # (b) todo caminho montado sob SKILLS_DIR existe dentro de `skills/`
    for rel, p in _arquivos():
        if not rel.endswith(".py") or rel.startswith(("tests/", "skills/")) or _e_o_conferente(rel):
            continue
        txt = _ler(p)
        for m in _CAMINHO_EM_SKILLS.finditer(txt):
            pedacos = _PEDACO.findall(m.group(1))
            if not pedacos:
                continue
            alvo = os.path.join(dir_skills, *pedacos)
            if os.path.exists(alvo):
                continue
            # pasta de CONTEUDO (templates/, estilos/, o acervo) nasce vazia de proposito: a
            # confereencia 7 e a doc ja dizem isso, e exigi-la aqui seria exigir o conteudo no pacote.
            if any(x in ("templates", "estilos", "acervo") for x in pedacos[1:]):
                # Pasta de CONTEUDO nasce vazia de proposito, entao a EXISTENCIA e dispensada --
                # mas a SAIDA nao. A versao anterior dispensava as duas, e com isso
                # `construcao/estilo.py` chegou a fazer `os.listdir` numa pasta que nao existe e
                # estourar num kit zerado. A regra desta confereencia e "existe OU tem saida": a
                # excecao so pode perdoar a primeira metade.
                if _tem_saida_para_a_ausencia(txt, m):
                    continue
                linha = txt[:m.start()].count(chr(10)) + 1
                falhas.append(u"%s:%d monta SKILLS_DIR/%s, que e pasta de conteudo e nasce vazia, "
                              u"e o codigo nao guarda a ausencia: estoura num kit zerado"
                              % (rel, linha, u"/".join(pedacos)))
                continue
            if _tem_saida_para_a_ausencia(txt, m):
                continue
            linha = txt[:m.start()].count(chr(10)) + 1
            falhas.append(u"%s:%d monta SKILLS_DIR/%s, skills/%s nao existe no pacote e o codigo "
                          u"nao guarda a ausencia: o passo que usa esse caminho morre sem dizer o "
                          u"motivo" % (rel, linha, u"/".join(pedacos), u"/".join(pedacos)))



# --------------------------------------------- o endereco do pacote sai do indice, nao de literal
#
# POR QUE ESTA CONFERENCIA EXISTE. O material do arsenal mudou de endereco DUAS vezes num unico dia:
# de um Release `arsenal-v1` para um `arsenal-v2`, e depois para o proprio dominio do site, com o
# `base_url` do indice vazio (que pelo contrato quer dizer "resolva contra a raiz do site"). Toda
# URL de pacote escrita a mao no kit teria quebrado nas duas vezes, apontando para 404 sem aviso
# nenhum -- e quem instalou so descobriria no passo que precisa do template.
#
# Ha uma segunda razao, independente, e as duas apontam para a mesma solucao: o endereco de
# armazenamento carrega o nome de quem publica, e esse nome esta na lista PROIBIDO justamente para
# nao viajar no pacote. Resolvendo o endereco em tempo de execucao, nenhuma das duas coisas
# acontece, e o kit nao precisa ser regerado quando o material mudar de lugar de novo.
#
# A FORMA: o kit pode nomear o SITE e o `index.json` dele a vontade, e precisa, porque e de la que
# tudo sai. O que ele nao pode conter e o endereco de um PACOTE: o caminho que a release do
# GitHub usa para servir anexo, ou URL que termine no proprio arquivo compactado. Essa e
# exatamente a diferenca que o contrato existe para manter -- e os dois padroes estao escritos
# na lista abaixo, que e o unico lugar deste arquivo onde eles podem aparecer por extenso.

_ENDERECO_DE_PACOTE = [
    (re.compile(r"releases/download"), u"caminho de release"),
    (re.compile(r"https?://[^\s\"'`)\]]+\.zip"), u"URL que termina no proprio arquivo"),
]


def conf_endereco_do_pacote(falhas):
    u"""15. Nenhum endereco de pacote escrito a mao (ver o bloco acima o porque)."""
    for rel, p in _arquivos():
        txt = _ler(p)
        for rx, oque in _ENDERECO_DE_PACOTE:
            m = rx.search(txt)
            if not m:
                continue
            if _isenta(rel, txt, m.start()):
                continue          # o padrao esta aqui como padrao a procurar, e so essa linha e isenta
            linha = txt[:m.start()].count(chr(10)) + 1
            falhas.append(u"%s:%d tem '%s' (%s): o endereco do pacote sai do `base_url` do "
                          u"index.json em tempo de execucao, nunca de literal — ele ja mudou duas "
                          u"vezes e carrega o nome de quem publica"
                          % (rel, linha, m.group(0)[:70], oque))
            break


# ------------------------------------------- modelo que a propria doc do kit diz que nao e aceito
#
# O `rodar_codex.py` vinha com `gpt-5.6-sol` como PADRAO, e o `SKILL.md` da mesma skill, 100 linhas
# abaixo, diz que a CLI nao aceita esse modelo e que `-m gpt-5.5` e obrigatorio. Quem rodasse o
# script sem bandeira -- que e o jeito documentado de rodar -- pegava o modelo que a doc recusa.
#
# Trocar o padrao e conserto de uma vez: no proximo modelo os dois divergem de novo. Entao a lista
# de recusados NAO esta escrita aqui. Ela e COLHIDA da documentacao do proprio kit, como
# `_hosts_do_codigo()` colhe host do codigo: a frase que recusa tem forma (`nao aceita`), e os nomes
# recusados estao entre acentos graves perto dela. Doc e padrao passam a nao poder divergir.
_RX_FRASE_RECUSA = re.compile(u"n[\u00e3a]o\\s+aceit[ao]m?", re.I)
_RX_NOME_ENTRE_CRASES = re.compile(u"`([A-Za-z][A-Za-z0-9._-]{2,40})`")
_RX_CARA_DE_MODELO = re.compile(u"^(gpt|o[0-9]|claude|gemini|llama|sonnet|opus|haiku|codex)[A-Za-z0-9._-]*$", re.I)
_RX_PADRAO_DE_MODELO = [
    re.compile(u"""environ\\.get\\(\\s*["'][A-Z_]*MODEL[A-Z_]*["']\\s*,\\s*["']([^"']+)["']"""),
    re.compile(u"--modelo[ =]+([A-Za-z][A-Za-z0-9._-]+)"),
    re.compile(u"""\\s-m[ =]+["']?([A-Za-z][A-Za-z0-9._-]+)"""),
]


# Onde uma oracao acaba. A janela da colheita respeita isto em vez de contar caracteres: foi o
# defeito da primeira versao, que numa frase como "pede `X`, que a CLI nao aceita; use `Y`" colhia
# tambem o `Y` -- o modelo RECOMENDADO -- como se fosse recusado.
_RX_LIMITE_DE_ORACAO = re.compile(u"[;:" + chr(10) + u"]|\\.\\s")


def _oracao_da_recusa(txt, ini, fim):
    u"""O trecho que a frase de recusa de fato fala sobre.

    Dois pedacos, e os dois param no limite da oracao: o que vem ANTES da frase (a forma comum --
    "o app pede `X` e `Y`, que a CLI nao aceita") e o que vem LOGO DEPOIS dela, sem atravessar
    pontuacao ("a CLI nao aceita `X`."). O que esta depois de um `;` ou de um ponto e outra oracao,
    e ali e onde mora a recomendacao.
    """
    antes = txt[max(0, ini - 400):ini]
    corte = None
    for m in _RX_LIMITE_DE_ORACAO.finditer(antes):
        corte = m.end()
    if corte is not None:
        antes = antes[corte:]
    depois = txt[fim:fim + 200]
    m = _RX_LIMITE_DE_ORACAO.search(depois)
    if m:
        depois = depois[:m.start()]
    return antes + u" " + depois


def _modelos_recusados():
    u"""Nomes de modelo que a doc do kit diz que NAO sao aceitos, colhidos dela."""
    fora = {}
    for rel, p in _arquivos():
        # `tests/` em qualquer nivel fica fora: a frase de recusa que mora num teste e MATERIAL DE
        # PROVA, nao documentacao do kit. Deixar entrar repetiria o defeito que a colheita de hosts
        # teve -- fixture decidindo o que o codigo de producao pode usar.
        if "tests/" in rel or _e_o_conferente(rel):
            continue
        txt = _ler(p)
        for m in _RX_FRASE_RECUSA.finditer(txt):
            janela = _oracao_da_recusa(txt, m.start(), m.end())
            for n in _RX_NOME_ENTRE_CRASES.findall(janela):
                if _RX_CARA_DE_MODELO.match(n):
                    fora.setdefault(n.lower(), u"%s:%d" % (rel, txt[:m.start()].count(chr(10)) + 1))
    return fora


def conf_modelo_recusado(falhas):
    u"""16. Nenhum padrao nem exemplo do kit aponta modelo que o kit diz que nao e aceito."""
    recusados = _modelos_recusados()
    houve_frase = False
    vistos = 0
    for rel, p in _arquivos():
        txt = _ler(p)
        if _RX_FRASE_RECUSA.search(txt):
            houve_frase = True
        if _e_o_conferente(rel):
            continue
        vistos += 1
        for rx in _RX_PADRAO_DE_MODELO:
            for m in rx.finditer(txt):
                valor = m.group(1)
                onde = recusados.get(valor.lower())
                if not onde:
                    continue
                falhas.append(u"%s:%d usa o modelo '%s' como padrao ou exemplo, e %s diz que ele "
                              u"nao e aceito: rodar sem bandeira tem de dar o que a CLI aceita"
                              % (rel, txt[:m.start()].count(chr(10)) + 1, valor, onde))
    # PISO: a doc fala de modelo recusado e a colheita achou zero? Entao o reconhecimento quebrou,
    # e uma conferencia que nao acha o que procura tem de REPROVAR, nao passar.
    if houve_frase and not recusados:
        falhas.append(u"a doc do kit tem frase de modelo nao aceito, mas a colheita desta "
                      u"conferencia achou ZERO nome: o reconhecimento dela quebrou")
    if not vistos:
        falhas.append(u"esta conferencia nao abriu NENHUM arquivo: o filtro dela quebrou")


CONFERENCIAS = [
    (u"nada particular do dono sobrou", conf_proibido),
    (u"nenhum segredo", conf_segredos),
    (u"nenhum dado de operação real", conf_dado_de_operacao),
    (u"fluxos válidos", conf_fluxos_validos),
    (u"env completo e sem valor preenchido", conf_env_completo),
    (u"INSTALAR.md cobre os quatro passos", conf_instalar),
    (u"skills dos fluxos declaradas", conf_skills_declaradas),
    (u"todo módulo importa", conf_importa),
    (u"nenhum dado de oferta real em teste ou fixture", conf_dado_de_oferta),
    (u"toda isenção do GUARDAS ainda é necessária", conf_isencoes_vivas),
    (u"o .gitignore cobre o estado e o resíduo de instalação", conf_gitignore),
    (u"nenhuma fixture de tests/ é servida como conteúdo", conf_fixture_nao_e_conteudo),
    (u"nenhum acervo da operação no kit (fora de tests/)", conf_acervo_em_skills),
    (u"o que o código procura em SKILLS_DIR existe no pacote", conf_skills_dir_resolve),
    (u"o endereço do pacote do arsenal sai do índice", conf_endereco_do_pacote),
    (u"nenhum padrão aponta modelo que o kit diz que não é aceito", conf_modelo_recusado),
]


def main():
    global RAIZ
    # Conferente não deixa marca: sem isto o import da conferência 8 escreve __pycache__ na árvore
    # conferida, e numa árvore só-leitura (a base de origem) isso é escrever onde não se pode.
    sys.dont_write_bytecode = True
    if "--raiz" in sys.argv:
        RAIZ = os.path.abspath(sys.argv[sys.argv.index("--raiz") + 1])
    if "--lista" in sys.argv:
        print(PAGINAS_BONS_VIZINHOS)
        for i, (nome, _f) in enumerate(CONFERENCIAS, 1):
            print(u"%d. %s" % (i, nome))
        return 0
    print(u"raiz: %s" % RAIZ)
    print(u"modo: %s %s" % (_modo(), u"(pacote a publicar: resíduo de instalação reprova)"
                            if _modo() == "pacote" else
                            u"(árvore instalada: resíduo esperado do instalar.sh não reprova)"))
    print()
    total = 0
    for nome, funcao in CONFERENCIAS:
        falhas = []
        funcao(falhas)
        total += len(falhas)
        print(u"%s %s" % (u"ok  " if not falhas else u"FALHA", nome))
        for f in falhas[:20]:
            print(u"      - " + f)
        if len(falhas) > 20:
            print(u"      - (e mais %d)" % (len(falhas) - 20))
    print()
    if total:
        print(u"REPROVOU: %d problema(s). Conserte o kit; não afrouxe a conferência." % total)
        return 1
    print(u"PASSOU: o kit está limpo para publicar.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
