# -*- coding: utf-8 -*-
u"""O pedido de copy de criativo: quais copys do banco servem de modelo para esta oferta.

A copy de criativo saiu da fila de construcao (era modelada no video do concorrente desta oferta) e
passou a nascer na aba Criativos, depois que o operador anexa os takes e escolhe o modo. A razao e de
oficio: copy escrita antes dos takes e copy que o material nao ilustra.

Este modulo e a parte que se decide por CODIGO, para a escolha do modelo ser legivel e repetivel. O
que ele nao faz e escrever: quem escreve e o agente do fluxo, lendo a copy inteira que este modulo
aponta, olhando a folha de contato dos takes, e reescrevendo frase a frase.

  sugerir()  le os arquivos da oferta e propoe os tres campos da busca, para o operador conferir
             antes de rodar. Campo que os arquivos nao respondem volta VAZIO: chute dentro de um
             campo que parece preenchido e pior do que campo em branco, porque ninguem revisa.

  pedido()   roda a busca no banco do modo escolhido e escolhe UMA copy do banco por criativo a
             escrever, em rodizio entre as ofertas parecidas: cinco copys da mesma oferta soariam
             todas como o mesmo anunciante, e o que se quer e o mesmo FORMATO em vozes diferentes.

  gravar()   guarda o pedido na pasta da oferta, uma rodada por arquivo.

O modo "manual" nao tem pedido nenhum: o operador traz a copy dele. A copy de um criativo vem de um
modo so, nunca dos dois, entao o modo fica gravado no criativo.
"""
import io
import json
import os
import re
import time

MODOS = (
    (u"produto", u"Copy focando em produto"),
    (u"storytelling", u"Copy focando em storytelling"),
    (u"manual", u"Copy manual (eu trago)"),
)

# Quantos criativos o operador pede por padrao. Cinco e a remessa que ele trabalha.
QUANTAS = 5

# O numero que abre a headline ("+100", "150", "mais de 100 ") nao e formato nem nicho: e volume, e
# sujaria a busca casando com qualquer oferta que prometa a mesma quantidade.
RX_VOLUME = re.compile(r"^\s*(\+\s*\d+|mais de \d+|more than \d+|m[áa]s de \d+|\d+)\s*", re.I)
RX_SEPARA = re.compile(r"\s+(?:para|for|en|pour)\s+", re.I)

# O que o campo quem_compra responde quando a oferta e uma localizacao: fala da MODELAGEM, nao de
# quem compra. Como termo de busca nao acha nada, e preenchido ninguem revisa.
RX_MODELAGEM = re.compile(r"mesma persona|persona do concorrente|levar para o|mesmo p[úu]blico do concorrente", re.I)

# Abaixo disto a headline e o apelido que o operador digitou na construcao, nao a headline de venda.
PALAVRAS_DE_HEADLINE = 4


# Quanto tempo uma copy leva narrada. MEDIDO em 16/11/2026 nos 24 criativos que tinham copy e duracao
# de MP4 em disco: mediana 2,944 palavras por segundo, o mais lento 2,61 (126 palavras em 48,2 s) e o
# mais rapido 3,93 (92 em 23,4 s). Nao e numero redondo de proposito: arredondar para 3 erraria 14% no
# extremo lento, que e meio take de diferenca numa peca de 40 s.
RITMO = 2.94


def tamanho(falada):
    u"""(palavras, segundos estimados) da narracao."""
    pal = len((falada or u"").split())
    return pal, (pal / RITMO if pal else 0.0)


def relogio(segundos):
    u"""40 s; 3 m 14 s. O minuto so aparece quando existe: "0 m 40 s" faz ler duas vezes."""
    s = int(round(segundos or 0))
    return u"%d s" % s if s < 60 else u"%d m %02d s" % (s // 60, s % 60)


def gancho(falada, limite=96):
    u"""A primeira frase da narracao, que e o que diferencia uma copy da outra na lista fechada."""
    t = re.sub(r"\s+", u" ", (falada or u"")).strip()
    if not t:
        return u""
    m = re.search(r"[.!?](\s|$)", t)
    if m:
        t = t[:m.start() + 1]
    return t if len(t) <= limite else t[:limite - 3].rstrip() + u"..."


def usa_banco(modo):
    return modo in (u"produto", u"storytelling")


def nome_modo(modo):
    return dict(MODOS).get(modo, modo)


def _json(caminho, padrao=None):
    try:
        with io.open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return padrao


def arq_busca(oferta_dir):
    u"""Onde fica a resposta do operador para os tres campos da busca."""
    return os.path.join(pasta_pedidos(oferta_dir), u"busca.json")


def guardar_busca(oferta_dir, formato, nicho, persona):
    u"""Guarda o que o operador escreveu nos tres campos. Devolve o caminho, ou None se nao havia nada.

    Tres campos vazios nao sao resposta: gravar isso apagaria a resposta anterior, que e justamente o
    que mais custa de recuperar (ela sai da cabeca de quem conhece a oferta, nao de nenhum arquivo)."""
    vals = {u"formato": (formato or u"").strip(), u"nicho": (nicho or u"").strip(),
            u"persona": (persona or u"").strip()}
    if not any(vals.values()):
        return None
    d = pasta_pedidos(oferta_dir)
    if not os.path.isdir(d):
        os.makedirs(d)
    p = arq_busca(oferta_dir)
    vals[u"quando"] = time.strftime(u"%Y-%m-%d %H:%M")
    tmp = p + u".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(vals, ensure_ascii=False, indent=1) + u"\n")
    os.replace(tmp, p)
    return p


def sugerir(oferta_dir):
    u"""{formato, nicho, persona, de_onde, faltam} a partir dos arquivos da oferta.

    A headline da oferta e a melhor fonte unica: ela nomeia o formato e, depois do "para", o grupo que
    o material atende. Nenhum campo e inventado; o que nao se acha volta vazio e o operador preenche.
    """
    p = _json(os.path.join(oferta_dir, u"persona.json"), {}) or {}
    formato = nicho = persona = u""
    de_onde = {u"formato": u"", u"nicho": u"", u"persona": u""}

    # O que o operador escreveu vence tudo: ele conhece a oferta, e a deducao e so o palpite de quem
    # nao conhece. Ate 16/11/2026 nada disto ficava guardado, entao o que ele digitava valia para
    # aquele clique e sumia no recarregar, e a copy seguinte nascia da deducao de novo.
    guardado = _json(arq_busca(oferta_dir), {}) or {}

    head = _texto(p.get(u"headline"))
    if head and not (formato and nicho):
        corpo = RX_VOLUME.sub(u"", head).strip()
        partes = RX_SEPARA.split(corpo, 1)
        apelido = len(corpo.split()) < PALAVRAS_DE_HEADLINE
        if not formato:
            formato = partes[0].strip()
            de_onde[u"formato"] = (u"persona.json (o apelido da construção, não a headline de venda: confira)"
                                   if apelido else u"persona.json (headline)")
        if not nicho and len(partes) > 1 and partes[1].strip():
            nicho = partes[1].strip()
            de_onde[u"nicho"] = u"persona.json (headline, depois do \"para\")"

    for campo in (u"formato", u"nicho", u"persona"):
        v = _texto(guardado.get(campo))
        if v:
            if campo == u"formato": formato = v
            elif campo == u"nicho": nicho = v
            else: persona = v
            de_onde[campo] = u"você escreveu (guardado em Criativos/_copy/busca.json)"

    if persona:
        quem = u""
    else:
        quem = _texto(p.get(u"quem_compra"))
    if quem and RX_MODELAGEM.search(quem):
        # Fala da modelagem, não de quem compra: não vira termo de busca.
        de_onde[u"persona"] = u"persona.json responde sobre a modelagem, não sobre quem compra: escreva"
    elif quem:
        persona = quem
        de_onde[u"persona"] = u"persona.json (quem_compra)"

    # A headline so nomeia o publico quando tem o "para <alguem>". Headline que o traz dentro do
    # produto ("Poda de Fruteiras em Pomar Pequeno") e apelido de construcao ("Pomar") deixam nicho
    # e persona vazios: era o caso de quase metade das ofertas medidas, e campo vazio nao e neutro na
    # busca, porque ela pesa nicho 2 de 6 e exige que formato OU nicho casem. Sem nicho, decide o
    # formato sozinho, e um material de poda de fruteiras era modelado em anuncio de conserto de
    # computador, calado, porque o aviso so dispara quando a busca nao acha NADA.
    #
    # O dado esta a um pulo: a triagem da concepcao que originou a oferta vem copiada em
    # 00-origem/triagem.json (quase toda oferta a tem). Mas ela descreve o CONCORRENTE: naquela
    # oferta de poda ela diz "Apicultura: manejo de colmeia na pratica", porque o concorrente
    # era de apicultura, e a modelagem levou o material para pomar. Preencher com isso seria
    # trocar um campo vazio, que o operador revisa, por um campo errado, que ele nao revisa.
    #
    # Entao a triagem vira SUGESTAO: o campo segue vazio, segue em `faltam`, e o valor fica a um
    # clique ao lado dele (painel/tela_criativos.py). O subnicho nao entra junto porque a nota da
    # busca e |termos que casaram| / |termos pedidos|, e texto comprido dilui em vez de subir.
    sugestoes = {}
    if not nicho or not persona:
        tri = _json(os.path.join(oferta_dir, u"00-origem", u"triagem.json"), {}) or {}
        for campo, preenchido in ((u"nicho", nicho), (u"persona", persona)):
            if preenchido:
                continue
            do_tri = _texto(tri.get(campo))
            if do_tri:
                sugestoes[campo] = do_tri

    faltam = [k for k in (u"formato", u"nicho", u"persona") if not locals()[k]]
    return {u"formato": formato, u"nicho": nicho, u"persona": persona,
            u"de_onde": de_onde, u"faltam": faltam, u"sugestoes": sugestoes}


def _texto(v):
    u"""O campo da persona.json pode vir como TEXTO ou como LISTA de textos.

    quem_compra é texto na maioria das ofertas e lista numa minoria, uma linha por situação de vida da persona. A
    lista vira um texto separado por vírgula porque a busca no banco é por termos: nada se perde e
    mais termos têm com o que casar. Era aqui que a aba de criativos das ofertas em lista morria, com
    AttributeError no .strip() de uma lista.
    """
    if isinstance(v, (list, tuple)):
        return u", ".join(x for x in (_texto(i) for i in v) if x)
    if v is None:
        return u""
    return v.strip() if isinstance(v, str) else (u"%s" % v).strip()


def _banco(modo, bancos=None):
    if bancos and modo in bancos:
        return bancos[modo]
    from manutencao import banco_criativos
    return banco_criativos.banco(modo)


def _rodizio(filas, quantas, pular):
    u"""[(oferta, modelo)]: uma por oferta, da mais parecida para a menos, e so depois a segunda volta.

    Cinco copys da mesma oferta soariam todas como o mesmo anunciante, e por isso o rodizio existe.

    O modelo que esta em `pular` nao volta, e cada oferta anda DENTRO dela mesma ate achar um que
    sirva: descer para a oferta seguinte tendo modelo em casa foi o erro que isto conserta: refazer
    uma copy da oferta de poda pulava a de apicultura (nota 1,37, quatro modelos, so o primeiro
    gasto) e ia parar numa de assunto sem relacao nenhuma, com 0,50."""
    pos = [0] * len(filas)
    fora = []
    while len(fora) < quantas:
        pegou = False
        for j, (o, ms) in enumerate(filas):
            while pos[j] < len(ms) and ms[pos[j]][u"slug"] in pular:
                pos[j] += 1
            if pos[j] >= len(ms):
                continue
            fora.append((o, ms[pos[j]]))
            pos[j] += 1
            pegou = True
            if len(fora) >= quantas:
                break
        if not pegou:
            break
    return fora


def pedido(oferta_dir, modo, formato=u"", nicho=u"", persona=u"", quantas=QUANTAS, bancos=None,
           pular=()):
    u"""As copys do banco que servem de modelo, uma por criativo a escrever.

    Rodizio entre as ofertas parecidas, da mais parecida para a menos: a primeira copy vem da mais
    proxima, a segunda da segunda, e so depois se volta a primeira. Cinco da mesma oferta soariam
    todas como o mesmo anunciante.

    `pular` sao slugs de modelo que nao podem voltar. E o que a copy refeita usa: refazer em cima do
    mesmo modelo devolveria a mesma copy com outras palavras, que nao e refazer.
    """
    base = {u"modo": modo, u"nome_modo": nome_modo(modo), u"quantas": quantas,
            u"busca": {u"formato": formato, u"nicho": nicho, u"persona": persona},
            u"modelos": [], u"ofertas": [], u"aviso": u"",
            u"quando": time.strftime(u"%Y-%m-%d %H:%M")}

    if not usa_banco(modo):
        base[u"aviso"] = u"modo manual: a copy vem do operador, o banco não entra."
        return base

    from manutencao import buscar_modelo as BM
    raiz = _banco(modo, bancos)
    if not os.path.exists(os.path.join(raiz, u"indice.json")):
        # Condição de instalação, não erro do operador: dizer ONDE foi procurado é o que permite
        # consertar. Antes isto subia como FileNotFoundError na cara dele.
        base[u"aviso"] = (u"o banco de %s não está no disco: não achei o índice em %s. "
                          u"Enquanto isso, a copy sai no modo manual."
                          % (nome_modo(modo).lower(), os.path.join(raiz, u"indice.json")))
        return base
    indice = BM.carregar(raiz)
    ofertas = BM.buscar(raiz, formato=formato, nicho=nicho, persona=persona, limite=12, indice=indice)
    base[u"ofertas"] = [{u"destino": o[u"destino"], u"anunciante": o[u"anunciante"], u"nota": o[u"nota"],
                         u"porque": o[u"porque"], u"copys": o[u"copys"],
                         u"palavras_mediana": o[u"palavras_mediana"]} for o in ofertas]

    if not ofertas:
        base[u"aviso"] = (u"nenhuma oferta do banco de %s tem formato ou nicho em comum com esta. "
                          u"Reveja os três campos da busca ou escreva a copy no modo manual."
                          % nome_modo(modo).lower())
        return base

    filas = []
    for o in ofertas:
        ms = BM.modelos(raiz, o[u"destino"], uma_por_copy=True, indice=indice)
        if ms:
            filas.append((o, ms))

    modelos = []
    for o, m in _rodizio(filas, quantas, set(pular or ())):
        modelos.append({
            u"slug": m[u"slug"], u"destino": o[u"destino"], u"anunciante": o[u"anunciante"],
            u"nota": o[u"nota"], u"porque": o[u"porque"],
            u"formato": m.get(u"formato") or u"", u"nicho": m.get(u"nicho") or u"",
            u"persona": m.get(u"persona") or u"", u"promessa": m.get(u"promessa") or u"",
            u"gancho": m.get(u"gancho") or u"", u"volume": m.get(u"volume") or u"",
            u"palavras": m.get(u"palavras") or 0,
            # O tamanho alvo e o do MODELO, nao uma media do banco: a mediana por oferta vai de 72 a
            # 315 palavras, entao mirar na media do banco erra nas duas pontas.
            u"palavras_alvo": m.get(u"palavras") or 0,
            u"copy_md": os.path.join(raiz, m.get(u"onde") or u"fontes", m[u"slug"], u"copy.md"),
        })

    base[u"modelos"] = modelos
    if len(modelos) < quantas:
        base[u"aviso"] = (u"você pediu %d e o banco de %s tem %d copy(s) distinta(s) de oferta parecida. "
                          u"Escrevo %d; o resto ficaria sem modelo, e copy sem modelo não é modelagem."
                          % (quantas, nome_modo(modo).lower(), len(modelos), len(modelos)))
    return base


def modelos_gastos(oferta_dir, lote_abs, ped_velho=None):
    u"""Todo modelo que este lote ja queimou: o pedido original, o que esta escrito no lote AGORA e o
    que foi para descartadas/.

    Sem o lote e sem os descartados, refazer devolvia o modelo da propria copy que acabava de ser
    rejeitada: foi o que aconteceu em 16/11/2026, na primeira vez que o botao rodou de verdade. O
    pedido original so conhece a primeira rodada; a segunda refeita nao estava em lugar nenhum."""
    import glob as _glob
    from construcao import refazer_copy as RC

    g = set(x.get(u"slug") for x in ((ped_velho or {}).get(u"modelos") or []) if x.get(u"slug"))
    for p in [lote_abs] + sorted(_glob.glob(os.path.join(pasta_pedidos(oferta_dir), u"descartadas", u"*.md"))):
        if not os.path.exists(p):
            continue
        with io.open(p, encoding="utf-8") as f:
            g.update(RC.modelos(f.read()))
    return g


def enfileirar_refazer(oferta_dir, ticket_constr, lote_rel, n, bancos=None):
    u"""Poe na fila a reescrita da copy `n` do lote `lote_rel`. Devolve (id do ticket, erro, pedido).

    O modelo da refeita nao pode ser nenhum dos que o lote ja gastou: refazer em cima do mesmo modelo
    devolve a mesma copy com outras palavras. Os gastos saem do proprio pedido daquele lote.

    O agente escreve so o texto novo, num arquivo a parte; quem troca dentro do lote e o
    construcao/refazer_copy.py, no passo seguinte do fluxo. Agente editando o lote no lugar poe as
    outras copys em risco."""
    from construcao import criativos as C
    from construcao import refazer_copy as RC
    from motor import config

    lote_abs = os.path.join(oferta_dir, lote_rel.replace(u"/", os.sep))
    if not os.path.exists(lote_abs):
        return None, u"não achei o lote %s" % lote_rel, None
    with io.open(lote_abs, encoding="utf-8") as f:
        _, secs = RC.secoes(f.read())
    if not 1 <= n <= len(secs):
        return None, u"o lote tem %d copy(s): não existe a de número %d" % (len(secs), n), None

    # o pedido daquele lote: de la saem o modo, a busca e os modelos ja gastos
    m = re.search(r"copys-(\d+)\.md$", lote_rel)
    ped_velho = {}
    if m:
        p = os.path.join(pasta_pedidos(oferta_dir), u"pedido-%s.json" % m.group(1))
        ped_velho = _json(p, {}) or {}
    modo = ped_velho.get(u"modo") or u"produto"
    # o guardado vence a busca que aquele lote usou: se o operador corrigiu o nicho depois, a refeita
    # tem de nascer do nicho corrigido, senao ela repete o erro que o fez rejeitar a copy
    busca = dict(ped_velho.get(u"busca") or {})
    for k, v in (_json(arq_busca(oferta_dir), {}) or {}).items():
        if k in (u"formato", u"nicho", u"persona") and (v or u"").strip():
            busca[k] = v.strip()
    gastos = modelos_gastos(oferta_dir, lote_abs, ped_velho)

    ped = pedido(oferta_dir, modo, busca.get(u"formato") or u"", busca.get(u"nicho") or u"",
                 busca.get(u"persona") or u"", 1, bancos, pular=gastos)
    if not ped[u"modelos"]:
        return None, (ped[u"aviso"] or u"o banco não tem outro modelo para esta oferta: "
                      u"os %d que ele tinha já foram usados neste lote." % len(gastos)), ped

    ped[u"refazendo"] = {u"lote": lote_rel, u"copy": n, u"pulados": sorted(gastos)}
    caminho = gravar(oferta_dir, ped)
    k = int(re.search(r"(\d+)\.json$", caminho).group(1))
    rel_pedido = u"Criativos/_copy/" + os.path.basename(caminho)
    rel_refeita = u"Criativos/_copy/refeita-%02d.md" % k
    tid = u"recopy-%s-%02d" % (C.base_id(ticket_constr), k)

    entrada = dict(ticket_constr.get(u"entrada") or {})
    entrada.update({u"pedido": rel_pedido, u"saida_refeita": rel_refeita, u"lote": lote_rel,
                    u"copy_n": n, u"quantas": 1, u"modo_copy": modo, u"nome_modo": nome_modo(modo),
                    u"titulo_copy": secs[n - 1][0]})
    ticket = {u"id": tid, u"oferta": ticket_constr[u"oferta"], u"fluxo": u"refazer-copy-criativo",
              u"prioridade": 2, u"entrada": entrada, u"estado": u"pendente", u"passo": 0,
              u"origem": ticket_constr[u"id"]}
    destino = os.path.join(config.FILA_DIR, tid + u".json")
    tmp = destino + u".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(ticket, ensure_ascii=False, indent=1) + u"\n")
    os.replace(tmp, destino)
    return tid, None, ped


# ---------------------------------------------------------------- a copy escrita, conferida
# Duas regras que o operador travou depois do primeiro lote de dez criativos:
#
#   1. A copy do video nao fala de valor. O preco mora na pagina, onde quem le confere o numero
#      contra o checkout e onde uma troca de preco e uma troca de texto. Na narracao gravada o preco
#      envelhece junto com o anuncio: trocar o valor passa a significar refazer o video.
#   2. Toda copy fecha com um CTA claro, verbo de acao MAIS destino ("clique agora em Saiba Mais").
#      Criativo que acaba numa afirmacao deixa o espectador sem o passo seguinte, e e o fecho que
#      decide o clique.
#
# A conferencia APONTA e nao conserta, e nao bloqueia nada: quem reescreve, ou decide usar assim
# mesmo, e o operador. Por isso ela devolve o TRECHO achado, nao so o nome da regra: quem le precisa
# saber qual frase mexer, senao le a copy inteira de novo para procurar.

# A moeda leva o numero junto, para o aviso mostrar o preco inteiro, e nao depende do espaco
# ("R$ 27,90" e "R$27,90" sao o mesmo preco).
RX_MOEDA = re.compile(u"(?:R\\$|US\\$|\u20ac|\\bUSD\\b)\\s*[\\d.,]*", re.I)
# Palavra de preco com fronteira dos dois lados: "valoriza" CONTEM "valor" e nao e mencao de valor.
# Aviso falso e aviso que o operador aprende a ignorar, e ai o verdadeiro passa junto com ele.
RX_PRECO = re.compile(u"\\b(?:pre[\u00e7c]os?|parcelas?|parcelado|desconto|promo[\u00e7c][\u00e3a]o|"
                      u"gr[\u00e1a]tis|gratuito|gratuita|centavos|investimento|"
                      u"custa|custam|custar|custou|custava|sem custo|custo zero|custo total|"
                      u"\\d+(?:[.,]\\d+)?\\s*(?:reais|d[\u00f3o]lares))\\b", re.I)
# "valor" e "reais" sozinhos nao sao preco. Nas dez primeiras copys o conferidor apontou "meco o
# resistor pelo valor impresso" e "onde medir com o valor esperado do lado", que e como o nicho de
# bancada fala, e apontaria "casos reais". O que faz da palavra um preco e a frase em volta dela.
RX_VALOR = re.compile(u"\\b(?:o melhor [\u00e9e] o valor|qual (?:[\u00e9e] )?o valor|"
                      u"o valor (?:[\u00e9e]|fica|sai|cabe)|pelo valor (?:que|de)|"
                      u"por esse valor|nesse valor|por esse pre[\u00e7c]o|"
                      u"valor (?:promocional|total|cheio|simb[\u00f3o]lico|justo|baixo|de hoje|"
                      u"do acesso|do investimento))\\b", re.I)
# O comparativo nao traz numero nenhum e passaria pelas duas de cima: "sai por menos que um almoco
# na estrada" foi exatamente o que apareceu no lote de dez.
RX_COMPARA = re.compile(u"\\b(?:sai por|sai a|fica por|sai mais barato|mais barato|"
                        u"menos (?:do )?que um|menos de um|pre[\u00e7c]o de um|cabe no bolso|"
                        u"de gra[\u00e7c]a|por apenas|por s[\u00f3o])\\b", re.I)

# So verbo que MANDA o espectador agir. "abre", "pega" e "fica" ficam de fora de proposito: aparecem
# no meio de qualquer copy ("voce abre na tela o cartao") e dariam CTA por acidente.
RX_CTA_VERBO = re.compile(u"\\b(?:cliqu[ea]|clica|clicar|toqu[ea]|toca|tocar|apert[ae]|aperta|"
                          u"acess[ae]|acessar|entr[ae]|garant[ae]|pegu[ea]|baix[ae]|baixar|"
                          u"aproveit[ae]|assin[ae]|corre|v[\u00e1a] em|vai em|comece)\\b", re.I)
RX_CTA_DESTINO = re.compile(u"\\b(?:saiba mais|aqui embaixo|a[\u00edi] embaixo|logo abaixo|aqui abaixo|"
                            u"no link|do link|o link|no bot[\u00e3a]o|do bot[\u00e3a]o|o bot[\u00e3a]o|"
                            u"na descri[\u00e7c][\u00e3a]o|no primeiro coment[\u00e1a]rio)\\b", re.I)

# Quantas frases do fim contam como o fecho. Duas, porque o CTA costuma vir partido em "entao toque
# aqui embaixo" mais "e garanta o acesso", e exigir tudo na ultima frase reprovaria copy boa.
FRASES_DO_FECHO = 2


def _frases(txt):
    return [f.strip() for f in re.split(u"[.!?\\n]+", txt or u"") if f.strip()]


def conferir(falada):
    u"""Os problemas de regra de UMA copy narrada, em linguagem de operador. Lista vazia = passou.

    Recebe so o texto FALADO. O cabecalho do lote e o bloco de procedencia (modelo, frase a frase,
    takes) citam preco de proposito, porque dizem de onde cada numero saiu, e nao sao narrados."""
    txt = falada if isinstance(falada, str) else u""
    achados = []
    for rx in (RX_MOEDA, RX_PRECO, RX_VALOR, RX_COMPARA):
        for m in rx.finditer(txt):
            t = m.group(0).strip().strip(u",")
            if t and t.lower() not in [a.lower() for a in achados]:
                achados.append(t)
    problemas = []
    if achados:
        problemas.append(u"men\u00e7\u00e3o de valor, que n\u00e3o entra em copy de v\u00eddeo: "
                         + u", ".join(achados[:5]))

    fecho = u" ".join(_frases(txt)[-FRASES_DO_FECHO:])
    if not RX_CTA_VERBO.search(fecho):
        problemas.append(u"sem CTA no fecho: a copy acaba sem mandar a pessoa agir "
                         u"(ex: clique agora em Saiba Mais)")
    elif not RX_CTA_DESTINO.search(fecho):
        problemas.append(u"CTA sem destino: diz a a\u00e7\u00e3o, n\u00e3o diz para onde ir "
                         u"(ex: em Saiba Mais, no bot\u00e3o aqui embaixo)")
    return problemas


def pasta_pedidos(oferta_dir):
    return os.path.join(oferta_dir, u"Criativos", u"_copy")


def gravar(oferta_dir, ped):
    u"""Grava o pedido, uma rodada por arquivo: a anterior fica, para se poder voltar a ela."""
    d = pasta_pedidos(oferta_dir)
    if not os.path.isdir(d):
        os.makedirs(d)
    n = 1 + len([f for f in os.listdir(d) if re.match(r"^pedido-\d+\.json$", f)])
    caminho = os.path.join(d, u"pedido-%02d.json" % n)
    tmp = caminho + u".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(ped, ensure_ascii=False, indent=1) + u"\n")
    os.replace(tmp, caminho)
    return caminho


def enfileirar(oferta_dir, ticket_constr, modo, formato=u"", nicho=u"", persona=u"",
               quantas=QUANTAS, bancos=None):
    u"""O botão "Escrever a copy" da aba: confere, grava o pedido e põe o ticket na fila.

    Devolve (id do ticket, erro, pedido). Erro e pedido vêm juntos de propósito quando o banco não
    tem modelo: o operador precisa ver a busca que não achou nada para saber qual campo corrigir."""
    if modo not in dict(MODOS):
        return None, u"modo desconhecido: %s" % modo, None
    if not usa_banco(modo):
        return None, u"modo manual: a copy vem de você, não há o que escrever aqui.", None

    from construcao import criativos as C
    from motor import config
    if not C.takes(oferta_dir):
        return None, (u"não há takes ainda: puxe a pasta do Drive ou envie os vídeos antes. "
                      u"A copy nasce depois dos takes, para caber neles."), None

    ped = pedido(oferta_dir, modo, formato, nicho, persona, quantas, bancos)
    if not ped[u"modelos"]:
        return None, ped[u"aviso"], ped

    # o que ele escreveu nos tres campos passa a valer para as proximas: e resposta, nao digitacao
    guardar_busca(oferta_dir, formato, nicho, persona)

    caminho = gravar(oferta_dir, ped)
    n = int(re.search(r"(\d+)\.json$", caminho).group(1))
    rel_pedido = u"Criativos/_copy/" + os.path.basename(caminho)
    rel_saida = u"Criativos/_copy/copys-%02d.md" % n
    tid = u"copy-%s-%02d" % (C.base_id(ticket_constr), n)

    entrada = dict(ticket_constr.get(u"entrada") or {})
    entrada.update({u"pedido": rel_pedido, u"saida_copys": rel_saida, u"quantas": quantas,
                    u"modo_copy": modo, u"nome_modo": nome_modo(modo)})
    ticket = {u"id": tid, u"oferta": ticket_constr[u"oferta"], u"fluxo": u"escrever-copy-criativo",
              u"prioridade": 2, u"entrada": entrada, u"estado": u"pendente", u"passo": 0,
              u"origem": ticket_constr[u"id"]}
    destino = os.path.join(config.FILA_DIR, tid + u".json")
    tmp = destino + u".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(ticket, ensure_ascii=False, indent=1) + u"\n")
    os.replace(tmp, destino)
    return tid, None, ped
