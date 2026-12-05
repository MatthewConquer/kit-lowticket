# -*- coding: utf-8 -*-
"""Formatos e elementos sobre o vídeo montado (antes das legendas): caixinha de pergunta, tela verde, tela dividida,
notícia, chip, CTA. Lê uma composição JSON e aplica com ffmpeg sobre o vídeo 1080x1920 já concatenado.

    python compor.py --entrada video_sem_audio.mp4 --saida video_composto.mp4 --composicao composicao.json --trabalho <pasta>

composicao.json = {"camadas": [ {...}, ... ]}, aplicadas na ordem. Tipos:
  {"tipo": "caixinha", "texto": "...", "estilo": "claro|escuro|cor", "cabecalho": "Faça uma pergunta",
   "posicao": "alto|centro", "de": 0, "ate": 4.2}
      sticker do Instagram gerado aqui (PIL), com fade de entrada e de saída; some em `ate`.
  {"tipo": "pip", "video": "pessoa_recortada.mov|take.mp4", "canto": "esq|dir", "tamanho": 0.42, "de": 0, "ate": null,
   "alfa": true, "borda": false}
      janela no canto inferior (pessoa recortada com alfa, ou take inteiro em quadro arredondado).
  {"tipo": "dividida", "outro": "video.mp4", "posicao_outro": "cima|baixo", "proporcao": 0.5,
   "foco_base": 0.5, "foco_outro": 0.5, "de": 0, "ate": null, "chip": "texto opcional"}
      duas metades: a base (o vídeo montado) numa e `outro` na outra; foco = de onde recortar (0 topo, 1 base).
  {"tipo": "chip", "texto": "...", "y": 0.5, "de": 0, "ate": null}
      pílula de texto centralizada.
  {"tipo": "moldura", "png": "moldura.png", "janela": [x, y, w, h], "de": 0, "ate": null}
      o vídeo entra na janela e o PNG (com furo transparente) vai por cima: base do formato notícia.

Movimento (caixinha, chip e pip; as outras camadas ignoram com aviso): uma lista de pontos no tempo
ABSOLUTO do video, o mesmo de `de` e `ate`, em qualquer camada acima:
  "movimento": [{"t": 0, "x": 0.2, "y": 0.5, "escala": 1.0}, {"t": 3, "x": 0.8, "escala": 1.4}]
  x e y: fracao da tela (0 a 1, pode sair da tela) onde fica o CENTRO da camada; escala: multiplicador do
  tamanho de hoje. Cada ponto traz so os campos que quiser; cada eixo interpola (linear) so entre os pontos
  que o trazem, segura o primeiro valor antes e o ultimo depois, e um eixo sem ponto fica como era. Um ponto
  so e valor fixo. Ponto fora de `de`..`ate`, campo desconhecido ou valor fora da faixa: ValueError.
"""
import argparse, io, json, math, os, re, shutil, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ferramentas import ffmpeg, rodar, nucleos_ffmpeg

ASSETS = Path(__file__).resolve().parent.parent / "assets"
FONTES = ASSETS / "fonts"
W, H = 1080, 1920


def _n(v): return ("%.3f" % float(v)).rstrip("0").rstrip(".")


def _fonte(nome, tam):
    from PIL import ImageFont
    return ImageFont.truetype(str(FONTES / nome), tam)


def _quebrar(draw, texto, fonte, largura):
    linhas, atual = [], ""
    for palavra in texto.split():
        teste = (atual + " " + palavra).strip()
        if draw.textlength(teste, font=fonte) <= largura or not atual: atual = teste
        else: linhas.append(atual); atual = palavra
    if atual: linhas.append(atual)
    return linhas


# ---------- caixinha de pergunta (sticker do Instagram) ----------
ESTILOS_CAIXINHA = {
    "claro": {"fundo": (255, 255, 255, 255), "cab_fundo": (18, 18, 18, 255), "cab_texto": (255, 255, 255, 255), "texto": (38, 38, 38, 255)},   # o sticker do Instagram: topo preto, corpo branco
    "escuro": {"fundo": (28, 28, 30, 255), "cab_fundo": (44, 44, 46, 255), "cab_texto": (255, 255, 255, 255), "texto": (255, 255, 255, 255)},
    "cor": {"fundo": (255, 255, 255, 255), "cab_fundo": (241, 96, 42, 255), "cab_texto": (255, 255, 255, 255), "texto": (241, 96, 42, 255)},
}


def sticker_caixinha(texto, saida, estilo="claro", cabecalho=u"Faça uma pergunta", largura=800):
    """PNG RGBA do sticker: cabeçalho em faixa, pergunta centralizada, cantos arredondados, sombra suave."""
    from PIL import Image, ImageDraw, ImageFilter
    e = ESTILOS_CAIXINHA.get(estilo, ESTILOS_CAIXINHA["claro"])
    f_cab = _fonte("Montserrat-SemiBold.ttf", 34); f_txt = _fonte("Montserrat-Medium.ttf" if (FONTES / "Montserrat-Medium.ttf").exists() else "Montserrat-Regular.ttf", 44)
    tmp = Image.new("RGBA", (10, 10)); d = ImageDraw.Draw(tmp)
    linhas = _quebrar(d, texto.strip(), f_txt, largura - 2 * 56)
    alt_cab = 92; alt_linha = 58; alt = alt_cab + 40 + alt_linha * len(linhas) + 40
    marg = 40   # espaço para a sombra
    img = Image.new("RGBA", (largura + 2 * marg, alt + 2 * marg), (0, 0, 0, 0))
    sombra = Image.new("RGBA", img.size, (0, 0, 0, 0)); ds = ImageDraw.Draw(sombra)
    ds.rounded_rectangle((marg, marg + 10, marg + largura, marg + alt + 10), radius=34, fill=(0, 0, 0, 90))
    sombra = sombra.filter(ImageFilter.GaussianBlur(18)); img.alpha_composite(sombra)
    corpo = Image.new("RGBA", img.size, (0, 0, 0, 0)); dc = ImageDraw.Draw(corpo)
    dc.rounded_rectangle((marg, marg, marg + largura, marg + alt), radius=34, fill=e["fundo"])
    # cabeçalho: cantos de cima arredondados (o rebaixo redondo de baixo é coberto com a cor do corpo)
    dc.rounded_rectangle((marg, marg, marg + largura, marg + alt_cab + 34), radius=34, fill=e["cab_fundo"])
    dc.rectangle((marg, marg + alt_cab, marg + largura, marg + alt_cab + 34), fill=e["fundo"])
    tw = dc.textlength(cabecalho, font=f_cab); dc.text((marg + (largura - tw) / 2, marg + (alt_cab - 34) / 2 - 4), cabecalho, font=f_cab, fill=e["cab_texto"])
    y = marg + alt_cab + 40
    for l in linhas:
        tw = dc.textlength(l, font=f_txt); dc.text((marg + (largura - tw) / 2, y), l, font=f_txt, fill=e["texto"]); y += alt_linha
    img.alpha_composite(corpo)
    img.save(saida); return saida


# ---------- chip (pílula de texto) ----------
def chip_png(texto, saida, fundo=(255, 255, 255, 235), cor=(20, 20, 20, 255)):
    from PIL import Image, ImageDraw
    f = _fonte("Montserrat-Bold.ttf", 40)
    tmp = Image.new("RGBA", (10, 10)); tw = ImageDraw.Draw(tmp).textlength(texto, font=f)
    w, h = int(tw + 72), 92
    img = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.rounded_rectangle((10, 10, 10 + w, 10 + h), radius=46, fill=fundo)
    d.text((10 + 36, 10 + (h - 48) / 2), texto, font=f, fill=cor)
    img.save(saida); return saida


# ---------- notícia (página de portal com uma janela para o vídeo ou a imagem) ----------
CORES_NOTICIA = {"vermelho": (185, 28, 28), "azul": (29, 78, 216), "preto": (17, 17, 17), "verde": (21, 128, 61)}
def moldura_noticia(campos, saida):
    """PNG 1080x1920 da página de portal com um furo transparente na janela da mídia, que começa logo depois do texto
    e vai até perto do rodapé (as legendas do vídeo caem dentro dela). campos: editoria, manchete, subtitulo, autor,
    data, cor (vermelho|azul|preto|verde). Devolve (png, janela [x, y, w, h])."""
    from PIL import Image, ImageDraw
    cor = CORES_NOTICIA.get(campos.get("cor") or "vermelho", CORES_NOTICIA["vermelho"])
    img = Image.new("RGBA", (W, H), (255, 255, 255, 255)); d = ImageDraw.Draw(img)
    # barra da editoria com menu e lupa
    d.rectangle((0, 0, W, 130), fill=cor + (255,))
    for i in range(3): d.rounded_rectangle((44, 46 + i * 16, 96, 52 + i * 16), radius=3, fill=(255, 255, 255, 255))
    d.ellipse((W - 96, 40, W - 56, 80), outline=(255, 255, 255, 255), width=6); d.line((W - 62, 74, W - 42, 94), fill=(255, 255, 255, 255), width=7)
    f_ed = _fonte("Montserrat-Bold.ttf", 40); ed = (campos.get("editoria") or u"NOTÍCIAS").upper()
    d.text(((W - d.textlength(ed, font=f_ed)) / 2, 41), ed, font=f_ed, fill=(255, 255, 255, 255))
    # manchete
    y = 190; f_m = _fonte("Montserrat-ExtraBold.ttf", 62)
    linhas = _quebrar(d, (campos.get("manchete") or u"").strip(), f_m, W - 2 * 48)[:4]
    for l in linhas: d.text((48, y), l, font=f_m, fill=(20, 20, 20, 255)); y += 74
    # subtítulo
    y += 18; f_s = _fonte("Montserrat-Regular.ttf", 38)
    for l in _quebrar(d, (campos.get("subtitulo") or u"").strip(), f_s, W - 2 * 48)[:3]: d.text((48, y), l, font=f_s, fill=(75, 85, 99, 255)); y += 50
    # autor e data
    y += 22; f_a = _fonte("Montserrat-Bold.ttf", 30); f_d = _fonte("Montserrat-Regular.ttf", 28)
    d.text((48, y), u"Por " + (campos.get("autor") or u"Redação"), font=f_a, fill=(31, 41, 55, 255)); y += 40
    d.text((48, y), campos.get("data") or u"", font=f_d, fill=(107, 114, 128, 255)); y += 44
    d.line((48, y, W - 48, y), fill=(229, 231, 235, 255), width=3)
    # janela da mídia (furo) com cantos arredondados: do fim do texto até o rodapé
    x, jy, w = 40, y + 36, W - 80; h = (H - 96) - jy
    furo = Image.new("L", (W, H), 255); ImageDraw.Draw(furo).rounded_rectangle((x, jy, x + w, jy + h), radius=28, fill=0)
    img.putalpha(furo)
    # rodapé: compartilhar
    d = ImageDraw.Draw(img); f_r = _fonte("Montserrat-SemiBold.ttf", 26); rod = u"COMPARTILHE ESTA MATÉRIA"
    d.text(((W - d.textlength(rod, font=f_r)) / 2, jy + h + 30), rod, font=f_r, fill=(107, 114, 128, 255))
    img.save(saida); return saida, [x, jy, w, h]


def noticia_imagem(campos, imagem, saida):
    """A mesma página com uma imagem fixa na janela (para anúncio estático). Devolve o PNG 1080x1920."""
    from PIL import Image
    mold_p = saida + ".moldura.png"; _, (x, y, w, h) = moldura_noticia(campos, mold_p)
    mold = Image.open(mold_p).convert("RGBA"); base = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    im = Image.open(imagem).convert("RGB"); r = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1)); cx, cy = (im.width - w) // 2, (im.height - h) // 2
    base.paste(im.crop((cx, cy, cx + w, cy + h)), (x, y)); base.alpha_composite(mold)
    base.convert("RGB").save(saida, quality=92); os.remove(mold_p); return saida


# ---------- aplicação ----------
def _enable(c):
    de = float(c.get("de") or 0); ate = c.get("ate")
    return "between(t,%s,%s)" % (_n(de), _n(float(ate))) if ate is not None else "gte(t,%s)" % _n(de)


TIPOS_PNG = ("caixinha", "chip")   # as camadas que sao so um PNG por cima do video


# ---------- movimento: a posicao e o tamanho de uma camada variam ao longo da janela dela ----------
# Formato (decidido em 18/11/2026): uma LISTA DE PONTOS no dicionario da camada, no tempo absoluto do video:
#     "movimento": [{"t": 0, "x": 0.2, "y": 0.5, "escala": 1.0}, {"t": 3, "x": 0.8, "escala": 1.4}]
# Por que lista de pontos e nao um par "de/para": mais de dois pontos e o que transforma um deslize em
# keyframe, e o editor mostra cada ponto como um marcador na linha do tempo da camada. Por que cada ponto
# pode trazer so alguns dos tres campos: um zoom parado (so `escala`) ou um deslize (so `x`) nao obriga a
# repetir a posicao nos outros eixos, e um eixo que nenhum ponto traz continua exatamente como era. Por que o
# tempo e absoluto e nao relativo ao `de`: e a mesma regua de `de`/`ate` e do `t` que o ffmpeg enxerga no
# overlay, e um ponto fora da janela aparece como erro em vez de andar junto quando a janela anda.
# x e y sao a fracao da tela onde fica o CENTRO da camada (o `y` do chip ja era assim: main_h*y-overlay_h/2),
# entao o mesmo numero serve para a caixinha, o chip e o pip, que tem tamanhos e ancoras diferentes, e a
# camada cresce em torno do centro. `escala` multiplica o tamanho de hoje (o PNG como nasce, ou a largura
# `tamanho` do pip); 1 e o que ja era.
#
# Custo, medido em 18/11/2026 sobre 6 s de video 1080x1920 (180 quadros), so o grafo com saida `-f null`,
# 1 thread, tempo de CPU (user+sys) e o minimo de 3 rodadas alternadas; a maquina tinha load de 2 a 4 de outros
# agentes, por isso CPU e nao relogio. Caixinha de 880 px:
#     parada                                                3,17 s
#     so a posicao varia (x e y por expressao)              3,11 s    de graca: e uma expressao por quadro
#     escala varia, scale lanczos eval=frame                6,98 s    +21 ms por quadro
#     o mesmo em bicubic 5,66 s (+14 ms), bilinear 4,91 s (+9,5 ms), fast_bilinear 4,32 s (+6 ms)
# No pip (mascara por alphamerge, 540x960 para ~432x768): 7,90 s parado, 7,29 s so posicao, 10,44 s com escala
# em lanczos (+14 ms por quadro), 8,33 s em bicubic. O custo e do `scale` com eval=frame (nao medi por dentro,
# so o efeito). Ficou em lanczos, o mesmo do resto do arquivo: paga so quem usa escala VARIAVEL, e a janela de
# uma camada de formato e o hook (uns 8 s = 240 quadros = ~5 s de CPU num render de uns 100 s); bicubic
# economizaria 1,3 s por janela de 6 s, pouco para trocar a nitidez do texto do sticker. Escala FIXA (um
# ponto so) usa eval=init e nao custa nada por quadro. Medir de novo se a janela passar de hook.
TIPOS_COM_MOVIMENTO = ("caixinha", "chip", "pip")
TIPOS_SEM_MOVIMENTO = ("fundo", "dividida", "moldura", "noticia")   # tela inteira ou geometria propria
CAMPOS_DO_PONTO = ("t", "x", "y", "escala")
FAIXA_POSICAO = (-2.0, 3.0)   # fracoes da tela; 540 ou 960 aqui sao quase certamente pixels, e a camada sumiria calada
FAIXA_ESCALA = (0.0, 10.0)    # exclusivo embaixo: escala 0 e largura 0, que o scale do ffmpeg rejeita


def _numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def pontos_do_movimento(c):
    """{"x": [(t, v), ...], "y": [...], "escala": [...]} so com os eixos que algum ponto traz, ou None.

    Le e VALIDA c["movimento"]; ValueError com a camada, o ponto e o motivo quando algo esta errado.
    Ponto fora de `de`..`ate` e RECUSADO em vez de encaixado: encaixar mudaria o tempo que o operador
    desenhou sem avisar (um ponto em t=9 numa janela que acaba em 8 viraria t=8 e a camada correria mais
    depressa), e deixar solto faria a camada sumir no meio do deslize. Campo desconhecido tambem e recusado,
    para `tamanho` no lugar de `escala` nao virar uma camada que nao se mexe sem ninguem saber por que.
    O tempo e comparado e guardado em milissegundos (3 casas, como o `_enable` escreve), e dois pontos do
    MESMO eixo no mesmo milissegundo sao recusados porque dariam uma divisao por zero na interpolacao."""
    mov = c.get("movimento")
    if mov is None or (isinstance(mov, (list, tuple)) and not mov): return None
    nome = c.get("tipo") or "camada"
    if not isinstance(mov, (list, tuple)):
        raise ValueError(u"camada %s: movimento precisa ser uma lista de pontos" % nome)
    de = round(float(c.get("de") or 0), 3)
    ate = c.get("ate"); ate = None if ate is None else round(float(ate), 3)
    trilhas = {}
    for k, p in enumerate(mov, 1):
        if not isinstance(p, dict):
            raise ValueError(u"camada %s: o ponto %d do movimento precisa ser um dicionario" % (nome, k))
        for ch in p:
            if ch not in CAMPOS_DO_PONTO:
                raise ValueError(u"camada %s: ponto %d com campo desconhecido %r (valem %s)" % (nome, k, ch, ", ".join(CAMPOS_DO_PONTO)))
        if "t" not in p:
            raise ValueError(u"camada %s: ponto %d sem o tempo (\"t\")" % (nome, k))
        if not _numero(p["t"]):
            raise ValueError(u"camada %s: o tempo (\"t\") do ponto %d precisa ser um numero" % (nome, k))
        t = round(float(p["t"]), 3)
        if t < de or (ate is not None and t > ate):
            raise ValueError(u"camada %s: ponto %d em t=%s fora da janela %s..%s" % (nome, k, _n(t), _n(de), "fim" if ate is None else _n(ate)))
        eixos = [e for e in ("x", "y", "escala") if e in p]
        if not eixos:
            raise ValueError(u"camada %s: ponto %d sem x, y nem escala" % (nome, k))
        for e in eixos:
            v = p[e]
            if not _numero(v):
                raise ValueError(u"camada %s: \"%s\" do ponto %d precisa ser um numero" % (nome, e, k))
            if e == "escala":
                if not (FAIXA_ESCALA[0] < v <= FAIXA_ESCALA[1]):
                    raise ValueError(u"camada %s: \"escala\"=%s do ponto %d precisa ficar entre 0 (exclusivo) e %d" % (nome, v, k, FAIXA_ESCALA[1]))
            elif not (FAIXA_POSICAO[0] <= v <= FAIXA_POSICAO[1]):
                raise ValueError(u"camada %s: \"%s\"=%s do ponto %d fora de %d..%d: x e y sao uma fracao da tela (0 a 1), nao pixels"
                                 % (nome, e, v, k, FAIXA_POSICAO[0], FAIXA_POSICAO[1]))
            if any(t0 == t for t0, _v in trilhas.get(e, [])):
                raise ValueError(u"camada %s: dois pontos de \"%s\" no mesmo instante (t=%s)" % (nome, e, _n(t)))
            trilhas.setdefault(e, []).append((t, round(float(v), 4)))
    return {e: sorted(pts) for e, pts in trilhas.items()}


def validar_movimentos(comp):
    """ValueError se o movimento de QUALQUER camada que anda (caixinha, chip, pip) estiver errado.

    Existe para falhar cedo e de graca: o `camadas_para_o_final` e o `aplicar` chamam isto antes de
    qualquer encode, e a interface pode chamar ao salvar o documento de edicao."""
    for c in (comp or {}).get("camadas") or []:
        if c.get("tipo") in TIPOS_COM_MOVIMENTO: pontos_do_movimento(c)


def _f(v):
    """Numero dentro de uma expressao do ffmpeg: ate 4 casas, sem zero sobrando e sem notacao cientifica."""
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _p(v):
    s = _f(v)
    return "(%s)" % s if s.startswith("-") else s


def expr_do_tempo(pontos):
    """Expressao do ffmpeg em `t` (segundos do video) que passa pelos pontos [(t, v)] em linha reta.

    Antes do primeiro ponto segura o primeiro valor e depois do ultimo segura o ultimo. Um ponto so, ou
    todos com o mesmo valor, e um numero sem `t`: posicao fixa.

    Forma: `if(lt(t,t0),v0, if(lt(t,t1), v0+d*(t-t0)/dt, ... vN))`, um trecho por `if`. A alternativa
    soma de `clip()` era mais curta, mas a soma dos deltas nao fecha exatamente no ultimo valor depois
    de arredondar cada delta, e aqui o ultimo instante tem de dar exatamente o ultimo ponto. Cada ponto
    cai no inicio do trecho dele (`lt` e estrito), entao em t=ti o valor e exatamente vi."""
    if len(pontos) == 1 or len({v for _t, v in pontos}) == 1: return _f(pontos[0][1])
    expr = _f(pontos[-1][1])
    for (t0, v0), (t1, v1) in reversed(list(zip(pontos, pontos[1:]))):
        delta = round(v1 - v0, 4)
        if delta == 0: trecho = _f(v0)
        else: trecho = "%s+%s*%s/%s" % (_f(v0), _p(delta), "t" if t0 == 0 else "(t-%s)" % _n(t0), _n(round(t1 - t0, 3)))
        expr = "if(lt(t,%s),%s,%s)" % (_n(t1), trecho, expr)
    if pontos[0][0] == 0: return expr   # `t` nunca e negativo, entao nao ha o que segurar antes de 0
    return "if(lt(t,%s),%s,%s)" % (_n(pontos[0][0]), _f(pontos[0][1]), expr)


def _entre_aspas(e):
    """Expressao com virgula entra entre aspas simples, senao o grafo a leria como outro filtro."""
    return "'%s'" % e if "," in e else e


def expr_eixo(dim, tam, pontos):
    """Posicao em pixels, no overlay, de uma camada cujo CENTRO fica em `fracao` de `dim` (main_w ou main_h).
    `tam` e o overlay_w ou overlay_h: avaliado a cada quadro, entao o centro nao foge quando a camada cresce."""
    e = expr_do_tempo(pontos)
    return _entre_aspas("%s*%s-%s/2" % (dim, e if re.match(r"^\d+(\.\d+)?$", e) else "(%s)" % e, tam))


def _variavel(pontos): return len({v for _t, v in pontos}) > 1


def filtro_escala_png(pontos):
    """`scale=` que multiplica o tamanho do PNG pela escala, ou None quando ela e 1 o tempo todo.

    Vem DEPOIS dos fades na cadeia: eles continuam vendo o PNG de sempre, com o tamanho de sempre, e a
    unica mudanca de tamanho do grafo e no ultimo filtro antes do overlay. Os dois lados saem da mesma
    expressao para a proporcao nao tremer um pixel de quadro a quadro, e `max(2,...)` impede largura 0,
    que o ffmpeg trata como erro e nao como imagem pequena."""
    if not pontos: return None
    e = expr_do_tempo(pontos)
    if e == "1": return None
    f = "(%s)" % e if _variavel(pontos) else e
    return "scale=w='max(2,round(iw*%s))':h='max(2,round(ih*%s))'%s:flags=lanczos" % (f, f, ":eval=frame" if _variavel(pontos) else "")


def _arredonda(x): return int(math.floor(x + 0.5))


def camadas_para_o_final(comp):
    """(camadas que ficam em passada propria, [(indice, camada)] que vao para o passe final).

    Migra so o RABO de camadas de PNG. A ordem da lista e a ordem de quem fica na frente: puxar
    um PNG para o fim por cima de um fundo que vem depois dele mudaria o resultado na tela. Na
    pratica o rabo e o caso de sempre, porque o `montar` do construcao/formatos.py poe caixinha e
    chip no fim da lista, depois de fundo, pip, dividida e noticia.

    Medido em 18/11/2026 na copia do martelinho-04 (caixinha + chip, 43 s, 4 vCPU, libx264),
    mesma entrada dos dois lados, alternando os dois caminhos duas vezes porque a maquina estava
    com outros agentes trabalhando e o load oscilava entre 5 e 12:

        composicao em passada propria + passe final    164,6s (61,3 + 103,2)   119,0s (39,2 + 79,8)
        cadeia dentro do passe final                    125,3s                   93,0s
        diferenca                                       -39,3s (-24%)           -26,0s (-22%)

    O que desaparece e um encode completo do video: o pixel era codificado tres vezes para sair
    um criativo (clipe do trecho, composicao, passe final) e agora e duas. As duas saidas tem a
    mesma duracao de 41,10 s, os mesmos 1233 quadros, 1080x1920, 30 fps, yuv420p e aac 44,1 kHz
    estereo; SSIM 0,9905 e PSNR 43,7 dB entre elas.

    Tipo desconhecido quebra o rabo e volta para o aplicar(), que continua avisando e ignorando.

    Tambem valida o `movimento` de todas as camadas, porque e a primeira coisa que o render chama sobre
    elas: um ponto fora da janela cai aqui, de graca, e nao depois do encode das camadas que ficam em
    passada propria."""
    validar_movimentos(comp)
    camadas = list(comp.get("camadas") or [])
    corte = len(camadas)
    while corte > 0 and camadas[corte - 1].get("tipo") in TIPOS_PNG: corte -= 1
    return camadas[:corte], [(i + 1, c) for i, c in enumerate(camadas) if i >= corte]


def itens_png(pares, trabalho):
    """Gera os PNGs de [(indice, camada)] e devolve os itens que o filtro_png consome.

    O indice e o da camada na composicao inteira, para o nome do PNG nao bater com o de uma
    camada que ficou na passada propria."""
    os.makedirs(trabalho, exist_ok=True)
    return [_png_da_camada(c, trabalho, i) for i, c in pares]


def filtro_png(itens, entrada="[0:v]", indice=1, saida=None):
    """(entradas do ffmpeg, cadeias do filter_complex, rotulo da saida) para N PNGs sobre o video.

    O overlay de cada item entra sobre o resultado do anterior, entao a ordem da lista e a ordem
    do que fica na frente. Cada PNG vira um stream com alfa, em loop, e o `enable` liga e desliga
    a camada na janela dela.

    `indice` e o numero da primeira entrada livre: 1 numa passada propria do compor, 2 no passe
    final do renderizar.py, que ja tem o video montado em [0] e a narracao em [1]. Errar esse
    numero nao da erro nenhum no ffmpeg: pega o stream errado e sai a camada trocada.

    `shortest=1` em cada overlay porque o PNG entra com `-loop 1` e NUNCA termina: o framesync
    do overlay espera a ultima entrada por padrao, entao o grafo segue clonando o quadro final
    para sempre. Numa passada propria o `-t duracao` do compor escondia isso. Dentro do passe
    final nao ha `-t` (o tpad precisa esticar 2 s), e o render de 18/11/2026 ficou 10 min moendo
    um criativo de 43 s, com o arquivo crescendo 256 KB a cada 90 s, sem erro nenhum do ffmpeg.
    Com `shortest=1` o overlay acaba junto com o video: 16,3s contra os 10 min, na fatia de 6 s
    usada para achar o defeito.

    `-framerate 30` em cada PNG porque `-loop 1` sozinho entrega 25 quadros por segundo, o padrao
    do ffmpeg, e o video tem 30: o framesync do overlay passa a reamostrar o tempo do sticker a
    cada quadro. Medido em 18/11/2026 no passe final do criativo inteiro (43 s, concat de 277 MB):
    167,6s a 25 quadros contra 152,0s a 30, com a mesma saida de 41,10 s. De graça o fade de
    entrada tambem passa a cair exatamente nos quadros do video, em vez de ser arredondado para o
    quadro de 25 mais proximo.

    Movimento: `x` e `y` do item sao a posicao de hoje; quando a camada traz `movimento` com pontos de
    posicao, a expressao deles os substitui (eixo por eixo), e os pontos de `escala` acrescentam um
    `scale` ao fim da cadeia do PNG. Camada sem movimento passa por aqui sem mudar uma letra: e o que
    os golden de tests/test_camada_movimento.py travam. A montagem e esta, para a passada propria do
    compor e para o passe final do renderizar, justamente para o movimento valer nos dois."""
    ents, cadeias, overlays, anterior = [], [], [], entrada
    for k, (png, x, y, c, fade_in, fade_out) in enumerate(itens):
        n = indice + k
        ents += ["-framerate", "30", "-loop", "1", "-i", png]
        de = float(c.get("de") or 0); ate = c.get("ate")
        partes = ["format=rgba", "fade=in:st=%s:d=%s:alpha=1" % (_n(de), _n(fade_in))]
        if ate is not None: partes.append("fade=out:st=%s:d=%s:alpha=1" % (_n(float(ate) - fade_out), _n(fade_out)))
        mov = pontos_do_movimento(c) or {}
        escala = filtro_escala_png(mov.get("escala"))
        if escala: partes.append(escala)
        if mov.get("x"): x = expr_eixo("main_w", "overlay_w", mov["x"])
        if mov.get("y"): y = expr_eixo("main_h", "overlay_h", mov["y"])
        cadeias.append("[%d:v]%s[ov%d]" % (n, ",".join(partes), n))
        rotulo = (saida or "") if k == len(itens) - 1 else "[t%d]" % n
        overlays.append("%s[ov%d]overlay=%s:%s:enable='%s':format=auto:shortest=1%s" % (anterior, n, x, y, _enable(c), rotulo))
        anterior = rotulo
    return ents, ";".join(cadeias + overlays), anterior


def aplicar(entrada, saida, comp, trabalho):
    """Aplica as camadas na ordem em que vêm.

    As que são só um PNG por cima do vídeo (caixinha, chip) entram JUNTAS, numa passada de ffmpeg; as
    outras (fundo, pip, dividida, moldura, notícia) continuam uma por passada, porque cada uma tem
    filtro próprio e outro vídeo de entrada.

    Era uma passada por camada, e cada passada decodifica e reencoda o vídeo inteiro. Medido em
    08/11/2026 num criativo de 41 s com caixinha e chip, sobre a entrada de verdade (o concat dos
    trechos, 277 MB): 54,2s em duas passadas contra 30,9s numa. Só PNGs CONSECUTIVOS se juntam: pular
    por cima de um fundo mudaria o que fica na frente de quê.

    Desde 18/11/2026 o renderizar.py nem chama o aplicar() para o RABO de camadas de PNG: ele leva
    essa cadeia para dentro do filter_complex do passe final (`camadas_para_o_final`), e ela deixa de
    virar arquivo. Sobra para o aplicar() o que precisa de filtro próprio com outro vídeo de entrada
    e o grupo de PNGs que vem ANTES de uma dessas camadas. Rodar o compor.py na mão continua
    aplicando tudo, uma passada por grupo, como sempre."""
    validar_movimentos(comp)   # antes de qualquer passada: um ponto errado nao pode custar o encode das camadas de antes
    ff = ffmpeg(); os.makedirs(trabalho, exist_ok=True)
    atual, n, pendentes = entrada, 0, []

    def descarregar():
        """Fecha o grupo de PNGs acumulado, se houver, numa passada so."""
        nonlocal atual, n
        if not pendentes: return
        n += 1
        prox = os.path.join(trabalho, "camada_%02d.mp4" % n)
        _overlays_png(ff, atual, prox, pendentes)
        del pendentes[:]
        atual = prox

    for i, c in enumerate(comp.get("camadas") or [], 1):
        t = c.get("tipo")
        item = _png_da_camada(c, trabalho, i)
        if item:
            pendentes.append(item); continue
        descarregar()
        n += 1
        prox = os.path.join(trabalho, "camada_%02d.mp4" % n)
        if c.get("movimento") and t in TIPOS_SEM_MOVIMENTO:
            print("camada %s nao aceita movimento, ignorado: ela ocupa a tela inteira ou tem geometria propria" % t)
        if t == "fundo": _fundo(ff, atual, prox, c)
        elif t == "pip": _pip(ff, atual, prox, c)
        elif t == "dividida": _dividida(ff, atual, prox, c, trabalho, i)
        elif t == "moldura": _moldura(ff, atual, prox, c)
        elif t == "noticia":
            png = os.path.join(trabalho, "noticia_%02d.png" % i); _, janela = moldura_noticia(c, png)
            _moldura(ff, atual, prox, {"png": png, "janela": janela, "de": c.get("de", 0), "ate": c.get("ate")})
        else:
            print("camada desconhecida, ignorada:", t); n -= 1; continue
        atual = prox
    descarregar()
    shutil.copy(atual, saida)
    return saida


# Cada camada e uma passada de ffmpeg, e o arquivo que sai daqui e INTERMEDIARIO: o passe final do
# renderizar.py reencoda tudo de novo, entao a qualidade deste encode nao chega no entregavel, so o
# conteudo. Era `fast crf 17`, o mesmo desperdicio que saiu dos trechos em 08/11/2026. Medido no
# criativo da caixinha (41 s, duas camadas, entrada de 277 MB): 207,4s em `fast crf 17` contra 54,2s
# em `ultrafast crf 12`, 3,83x. O crf mais baixo devolve ao passe final uma entrada MENOS degradada
# que a de antes, e o arquivo maior nao sai da pasta de trabalho.
# O -threads vem do mesmo lugar do renderizar.py: cada passada daqui e um encode do video
# inteiro e passa pelo mesmo semaforo. Lido no import, que e uma vez por processo de render.
ENC = ["-threads", nucleos_ffmpeg(),
       "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart"]


def duracao(path):
    """Duração em segundos (ffprobe ao lado do ffmpeg)."""
    import subprocess
    probe = os.path.join(os.path.dirname(ffmpeg()), "ffprobe" + (".exe" if ffmpeg().lower().endswith(".exe") else ""))
    if not os.path.exists(probe): probe = "ffprobe"
    out = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip()
    try: return float(out)
    except ValueError: return 0.0


def _t(entrada): return ["-t", _n(duracao(entrada))]


def _png_da_camada(c, trabalho, i):
    """(png, x, y, camada, fade_in, fade_out) quando a camada é só um PNG por cima do vídeo.

    None quando ela exige filtro próprio (fundo, pip, dividida, moldura, notícia): essas continuam
    uma por passada de ffmpeg.

    Valida o `movimento` ANTES de gerar o PNG (ValueError); a posicao que ele define entra no
    `filtro_png`, que e quem monta a expressao, para valer igual nos dois caminhos."""
    t = c.get("tipo")
    if t in TIPOS_PNG: pontos_do_movimento(c)
    if t == "caixinha":
        png = os.path.join(trabalho, "caixinha_%02d.png" % i)
        sticker_caixinha(c.get("texto") or "", png, c.get("estilo") or "claro", c.get("cabecalho") or u"Faça uma pergunta")
        y = "260" if (c.get("posicao") or "alto") == "alto" else "(main_h-overlay_h)/2"
        return png, "(main_w-overlay_w)/2", y, c, 0.2, 0.25
    if t == "chip":
        png = os.path.join(trabalho, "chip_%02d.png" % i); chip_png(c.get("texto") or "", png)
        return png, "(main_w-overlay_w)/2", "main_h*%s-overlay_h/2" % _n(c.get("y", 0.5)), c, 0.15, 0.15
    return None


def _overlays_png(ff, entrada, saida, itens):
    """Vários PNGs sobre o vídeo numa passada só, cada um com a sua janela e o seu fade.

    Sobra para o grupo de PNGs que NÃO está no rabo da lista de camadas (o que vem antes de um
    fundo, de uma tela dividida). O rabo vai para o filter_complex do passe final e não passa
    mais por aqui; a montagem do filtro é a mesma dos dois lados, o `filtro_png`."""
    ents, fc, _rotulo = filtro_png(itens, "[0:v]", 1, None)
    rodar([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", entrada] + ents +
          ["-filter_complex", fc] + _t(entrada) + ENC + [saida],
          "falha ao sobrepor %d camada(s) de imagem" % len(itens))


def _fundo(ff, entrada, saida, c):
    """Outro vídeo ocupa a tela inteira entre de..ate (fundo da tela verde); fora disso fica a base."""
    fc = "[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1[f];[0:v][f]overlay=0:0:enable='%s':eof_action=pass[out]" % _enable(c)
    rodar([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", entrada, "-stream_loop", "-1", "-itsoffset", _n(c.get("de") or 0), "-i", c["video"], "-filter_complex", fc, "-map", "[out]"] + _t(entrada) + ENC + [saida], "falha no fundo")


def filtro_pip(c):
    """(video, entradas extras, filter_complex) da janela de canto.

    Separado do `_pip` para a montagem do filtro poder ser testada sem rodar o ffmpeg. Sem `movimento`
    o filter_complex e o de sempre, caractere por caractere (golden em tests/test_camada_movimento.py).
    Com movimento: x e y substituem a ancora de canto, eixo por eixo, e a escala multiplica a largura.
    Pessoa recortada (mascara) e video com alfa proprio escalam numa passada so, direto para a largura
    final. O quadro arredondado escala DEPOIS do geq: o geq desenha os cantos de 40 px no tamanho que ve,
    entao escalar depois leva o raio junto com o quadro e o geq nunca ve o tamanho mudar entre quadros
    (ele guarda buffers do tamanho da configuracao)."""
    alfa = c.get("alfa", True); tam = float(c.get("tamanho") or 0.42); canto = c.get("canto") or "esq"
    largura = int(W * tam); margem = int(c.get("margem", 0))
    x = str(margem) if canto == "esq" else "main_w-overlay_w-%d" % margem
    y = "main_h-overlay_h-%d" % int(c.get("margem_baixo", 0))
    mov = pontos_do_movimento(c) or {}
    if mov.get("x"): x = expr_eixo("main_w", "overlay_w", mov["x"])
    if mov.get("y"): y = expr_eixo("main_h", "overlay_h", mov["y"])
    esc = mov.get("escala"); esc_expr = expr_do_tempo(esc) if esc else "1"

    def largura_final():
        """`scale=` da largura do pip direto da largura de hoje (mascara e alfa proprio)."""
        if esc_expr == "1": return "scale=%d:-2:flags=lanczos" % largura
        if not _variavel(esc): return "scale=%d:-2:flags=lanczos" % max(2, _arredonda(largura * float(esc_expr)))
        return "scale=w='max(2,round(%d*(%s)))':h=-2:eval=frame:flags=lanczos" % (largura, esc_expr)

    def depois_do_geq():
        """`scale=` relativo ao quadro ja arredondado; None quando a escala e 1."""
        if esc_expr == "1": return None
        f = "(%s)" % esc_expr if _variavel(esc) else esc_expr
        return "scale=w='max(2,round(iw*%s))':h=-2%s:flags=lanczos" % (f, ":eval=frame" if _variavel(esc) else "")

    entradas = []
    if isinstance(alfa, dict):
        vid = alfa["rgb"]; entradas = ["-itsoffset", _n(c.get("de") or 0), "-i", alfa["mask"]]
        prep = "[1:v][2:v]alphamerge,format=rgba,%s[ov]" % largura_final()
    elif alfa:
        vid = c["video"]; prep = "[1:v]format=rgba,%s[ov]" % largura_final()
    else:
        vid = c["video"]
        # take inteiro num quadro de cantos arredondados (máscara feita no ffmpeg com geq no alfa)
        r = 40
        prep = ("[1:v]scale=%d:-2:flags=lanczos,format=rgba,geq=lum='p(X,Y)':cb='p(X,Y)':cr='p(X,Y)':"
                "a='if(lt(X,%d)*lt(Y,%d)*gt(hypot(%d-X,%d-Y),%d)+gt(X,W-%d)*lt(Y,%d)*gt(hypot(X-(W-%d),%d-Y),%d)+lt(X,%d)*gt(Y,H-%d)*gt(hypot(%d-X,Y-(H-%d)),%d)+gt(X,W-%d)*gt(Y,H-%d)*gt(hypot(X-(W-%d),Y-(H-%d)),%d),0,255)'"
                % (largura, r, r, r, r, r, r, r, r, r, r, r, r, r, r, r, r, r, r, r, r))
        if depois_do_geq(): prep += "," + depois_do_geq()
        prep += "[ov]"
    fc = "%s;[0:v][ov]overlay=%s:%s:enable='%s':format=auto:eof_action=pass" % (prep, x, y, _enable(c))
    return vid, entradas, fc


def _pip(ff, entrada, saida, c):
    """Janela no canto inferior: pessoa recortada (alfa = {"rgb", "mask"}: dois vídeos juntados com alphamerge),
    vídeo com canal alfa próprio (alfa = true) ou take normal em quadro arredondado (alfa = false)."""
    vid, entradas, fc = filtro_pip(c)
    rodar([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", entrada, "-itsoffset", _n(c.get("de") or 0), "-i", vid] + entradas + ["-filter_complex", fc] + _t(entrada) + ENC + [saida], "falha na janela de canto")


def _dividida(ff, entrada, saida, c, trabalho, i):
    """Duas metades: base recortada numa, `outro` na outra; fora do intervalo fica a base inteira."""
    outro = c["outro"]; prop = float(c.get("proporcao") or 0.5); em_cima = (c.get("posicao_outro") or "cima") == "cima"
    h_outro = int(H * prop) // 2 * 2; h_base = H - h_outro
    def recorte(nome, alt, foco):
        # escala para caber em 1080 de largura, depois recorta a faixa de altura `alt` com o foco (0 topo, 1 base)
        return "[%s]scale=%d:-2:flags=lanczos,crop=%d:%d:0:(ih-%d)*%s[%s_c]" % (nome, W, W, alt, alt, _n(foco), nome)
    fc = [recorte("0:v", h_base, float(c.get("foco_base", 0.5))), recorte("1:v", h_outro, float(c.get("foco_outro", 0.5)))]
    ordem = "[1:v_c][0:v_c]" if em_cima else "[0:v_c][1:v_c]"
    fc.append("%svstack=2,drawbox=y=%d:h=6:w=iw:color=white@0.9:t=fill[div]" % (ordem, (h_outro if em_cima else h_base) - 3))
    fc.append("[0:v][div]overlay=0:0:enable='%s':eof_action=pass[out]" % _enable(c))
    rodar([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", entrada, "-stream_loop", "-1", "-i", outro, "-filter_complex", ";".join(fc), "-map", "[out]"] + _t(entrada) + ENC + [saida], "falha na tela dividida")
    if c.get("chip"):
        tmp = saida + ".chip.mp4"; y = (h_outro if em_cima else h_base) / H
        _chip(ff, saida, tmp, {"texto": c["chip"], "y": y, "de": c.get("de", 0), "ate": c.get("ate")}, trabalho, i); shutil.move(tmp, saida)


def _moldura(ff, entrada, saida, c):
    """O vídeo vai para dentro da janela [x,y,w,h] e a moldura PNG (com furo transparente) por cima."""
    x, y, w, h = [int(v) for v in c["janela"]]
    fc = ("[0:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d[v];color=c=black:s=%dx%d:r=30[bg];"
          "[bg][v]overlay=%d:%d:shortest=1[base];[base][1:v]overlay=0:0:enable='%s':format=auto[out]" % (w, h, w, h, W, H, x, y, _enable(c)))
    rodar([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", entrada, "-loop", "1", "-i", c["png"], "-filter_complex", fc, "-map", "[out]"] + _t(entrada) + ENC + [saida], "falha na moldura")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entrada", required=True); ap.add_argument("--saida", required=True); ap.add_argument("--composicao", required=True); ap.add_argument("--trabalho")
    a = ap.parse_args()
    comp = json.load(io.open(a.composicao, encoding="utf-8"))
    print(aplicar(a.entrada, a.saida, comp, a.trabalho or tempfile.mkdtemp(prefix="compor_")))


if __name__ == "__main__":
    main()
