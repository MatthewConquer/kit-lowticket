# -*- coding: utf-8 -*-
"""Os order bumps de uma oferta, lidos do docs/05-bumps.md que a construção escreveu, e de onde cada um veio.

A regra do operador (28/09/2026): toda oferta tem os bumps ATIVOS do concorrente, exatamente os que o
_bumps.json lista (a contagem e os nomes são o fato), MAIS exatamente 3 nossos, cada um um produto irmão do
principal (o mesmo mecanismo e formato, para outro aparelho, público ou sub-nicho) com força de oferta principal
nova. Checkout dele que não deu para ler por código (ou lido pela metade, sem bump nenhum) é "não conferido" e só
entram os nossos; sem bump no checkout dele, também. Com o ticket, todo preço fica abaixo da metade do básico e na
moeda da oferta. O docs/05-bumps.md é a lista de candidatos: o operador escolhe no painel. Quando a plataforma bloqueia a
leitura (Kirvano, desafio do Cloudflare), o fato dele é o que o operador informou do checkout (manutencao/bumps_do_operador.py,
"confianca": "operador"): vale como o que o extrator lê, na conferência e no painel, que diz "informados por você".

O painel usa isto para listar os bumps separados entre os do concorrente e os criados por nós, com uma caixa
de seleção cada, e produzir o material só dos marcados. O motor roda o --conferir logo depois do passo bumps
(reprovado, o passo repete uma vez; reprovado de novo, o motor avisa e segue: agente.conferencia_reprovada).

    ler(oferta_dir)           -> [{"n", "nome", "preco", "slug", "id", "origem", "chave", "legado", "aproximado", "copy", ...}]
                                 ("copy": {"chamada", "nome", "preco", "abertura", "paragrafo1", "paragrafo2",
                                 "fechamento"}, ou None quando o bump não tem o bloco da copy do checkout)
    formato(oferta_dir)       -> "v2" | "legado" | "v1" | "desconhecido" | "" (sem o arquivo)
    competidor(oferta_dir)    -> o fato de 00-origem/checkout/_bumps.json (construcao/checkout_bumps.py), ou None
    divergencias(oferta_dir)  -> [{"texto", "aviso"}]: o documento conferido contra o fato
    negam_bump(oferta_dir)    -> ['docs/02-oferta.md:435', ...]: textos que dizem que ele não tem bump
    nao_conferido(fato)       -> True quando o checkout dele não foi conferido por código (só entram os nossos)
    pulado(oferta_dir)        -> True quando a fase foi pulada
    motivo(oferta_dir)        -> a frase que explica a fase pulada: ele não tem bump, ou não deu para ver o checkout
    escolhidos(dir, marcados) -> os bumps marcados no painel, pelo id (o número puro só vale se for único)
    texto(bumps)              -> uma linha por bump, para entrar no prompt do fluxo, com a pasta dele em Bumps/
    com_ptbr(dir, bumps=None) -> os bumps, cada um com "ptbr": {nome, chamada, abertura, paragrafo_1, paragrafo_2,
                                 fechamento} em pt-BR, do docs/05-bumps-ptbr.json (oferta em outro idioma), ou None
    divergencias_ptbr(dir, idioma) -> [texto]: o que falta na versão em pt-BR (aviso no passo bumps)
    completo_ptbr(dir)        -> True quando todo bump tem a versão em pt-BR completa

    python3 bumps.py --conferir <oferta_dir> [--basico <preço do plano básico>] [--moeda <BRL|USD|EUR...>] [--idioma <pt|es|fr|en>]
        grava docs/05-bumps-conferencia.txt e sai 1 com divergência; com o básico, confere também o teto (todo
        bump abaixo da metade dele, com o preço em número e na moeda do ticket); com o idioma da oferta (o passo
        bumps de hoje sempre passa), confere também a COPY DO CHECKOUT de cada bump (regra do operador, 28/09/2026):
        o bloco '**Copy do checkout:**' com a chamada da caixa de seleção, o nome, o preço, a abertura, os dois
        parágrafos e o fechamento com o preço, que espelha a caixa do bump no checkout dele, sem travessão e, numa
        oferta que não é em português, sem a frase de exemplo em português. Cada bump traz a copy em "copy" (ler).
        Numa oferta que não é em português, avisa (nunca reprova) quando falta a versão em pt-BR (docs/05-bumps-ptbr.json).
    python3 bumps.py --conferir-ptbr <oferta_dir> [--idioma <es|fr|en>]
        a conferência do fluxo traduzir-bumps-ptbr: sai 1 quando falta a versão em pt-BR de algum bump
    python3 bumps.py --modelo-ptbr <oferta_dir> [--idioma <es|fr|en>]
        imprime o esqueleto do docs/05-bumps-ptbr.json (as chaves certas e o texto original de cada campo)

Os formatos que existem em disco, reconhecidos nesta ordem:
    v2            o passo bumps de hoje: cada bump traz a linha '**Origem do bump: concorrente (<chave>)**', ou
                  '**Origem do bump: nosso**'. É o único que diz a origem por escrito. A leitura aceita o que o
                  markdown varia sem mudar o sentido ('**Origem do bump**: ...', '- **Origem do bump:** ...',
                  'do concorrente', a chave com crase ou com 'chave:', o rótulo traduzido) e, quando a linha
                  começa com o rótulo e mesmo assim não casa, a conferência mostra a linha e o formato certo.
    legado        a rodada da skill gerador-orderbumps-mvt, de antes de o passo ler o checkout (commit a89611d,
                  23/09/2026): de 5 a 8 ideias no mesmo cabeçalho '### ORDER BUMP N' e depois as fichas dos 3
                  escolhidos. Tudo é criação nossa. Vale só a ÚLTIMA sequência numerada (quando a numeração volta,
                  começa outra), que isola os escolhidos; a leitura fica marcada como aproximada. Quando essa
                  sequência é a especificação, sem preço, o preço vem do cabeçalho ('· US$ 5.90') ou da ficha
                  de antes com o mesmo nome. Documento que só cita a skill, sem bump nenhum, não é legado.
    v1            o passo que já lia o checkout, sem a marca: a origem é inferida como concorrente, e a chave casa
                  pelo id ou pelo nome original citados no bloco, ou pela posição quando o total bate com o fato.
    desconhecido  nenhum dos três: origem "desconhecida".

O parser é tolerante de propósito: markdown fora do formato devolve lista vazia, nunca levanta.
"""
import io, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from construcao import checkout_bumps as CB, idiomas as I

ARQUIVO = os.path.join("docs", "05-bumps.md")
CONFERENCIA = os.path.join("docs", "05-bumps-conferencia.txt")

# cabeçalho de um bump: '### ORDER BUMP 1 — "Nome" [TAG]' (o 'ORDER' é opcional; em espanhol sai 'ORDER BUMP' igual)
_RX_CABECALHO = re.compile(r"^\s{0,3}(#{2,4})\s*(?:ORDER\s+)?BUMP\s+(\d{1,2})\b(.*)$", re.I | re.U)
# só no legado: '### OB1 · Nome · 10 páginas' e a linha solta 'BUMP 1' do resumo dentro de bloco de código
_RX_CAB_OB = re.compile(r"^\s{0,3}(#{2,4})\s*OB\s?(\d{1,2})\b(.*)$", re.I | re.U)
_RX_SOLTO = re.compile(r"^\s*(?:ORDER\s+)?BUMP\s+(\d{1,2})\s*[:.]?\s*$", re.I | re.U)
_RX_TITULO = re.compile(r"^\s{0,3}(#{1,6})\s")
# a marca de origem exige o rótulo 'Origem do bump' (um 'Origem:' solto já existe em texto livre em arquivos
# antigos e nos testes), mas aceita o que o markdown do agente varia sem mudar o sentido: negrito antes ou depois
# dos dois-pontos, marcador de lista, 'do concorrente', e o rótulo traduzido pelo construir-idioma
_ROTULOS_ORIGEM = r"origem do bump|origen del bump|bump origin|origin of the bump|origine du bump"
_RX_ORIGEM = re.compile(
    r"^\s*(?:[-*>+]\s+)*[*_]*\s*(?:%s)\s*[*_]*\s*[:：]\s*[*_]*\s*"
    r"(?:((?:d[oa]\s+|del\s+|du\s+)?(?:concorrente|competidor|competitor|concurrent))|"
    r"(nosso|nossa|criado por n[óo]s|nuestro|nuestra|ours|our own|n[ôo]tre))\b(.*)$" % _ROTULOS_ORIGEM, re.I | re.U)
# uma linha que começa com o rótulo e não casou acima: a conferência mostra a linha e o formato certo
_RX_ORIGEM_ROTULO = re.compile(r"^\s*(?:[-*>+]\s+)*[*_]*\s*(?:%s)\b" % _ROTULOS_ORIGEM, re.I | re.U)
_RX_PAREN = re.compile(r"[(\[]([^)\]]*)[)\]]")
_RX_PREFIXO_CHAVE = re.compile(r"^(?:chave|key|clave|cl[ée])\s*[:=]?\s*", re.I | re.U)
_RX_CHAVE_SOLTA = re.compile(r"\b([a-z]{3,20}:[^\s,;)\]]+)", re.I)
_FORMATO_ORIGEM = u"'**Origem do bump: concorrente (<chave>)**' ou '**Origem do bump: nosso**'"
_RX_NOME_LINHA = re.compile(r"^\W*(?:nome|nombre|name|nom)\s*\**\s*:\s*\**\s*(.+?)\s*\**\s*$", re.I | re.U)
_RX_DESCARTADO = re.compile(u"❌|\\bdescartad[ao]\\b|\\bcortad[ao]\\b", re.I | re.U)
# cada aspa fecha na do mesmo tipo; a simples curva só fecha se não vier letra depois, porque ’ também é o
# apóstrofo do francês ("+80 Fiches ... de Diagnostic et d’Entretien ..." saía cortado em "et d")
_RX_ASPAS = re.compile(u'“\\s*(.+?)\\s*”|"\\s*(.+?)\\s*"|‘\\s*(.+?)\\s*’(?!\\w)|«\\s*(.+?)\\s*»|`\\s*(.+?)\\s*`', re.U)
_RX_PRECO = re.compile(u"pre[çc]o|precio|price|prix", re.I | re.U)
_RX_ROTULO_PRECO = re.compile(u"^\\W*(?:pre[çc]o|precio|price|prix)\\b[^:|]{0,20}:", re.I | re.U)
_RX_VALOR = re.compile(u"(?:R\\$|US\\$|USD|€|EUR|\\$)\\s*\\d[\\d.,]*|\\d[\\d.,]*\\s*(?:€|EUR|USD)", re.I | re.U)

# a COPY DO CHECKOUT de cada bump (regra do operador, 28/09/2026): o que o comprador lê na caixa do bump, no molde da
# caixa do checkout dele que o operador mostrou (a chamada 'QUERO +40 DE ENXERTIA' na caixa de seleção, o nome, o preço,
# 'Aproveite e leve também:', dois parágrafos curtos e 'Adicione por apenas <preço>.'). O bloco começa na linha
# '**Copy do checkout:**' e tem uma linha por campo; o rótulo fica em português e o texto, no idioma da oferta.
CAMPOS_COPY = (("chamada", u"Chamada"), ("nome", u"Nome"), ("preco", u"Preço"), ("abertura", u"Abertura"),
               ("paragrafo1", u"Parágrafo 1"), ("paragrafo2", u"Parágrafo 2"), ("fechamento", u"Fechamento"))
_RX_COPY = re.compile(u"^\\s*(?:[-*>+]\\s+)*[*_]*\\s*copy do checkout\\b", re.I | re.U)
# um campo do bloco, com o que o markdown varia sem mudar o sentido: marcador de lista, negrito antes ou depois dos
# dois-pontos e o rótulo por extenso ('Chamada da caixa de seleção', 'Nome do produto', 'Linha de abertura')
_RX_CAMPO_COPY = re.compile(
    u"^\\s*(?:[-*+]\\s+|\\d+[.)]\\s+)?[*_]*\\s*(chamada(?: da caixa(?: de sele[çc][ãa]o)?)?|nome(?: do produto)?|pre[çc]o|"
    u"(?:linha de )?abertura|par[áa]grafo\\s*(?:1|um)|par[áa]grafo\\s*(?:2|dois)|(?:linha de )?fechamento)"
    u"\\s*[*_]*\\s*[:：]\\s*(.*)$", re.I | re.U)
_FORMATO_COPY = (u"a linha '**Copy do checkout:**' e, embaixo, uma linha por campo: '- Chamada: ...', '- Nome: ...', "
                 u"'- Preço: ...', '- Abertura: ...', '- Parágrafo 1: ...', '- Parágrafo 2: ...', '- Fechamento: ...'")
TRAVESSAO = re.compile(u"—|–| - ")
# a frase de exemplo do passo é em português ('QUERO +40 DE ENXERTIA', 'Aproveite e leve também:'): numa oferta de outro
# idioma, estas palavras na chamada, na abertura ou no fechamento são a frase copiada sem traduzir
_PALAVRAS_PT = frozenset((u"quero", u"aproveite", u"tambem", u"voce", u"adicione"))
PARAGRAFO_CURTO = 400               # caracteres: acima disso o parágrafo não cabe na caixa do bump (aviso)

# a fase pulada grava o cabeçalho e uma frase só; qualquer uma destas serve para reconhecê-la
_FRASES_PULADO = (u"não tem order bump", u"nao tem order bump", u"não tem bump", u"nao tem bump",
                  u"sem order bump", u"sem bump no checkout", u"fase pulada", u"nenhum order bump",
                  u"checkout inacessível", u"checkout inacessivel", u"não foi possível acessar",
                  u"nao foi possivel acessar", u"sem checkout")

_PADRAO_PULADO = u"o concorrente não tem order bump no checkout, então esta oferta sai sem bump"
_NAO_VIU = ("inacessivel", "sem_checkout", "sem_pagina")         # pulada sem saber se ele tem bump

NOSSOS = 3                          # os bumps criados por nós em toda oferta, além dos do concorrente
_CONFERIDO = (u"ok", u"parcial")    # estados do _bumps.json em que há bump dele lido por código
# a frase que o documento escreve quando o checkout dele não foi conferido (o passo pede a de português; a traduzida vale)
_FRASES_NAO_CONFERIDO = (u"nao conferido", u"no conferido", u"no verificado", u"not checked", u"not verified",
                         u"non verifie", u"non controle")


def caminho(oferta_dir):
    return os.path.join(oferta_dir or u"", ARQUIVO)


def _md(oferta_dir):
    try:
        with io.open(caminho(oferta_dir), encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception:
        return u""


def slug(nome):
    """'Kit da Coluna de Quem Cuida' -> 'kit-da-coluna-de-quem-cuida' (para a subpasta de cada bump)."""
    s = unicodedata.normalize("NFKD", nome or u"").encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:50]


def _norm(s):
    s = unicodedata.normalize("NFKD", s or u"").encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", u" ", s).strip()


def _nome_do_cabecalho(resto):
    """O nome do bump no que vem depois do número: aspas (ou crase) se houver, senão o texto sem o separador,
    sem a [TAG], sem o '(do checkout):' dos legados e sem o preço ou as páginas penduradas no fim."""
    m = _RX_ASPAS.search(resto or u"")
    if m:
        return next(g for g in m.groups() if g is not None).strip()
    s = re.sub(r"\[[^\]]*\]", u"", resto or u"").replace(u"`", u"")
    s = re.sub(u"^[\\s—–·:.,\\-•|]+", u"", s)
    s = re.sub(u"^\\(?\\s*do checkout\\s*\\)?\\s*:?\\s*", u"", s, flags=re.I)
    s = s.split(u" · ")[0]                                   # 'Nome · US$ 5.90' e 'Nome · 10 páginas'
    s = re.sub(u"\\s*\\([^()]*\\d[^()]*\\)\\s*$", u"", s)    # 'Nome (8 páginas A4)'
    return re.sub(r"\s+", u" ", s).strip(u" *#,;·—–-")


def _preco_do_bloco(linhas):
    """O preço do bloco: o primeiro valor com moeda numa linha que fala de preço; sem moeda, só o que vem
    depois de um rótulo 'Preço:' curto (nunca a linha de uma tabela que por acaso cita preço)."""
    for ln in linhas:
        if not _RX_PRECO.search(ln):
            continue
        v = _RX_VALOR.search(ln)
        if v:
            return v.group(0).strip().rstrip(u".,")          # 'US$ 7.90. Formato: PDF...' (criativo de referência)
        if _RX_ROTULO_PRECO.match(ln.replace(u"*", u"")) and u"|" not in ln:
            s = re.sub(r"\s+", u" ", ln.split(u":", 1)[-1].replace(u"*", u"").strip())
            if s and len(s) <= 40: return s
    return u""


def _limpo(s):
    return re.sub(u"[`*_\"“”‘’«»]", u"", s or u"").strip()


def _campo_copy(rotulo):
    """'Parágrafo 1' -> 'paragrafo1', 'Chamada da caixa de seleção' -> 'chamada' (a chave de CAMPOS_COPY)."""
    r = _norm(rotulo)
    if r.startswith(u"paragrafo"): return u"paragrafo1" if r.endswith((u"1", u"um")) else u"paragrafo2"
    for k in (u"chamada", u"nome", u"preco", u"abertura", u"fechamento"):
        if k in r: return k
    return None


def _valor_copy(s):
    """O texto do campo sem o negrito que sobrou e sem as aspas em volta ('**"QUIERO +60"**' -> 'QUIERO +60')."""
    s = (s or u"").strip().strip(u"*_").strip()
    if len(s) > 1 and s[0] in u"\"“«" and s[-1] in u"\"”»": s = s[1:-1].strip()
    return re.sub(r"\s+", u" ", s)


def _copy_do_bloco(linhas):
    """A copy do checkout do bump: {chave de CAMPOS_COPY: texto} a partir da linha 'Copy do checkout', um campo por
    linha até a primeira que não é campo (a descrição, a objeção...). Sem a linha, None (documento de antes da regra).
    Campo repetido vale o primeiro; o que vem na mesma linha do rótulo do bloco (texto corrido) não é campo."""
    ini = next((k for k, ln in enumerate(linhas) if _RX_COPY.match(ln)), None)
    if ini is None: return None
    out = dict((k, u"") for k, _ in CAMPOS_COPY)
    for ln in linhas[ini + 1:]:
        if not ln.strip(): continue
        m = _RX_CAMPO_COPY.match(ln)
        if not m: break
        k = _campo_copy(m.group(1))
        if k and not out[k]: out[k] = _valor_copy(m.group(2))
    return out


# o rótulo da copy corrida também vem como 'Copy de checkout (EN, pronta para colar)': é o que a
# versão em inglês de uma oferta escreve (pasta NN-poda-de-fruteiras-latam-en, por exemplo)
_RX_COPY_CORRIDA = re.compile(u"^\\s*(?:[-*>+]\\s+)*[*_]*\\s*copy d[eo] checkout\\b", re.I | re.U)


def _copy_corrida(linhas):
    """A copy do checkout escrita em texto corrido, do documento de antes do molde de sete campos: o parágrafo logo
    depois da linha 'Copy do checkout' (sem o '>' de citação), até a linha em branco ou o próximo rótulo em negrito.
    É o que o painel mostra quando o bloco não tem campo nenhum; sem a linha, ''."""
    ini = next((k for k, ln in enumerate(linhas) if _RX_COPY_CORRIDA.match(ln)), None)
    if ini is None: return u""
    # '**Copy do checkout (ES).** Sí, agrega...': o texto começa na mesma linha do rótulo
    m = re.match(u"^.*?copy d[eo] checkout(?:\\s*\\([^)]*\\))?\\s*[.:]?\\s*[*_]*\\s*[.:]?\\s*(.*)$", linhas[ini], re.I | re.U)
    partes = [m.group(1).strip()] if m and m.group(1).strip() else []
    for ln in linhas[ini + 1:]:
        s = re.sub(u"^\\s*(?:>\\s*)+", u"", ln).strip()
        if not s:
            if partes: break
            continue
        if _RX_CAMPO_COPY.match(ln) or re.match(u"^(?:#|\\*\\*[^*]+\\*\\*:?$)", s): break
        # '**Objeção que resolve.** ...' é o próximo campo interno; a citação ('> **Yes, add...**') é a copy
        if not ln.lstrip().startswith(u">") and re.match(u"^\\*\\*[^*]{1,80}[.:]\\*\\*", s): break
        partes.append(s)
    return _valor_copy(u" ".join(partes))


def _chave_da_origem(resto, fato=None):
    """A chave citada depois de 'concorrente': '(cakto:ofrt001)', '(`cakto:ofrt001`)', '(chave: cakto:x)' ou
    ', chave cakto:x'. Com o fato na mão, vale a chave dele que aparecer no trecho (a mais longa, porque a
    chave sem id da busca genérica tem espaço). Devolve (chave, fonte): '(agente: <arquivo>)' é fonte, não chave."""
    s = _limpo(resto)
    m = _RX_PAREN.search(s)
    dentro = (m.group(1) if m else s).strip(u" ,;:.-—–")
    if dentro.lower().startswith(u"agente"):
        return u"", dentro
    fato = fato or {}
    conhecidas = [b.get("chave") for b in (fato.get("bumps") or []) + (fato.get("inativos") or []) if b.get("chave")]
    achadas = [k for k in conhecidas if k.lower() in s.lower()]
    if achadas:
        return max(achadas, key=len), u""
    dentro = _RX_PREFIXO_CHAVE.sub(u"", dentro).strip()
    m = _RX_CHAVE_SOLTA.search(dentro)
    return ((_RX_PREFIXO_CHAVE.sub(u"", m.group(1)) if m else dentro).strip(), u"")


def _origem(ln, fato=None):
    """(origem, chave, fonte) da linha 'Origem do bump', ou None quando a linha não é a marca."""
    m = _RX_ORIGEM.match(ln)
    if not m: return None
    if m.group(2): return u"nosso", u"", u""
    chave, fonte = _chave_da_origem(m.group(3), fato)
    return u"concorrente", chave, fonte


def _tem_cabecalho(linhas):
    return any(_RX_CABECALHO.match(ln) or _RX_CAB_OB.match(ln) or _RX_SOLTO.match(ln) for ln in linhas)


def formato(oferta_dir):
    return _formato(_md(oferta_dir))


def _formato(md):
    if not md: return u""
    linhas = md.splitlines()
    if any(_RX_ORIGEM.match(ln) for ln in linhas): return u"v2"
    baixo = md.lower()
    # a fase pulada que só cita a skill ('não rodei a gerador-orderbumps-mvt') não é a rodada dela
    if u"gerador-orderbumps" in baixo and _tem_cabecalho(linhas): return u"legado"
    if u"00-origem/checkout" in baixo: return u"v1"
    return u"desconhecido"


def _entradas(linhas, legado):
    """Os cabeçalhos de bump do arquivo: (linha, nível, número, resto, tipo). O legado aceita mais formas."""
    out = []
    for i, ln in enumerate(linhas):
        m = _RX_CABECALHO.match(ln)
        if m:
            out.append((i, len(m.group(1)), int(m.group(2)), m.group(3), "cab")); continue
        if not legado: continue
        m = _RX_CAB_OB.match(ln)
        if m:
            out.append((i, len(m.group(1)), int(m.group(2)), m.group(3), "cab")); continue
        m = _RX_SOLTO.match(ln)
        if m:
            out.append((i, 9, int(m.group(1)), u"", "solto"))
    return out


def _fim(linhas, entradas, k):
    """Onde o bloco da entrada k termina: no próximo bump, ou no próximo título do mesmo nível ou acima
    (o bloco solto do legado termina também no fim do bloco de código)."""
    i, nivel, _, _, tipo = entradas[k]
    limite = entradas[k + 1][0] if k + 1 < len(entradas) else len(linhas)
    for j in range(i + 1, limite):
        t = _RX_TITULO.match(linhas[j])
        if t and len(t.group(1)) <= nivel: return j
        if tipo == "solto" and linhas[j].lstrip().startswith(u"```"): return j
    return limite


def _ultima_sequencia(itens):
    """Legado: quando a numeração volta (ideias 1 a 7, depois os escolhidos 1 a 3), começa outra sequência."""
    seqs = []
    for it in itens:
        if not seqs or it["n"] <= seqs[-1][-1]["n"]: seqs.append([])
        seqs[-1].append(it)
    return seqs[-1] if seqs else []


def _cita_id(it, b):
    """O bloco cita este bump do concorrente pelo id (ou pela oferta da Hotmart)?"""
    return any(ident and len(str(ident)) >= 5 and str(ident) in it["_texto"] for ident in (b.get("id"), b.get("oferta")))


def _cita_nome(it, b):
    """O bloco cita o nome original dele (o do bump ou o da oferta)?"""
    return any(len(_norm(nome)) >= 8 and _norm(nome) in it["_norm"] for nome in (b.get("nome"), b.get("nome_oferta")))


def _casar_v1(itens, fato):
    """v1: a chave de cada bump pelo id citado no bloco, depois pelo nome original, depois pela posição
    (só quando o total do documento bate com o do checkout). Candidato ambíguo não casa."""
    fb = list((fato or {}).get("bumps") or [])
    usados = set()
    for cita in (_cita_id, _cita_nome):
        for it in itens:
            if it["chave"]: continue
            cand = [b for b in fb if b["chave"] not in usados and cita(it, b)]
            if len(cand) == 1:
                it["chave"] = cand[0]["chave"]; usados.add(cand[0]["chave"])
    if fb and len(itens) == len(fb):
        for it, b in zip(itens, fb):
            if not it["chave"] and b["chave"] not in usados:
                it["chave"] = b["chave"]; usados.add(b["chave"])


def _ler(md, fato, com_texto=False):
    linhas = md.splitlines()
    fmt = _formato(md)
    legado = fmt == u"legado"
    entradas = _entradas(linhas, legado)
    itens = []
    for k, (i, _, n, resto, _) in enumerate(entradas):
        bloco = linhas[i + 1:_fim(linhas, entradas, k)]
        nome = _nome_do_cabecalho(resto)
        if not nome and legado:                          # '## BUMP 1' e, na linha de baixo, '**Nome:** ...'
            for ln in bloco:
                m = _RX_NOME_LINHA.match(ln)
                if m: nome = _nome_do_cabecalho(m.group(1)); break
        if not nome:
            continue
        if _RX_DESCARTADO.search(_RX_ASPAS.sub(u"", resto)):
            continue                                     # '### ORDER BUMP 6, "..." ❌ DESCARTADO'
        texto = u"\n".join(bloco)
        # o preço: do bloco; senão pendurado no cabeçalho ('### BUMP 1 · Nome · US$ 5.90')
        v = _RX_VALOR.search(resto or u"")
        it = {"n": n, "nome": nome, "preco": _preco_do_bloco(bloco) or (v.group(0).strip().rstrip(u".,") if v else u""), "slug": slug(nome),
              "origem": u"desconhecida", "chave": u"", "fonte": u"", "legado": legado, "aproximado": legado, "inferida": False,
              "teto": u"teto" in texto.lower(), "linha_origem": u"", "copy": _copy_do_bloco(bloco),
              "copy_corrida": _copy_corrida(bloco),
              "_texto": texto, "_norm": _norm(texto)}
        if fmt == u"v2":
            o = next((o for o in (_origem(ln, fato) for ln in bloco) if o), None)
            if o:
                it["origem"], it["chave"], it["fonte"] = o
            else:                                        # a linha existe, mas fora do formato: a conferência mostra qual
                it["linha_origem"] = next((ln.strip() for ln in bloco if _RX_ORIGEM_ROTULO.match(ln)), u"")
        elif legado:
            it["origem"] = u"nosso"
        elif fmt == u"v1":
            it["origem"], it["inferida"] = u"concorrente", True
        itens.append(it)
    if legado:
        todos, itens = itens, _ultima_sequencia(itens)
        for it in itens:
            # a última sequência às vezes é a especificação, sem preço; o preço fica na ficha de antes com o mesmo nome
            if it["preco"]: continue
            antes = [x for x in todos if x is not it and x["preco"] and _norm(x["nome"]) == _norm(it["nome"])]
            if antes: it["preco"] = antes[-1]["preco"]
    if fmt == u"v1":
        _casar_v1(itens, fato)
    dele = dict((b["chave"], b) for b in (fato or {}).get("bumps") or [])
    ids = set()
    for it in itens:
        base = u"%02d-%s" % (it["n"], it["slug"]); ident, k = base, 2
        while ident in ids: ident, k = u"%s-%d" % (base, k), k + 1
        ids.add(ident); it["id"] = ident
        b = dele.get(it["chave"])
        it["dele"] = ({"nome": b.get("nome"), "preco": b.get("preco"), "preco_de": b.get("preco_de"), "moeda": b.get("moeda"),
                       "checkouts": b.get("checkouts") or [], "planos": b.get("planos") or [],
                       "confianca": b.get("confianca"), "chamada": b.get("chamada") or u""} if b else None)
        # o bloco do bump dele cita o nome original: o passo pede, e a conferência avisa quando falta (o id não conta,
        # porque a chave da linha de origem já o traz). Nome original curto demais para casar sem falso positivo não é cobrado
        it["cita_original"] = bool(b and (_cita_nome(it, b) or
                                          not any(len(_norm(x)) >= 8 for x in (b.get("nome"), b.get("nome_oferta")))))
        del it["_norm"]
        if not com_texto:
            del it["_texto"]
    return itens


def ler(oferta_dir):
    """Os bumps de docs/05-bumps.md, na ordem do arquivo, cada um com a origem. Formato que não casa devolve lista vazia."""
    md = _md(oferta_dir)
    if not md:
        return []
    return _ler(md, competidor(oferta_dir))


def bloco(oferta_dir, bump_id):
    """O texto cru do bloco de um bump do docs/05-bumps.md, pelo id da pasta; u"" sem id que case.

    O _ler monta o bloco de cada bump para trabalhar e descarta a chave no fim, porque ela viajaria
    na entrada de todo ticket de bump (os escolhidos vao gravados no JSON da fila). A promocao precisa
    dele: a tese de vender sozinho e texto livre que so existe ali.
    """
    md = _md(oferta_dir)
    if not md:
        return u""
    it = next((x for x in _ler(md, competidor(oferta_dir), com_texto=True) if x["id"] == bump_id), None)
    return (it or {}).get("_texto") or u""


def competidor(oferta_dir):
    """O fato sobre os bumps do concorrente (00-origem/checkout/_bumps.json), ou None se nunca foi gravado."""
    return CB.ler(oferta_dir)


# ---------- a fase pulada ----------
def _frase_fato(fato):
    est = fato.get("estado")
    if est == "sem_bump" and CB.do_operador(fato):
        return u"o concorrente não tem order bump no checkout (%s), então esta oferta sai sem bump" % (
            fato.get("motivo") or CB.MOTIVO_OPERADOR_SEM_BUMP)
    if est == "sem_bump":
        n = len([c for c in fato.get("checkouts") or [] if c.get("extrator")])
        return u"o concorrente não tem order bump nos %d checkout(s) lidos, então esta oferta sai sem bump" % n
    if est == "inacessivel":
        return (u"não foi possível ver o checkout do concorrente (%s), então a fase foi pulada sem saber se ele tem bump"
                % (fato.get("motivo") or u"nenhum link respondeu"))
    if est == "sem_checkout":
        return u"a página do concorrente não tem link de checkout de plataforma conhecida, então a fase foi pulada sem saber se ele tem bump"
    if est == "sem_pagina":
        return u"sem a página de vendas do concorrente nenhum checkout foi visitado, então a fase foi pulada sem saber se ele tem bump"
    return u""


def motivo(oferta_dir):
    """A frase que explica a fase pulada: do fato quando ele existe (distingue 'não tem bump' de 'não deu para
    ver o checkout'); senão a primeira frase do arquivo que diz isso, ou a frase padrão."""
    fato = competidor(oferta_dir)
    if fato and fato.get("estado") in CB.PULAR:
        return _frase_fato(fato)
    for ln in _md(oferta_dir).splitlines():
        s = ln.replace(u"*", u"").replace(u">", u"").strip()
        if not s or s.startswith(u"#"):
            continue
        baixo = s.lower()
        if any(f in baixo for f in _FRASES_PULADO):
            return re.sub(r"\s+", u" ", s)
    return _PADRAO_PULADO


def pulado(oferta_dir):
    """True quando docs/05-bumps.md existe, não tem bump nenhum e a fase foi pulada (pelo fato ou pela frase)."""
    md = _md(oferta_dir)
    if not md or ler(oferta_dir):
        return False
    fato = competidor(oferta_dir)
    if fato and fato.get("estado") in CB.PULAR:
        return True
    baixo = md.lower()
    return any(f in baixo for f in _FRASES_PULADO)


def nao_viu(oferta_dir):
    """True quando a fase foi pulada porque não deu para ver o checkout (e não porque ele não tem bump)."""
    fato = competidor(oferta_dir)
    return bool(fato and fato.get("estado") in _NAO_VIU)


# ---------- o que o painel diz do concorrente ----------
def nao_conferido(fato):
    """O checkout dele não foi conferido por código: sem o _bumps.json, estado que não leu nada (403, sem extrator, sem
    link, sem página, erro) ou leitura parcial que não achou bump nenhum (a busca genérica nunca conclui 'sem bump', e
    um checkout que não veio pode ter o bump que o outro não tem). Aí entram só os 3 nossos."""
    est = (fato or {}).get("estado")
    if est in (u"ok", u"sem_bump"): return False
    return not (est == u"parcial" and (fato or {}).get("total", 0))


def _planos(fato):
    ps = set(c.get("plano") for c in fato.get("checkouts") or [] if c.get("plano"))
    if {"basico", "completo"} <= ps: return u"básico e completo"
    if ps == {"unico"}: return u"plano único"
    return u", ".join(sorted(ps))


def frase_concorrente(oferta_dir, fato=None):
    """'Concorrente: 3 bumps ativos no checkout (cakto, básico e completo)', ou por que não foi conferido."""
    fato = fato if fato is not None else competidor(oferta_dir)
    if not fato:
        if os.path.isdir(os.path.join(oferta_dir or u"", CB.PASTA)):
            return u"Concorrente: não conferido (checkout salvo, ainda sem o _bumps.json)"
        return u"Concorrente: não conferido (checkout nunca visitado)"
    est, n = fato.get("estado"), fato.get("total", 0)
    plats = u", ".join(sorted(set(c.get("plataforma") for c in fato.get("checkouts") or [] if c.get("plataforma"))))
    if CB.do_operador(fato):
        # o que o operador viu no checkout dele vale como o que o extrator lê: 'informados por você' diz de onde veio
        if est == "sem_bump":
            return u"Concorrente: sem order bump no checkout (informado por você)"
        return u"Concorrente: %d bump%s ativo%s no checkout (%sinformados por você)" % (
            n, u"" if n == 1 else u"s", u"" if n == 1 else u"s", (plats + u", ") if plats else u"")
    if est == "ok":
        extra = u", ".join(x for x in (plats, _planos(fato)) if x)
        return u"Concorrente: %d bump%s ativo%s no checkout%s" % (n, u"" if n == 1 else u"s", u"" if n == 1 else u"s",
                                                                (u" (%s)" % extra) if extra else u"")
    if est == "sem_bump":
        k = len([c for c in fato.get("checkouts") or [] if c.get("extrator")])
        return u"Concorrente: sem order bump no%s %d checkout%s lido%s" % (u"s" if k != 1 else u"", k, u"s" if k != 1 else u"", u"s" if k != 1 else u"")
    if est == "inacessivel":
        return u"Concorrente: não conferido (%s)" % (fato.get("motivo") or u"nenhum checkout respondeu")
    if est == "sem_checkout":
        return u"Concorrente: não conferido (nenhum link de checkout conhecido na página dele)"
    if est == "sem_pagina":
        return u"Concorrente: não conferido (sem a página de vendas dele)"
    if est == "parcial" and not n:
        return u"Concorrente: não conferido (leitura parcial sem bump nenhum: %s)" % (fato.get("motivo") or u"sem leitura certa por código")
    if est == "parcial":
        h = len(_heuristicos(fato))
        return u"Concorrente: %d bump%s lido%s por código%s, parcial (%s)" % (
            n, u"" if n == 1 else u"s", u"" if n == 1 else u"s",
            (u", %d dele%s por busca genérica, a conferir no HTML" % (h, u"" if h == 1 else u"s")) if h else u"",
            fato.get("motivo") or u"")
    return u"Concorrente: não conferido por código (%s)" % (fato.get("motivo") or est)


def _heuristicos(fato):
    """As chaves dos bumps que só a busca genérica achou: sem amostra da plataforma, são pista, não fato."""
    return set(b["chave"] for b in (fato or {}).get("bumps") or [] if b.get("confianca") == "heuristica")


# ---------- textos da oferta que negam o bump dele ----------
_TEXTOS_NEGAM = (os.path.join("docs", "02-oferta.md"), os.path.join("docs", "03-validacao.md"))
_RX_NEGA = re.compile(
    u"(?:concorrente|competidor)[^.;!?\\n]{0,40}?\\bn(?:ã|a)o\\s+(?:tem|usa|possui|oferece|exp(?:õ|o)e)\\b[^.;!?\\n]{0,50}?\\bbumps?\\b"
    u"|\\bbumps?\\b[^;!?\\n]{0,80}?\\b(?:concorrente|competidor)\\s+(?:simplesmente\\s+)?n(?:ã|a)o\\s+(?:tem|usa|possui|oferece)\\b"
    u"|(?:concorrente|competidor)\\s+no\\s+tiene\\b[^.;!?\\n]{0,40}?\\bbumps?\\b", re.I | re.U)


def negam_bump(oferta_dir):
    """As linhas de 02-oferta.md e 03-validacao.md que dizem que o concorrente não tem order bump, ['docs/02-oferta.md:435'].
    Escritas antes de o checkout dele ser lido (o extrator-tabela-concepcao lia só a página de vendas)."""
    out = []
    for rel in _TEXTOS_NEGAM:
        try:
            with io.open(os.path.join(oferta_dir or u"", rel), encoding="utf-8", errors="replace") as f: linhas = f.read().splitlines()
        except (IOError, OSError):
            continue
        for i, ln in enumerate(linhas, 1):
            s = ln.replace(u"*", u"")
            if any(_RX_NEGA.search(f) for f in re.split(u"(?<=[.!?])\\s+", s)):
                out.append(u"%s:%d" % (rel.replace(os.sep, u"/"), i))
    return out


# ---------- o documento contra o fato ----------
def _valor(preco):
    """'R$ 12,99' -> ('BRL', 12.99); 'US$ 4.90' -> ('USD', 4.9); '4,90 €' -> ('EUR', 4.9); sem moeda -> (None, None)."""
    s = preco or u""
    moeda = u"USD" if (u"US$" in s or u"USD" in s) else (u"BRL" if u"R$" in s else (u"EUR" if (u"€" in s or u"EUR" in s) else None))
    m = re.search(r"\d[\d.,]*", s)
    if not moeda or not m: return None, None
    num = m.group(0).rstrip(u".,")
    if u"," in num: num = num.replace(u".", u"").replace(u",", u".")
    try: return moeda, round(float(num), 2)
    except ValueError: return None, None


def _dinheiro(moeda, v):
    if v is None: return u"?"
    if moeda == u"BRL": return (u"R$ %.2f" % v).replace(u".", u",")
    if moeda == u"USD": return u"US$ %.2f" % v
    if moeda == u"EUR": return (u"%.2f €" % v).replace(u".", u",")
    return (u"%s %.2f" % (moeda or u"", v)).strip()


_MOEDAS = ((u"US$", u"USD"), (u"USD", u"USD"), (u"R$", u"BRL"), (u"BRL", u"BRL"), (u"€", u"EUR"), (u"EUR", u"EUR"),
           (u"£", u"GBP"), (u"GBP", u"GBP"))


def _moeda_escrita(s):
    """A moeda que o texto do preço escreve ('US$ 4.90' -> 'USD'); '$ 4.90' e '4.90' não dizem qual -> None."""
    for simbolo, codigo in _MOEDAS:
        if simbolo in (s or u""): return codigo
    return None


def _numero(s):
    """O primeiro valor do texto, com vírgula ou ponto de decimal: 'R$ 12,99' -> 12.99, '$ 9.90' -> 9.9, '9,90 €' -> 9.9."""
    m = re.search(r"\d[\d.,]*", s or u"")
    if not m: return None
    num = m.group(0).rstrip(u".,")
    if u"," in num and u"." in num:                      # '1.299,90' ou '1,299.90': o último separador é o decimal
        mil = u"." if num.rfind(u",") > num.rfind(u".") else u","
        num = num.replace(mil, u"")
    num = num.replace(u",", u".")
    try: return round(float(num), 2)
    except ValueError: return None


def acima_do_teto(bumps, basico, moeda=None):
    """Os bumps cujo preço não fica abaixo da metade do plano básico (o teto do preâmbulo) e a metade, (lista, metade).
    `basico` é o preço do ticket ('R$ 27,90', '$ 9.90', '9,90 €'); `moeda`, o código do ticket. Preço sem número, ou
    escrito numa moeda que não é a do ticket, não entra na conta (não dá para comparar)."""
    base = _numero(basico)
    if not base: return [], None
    m = (moeda or u"").strip().upper() or _moeda_escrita(basico)
    metade = round(base / 2.0, 2)
    fora = []
    for b in bumps or []:
        v = _numero(b.get("preco"))
        if v is None: continue
        mb = _moeda_escrita(b.get("preco"))
        if mb and m and mb != m: continue
        if v > metade - 0.005: fora.append(b)
    return fora, metade


# o que o preço do bump pode escrever em cada moeda do ticket ('$' sozinho só vale no dólar: é como o inglês escreve)
_SIMBOLOS = {u"BRL": (u"R$", u"BRL"), u"USD": (u"US$", u"USD", u"$"), u"EUR": (u"€", u"EUR"), u"GBP": (u"£", u"GBP")}


def fora_da_moeda(bumps, basico, moeda=None):
    """Os bumps cujo preço não dá para conferir contra o teto, [(bump, o que falta)]: sem número ('a definir'), sem
    moeda escrita, ou escrito numa moeda que não é a do ticket (o 'R$ 12,99' do _bumps.json copiado numa oferta em
    dólar). O acima_do_teto pula esses; aqui eles viram item da conferência. Moeda do ticket desconhecida: não confere."""
    m = (moeda or u"").strip().upper() or _moeda_escrita(basico)
    aceitos = _SIMBOLOS.get(m)
    out = []
    for b in bumps or []:
        p = b.get("preco") or u""
        if _numero(p) is None:
            out.append((b, u"não tem valor em número")); continue
        if not aceitos: continue
        escrita = _moeda_escrita(p)
        if escrita and escrita != m:
            out.append((b, u"está em %s" % escrita))
        elif not escrita and not any(s in p for s in aceitos):
            out.append((b, u"não diz a moeda"))
    return out


def _numeros(s):
    """Todos os valores do texto, na leitura de _numero: 'Agrega los +60 por solo US$ 4.90.' -> [60.0, 4.9]."""
    return [v for v in (_numero(x) for x in re.findall(r"\d[\d.,]*", s or u"")) if v is not None]


def divergencias_copy(bumps, idioma=None):
    """A copy do checkout de cada bump contra a regra do operador (28/09/2026), [(grave?, texto)]. Reprova: bump sem o
    bloco, campo vazio, preço da copy diferente do preço do bump, fechamento sem o preço, travessão e, numa oferta
    que não é em português, a frase de exemplo do passo copiada em português. Avisa: nome da copy diferente do
    cabeçalho, chamada fora de maiúsculas e parágrafo que não cabe na caixa do bump."""
    out = []
    sem = [b for b in bumps or [] if b.get("copy") is None]
    if sem:
        out.append((True, u"bump %s sem a copy do checkout: escreva, depois das linhas de preço e de origem, %s" % (
            u", ".join(u"%d" % b["n"] for b in sem), _FORMATO_COPY)))
    cod = I.dados(idioma.strip())["codigo"] if (idioma or u"").strip() else u""     # código desconhecido vale português
    for b in bumps or []:
        c = b.get("copy")
        if c is None: continue
        n = b["n"]
        faltam = [rot for k, rot in CAMPOS_COPY if not c.get(k)]
        if faltam:
            out.append((True, u"bump %d: a copy do checkout não tem %s (%s)" % (n, u", ".join(faltam), _FORMATO_COPY)))
        vb = _numero(b.get("preco"))
        if c.get("preco") and vb is not None and _numero(c["preco"]) != vb:
            out.append((True, u"bump %d: o preço da copy do checkout (%s) não é o preço do bump (%s)" % (n, c["preco"], b["preco"])))
        if c.get("fechamento") and vb is not None and vb not in _numeros(c["fechamento"]):
            out.append((True, u"bump %d: o fechamento da copy do checkout não traz o preço do bump (%s): '%s'" % (
                n, b["preco"], c["fechamento"][:120])))
        com = [rot for k, rot in CAMPOS_COPY if TRAVESSAO.search(c.get(k) or u"")]
        if com:
            out.append((True, u"bump %d: travessão na copy do checkout (%s): troque por vírgula, dois-pontos ou parênteses"
                        % (n, u", ".join(com))))
        if cod and cod != u"pt":
            pt = [rot for k, rot in CAMPOS_COPY if k in (u"chamada", u"abertura", u"fechamento")
                  and set(_norm(c.get(k)).split()) & _PALAVRAS_PT]
            if pt:
                nome = I.dados(cod)["idioma_nome"]
                out.append((True, u"bump %d: a copy do checkout está em português (%s) e esta oferta é em %s: escreva o texto "
                                  u"de cada campo em %s (só o rótulo fica em português)" % (n, u", ".join(pt), nome, nome)))
        if c.get("nome") and _norm(c["nome"]) != _norm(b["nome"]):
            out.append((False, u"bump %d: o nome na copy do checkout (“%s”) não é o do cabeçalho (“%s”)" % (n, c["nome"], b["nome"])))
        if c.get("chamada") and c["chamada"] != c["chamada"].upper():
            out.append((False, u"bump %d: a chamada da caixa de seleção sai em maiúsculas (“%s”)" % (n, c["chamada"])))
        longos = [rot for k, rot in CAMPOS_COPY if k.startswith(u"paragrafo") and len(c.get(k) or u"") > PARAGRAFO_CURTO]
        if longos:
            out.append((False, u"bump %d: %s da copy do checkout passa de %d caracteres e não cabe curto na caixa do bump"
                        % (n, u" e ".join(longos), PARAGRAFO_CURTO)))
    return out


def divergencias(oferta_dir, estrito=False, fato=None, basico=None, moeda=None, idioma=None):
    """O que não bate entre o docs/05-bumps.md e o _bumps.json. Cada item: {"texto", "aviso"}; aviso=True não
    reprova a conferência. `estrito` é a conferência do passo: aí todo bump precisa da marca de origem e os nossos
    são exatamente 3. `fato` entra por parâmetro quando ainda não está gravado (a auditoria em modo --ver); sem
    ele, vale o do disco. `basico` (o preço do plano básico do ticket) liga a conferência do teto. `idioma` (o código
    do idioma da oferta, que o passo bumps de hoje sempre passa) liga, no estrito, a da copy do checkout de cada bump;
    sem ele, o documento de antes da regra da copy continua conferido como era."""
    md, fato = _md(oferta_dir), (fato if fato is not None else competidor(oferta_dir))
    out = []
    def grave(t): out.append({"texto": t, "aviso": False})
    def aviso(t): out.append({"texto": t, "aviso": True})
    if not md:
        if estrito: grave(u"docs/05-bumps.md não existe")
        return out
    fmt = _formato(md)
    bs = _ler(md, fato)
    conc = [b for b in bs if b["origem"] == u"concorrente"]
    if fmt == u"legado":
        # no painel é aviso (o cartão já diz "rodada antiga"; vermelho fica para o que o checkout dele contradiz);
        # na conferência do passo reprova, porque o passo de hoje não pode entregar a rodada da skill
        (grave if estrito else aviso)(u"documento legado: os %d bumps foram criados pela skill gerador-orderbumps-mvt, "
                                      u"antes de o passo ler o checkout do concorrente" % len(bs))
    elif bs and fmt != u"v2" and estrito:
        tortas = [ln.strip() for ln in md.splitlines() if _RX_ORIGEM_ROTULO.match(ln)]
        if tortas:
            grave(u"a linha de origem está fora do formato (ex.: '%s'); escreva exatamente %s" % (tortas[0][:120], _FORMATO_ORIGEM))
        else:
            grave(u"nenhum bump tem a linha 'Origem do bump' (cada um precisa de %s)" % _FORMATO_ORIGEM)
    sem = [b for b in bs if b["origem"] == u"desconhecida"]
    if fmt == u"v2" and sem:
        tortos = [b for b in sem if b.get("linha_origem")]
        if tortos:
            grave(u"linha de origem fora do formato no bump %s: '%s'; escreva exatamente %s" % (
                u", ".join(u"%d" % b["n"] for b in tortos), tortos[0]["linha_origem"][:120], _FORMATO_ORIGEM))
        faltando = [b for b in sem if not b.get("linha_origem")]
        if faltando:
            grave(u"bump sem a linha 'Origem do bump': %s" % u", ".join(u"%d" % b["n"] for b in faltando))
    ns = [b["n"] for b in bs]
    rep = sorted(set(n for n in ns if ns.count(n) > 1))
    if rep and fmt != u"legado":
        grave(u"número de bump repetido: %s (só pode haver um cabeçalho com BUMP seguido de número por bump)"
              % u", ".join(str(n) for n in rep))
    # os nossos: exatamente 3 em toda oferta, tenha ele bump ou não (o legado já reprova acima, com o motivo dele)
    nossos = [b for b in bs if b["origem"] == u"nosso" and not b["legado"]]
    if estrito and fmt != u"legado" and len(nossos) != NOSSOS:
        grave(u"o 05-bumps.md tem %d bump%s nosso%s e a regra é exatamente %d, cada um um produto irmão do principal (o "
              u"mesmo mecanismo e formato, para outro aparelho, público ou sub-nicho), com a linha '**Origem do bump: nosso**'"
              % (len(nossos), u"" if len(nossos) == 1 else u"s", u"" if len(nossos) == 1 else u"s", NOSSOS))
    if basico:
        caros, metade = acima_do_teto(bs, basico, moeda)
        m = (moeda or u"").strip().upper() or _moeda_escrita(basico)
        for b in caros:
            grave(u"bump %d: preço %s não fica abaixo da metade do plano básico (%s), que é o teto do preâmbulo: baixe para "
                  u"menos de %s%s" % (b["n"], b["preco"], basico, _dinheiro(m, metade),
                                      u" e escreva no bump que o preço saiu do teto" if b["origem"] == u"concorrente" else u""))
        # com o ticket legível, preço que o teto não consegue comparar também reprova: sem isso o 'R$ 12,99' copiado
        # do checkout dele numa oferta em dólar (ou um 'a definir') passava como OK
        if metade is not None:
            for b, falta in fora_da_moeda(bs, basico, moeda):
                grave(u"bump %d: o preço '%s' %s, e esta oferta vende em %s: escreva '**Preço: <valor em %s>**' abaixo de %s"
                      u"%s" % (b["n"], b.get("preco") or u"", falta, m or u"?", m or u"?", _dinheiro(m, metade),
                               u" (em outra moeda, o equivalente de posicionamento do dele, não o câmbio)"
                               if b["origem"] == u"concorrente" else u""))
    # nome repetido: os nossos são diferentes entre si e dos dele (o id difere pelo número, e o operador veria dois iguais)
    if estrito and fmt != u"legado":
        vistos = {}
        for b in bs: vistos.setdefault(_norm(b["nome"]), []).append(b["n"])
        for ns_ in (v for v in vistos.values() if len(v) > 1):
            grave(u"o mesmo nome em mais de um bump: %s (bumps %s); cada bump é um produto diferente"
                  % (next(b["nome"] for b in bs if b["n"] == ns_[0]), u", ".join(u"%d" % n for n in ns_)))
    if estrito and idioma and fmt != u"legado":
        for g, texto in divergencias_copy(bs, idioma): (grave if g else aviso)(texto)
    if estrito and fmt == u"v2" and nao_conferido(fato) and not any(f in _norm(md) for f in _FRASES_NAO_CONFERIDO):
        aviso(u"a seção do concorrente não diz 'Concorrente: não conferido' com o motivo (%s)" % frase_concorrente(oferta_dir, fato))
    if not fato:
        if estrito and conc:
            grave(u"sem o _bumps.json o checkout dele não foi conferido, e o 05-bumps.md tem %d bump(s) do concorrente: "
                  u"sem o fato, só entram os %d nossos" % (len(conc), NOSSOS))
        return out
    est, total = fato.get("estado"), fato.get("total", 0)
    dele = dict((b["chave"], b) for b in fato.get("bumps") or [])
    inativos = dict((b["chave"], b) for b in fato.get("inativos") or [])
    # o que só a busca genérica achou (plataforma sem amostra) é pista: fora do documento é aviso, nunca reprova,
    # porque o agente leu o HTML e pode ter visto o que a busca não vê (um bump desligado de outro jeito); bump dele
    # que não esteja no _bumps.json, esse reprova: a contagem e os nomes dele são o fato
    heur = _heuristicos(fato)
    certos = total - len(heur)
    if est in _CONFERIDO and not nao_conferido(fato):
        if len(conc) > total or len(conc) < certos:
            grave(u"o checkout dele tem %d bump%s%s e o 05-bumps.md %s" % (
                certos, u"" if certos == 1 else u"s",
                (u" lido%s por extrator (fora %d da busca genérica)" % (u"" if certos == 1 else u"s", len(heur))) if heur else u"",
                u"não usa nenhum" if not conc else u"traz %d do concorrente" % len(conc)))
    elif conc:
        # sem bump dele (sem_bump) ou checkout não conferido (403, sem extrator, sem link, parcial sem nada): só os nossos
        grave(u"%s, mas o 05-bumps.md tem %d bump(s) do concorrente: bump dele só entra se for um item de \"bumps\" do "
              u"_bumps.json, e aqui só entram os %d nossos" % (frase_concorrente(oferta_dir, fato), len(conc), NOSSOS))
    if fmt == u"v2" and est in _CONFERIDO:
        sem_chave = [b for b in conc if not b["chave"] and not b["fonte"]]
        if sem_chave:
            grave(u"bump %s diz 'concorrente' sem a chave do _bumps.json entre parênteses" % u", ".join(u"%d" % b["n"] for b in sem_chave))
        do_html = [b for b in conc if not b["chave"] and b["fonte"]]
        if do_html:
            grave(u"bump %s diz 'concorrente (%s)': bump dele só entra se for um item de \"bumps\" do _bumps.json, com a "
                  u"chave dele entre parênteses" % (u", ".join(u"%d" % b["n"] for b in do_html), do_html[0]["fonte"]))
    chaves = [b["chave"] for b in conc if b["chave"]]
    for c in sorted(set(chaves)):
        if c in inativos:
            (aviso if inativos[c].get("confianca") == u"heuristica" else grave)(
                u"%s está inativo no checkout dele e não é bump" % c)
        elif dele and c not in dele: grave(u"a chave %s não existe no _bumps.json" % c)
    dup = sorted(set(c for c in chaves if chaves.count(c) > 1))
    if dup:
        grave(u"a mesma chave em mais de um bump: %s" % u", ".join(dup))
    if est in _CONFERIDO and (chaves or fmt == u"v2"):
        faltam = [b for k, b in dele.items() if k not in chaves]
        lista = lambda xs: u", ".join(u"“%s” (%s)" % (b["nome"], b["chave"]) for b in xs)
        if [b for b in faltam if b["chave"] not in heur]:
            grave(u"bump do concorrente fora do 05-bumps.md: %s" % lista(b for b in faltam if b["chave"] not in heur))
        if [b for b in faltam if b["chave"] in heur]:
            aviso(u"achado pela busca genérica e fora do 05-bumps.md (confira no HTML se está ativo): %s"
                  % lista(b for b in faltam if b["chave"] in heur))
    if estrito and fmt == u"v2" and est in _CONFERIDO:
        # o que o passo pede e o painel não precisa para funcionar (a chave já liga o bump ao fato): aviso, não reprova
        no_doc = [c for c in chaves if c in dele]
        no_fato = [b["chave"] for b in fato.get("bumps") or [] if b["chave"] in no_doc]
        if no_doc != no_fato and sorted(no_doc) == sorted(no_fato):
            aviso(u"os bumps dele fora da ordem do _bumps.json: o documento traz %s e o checkout dele %s"
                  % (u", ".join(no_doc), u", ".join(no_fato)))
        sem_nome = [b for b in conc if b["chave"] in dele and not b.get("cita_original")]
        if sem_nome:
            aviso(u"bump %s não cita o nome original dele (%s): escreva no bloco o nome e o preço originais" % (
                u", ".join(u"%d" % b["n"] for b in sem_nome), u"; ".join(u"“%s”" % dele[b["chave"]]["nome"] for b in sem_nome)))
    if not estrito and est in _CONFERIDO and total:
        negam = negam_bump(oferta_dir)
        if negam:
            aviso(u"%s diz%s que o concorrente não tem order bump, e o checkout dele tem %d" % (
                u", ".join(negam[:4]) + (u" e mais %d" % (len(negam) - 4) if len(negam) > 4 else u""),
                u"em" if len(negam) > 1 else u"", total))
    for b in conc:
        d = dele.get(b["chave"])
        if not d or d.get("preco") is None: continue
        moeda_b, v = _valor(b["preco"])
        if moeda_b and moeda_b == d.get("moeda") and abs(v - d["preco"]) > 0.009 and not b["teto"]:
            aviso(u"bump %d: preço %s diferente do dele (%s) sem a nota de que saiu do teto" % (
                b["n"], b["preco"], _dinheiro(d.get("moeda"), d["preco"])))
    return out


def conferir(oferta_dir, basico=None, moeda=None, idioma=None):
    """A conferência do passo bumps: grava docs/05-bumps-conferencia.txt (o agente lê na tentativa seguinte) e
    devolve 1 quando há divergência que não seja só aviso. Com o idioma, confere também a copy do checkout."""
    ds = divergencias(oferta_dir, estrito=True, basico=basico, moeda=moeda, idioma=idioma)
    graves = [d["texto"] for d in ds if not d["aviso"]]
    bs = ler(oferta_dir)
    linhas = [u"CONFERÊNCIA DOS ORDER BUMPS (construcao/bumps.py --conferir)", frase_concorrente(oferta_dir),
              u"Nesta oferta: %d do concorrente, %d nossos (a regra: os ativos dele que o _bumps.json lista, mais exatamente %d nossos)"
              % (len([b for b in bs if b["origem"] == u"concorrente"]), len([b for b in bs if b["origem"] == u"nosso"]), NOSSOS)]
    _, metade = acima_do_teto([], basico, moeda) if basico else ([], None)
    if metade:
        linhas.append(u"Teto de cada bump: abaixo de %s (a metade do plano básico, %s)" % (
            _dinheiro((moeda or u"").strip().upper() or _moeda_escrita(basico), metade), basico))
    if idioma:
        linhas.append(u"Copy do checkout de cada bump: chamada, nome, preço, abertura, dois parágrafos e fechamento, em %s"
                      % I.dados(idioma)["idioma_nome"])
    if graves:
        linhas += [u"", u"REPROVADO: corrija cada item abaixo em docs/05-bumps.md e grave de novo."]
        linhas += [u"- " + t for t in graves]
    else:
        linhas += [u"", u"OK: nada a corrigir."]
    # a versão em pt-BR para o operador (oferta que não é em português): faltando, só avisa, nunca reprova o passo
    avisos = [d["texto"] for d in ds if d["aviso"]] + (divergencias_ptbr(oferta_dir, idioma) if idioma else [])
    if avisos:
        linhas += [u"", u"Avisos (não reprovam):"] + [u"- " + t for t in avisos]
    alvo = os.path.join(oferta_dir, CONFERENCIA)
    os.makedirs(os.path.dirname(alvo), exist_ok=True)
    with io.open(alvo, "w", encoding="utf-8") as f: f.write(u"\n".join(linhas) + u"\n")
    print(u"\n".join(linhas))
    if graves:
        # o motor leva o fim da saída para o prompt da tentativa seguinte (agente.recusar): os itens vão por último
        print(u"REPROVADO (lista completa em docs/05-bumps-conferencia.txt): " + u" | ".join(graves))
    return 1 if graves else 0


# ---------- a versão em pt-BR para o operador (docs/05-bumps-ptbr.json) ----------
# Pedido do operador (29/09/2026): numa oferta que não é em português, o nome e a copy do checkout de cada bump chegam a
# ele traduzidos para o pt-BR no painel, para analisar sem traduzir de cabeça; o original fica embaixo, menor. O cliente
# nunca vê este arquivo. Quem grava: o passo bumps dos fluxos (construir-oferta, construir-idioma, levar-idioma,
# refazer-bumps), logo depois do 05-bumps.md, e o fluxo traduzir-bumps-ptbr para as ofertas que já estão prontas
# (manutencao/bumps_ptbr.py). Faltando ou fora do documento, o passo bumps só avisa; o traduzir-bumps-ptbr reprova.
#
#   {"idioma": "en", "bumps": {"01-kit-da-coluna": {"n": 1, "original": "<o nome do cabeçalho>", "nome": "...",
#     "chamada": "...", "abertura": "...", "paragrafo_1": "...", "paragrafo_2": "...", "fechamento": "..."}}}
#
# O bump de antes do molde de sete campos (a copy do checkout num parágrafo corrido, "copy_corrida" de ler) traz, no
# lugar dos campos da copy, "copy_corrida": o parágrafo traduzido.
#
# A chave é o id do bump (o número com dois dígitos e o slug do nome original, o nome da pasta dele em Bumps/). Chave
# que não bate com nenhum id casa pelo "original" (o nome do cabeçalho); a entrada cujo "original" não é mais o nome do
# bump é de outra rodada e não vale.
PTBR = os.path.join("docs", "05-bumps-ptbr.json")
CAMPOS_PTBR = (("nome", u"nome"), ("chamada", u"chamada"), ("abertura", u"abertura"), ("paragrafo_1", u"parágrafo 1"),
               ("paragrafo_2", u"parágrafo 2"), ("fechamento", u"fechamento"), ("copy_corrida", u"copy do checkout"))
_COPY_DO_PTBR = {"chamada": "chamada", "abertura": "abertura", "paragrafo_1": "paragrafo1", "paragrafo_2": "paragrafo2",
                 "fechamento": "fechamento"}


def _codigo(idioma):
    """O código do idioma da oferta ('en', 'fr'...); vazio ou desconhecido vale português, como na conferência."""
    return I.dados(idioma.strip())["codigo"] if (idioma or u"").strip() else u"pt"


def precisa_ptbr(idioma):
    """A oferta pede a versão em pt-BR dos bumps: todo idioma que não é português."""
    return _codigo(idioma) != u"pt"


def ler_ptbr(oferta_dir):
    """O docs/05-bumps-ptbr.json como está no disco: dict, ou None sem o arquivo; JSON quebrado devolve {"_erro": ...}."""
    p = os.path.join(oferta_dir, PTBR)
    if not os.path.isfile(p): return None
    try:
        with io.open(p, encoding="utf-8") as f: d = json.load(f)
    except (IOError, OSError, ValueError) as ex:
        return {"_erro": u"%s" % ex}
    return d if isinstance(d, dict) else {"_erro": u"o arquivo não é um objeto JSON"}


def _entradas_ptbr(d):
    """[(chave, entrada)] do sidecar; aceita "bumps" como objeto (o formato) ou como lista com "id" em cada item."""
    bs = (d or {}).get("bumps")
    if isinstance(bs, dict): pares = list(bs.items())
    elif isinstance(bs, list): pares = [(x.get("id") or u"", x) for x in bs if isinstance(x, dict)]
    else: return []
    return [(u"%s" % k, e) for k, e in pares if isinstance(e, dict)]


def _texto(v):
    return (u"%s" % v).strip() if isinstance(v, (str, int, float)) else u""


def _casar_ptbr(bumps, d):
    """({id do bump: {campo: texto em pt-BR}}, [chaves que não casam com bump nenhum])."""
    entradas, usadas, out = _entradas_ptbr(d), set(), {}
    for b in bumps or []:
        achou = None
        for k, e in entradas:
            if k in usadas: continue
            orig = _norm(_texto(e.get("original")))
            if k == b.get("id") and (not orig or orig == _norm(b["nome"])): achou = k; break
        if achou is None:
            # pelo nome original: o id que o agente escreveu com outro slug ainda vale, se o número não contradiz
            for k, e in entradas:
                if k in usadas or _norm(_texto(e.get("original"))) != _norm(b["nome"]): continue
                if _texto(e.get("n")) and _texto(e.get("n")) != u"%d" % b["n"]: continue
                achou = k; break
        if achou is None: continue
        usadas.add(achou)
        e = dict(entradas)[achou]
        out[b["id"]] = dict((c, _texto(e.get(c))) for c, _ in CAMPOS_PTBR)
    return out, [k for k, _ in entradas if k not in usadas]


def _originais(b):
    """{campo do sidecar: texto original} do que a versão em pt-BR deste bump traduz: o nome e os campos da copy do
    checkout que o original tem; sem campo nenhum, o parágrafo corrido da copy, quando houver."""
    c = b.get("copy") or {}
    out = {"nome": b["nome"]}
    for k, ck in _COPY_DO_PTBR.items():
        if (c.get(ck) or u"").strip(): out[k] = c[ck].strip()
    if len(out) == 1 and (b.get("copy_corrida") or u"").strip():
        out["copy_corrida"] = b["copy_corrida"].strip()
    return out


def _campos_exigidos(b):
    """[(campo, rótulo)] que a versão em pt-BR deste bump tem de trazer, na ordem de CAMPOS_PTBR."""
    o = _originais(b)
    return [(k, r) for k, r in CAMPOS_PTBR if k in o]


def com_ptbr(oferta_dir, bumps=None):
    """Os bumps (de ler, ou os passados) cada um com "ptbr": {campo: texto} quando o sidecar tem a tradução dele, senão None."""
    bs = ler(oferta_dir) if bumps is None else bumps
    d = ler_ptbr(oferta_dir)
    casados = _casar_ptbr(bs, d)[0] if d and not d.get("_erro") else {}
    for b in bs:
        b["ptbr"] = casados.get(b.get("id"))
    return bs


def divergencias_ptbr(oferta_dir, idioma):
    """O que falta na versão em pt-BR dos bumps de uma oferta que não é em português, [texto]. Português, ou sem bump
    no 05-bumps.md: nada."""
    if not precisa_ptbr(idioma): return []
    bs = ler(oferta_dir)
    if not bs: return []
    d = ler_ptbr(oferta_dir)
    ids = u", ".join(b["id"] for b in bs)
    if d is None:
        return [u"%s não existe: o operador vê os bumps só em %s no painel (grave a tradução para o pt-BR do nome e da copy do "
                u"checkout de cada bump, com as chaves %s)" % (PTBR.replace(os.sep, u"/"), I.dados(_codigo(idioma))["idioma_nome"], ids)]
    if d.get("_erro"):
        return [u"%s não é um JSON válido (%s): grave de novo, no formato %s" % (PTBR.replace(os.sep, u"/"), d["_erro"][:120],
                                                                         u'{"bumps": {"<id>": {"n", "original", "nome", ...}}}')]
    casados, sobra = _casar_ptbr(bs, d)
    out = []
    sem = [b for b in bs if b["id"] not in casados]
    if sem:
        out.append(u"bump %s sem a versão em pt-BR em %s (a chave de cada um: %s)" % (
            u", ".join(u"%d" % b["n"] for b in sem), PTBR.replace(os.sep, u"/"), u", ".join(b["id"] for b in sem)))
    for b in bs:
        t = casados.get(b["id"])
        if not t: continue
        faltam = [r for k, r in _campos_exigidos(b) if not t.get(k)]
        if faltam:
            out.append(u"bump %d: a versão em pt-BR não tem %s" % (b["n"], u", ".join(faltam)))
    if sobra:
        out.append(u"%s tem chave que não casa com nenhum bump do 05-bumps.md (de outra rodada?): %s" % (
            PTBR.replace(os.sep, u"/"), u", ".join(sobra[:6]) + (u" e mais %d" % (len(sobra) - 6) if len(sobra) > 6 else u"")))
    return out


def completo_ptbr(oferta_dir):
    """O sidecar traz a versão em pt-BR de todos os bumps do 05-bumps.md, com todos os campos (sem bump: False)."""
    bs = ler(oferta_dir)
    if not bs: return False
    casados = com_ptbr(oferta_dir, bs)
    return all(b.get("ptbr") and all(b["ptbr"].get(k) for k, _ in _campos_exigidos(b)) for b in casados)


def modelo_ptbr(oferta_dir, idioma=None):
    """O esqueleto do sidecar para o agente preencher: uma entrada por bump, com a chave certa, o número, o nome original
    e, em "_original", o texto de cada campo da copy do checkout (o agente troca cada campo vazio pela tradução e tira o
    "_original")."""
    bs = ler(oferta_dir)
    out = {"idioma": _codigo(idioma) if idioma else u"", "bumps": {}}
    for b in bs:
        orig = _originais(b)
        out["bumps"][b["id"]] = dict([("n", b["n"]), ("original", b["nome"])] + [(k, u"") for k, _ in CAMPOS_PTBR if k in orig] +
                                     [("_original", dict((k, orig[k]) for k, _ in CAMPOS_PTBR if k in orig))])
    return out


def instrucao_ptbr(idioma):
    """O pedaço do prompt do passo bumps sobre a versão em pt-BR ({bumps_ptbr}, agente.contexto): em português, que não
    há nada a gravar; em outro idioma, o docs/05-bumps-ptbr.json no formato que o painel lê."""
    cod = _codigo(idioma)
    if cod == u"pt":
        return u"Esta oferta é em português: não grave docs/05-bumps-ptbr.json (a versão em pt-BR é só das ofertas em outro idioma)."
    return (u"VERSÃO EM PT-BR PARA O OPERADOR: esta oferta é em %s e o operador analisa os bumps em português, então, depois de "
            u"gravar o docs/05-bumps.md, grave também docs/05-bumps-ptbr.json (a única exceção à regra de gravar só o "
            u"docs/05-bumps.md; o cliente nunca vê este arquivo) com o nome e a copy do checkout de cada bump traduzidos para o "
            u"português do Brasil, no formato JSON em UTF-8 {\"idioma\": \"%s\", \"bumps\": {\"<id>\": {\"n\": <número>, "
            u"\"original\": \"<o nome do cabeçalho, exatamente como está no 05-bumps.md>\", \"nome\": \"...\", \"chamada\": \"...\", "
            u"\"abertura\": \"...\", \"paragrafo_1\": \"...\", \"paragrafo_2\": \"...\", \"fechamento\": \"...\"}}}, uma entrada por "
            u"bump, na ordem do 05-bumps.md. O <id> é o número do bump com dois dígitos, um hífen e o nome original em minúsculas, "
            u"sem acento, com hífen no lugar de espaço e pontuação (o nome da pasta do bump em Bumps/); depois de gravar o "
            u"05-bumps.md, o comando python3 %s --modelo-ptbr . --idioma %s imprime o modelo pronto, com o id e o texto original de cada campo. "
            u"Bump cuja copy do checkout é um parágrafo corrido, sem os campos, leva \"copy_corrida\" com o parágrafo traduzido no "
            u"lugar dos campos da copy. Traduza o sentido, sem travessão, com o preço como está no original. Se este arquivo "
            u"faltar, a conferência só avisa."
            % (I.dados(cod)["idioma_nome"], cod, os.path.abspath(__file__), cod))


def conferir_ptbr(oferta_dir, idioma=None):
    """A conferência do fluxo traduzir-bumps-ptbr: imprime o que falta e devolve 1 quando falta algo (o motor repete o
    passo com o fim da saída no prompt). Em português, nada a traduzir: 0."""
    if idioma and not precisa_ptbr(idioma):
        print(u"OK: oferta em português, nada a traduzir"); return 0
    ds = divergencias_ptbr(oferta_dir, idioma or u"en")
    if not ds and not ler(oferta_dir):
        print(u"OK: o docs/05-bumps.md não tem bump"); return 0
    if ds:
        print(u"REPROVADO: corrija o docs/05-bumps-ptbr.json: " + u" | ".join(ds)); return 1
    print(u"OK: a versão em pt-BR de todos os %d bumps" % len(ler(oferta_dir))); return 0


# ---------- a seleção no painel ----------
def escolhidos(oferta_dir, marcados):
    """Os bumps que o operador marcou no painel, na ordem do arquivo. A caixa manda o id ('01-kit-da-coluna');
    o número puro ('1', de formulário antigo) só vale quando nenhum outro bump tem o mesmo número."""
    marc = set(str(x).strip() for x in (marcados or []) if str(x).strip())
    bs = ler(oferta_dir)
    ns = [b["n"] for b in bs]
    return [b for b in bs if b["id"] in marc or (str(b["n"]) in marc and ns.count(b["n"]) == 1)]


def texto(bumps):
    """Uma linha por bump, do jeito que o prompt do fluxo mostra ao agente; o criado por nós leva [nosso]. A pasta é o id
    do bump: o produzir-bumps grava o material em Bumps/<id>/ e a capa em Bumps/_capas/saida/<id>.png, e é por esse
    nome que a capa chega a Bumps/<id>/capa.jpg (construcao/capas_bumps.py)."""
    return u"; ".join(u'%d. "%s"%s%s%s' % (b["n"], b["nome"], (u" (%s)" % b["preco"]) if b.get("preco") else u"",
                                            u" [nosso]" if b.get("origem") == u"nosso" else u"",
                                            (u", pasta Bumps/%s" % b["id"]) if b.get("id") else u"") for b in bumps or [])


if __name__ == "__main__":
    args = sys.argv[1:]
    opcoes = dict(zip(args[2::2], args[3::2]))
    if len(args) >= 2 and len(args) % 2 == 0 and args[0] == "--conferir" and set(opcoes) <= {"--basico", "--moeda", "--idioma"}:
        sys.exit(conferir(args[1], basico=opcoes.get("--basico"), moeda=opcoes.get("--moeda"), idioma=opcoes.get("--idioma")))
    if len(args) in (2, 4) and args[0] in ("--conferir-ptbr", "--modelo-ptbr") and set(opcoes) <= {"--idioma"}:
        if args[0] == "--conferir-ptbr": sys.exit(conferir_ptbr(args[1], opcoes.get("--idioma")))
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(modelo_ptbr(args[1], opcoes.get("--idioma")), ensure_ascii=False, indent=1)); sys.exit(0)
    print(u"uso: python3 bumps.py --conferir <oferta_dir> [--basico <preço do plano básico>] [--moeda <BRL|USD|EUR...>] "
          u"[--idioma <pt|es|fr|en>]\n     python3 bumps.py --conferir-ptbr <oferta_dir> [--idioma <es|fr|en>]\n"
          u"     python3 bumps.py --modelo-ptbr <oferta_dir> [--idioma <es|fr|en>]")
    sys.exit(2)
