"""Gera o .ass de legendas no padrão aprovado a partir da transcrição por palavra.

A transcrição (JSON de transcrever_audio.py) dá os tempos; a copy dá a grafia
(o Whisper erra acento, jargão do nicho e nomes: "periodo", "enxertia", "whatsapp").
As duas são alinhadas token a token; onde casam, entra a grafia da copy.

Blocos: 1-6 palavras, ~0,6-2,0 s, quebra em pontuação, pausa > 250 ms ou ao
estourar tamanho. Caixa alta, uma palavra-chave verde por bloco, até duas
linhas com \\N.

O --ajustes é o controle fino: o estilo vale para o bloco inteiro, e às vezes o
operador precisa de UMA palavra em outra cor ou outro tamanho, ou de consertar o
texto ou o tempo de um bloco. Como o .ass é regerado a cada render, conserto
feito à mão no arquivo morre no render seguinte: ele tem de entrar aqui.

Uso:
    python gerar_legendas.py transcricao.json copy.txt saida.ass
        [--chaves "poda,safra,corte,..."] [--modelo legenda-modelo.ass]
        [--ajustes ajustes.json]

O --modelo é opcional: ele serve só para aproveitar o cabeçalho de um .ass que
você já tenha. Sem ele (ou quando o arquivo não existe), o script escreve o
cabeçalho que está em CABECALHO_PADRAO, logo abaixo, que é o do padrão aprovado.
"""

import argparse
import difflib
import sys
import json
import re
import unicodedata
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

MAX_PALAVRAS = 5
MAX_DUR = 1.9
GAP_QUEBRA = 0.25
FIM_FRASE = ".!?…"
PONTUACAO = ".,!?;:…¿¡\"'"
# palavras que não fecham bloco nem linha (artigo, preposição, conjunção)
FUNCIONAIS = set("""de la el los las y o a en un una del al con por para sin que se su tu lo
os as do da dos das e ou em um uma uns umas no na nos nas com por para sem que se seu sua pelo pela ao aos à às""".split())


def norm(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^\w]", "", t)


def alinhar(palavras_tr, tokens_copy):
    """Devolve a lista de palavras a legendar, com tempos: o TEXTO é sempre o da copy (a copy é a narração; o
    Whisper erra grafia: "pochila", "bobinos"); os TEMPOS vêm da transcrição. Onde casam, é um para um; onde o
    transcritor trocou N palavras por M, as M da copy dividem o intervalo das N; palavra da copy que o transcritor
    não ouviu entra colada na anterior; palavra ouvida a mais é descartada.

    Cada item leva `i_tr`, o índice da palavra na transcrição de onde o tempo saiu (None quando não saiu de
    nenhuma, no caso da palavra que o transcritor não ouviu). É a âncora do --ajustes: o único identificador
    estável de uma palavra. Em troca de N por M, as M dividem o intervalo mas apontam para a palavra da
    transcrição de mesma ordem, limitada à última do trecho."""
    a = [norm(w["word"]) for w in palavras_tr]
    b = [norm(t) for t in tokens_copy]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                out.append({"start": palavras_tr[i1 + k]["start"], "end": palavras_tr[i1 + k]["end"], "texto": tokens_copy[j1 + k], "i_tr": i1 + k})
        elif tag == "replace":
            ini, fim = palavras_tr[i1]["start"], palavras_tr[i2 - 1]["end"]
            n = j2 - j1; passo = (fim - ini) / n
            for k in range(n):
                out.append({"start": ini + k * passo, "end": ini + (k + 1) * passo, "texto": tokens_copy[j1 + k], "i_tr": min(i1 + k, i2 - 1)})
        elif tag == "insert":
            ancora = out[-1]["end"] if out else (palavras_tr[i1]["start"] if i1 < len(palavras_tr) else 0.0)
            for k in range(j2 - j1):
                out.append({"start": ancora, "end": ancora + 0.05, "texto": tokens_copy[j1 + k], "i_tr": None})
        # delete: palavra ouvida que não está na copy (ruído do transcritor): não entra
    return out


def ass_time(t):
    t = max(0.0, t)
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def blocos(palavras):
    out = []
    atual = []
    for item in palavras:
        item = dict(item)
        if atual:
            dur = item["end"] - atual[0]["start"]
            gap = item["start"] - atual[-1]["end"]
            fim_pont = atual[-1]["texto"].rstrip()[-1:] in PONTUACAO
            cheio = len(atual) >= MAX_PALAVRAS or dur > MAX_DUR
            if cheio and norm(atual[-1]["texto"]) in FUNCIONAIS and len(atual) >= 3 and not fim_pont:
                # não fecha em palavra funcional: elas abrem o próximo bloco
                cauda = []
                while len(atual) >= 3 and norm(atual[-1]["texto"]) in FUNCIONAIS:
                    cauda.insert(0, atual.pop())
                out.append(atual)
                atual = cauda
            elif cheio or gap > GAP_QUEBRA or (fim_pont and len(atual) >= 2):
                out.append(atual)
                atual = []
        atual.append(item)
    if atual:
        out.append(atual)
    # blocos de 1 palavra muito curtos: funde com o anterior se couber
    fundidos = []
    for b in out:
        if fundidos and len(b) == 1 and len(fundidos[-1]) < MAX_PALAVRAS and (b[0]["end"] - fundidos[-1][0]["start"]) <= MAX_DUR + 0.3:
            fundidos[-1].extend(b)
        else:
            fundidos.append(b)
    return fundidos


def escapar(t):
    return t.replace("{", "(").replace("}", ")")


def recolorir(tags, cor):
    """Troca a cor de destaque dentro das tags da palavra atual: a de contorno (\\3c) quando existe (marca-texto), senão a do texto (\\c)."""
    if "\\3c" in tags:
        return re.sub(r"\\3c&H[0-9A-Fa-f]{8}&", lambda m: "\\3c" + cor, tags)
    return re.sub(r"\\c&H[0-9A-Fa-f]{8}&", lambda m: "\\c" + cor, tags)


def hex_para_ass(h):
    """#RRGGBB -> &H00BBGGRR& (formato de cor do .ass)."""
    h = h.strip().lstrip("#")
    if not re.match(r"^[0-9a-fA-F]{6}$", h): return "&H00FFFFFF&"
    return "&H00%s%s%s&" % (h[4:6], h[2:4], h[0:2])


POSICOES = {"rodape": (2, 340), "meio-baixo": (2, 620), "centro": (5, 0), "alto": (8, 260)}   # (Alignment, MarginV)


def ajustar_style(style, posicao="", tamanho=100, cor_texto="", cor_contorno="", cor_sombra=""):
    """Reescreve na linha Style: tamanho da fonte (campo 3), cores (4 texto, 5 secundária, 6 contorno, 7 sombra/caixa),
    alinhamento (19) e margem vertical (22)."""
    c = style.split(",")
    if tamanho and tamanho != 100: c[2] = str(max(20, int(round(int(c[2]) * tamanho / 100.0))))
    if cor_texto: c[3] = hex_para_ass(cor_texto)[:-1]
    if cor_contorno: c[5] = hex_para_ass(cor_contorno)[:-1]
    if cor_sombra: c[6] = c[6][:4] + hex_para_ass(cor_sombra)[4:-1]   # mantém a transparência (AA) do modelo, troca só a cor
    if posicao in POSICOES:
        al, mv = POSICOES[posicao]; c[18] = str(al); c[21] = str(mv)
    return ",".join(c)


# ---------- o controle fino: tratamento de UMA palavra e ajuste de bloco ----------
# O FORMATO E A ANCORA. O arquivo de --ajustes e {"ajustes": [...]} (ou a lista pelada), e cada item e:
#
#   {"palavra": 42, "texto": "refrigerador",            <- a ancora: indice na transcricao + grafia esperada
#    "cor": "#FF2200", "cor_contorno": "#000000",       <- tratamento daquela palavra
#    "tamanho": 130, "negrito": true, "italico": true,
#    "tags": "\\fax0.2",                                <- escotilha para tag .ass crua
#    "bloco": {"texto": "revisa la toma", "t": 12.5, "dur": 1.4}}   <- ajuste do bloco que a contem
#
# A ancora e a PALAVRA DA TRANSCRICAO, nunca o indice do bloco: `blocos()` refatia a fala a cada geracao
# (MAX_PALAVRAS, MAX_DUR, pausa), entao mudar a copy ou a transcricao faz o indice de bloco apontar para
# outro bloco. E o indice sozinho tambem nao basta: o `corte_narracao.py` (18/11/2026) REMOVE palavras do
# eixo, e no criativo de referencia tirar 10 palavras do meio renumerou as 123 seguintes. Por isso a
# ancora e o par (indice, grafia):
#
#   - a grafia confere no indice: casou, e aquela palavra;
#   - nao casou, a grafia reancora na ocorrencia mais proxima do indice (o caso do corte que apenas
#     deslocou a palavra) e sai AVISO dizendo para onde foi, para o operador regravar os ajustes;
#   - a grafia nao existe mais em lugar nenhum: a palavra foi removida pelo corte. O ajuste NAO e
#     aplicado e sai AVISO. Nem sumir calado, que faria o operador perder o conserto sem saber, nem
#     andar para a vizinha pelo indice, que pintaria a palavra errada;
#   - sem `texto`, o indice vale sozinho e sem conferencia: e a ancora fraca, para quem gera o arquivo
#     por programa dentro da mesma geracao.
#
# QUEM VENCE: o tratamento proprio vence a lista de chaves. A chave e regra para todas as ocorrencias
# daquela palavra; o tratamento e a excecao que o operador escreveu para AQUELA palavra. A palavra tratada
# deixa de receber a cor de chave, e nenhuma outra do bloco herda o destaque. Dois ajustes na mesma
# palavra somam, campo a campo, na ordem do arquivo: o ultimo que fala de um campo vence.
TRAT_CAMPOS = ("cor", "cor_contorno", "tamanho", "negrito", "italico", "tags")


def carregar_ajustes(caminho, avisos):
    """Lê o arquivo de --ajustes. Arquivo que falta ou está quebrado é AVISO, nunca erro: o criativo tem
    de sair legendado de todo jeito, e sem ajuste ele sai como sempre saiu."""
    if not caminho:
        return []
    try:
        d = json.loads(Path(caminho).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        avisos.append("AVISO: os ajustes de legenda não foram lidos (%s): %s" % (caminho, e))
        return []
    lista = d.get("ajustes") if isinstance(d, dict) else d
    if not isinstance(lista, list):
        avisos.append("AVISO: os ajustes de legenda de %s não são uma lista: nenhum foi aplicado" % caminho)
        return []
    return [a for a in lista if isinstance(a, dict)]


def ancorar(aj, palavras, avisos):
    """O índice da palavra da transcrição que este ajuste trata, ou None (e um AVISO na lista)."""
    i = aj.get("palavra")
    rotulo = aj.get("texto") or "?"
    if not isinstance(i, int) or isinstance(i, bool):
        avisos.append("AVISO: ajuste de legenda sem o índice da palavra (texto %r): ignorado" % rotulo)
        return None
    esperado = norm(aj.get("texto") or "")
    dentro = 0 <= i < len(palavras)
    if not esperado:
        if dentro:
            return i
        avisos.append("AVISO: ajuste de legenda na palavra %d, que não existe na transcrição (%d palavras): ignorado"
                      % (i, len(palavras)))
        return None
    if dentro and norm(palavras[i]["word"]) == esperado:
        return i
    cand = [k for k in range(len(palavras)) if norm(palavras[k]["word"]) == esperado]
    if not cand:
        avisos.append("AVISO: a palavra %d (%r) do ajuste de legenda não está mais na transcrição, "
                      "provavelmente removida por um corte: o ajuste não foi aplicado" % (i, rotulo))
        return None
    alvo = min(cand, key=lambda k: (abs(k - i), k))
    avisos.append("AVISO: a palavra %r do ajuste de legenda saiu do índice %d para o %d (a transcrição mudou): "
                  "reancorado pela grafia; regrave os ajustes" % (rotulo, i, alvo))
    return alvo


def tags_palavra(campos, tam_base):
    """As tags .ass do tratamento de uma palavra, ou "" quando não há tratamento. `tamanho` é em % do
    tamanho da fonte do estilo já ajustado, do mesmo jeito que o --tamanho é % do modelo."""
    t = ""
    if campos.get("cor"): t += "\\c" + hex_para_ass(str(campos["cor"]))
    if campos.get("cor_contorno"): t += "\\3c" + hex_para_ass(str(campos["cor_contorno"]))
    if campos.get("tamanho"):
        try: t += "\\fs%d" % max(10, int(round(tam_base * float(campos["tamanho"]) / 100.0)))
        except (TypeError, ValueError): pass
    if campos.get("negrito"): t += "\\b1"
    if campos.get("italico"): t += "\\i1"
    if campos.get("tags"): t += str(campos["tags"])
    return "{%s}" % t if t else ""


# Modelos de legenda. Cada um: a linha Style do .ass (fonte, tamanho, cores &H00BBGGRR&, contorno, sombra, caixa, posição),
# o modo de animação e as cores de destaque. Modos:
#   bloco    o bloco inteiro aparece de uma vez (entrada curta com escala)
#   palavra  as palavras vão acendendo uma a uma no tempo da fala; a atual em destaque, as próximas invisíveis
#   pop      como palavra, e a atual entra com um pulo de escala
#   marca    como palavra, e a atual ganha contorno grosso colorido (efeito de marca-texto)
#   flash    uma palavra por vez, sozinha na tela, grande
#   karaoke  o bloco inteiro aparece e a cor "preenche" cada palavra enquanto ela é falada (\kf)
# S(fonte, tam, cor, contorno, sombra, borda, alinh, mv): Style com valores usuais; 'Impact' vira Anton no Linux.
def S(fonte="Impact", tam=82, cor="&H00FFFFFF", cor2="&H00FFFFFF", contorno=8, sombra=4, borda=1, alinh=2, mv=340, bold=0, esp=1, fundo="&H78000000"):
    return "Style: Default,%s,%d,%s,%s,&H00000000,%s,%d,0,0,0,100,100,%d,0,%d,%d,%d,%d,65,65,%d,1" % (fonte, tam, cor, cor2, fundo, bold, esp, borda, contorno, sombra, alinh, mv)


ENTRADA = "{\\fad(35,35)\\fscx106\\fscy106\\t(0,90,\\fscx100\\fscy100)}"
VERDE, AMARELO, CIANO, LARANJA, PRETO, BRANCO = "&H00E8F000&", "&H0000E5FF&", "&H00FFE600&", "&H000A7AFF&", "&H00000000&", "&H00FFFFFF&"
ESTILOS = {   # os 5 modelos escolhidos pelo operador (19/09/2026); modos caixa, centro, bebas, pop, flash e karaoke continuam disponíveis no motor
    "padrao":  {"nome": u"Padrão: Impact, caixa alta, palavra-chave verde", "modo": "bloco", "style": S(), "chave": VERDE, "entrada": ENTRADA},
    "redonda": {"nome": u"Redonda: Montserrat, minúsculas, sombra macia, palavra-chave amarela", "modo": "bloco", "style": S(fonte="Montserrat", tam=64, contorno=5, sombra=3, bold=1), "chave": AMARELO, "entrada": "{\\fad(60,60)}", "caixa_alta": False},
    "palavra": {"nome": u"Palavra por palavra: acende no ritmo da fala, atual em amarelo", "modo": "palavra", "style": S(tam=88), "chave": AMARELO, "atual": "{\\c" + AMARELO + "}", "entrada": ""},
    "sombra":  {"nome": u"Sombra: sem contorno, sombra longa, palavra-chave laranja", "modo": "bloco", "style": S(fonte="Montserrat", tam=72, contorno=0, sombra=12, bold=1, fundo="&H60000000"), "chave": LARANJA, "entrada": ENTRADA},
    "marca":   {"nome": u"Marca-texto: a palavra falada ganha fundo amarelo, texto preto", "modo": "marca", "style": S(tam=84, contorno=7, sombra=2), "chave": AMARELO, "atual": "{\\c" + PRETO + "\\3c" + AMARELO + "\\bord14}", "entrada": ""},
}

# O cabeçalho do .ass, para quando NÃO há arquivo-modelo. O kit não traz nenhum .ass pronto de
# propósito: tudo o que um modelo carregaria é o que está aqui — a resolução de referência (1080x1920,
# a mesma do render) e a linha Format do [V4+ Styles]. A linha `Style: Default` abaixo é só o ponto de
# costura: ela é SEMPRE substituída pela do estilo escolhido em ESTILOS, aqui e quando vem modelo.
# Se você quiser um modelo seu, grave este cabeçalho num .ass, edite o que quiser e passe --modelo.
CABECALHO_PADRAO = u"""[Script Info]
Title: Criativo vertical - Legendas
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
%s
""" % S()


def montar_texto(bloco, chaves, cor_chave="&H00E8F000&", ate=None, tags_atual=None, caixa_alta=True, karaoke=False, trat=None):
    """Texto do bloco em .ass. `ate` (modos por palavra): as palavras depois desse índice ficam invisíveis e a de índice `ate`
    recebe `tags_atual` (fechadas com \\r, que volta ao estilo). `karaoke`: cada palavra leva \\kf com a sua duração.
    `trat`: {posição no bloco: tags do tratamento próprio}, que vence a cor de chave e, nos modos por palavra, entra
    depois das tags da palavra atual, para prevalecer sobre elas sem desligar a animação."""
    palavras = [escapar(it["texto"].upper() if caixa_alta else it["texto"]) for it in bloco]
    idx_chave = None
    for i, it in enumerate(bloco):
        if norm(it["texto"]) in chaves:
            idx_chave = i
            break
    # duas linhas se ficar largo
    total = sum(len(p) for p in palavras) + len(palavras) - 1
    if len(palavras) >= 3 and total > 14:
        corte = len(palavras) // 2
        if len(palavras) % 2 == 1:
            corte += 1
        while corte > 1 and norm(bloco[corte - 1]["texto"]) in FUNCIONAIS:
            corte -= 1
        if corte == 1 and norm(bloco[0]["texto"]) in FUNCIONAIS:
            corte = len(palavras) // 2 + 1
    else:
        corte = len(palavras)
    partes = []
    for i, p in enumerate(palavras):
        tg = (trat or {}).get(i) or ""
        if karaoke:
            cs = max(1, int(round((bloco[i]["end"] - bloco[i]["start"]) * 100)))
            p = "{\\kf%d}" % cs + p
        if ate is not None and i > ate:
            # ainda não falada: invisível, mas ocupa o lugar (o bloco não pula)
            p = ("{\\alpha&HFF&}" + tg + p + "{\\r}") if tg else ("{\\alpha&HFF&}" + p + "{\\alpha&H00&}")
        elif ate is not None and i == ate and tags_atual:
            p = tags_atual + tg + p + "{\\r}"
        elif tg:
            p = tg + p + "{\\r}"
        elif i == idx_chave and not karaoke:
            p = "{\\c" + cor_chave + "}" + p + "{\\r}"
        partes.append(p)
        if i == corte - 1 and i < len(palavras) - 1:
            partes.append("\\N")
    texto = ""
    for p in partes:
        if p == "\\N":
            texto = texto.rstrip() + "\\N"
        else:
            texto += p + " "
    return texto.strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("transcricao")
    ap.add_argument("copy")
    ap.add_argument("saida")
    ap.add_argument("--chaves", default="", help="palavras-chave (separadas por vírgula) que ficam verdes")
    ap.add_argument("--modelo", default="", help=".ass de onde tirar o cabeçalho (vazio ou inexistente = CABECALHO_PADRAO)")
    ap.add_argument("--hold", type=float, default=0.12, help="segundos que a legenda fica após a última palavra")
    ap.add_argument("--estilo", default="padrao", choices=sorted(ESTILOS), help="modelo de legenda (ver ESTILOS)")
    ap.add_argument("--posicao", default="", choices=["", "rodape", "meio-baixo", "centro", "alto"], help="onde o texto fica na tela (vazio = o do modelo)")
    ap.add_argument("--tamanho", type=int, default=100, help="tamanho da fonte em %% do modelo (70 a 130)")
    ap.add_argument("--cor-chave", default="", help="cor fixa da palavra-chave, #RRGGBB (vazio = a do modelo)")
    ap.add_argument("--cores-alternar", default="", help="cores #RRGGBB separadas por vírgula: a palavra-chave alterna entre elas, um bloco de cada vez")
    ap.add_argument("--sem-destaque", action="store_true", help="nenhuma palavra colorida")
    ap.add_argument("--cor-texto", default="", help="cor do texto, #RRGGBB (vazio = a do modelo)")
    ap.add_argument("--cor-contorno", default="", help="cor do contorno, #RRGGBB")
    ap.add_argument("--cor-sombra", default="", help="cor da sombra (ou da caixa, nos modelos com caixa), #RRGGBB")
    ap.add_argument("--cor-marca", default="", help="cor da letra dentro da marca-texto, #RRGGBB (só no modelo marca)")
    ap.add_argument("--caixa", default="", choices=["", "alta", "normal"], help="caixa alta ou como escrito (vazio = o do modelo)")
    ap.add_argument("--ajustes", default="", help="JSON com as exceções por palavra e os ajustes de bloco (ver o comentário do controle fino)")
    args = ap.parse_args()
    est = dict(ESTILOS[args.estilo])
    est["style"] = ajustar_style(est["style"], args.posicao, args.tamanho, args.cor_texto, args.cor_contorno, args.cor_sombra)
    if args.cor_marca and est.get("atual") and "\\3c" in est["atual"]:
        est["atual"] = re.sub(r"\\c&H[0-9A-Fa-f]{8}&", lambda m: "\\c" + hex_para_ass(args.cor_marca), est["atual"], count=1)
    if args.caixa: est["caixa_alta"] = (args.caixa == "alta")
    cores = [hex_para_ass(c) for c in args.cores_alternar.split(",") if c.strip()] if args.cores_alternar else []
    if args.cor_chave: est["chave"] = hex_para_ass(args.cor_chave)
    if est.get("atual") and (args.cor_chave or cores):
        est["atual_base"] = est["atual"]

    d = json.loads(Path(args.transcricao).read_text(encoding="utf-8"))
    palavras = [w for s in d["segments"] for w in s["words"] if norm(w["word"])]
    tokens_copy = Path(args.copy).read_text(encoding="utf-8-sig").split()
    itens = alinhar(palavras, tokens_copy)
    chaves = {norm(c) for c in args.chaves.split(",") if c.strip()}

    bl = blocos(itens)
    # os ajustes, da palavra da transcrição para a posição que ela ocupa nos blocos de HOJE
    avisos = []
    try: tam_base = int(float(est["style"].split(",")[2]))
    except (IndexError, ValueError): tam_base = 82
    onde = {}
    for bi, b in enumerate(bl):
        for k, it in enumerate(b):
            if it.get("i_tr") is not None and it["i_tr"] not in onde:
                onde[it["i_tr"]] = (bi, k)
    campos, ajustes_bloco = {}, {}
    for aj in carregar_ajustes(args.ajustes, avisos):
        idx = ancorar(aj, palavras, avisos)
        if idx is None:
            continue
        if idx not in onde:
            avisos.append("AVISO: a palavra %d (%r) do ajuste de legenda não é desenhada (a copy não a tem): "
                          "o ajuste não foi aplicado" % (idx, aj.get("texto") or "?"))
            continue
        bi, k = onde[idx]
        prop = {c: aj[c] for c in TRAT_CAMPOS if c in aj}
        if prop:
            campos.setdefault((bi, k), {}).update(prop)
        if isinstance(aj.get("bloco"), dict):
            ajustes_bloco.setdefault(bi, {}).update(aj["bloco"])
    trat = {}
    for (bi, k), prop in campos.items():
        tg = tags_palavra(prop, tam_base)
        if tg:
            trat.setdefault(bi, {})[k] = tg

    p_modelo = Path(args.modelo) if args.modelo else None
    modelo = p_modelo.read_text(encoding="utf-8") if (p_modelo and p_modelo.exists()) else CABECALHO_PADRAO
    cabecalho = modelo.split("[Events]")[0].rstrip()
    cabecalho = re.sub(r"^Style: Default,.*$", est["style"], cabecalho, flags=re.M) + "\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    linhas = []
    for i, b in enumerate(bl):
        aj_b = ajustes_bloco.get(i) or {}
        trat_b = trat.get(i)
        if aj_b.get("texto"):
            novas = str(aj_b["texto"]).split()
            antes = len(b)
            if len(novas) == antes:
                b = [dict(it, texto=t) for it, t in zip(b, novas)]
            elif novas:
                # outra contagem de palavras: as novas repartem o intervalo do bloco, como o `replace` do
                # alinhamento faz. Sem palavra para casar, o tratamento próprio daquele bloco cai fora.
                ini0, fim0 = b[0]["start"], b[-1]["end"]
                passo = (fim0 - ini0) / len(novas)
                b = [{"start": ini0 + j * passo, "end": ini0 + (j + 1) * passo, "texto": t, "i_tr": None}
                     for j, t in enumerate(novas)]
                if trat_b:
                    avisos.append("AVISO: o bloco %d trocou de %d para %d palavras: o tratamento por palavra "
                                  "dele não foi aplicado" % (i + 1, antes, len(novas)))
                    trat_b = None
        ini = b[0]["start"]
        fim = b[-1]["end"] + args.hold
        if i + 1 < len(bl):
            fim = min(fim, bl[i + 1][0]["start"])
        fim = max(fim, ini + 0.3)
        # tempo ajustado à mão: vale como está, sem o encosto no bloco seguinte nem o mínimo de 0,3 s. É
        # pedido explícito do operador, e ele vê o resultado no player.
        forcado = False
        if aj_b.get("t") is not None:
            ini = float(aj_b["t"]); forcado = True
        if aj_b.get("fim") is not None:
            fim = float(aj_b["fim"]); forcado = True
        elif aj_b.get("dur") is not None:
            fim = ini + float(aj_b["dur"]); forcado = True
        modo = est["modo"]; alta = est.get("caixa_alta", True)
        chaves_b = set() if args.sem_destaque else chaves
        if cores: est["chave"] = cores[i % len(cores)]
        if (cores or args.cor_chave) and est.get("atual_base"): est["atual"] = recolorir(est["atual_base"], est["chave"])
        if modo in ("palavra", "pop", "marca"):
            # uma linha por palavra falada: mostra as palavras até ela, ela com as tags de destaque
            for k, it in enumerate(b):
                a = it["start"] if k else ini
                z = b[k + 1]["start"] if k + 1 < len(b) else fim
                if forcado:
                    a = min(max(a, ini), fim); z = min(max(z, ini), fim)
                if z <= a: z = a + 0.05
                t = montar_texto(b, chaves_b, est["chave"], ate=k, tags_atual=est.get("atual"), caixa_alta=alta, trat=trat_b)
                linhas.append(f"Dialogue: 0,{ass_time(a)},{ass_time(z)},Default,,0,0,0,,{est['entrada']}{t}")
            continue
        if modo == "flash":
            for k, it in enumerate(b):
                a = it["start"] if k else ini
                z = b[k + 1]["start"] if k + 1 < len(b) else fim
                if forcado:
                    a = min(max(a, ini), fim); z = min(max(z, ini), fim)
                if z <= a: z = a + 0.05
                t = montar_texto([it], chaves_b, est["chave"], caixa_alta=alta,
                                 trat={0: trat_b[k]} if trat_b and k in trat_b else None)
                linhas.append(f"Dialogue: 0,{ass_time(a)},{ass_time(z)},Default,,0,0,0,,{est['entrada']}{t}")
            continue
        t = montar_texto(b, chaves_b, est["chave"], caixa_alta=alta, karaoke=(modo == "karaoke"), trat=trat_b)
        linhas.append(f"Dialogue: 0,{ass_time(ini)},{ass_time(fim)},Default,,0,0,0,,{est['entrada']}{t}")
    Path(args.saida).write_text(cabecalho + "\n".join(linhas) + "\n", encoding="utf-8-sig")
    for a in avisos:
        print(a, file=sys.stderr)
    concat = " ".join(it["texto"] for b in bl for it in b)
    print(f"blocos: {len(bl)} | palavras: {len(itens)} (transcritas: {len(palavras)}, copy: {len(tokens_copy)})")
    print("TEXTO:", concat)


if __name__ == "__main__":
    main()
