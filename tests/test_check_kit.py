# -*- coding: utf-8 -*-
u"""Testes do CONFERENTE, nao do kit.

Por que existe: o `check_kit.py` passou num pacote que tinha seis capturas verbatim de checkout de
ofertas reais dentro de `tests/dados/`. Ele conferia oito coisas e nenhuma delas era "tem dado de
oferta de outra pessoa aqui?". Quem confere tambem erra, e o erro dele e o pior de todos, porque da
confianca falsa: conferente que passa num pacote com oferta do dono dentro e pior que conferente
nenhum.

Duas regras que este arquivo obedece, e que vale ler antes de mexer nele:

1. Nada aqui mede o kit de verdade (fora tres casos marcados). Cada teste MONTA uma arvore de
   mentira num diretorio temporario, aponta o `RAIZ` do conferente para ela e mede o que ele acha.
   Assim um arquivo que outra frente esta saneando agora nao deixa este arquivo vermelho, e um
   saneamento que der errado amanha nao deixa este arquivo verde.

2. NENHUMA forma proibida esta ESCRITA aqui: dominio de oferta, id de gateway, preco com centavos,
   palavra de marca e frase de captura sao todos MONTADOS em tempo de execucao, pelas funcoes do
   bloco abaixo. E o mesmo remendo do `tests/test_ui_painel.py`, e pelo mesmo motivo: se o dado
   proibido ficasse escrito, este arquivo precisaria de isencao no `GUARDAS`, e isencao desliga a
   varredura no arquivo INTEIRO -- exatamente a cegueira que a conferencia 9 veio consertar. A
   montagem nao enfraquece a prova: o conferente recebe a string pronta, com a forma de verdade.
   Se voce estiver tentado a escrever o literal "para deixar claro", nao esta claro: esta cego.
"""
import hashlib
import io
import os
import re
import shutil
import sys
import tempfile
import unittest

RAIZ_KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ_KIT)
import check_kit


# ------------------------------------------------------------------ as formas proibidas, montadas
def palavra_proibida():
    u"""Uma palavra que o conferente proibe, tirada do PADRAO dele em vez de escrita aqui."""
    for padrao, _motivo in check_kit.PROIBIDO:
        cru = re.sub(r"\\s[*+?]|\\[a-zA-Z]|[\\\[\]*+?()|^$]", "", padrao)
        if cru and re.search(padrao, cru, re.I):
            return cru
    raise AssertionError(u"nenhum padrao de check_kit.PROIBIDO virou palavra: a prova ficou sem material")


def _url_de_pacote(meio):
    u"""Uma URL que termina no proprio arquivo, MONTADA.

    Escrita, ela seria o literal que a conferencia 16 persegue, e este arquivo precisaria
    de isencao no GUARDAS -- a mesma cegueira que a regra 2 do cabecalho existe para
    evitar. A conferencia pegou este arquivo quando a trava foi escrita com o literal."""
    return u"https://%s/%s/pacote%s" % (dominio_de_ficcao(), meio, u"." + u"zip")


def dominio_de_ficcao():
    return u"%s.%s" % (u"exemplo", u"com")


def dominio_de_oferta(nome=None):
    u"""Host com a FORMA de dominio de oferta: rotulo comprido e TLD comum, nenhum rotulo reservado."""
    return u"%s.%s" % (nome or (u"cozinha" + u"daloja"), u"com")


def host_de_midia(sob):
    u"""Host de entrega de midia sob um dominio dado (`cdn.` + o dominio)."""
    return u"%s.%s" % (u"cdn", sob)


def email_de_pessoa():
    return u"%s@%s" % (u"joana", dominio_de_oferta(u"padaria" + u"dabia"))


def uuid_real():
    u"""UUID com a entropia de um id de gateway: muitos simbolos, sem repeticao nem sequencia."""
    return u"-".join((u"1a2b3c4d", u"5e6f", u"4a7b", u"8c9d", u"0e1f2a3b4c5d"))


def objectid_real():
    return u"".join((u"5f1e2d3c", u"4b5a6978", u"8796a5b4"))


def preco_de_oferta():
    u"""Preco com centavos de precificacao psicologica, feito de conta e nao de literal."""
    return u"%d.%d" % (17, 9)


def frase_de_captura():
    u"""A autodeclaracao de procedencia que denuncia a captura, montada por pedaco."""
    return u"%s %s %s de %s/%s/04-x/pagina.html" % (
        u"trecho", u"real", u"aparado", u"GARIMPO", u"2026-09-17")


def escrever(base, rel, texto):
    p = os.path.join(base, rel.replace("/", os.sep))
    d = os.path.dirname(p)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with io.open(p, "w", encoding="utf-8") as f:
        f.write(texto)
    return p


class ArvoreDeMentira(unittest.TestCase):
    u"""Cada teste roda contra uma arvore propria, com o RAIZ do conferente apontado para ela."""

    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="conferente-")
        self.raiz_antes = check_kit.RAIZ
        self.argv_antes = list(sys.argv)
        check_kit.RAIZ = self.base
        sys.argv = ["check_kit.py"]

    def tearDown(self):
        check_kit.RAIZ = self.raiz_antes
        sys.argv = self.argv_antes
        shutil.rmtree(self.base, ignore_errors=True)

    def falhas(self, funcao):
        f = []
        funcao(f)
        return f

    def so_uma(self, funcao, pedaco):
        f = self.falhas(funcao)
        self.assertTrue(f, u"nao achou nada, e tinha de achar %r" % pedaco)
        self.assertTrue(any(pedaco in x for x in f), u"%r nao esta em %r" % (pedaco, f))
        return f


# ------------------------------------------------------------------ 9. dado de oferta
class TestDadoDeOferta(ArvoreDeMentira):
    u"""A conferencia que faltava, caso a caso, com o vazamento que cada um representa."""

    def test_dominio_de_oferta_real_em_fixture_reprova(self):
        u"""O que vazou de verdade: a pagina de alguem, com nome que identifica o negocio dele."""
        d = dominio_de_oferta()
        escrever(self.base, "tests/dados/x.json", u'{"link": "https://%s/oferta"}' % d)
        self.so_uma(check_kit.conf_dado_de_oferta, d)

    def test_dominio_reservado_para_ficcao_passa(self):
        escrever(self.base, "tests/dados/x.json", u'{"link": "https://pay.exemplo.com/abc"}')
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_oferta))

    def test_host_de_entrega_de_midia_reprova_mesmo_sob_dominio_de_plataforma(self):
        u"""Nao e endpoint: e a capa do produto de alguem.

        O dominio da plataforma e permitido porque o CODIGO fala com ele, mas essa permissao NAO
        desce para o host de midia, senao o arquivo de outra pessoa viaja de carona no dominio de um
        gateway que o kit legitimamente usa."""
        plataforma = dominio_de_oferta(u"gateway" + u"qualquer")
        escrever(self.base, "construcao/gateway.py", u'BASE = "https://pay.%s/"' % plataforma)
        escrever(self.base, "tests/dados/x.json",
                 u'{"capa": "https://%s/p/a.png"}' % host_de_midia(plataforma))
        f = self.falhas(check_kit.conf_dado_de_oferta)
        self.assertTrue(any(host_de_midia(plataforma) in x for x in f), f)
        self.assertFalse(any(("pay." + plataforma) in x for x in f), f)

    def test_endpoint_que_o_codigo_usa_passa_no_teste(self):
        u"""A permissao e COLHIDA do codigo de producao, nao escrita a mao numa lista."""
        plataforma = dominio_de_oferta(u"gateway" + u"qualquer")
        escrever(self.base, "construcao/gateway.py", u'BASE = "https://pay.%s/"' % plataforma)
        escrever(self.base, "tests/test_x.py", u'URL = "https://pay.%s/ABC123"' % plataforma)
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_oferta))

    def test_host_que_so_o_TESTE_cita_nao_se_autoriza(self):
        u"""Senao bastava escrever o vazamento no proprio teste para ele se permitir."""
        d = dominio_de_oferta(u"chef" + u"qualquer")
        escrever(self.base, "tests/test_x.py", u'URL = "https://%s/p"' % d)
        self.so_uma(check_kit.conf_dado_de_oferta, d)

    def test_host_nu_sem_esquema_tambem_e_visto(self):
        u"""E assim que host aparece em teste: string nua, sem http:// na frente."""
        d = dominio_de_oferta()
        escrever(self.base, "tests/test_x.py", u'DOM = "%s"' % d)
        self.so_uma(check_kit.conf_dado_de_oferta, d)

    def test_sufixo_publico_composto_nao_esconde_o_nome(self):
        u"""Em `<nome>.pages.dev` o nome do negocio e o PRIMEIRO rotulo, nao o registravel."""
        d = u"%s.pages.dev" % (u"atelie" + u"comprido")
        escrever(self.base, "tests/test_x.py", u'DOM = "%s"' % d)
        self.so_uma(check_kit.conf_dado_de_oferta, d)

    def test_rotulo_curto_de_rascunho_passa(self):
        u"""Nenhum rotulo de 3 ou 4 letras identifica negocio: e o talao de rascunho do teste."""
        escrever(self.base, "tests/test_x.py", u'A = "vet.site"\nB = "ex.com"\nC = "boi.online"')
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_oferta))

    def test_caminho_de_arquivo_nao_e_dominio(self):
        u"""`marca@2x.png` tem forma de e-mail e `logo.min.css` de dominio: nao sao."""
        escrever(self.base, "tests/test_x.py", u'A = "marca@2x.png"\nB = "painel/logo.min.css"')
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_oferta))

    def test_email_de_pessoa_reprova_e_de_ficcao_passa(self):
        e = email_de_pessoa()
        escrever(self.base, "tests/dados/x.json", u'{"autor": "%s"}' % e)
        self.so_uma(check_kit.conf_dado_de_oferta, e.split("@")[1])
        escrever(self.base, "tests/dados/x.json", u'{"autor": "vendedor@exemplo.com"}')
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_oferta))

    def test_id_de_gateway_real_reprova(self):
        u"""UUID e ObjectId sao opacos; ficcao nao tem razao nenhuma de ser opaca."""
        escrever(self.base, "tests/dados/x.json", u'{"product": "%s"}' % uuid_real())
        self.so_uma(check_kit.conf_dado_de_oferta, uuid_real())
        escrever(self.base, "tests/dados/x.json", u'{"id": "%s"}' % objectid_real())
        self.so_uma(check_kit.conf_dado_de_oferta, objectid_real())

    def test_id_que_se_le_como_placeholder_passa(self):
        escrever(self.base, "tests/dados/x.json",
                 u'{"a": "11111111-1111-4111-8111-111111111111",'
                 u' "b": "aaaa1111-2222-3333-4444-555566667777",'
                 u' "c": "aaaaaaaaaaaaaaaaaaaa0001"}')
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_oferta))

    def test_hash_de_conteudo_nao_e_id_de_gateway(self):
        u"""md5 (32) e sha1 (40) sao conta sobre o proprio teste, nao id de produto de ninguem."""
        md5 = objectid_real() + u"1f2e3d4c"
        sha1 = md5 + u"5b6a7988"
        escrever(self.base, "tests/test_x.py", u'OURO = "%s"\nSHA = "%s"' % (md5, sha1))
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_oferta))

    def test_preco_de_oferta_real_ao_lado_da_chave_reprova(self):
        escrever(self.base, "tests/dados/x.json",
                 u'{"price": %s, "orderbump_price": %s}' % (preco_de_oferta(), u"%d.%d" % (12, 99)))
        f = self.falhas(check_kit.conf_dado_de_oferta)
        self.assertEqual(2, len(f), f)
        escrever(self.base, "tests/dados/x.json", u'{"price": 17.00, "orderbump_price": 12}')
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_oferta))

    def test_numero_com_centavos_longe_de_chave_de_preco_nao_e_preco(self):
        u"""Duracao, opacidade e porcentagem tambem tem centavos: a regra olha a chave do schema."""
        escrever(self.base, "tests/dados/x.json",
                 u'{"duracao": 74.32, "opacidade": 0.9, "texto": "custava R$ 9,90"}')
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_oferta))

    def test_fixture_que_se_declara_captura_reprova(self):
        escrever(self.base, "tests/dados/p.html", u"<!-- %s -->\n<html></html>" % frase_de_captura())
        self.so_uma(check_kit.conf_dado_de_oferta, u"captura de material real")

    def test_fixture_que_se_declara_inventada_passa(self):
        escrever(self.base, "tests/dados/p.html",
                 u"<!-- payload sintetico no formato do gateway, inventado para o teste -->\n<html></html>")
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_oferta))

    def test_modulo_garimpo_citado_em_prosa_nao_e_captura(self):
        u"""`garimpo/fonte_meta.py` e o modulo do kit; so o caminho COM DATA e lote do dono."""
        escrever(self.base, "tests/test_x.py", u"# derivado pelo garimpo/fonte_meta.py\n")
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_oferta))

    def test_a_conferencia_nao_olha_fora_de_tests(self):
        u"""O codigo de producao FALA com o gateway: e a conferencia 1 que cuida dele, nao esta."""
        escrever(self.base, "construcao/x.py", u'A = "https://%s"' % dominio_de_oferta())
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_oferta))


# ------------------------------------------------------------------ 10. isencoes
class TestIsencoesVivas(ArvoreDeMentira):
    def test_isencao_de_arquivo_que_nao_cita_nada_reprova(self):
        u"""Era o caso do tests/test_regras_pagina.py: isento e sem citar nada, buraco de graca."""
        escrever(self.base, "tests/test_mudo.py", u"print(1)\n")
        antes = check_kit.GUARDAS
        check_kit.GUARDAS = {"tests/test_mudo.py": u"motivo qualquer"}
        try:
            self.so_uma(check_kit.conf_isencoes_vivas, u"não serve para nada")
        finally:
            check_kit.GUARDAS = antes

    def test_isencao_de_arquivo_que_nao_existe_reprova(self):
        antes = check_kit.GUARDAS
        check_kit.GUARDAS = {"tests/sumiu.py": u"motivo"}
        try:
            self.so_uma(check_kit.conf_isencoes_vivas, u"que não existe mais")
        finally:
            check_kit.GUARDAS = antes

    def test_isencao_sem_motivo_escrito_reprova(self):
        escrever(self.base, "tests/test_x.py", u"MARCA = %r\n" % palavra_proibida())
        antes = check_kit.GUARDAS
        check_kit.GUARDAS = {"tests/test_x.py": u"  "}
        try:
            self.so_uma(check_kit.conf_isencoes_vivas, u"sem motivo escrito")
        finally:
            check_kit.GUARDAS = antes

    def test_isencao_de_arquivo_de_dado_reprova(self):
        u"""Dado nunca precisa citar a palavra proibida: isenta-lo e esconder vazamento."""
        escrever(self.base, "tests/dados/x.json", u'{"a": "%s"}' % palavra_proibida())
        antes = check_kit.GUARDAS
        check_kit.GUARDAS = {"tests/dados/x.json": u"motivo"}
        try:
            self.so_uma(check_kit.conf_isencoes_vivas, u"arquivo de DADO")
        finally:
            check_kit.GUARDAS = antes

    def test_o_kit_de_verdade_tem_uma_isencao_so_e_ela_e_necessaria(self):
        u"""Esta roda contra o kit DE VERDADE, porque e o estado dele que importa."""
        check_kit.RAIZ = RAIZ_KIT
        self.assertEqual(["check_kit.py"], sorted(check_kit.GUARDAS))
        self.assertEqual([], self.falhas(check_kit.conf_isencoes_vivas))


# ------------------------------------------------------------------ 3. residuo x dado de operacao
class TestResiduoDeInstalacao(ArvoreDeMentira):
    u"""Seguir o INSTALAR.md nao pode fazer a conferencia documentada reprovar.

    O proprio `instalar.sh` copia `painel/dados/_contas.json` do molde e roda `npm install` dentro de
    `coletor/`. Reprovar por causa deles manda quem instalou procurar vazamento onde nao tem. O que
    NAO pode passar e dado de operacao de verdade, e e isso que os testes abaixo separam.
    """

    def molde(self, conteudo=u'{"claude": []}'):
        escrever(self.base, "manutencao/_contas.exemplo.json", conteudo)
        return conteudo

    def test_molde_copiado_pelo_instalador_nao_reprova_na_arvore_instalada(self):
        c = self.molde()
        escrever(self.base, "painel/dados/_contas.json", c)
        escrever(self.base, "coletor/node_modules/x/index.js", u"module.exports=1")
        self.assertEqual("instalacao", check_kit._modo())
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_operacao))

    def test_contas_diferentes_do_molde_reprovam_mesmo_instalado(self):
        u"""Ai nao e molde: e o arquivo de contas de uma operacao de verdade."""
        self.molde()
        escrever(self.base, "painel/dados/_contas.json", u'{"claude": [{"email": "a@b.com"}]}')
        escrever(self.base, "coletor/node_modules/x/index.js", u"module.exports=1")
        self.so_uma(check_kit.conf_dado_de_operacao, u"NÃO é o molde")

    def test_lote_de_garimpo_em_painel_dados_reprova_mesmo_instalado(self):
        c = self.molde()
        escrever(self.base, "painel/dados/_contas.json", c)
        escrever(self.base, "painel/dados/2026-11-20.json", u'{"ofertas": []}')
        escrever(self.base, "coletor/node_modules/x/index.js", u"module.exports=1")
        f = self.so_uma(check_kit.conf_dado_de_operacao, u"painel/dados/2026-11-20.json")
        self.assertTrue(any(u"não são resíduo" in x for x in f), f)

    def test_no_modo_pacote_o_residuo_volta_a_reprovar(self):
        c = self.molde()
        escrever(self.base, "painel/dados/_contas.json", c)
        sys.argv = ["check_kit.py", "--publicar"]
        self.assertEqual("pacote", check_kit._modo())
        self.so_uma(check_kit.conf_dado_de_operacao, u"resíduo de instalação")

    def test_arvore_pristina_nao_e_tomada_por_instalacao(self):
        self.molde()
        self.assertEqual("pacote", check_kit._modo())
        self.assertEqual([], self.falhas(check_kit.conf_dado_de_operacao))

    def test_env_preenchido_na_raiz_reprova_nos_dois_modos(self):
        u"""O instalador poe o env em ~, nunca na raiz: um na raiz e de alguem."""
        escrever(self.base, "coletor/node_modules/x/index.js", u"module.exports=1")
        escrever(self.base, "agentes.env", u"TELEGRAM_TOKEN=123\n")
        self.so_uma(check_kit.conf_dado_de_operacao, u"agentes.env")


# ------------------------------------------------------------------ 11. gitignore
class TestGitignore(ArvoreDeMentira):
    u"""A tolerancia do modo instalacao so e segura porque o .gitignore guarda esses caminhos."""

    def test_falta_de_gitignore_reprova(self):
        self.so_uma(check_kit.conf_gitignore, u".gitignore não existe")

    def test_caminho_de_estado_fora_do_gitignore_reprova(self):
        escrever(self.base, ".gitignore", u"agentes.env\nlogs/\n__pycache__/\n")
        f = self.falhas(check_kit.conf_gitignore)
        self.assertTrue(any("painel/dados/" in x for x in f), f)

    def test_o_gitignore_do_kit_de_verdade_cobre_tudo(self):
        check_kit.RAIZ = RAIZ_KIT
        self.assertEqual([], self.falhas(check_kit.conf_gitignore))


# ------------------------------------------------------------------ 12. fixture carregada em producao
class TestFixtureNaoViajaComoConteudo(ArvoreDeMentira):
    u"""Arquivo de `tests/` carregado pelo codigo de producao deixa de ser teste e passa a ser produto.

    Achado medindo o kit: `painel/editor.py` monta o caminho de `tests/dados/edicao-exemplo.json` e
    o serve como o exemplo do editor. A fixture era julgada pela regua de ficcao de teste e entregue
    como conteudo do painel, e a de conteudo ninguem aplicou nela.
    """

    def test_producao_que_carrega_arquivo_de_tests_reprova(self):
        escrever(self.base, "tests/dados/x.json", u"{}")
        escrever(self.base, "painel/editor.py",
                 u'import os\nP = os.path.join("tests", "dados", "x.json")\n')
        self.so_uma(check_kit.conf_fixture_nao_e_conteudo, u"painel/editor.py")

    def test_caminho_direto_tambem_e_visto(self):
        escrever(self.base, "painel/editor.py", u'P = "tests/dados/x.json"\n')
        self.so_uma(check_kit.conf_fixture_nao_e_conteudo, u"painel/editor.py")

    def test_mencao_de_teste_em_comentario_nao_reprova(self):
        u"""Comentario que diz onde esta a trava e documentacao, nao carregamento."""
        escrever(self.base, "manutencao/limpar.py",
                 u"# Fixado em tests/test_limpar.py.\n"
                 u'u"""a suite compara as duas (tests/test_transicoes.py)."""\n')
        self.assertEqual([], self.falhas(check_kit.conf_fixture_nao_e_conteudo))

    def test_teste_que_carrega_fixture_e_o_uso_normal(self):
        escrever(self.base, "tests/test_x.py", u'P = "tests/dados/x.json"\n')
        self.assertEqual([], self.falhas(check_kit.conf_fixture_nao_e_conteudo))


# ------------------------------------------------------------------ 7. a doc e o pacote batem
class TestSkillsDeclaradas(ArvoreDeMentira):
    u"""A conferencia 7 mudou de dono em 04/12: antes o kit nao trazia skill, e ela so cobrava que
    cada nome estivesse citado no md. Com as 24 skills dentro, a doc passou a MENTIR -- ela afirmava,
    com `ls` e `find` colados, que o pacote vinha sem skill -- e a conferencia passava do mesmo jeito.
    Doc que mente sobre o pacote e pior que doc que falta: quem instalou vai buscar por convite o que
    ja esta no disco dele, e desiste no passo que ele acha travado. Estes testes sao a prova de que
    as tres cobrancas novas pegam."""

    def fluxo(self, nome):
        escrever(self.base, "fluxos/f.json",
                 u'{"passos": [{"prompt": "use skills/%s agora"}]}' % nome)

    def md(self, corpo):
        escrever(self.base, "docs/SKILLS-NECESSARIAS.md", corpo)

    def skill(self, nome):
        escrever(self.base, "skills/%s/SKILL.md" % nome, u"# " + nome + u"\n")

    def test_skill_embarcada_e_nao_documentada_reprova(self):
        u"""(b) Skill que vai no pacote sem estar na lista ninguem sabe que tem: ela e publicada
        sem ter sido lida por ninguem, e foi assim que o kit quase foi ao ar com 24 pastas que a
        doc negava existir."""
        self.fluxo(u"declarada")
        self.skill(u"declarada")
        self.skill(u"clandestina")
        self.md(u"A skill `declarada` faz o passo." + u"\n")
        self.so_uma(check_kit.conf_skills_declaradas, u"skills/clandestina")

    def test_skill_exigida_por_fluxo_e_ausente_sem_aviso_reprova(self):
        u"""(a) O fluxo exige, o pacote nao traz e o md nao diz que ela nao vem: o passo trava e
        quem instalou nao tem onde ler o porque."""
        self.fluxo(u"que-falta")
        self.md(u"A skill `que-falta` monta a tabela." + u"\n")
        self.so_uma(check_kit.conf_skills_declaradas, u"que-falta")

    def test_skill_ausente_mas_avisada_no_md_passa(self):
        u"""O avesso do de cima: ausente, mas a doc diz que e ausente. Isso e informacao, nao
        defeito, e reprovar aqui faria a conferencia exigir que TODA skill viesse no pacote."""
        self.fluxo(u"que-falta")
        self.md(u"A skill `que-falta` monta a tabela, e **não vem** no pacote: "
                u"você escreve a sua." + u"\n")
        self.assertEqual([], self.falhas(check_kit.conf_skills_declaradas))

    def test_doc_que_nega_o_que_esta_no_disco_reprova(self):
        u"""(c) O caso que aconteceu de verdade: 24 pastas em `skills/` e a doc dizendo o contrario."""
        self.fluxo(u"declarada")
        self.skill(u"declarada")
        self.md(u"A skill `declarada` faz o passo." + u"\n\n"
                u"## Nenhuma skill vem no pacote" + u"\n")
        self.so_uma(check_kit.conf_skills_declaradas, u"mente sobre o pacote")

    def test_readme_que_nega_tambem_reprova(self):
        u"""A mentira valia nos TRES arquivos que o amigo le: a lista, o INSTALAR e o README."""
        self.fluxo(u"declarada")
        self.skill(u"declarada")
        self.md(u"A skill `declarada` faz o passo." + u"\n")
        escrever(self.base, "README.md", u"**O kit não traz skill nenhuma.**" + u"\n")
        self.so_uma(check_kit.conf_skills_declaradas, u"README.md")

    def test_doc_coerente_com_o_disco_passa(self):
        self.fluxo(u"declarada")
        self.skill(u"declarada")
        self.md(u"A skill `declarada` vem em `skills/declarada`, e o instalar.sh a liga." + u"\n")
        escrever(self.base, "README.md", u"O método vem no pacote, em `skills/`." + u"\n")
        self.assertEqual([], self.falhas(check_kit.conf_skills_declaradas))


# ------------------------------------------------------------------ 5. o env dentro de skills/
class TestEnvDasSkills(ArvoreDeMentira):
    u"""A conferencia 5 cobra que toda variavel que o codigo le esteja no molde do env. Dentro de
    `skills/` a regra e outra, e esta escrita no `check_kit.py`: script de skill e PROGRAMA que o
    agente roda, e as variaveis dele sao afinacao da propria skill -- declarar as 12 no molde do
    MOTOR faria `motor/config.py` injetar string vazia e estourar no import. Trocar o escopo sem
    por regra no lugar seria afrouxar; a regra e "ou esta no molde, ou a leitura tem saida na
    mesma linha". Estes testes provam os dois lados dela."""

    def molde(self, corpo=u""):
        escrever(self.base, "agentes.env.exemplo", corpo)

    def test_leitura_de_skill_sem_padrao_nem_alternativa_reprova(self):
        self.molde()
        escrever(self.base, "skills/x/scripts/a.py",
                 u"import os" + u"\n" + u'V = os.environ.get("AFINACAO_X")' + u"\n")
        self.so_uma(check_kit.conf_env_completo, u"AFINACAO_X")

    def test_leitura_de_skill_com_padrao_passa(self):
        self.molde()
        escrever(self.base, "skills/x/scripts/a.py",
                 u"import os" + u"\n" + u'V = os.environ.get("AFINACAO_X", "3")' + u"\n")
        self.assertEqual([], self.falhas(check_kit.conf_env_completo))

    def test_leitura_de_skill_com_alternativa_na_linha_passa(self):
        self.molde()
        escrever(self.base, "skills/x/scripts/a.py",
                 u"import os" + u"\n" + u'V = os.environ.get("AFINACAO_X") or "/padrao"' + u"\n")
        self.assertEqual([], self.falhas(check_kit.conf_env_completo))

    def test_no_motor_a_regra_estrita_continua(self):
        u"""Fora de `skills/` o padrao na linha NAO salva: o molde tem de declarar, porque e o
        molde que quem instalou preenche."""
        self.molde()
        escrever(self.base, "motor/x.py",
                 u"import os" + u"\n" + u'V = os.environ.get("MOTOR_X", "3")' + u"\n")
        self.so_uma(check_kit.conf_env_completo, u"MOTOR_X")


# ------------------------------------------------------------------ 13. acervo dentro de skills/
class TestAcervoEmSkills(ArvoreDeMentira):
    u"""A conferencia 13, caso a caso, com o vazamento que cada forma representa.

    Por que ela existe: em 04/12 as 24 skills de metodo entraram no pacote, e um auditor humano achou
    DOZE blocos de acervo da operacao dentro delas que nem a varredura de PALAVRA (conferencia 1) nem
    a de `tests/` (conferencia 9) pegavam. Consertar os doze era metade do trabalho: a proxima skill
    que alguem acrescentasse vazaria do mesmo jeito, em silencio.

    A regra destes testes e a mesma do resto do arquivo: nada aqui mede o kit de verdade, cada teste
    monta a arvore de mentira, e nenhuma forma proibida esta ESCRITA (ela e montada em tempo de
    execucao). Cada forma tem um teste que REPROVA o material com a forma e um que PASSA no metodo
    legitimo que se parece com ela -- e o segundo e tao importante quanto o primeiro, porque as tres
    primeiras versoes da regra (e) reprovavam metodo legitimo e tiveram de ser refeitas."""

    def skill(self, nome, corpo):
        escrever(self.base, "skills/x/%s" % nome, corpo)

    def falhas_de(self, nome, corpo):
        self.skill(nome, corpo)
        return self.falhas(check_kit.conf_acervo_em_skills)

    # ---------------------------------------------------------------- (a) caminho de maquina
    def test_caminho_na_pasta_de_usuario_do_windows_reprova(self):
        caminho = "C:" + chr(92) + "Users" + chr(92) + "Alguem Qualquer" + chr(92) + "Downloads"
        f = self.falhas_de("SKILL.md", u"A raiz do acervo: `%s`" % caminho)
        self.assertTrue(any(u"pasta de usuario" in x for x in f), f)

    def test_disco_de_windows_montado_no_wsl_reprova(self):
        f = self.falhas_de("SKILL.md", u"Rode em /mnt/d/trabalho/pacote")
        self.assertTrue(any(u"montado no WSL" in x for x in f), f)

    def test_caminho_do_proprio_kit_passa(self):
        u"""`$OFERTAS_DIR` e `~/` sao o caminho que o kit mesmo usa: metodo, nao maquina de ninguem."""
        f = self.falhas_de("SKILL.md", u"A raiz: `$OFERTAS_DIR/ARSENAL`, e o cache em `~/.cache`.")
        self.assertEqual([], f)

    # ---------------------------------------------------------------- (b) slug de oferta
    def test_slug_de_oferta_numerada_reprova(self):
        u"""Numero de ordem na carteira + nome da oferta + sufixo de pais: e a forma do log de
        producao, e a LISTA desses slugs e o catalogo de nichos de quem produziu."""
        f = self.falhas_de("references/log.md",
                           u"Feito em `02-atlas-visual-de-alguma-coisa-latam-fr`.")
        self.assertTrue(any(u"slug(s) de oferta de producao" in x for x in f), f)

    def test_slug_sem_sufixo_de_idioma_passa(self):
        u"""Nome de pasta de exemplo sem o sufixo de pais nao e log de producao."""
        f = self.falhas_de("references/log.md", u"A pasta `exemplo-de-entregavel` serve de molde.")
        self.assertEqual([], f)

    # ---------------------------------------------------------------- (c) id de gateway
    def test_codigo_de_oferta_no_link_do_checkout_reprova(self):
        f = self.falhas_de("SKILL.md", u"Link: https://pay.exemplo.com/x?off=%s" % (u"k7y2bq9t"))
        self.assertTrue(any(u"codigo de oferta" in x for x in f), f)

    def test_id_que_se_le_como_placeholder_passa(self):
        u"""Num exemplo o id tem de SE LER como placeholder: repeticao ou sequencia."""
        f = self.falhas_de("SKILL.md", u"Link: https://pay.exemplo.com/x?off=%s" % (u"aaaa1111"))
        self.assertEqual([], f)

    def test_objectid_de_24_hex_reprova(self):
        u"""O id e GERADO com entropia de verdade, nunca escrito: escrito, ele mesmo seria o
        vazamento que esta conferencia persegue (regra 2 do cabecalho deste arquivo)."""
        ident = hashlib.sha1(b"pixel-de-mentira").hexdigest()[:24]
        self.assertFalse(check_kit._id_sintetico(ident), u"o id gerado tem de ter entropia")
        f = self.falhas_de("INDEX.md", u"Pixel: %s" % ident)
        self.assertTrue(any(u"ObjectId" in x for x in f), f)

    # ---------------------------------------------------------------- (d) tamanho da maquina
    def test_disco_medido_de_uma_maquina_reprova(self):
        f = self.falhas_de("scripts/a.py",
                           u'u"""O disco e de 154 GB com 31 GB livres (81% usado)."""')
        self.assertTrue(any(u"tamanho de disco" in x for x in f), f)

    def test_contagem_da_carteira_de_quem_escreveu_reprova(self):
        f = self.falhas_de("scripts/a.py", u'u"""Guardar isso para os 113 criativos da carteira."""')
        self.assertTrue(any(u"tamanho da carteira" in x for x in f), f)

    def test_a_conta_que_explica_o_teto_passa(self):
        u"""Metodo TAMBEM fala em GB e em quantidade, mas numa conta derivada. Acusar esta linha
        seria proibir a skill de explicar o proprio padrao -- e foi o que a primeira versao da
        regra (d) fez, com a janela de 160 caracteres."""
        f = self.falhas_de("scripts/a.py",
                           u'u"""Com o teto em 8 GB cabem uns 17 criativos (8 / 0,47 GB)."""')
        self.assertEqual([], f)

    # ---------------------------------------------------------------- (e) atribuicao
    def test_depoimento_assinado_com_nome_reprova(self):
        nome = u"%s %s" % (u"Marcela", u"Taborda")
        f = self.falhas_de("references/exemplo.md", u"“Funcionou.”" + chr(10) + u"— " + nome)
        self.assertTrue(any(u"assina" in x for x in f), f)

    def test_arquivo_que_declara_o_exemplo_como_ficticio_passa(self):
        u"""O conserto certo e DIZER que o personagem e inventado, nao esconder o nome. Por isso a
        regra se desliga aqui -- e isso nao e escape: um arquivo que declara a ficcao assumiu a
        responsabilidade por ela, e e o que se cobra de um exemplo de metodo."""
        nome = u"%s %s" % (u"Marcela", u"Taborda")
        f = self.falhas_de("references/exemplo.md",
                           u"Personagem FICTICIA, inventada para o exemplo." + chr(10) +
                           u"“Funcionou.”" + chr(10) + u"— " + nome)
        self.assertEqual([], f)

    def test_titulo_em_caixa_alta_nao_e_nome_de_pessoa(self):
        u"""A regra (e) foi refeita TRES vezes por causa disto. Nome de pessoa nao tem forma que o
        separe de um nome proprio composto, entao o que ficou foi so a ASSINATURA. Este teste e a
        trava: titulo em Title Case, lista de campos de tabela e nome de plano NAO reprovam."""
        f = self.falhas_de("SKILL.md",
                           u"## Arsenal de Mockups" + chr(10) +
                           u"Campos: Dor Principal, Desejo Principal, Pensamento Interno." + chr(10) +
                           u"Planos: Pack Complet / Pack Essentiel." + chr(10) +
                           u"Use o depoimento da pagina como prova social.")
        self.assertEqual([], f)

    # ---------------------------------------------------------------- (f) host de midia
    def test_host_de_entrega_de_midia_reprova(self):
        host = u"%s-checkout.%s.com.br" % (u"cdn", u"algumgateway")
        f = self.falhas_de("references/exemplo.md", u"A capa fica em https://%s/p/1.png" % host)
        self.assertTrue(any(u"entrega de midia" in x for x in f), f)

    def test_fonte_publica_de_pesquisa_passa(self):
        u"""Em `skills/` o metodo PRECISA citar fonte publica: um portal de governo, um forum, um
        site de video. Proibir isso seria proibir o metodo -- e foi o que a primeira versao da
        regra (f) fez, por copiar a regra de `tests/`, onde tudo e ficcao."""
        # os hosts sao MONTADOS, e nao escritos, pela regra 2 do cabecalho deste arquivo
        forum = u"%s.%s" % (u"umforum", u"com")
        video = u"www.%s.%s" % (u"umsitedevideo", u"com")
        orgao = u"%s.%s.%s" % (u"portal", u"umorgao", u"gov")
        f = self.falhas_de("references/fontes.md",
                           u"Procure em %s, em %s e no %s." % (forum, video, orgao))
        self.assertEqual([], f)

    # ---------------------------------------------------------------- escopo
    def test_tests_nao_entra_nesta_conferencia(self):
        u"""`tests/` tem a conferencia 9, que e MAIS severa. Duas conferencias na mesma arvore so
        fariam o mesmo achado aparecer duas vezes."""
        # um arquivo FORA de `tests/` tambem, senao a varredura fica vazia e o PISO dispara --
        # e o que este teste mede e o escopo, nao o piso.
        escrever(self.base, "skills/x/SKILL.md", u"metodo limpo" + chr(10))
        escrever(self.base, "tests/dados/x.md", u"Veja /mnt/d/trabalho/pacote")
        self.assertEqual([], self.falhas(check_kit.conf_acervo_em_skills))


# --------------------------------------------------- 14. o que o codigo procura em SKILLS_DIR
class TestSkillsDirResolve(ArvoreDeMentira):
    u"""A conferencia 14 nasceu do unico defeito que um juiz de fora achou e que nao era vazamento:
    era o kit NAO FUNCIONAR. O instalador ligava as skills em `~/.claude/skills`, que e onde a CLI
    procura, e `SKILLS_DIR` vinha com `~/skills` no molde do ambiente e no padrao do
    `motor/config.py`. Cada arquivo sozinho estava certo e nada no pacote comparava um com o outro.

    O efeito era o pior tipo de falha: a CLI ACHAVA a skill (o link estava la) e o motor NAO achava
    o script dela -- `RODAR_CODEX` apontava para um arquivo inexistente, e todo passo de imagem
    morria com "can't open file", duas fases depois do passo que o operador estava olhando."""

    def molde(self, valor):
        escrever(self.base, "agentes.env.exemplo", u"SKILLS_DIR=" + valor + chr(10))

    def config(self, *pedacos):
        corpo = u'SKILLS_DIR = os.environ.get("SKILLS_DIR") or os.path.join(HOME, %s)' % (
            u", ".join(u'"%s"' % x for x in pedacos))
        escrever(self.base, "motor/config.py", u"import os" + chr(10) + corpo + chr(10))

    def contas(self, caminho):
        escrever(self.base, "manutencao/_contas.exemplo.json",
                 u'{"claude": [{"id": "a", "dir": "%s"}]}' % caminho)
        escrever(self.base, "instalar.sh",
                 u'#!/bin/bash' + chr(10) + u'_alvo="$_cd/skills/$_n"' + chr(10))

    def skill(self, *partes):
        escrever(self.base, "skills/" + "/".join(partes), u"x")

    # ---------------------------------------------------------------- (a) os tres concordam
    def test_molde_e_codigo_apontando_para_lugares_diferentes_reprova(self):
        u"""O defeito de verdade, reproduzido: o molde num lugar, o codigo e o instalador noutro."""
        self.skill(u"uma", u"SKILL.md")
        self.molde(u"/home/agentes/skills")
        self.config(u".claude", u"skills")
        self.contas(u"/home/agentes/.claude")
        self.so_uma(check_kit.conf_skills_dir_resolve, u"lugares DIFERENTES")

    def test_os_tres_no_mesmo_lugar_passa(self):
        self.skill(u"uma", u"SKILL.md")
        self.molde(u"/home/agentes/.claude/skills")
        self.config(u".claude", u"skills")
        self.contas(u"/home/agentes/.claude")
        self.assertEqual([], self.falhas(check_kit.conf_skills_dir_resolve))

    # ---------------------------------------------------------------- (b) o caminho existe
    def test_caminho_que_o_codigo_monta_e_nao_existe_no_pacote_reprova(self):
        u"""E o caso do `RODAR_CODEX`: o motor monta o caminho e o arquivo nao esta no pacote."""
        self.skill(u"pacote-codex", u"SKILL.md")
        self.molde(u"/home/agentes/.claude/skills")
        self.config(u".claude", u"skills")
        self.contas(u"/home/agentes/.claude")
        escrever(self.base, "motor/codex_cli.py",
                 u"import os" + chr(10) + u"from motor import config" + chr(10) +
                 u'RODAR = os.path.join(config.SKILLS_DIR, "pacote-codex", "scripts", "rodar.py")' + chr(10))
        self.so_uma(check_kit.conf_skills_dir_resolve, u"rodar.py")

    def test_caminho_que_existe_no_pacote_passa(self):
        self.skill(u"pacote-codex", u"scripts", u"rodar.py")
        self.molde(u"/home/agentes/.claude/skills")
        self.config(u".claude", u"skills")
        self.contas(u"/home/agentes/.claude")
        escrever(self.base, "motor/codex_cli.py",
                 u"import os" + chr(10) + u"from motor import config" + chr(10) +
                 u'RODAR = os.path.join(config.SKILLS_DIR, "pacote-codex", "scripts", "rodar.py")' + chr(10))
        self.assertEqual([], self.falhas(check_kit.conf_skills_dir_resolve))

    def test_caminho_ausente_mas_guardado_pelo_codigo_passa(self):
        u"""A outra metade da regra, e ela existe de verdade: `painel/estilos.py` monta o
        `catalogo.md` do arsenal, que NAO vem no pacote de proposito (e o catalogo do acervo, que a
        FASE A da skill cria), e guarda a ausencia com `os.path.exists` antes de ler. Ali o passo
        nao morre: a tela so fica sem as descricoes. Exigir o arquivo seria exigir o conteudo
        dentro do pacote, que e justamente o que o dono decidiu tirar."""
        self.skill(u"arsenal-de-mockups", u"SKILL.md")
        self.molde(u"/home/agentes/.claude/skills")
        self.config(u".claude", u"skills")
        self.contas(u"/home/agentes/.claude")
        escrever(self.base, "painel/estilos.py",
                 u"import os" + chr(10) + u"from motor import config" + chr(10) +
                 u'CATALOGO = os.path.join(config.SKILLS_DIR, "arsenal-de-mockups", "catalogo.md")' + chr(10) +
                 u"def ler():" + chr(10) +
                 u"    if not os.path.exists(CATALOGO): return {}" + chr(10))
        self.assertEqual([], self.falhas(check_kit.conf_skills_dir_resolve))

    def test_pasta_de_conteudo_ausente_SEM_GUARDA_reprova(self):
        u"""Pasta de conteudo nasce vazia de proposito, entao a EXISTENCIA e dispensada -- mas a
        SAIDA nao. A versao anterior desta regra dispensava as duas, e com isso
        `construcao/estilo.py` fazia `os.listdir` numa pasta que nao existe e estourava num kit
        zerado. A regra desta conferencia e "existe OU tem saida": a excecao so pode perdoar a
        primeira metade, e foi um juiz de fora que mostrou que ela perdoava as duas."""
        self.skill(u"paginas-de-vendas", u"SKILL.md")
        self.molde(u"/home/agentes/.claude/skills")
        self.config(u".claude", u"skills")
        self.contas(u"/home/agentes/.claude")
        escrever(self.base, "construcao/x.py",
                 u"import os" + chr(10) + u"from motor import config" + chr(10) +
                 u'T = os.path.join(config.SKILLS_DIR, "paginas-de-vendas", "templates")' + chr(10) +
                 u"def listar():" + chr(10) +
                 u"    return os.listdir(T)" + chr(10))
        self.so_uma(check_kit.conf_skills_dir_resolve, u"nao guarda a ausencia")

    def test_pasta_de_conteudo_ausente_COM_GUARDA_passa(self):
        self.skill(u"paginas-de-vendas", u"SKILL.md")
        self.molde(u"/home/agentes/.claude/skills")
        self.config(u".claude", u"skills")
        self.contas(u"/home/agentes/.claude")
        escrever(self.base, "construcao/x.py",
                 u"import os" + chr(10) + u"from motor import config" + chr(10) +
                 u'T = os.path.join(config.SKILLS_DIR, "paginas-de-vendas", "templates")' + chr(10) +
                 u"def listar():" + chr(10) +
                 u"    if not os.path.isdir(T): return []" + chr(10) +
                 u"    return os.listdir(T)" + chr(10))
        self.assertEqual([], self.falhas(check_kit.conf_skills_dir_resolve))

    def test_guarda_sobre_caminho_derivado_da_constante_passa(self):
        u"""`construcao/app_upsell.py` monta `TEMPLATES` e guarda `os.path.join(TEMPLATES, nome)`:
        a saida existe e e a certa, so nao esta sobre o nome original. Exigir a guarda no nome
        exato poria falha falsa no lugar de defeito, que e o pior resultado de uma conferencia."""
        self.skill(u"apps", u"SKILL.md")
        self.molde(u"/home/agentes/.claude/skills")
        self.config(u".claude", u"skills")
        self.contas(u"/home/agentes/.claude")
        escrever(self.base, "construcao/x.py",
                 u"import os" + chr(10) + u"from motor import config" + chr(10) +
                 u'TEMPLATES = os.path.join(config.SKILLS_DIR, "apps", "templates")' + chr(10) +
                 u"def criar(nome):" + chr(10) +
                 u"    alvo = os.path.join(TEMPLATES, nome)" + chr(10) +
                 u"    if not os.path.isdir(alvo): return False" + chr(10))
        self.assertEqual([], self.falhas(check_kit.conf_skills_dir_resolve))

    def test_kit_sem_skills_embarcadas_nao_e_assunto_desta_conferencia(self):
        u"""Sem `skills/` quem cobra e a conferencia 7, que sabe distinguir skill que nao vem de
        skill que falta. Reprovar aqui tambem so duplicaria o achado."""
        self.molde(u"/home/agentes/.claude/skills")
        self.config(u".claude", u"skills")
        self.assertEqual([], self.falhas(check_kit.conf_skills_dir_resolve))


# --------------------------------- 16. o endereco do pacote do arsenal sai do indice
class TestEnderecoDoPacote(ArvoreDeMentira):
    u"""O material do arsenal mudou de endereco DUAS vezes num unico dia: de um Release `v1` para um
    `v2`, e depois para o proprio dominio do site, com o `base_url` do indice vazio. Toda URL de
    pacote escrita a mao teria quebrado nas duas vezes, apontando para 404 sem aviso nenhum -- e
    quem instalou so descobriria no passo que precisa do template. A segunda razao e independente e
    aponta para a mesma solucao: o endereco de armazenamento carrega o nome de quem publica, e esse
    nome esta na lista PROIBIDO justamente para nao viajar no pacote."""

    def arquivo(self, corpo):
        escrever(self.base, "docs/como-baixar.md", corpo)
        return self.falhas(check_kit.conf_endereco_do_pacote)

    def test_caminho_de_release_reprova(self):
        # montado, nunca escrito (regra 2 do cabecalho deste arquivo): escrito, ele mesmo
        # seria o literal que esta conferencia persegue -- e ela me pegou quando eu escrevi
        meio = u"%s/%s/v1" % (u"releases", u"down" + u"load")
        f = self.arquivo(u"Baixe em %s" % _url_de_pacote(meio))
        self.assertTrue(any(u"caminho de release" in x for x in f), f)

    def test_url_que_termina_no_arquivo_reprova(self):
        f = self.arquivo(u"Baixe em %s e descompacte" % _url_de_pacote(u"pacotes"))
        self.assertTrue(any(u"termina no proprio arquivo" in x for x in f), f)

    def test_nomear_o_site_e_o_indice_passa(self):
        u"""O kit PRECISA nomear o site e o `index.json`: e de la que tudo sai. O que ele nao pode
        ter e o endereco de um PACOTE, e essa e exatamente a diferenca que o contrato mantem."""
        f = self.arquivo(u"Leia https://exemplo.com/index.json e monte a URL com o base_url de la.")
        self.assertEqual([], f)

    def test_nome_de_arquivo_sem_url_passa(self):
        u"""O `arquivo` de cada pacote aparece no indice e pode ser citado: sozinho ele nao e
        endereco de nada."""
        f = self.arquivo(u"O campo `arquivo` traz `paginas-de-vendas%s`; a URL vem do base_url."
                         % (u"." + u"zip"))
        self.assertEqual([], f)


class TestAutodeclaracaoDeCaptura(ArvoreDeMentira):
    u"""A regra (e) da conferencia 9: arquivo que diz de si mesmo que e captura de material do dono
    entrega o vazamento pela propria procedencia.

    Ela ja errou dos dois lados, e os testes abaixo sao as duas correcoes:

      1. ERRAVA POR FLEXAO. O padrao exigia o verbo no singular e a preposicao solta, e o arquivo
         vazado usava plural e contracao. Uma letra a mais e a declaracao passava batido -- foi
         assim que seis fixtures que se declaram material do dono atravessaram tres varreduras.
         Padrao de forma que depende da flexao da palavra nao e forma, e meia-regra.
      2. ERRAVA POR EXCESSO, depois de alargado. Passou a acusar um teste que dizia de onde os
         valores de ouro dele tinham sido tirados: de um MODULO DESTE KIT. Isso e procedencia
         honesta de um numero, e reprovar ali seria proibir o teste de dizer de onde o valor veio.
         O que denuncia material de alguem e a vizinhanca -- a palavra que afirma que o material e
         de verdade, ou o caminho do garimpo, que por si so ja e dado do dono.

    E a frase-gatilho de cada caso e MONTADA em `_declaracao()`, nunca escrita: escrita, este
    arquivo seria ele mesmo o vazamento que a regra persegue, e precisaria de isencao no GUARDAS --
    que e a cegueira que a conferencia 9 veio consertar. A conferencia pegou este arquivo quando a
    primeira versao da trava escreveu a frase; o conserto foi montar, nao isentar."""

    @staticmethod
    def _declaracao(flexao):
        u"""A declaracao de procedencia, montada pedaco a pedaco."""
        verbo = {u"plural": u"apar" + u"ados", u"singular": u"trecho"}[flexao]
        if flexao == u"plural":
            return u"As fixtures sao trechos %s %s documentos %s." % (verbo, u"d" + u"os", u"re" + u"ais")
        return u"Esta fixture e um %s %s do checkout." % (verbo, u"re" + u"al")

    def arquivo(self, corpo):
        escrever(self.base, "tests/test_x.py", corpo)
        return self.falhas(check_kit.conf_dado_de_oferta)

    def test_declaracao_no_plural_e_com_contracao_reprova(self):
        f = self.arquivo(u'u"""%s"""' % self._declaracao(u"plural") + chr(10))
        self.assertTrue(any(u"captura de material real" in x for x in f), f)

    def test_declaracao_no_singular_continua_reprovando(self):
        f = self.arquivo(u'u"""%s"""' % self._declaracao(u"singular") + chr(10))
        self.assertTrue(any(u"captura de material real" in x for x in f), f)

    def test_procedencia_de_codigo_do_proprio_kit_passa(self):
        u"""Dizer de onde um valor de ouro veio e honestidade, nao vazamento."""
        corpo = u"Os golden foram %s %s compor.py por um script." % (u"captur" + u"ados", u"d" + u"o")
        f = self.arquivo(u'u"""%s"""' % corpo + chr(10))
        self.assertEqual([], f)

    def test_caminho_do_garimpo_reprova_sozinho(self):
        u"""O caminho do garimpo e dado do dono por si so, sem precisar da palavra `real`."""
        caminho = u"%s/%s" % (u"GARIMPO", u"2026-11-18")
        corpo = u"%s %s %s." % (u"Apar" + u"ado", u"d" + u"o", caminho)
        f = self.arquivo(u'u"""%s"""' % corpo + chr(10))
        self.assertTrue(any(u"captura de material real" in x for x in f), f)


class TestPisoDasConferencias(ArvoreDeMentira):
    u"""Conferente que nao acha nada tem de REPROVAR, nao passar.

    Aconteceu de verdade, e tres vezes nesta historia um contador zerado se disfarcou de verde. O
    caso que originou estes testes: a conferencia 7 reconhecia skill citada por nome nu com um
    regex que estava MORTO (`\\\\s` numa raw string, dois backslashes onde devia haver um). Ela
    enxergava 0 de 20 skills e saia `ok` -- tirar `validador-checklist-100k` do pacote nao
    reprovava nada, que e o oposto do que ela existe para fazer.

    O problema de fundo e que contador zerado e INDISTINGUIVEL de arvore limpa: quem le o `ok` nao
    tem como saber qual dos dois esta vendo. Entao, onde existe um minimo que sempre deve aparecer
    numa arvore sadia, a conferencia passa a cobrar esse minimo de si mesma."""

    def test_reconhecimento_quebrado_reprova_em_vez_de_passar(self):
        u"""Fluxo que cita skill, skill no pacote, e a conferencia enxergando zero: isso nao
        acontece numa arvore sadia, entao o defeito esta nela, e ela tem de dizer isso."""
        escrever(self.base, "skills/uma/SKILL.md", u"# uma" + chr(10))
        escrever(self.base, "skills/outra/SKILL.md", u"# outra" + chr(10))
        escrever(self.base, "docs/SKILLS-NECESSARIAS.md", u"As skills `uma` e `outra`." + chr(10))
        # um fluxo que NAO cita nenhuma das duas, de nenhuma das duas formas: e o que a
        # conferencia veria se o reconhecimento dela estivesse quebrado
        escrever(self.base, "fluxos/f.json", u'{"passos": [{"prompt": "faca o passo"}]}')
        self.so_uma(check_kit.conf_skills_declaradas, u"reconhecimento desta confereencia esta")

    def test_arvore_sadia_passa(self):
        u"""O avesso: o fluxo cita, a conferencia reconhece, e nada reprova. Sem este teste o piso
        acima poderia estar reprovando sempre, que seria a falha falsa no lugar do defeito."""
        escrever(self.base, "skills/uma/SKILL.md", u"# uma" + chr(10))
        escrever(self.base, "docs/SKILLS-NECESSARIAS.md", u"A skill `uma` faz o passo." + chr(10))
        escrever(self.base, "fluxos/f.json", u'{"passos": [{"prompt": "Rode a skill uma agora"}]}')
        self.assertEqual([], self.falhas(check_kit.conf_skills_declaradas))

    def test_kit_sem_fluxo_e_sem_skill_nao_dispara_o_piso(self):
        u"""O piso so vale quando ha fluxo E ha skill: sem os dois, zero e a resposta certa."""
        self.assertEqual([], self.falhas(check_kit.conf_skills_declaradas))

    def test_varredura_que_nao_abriu_arquivo_reprova(self):
        u"""Mesmo raciocinio na conferencia de forma: se o filtro de arquivos quebrar -- e ele ja
        quebrou, quando `tests/` passou a ser casado em qualquer nivel --, uma varredura que nao
        abriu arquivo nenhum sai `ok` e mente."""
        f = self.falhas(check_kit.conf_acervo_em_skills)
        self.assertTrue(any(u"nao abriu NENHUM arquivo" in x for x in f), f)


# ------------------------------------------- 2/10. a isencao do GUARDAS vale por LINHA, nao por arquivo
class TestIsencaoPorLinha(ArvoreDeMentira):
    u"""A isencao cobria o ARQUIVO inteiro, e o arquivo tem 78 KB.

    O que isso significava: o unico arquivo do kit que ninguem varria era justamente o conferente.
    Segredo, dominio de oferta real ou marca do dono colados nele passavam, porque ele nao se le.
    Medido antes de trocar: sem isencao nenhuma o arquivo acusa QUATRO linhas, todas na posicao de
    padrao. Buraco de 78 KB para cobrir 4 linhas.

    E na primeira rodada com a isencao estreita ela pegou TRES coisas de dentro do proprio
    conferente -- duas prosas minhas que nomeavam a palavra em vez de descreve-la, e um comentario
    antigo que escrevia o caminho de release por extenso. Nenhuma era vazamento de dado do dono; e
    nenhuma teria sido vista enquanto a isencao fosse do arquivo inteiro.
    """

    def _como_conferente(self, corpo):
        u"""Grava `corpo` no nome que o GUARDAS isenta, e devolve o relativo."""
        rel = sorted(check_kit.GUARDAS)[0]
        escrever(self.base, rel, corpo)
        return rel

    def test_palavra_na_posicao_de_padrao_e_isenta(self):
        u"""Primeiro literal de uma entrada de lista: esta ali como padrao a procurar."""
        pal = palavra_proibida()
        self._como_conferente(u'LISTA = [' + chr(10) + u'    ("%s", u"motivo"),' % pal + chr(10) + u']' + chr(10))
        self.assertEqual([], self.falhas(check_kit.conf_proibido))

    def test_a_mesma_palavra_embrulhada_em_re_compile_tambem_e_isenta(self):
        u"""A outra casca da mesma coisa, e a que escapou na primeira tentativa: ali o que fecha o
        literal e o parentese do `re.compile`, nao a virgula da tupla."""
        pal = palavra_proibida()
        self._como_conferente(u'LISTA = [' + chr(10) + u'    (re.compile(r"%s"), u"motivo"),' % pal + chr(10) + u']' + chr(10))
        self.assertEqual([], self.falhas(check_kit.conf_proibido))

    def test_a_mesma_palavra_em_comentario_NAO_e_isenta(self):
        u"""O coracao do conserto. Mesma palavra, mesmo arquivo, outra posicao: prosa nao e padrao,
        e e em prosa que um vazamento se disfarca de explicacao."""
        pal = palavra_proibida()
        rel = self._como_conferente(u"# isto fala de %s em prosa" % pal + chr(10))
        self.so_uma(check_kit.conf_proibido, rel)

    def test_a_mesma_palavra_em_texto_de_motivo_NAO_e_isenta(self):
        u"""O caso que aconteceu de verdade: eu escrevi as palavras proibidas dentro do texto que
        EXPLICA a isencao. Segundo literal da entrada, nao o primeiro."""
        pal = palavra_proibida()
        rel = self._como_conferente(u'G = {' + chr(10) + u'    "x": u"a lista cita %s",' % pal + chr(10) + u'}' + chr(10))
        self.so_uma(check_kit.conf_proibido, rel)

    def test_isencao_que_cobre_zero_linha_reprova(self):
        u"""O piso da conferencia 10. Se o arquivo isento cita a palavra so em prosa, a isencao nao
        cobre linha nenhuma: ou ela esta morta, ou o reconhecimento quebrou -- e passar nos dois
        casos e o que transforma contador zerado em verde."""
        pal = palavra_proibida()
        self._como_conferente(u"# so em prosa: %s" % pal + chr(10))
        self.so_uma(check_kit.conf_isencoes_vivas, u"cobre LINHA nenhuma")

    def test_arvore_sadia_nao_dispara_o_piso(self):
        u"""O avesso, para o piso acima nao estar reprovando sempre."""
        pal = palavra_proibida()
        self._como_conferente(u'LISTA = [' + chr(10) + u'    ("%s", u"motivo"),' % pal + chr(10) + u']' + chr(10))
        f = self.falhas(check_kit.conf_isencoes_vivas)
        self.assertEqual([], [x for x in f if u"cobre LINHA nenhuma" in x], f)


# ------------------------------------------------- minificado de fornecedor: por FORMA, nao por pasta
class TestMinificadoDeFornecedor(ArvoreDeMentira):
    u"""`painel/estatico` estava na lista de pastas puladas, e pulava 624 KB por causa de UM arquivo
    de fornecedor de 549 KB. Os outros 59 KB eram nossos e nunca tinham sido varridos. Pasta e nome;
    biblioteca minificada e forma."""

    def test_minificado_de_verdade_fica_fora_da_varredura(self):
        pal = palavra_proibida()
        escrever(self.base, "painel/estatico/lib.min.js", u"var a=1;" * 400 + pal + u";" * 400)
        self.assertEqual([], self.falhas(check_kit.conf_proibido))

    def test_arquivo_nosso_com_nome_de_minificado_continua_varrido(self):
        u"""O que impede o apelido de virar esconderijo: o nome nao basta, tem de ser minificado
        mesmo. Linha curta = nosso = varrido."""
        pal = palavra_proibida()
        escrever(self.base, "painel/estatico/nosso.min.js", u"// %s" % pal + chr(10) + u"var a = 1;" + chr(10))
        self.so_uma(check_kit.conf_proibido, u"nosso.min.js")

    def test_arquivo_normal_na_mesma_pasta_e_varrido(self):
        u"""O item que originou isto: `editor.js` morava ao lado da biblioteca e pegava carona na
        pasta pulada."""
        pal = palavra_proibida()
        escrever(self.base, "painel/estatico/editor.js", u"// %s" % pal + chr(10))
        self.so_uma(check_kit.conf_proibido, u"editor.js")


# ------------------------------------- 16. modelo que a propria doc do kit diz que nao e aceito
class TestModeloRecusado(ArvoreDeMentira):
    u"""O `rodar_codex.py` tinha como PADRAO um modelo que o `SKILL.md` da MESMA skill, 100 linhas
    abaixo, diz que a CLI nao aceita. Quem rodasse sem bandeira -- o jeito documentado -- pegava o
    modelo recusado.

    Trocar o padrao seria conserto de uma vez. Por isso a lista de recusados nao esta escrita na
    conferencia: ela e COLHIDA da doc do proprio kit, como `_hosts_do_codigo()` colhe host do
    codigo. Doc e padrao passam a nao poder divergir sem alguem ouvir.
    """

    def test_padrao_que_a_doc_recusa_reprova(self):
        escrever(self.base, "skills/x/SKILL.md",
                 u"A CLI pede `gpt-7.1` e `priority`, que esse CLI nao aceita." + chr(10))
        escrever(self.base, "skills/x/scripts/roda.py",
                 u'MODELO = os.environ.get("CODEX_MODELO", "gpt-7.1")' + chr(10))
        self.so_uma(check_kit.conf_modelo_recusado, u"gpt-7.1")

    def test_exemplo_de_uso_com_modelo_recusado_tambem_reprova(self):
        u"""Nao e so o padrao: um exemplo que manda passar o modelo recusado ensina o erro."""
        escrever(self.base, "skills/x/SKILL.md",
                 u"o `config.toml` pede `gpt-7.1`, que esse CLI nao aceita." + chr(10))
        escrever(self.base, "skills/x/LEIA.md", u"rode: roda.py --modelo gpt-7.1" + chr(10))
        self.so_uma(check_kit.conf_modelo_recusado, u"gpt-7.1")

    def test_modelo_que_a_doc_nao_recusa_passa(self):
        u"""O avesso: sem isto a conferencia poderia estar reprovando todo modelo."""
        escrever(self.base, "skills/x/SKILL.md",
                 u"A CLI pede `gpt-7.1`, que esse CLI nao aceita; use `gpt-7.0`." + chr(10))
        escrever(self.base, "skills/x/scripts/roda.py",
                 u'MODELO = os.environ.get("CODEX_MODELO", "gpt-7.0")' + chr(10))
        self.assertEqual([], self.falhas(check_kit.conf_modelo_recusado))

    def test_doc_fala_de_recusa_mas_colheita_acha_zero_reprova(self):
        u"""O piso, pela quarta vez nesta historia: a frase de recusa existe, e a colheita nao achou
        nome nenhum. Isso nao acontece numa arvore sadia -- o reconhecimento quebrou, e uma
        conferencia que nao acha o que procura tem de REPROVAR."""
        escrever(self.base, "skills/x/SKILL.md",
                 u"o servidor nao aceita esse formato de anexo." + chr(10))
        self.so_uma(check_kit.conf_modelo_recusado, u"achou ZERO nome")

    def test_kit_sem_frase_de_recusa_nao_dispara_o_piso(self):
        escrever(self.base, "skills/x/SKILL.md", u"skill qualquer" + chr(10))
        f = self.falhas(check_kit.conf_modelo_recusado)
        self.assertEqual([], [x for x in f if u"ZERO nome" in x], f)


if __name__ == "__main__":
    unittest.main()
