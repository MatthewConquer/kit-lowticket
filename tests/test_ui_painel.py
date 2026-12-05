# -*- coding: utf-8 -*-
"""A camada visual do painel: paleta, fontes, marca, lateral e cabeçalho.

A trava central está em TestTokens: os NOMES dos tokens não mudam, porque telas.py e as tela_*.py os
usam em centenas de lugares. Só os valores trocam, e é por isso que o painel inteiro muda de paleta
sem nenhuma tela ser editada.
"""
import io, os, re, sys, tempfile, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from painel import ui
# A trava de marca deste arquivo monta o que proibe a partir desta lista, em vez de escrever a marca
# do dono aqui dentro. Ver test_nenhum_nome_de_marca_de_terceiro_no_painel.
import check_kit


VALORES = {"--bg": "#090A12", "--s1": "#121321", "--s2": "#1D1B33", "--line": "#2A2842",
           "--tx": "#F5F4FC", "--mu": "#B3B1CD", "--mu2": "#84829E",
           "--br": "#8B45FF", "--br2": "#C59BFF", "--ok": "#6FD08C",
           "--warn": "#F1BB64", "--bad": "#FF7A6B", "--info": "#4FA8F0"}


class TestTokens(unittest.TestCase):
    def test_os_nomes_antigos_continuam_existindo(self):
        """Centenas de usos em telas.py e nas tela_*.py dependem destes nomes."""
        for nome in VALORES:
            self.assertIn(nome + ":", ui.CSS, nome)

    def test_com_os_valores_do_painel(self):
        for nome, hexa in VALORES.items():
            self.assertRegex(ui.CSS, re.escape(nome) + r":\s*" + re.escape(hexa))

    def test_os_nomes_do_design_system_entraram(self):
        for nome in ("--sidebar", "--surface", "--selected", "--accent", "--accent-l",
                     "--accent-soft", "--titulo", "--sans", "--r-cartao", "--cat-1"):
            self.assertIn(nome + ":", ui.CSS, nome)

    def test_nenhum_resto_da_paleta_antiga(self):
        for hexa in ("#171412", "#C9A45C", "#E4C27A", "#EFE7DC", "#9C8F82"):
            self.assertNotIn(hexa, ui.CSS, hexa)


class TestFontes(unittest.TestCase):
    def test_o_head_carrega_as_duas(self):
        """A de operar e a de titulo, num pedido so. A Source Serif 4 saiu em 06/11/2026, quando o
        operador trocou os titulos para Poppins; deixar ela no link seria baixar fonte a toa."""
        html = ui.pagina(u"x", u"", "inbox", {})
        self.assertIn("fonts.googleapis.com/css2", html)
        self.assertIn("IBM+Plex+Sans+Condensed", html)
        self.assertIn("Poppins", html)
        self.assertNotIn("Source+Serif", html)
        self.assertEqual(1, html.count("fonts.googleapis.com/css2"))

    def test_o_corpo_usa_a_sans_e_o_titulo_tem_fallback(self):
        """Sem rede a fonte do Google nao carrega: as duas precisam cair em algo que exista em
        qualquer maquina, senao o painel vira Times New Roman."""
        self.assertIn("IBM Plex Sans Condensed", ui.CSS)
        self.assertRegex(ui.CSS, r"--titulo:[^;]*system-ui")

    def test_a_manrope_saiu(self):
        self.assertNotIn("Manrope", ui.CSS)
        self.assertNotIn("Manrope", ui.pagina(u"x", u"", "inbox", {}))


class TestLateral(unittest.TestCase):
    def test_a_marca_e_texto_e_nao_imagem(self):
        """O kit sai sem logotipo: a marca e uma palavra na lateral.

        Era uma imagem (painel/marca.png e o 2x), o logotipo de quem construiu o sistema. Imagem de
        marca e conteudo do dono, entao ela saiu do pacote; e marca em arquivo tem duas formas de
        quebrar que texto nao tem: o arquivo faltando e a rota que o serve."""
        html = ui.pagina(u"x", u"", "inbox", {})
        self.assertIn(u'<span class="marca">', html)
        self.assertNotIn(u"marca.png", html)
        self.assertNotIn(u"<img", ui.MARCA)

    def test_nenhum_nome_de_marca_de_terceiro_no_painel(self):
        """A trava que impede a marca do dono de voltar ao painel.

        Ela NAO escreve a marca aqui. Antes escrevia: este arquivo trazia os nomes literais, e por
        isso tinha de ser isentado da varredura de palavra proibida do check_kit.py -- resultado, a
        marca do dono ia publicada no pacote e o conferente era cego para ela por desenho.

        Agora a trava MONTA o que proibe em tempo de execucao, dos padroes de check_kit.PROIBIDO,
        que e a unica lista do kit que pode citar a palavra (e cita como padrao a procurar). Letra
        por letra a trava ficou mais FORTE, nao mais fraca: antes eram quatro grafias escritas a
        mao; agora e o padrao do conferente, insensivel a caixa e com o espaco opcional, que pega
        aquelas quatro e as variantes que a lista a mao nao pegava. E passou a cobrir tambem as
        outras entradas do PROIBIDO -- fonte de garimpo, dashboard e repositorio privado do dono --
        sem ninguem ter de lembrar de copia-las para ca.

        Nao de a volta nisto escrevendo a marca aqui para "deixar explicito": se o literal voltar, a
        isencao volta a ser necessaria, e o conferente volta a ser cego para este arquivo."""
        html = ui.pagina(u"x", u"", "inbox", {})
        padroes = [(p, m) for p, m in check_kit.PROIBIDO]
        self.assertTrue(padroes, u"check_kit.PROIBIDO vazio: a trava nao proibiria nada")
        for padrao, motivo in padroes:
            for alvo, onde in ((html, u"o HTML do painel"), (ui.CSS, u"o CSS do painel")):
                achado = re.search(padrao, alvo, re.I)
                self.assertIsNone(achado, u"%s traz %r (%s)"
                                  % (onde, achado.group(0) if achado else padrao, motivo))

    def test_a_trava_da_marca_pega_o_que_o_check_kit_proibe(self):
        """Se o PROIBIDO parar de cobrir a marca, a trava acima vira enfeite e ninguem percebe.

        Entao aqui a gente prova o contrario: os padroes de check_kit.PROIBIDO, aplicados a um
        painel de mentira que TEM a marca escrita, acusam. A marca de mentira e montada por pedaco,
        pelo mesmo motivo de sempre: o literal nao pode ficar escrito neste arquivo."""
        marca = u"%s %s" % (u"".join((u"L", u"T")), u"".join((u"L", u"a", u"b", u"s")))
        falso = u'<span class="marca">%s</span>' % marca
        self.assertTrue(any(re.search(p, falso, re.I) for p, _m in check_kit.PROIBIDO),
                        u"nenhum padrao de check_kit.PROIBIDO pega a marca do dono no painel")
        irmao = u"%s %s" % (u"".join((u"D", u"R")), u"".join((u"L", u"A", u"B", u"S")))
        self.assertTrue(any(re.search(p, irmao, re.I) for p, _m in check_kit.PROIBIDO), irmao)

    def test_o_nome_da_marca_vem_do_ambiente_e_tem_padrao_neutro(self):
        """Quem usa o kit poe o nome da propria operacao sem editar codigo."""
        self.assertEqual(ui.MARCA_NOME, os.environ.get("PAINEL_MARCA") or u"Painel")
        self.assertIn(ui.MARCA_NOME, ui.MARCA)

    def test_o_arquivo_de_marca_nao_existe_mais_no_painel(self):
        """Nenhuma imagem de marca no pacote: se uma voltar, ela tem dono e volta o vazamento."""
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for nome in ("marca.png", "marca@2x.png"):
            self.assertFalse(os.path.exists(os.path.join(raiz, "painel", nome)), nome)

    def test_a_marca_antiga_nao_volta(self):
        self.assertNotIn(u">Garimpo</div>", ui.pagina(u"x", u"", "inbox", {}))

    def test_o_css_da_marca_usa_a_fonte_de_titulo_e_nao_estica_nada(self):
        """Sem imagem na lateral, nao ha o que esticar: o que sobra e a tipografia, que segue o token
        de titulo do painel em vez de uma medida em pixel presa a um arquivo."""
        m = re.search(r"\.brand \.marca\{([^}]*)\}", ui.CSS)
        self.assertTrue(m)
        self.assertIn("var(--titulo)", m.group(1))
        self.assertNotIn(".brand img", ui.CSS)

    def test_os_grupos_aparecem(self):
        html = ui.pagina(u"x", u"", "inbox", {})
        for grupo in (u"Produção", u"Descoberta", u"Ajustes"):
            self.assertIn(grupo, html, grupo)

    def test_o_ponto_roxo_so_marca_o_que_espera(self):
        """Antes, a bolinha era contador em tudo. Agora ela quer dizer uma coisa só."""
        self.assertIn(u'class="ponto"', ui.pagina(u"x", u"", "inbox", {"inbox": 3}))
        self.assertNotIn(u'class="ponto"', ui.pagina(u"x", u"", "inbox", {"inbox": 0}))

    def test_o_inicio_nao_repete_o_numero_que_a_faixa_abre(self):
        """O 122 da lateral era o que mentia; a faixa do Início abre o mesmo número em cinco."""
        self.assertNotIn(u'<span class="n">3</span>', ui.pagina(u"x", u"", "inbox", {"inbox": 3}))

    def test_os_outros_itens_continuam_com_o_numero_deles(self):
        html = ui.pagina(u"x", u"", "fila", {"fila": 9})
        self.assertIn(u'<span class="n">9</span>', html)
        self.assertNotIn(u'class="ponto"', html)


class TestCabecalho(unittest.TestCase):
    def test_o_titulo_sai_na_fonte_de_titulo(self):
        """Era Source Serif 4, do design system do irmao. O operador escolheu Poppins em 06/11/2026,
        e o token trocou de nome junto: chamar de --serif uma fonte sem serifa seria mentira."""
        self.assertRegex(ui.CSS, r"h1\{[^}]*var\(--titulo\)")
        self.assertIn("Poppins", ui.CSS)
        self.assertNotIn("Source Serif", ui.CSS)
        self.assertNotIn("--serif", ui.CSS)

    def test_o_eyebrow_aparece_quando_pedido(self):
        self.assertIn(u"QUINTA-FEIRA, 6 DE NOVEMBRO", ui.pagina(u"x", u"", olho=u"quinta-feira, 6 de novembro"))
        self.assertNotIn(u"QUINTA-FEIRA", ui.pagina(u"x", u""))

    def test_o_realce_pinta_so_aquela_palavra(self):
        html = ui.pagina(u"O que espera você", u"", realce=u"espera")
        self.assertIn(u'<span class="rx">espera</span>', html)
        self.assertIn(u"O que ", html)

    def test_realce_que_nao_esta_no_titulo_nao_quebra(self):
        html = ui.pagina(u"Fila", u"", realce=u"inexistente")
        self.assertIn(u"Fila", html)
        self.assertNotIn(u'class="rx"', html)


# ------------------------------------------------------------------ contraste, de verdade
# A paleta nova e clara onde a antiga era escura (--ok, --bad e --br2 sao cores CLARAS agora), e
# "texto branco" foi o que a troca deixou em cima de todas elas. O olho nao resolve isso: estas
# contas sao as da WCAG 2.1, luminancia relativa e (L1+.05)/(L2+.05).
def _luz(hexa):
    h = hexa.lstrip("#")
    if len(h) == 3: h = "".join(c * 2 for c in h)
    canais = []
    for i in (0, 2, 4):
        v = int(h[i:i + 2], 16) / 255.0
        canais.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * canais[0] + 0.7152 * canais[1] + 0.0722 * canais[2]


def contraste(a, b):
    la, lb = _luz(a), _luz(b)
    if la < lb: la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)


def token(nome):
    """O valor de um token, lido do proprio CSS."""
    m = re.search(re.escape(nome) + r":\s*(#[0-9A-Fa-f]{3,6})", ui.CSS)
    assert m, nome
    return m.group(1)


def declaracao(seletor, prop):
    """O valor de uma propriedade dentro de um seletor do CSS, resolvendo var(--x) para o hexa."""
    m = re.search(re.escape(seletor) + r"\{([^}]*)\}", ui.CSS)
    assert m, seletor
    d = re.search(r"(?:^|[;{])" + re.escape(prop) + r":\s*([^;}]+)", m.group(1))
    assert d, "%s em %s" % (prop, seletor)
    v = d.group(1).strip().replace("!important", "").strip()
    mv = re.match(r"var\((--[a-z0-9-]+)", v)
    return token(mv.group(1)) if mv else v


class TestContraste(unittest.TestCase):
    """Nada escrito em cima de uma cor clara da paleta pode sair branco."""

    def test_o_hover_do_botao_principal_mantem_o_rotulo_legivel(self):
        """O botao principal clareava no hover, com o rotulo em branco: 2,2:1."""
        self.assertGreaterEqual(contraste(declaracao(".btn.p", "color"), declaracao(".btn.p:hover", "background")), 4.5)

    def test_o_botao_principal_parado_tambem(self):
        self.assertGreaterEqual(contraste(declaracao(".btn.p", "color"), declaracao(".btn.p", "background")), 4.5)

    def test_o_visto_do_passo_concluido_aparece_sobre_o_verde_e_sobre_o_vermelho(self):
        """O circulo do passo e preenchido com --ok ou --bad, que agora sao cores claras."""
        tinta = declaracao(".step i svg", "stroke")
        for fundo in ("--ok", "--bad"):
            self.assertGreaterEqual(contraste(tinta, token(fundo)), 4.5, fundo)

    def test_o_numero_do_sino_em_erro_aparece(self):
        self.assertGreaterEqual(contraste(declaracao(".sino .sn.erro", "color"), token("--bad")), 4.5)

    def test_o_cinza_pequeno_sobre_as_superficies(self):
        for fundo in ("--bg", "--s1", "--s2"):
            self.assertGreaterEqual(contraste(token("--mu2"), token(fundo)), 4.5, fundo)


class TestAbaAtiva(unittest.TestCase):
    """A linha ativa da lateral e uma aba, nao um bloco cinza.

    Medida do desenho aprovado: preenchimento (38,19,77), que e o nosso --selected; moldura de 1 px
    em #5D2EAE; o icone em violeta claro. Antes usava --s2, o cinza das superficies, e a linha ativa
    parecia apagada.
    """
    def test_a_aba_ativa_usa_selected_e_nao_o_cinza_das_superficies(self):
        m = re.search(r"\.nav\.on\{([^}]*)\}", ui.CSS)
        self.assertTrue(m)
        self.assertIn("var(--selected)", m.group(1))
        self.assertNotIn("var(--s2)", m.group(1))

    def test_a_aba_ativa_tem_moldura_que_nao_mexe_na_largura(self):
        """border somaria 2 px e deixaria a linha ativa maior que as outras; inset nao."""
        m = re.search(r"\.nav\.on\{([^}]*)\}", ui.CSS)
        self.assertIn("inset 0 0 0 1px", m.group(1))
        self.assertEqual("#5D2EAE", token("--selected-br"))

    def test_o_icone_da_aba_ativa_fica_violeta(self):
        self.assertRegex(ui.CSS, r"\.nav\.on svg\{[^}]*stroke:var\(--accent-h\)")

    def test_so_a_linha_ativa_ganha_isso(self):
        html = ui.pagina(u"x", u"", "inbox", {})
        self.assertEqual(1, html.count(u'class="nav on"'))


class TestSobrasDaPaletaAntiga(unittest.TestCase):
    """O grep por hexadecimal nao ve a paleta antiga escrita em rgba(), e foi la que ela sobreviveu."""

    ANTIGOS = {u"rgba(23,20,18": u"--bg \u00e2mbar", u"rgba(95,168,114": u"--ok oliva",
               u"rgba(196,69,60": u"--bad tijolo", u"rgba(212,105,59": u"--warn laranja queimado",
               u"rgba(201,164,92": u"--br dourado", u"rgba(255,176,32": u"\u00e2mbar da pr\u00e9via",
               u"rgba(217,138,122": u"salm\u00e3o antigo", u"rgba(10,8,7": u"preto marrom"}

    def test_nenhuma_tela_guarda_a_paleta_antiga_em_rgba(self):
        raiz = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "painel")
        achados = []
        for nome in sorted(os.listdir(raiz)):
            if not nome.endswith(".py"): continue
            # `with`, e nao io.open solto: a suite roda com -W error::ResourceWarning, e o
            # arquivo deixado aberto virava ruido em cima de todo teste desta classe.
            with io.open(os.path.join(raiz, nome), encoding="utf-8") as fh:
                txt = fh.read()
            for rgba, quem in self.ANTIGOS.items():
                if rgba in txt: achados.append(u"%s: %s (%s)" % (nome, rgba, quem))
        self.assertEqual([], achados)


class TestSubNaoSequestrada(unittest.TestCase):
    """`class="sub"` e usada umas 70 vezes como nota pequena; o subtitulo da pagina ganhou a dele."""

    def test_o_subtitulo_da_pagina_tem_classe_propria(self):
        self.assertIn(u'<p class="lede">', ui.pagina(u"x", u"", sub=u"um resumo"))

    def test_a_regra_da_serifa_nao_pega_todo_sub_dentro_do_main(self):
        self.assertNotIn(u"main .sub{", ui.CSS)
        self.assertIn(u".lede{", ui.CSS)


if __name__ == "__main__":
    unittest.main()
