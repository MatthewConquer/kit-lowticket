# -*- coding: utf-8 -*-
u"""O banco de criativos: a copy e a edição dos anúncios que já provaram que ficam no ar.

    python3 manutencao/banco_criativos.py --ingerir <biblioteca.json> --tipo storytelling [--dominio pomarexemplo] [--dias 15]
    python3 manutencao/banco_criativos.py --indice

Por que existe: o criativos_concorrente.py baixa, transcreve e APAGA o vídeo, de propósito, porque
até aqui só a fala era modelada. Com isso a nossa seção de criativos nunca viu imagem nenhuma e
nunca aprendeu edição: ela sabe escrever copy e não sabe quando trocar de take. Para o banco de
storytelling o vídeo fica, e dele saem os cortes e um frame por take.

Cada tipo tem o seu banco, nomeado pelo operador (05/10/2026):

    $OFERTAS_DIR/Storytelling - Banco de Estruturas/
    $OFERTAS_DIR/Produto - Banco de Estruturas/

e dentro de cada um:

    estruturas/<slug>.md           as estruturas invisíveis, de onde o agente escolhe ao escrever
    fontes/<slug>/                 a evidência de onde cada estrutura saiu
        meta.json                  id da biblioteca, página, destino, dias no ar, duração
        legenda.txt                o texto do anúncio, como está no post
        fala.txt                   a transcrição do vídeo, com o tempo de cada fala
        video.mp4                  o vídeo, guardado (é o que permite reler a edição depois)
        takes.md                   um bloco por take: tempo, duração e a fala que cai nele
        frames/take-NN.jpg         um frame no meio de cada take, para leitura com visão

O que este script NÃO faz: descrever o que aparece no frame e nomear o tipo de take. Isso é leitura
com visão, feita depois, e entra no takes.md por cima do esqueleto que ele deixa pronto.
"""
import io, json, os, re, subprocess, sys, unicodedata

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config
from construcao import criativos_concorrente as CC

TIPOS = ("storytelling", "produto")
CORTE = 0.30            # sensibilidade do detector de cena do ffmpeg
MIN_TAKE = 0.6          # take mais curto que isto é ruído de transição, não corte


NOME_BANCO = {"storytelling": u"Storytelling - Banco de Estruturas",
              "produto": u"Produto - Banco de Estruturas"}


def banco(tipo):
    return os.path.join(config.OFERTAS_DIR, NOME_BANCO[tipo])


def _slug(s, limite=48):
    s = unicodedata.normalize("NFKD", s or u"").encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s[:limite] or u"sem-nome"


def _gravar(caminho, texto):
    d = os.path.dirname(caminho)
    if not os.path.isdir(d): os.makedirs(d)
    tmp = caminho + ".tmp"
    with io.open(tmp, "w", encoding="utf-8", newline="") as f: f.write(texto)
    os.replace(tmp, caminho)


def anuncios(caminho_json, dominio=None, dias=15):
    u"""Os anúncios de vídeo do relatório da biblioteca que servem para o banco.

    Filtra por três coisas, nessa ordem: ser vídeo (imagem não ensina edição), estar no ar há pelo
    menos `dias` (o que não provou nada não entra no banco) e, quando pedido, ter o destino no
    domínio certo (a busca por palavra é frouxa e traz anúncio de terceiro junto)."""
    with io.open(caminho_json, encoding="utf-8") as f:
        d = json.load(f)
    data = d.get("data") or (d.get("report") or {}).get("data") or {}
    vistos, out = set(), []
    for kw in data:
        for a in data[kw] or []:
            m = a.get("media") or {}
            if (m.get("type") or u"") != "video" or not m.get("url"): continue
            if int(a.get("days") or 0) < dias: continue
            if dominio and dominio.lower() not in ((a.get("dest") or u"") + (a.get("destText") or u"")).lower(): continue
            chave = CC.caminho_video(m["url"])         # o mesmo criativo roda em vários anúncios
            if chave in vistos: continue
            vistos.add(chave); out.append(a)
    return out


def cortes(mp4, duracao):
    u"""Os instantes em que a imagem muda, pelo detector de cena do ffmpeg.

    Devolve a lista de takes [(ini, fim)]. Corte com menos de MIN_TAKE segundos é descartado: é
    transição, flash ou zoom brusco, não take novo."""
    cmd = ["ffmpeg", "-hide_banner", "-i", mp4, "-filter:v", "select='gt(scene,%.2f)',showinfo" % CORTE,
           "-f", "null", "-"]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    tempos = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", p.stderr)]
    marcos = [0.0] + [t for t in tempos if t > MIN_TAKE] + [float(duracao or 0)]
    takes = []
    for i in range(len(marcos) - 1):
        ini, fim = marcos[i], marcos[i + 1]
        if fim - ini >= MIN_TAKE: takes.append((round(ini, 1), round(fim, 1)))
    return takes or [(0.0, round(float(duracao or 0), 1))]


def frame(mp4, instante, destino):
    u"""Um quadro do vídeo no instante pedido. A pasta é criada aqui: o ffmpeg não cria a dele e
    falha calado, e foi assim que a primeira ingestão saiu sem frame nenhum."""
    d = os.path.dirname(destino)
    if not os.path.isdir(d): os.makedirs(d)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "%.2f" % instante, "-i", mp4,
           "-frames:v", "1", "-q:v", "3", "-y", destino]
    subprocess.run(cmd, capture_output=True, timeout=120)
    return os.path.exists(destino)


def falas_no_intervalo(falas, ini, fim):
    return [f for f in falas if f["fim"] > ini and f["ini"] < fim]


def escrever_takes(pasta, a, falas, takes, duracao):
    ls = [u"# Mapa de takes", u"",
          u"%s · %s dias no ar · %.1fs · %d takes" % (a.get("page") or u"?", a.get("days"), duracao, len(takes)),
          u"",
          u"A descrição de cada take e o tipo dele entram depois, por leitura do frame com visão.",
          u"Tipos usados na casa: mao-no-produto, tela, pessoa-falando, cena-externa, b-roll, texto-na-tela.",
          u""]
    for i, (ini, fim) in enumerate(takes, 1):
        fs = falas_no_intervalo(falas, ini, fim)
        ls += [u"## Take %02d  [%05.1f - %05.1f]  %.1fs" % (i, ini, fim, fim - ini),
               u"- frame: frames/take-%02d.jpg" % i,
               u"- tipo: (a preencher)",
               u"- o que aparece: (a preencher)",
               u"- fala no take: %s" % (u" ".join(f["texto"] for f in fs) or u"(sem fala)"),
               u""]
    _gravar(os.path.join(pasta, "takes.md"), u"\n".join(ls))


def _modelo_unico():
    u"""O modelo do whisper carregado uma vez só.

    O criativos_concorrente.transcrever carrega o modelo a cada chamada, o que é certo para os cinco
    criativos de uma oferta e é desperdício em cento e quarenta e seis: aqui ele fica em memória
    entre um vídeo e outro."""
    guardado = {}
    def carregar():
        if "m" not in guardado: guardado["m"] = CC._modelo()
        return guardado["m"]
    return carregar


def ingerir(caminho_json, tipo, dominio=None, dias=15, limite=None, carregar=None):
    if tipo not in TIPOS: raise SystemExit(u"tipo tem que ser um de: %s" % u", ".join(TIPOS))
    carregar = carregar or _modelo_unico()
    alvo = os.path.join(banco(tipo), "fontes")
    # ordena ANTES de cortar: com --limite, o que interessa são os que mais tempo estão no ar, e
    # cortar a lista crua trazia os primeiros da página, que são os mais novos
    lista = sorted(anuncios(caminho_json, dominio, dias), key=lambda x: -int(x.get("days") or 0))
    if limite: lista = lista[:int(limite)]
    print(u"%d criativo(s) de vídeo para ingerir" % len(lista))
    feitos = []
    for n, a in enumerate(lista, 1):
        slug = u"%02d-%s-%s" % (n, _slug(a.get("page") or u""), (a.get("id") or u"")[-6:])
        pasta = os.path.join(alvo, slug)
        meta_p = os.path.join(pasta, "meta.json")
        if os.path.exists(meta_p):
            print(u"  = %s (já estava)" % slug); feitos.append(slug); continue
        if not os.path.isdir(pasta): os.makedirs(pasta)
        mp4 = os.path.join(pasta, "video.mp4")
        try:
            if not os.path.exists(mp4):
                tam = CC.baixar(a["media"]["url"], mp4)
            else:
                tam = os.path.getsize(mp4)
        except Exception as ex:
            print(u"  ! %s: não baixou (%s)" % (slug, type(ex).__name__)); continue
        falas, duracao = CC.transcrever(mp4, carregar)
        _gravar(os.path.join(pasta, "legenda.txt"), (a.get("text") or u"") + u"\n")
        _gravar(os.path.join(pasta, "fala.txt"),
                u"\n".join(u"[%05.1f - %05.1f] %s" % (f["ini"], f["fim"], f["texto"]) for f in falas) + u"\n")
        ts = cortes(mp4, duracao)
        for i, (ini, fim) in enumerate(ts, 1):
            frame(mp4, ini + (fim - ini) / 2.0, os.path.join(pasta, "frames", "take-%02d.jpg" % i))
        escrever_takes(pasta, a, falas, ts, duracao)
        meta = {"slug": slug, "tipo": tipo, "id": a.get("id"), "pagina": a.get("page"),
                "inicio": a.get("startDateText"), "dias": a.get("days"), "destino": a.get("dest"),
                "biblioteca": a.get("library"), "video": a.get("media", {}).get("url"),
                "duracao": duracao, "takes": len(ts), "bytes": tam, "falas": falas}
        _gravar(meta_p, json.dumps(meta, ensure_ascii=False, indent=1))
        print(u"  + %s · %.1fs · %d takes · %.1f MB" % (slug, duracao, len(ts), tam / 1e6))
        feitos.append(slug)
    indice(tipo)
    return feitos


def indice(tipo):
    ls = [u"# %s" % NOME_BANCO[tipo], u"",
          u"`estruturas/` é de onde o agente escolhe ao escrever um criativo; `fontes/` é a evidência",
          u"de onde cada estrutura saiu.", u"",
          u"Os dias no ar são os do dia da coleta: quanto tempo um criativo precisa ter rodado para",
          u"valer como modelo é decisão de uso, não de armazenamento (regra do operador, 05/10/2026,",
          u"depois de ver que o corte de 15 dias deixava o banco com dois criativos).", u""]
    d = os.path.join(banco(tipo), "fontes")
    nomes = sorted(os.listdir(d)) if os.path.isdir(d) else []
    ls += [u"## fontes (%d)" % len(nomes), u""]
    for n in nomes:
        p = os.path.join(d, n, "meta.json")
        if not os.path.exists(p): continue
        m = json.load(io.open(p, encoding="utf-8"))
        ls.append(u"- `%s` · %s · %s dias na coleta · %.1fs · %d takes"
                  % (n, m.get("pagina"), m.get("dias"), m.get("duracao") or 0, m.get("takes") or 0))
    ls.append(u"")
    e = os.path.join(banco(tipo), "estruturas")
    nomes = sorted(x for x in (os.listdir(e) if os.path.isdir(e) else []) if x.endswith(".md"))
    ls += [u"## estruturas (%d)" % len(nomes), u""] + [u"- `%s`" % x for x in nomes] + [u""]
    _gravar(os.path.join(banco(tipo), "INDICE.md"), u"\n".join(ls))
    print(u"índice: %s" % os.path.join(banco(tipo), "INDICE.md"))


if __name__ == "__main__":
    args = sys.argv[1:]
    def opt(nome, padrao=None):
        return args[args.index(nome) + 1] if nome in args and len(args) > args.index(nome) + 1 else padrao
    if "--ingerir" in args:
        ingerir(opt("--ingerir"), opt("--tipo", "storytelling"), opt("--dominio"),
                int(opt("--dias", "15")), opt("--limite"))
    elif "--indice" in args:
        indice(opt("--tipo", "storytelling"))
    else:
        print(__doc__)
