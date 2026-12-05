# -*- coding: utf-8 -*-
"""Motor do pacote para o Codex: cabecalho, gravacao dos prompts, PROMPT-CODEX e conferencia.

Uso num build (OFERTAS_DIR = raiz das pastas de oferta; SKILLS_DIR = raiz das skills):
    import os, sys
    sys.path.insert(0, os.path.join(os.environ.get("SKILLS_DIR", ""), "pacote-codex", "scripts"))
    from pacote import Pacote
    OF = os.environ.get("OFERTAS_DIR", ".")
    P = Pacote(os.path.join(OF, "ES - Mockups"), ofertas=["poda-fruteiras", "apicultura"])
    ref = P.anexo(os.path.join(OF, "poda-fruteiras", "images", "bonus-1.webp"), "PF-REF-bonus-1.png")
    P.prompt("poda-fruteiras", 1, 8, "bonus-1", "Bono: Calendario de Poda por Especie",
             [ref], "1024x1536", "opaco", corpo)
    P.codex(titulo="25 mockups em ESPANHOL ...", etapas=[...], conferir_extra="...")
    P.conferir(idioma="es")

Linha de comando:
    python pacote.py conferir <pasta> [--idioma es]
"""
import io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TAMANHOS = {"1024x1024": u"quadrada 1:1", "1024x1536": u"retrato 2:3", "1536x1024": u"paisagem 3:2"}
SEP = u"=" * 72
# Palavra em portugues que sobrou numa traducao para o espanhol. So marcador de IDIOMA, nunca termo
# de nicho: palavra funcional, morfologia e palavra de formato que o espanhol escreve de outro jeito
# ("folha" -> "hoja", "dicas" -> "consejos", "tabela de" -> "tabla de").
PT_NO_ES = re.compile(u"(?i)\\b(você|vocês|não|também|então|muito|mais|bônus|guia|ção|ções|"
                      u"folha|dicas|passo a passo|como fazer|tabela de|roteiro|checklist pré)\\b")


class Pacote(object):
    def __init__(self, base, ofertas=None):
        self.base = base
        self.ofertas = ofertas or [""]
        self.prompts_dir = os.path.join(base, "prompts")
        self.anexos_dir = os.path.join(base, "anexos")
        for d in [self.prompts_dir, self.anexos_dir] + [os.path.join(base, "saida", o) for o in self.ofertas]:
            os.makedirs(d, exist_ok=True)
        self.itens = []          # (oferta, n, total, slug, titulo, anexos, tam, fundo, nome_txt)

    # ------------------------------------------------------------ anexos
    def anexo(self, src, nome):
        """Copia src para anexos/nome como PNG, preservando alfa. Devolve o nome."""
        from PIL import Image
        im = Image.open(src)
        dst = os.path.join(self.anexos_dir, nome)
        (im if im.mode in ("RGBA", "LA") else im.convert("RGB")).save(dst)
        return nome

    # ------------------------------------------------------------ prompts
    def limpar_prompts(self):
        for f in os.listdir(self.prompts_dir):
            if f.endswith(".txt"): os.remove(os.path.join(self.prompts_dir, f))

    def prompt(self, oferta, n, total, slug, titulo, anexos, tam, fundo, corpo, prefixo=None, rotulo=u"MOCKUP"):
        """Grava prompts/<PREFIXO>-<nn>-<slug>.txt com o cabecalho de 5 linhas + SEP + corpo."""
        assert tam in TAMANHOS, "tamanho invalido: %s" % tam
        assert fundo.split(" ")[0] in ("transparente", "opaco", "magenta"), "fundo invalido: %s" % fundo
        sub = (oferta + "/") if oferta else ""
        lista = u", ".join(a if a.startswith("saida/") else u"anexos/%s" % a for a in anexos)
        cab = (u"ANEXE, NESTA ORDEM: %s\n"
               u"COLE O PROMPT ABAIXO NA MESMA MENSAGEM.\n"
               u"OFERTA: %s  |  %s %02d de %02d  |  %s\n"
               u"TAMANHO: %s  |  FUNDO: %s\n"
               u"SALVE COMO: saida/%s%s.png\n%s\n\n"
               % (lista, oferta or u"unica", rotulo, n, total, titulo, tam, fundo, sub, slug, SEP))
        pref = prefixo or (oferta[:2].upper() if oferta else "IM")
        nome = "%s-%02d-%s.txt" % (pref, n, slug)
        io.open(os.path.join(self.prompts_dir, nome), "w", encoding="utf-8").write(cab + corpo.rstrip() + "\n")
        self.itens.append((oferta, n, total, slug, titulo, list(anexos), tam, fundo, nome))
        return nome

    # ------------------------------------------------------------ blocos prontos
    @staticmethod
    def formato(tam, fundo, extra=u""):
        w, h = tam.split("x")
        if fundo == "transparente":
            f = (u"FUNDO TRANSPARENTE (canal alfa): não desenhe fundo nenhum atrás da composição, nem branco, nem cinza, "
                 u"nem gradiente, nem cena; só o objeto e a sua sombra semitransparente. Se a API oferecer o parâmetro de "
                 u"fundo transparente (background=transparent), use-o.")
        else:
            f = u"Fundo opaco, o mesmo da imagem original."
        return u"FORMATO\nImagem %s, %s x %s pixels. %s%s" % (TAMANHOS[tam], w, h, f, extra)

    # ------------------------------------------------------------ PROMPT-CODEX
    def codex(self, titulo, etapas, conferir_extra=u"", nao_fazer_extra=u"", anexos_desc=u""):
        """Escreve PROMPT-CODEX.txt.
        titulo: primeira frase ("Você vai gerar N imagens ... para X"), sem ponto final.
        etapas: lista de strings, uma por etapa, ja numeradas ("1. EQ-01 (principal: ...)").
        """
        total = len(self.itens)
        por_oferta = {}
        for it in self.itens: por_oferta.setdefault(it[0] or u"unica", []).append(it)
        contagem = u", ".join(u"%d em saida/%s" % (len(v), k) if k != u"unica" else u"%d em saida" % len(v)
                              for k, v in por_oferta.items())
        modelo = io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references",
                                      "prompt-codex-modelo.md"), encoding="utf-8").read()
        texto = modelo.split("```\n", 1)[1].rsplit("\n```", 1)[0]
        texto = (texto.replace("{TITULO}", titulo).replace("{TOTAL}", str(total))
                      .replace("{ANEXOS}", anexos_desc or u"as imagens de referência e as peças já prontas que os prompts anexam")
                      .replace("{ETAPAS}", u"\n".join(u"    " + e for e in etapas))
                      .replace("{CONFERIR_EXTRA}", conferir_extra).replace("{NAO_FAZER_EXTRA}", nao_fazer_extra)
                      .replace("{CONTAGEM}", contagem)
                      .replace("{PRIMEIRA}", self.itens[0][8][:-4]).replace("{ULTIMA}", self.itens[-1][8][:-4]))
        io.open(os.path.join(self.base, "PROMPT-CODEX.txt"), "w", encoding="utf-8").write(texto)
        return texto

    # ------------------------------------------------------------ conferencia
    def conferir(self, idioma=None):
        return conferir(self.base, idioma)


def conferir(base, idioma=None):
    """Confere a pasta: cabecalhos, anexos existentes, dependencias produzidas antes, placeholders, aspas."""
    pdir, adir = os.path.join(base, "prompts"), os.path.join(base, "anexos")
    arqs = sorted(f for f in os.listdir(pdir) if f.endswith(".txt"))
    erros, produzidos = [], set()
    for f in arqs:
        t = io.open(os.path.join(pdir, f), encoding="utf-8").read()
        if SEP not in t:
            # formato do orquestrador (traduzir-entregavel-latam): sem cabecalho; confere so o corpo
            cab, corpo, linhas = u"", t, None
        else:
            cab, corpo = t.split(SEP, 1)
            linhas = [l for l in cab.strip().split("\n")]
        if linhas is not None and (len(linhas) != 5 or not linhas[0].startswith("ANEXE") or not linhas[4].startswith("SALVE COMO: saida/")):
            erros.append("%s: cabeçalho fora do padrão (5 linhas: ANEXE / COLE / OFERTA / TAMANHO / SALVE COMO)" % f)
            linhas = None   # nao da para ler anexos nem saida deste cabecalho
        m = re.search(r"TAMANHO: (\d+x\d+)\s+\|\s+FUNDO: (transparente|opaco|magenta)", cab)
        if linhas is not None and (not m or m.group(1) not in TAMANHOS): erros.append("%s: TAMANHO/FUNDO inválido" % f)
        for a in [] if linhas is None else [x.strip() for x in linhas[0].split(":", 1)[1].split(",") if x.strip()]:
            if a.startswith("anexos/"):
                if not os.path.exists(os.path.join(adir, a[7:])): erros.append("%s: anexo inexistente %s" % (f, a))
            elif a.startswith("saida/"):
                if a not in produzidos: erros.append("%s: depende de %s, que nenhum prompt anterior produz" % (f, a))
            else: erros.append("%s: anexo fora de anexos/ ou saida/: %s" % (f, a))
        if linhas is not None: produzidos.add(linhas[4].split("SALVE COMO: ", 1)[1].strip())
        if re.search(r"(?i)igual ao (prompt )?anterior|\[mesmo bloco|\.\.\.\s*$|\(\.\.\.\)|…\s*$", corpo, re.M):
            erros.append("%s: placeholder ou reticências no corpo" % f)
        if u"RESTRIÇÕES" not in corpo: erros.append("%s: sem bloco RESTRIÇÕES" % f)
        if idioma == "es":
            for q in re.findall(r'"([^"\n]{2,})"', corpo):
                if u"—" in q: erros.append(u"%s: travessão em texto desenhado: %s" % (f, q[:60]))
                if PT_NO_ES.search(q): erros.append(u"%s: português em texto desenhado: %s" % (f, q[:60]))
    if not os.path.exists(os.path.join(base, "PROMPT-CODEX.txt")): erros.append("falta PROMPT-CODEX.txt")
    if not any(os.path.exists(os.path.join(base, n)) for n in ("LEIA-ME.txt", "LEIA-ME-ES.txt", "NOTAS-ES.txt")):
        erros.append("falta LEIA-ME.txt (ou LEIA-ME-ES.txt / NOTAS-ES.txt)")
    print("%d prompts, %d anexos, %d erros" % (len(arqs), len(os.listdir(adir)) if os.path.isdir(adir) else 0, len(erros)))
    for e in erros: print("  " + e)
    return not erros


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "conferir":
        idi = sys.argv[sys.argv.index("--idioma") + 1] if "--idioma" in sys.argv else None
        sys.exit(0 if conferir(sys.argv[2], idi) else 1)
    print(__doc__)
