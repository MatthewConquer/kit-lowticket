# -*- coding: utf-8 -*-
u"""As CHECAGENS da skill `projetar-micro-saas` viram comando.

    python3 construcao/conferir_upsell.py <modo> <pasta da oferta>

Saída 0 quando passa. Saída 1 e a lista do que falta na saída padrão, que é o que o motor devolve
ao prompt da nova tentativa do passo (ver `passo_claude` e `conferencia_reprovada` no agente.py).

Dentro de um chat, "toda frase do conteúdo tem fonte" é uma esperança. Aqui é uma contagem. Duas
destas quatro conferências existem por erro cometido nos produtos de origem do pacote: a de
complementos reprova justificativa que cite outro produto ("o SonoPet tem"), e a de referência
técnica não deixa passar frase do conteúdo sem fonte.

A regra do "não acessado" vale nas quatro: um item pode ficar sem fonte quando a linha DECLARA qual
fonte não abriu. A VPS leva 429 do YouTube no segundo pedido e 403 do Reddit (medido em
09/11/2026), e isso precisa virar informação escrita, não buraco silencioso.
"""
import glob
import io
import json
import os
import re
import sys

MODOS = ("filtro", "referencia-tecnica", "motor", "complementos", "concepcao")
ARQUIVO = {"filtro": "filtro.json", "referencia-tecnica": "pesquisa-dominio.md", "motor": "motor.md",
           "complementos": "complementos.md", "concepcao": "CONCEPCAO*.md"}
NAO_ACESSADO = u"não acessado"
OUTROS_PRODUTOS = (u"SonoPet", u"Consultor da Reforma")
MARCAS = (u"[DECIDIDO]", u"[PROPOSTO]", u"[ABERTO]")
MAX_COMPLEMENTOS = 4
MIN_CASOS = 3


def _ler(pasta, modo):
    """O texto do arquivo deste modo. (None, falta) quando ele não existe."""
    padrao = os.path.join(pasta, "Upsell", ARQUIVO[modo])
    achados = sorted(glob.glob(padrao))
    if not achados:
        return None, u"falta o arquivo Upsell/%s" % ARQUIVO[modo]
    try:
        return io.open(achados[0], encoding="utf-8").read(), None
    except (OSError, IOError) as ex:
        return None, u"não deu para ler Upsell/%s: %s" % (ARQUIVO[modo], ex)


def _secao(texto, titulo):
    """O trecho de um cabeçalho até o próximo do mesmo nível. Vazio quando o cabeçalho não existe."""
    i = texto.find(titulo)
    if i < 0:
        return u""
    fim = texto.find(u"\n## ", i + 1)
    return texto[i:fim if fim > 0 else len(texto)]


def _linhas_de_tabela(trecho):
    """As linhas de dado de uma tabela markdown: sem o cabeçalho e sem a linha de trações."""
    fora = []
    for linha in trecho.splitlines():
        linha = linha.strip()
        if not linha.startswith(u"|"):
            continue
        celulas = [c.strip() for c in linha.strip(u"|").split(u"|")]
        if not celulas or all(set(c) <= set(u"-: ") for c in celulas):
            continue
        fora.append(celulas)
    return fora[1:] if fora else []          # a primeira é o cabeçalho


def filtro(pasta):
    u"""O Upsell/filtro.json é JSON de verdade, com `reprovou` booleano.

    Quem lê esse arquivo é o `condicao_ok` do motor, que engole QUALQUER erro e devolve falso. Um
    arquivo com ```json em volta, ou com uma frase antes do `{`, faz o passo que pergunta ao dono
    ser PULADO em silêncio, e a fase segue horas projetando um app que não fecha em um clique: o
    anti-objetivo 1 da spec acontecendo sem ninguém ver. E `"false"` como texto é verdadeiro para o
    `bool()`, o que perguntaria ao dono à toa."""
    texto, falta = _ler(pasta, "filtro")
    if falta:
        return [falta]
    try:
        d = json.loads(texto)
    except ValueError as ex:
        return [u"Upsell/filtro.json não é JSON válido (%s): grave só o objeto, sem ```json em "
                u"volta e sem texto antes nem depois" % ex]
    if not isinstance(d, dict) or u"reprovou" not in d:
        return [u'falta o campo "reprovou" em Upsell/filtro.json']
    if not isinstance(d[u"reprovou"], bool):
        return [u'"reprovou" tem que ser true ou false, sem aspas: veio %r' % (d[u"reprovou"],)]
    if d[u"reprovou"] and not (d.get(u"motivo") or u"").strip():
        return [u'"reprovou" e true e o "motivo" esta vazio: sem ele o dono nao sabe qual das cinco '
                u"perguntas falhou"]
    return []


def referencia_tecnica(pasta):
    u"""Toda linha do registro tem fonte, ou declara qual fonte não abriu."""
    texto, falta = _ler(pasta, "referencia-tecnica")
    if falta:
        return [falta]
    trecho = _secao(texto, u"## Registro das fontes")
    if not trecho:
        return [u'falta a seção "## Registro das fontes" em Upsell/pesquisa-dominio.md']
    linhas = _linhas_de_tabela(trecho)
    if not linhas:
        return [u"o registro das fontes está vazio: nenhum item do conteúdo foi registrado"]
    faltas = []
    for celulas in linhas:
        if len(celulas) < 3:
            faltas.append(u"linha curta demais no registro: %s" % u" | ".join(celulas))
            continue
        fonte = celulas[1]
        if NAO_ACESSADO in u" ".join(celulas).lower():
            continue
        if not fonte or set(fonte) <= set(u"—- ?"):
            faltas.append(u'sem fonte, e sem declarar "não acessado": %s' % celulas[0][:80])
    return faltas


def motor(pasta):
    u"""Os três casos no papel, a tabela S/C/P e a fronteira do que o sistema nunca faz."""
    texto, falta = _ler(pasta, "motor")
    if falta:
        return [falta]
    faltas = []
    casos = len(re.findall(r"^###\s+Caso\b", texto, re.M))
    if casos < MIN_CASOS:
        faltas.append(u"só %d caso(s) testado(s) no papel: a skill pede %d (simples, com alteração, no limite)"
                      % (casos, MIN_CASOS))
    if not _linhas_de_tabela(_secao(texto, u"## Entradas")):
        faltas.append(u'falta a tabela S/C/P na seção "## Entradas": é ela que mostra o que sobrou para a pessoa')
    fronteira = _secao(texto, u"## O sistema NUNCA")
    if not fronteira:
        faltas.append(u'falta a seção "## O sistema NUNCA"')
    else:
        itens = [l for l in fronteira.splitlines() if l.strip().startswith(u"- ")]
        if not itens:
            faltas.append(u'a seção "## O sistema NUNCA" está vazia')
        sem_motivo = [l for l in itens if u":" not in l]
        if sem_motivo:
            faltas.append(u"linha da fronteira sem motivo (use \"- o que: por quê\"): %s" % sem_motivo[0].strip()[:80])
    return faltas


def complementos(pasta):
    u"""No máximo quatro, e nenhum justificado por outro produto do dono."""
    texto, falta = _ler(pasta, "complementos")
    if falta:
        return [falta]
    # só a seção dos escolhidos: "Agenda de laudos: canibaliza o SonoPet" nos DESCARTADOS é a
    # resposta certa à quinta pergunta do filtro, e reprovava
    escolhidos_txt = _secao(texto, u"## Escolhidos")
    escolhidos = re.findall(r"^###\s+(.+)$", escolhidos_txt, re.M)
    faltas = []
    if not escolhidos:
        faltas.append(u'nenhum complemento em "## Escolhidos" (use "### <nome da aba>")')
    if len(escolhidos) > MAX_COMPLEMENTOS:
        faltas.append(u"%d complementos escolhidos: o máximo é %d" % (len(escolhidos), MAX_COMPLEMENTOS))
    for p in OUTROS_PRODUTOS:
        if p.lower() in escolhidos_txt.lower():
            faltas.append(u'"%s" aparece na justificativa: o complemento entra pela rotina DESTA persona, '
                          u"nunca porque outro produto tem" % p)
    return faltas


def concepcao(pasta):
    u"""As dez partes do modelo, e toda decisão marcada."""
    texto, falta = _ler(pasta, "concepcao")
    if falta:
        return [falta]
    faltas = [u"falta a Parte %d" % n for n in range(1, 11)
              if not re.search(r"^##\s+Parte\s+%d\b" % n, texto, re.M)]
    decisoes = [l for l in texto.splitlines() if u"Decisão:" in l]
    if not decisoes:
        faltas.append(u"nenhuma decisão no documento: cada uma entra marcada [DECIDIDO], [PROPOSTO] ou [ABERTO]")
    sem_marca = [l for l in decisoes if not any(m in l for m in MARCAS)]
    if sem_marca:
        faltas.append(u"decisão sem marca [DECIDIDO]/[PROPOSTO]/[ABERTO]: %s" % sem_marca[0].strip()[:80])
    # a política é o que impede a mesma pergunta de casa de subir ao dono a cada rodada: sem ela
    # lida, a Parte 10.2 volta a ter as 12 da primeira vez em vez das 3 que eram do produto
    if u"POLITICA-UPSELL" not in texto:
        faltas.append(u"o documento não cita docs/POLITICA-UPSELL.md: a Parte 10.2 só fica com as perguntas "
                      u"de produto depois de a política ser lida e classificar o resto")
    if not re.search(r"^###\s+10\.4\b", texto, re.M):
        faltas.append(u"falta a seção \"### 10.4 Para a política\": o que é da casa e a política ainda não "
                      u"cobre vira proposta de política ali, nunca pergunta ao dono; sem nenhum, escreva "
                      u"\"nada novo nesta rodada\"")
    return faltas


FUNCAO = {"filtro": filtro, "referencia-tecnica": referencia_tecnica, "motor": motor,
          "complementos": complementos, "concepcao": concepcao}


def main(argv):
    if len(argv) < 3 or argv[1] not in MODOS:
        print(u"uso: conferir_upsell.py <modo> <pasta da oferta>\nmodos: %s" % u", ".join(MODOS))
        return 1
    faltas = FUNCAO[argv[1]](argv[2])
    if not faltas:
        print(u"%s: ok" % argv[1])
        return 0
    print(u"%s reprovou:" % argv[1])
    for f in faltas:
        print(u"  - %s" % f)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
