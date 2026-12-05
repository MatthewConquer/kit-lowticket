# -*- coding: utf-8 -*-
"""O que a promoção de um order bump a oferta própria precisa saber da mãe e do bloco do bump.

Só leitura e síntese: nada aqui escreve em disco, e nada aqui decide se vale promover, que é
decisão do operador no painel (docs/superpowers/specs/2026-11-05-promover-bump-design.md).

    tese(oferta_dir, bump_id)        -> a tese de vender sozinho do bump, com a objeção que resolve
    descricao(oferta_dir, bump_id)   -> a descrição do bump, que é o que existe quando a tese não existe
    estilo_da_mae(oferta_dir)        -> a folha que a oferta de origem ingeriu, pelo docs/07-estilo.md
    instrucoes(b, pasta, n, unidade) -> o texto de entrada.instrucoes da oferta que sai do bump
    alvo(oferta_dir, titulo)         -> (peças da oferta mãe, unidade no singular, de onde o número saiu)
    planilha(oferta_dir, bump_id)    -> True quando o bump é planilha, que não vira oferta por este caminho
    headline(nome, alvo_n)           -> o nome do bump com o número trocado pelo alvo
    unidade_do_bump(nome, padrao)    -> a unidade da peça do bump, ou a da mãe quando é a mesma
    modelagem(bump, tese_txt, alvo_n) -> a modelagem sintetizada da oferta promovida
"""
import io, os, re, unicodedata
from construcao import bumps as B

# O passo bumps pede "por que venderia sozinho" e "objeção que resolve" como texto livre, então cada
# rodada escreveu de um jeito. Os quatro formatos que existem em disco em 05/11/2026: com dois-pontos,
# como cabeçalho solto com o texto nas linhas de baixo, com ponto final no rótulo, e com o rótulo
# traduzido e grudado no do público ("Public vers lequel il porte le mécanisme, et pourquoi il se
# vendrait seul :"). Por isso o rótulo é procurado como miolo em qualquer lugar da linha, nunca como
# começo dela.
# Rotulo em idioma que nao esta aqui devolve tese vazia, e o cartao mostra isso ao operador como
# "este bump nao tem tese de vender sozinho escrita": degrada a vista, nunca em silencio.
ROTULOS_SOZINHO = (u"venderia sozinho", u"vendrait seul")
ROTULOS_OBJECAO = (u"objecao que resolve",)
ROTULOS_DESCRICAO = (u"descricao", u"descripcion", u"description")
# a linha que o docs/08-entregavel.md abre dizendo o que o produto é: '**Produto:** +100 Cartilhas'
ROTULOS_PRODUTO = (u"produto", u"produit", u"producto", u"product")

_RX_ABRE = re.compile(u"^[\\s*:.,;)\\]»-]+")
_RX_OUTRO_ROTULO = re.compile(u"^[-*>+]*\\s*\\*\\*")


def _simples(s):
    """A linha sem acento e em minúscula, com o MESMO comprimento da original.

    O comprimento é o ponto: a posição achada aqui vale na linha crua, então o corte do rótulo não
    perde o negrito nem a pontuação que vêm depois dele.
    """
    out = []
    for ch in s or u"":
        d = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode("ascii")
        out.append(d[:1] if d else u" ")
    return u"".join(out).lower()


def _fim_do_rotulo(linha, rotulos):
    """A posição onde o rótulo acaba, quando a linha traz um deles; None quando não traz."""
    s = _simples(linha)
    for r in rotulos:
        i = s.find(r)
        if i >= 0:
            return i + len(r)
    return None


def _valor(linhas, i, fim):
    """O texto do campo: o resto da linha do rótulo; vazio, as linhas de baixo até o próximo rótulo."""
    resto = _RX_ABRE.sub(u"", linhas[i][fim:]).strip().strip(u"*").strip()
    if resto:
        return resto
    juntas = []
    for ln in linhas[i + 1:]:
        if not ln.strip():
            if juntas:
                break
            continue
        if ln.strip().startswith(u"#") or _RX_OUTRO_ROTULO.match(ln.strip()):
            break
        juntas.append(ln.strip())
    return u" ".join(juntas).strip()


def tese(oferta_dir, bump_id):
    """A tese de vender sozinho do bump, com a objeção que ele resolve, uma linha cada.

    Vazio quando o rótulo não existe, que é o caso dos documentos legados e dos bumps do concorrente:
    a tese nunca foi escrita para eles, e isso é fato a mostrar ao operador, não erro a estourar.
    """
    linhas = (B.bloco(oferta_dir, bump_id) or u"").splitlines()
    partes = []
    for rotulos in (ROTULOS_SOZINHO, ROTULOS_OBJECAO):
        for i, ln in enumerate(linhas):
            fim = _fim_do_rotulo(ln, rotulos)
            if fim is None:
                continue
            v = _valor(linhas, i, fim)
            if v:
                partes.append(v)
            break
    return u"\n".join(partes)


# A contagem de páginas não é a contagem de peças: o índice da mãe diz "123 páginas no total; 101
# cartilhas", e quem a oferta promete é a cartilha. Bloco, módulo e seção são estrutura da folha.
_STOP_UNIDADE = (u"pagina", u"page", u"bloco", u"modulo", u"secao", u"linha", u"item")
# As DUAS formas que a casa escreve de propósito, e só elas. Ler "qualquer número seguido de palavra"
# adivinhava em um terço das ofertas reais: saía (3, "src") de `python3 src/entregavel/build.py`,
# (4, "retrato") de "A4 retrato, 1024 x 1536" e (12, "folha") de "as 12 folhas de refs/paginas/". O
# número desta feature manda em todo passo do fluxo e não se edita em tela nenhuma, então adivinhar
# é pior que recusar.
#   1. na linha do Produto, com ou sem o sinal de mais: '+100 Cartilhas', '100 RDS Visuais'
_RX_PAR = re.compile(u"\\+?[ \\t]*(\\d+)[ \\t]+([A-Za-zÀ-ÿ]{3,})")
#   2. no título da oferta, a promessa com o mais em qualquer lugar: 'ATLAS: +100 CARTILHAS'
_RX_PROMESSA = re.compile(u"\\+[ \\t]*(\\d+)[ \\t]+([A-Za-zÀ-ÿ]{3,})")
#   3. ou, no título, o número no começo, sem o mais: '100 RDS Visuais'
_RX_TITULO = re.compile(u"^[ \\t]*(\\d+)[ \\t]+([A-Za-zÀ-ÿ]{3,})")
# a peça do nome de um bump, só na forma românica 'N <peça> de <complemento>'
_RX_PECA = re.compile(u"\\d+[ \\t]*\\**[ \\t]*([A-Za-zÀ-ÿ]{3,})"
                      u"[ \\t]+(de|do|da)[ \\t]+([A-Za-zÀ-ÿ]{3,})")


def _sem_acento(s):
    return unicodedata.normalize("NFKD", s or u"").encode("ascii", "ignore").decode("ascii").lower()


PECA_GENERICA = u"peça"


def _singular(p):
    """'cartilhas' -> 'cartilha'. Mantém o acento, que é texto que o operador lê.

    Palavra que não está no plural não é a peça: nos quatro idiomas da casa a contagem é escrita no
    plural ('100 Cartilhas', '120 Diagnostics', '100 Guías'), então 'LED' em
    '"80 Orchard Pruning Diagrams"' é o assunto, e a peça está no fim, à inglesa. Nesse caso vale
    PECA_GENERICA: o número é o que manda em todo passo do fluxo, e a unidade é palavra de frase.
    """
    p = (p or u"").strip().lower()
    if not p.endswith(u"s"):
        return PECA_GENERICA
    return p[:-1] if len(p) > 3 else p


def _md(oferta_dir, nome):
    try:
        with io.open(os.path.join(oferta_dir, "docs", nome), encoding="utf-8") as f:
            return f.read()
    except (IOError, OSError, UnicodeDecodeError):
        return u""


def alvo(oferta_dir, titulo=u""):
    """Quantas peças a oferta mãe entrega, a unidade delas e de onde o número saiu.

    O número é a espinha da promoção: ele manda em todo passo do fluxo pelo preâmbulo e não se edita
    em tela nenhuma do painel. Então é lido da PROMESSA, que é o que a casa escreve de propósito, e
    nunca de contagem solta no meio de um documento. A primeira versão lia qualquer número seguido de
    palavra e adivinhava em um terço das ofertas reais: saía 3 de `python3 src/entregavel/build.py`,
    4 de "A4 retrato, 1024 x 1536", 12 de "as 12 folhas de refs/paginas/" e 3 de "numeração de 3
    dígitos". A segunda exigiu o sinal de mais e ainda adivinhava, porque o 02-oferta.md tem "+N" em
    cada um dos 6 bônus e em cada order bump: saía "12 proibições" e "6 bônus" como tamanho da oferta.
    Ficaram as duas declarações de propósito, a linha rotulada Produto do índice e o título. Sem
    promessa legível devolve (None, u"", u"") e quem chamou recusa com recado, que é o que a
    especificação manda.

    O documento vem antes do título porque está no idioma da oferta: o título de uma tradução leva a
    promessa em português ("+120 Fichas ... (FRANCÊS)") e o documento dela leva em francês.
    """
    for linha in _md(oferta_dir, "08-entregavel.md").splitlines():
        if not _linha_do_produto(linha):
            continue
        achado = _primeiro(_RX_PAR, linha)
        if achado:
            return achado[0], achado[1], u"docs/08-entregavel.md"
    # o título da oferta é a promessa que o operador aprovou na tela de estilos
    achado = _primeiro(_RX_PROMESSA, titulo or u"") or _primeiro(_RX_TITULO, titulo or u"")
    if achado:
        return achado[0], achado[1], u"título da oferta"
    return None, u"", u""


_RX_DOIS_PONTOS = re.compile(u"^[ \\t]*\\*{0,2}[ \\t]*:")


def _linha_do_produto(linha):
    """A linha é a que DECLARA o produto: começa com o rótulo Produto e logo vem o dois-pontos.

    Sem a exigência de começar, "o produto do concorrente tem 12 fichas" viraria a promessa. Sem a do
    dois-pontos, "**Produto completo: 001 a 124, sem salto.** Todas as páginas da seção 2 estão em
    conteudo.py" virava, porque ela fala de outra coisa e o primeiro par legível nela era "2 estão".
    """
    s = _simples(linha).lstrip(u" -*>+_\t")
    for r in ROTULOS_PRODUTO:
        if s.startswith(r) and _RX_DOIS_PONTOS.match(s[len(r):]):
            return True
    return False


def _primeiro(rx, texto):
    """O primeiro par (número, peça) que vale, fora das linhas de cabeçalho. None quando não há."""
    for linha in (texto or u"").splitlines():
        if linha.lstrip().startswith(u"#"):
            continue                        # titulo: '# 08 Entregavel principal' casava como (8, entregavel)
        for m in rx.finditer(linha):
            n, unidade = int(m.group(1)), _singular(m.group(2))
            if not n or _sem_acento(unidade) in _STOP_UNIDADE:
                continue                    # zero não é contagem, e página e bloco são estrutura
            return n, unidade
    return None


def planilha(oferta_dir, bump_id):
    """O bump é planilha: tem .xlsx na pasta, que é o marcador que o próprio passo bumps usa.

    Planilha não tem índice de páginas para crescer, e o modelo da promoção (índice, primeira fase
    de 30, carrossel) não se aplica a ela.
    """
    try:
        nomes = os.listdir(os.path.join(oferta_dir, "Bumps", bump_id or u""))
    except OSError:
        return False
    return any((n or u"").lower().endswith(".xlsx") for n in nomes)


def headline(nome, alvo_n):
    """O nome do bump com o PRIMEIRO número trocado pelo alvo: '+30 Cartilhas' com alvo 101 vira '+101 Cartilhas'.

    Só o primeiro, porque o resto do nome pode ter número que não é a contagem da peça
    ('+30 Cartilhas de Poda de Fruteiras em 30 Minutos').
    """
    return re.sub(u"\\d+", str(alvo_n), nome or u"", count=1)


def unidade_do_bump(nome, padrao):
    """A unidade da peça do bump, pelo nome dele; a da mãe quando é a mesma ou quando não dá para ler.

    O bump de DOCX entrega modelo de laudo e a mãe entrega cartilha, então o alvo dele é
    '+101 modelos de laudo'. Quando a peça é a mesma da mãe, vale a da mãe: 'cartilha de poda de fruteiras'
    seria a mesma coisa com nome mais comprido.
    """
    m = _RX_PECA.search(nome or u"")
    if not m:
        return padrao
    peca = _singular(m.group(1))
    if not peca or peca == PECA_GENERICA or peca == (padrao or u"").strip().lower():
        return padrao        # peça genérica viraria 'peça de laudo', que não diz nada
    return u"%s %s %s" % (peca, m.group(2).lower(), m.group(3).lower())


_RX_ESTILO = re.compile(u"estilo escolhido[^`\\n]*`([^`\\n]+)`", re.I)


def estilo_da_mae(oferta_dir):
    """O estilo do entregável que a oferta mãe acabou usando, do docs/07-estilo.md dela; u"" sem a linha.

    A entrada da mãe guarda a ESCOLHA do operador, que em cerca de metade das ofertas com bump pronto é a
    palavra 'concorrente': ingira as páginas dele e grave um estilo novo no cofre. O documento guarda o
    RESULTADO, que é o nome da folha no cofre. Para uma promoção vale o resultado: ela herda a folha
    pronta e o passo ingerir-estilo é pulado, então mandar 'concorrente' no preâmbulo diria ao agente
    para fazer uma coisa que não vai acontecer.
    """
    m = _RX_ESTILO.search(_md(oferta_dir, "07-estilo.md"))
    return (m.group(1).strip() if m else u"")


def descricao(oferta_dir, bump_id):
    """A descrição do bump, que é o que existe quando a tese de vender sozinho não existe.

    Bump do concorrente é o mesmo bump que ele vende, modelado para a nossa persona: a tese de vender
    sozinho nunca foi escrita para ele, e a descrição é o que o operador tem para decidir.
    """
    linhas = (B.bloco(oferta_dir, bump_id) or u"").splitlines()
    for i, ln in enumerate(linhas):
        fim = _fim_do_rotulo(ln, ROTULOS_DESCRICAO)
        if fim is not None:
            return _valor(linhas, i, fim)
    return u""


def modelagem(bump, tese_txt, alvo_n):
    """A modelagem da oferta promovida, sintetizada do bloco do bump.

    Mesmo caminho dos cartões de idioma, que montam a modelagem em Python no instante do clique em
    vez de tirá-la da lista do garimpo (painel/servidor.py, ação aprovar). A headline já nasce com o
    número alvo, porque o passo entregavel-amostras dimensiona o índice pela promessa escrita.
    """
    b = bump or {}
    nome = b.get("nome") or u""
    return {"n": u"b%02d" % int(b.get("n") or 0), "rank": u"DO BUMP", "nome": nome,
            "headline": headline(nome, alvo_n), "quem_compra": (tese_txt or u"").strip(),
            "vantagem": u"order bump validado no checkout da oferta de origem"}


def instrucoes(b, pasta, alvo_n, unidade):
    """O texto de entrada.instrucoes: tudo que esta oferta tem de diferente, em um campo que já existe.

    O preâmbulo de toda construção injeta este campo dizendo que ele prevalece sobre qualquer regra
    acima, e é por isso que ele é o lugar certo: a oferta que sai de um bump não precisa de fluxo
    próprio, de passo próprio nem de campo inventado para ser construída, e o operador lê e corrige
    isto na tela de estilos antes de a construção começar.
    """
    tese_txt = (b.get("tese") or u"").strip()
    if tese_txt:
        persona = u"A persona é a do bump, e não a da oferta de origem: %s" % tese_txt
    else:
        persona = u"Este bump não tem tese de vender sozinho escrita no documento da oferta de origem"
        if (b.get("descricao") or u"").strip():
            persona += u", e o que existe é a descrição dele: %s" % b["descricao"].strip()
        persona += (u". Construa a persona do nome, da descrição e da objeção do bump, que estão no bloco "
                    u"dele em %s/docs/05-bumps.md" % pasta)
    return (
        u"ESTA OFERTA SAI DE UM ORDER BUMP JÁ PRODUZIDO, e o que está escrito aqui prevalece.\n\n"
        u"De onde ela vem: o order bump %(n)s da oferta em %(pasta)s, “%(nome)s”, que vendia a "
        u"%(preco)s no checkout dela e já tem %(paginas)s páginas escritas. A pasta dele é `%(id)s`.\n\n"
        u"PROMESSA: %(alvo)d %(unidade)s, que é o que a oferta de origem entrega. O bump entregava menos, "
        u"e crescer até esse número é o que faz dele uma oferta. Esse número prevalece sobre qualquer "
        u"outro que apareça no nome do bump, e é por ele que o índice do entregável é dimensionado. Se o "
        u"sub-nicho não aguentar %(alvo)d %(unidade)s sem inventar peça nem repetir conteúdo com outro "
        u"nome, pare no passo do índice e escreva o motivo no docs/08-entregavel.md, em vez de encher: "
        u"vale a regra da casa de nenhum número inventado.\n\n"
        u"%(persona)s. Marque como [hipótese a validar] o que for aposta: esta persona vem de tese, não "
        u"de garimpo, e o público do bump não é um recorte do da oferta de origem.\n\n"
        u"O MATERIAL QUE JÁ EXISTE, e que você não reescreve: o texto das páginas do bump está em "
        u"%(pasta)s/src/bumps/conteudo.py, no mesmo esquema de blocos do entregável de origem "
        u"(%(pasta)s/src/entregavel/conteudo.py), e a folha de estilo é a mesma, já ingerida. No passo do "
        u"entregável, traga essas páginas para src/entregavel/conteudo.py com quatro mudanças e só elas: "
        u"fora o rótulo MATERIAL COMPLEMENTAR do cabeçalho, fora a cor de identidade do bump, o rodapé "
        u"com o nome e o número desta oferta, e fora toda frase que trate a oferta de origem como já "
        u"comprada ou mande o leitor até ela (“os mesmos blocos das cartilhas do abdômen”, "
        u"“como você já viu no outro material”): quem compra esta oferta não comprou aquela, e "
        u"a frase sai ou é reescrita sem a referência, sem mudar o que a página ensina. A numeração vira "
        u"a de três dígitos do produto final, e "
        u"essas páginas têm prioridade dentro da primeira fase, porque já estão escritas e conferidas. As "
        u"imagens do bump não servem, porque têm o rótulo desenhado: as desta oferta saem no passo de "
        u"imagens, como sempre.\n\n"
        u"Nos order bumps desta oferta, não repita o produto da oferta de origem nem este bump de origem.\n"
        % {"n": (b.get("id") or u"")[:2], "pasta": pasta, "nome": b.get("nome") or u"?",
           "preco": b.get("preco") or u"sem preço no documento", "paginas": b.get("paginas"),
           "id": b.get("id") or u"?", "alvo": alvo_n, "unidade": unidade, "persona": persona})
