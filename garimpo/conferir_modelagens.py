# -*- coding: utf-8 -*-
"""Reprova modelagem que e recorte do publico que o concorrente ja atende.

    python3 garimpo/conferir_modelagens.py <pasta_da_oferta>

Entra como "conferir" do passo modelar: codigo de saida diferente de 0 faz o motor repetir o passo
com o motivo no prompt, e na segunda reprovacao ele avisa e segue, que e a regra da casa para
conferencia (ela nao derruba, ela aponta).

A regra, que a skill tier-de-persona ja tinha no Passo 1 e nao estava sendo cumprida: TROQUE O VALOR
DO SLOT da headline, nunca acrescente um qualificador ao publico. Pomar virou Apiario porque o
valor do slot "oficio" trocou. Os Guias de Poda viraram "para produtores de viveiro" porque alguem
grudou uma locucao no fim: sai o mesmo produto para um quarto do publico, que e perda por
construcao, nao diferenciacao.

Quatro redes, de proposito independentes, porque cada uma pega um jeito diferente de errar:

    o rabo          duas headlines que dividem o comeco e mudam so o fim. E a assinatura da poda: as
                    quatro dividiam 89% da frase. Nas colmeias, que e o caso bom, o valor do slot vive
                    no MEIO da frase e o prefixo comum e um terco.
    o qualificador  valor_novo igual ao valor_original, ou contendo ele inteiro ("colmeias" -> "colmeias
                    de serra" e estreitar, nao trocar).
    o sobrevivente  o valor antigo do slot ainda aparece na headline nova, pelas palavras dele.
    a declaracao    a persona precisa DIZER o que trocou e o que muda dentro do entregavel. Se o que
                    muda e "o titulo e os exemplos", o produto sai igual e nao houve modelagem.
"""
import io, json, os, re, sys, unicodedata

PREFIXO_MAX = 0.60      # prefixo comum acima disso, em cima da headline mais curta, e rabo trocado
SOBREVIVE_MIN = 0.70    # tanto das palavras do valor antigo reaparecendo na headline nova
NOVOS = ("slot", "valor_original", "valor_novo", "o_que_muda_no_entregavel")

PARADAS = set(u"""de da do das dos para por com sem que uma uns umas em na no nas nos ate sobre como
mais menos muito pouco seu sua seus suas esse essa este esta aquele aquela quem onde quando""".split())
# mexer so nisto nao e modelagem: o entregavel sai com as mesmas paginas
TROCO = set(u"""titulo titulos subtitulo capa capas nome nomes exemplo exemplos linguagem tom voz
apenas somente nada igual mesma mesmo mesmas mesmos""".split())


def _sem_acento(s):
    return u"".join(c for c in unicodedata.normalize("NFD", s or u"") if unicodedata.category(c) != "Mn")


def _norm(s):
    """Minusculas, sem acento, sem pontuacao, espacos colapsados: para comparar frase com frase."""
    return re.sub(r"\s+", u" ", re.sub(r"[^0-9a-z ]+", u" ", _sem_acento(s or u"").lower())).strip()


def _palavras(s):
    """As palavras que carregam sentido: tres letras ou mais e fora da lista de paradas."""
    return [p for p in _norm(s).split() if len(p) >= 3 and p not in PARADAS]


def _prefixo(a, b):
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]: i += 1
    return i


def conferir(personas):
    """Lista de motivos, em portugues, para o agente ler na tentativa seguinte. Vazia = passou."""
    fora = []
    if not personas:
        return [u"nenhuma persona no modelagens.json. Se nenhuma candidata passou nos filtros, o "
                u"03-modelagens.md tem de dizer isso e por quê, e o arquivo ainda assim não pode ficar vazio."]

    for m in personas:
        quem = u"persona %s (%s)" % (m.get("n"), (m.get("nome") or u"")[:40])
        faltam = [k for k in NOVOS if not (m.get(k) or u"").strip()]
        if faltam:
            fora.append(u"%s não declarou %s. Toda persona tem de dizer QUAL slot da headline ela troca, "
                        u"o valor que estava lá, o que entra no lugar, e o que muda dentro do entregável."
                        % (quem, u", ".join(faltam)))
            continue

        velho, novo, head = m["valor_original"], m["valor_novo"], m.get("headline") or u""
        nv, nn = _norm(velho), _norm(novo)
        if nv == nn:
            fora.append(u"%s põe o mesmo valor no slot (%s). Isso não é modelagem: é a oferta de origem "
                        u"com outra capa." % (quem, velho))
        elif nv and nv in nn:
            fora.append(u"%s não troca o valor do slot, acrescenta um qualificador a ele (%s -> %s). "
                        u"Estreitar o público é recorte: o produto sai igual e vende para menos gente."
                        % (quem, velho, novo))

        pv = _palavras(velho)
        if pv:
            nh = _norm(head)
            dentro = sum(1 for p in set(pv) if re.search(r"\b%s\b" % re.escape(p), nh))
            if dentro / float(len(set(pv))) >= SOBREVIVE_MIN:
                fora.append(u"%s diz que trocou o slot para '%s', mas o valor antigo ('%s') continua na "
                            u"headline. O que mudou foi o público, não a oferta." % (quem, novo, velho))

        muda = m["o_que_muda_no_entregavel"]
        pm = _palavras(muda)
        if pm and all(p in TROCO for p in pm):
            fora.append(u"%s diz que no entregável muda '%s'. Se as páginas são as mesmas, não houve "
                        u"modelagem: houve um recorte do público do concorrente." % (quem, muda))

    # o rabo: duas headlines que dividem o comeco
    for i in range(len(personas)):
        for j in range(i + 1, len(personas)):
            a, b = _norm(personas[i].get("headline")), _norm(personas[j].get("headline"))
            if not a or not b: continue
            curto = min(len(a), len(b))
            pref = _prefixo(a, b)
            if curto and pref / float(curto) > PREFIXO_MAX:
                fora.append(u"as personas %s e %s dividem %d%% do começo da headline e mudam só o fim "
                            u"('%s...'). Esse é o desenho do recorte: mesma oferta, público fatiado. "
                            u"O valor do slot tem de trocar DENTRO da frase, não ganhar uma locução no rabo."
                            % (personas[i].get("n"), personas[j].get("n"),
                               int(100 * pref / curto), a[:60]))
    return fora


def achar(pasta):
    for rel in ("modelagens.json", os.path.join("00-origem", "modelagens.json")):
        p = os.path.join(pasta, rel)
        if os.path.isfile(p): return p
    return None


def main(argv):
    if len(argv) < 2:
        print(u"uso: conferir_modelagens.py <pasta_da_oferta>"); return 2
    p = achar(argv[1])
    if not p:
        print(u"não achei modelagens.json em %s (nem em 00-origem/). O passo modelar tem de gravá-lo." % argv[1])
        return 1
    try:
        personas = json.load(io.open(p, encoding="utf-8"))
    except Exception as ex:
        print(u"modelagens.json ilegível: %s" % ex); return 1
    if isinstance(personas, dict): personas = personas.get("personas") or [personas]
    motivos = conferir(personas)
    if not motivos:
        print(u"ok: %d persona(s), nenhuma é recorte do público do concorrente" % len(personas)); return 0
    print(u"REPROVADO: há modelagem por recorte em %s" % os.path.basename(p))
    for x in motivos: print(u"  - " + x)
    print(u"\nTroque o VALOR do slot da headline (ofício, ocasião, objeto, assunto, tema), nunca "
          u"acrescente um qualificador ao público. Se nenhuma candidata sobreviver, diga isso no "
          u"03-modelagens.md com o motivo, e proponha menos personas em vez de recortes.")
    return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv))
