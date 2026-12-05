# -*- coding: utf-8 -*-
"""Monta um entregavel de paginas-imagem como LIVRO DIGITAL no padrao ABNT/CBL,
pronto para registro de ISBN.

Abordagem A do checklist editorial: as paginas do entregavel ficam como estao;
o montador acrescenta o que falta e resolve o que o ISBN exige:

  capa · folha de rosto · copyright + ficha CIP · sumario funcional · conteudo
  com cabecalho e numeracao ABNT · colofao · contracapa · metadados do PDF ·
  camada de texto invisivel (o PDF vira pesquisavel mesmo sendo feito de imagens)

Uso:
    python montar_livro.py manifesto.json

O manifesto e o unico input. Formato em references/padrao-livro.md.
"""
import io, json, os, sys, unicodedata
from PIL import Image
from reportlab import rl_config
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

rl_config.useA85 = 0          # sem ASCII85: 25% menor
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# ------------------------------------------------------------------ fontes
FONTES = {"Georgia": ("georgia.ttf", "georgiab.ttf", "georgiai.ttf"),
          "Garamond": ("GARA.TTF", "GARABD.TTF", "GARAIT.TTF"),
          "Times": ("times.ttf", "timesbd.ttf", "timesi.ttf")}
WINFONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")


def registrar_fonte(nome):
    reg, neg, ita = FONTES.get(nome, FONTES["Georgia"])
    try:
        pdfmetrics.registerFont(TTFont("Livro", os.path.join(WINFONTS, reg)))
        pdfmetrics.registerFont(TTFont("Livro-B", os.path.join(WINFONTS, neg)))
        pdfmetrics.registerFont(TTFont("Livro-I", os.path.join(WINFONTS, ita)))
        return "Livro", "Livro-B", "Livro-I", nome
    except Exception:
        return "Times-Roman", "Times-Bold", "Times-Italic", "Times"


# ------------------------------------------------------------------ util
def tam_pagina(p):
    if isinstance(p, list):
        return (p[0] * cm, p[1] * cm)
    return {"A4": A4, "A4L": landscape(A4), "A5": (14.8 * cm, 21 * cm),
            "3:2L": (30.48 * cm, 20.32 * cm)}.get(p, A4)


def jpeg(caminho, qualidade, max_lado):
    im = Image.open(caminho).convert("RGB")
    if max(im.size) > max_lado:
        im.thumbnail((max_lado, max_lado), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=qualidade, subsampling=0, optimize=True)
    buf.seek(0)
    return ImageReader(buf), im.size


def quebrar(c, texto, fonte, tam, larg):
    palavras, linhas, atual = texto.split(), [], ""
    for p in palavras:
        t = (atual + " " + p).strip()
        if pdfmetrics.stringWidth(t, fonte, tam) <= larg:
            atual = t
        else:
            linhas.append(atual); atual = p
    if atual:
        linhas.append(atual)
    return linhas


def paragrafo(c, texto, x, y, larg, fonte, tam, entrelinha=None, alinhar="left"):
    el = entrelinha or tam * 1.35
    for l in quebrar(c, texto, fonte, tam, larg):
        c.setFont(fonte, tam)
        if alinhar == "center":
            c.drawCentredString(x + larg / 2, y, l)
        else:
            c.drawString(x, y, l)
        y -= el
    return y


def sobrenome_nome(autor):
    partes = autor.split()
    if len(partes) < 2 or "[" in autor:
        return autor.upper()
    return partes[-1].upper() + ", " + " ".join(partes[:-1])


# ------------------------------------------------------------------ paginas
class Livro(object):
    def __init__(self, m):
        self.m = m
        self.W, self.H = tam_pagina(m.get("pagina", "A4"))
        self.R, self.B, self.I, self.nome_fonte = registrar_fonte(m.get("fonte", "Georgia"))
        self.c = canvas.Canvas(m["saida"], pagesize=(self.W, self.H))
        self.c.setTitle(m["titulo"] + (u" — " + m["subtitulo"] if m.get("subtitulo") else u""))
        self.c.setAuthor(m["autor"])
        self.c.setSubject(m.get("assuntos", [m.get("editora", "")])[0] if m.get("assuntos") else m.get("editora", ""))
        kw = list(m.get("assuntos", [])) + ([m["isbn"]] if m.get("isbn") else []) + [m.get("editora", "")]
        self.c.setKeywords(", ".join(k for k in kw if k))
        self.c.setCreator(m.get("editora", ""))
        self.contador = 0                      # paginas contadas (capa nao conta)
        # coluna de texto: no maximo 17 cm, centralizada — em pagina deitada a linha inteira e ilegivel
        self.larg_txt = min(self.W - 4.0 * cm, 17 * cm)
        self.mx = (self.W - self.larg_txt) / 2

    # --- primitivas
    def nova(self):
        self.c.showPage()

    def cabecalho(self):
        c, W, H = self.c, self.W, self.H
        c.setFont(self.I, 8.5); c.setFillGray(0.35)
        c.drawCentredString(W / 2, H - 0.85 * cm, self.m["titulo"])
        c.setStrokeGray(0.8); c.setLineWidth(0.4)
        c.line(2 * cm, H - 1.05 * cm, W - 2 * cm, H - 1.05 * cm)
        c.setFillGray(0)

    def numero(self):
        c = self.c
        c.setFont(self.R, 9); c.setFillGray(0.3)
        c.drawCentredString(self.W / 2, 0.7 * cm, str(self.contador))
        c.setFillGray(0)

    def texto_invisivel(self, texto):
        """Camada pesquisavel sobre pagina de imagem. Render mode 3 = invisivel."""
        if not texto:
            return
        t = self.c.beginText(self.mx, self.H - 2 * cm)
        t.setTextRenderMode(3)
        t.setFont(self.R, 6)
        for l in quebrar(self.c, texto, self.R, 6, self.W - 2 * self.mx)[:400]:
            t.textLine(l)
        self.c.drawText(t)

    # --- capa
    def capa(self):
        m, c, W, H = self.m, self.c, self.W, self.H
        if m.get("capa") and os.path.exists(m["capa"]):
            img, _ = jpeg(m["capa"], m.get("jpeg", 92), m.get("max_lado_px", 3000))
            c.drawImage(img, 0, 0, W, H)
        else:
            c.setFillColorRGB(*m.get("cor_capa_rgb", (0.0, 0.376, 0.47)))
            c.rect(0, 0, W, H, fill=1, stroke=0)
            c.setFillColorRGB(1, 1, 1)
            y = H * 0.62
            for l in quebrar(c, m["titulo"], self.B, 30, W - 4 * cm):
                c.setFont(self.B, 30); c.drawCentredString(W / 2, y, l); y -= 38
            if m.get("subtitulo"):
                y -= 6
                for l in quebrar(c, m["subtitulo"], self.I, 14, W - 4 * cm):
                    c.setFont(self.I, 14); c.drawCentredString(W / 2, y, l); y -= 19
            c.setFont(self.R, 12); c.drawCentredString(W / 2, H * 0.18, m["autor"])
            c.setFont(self.R, 10); c.drawCentredString(W / 2, H * 0.13, m.get("editora", ""))
            c.setFillGray(0)
        self.nova()

    # --- folha de rosto
    def folha_de_rosto(self):
        m, c, W, H = self.m, self.c, self.W, self.H
        self.contador += 1
        c.setFont(self.R, 12); c.drawCentredString(W / 2, H * 0.78, m["autor"])
        y = H * 0.55
        for l in quebrar(c, m["titulo"], self.B, 24, W - 4 * cm):
            c.setFont(self.B, 24); c.drawCentredString(W / 2, y, l); y -= 30
        if m.get("subtitulo"):
            y -= 4
            for l in quebrar(c, m["subtitulo"], self.R, 13, W - 4 * cm):
                c.setFont(self.R, 13); c.drawCentredString(W / 2, y, l); y -= 17
        c.setFont(self.R, 11)
        c.drawCentredString(W / 2, H * 0.30, m.get("edicao", u"1ª edição"))
        c.drawCentredString(W / 2, H * 0.14, m.get("editora", ""))
        c.drawCentredString(W / 2, H * 0.11, u"%s, %s" % (m.get("cidade", ""), m.get("pais", "Brasil")))
        c.drawCentredString(W / 2, H * 0.08, str(m["ano"]))
        self.nova()

    # --- copyright + CIP
    def copyright_cip(self):
        m, c, W, H = self.m, self.c, self.W, self.H
        self.contador += 1
        x, larg = self.mx, self.larg_txt
        y = H - 2.2 * cm
        titular = m.get("titular", m["autor"])
        c.setFont(self.R, 10)
        c.drawString(x, y, u"© %s %s" % (m["ano"], titular)); y -= 16
        y = paragrafo(c, u"Todos os direitos desta edição reservados a %s." % titular, x, y, larg, self.R, 10)
        y = paragrafo(c, u"Nenhuma parte desta obra pode ser reproduzida, armazenada em sistema de recuperação ou "
                         u"transmitida por qualquer meio — eletrônico, mecânico, fotocópia, gravação ou outro — sem "
                         u"autorização prévia e por escrito do titular dos direitos, conforme a Lei nº 9.610, de 19 de "
                         u"fevereiro de 1998 (Lei dos Direitos Autorais).", x, y, larg, self.R, 10)
        y -= 6
        isbn = m.get("isbn") or u"a ser atribuído"
        c.setFont(self.B, 11); c.drawString(x, y, u"ISBN %s" % isbn); y -= 20
        c.setFont(self.R, 10)
        for rot, val in [(u"Autor", m["autor"]), (u"Revisão", m.get("revisao", m["autor"])),
                         (u"Edição", m.get("edicao", u"1ª edição")), (u"Formato", u"Digital (PDF)")]:
            c.drawString(x, y, u"%s: %s" % (rot, val)); y -= 14

        # ficha CIP em caixa
        y -= 14
        linhas = []
        linhas.append((self.B, 9.5, u"Dados Internacionais de Catalogação na Publicação (CIP)"))
        linhas.append((self.R, 9.5, u""))
        linhas.append((self.R, 9.5, sobrenome_nome(m["autor"])))
        ent = u"%s%s / %s. — %s. — %s : %s, %s." % (
            m["titulo"], (u" : " + m["subtitulo"]) if m.get("subtitulo") else u"", m["autor"],
            m.get("edicao_cip", u"1. ed"), m.get("cidade", ""), m.get("editora", ""), m["ano"])
        for l in quebrar(c, ent, self.R, 9.5, larg - 2 * cm):
            linhas.append((self.R, 9.5, u"    " + l))
        if m.get("serie"):
            linhas.append((self.R, 9.5, u"    (%s)" % m["serie"]))
        linhas.append((self.R, 9.5, u"    Formato: Digital (PDF)"))
        linhas.append((self.R, 9.5, u"    ISBN %s" % isbn))
        linhas.append((self.R, 9.5, u""))
        assuntos = u" ".join(u"%d. %s." % (i, a) for i, a in enumerate(m.get("assuntos", []), 1))
        entrada = u" I. Título." + (u" II. Série." if m.get("serie") else u"")
        for l in quebrar(c, u"    " + assuntos + entrada, self.R, 9.5, larg - 2 * cm):
            linhas.append((self.R, 9.5, l))
        alt = len(linhas) * 13 + 34
        c.setStrokeGray(0.2); c.setLineWidth(0.6)
        c.rect(x + 0.5 * cm, y - alt, larg - 1 * cm, alt, stroke=1, fill=0)
        yy = y - 16
        for f, t, l in linhas:
            c.setFont(f, t); c.drawString(x + 1 * cm, yy, l); yy -= 13
        c.setFont(self.B, 9.5)
        c.drawRightString(x + larg - 1 * cm, y - alt + 10, u"CDD %s" % m.get("cdd", ""))
        y = y - alt - 18
        c.setFont(self.R, 9.5)
        c.drawString(x, y, u"Índice para catálogo sistemático:"); y -= 13
        c.drawString(x + 0.5 * cm, y, u"1. %s" % m.get("indice_sistematico", u""))
        self.nova()

    # --- sumario
    def _entradas(self):
        """Lista plana: (nivel, titulo, numero_da_pagina)."""
        ents = []
        n = self.contador_conteudo_inicio
        for s in self.m["secoes"]:
            ents.append((0, s["titulo"], n))
            for p in s["paginas"]:
                ents.append((1, p["titulo"], n)); n += 1
        return ents

    def sumario(self, ents, paginas_sumario):
        c, W, H = self.c, self.W, self.H
        x, larg = self.mx, self.larg_txt
        alt_linha = 13.5
        idx = 0
        for k in range(paginas_sumario):
            self.contador += 1
            y = H - 2.4 * cm
            if k == 0:
                c.setFont(self.B, 18); c.drawCentredString(W / 2, y, u"SUMÁRIO"); y -= 12
                c.setStrokeGray(0.6); c.setLineWidth(0.6)
                c.line(W / 2 - 2 * cm, y, W / 2 + 2 * cm, y); y -= 28
            else:
                c.setFont(self.I, 9); c.setFillGray(0.4)
                c.drawCentredString(W / 2, y, u"Sumário (continuação)"); c.setFillGray(0); y -= 24
            while idx < len(ents) and y > 2.0 * cm:
                nivel, tit, num = ents[idx]
                f, t, rec = (self.B, 10.5, 0) if nivel == 0 else (self.R, 9.5, 0.7 * cm)
                if nivel == 0 and idx > 0:
                    y -= 5
                c.setFont(f, t)
                numtxt = str(num)
                wnum = pdfmetrics.stringWidth(numtxt, f, t)
                maxw = larg - rec - wnum - 0.6 * cm
                titulo = tit
                while pdfmetrics.stringWidth(titulo, f, t) > maxw and len(titulo) > 4:
                    titulo = titulo[:-2]
                c.drawString(x + rec, y, titulo)
                wt = pdfmetrics.stringWidth(titulo, f, t)
                c.setFont(self.R, 9); c.setFillGray(0.5)
                pontos_x = x + rec + wt + 4
                fim = x + larg - wnum - 6
                while pontos_x < fim:
                    c.drawString(pontos_x, y, u"."); pontos_x += 4
                c.setFillGray(0); c.setFont(f, t)
                c.drawRightString(x + larg, y, numtxt)
                y -= alt_linha
                idx += 1
            self.nova()
        return idx == len(ents)

    def paginas_de_sumario(self, ents):
        """Quantas paginas o sumario ocupa, com a mesma geometria de sumario()."""
        H = self.H
        k, idx = 0, 0
        while idx < len(ents):
            y = H - 2.4 * cm - (40 if k == 0 else 24)
            while idx < len(ents) and y > 2.0 * cm:
                if ents[idx][0] == 0 and idx > 0:
                    y -= 5
                y -= 13.5; idx += 1
            k += 1
        return k

    # --- conteudo
    def conteudo(self):
        m, c = self.m, self.c
        W0, H0 = self.W, self.H
        topo, base = 1.35 * cm, 1.15 * cm
        for s in m["secoes"]:
            for p in s["paginas"]:
                self.contador += 1
                img, (iw, ih) = jpeg(p["arquivo"], m.get("jpeg", 92), m.get("max_lado_px", 3000))
                # pagina por imagem: retrato vira A4 em pe; paisagem usa o formato do livro.
                # Um PDF pode ter paginas de tamanhos diferentes — o leitor gira sozinho.
                if m.get("pagina_por_imagem") and ih > iw:
                    self.W, self.H = tam_pagina(m.get("pagina_retrato", "A4"))
                else:
                    self.W, self.H = W0, H0
                c.setPageSize((self.W, self.H))
                W, H = self.W, self.H
                aw, ah = W - 2 * 0.6 * cm, H - topo - base
                esc = min(aw / iw, ah / ih)
                dw, dh = iw * esc, ih * esc
                c.drawImage(img, (W - dw) / 2, base + (ah - dh) / 2, dw, dh)
                self.cabecalho(); self.numero()
                self.texto_invisivel(u"%s. %s" % (p["titulo"], p.get("texto", u"")))
                self.nova()
        self.W, self.H = W0, H0
        c.setPageSize((W0, H0))

    # --- colofao e contracapa
    def colofao(self):
        m, c, W, H = self.m, self.c, self.W, self.H
        self.contador += 1
        txt = (u"Este livro foi composto em fonte %s, formato digital (PDF), para %s. %s — %s. %s, %s, %s."
               % (self.nome_fonte, m.get("editora", ""), m.get("edicao", u"1ª edição"), m["ano"],
                  m.get("editora", ""), m.get("cidade", ""), m.get("pais", "Brasil")))
        y = H * 0.5 + 10
        for l in quebrar(c, txt, self.I, 10.5, min(self.larg_txt, 12 * cm)):
            c.setFont(self.I, 10.5); c.drawCentredString(W / 2, y, l); y -= 15
        c.setStrokeGray(0.6); c.setLineWidth(0.6)
        c.line(W / 2 - 1.5 * cm, y - 4, W / 2 + 1.5 * cm, y - 4)
        self.nova()

    def contracapa(self):
        m, c, W, H = self.m, self.c, self.W, self.H
        if m.get("contracapa") and os.path.exists(m["contracapa"]):
            img, _ = jpeg(m["contracapa"], m.get("jpeg", 92), m.get("max_lado_px", 3000))
            c.drawImage(img, 0, 0, W, H)
        else:
            c.setFillColorRGB(*m.get("cor_capa_rgb", (0.0, 0.376, 0.47)))
            c.rect(0, 0, W, H, fill=1, stroke=0)
            c.setFillColorRGB(1, 1, 1)
            y = H * 0.6
            for l in quebrar(c, m.get("texto_contracapa", m.get("subtitulo", m["titulo"])), self.R, 12, min(self.larg_txt, 13 * cm)):
                c.setFont(self.R, 12); c.drawCentredString(W / 2, y, l); y -= 17
            c.setFont(self.R, 10)
            c.drawCentredString(W / 2, H * 0.12, m.get("editora", ""))
            if m.get("isbn"):
                c.drawCentredString(W / 2, H * 0.08, u"ISBN %s" % m["isbn"])
            c.setFillGray(0)
        self.nova()

    # --- montagem
    def montar(self):
        m = self.m
        self.capa()
        self.folha_de_rosto()
        self.copyright_cip()
        # o sumario depende de quantas paginas ele mesmo ocupa: resolve iterando
        n_sum = 1
        for _ in range(4):
            self.contador_conteudo_inicio = self.contador + n_sum + 1
            ents = self._entradas()
            novo = self.paginas_de_sumario(ents)
            if novo == n_sum:
                break
            n_sum = novo
        self.contador_conteudo_inicio = self.contador + n_sum + 1
        ents = self._entradas()
        ok = self.sumario(ents, n_sum)
        assert ok, u"sumário não coube nas páginas calculadas"
        assert self.contador + 1 == self.contador_conteudo_inicio, u"numeração do sumário desalinhada"
        self.conteudo()
        self.colofao()
        self.contracapa()
        self.c.save()
        return self.contador


def carregar(caminho):
    m = json.load(io.open(caminho, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(caminho))
    def ab(p):
        return p if os.path.isabs(p) else os.path.join(base, p)
    for k in ("capa", "contracapa", "saida"):
        if m.get(k):
            m[k] = ab(m[k])
    for s in m["secoes"]:
        for p in s["paginas"]:
            p["arquivo"] = ab(p["arquivo"])
    return m


if __name__ == "__main__":
    m = carregar(sys.argv[1])
    n = Livro(m).montar()
    tam = os.path.getsize(m["saida"]) / 1024.0 / 1024.0
    total = sum(len(s["paginas"]) for s in m["secoes"])
    print(u"%s — %d páginas de conteúdo, %d contadas, %.1f MB" % (os.path.basename(m["saida"]), total, n, tam))
    if not m.get("isbn"):
        print(u"AVISO: ISBN ausente — folha de copyright e CIP saíram com \"a ser atribuído\". Regere com o número.")
