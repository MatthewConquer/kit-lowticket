# -*- coding: utf-8 -*-
u"""O esqueleto do app, visto do lado do motor dos agentes.

O esqueleto é JavaScript e mora na pasta das skills, mas quem depende dele é o passo do fluxo, que é
Python. Então as garantias que o passo precisa ter antes de rodar o `node` ficam aqui:

- o `motor.js` não toca na tela. É isso que permite rodar os Casos do `motor.md` no `node` e travar
  o passo quando um caso não bate. Se alguém puser um `document.` lá, o runner para de rodar fora do
  navegador e a trava do fluxo some sem ninguém perceber;
- os motores de exemplo do esqueleto passam no validador do `motor.json`. Sem isso, o exemplo que o
  agente lê para escrever o motor da oferta estaria fora da própria norma;
- os casos do esqueleto passam de verdade, rodando o `node`.
"""
import io
import json
import os
import re
import subprocess
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from motor import config
from construcao import motor_json as MJ

ESQUELETO = os.path.join(config.SKILLS_DIR, u"apps", u"esqueleto")
TEMPLATE = os.path.join(config.SKILLS_DIR, u"apps", u"templates", u"consultor")
MOTOR_JS = os.path.join(ESQUELETO, u"motor.js")
CASOS = os.path.join(ESQUELETO, u"casos-do-esqueleto.json")


# --- o que depende da skill `apps`, que e conteudo e nao vem no pacote ---------------------------
#
# O esqueleto e os templates do app moram na skill `apps` (ver docs/SKILLS-NECESSARIAS.md): o kit
# traz o PASSO do fluxo que os usa, nao os arquivos deles. Quem nao instalou a skill nao tem defeito
# no kit, tem pre-requisito faltando - e um teste vermelho aqui mentiria, dizendo que o passo esta
# quebrado quando o que falta e a instalacao. Entao cada teste que precisa de um arquivo da skill
# PULA dizendo qual arquivo faltou, e na maquina que tem a skill nada muda: le o arquivo de verdade
# e mede exatamente como media antes.
#
# Por que o teste nao falhava assim no repositorio de origem: la o `construcao/motor_json.py` lia o
# esquema no topo do modulo, entao o import de test_app_upsell morria inteiro e a suite contava UM
# erro de import. No kit o esquema passou a ser lido sob demanda (para o painel nao morrer na subida
# por falta de uma skill de conteudo), o modulo passou a importar, e os 84 testes que dependem da
# skill apareceram um por um. Pular com motivo e o que eles sempre quiseram dizer.
SEM_SKILL = (u"skill `apps` nao instalada (e conteudo, fica fora do pacote - ver "
             u"docs/SKILLS-NECESSARIAS.md): falta %s")


def arq(base, *partes):
    u"""O caminho de um arquivo da skill `apps`, ou pula o teste dizendo o que falta."""
    p = os.path.join(base, *partes)
    if not os.path.exists(p):
        raise unittest.SkipTest(SEM_SKILL % p)
    return p


def validar(motor):
    u"""`MJ.validar`, que precisa do `esquema.json` da skill `apps` como norma para medir."""
    arq(MJ.CAMINHO_ESQUEMA)
    return MJ.validar(motor)



class OEsqueletoExiste(unittest.TestCase):
    def test_os_arquivos_do_esqueleto_estao_la(self):
        # o diretorio tem de existir (senao a skill nao esta instalada e o teste pula);
        # com ele presente, um arquivo que falta continua FALHANDO, que e a guarda.
        arq(ESQUELETO)
        for nome in (u"motor.js", u"testes.js", u"casos-do-esqueleto.json", u"esquema.json"):
            self.assertTrue(os.path.isfile(os.path.join(ESQUELETO, nome)), nome)


class OMotorNaoTocaNaTela(unittest.TestCase):
    def test_motor_js_nao_cita_dom(self):
        t = io.open(arq(MOTOR_JS), encoding="utf-8").read()
        codigo = u"\n".join(l for l in t.split(u"\n") if not l.strip().startswith(u"//"))
        for proibido in (u"document", u"window.", u"localStorage", u"alert("):
            self.assertNotIn(proibido, codigo, proibido)


class OsExemplosObedecemOEsquema(unittest.TestCase):
    def test_todo_motor_de_exemplo_passa_no_validador(self):
        d = json.load(io.open(arq(CASOS), encoding="utf-8"))
        for chave, m in sorted(d[u"motores"].items()):
            self.assertEqual(validar(m), [], chave)


class OsCasosDoEsqueletoPassam(unittest.TestCase):
    def test_o_node_roda_os_casos_e_sai_zero(self):
        r = subprocess.run([u"node", arq(ESQUELETO, u"testes.js"), ESQUELETO],
                           capture_output=True, text=True)
        saida = (r.stdout or u"") + (r.stderr or u"")
        self.assertEqual(r.returncode, 0, saida)
        self.assertNotIn(u"FALHOU", saida)
        self.assertRegex(saida, r"(\d+)/\1 casos")


def _secoes_no_node(motor):
    u"""Roda o `secoes` do `motor.js` no node e devolve [[nome, [ids]], ...].

    A pergunta "quantas telas este app tem" é sobre o motor, não sobre a tela, e por isso ela mora
    no `motor.js`, que o node prova. No `app.js` nenhum caso a alcançaria: lá só há DOM.
    """
    codigo = (u"var M = require(%s); var r = M.secoes(%s); "
              u"console.log(JSON.stringify(r.map(function (s) { "
              u"return [s.nome, s.entradas.map(function (e) { return e.id; })]; })));"
              % (json.dumps(arq(MOTOR_JS)), json.dumps(motor)))
    r = subprocess.run([u"node", u"-e", codigo], capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError((r.stdout or u"") + (r.stderr or u""))
    return json.loads(r.stdout)


class AsSecoesVemDoMotor(unittest.TestCase):
    def test_sem_secao_declarada_e_uma_tela_so_sem_nome(self):
        m = {u"entradas": [{u"id": u"a"}, {u"id": u"b"}, {u"id": u"c"}]}
        self.assertEqual(_secoes_no_node(m), [[u"", [u"a", u"b", u"c"]]])

    def test_uma_secao_por_passo_na_ordem_em_que_aparecem(self):
        m = {u"entradas": [{u"id": u"a", u"secao": u"As medidas"},
                           {u"id": u"b", u"secao": u"As medidas"},
                           {u"id": u"c", u"secao": u"Os preços"}]}
        self.assertEqual(_secoes_no_node(m),
                         [[u"As medidas", [u"a", u"b"]], [u"Os preços", [u"c"]]])

    def test_motor_sem_entrada_nenhuma_ainda_da_uma_tela(self):
        u"""Zero telas não existe: o app desenharia um nada e o resultado sumiria com ele."""
        self.assertEqual(_secoes_no_node({u"entradas": []}), [[u"", []]])


class ATelaSegueAsSecoes(unittest.TestCase):
    def test_o_app_js_nao_corta_as_perguntas_por_contagem(self):
        u"""O corte em 6 era o defeito: o nome do passo era escrito à mão em cima dele."""
        t = io.open(arq(ESQUELETO, u"app.js"), encoding="utf-8").read()
        self.assertIn(u"Motor.telas(", t)
        self.assertNotIn(u"atual.length === 6", t)

    def test_o_template_tem_como_esconder_os_passos(self):
        u"""Uma tela só: a lateral de passos e a barra sairiam mentindo "Passo 1 de 1"."""
        t = io.open(arq(TEMPLATE, u"index.html"), encoding="utf-8").read()
        for slot in (u"data-slot-bloco-passos", u"data-slot-bloco-barra"):
            self.assertIn(slot, t, slot)


class OEscondidoFicaEscondido(unittest.TestCase):
    u"""O `app.js` esconde um bloco pondo `hidden` nele, e um dos blocos é `class="flex"`.

    `[hidden]` e `.flex` têm a mesma força, e a regra do Tailwind vem depois no arquivo: sem um
    `!important`, a lateral de passos some do atributo e continua na tela. Aconteceu, e só o
    navegador pegou. Este teste é o que impede a volta.
    """

    def test_o_template_faz_o_hidden_vencer(self):
        # o extra.css e obrigatorio; tokens.css e estilos.css sao opcionais e por isso
        # o laco abaixo tolera a ausencia deles. Sem a skill nao ha css nenhum: pula.
        arq(TEMPLATE, u"extra.css")
        css = u""
        for nome in (u"extra.css", u"tokens.css", u"estilos.css"):
            caminho = os.path.join(TEMPLATE, nome)
            if os.path.isfile(caminho):
                with io.open(caminho, encoding="utf-8", errors="replace") as f:
                    css += f.read()
        sem_espaco = u"".join(css.split())
        self.assertIn(u"[hidden]{display:none!important", sem_espaco)


class OResultadoAcompanhaARolagem(unittest.TestCase):
    u"""Numa tela só a coluna das perguntas fica longa, e o resultado rolava para fora dela.

    Era o contrário do que a tela única promete: a pessoa digita o preço do tecido e não vê o total
    mudar. Só o navegador pegou isto; os casos do motor continuavam verdes, porque o número estava
    certo, só não estava na tela.
    """

    def test_a_coluna_do_resultado_gruda(self):
        with io.open(arq(TEMPLATE, u"extra.css"), encoding="utf-8") as f:
            css = u"".join(f.read().split())
        self.assertIn(u".lt-resultado-fixo{position:sticky;", css)
        with io.open(arq(TEMPLATE, u"index.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn(u"lt-resultado-fixo", html)


# --- o montador e a prova ------------------------------------------------------------------------
#
# Ate aqui o app era montado a mao: alguem copiava o esqueleto, escrevia o motor.json e rodava o
# node. E por isso que o `secao` do motor pareceu trabalho novo, quando na verdade e o passo do
# fluxo que faltava. Estes testes sao a forma desse passo.

from construcao import app_upsell as AU

MOTOR_DE_PROVA = {
    u"versao": 1, u"nome": u"App de Prova",
    u"entradas": [{u"id": u"largura", u"rotulo": u"Largura", u"tipo": u"medida", u"classe": u"P",
                   u"obrigatorio": True, u"lembrar": False, u"opcoes": [], u"ajuda": u"",
                   u"fonte": u"P-01"}],
    u"calculos": [{u"id": u"area", u"rotulo": u"Área", u"formula": u"largura * 2",
                   u"depende_de": [u"largura"], u"fonte": u"P-02", u"unidade": u"m"}],
    u"catalogo": [], u"ajustes": [], u"bloqueios": [], u"avisos": [],
    u"saida": {u"documentos": [u"ficha"], u"campos_obrigatorios": [], u"formatos": [u"pdf"],
               u"rotulo_principal": u"Área", u"unidade_principal": u"m"},
    u"nunca": [u"decidir no lugar dela"],
    u"arredondamento": {u"passo_m": 0.10, u"modo": u"cima"}}

CASO_QUE_BATE = {u"motor": u"../motor.json",
                 u"casos": [{u"nome": u"sem bloqueio nenhum o app emite",
                             u"passos": [[u"largura", 1.4]],
                             u"espera": {u"bloqueios": [], u"pode_emitir": True}}]}

CASO_QUE_NAO_BATE = {u"motor": u"../motor.json",
                     u"casos": [{u"nome": u"um caso que o motor nao cumpre",
                                 u"passos": [[u"largura", 1.4]],
                                 u"espera": {u"pode_emitir": False}}]}


def _oferta(casos=None, motor=None):
    u"""Uma pasta de oferta como o passo `motor-json` a deixa: o motor e os casos dentro de Upsell/.

    Quem usa esta pasta chama `AU.montar`, que COPIA o esqueleto e o template da skill `apps` e
    valida o motor contra o esquema dela. Sem a skill nao existe app para montar nem norma para
    recusar, e o teste pula aqui dizendo o que falta - em vez de acusar o montador por um
    pre-requisito de instalacao. O unico teste do montador que nao passa por aqui e o que mede a
    pasta SEM motor.json: esse nao precisa da skill e continua rodando.
    """
    arq(ESQUELETO)
    arq(TEMPLATE)
    arq(MJ.CAMINHO_ESQUEMA)
    pasta = tempfile.mkdtemp()
    up = os.path.join(pasta, u"Upsell")
    os.makedirs(up)
    with io.open(os.path.join(up, u"motor.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(MOTOR_DE_PROVA if motor is None else motor, ensure_ascii=False))
    with io.open(os.path.join(up, u"casos.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(CASO_QUE_BATE if casos is None else casos, ensure_ascii=False))
    return pasta


class OMontador(unittest.TestCase):
    def test_montar_poe_o_esqueleto_o_template_e_os_casos_no_lugar(self):
        pasta = _oferta()
        ok, relato = AU.montar(pasta)
        self.assertTrue(ok, relato)
        app = os.path.join(pasta, u"Upsell", u"app")
        for nome in (u"motor.js", u"app.js", u"emitir.js", u"testes.js", u"index.html",
                     u"estilos.css", u"tokens.css", u"extra.css", u"textos.json", u"motor.json",
                     u"tema.json", os.path.join(u"testes", u"casos.json")):
            self.assertTrue(os.path.isfile(os.path.join(app, nome)), nome)

    def test_montar_nao_sobrescreve_o_que_ja_existe(self):
        u"""O fluxo reroda um passo quando a conferência reprova. Se o montador sobrescrevesse, a
        correção que alguém fez à mão no textos.json sumiria na rerodada, sem avisar."""
        pasta = _oferta()
        AU.montar(pasta)
        meu = os.path.join(pasta, u"Upsell", u"app", u"textos.json")
        with io.open(meu, "w", encoding="utf-8") as f:
            f.write(u'{"emitir": "Gerar a ficha"}')
        ok, relato = AU.montar(pasta)
        self.assertTrue(ok, relato)
        self.assertIn(u"Gerar a ficha", io.open(meu, encoding="utf-8").read())

    def test_montar_recusa_motor_json_fora_do_esquema(self):
        u"""O app errado não chega a existir: quem reprova é o mesmo validador do passo anterior."""
        pasta = _oferta(motor=dict(MOTOR_DE_PROVA, versao=2))
        ok, relato = AU.montar(pasta)
        self.assertFalse(ok)
        self.assertIn(u"versao", relato)
        self.assertFalse(os.path.isdir(os.path.join(pasta, u"Upsell", u"app")))

    def test_montar_reclama_quando_o_motor_json_nao_foi_escrito(self):
        pasta = tempfile.mkdtemp()
        os.makedirs(os.path.join(pasta, u"Upsell"))
        ok, relato = AU.montar(pasta)
        self.assertFalse(ok)
        self.assertIn(u"motor.json", relato)


class AProva(unittest.TestCase):
    def test_provar_aprova_quando_os_casos_batem(self):
        pasta = _oferta()
        AU.montar(pasta)
        ok, saida = AU.provar(pasta)
        self.assertTrue(ok, saida)
        self.assertIn(u"1/1 casos", saida)

    def test_provar_reprova_quando_um_caso_nao_bate(self):
        u"""É este código de saída que impede um app errado de chegar ao dono."""
        pasta = _oferta(casos=CASO_QUE_NAO_BATE)
        AU.montar(pasta)
        ok, saida = AU.provar(pasta)
        self.assertFalse(ok)
        self.assertIn(u"FALHOU", saida)


class OTextoQueAPessoaLeTemAcento(unittest.TestCase):
    u"""O `motor.js` Ã© escrito sem acento nos comentÃ¡rios, de propÃ³sito. Mas algumas frases dele
    nÃ£o sÃ£o comentÃ¡rio: saem na tela, no bloco "o que falta" e no lugar do total do custo.

    SaÃ­am "custo nao calculado" e "falta o preco por metro" para a costureira, num app que ela
    pagou. SÃ³ apareceu quando o app foi montado com um motor de verdade e aberto.
    """

    def test_as_frases_da_tela_vem_acentuadas(self):
        with io.open(arq(MOTOR_JS), encoding="utf-8") as f:
            t = f.read()
        for frase in (u"custo não calculado", u"falta o preço por metro",
                      u"o custo sai junto com o número",
                      u"custo estimado do material"):
            self.assertIn(frase, t, frase)


# --- a pergunta que abre e fecha -----------------------------------------------------------------
#
# A Arvore de um motor.md tem uma coluna inteira de "abre / fecha": decote so no vestido, ziper so
# nos modelos que tem, medida so a que o modelo usa. Sem isto o app mostra tudo sempre, e uma saia
# aparece perguntando o decote.

def _telas_no_node(motor, passos, expressao=None):
    u"""Monta o estado no node, responde os passos e devolve o que a expressão pedir.

    O padrão é [[nome da tela, [ids das perguntas]], ...], que é o que o `app.js` desenha.
    """
    alvo = expressao or (u"M.telas(e).map(function (s) { "
                         u"return [s.nome, s.entradas.map(function (x) { return x.id; })]; })")
    codigo = (u"var M = require(%s); var e = M.criar(%s); "
              u"(%s).forEach(function (p) { e = M.responder(e, p[0], p[1]); }); "
              u"console.log(JSON.stringify(%s));"
              % (json.dumps(arq(MOTOR_JS)), json.dumps(motor), json.dumps(passos), alvo))
    r = subprocess.run([u"node", u"-e", codigo], capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError((r.stdout or u"") + (r.stderr or u""))
    return json.loads(r.stdout)


def _opcao(id, opcoes, **kw):
    e = {u"id": id, u"rotulo": id, u"tipo": u"opcao", u"classe": u"P", u"obrigatorio": False,
         u"lembrar": False, u"opcoes": opcoes, u"ajuda": u"", u"fonte": u"X-01"}
    e.update(kw)
    return e


def _medida(id, **kw):
    e = dict(_opcao(id, []), tipo=u"medida")
    e.update(kw)
    return e


MOTOR_DE_TELAS = {
    u"versao": 1, u"nome": u"Prova das telas",
    u"entradas": [
        _opcao(u"modelo", [u"saia", u"vestido"], obrigatorio=True),
        _medida(u"cintura"),
        _medida(u"busto"),
        _opcao(u"decote", [u"redondo", u"v"], obrigatorio=True,
               mostrar_quando=u"igual:modelo:vestido")],
    u"calculos": [], u"ajustes": [], u"avisos": [],
    u"catalogo": [
        {u"id": u"saia", u"rotulo": u"Saia", u"variantes": [], u"medidas": [u"cintura"],
         u"metragem": {u"1.40": u"cintura"}, u"aviamentos": [], u"pontos_croqui": [],
         u"fonte": u"X-02"},
        {u"id": u"vestido", u"rotulo": u"Vestido", u"variantes": [], u"medidas": [u"busto"],
         u"metragem": {u"1.40": u"busto"}, u"aviamentos": [], u"pontos_croqui": [],
         u"fonte": u"X-03"}],
    u"bloqueios": [{u"id": 3, u"quando": u"a_definir", u"trava": [u"emissao"],
                    u"mensagem": u"há resposta em a definir", u"resolve_com": u"responda"}],
    u"saida": {u"documentos": [u"ficha"], u"campos_obrigatorios": [], u"formatos": [u"pdf"],
               u"rotulo_principal": u"Metragem", u"unidade_principal": u"m"},
    u"nunca": [u"decidir no lugar dela"],
    u"arredondamento": {u"passo_m": 0.10, u"modo": u"cima"}}


class APerguntaAbreEFecha(unittest.TestCase):
    def test_sem_modelo_escolhido_nenhuma_medida_aparece(self):
        u"""A Árvore pergunta o modelo antes das medidas, e por um motivo: o app não sabe qual
        medida pedir enquanto não souber o que vai ser costurado."""
        self.assertEqual(_telas_no_node(MOTOR_DE_TELAS, []), [[u"", [u"modelo"]]])

    def test_so_aparece_a_medida_que_o_modelo_escolhido_usa(self):
        u"""A lista vem do `medidas` do catálogo, a mesma que o BLOQUEIO 4 já usa. Duas listas
        para a mesma coisa sairiam do ar uma da outra na primeira edição."""
        self.assertEqual(_telas_no_node(MOTOR_DE_TELAS, [[u"modelo", u"saia"]]),
                         [[u"", [u"modelo", u"cintura"]]])

    def test_o_mostrar_quando_abre_a_pergunta(self):
        self.assertEqual(_telas_no_node(MOTOR_DE_TELAS, [[u"modelo", u"vestido"]]),
                         [[u"", [u"modelo", u"busto", u"decote"]]])

    def test_pergunta_escondida_nao_trava_a_emissao(self):
        u"""O decote é obrigatório e está em a definir, mas a saia não o mostra. Sem esta regra o
        app travava numa pergunta que a costureira não tem como responder: ela não a vê."""
        ids = _telas_no_node(MOTOR_DE_TELAS, [[u"modelo", u"saia"], [u"cintura", 70]],
                             u"M.bloqueios(e).map(function (b) { return b.id; })")
        self.assertEqual(ids, [])

    def test_a_pergunta_escondida_ainda_trava_quando_aparece(self):
        ids = _telas_no_node(MOTOR_DE_TELAS, [[u"modelo", u"vestido"], [u"busto", 90]],
                             u"M.bloqueios(e).map(function (b) { return b.id; })")
        self.assertEqual(ids, [3])

    def test_tela_sem_pergunta_visivel_nao_vira_passo(self):
        u"""Senão a lateral mostraria um passo que abre num cartão vazio."""
        motor = json.loads(json.dumps(MOTOR_DE_TELAS))
        for e in motor[u"entradas"]:
            e[u"secao"] = u"O modelo" if e[u"id"] == u"modelo" else u"O resto"
        self.assertEqual(_telas_no_node(motor, [[u"modelo", u"saia"]]),
                         [[u"O modelo", [u"modelo"]], [u"O resto", [u"cintura"]]])
        motor[u"entradas"][1][u"mostrar_quando"] = u"igual:modelo:vestido"
        motor[u"entradas"][2][u"mostrar_quando"] = u"igual:modelo:vestido"
        self.assertEqual(_telas_no_node(motor, [[u"modelo", u"saia"]]),
                         [[u"O modelo", [u"modelo"]]])


class ATelaDesenhaSoOQueAparece(unittest.TestCase):
    def test_o_app_js_pergunta_ao_motor_quais_perguntas_desenhar(self):
        with io.open(arq(ESQUELETO, u"app.js"), encoding="utf-8") as f:
            t = f.read()
        self.assertIn(u"Motor.telas(", t)
        self.assertNotIn(u"Motor.secoes(motor)", t)


class OVazioNaoValeParaPerguntaEscondida(unittest.TestCase):
    u"""Um bloqueio `vazio:forro` é a forma normal de cobrar uma resposta. Mas a Árvore fecha o
    forro na saia franzida, e aí o bloqueio cobrava uma pergunta que não está na tela: a costureira
    lia "falta dizer se a peça leva forro" e não tinha onde responder. App parado sem saída.

    Pergunta escondida não está vazia. Ela não foi feita.
    """

    def _motor(self):
        m = json.loads(json.dumps(MOTOR_DE_TELAS))
        m[u"entradas"].append(_opcao(u"forro", [u"sim", u"nao"],
                                     mostrar_quando=u"igual:modelo:vestido"))
        m[u"bloqueios"].append({u"id": 6, u"quando": u"vazio:forro", u"trava": [u"emissao"],
                                u"mensagem": u"falta dizer se a peça leva forro",
                                u"resolve_com": u"escolha sim ou não"})
        return m

    def test_o_bloqueio_nao_cobra_a_pergunta_que_o_modelo_fechou(self):
        ids = _telas_no_node(self._motor(), [[u"modelo", u"saia"], [u"cintura", 70]],
                             u"M.bloqueios(e).map(function (b) { return b.id; })")
        self.assertEqual(ids, [])

    def test_o_bloqueio_volta_a_cobrar_quando_a_pergunta_aparece(self):
        ids = _telas_no_node(self._motor(), [[u"modelo", u"vestido"], [u"busto", 90],
                                             [u"decote", u"v"]],
                             u"M.bloqueios(e).map(function (b) { return b.id; })")
        self.assertEqual(ids, [6])


class ACondicaoComE(unittest.TestCase):
    u"""A Árvore tem regras de duas pontas: o preço do zíper só existe no modelo que tem zíper E
    quando é ela quem compra os aviamentos. Sem o "e", cada uma dessas regras virava a metade mais
    forte, e sobrava "Preço do zíper" numa saia franzida, que não tem zíper nenhum.
    """

    def _motor(self, quando):
        m = json.loads(json.dumps(MOTOR_DE_TELAS))
        m[u"entradas"].append(_opcao(u"quem_compra", [u"eu", u"a-cliente"]))
        m[u"entradas"].append(_opcao(u"preco_ziper", [], mostrar_quando=quando))
        m[u"entradas"][-1][u"tipo"] = u"preco"
        return m

    def test_as_duas_pontas_precisam_valer(self):
        q = u"e:igual:modelo:vestido;igual:quem_compra:eu"
        def ids(passos):
            return _telas_no_node(self._motor(q), passos)[0][1]
        self.assertIn(u"preco_ziper", ids([[u"modelo", u"vestido"], [u"quem_compra", u"eu"]]))
        self.assertNotIn(u"preco_ziper", ids([[u"modelo", u"saia"], [u"quem_compra", u"eu"]]))
        self.assertNotIn(u"preco_ziper",
                         ids([[u"modelo", u"vestido"], [u"quem_compra", u"a-cliente"]]))

    def test_condicao_desconhecida_dentro_do_e_levanta_erro(self):
        u"""Condição errada tem de gritar, não virar `false` calado: um bloqueio que nunca dispara
        é pior do que um que dispara errado, porque ninguém o vê faltando."""
        with self.assertRaises(AssertionError):
            _telas_no_node(self._motor(u"e:igual:modelo:vestido;inventada:x"),
                           [[u"modelo", u"vestido"]])


class OValidadorOlhaDentroDoE(unittest.TestCase):
    def test_derivada_escondida_dentro_de_um_e_e_recusada(self):
        d = json.loads(json.dumps(MOTOR_DE_TELAS))
        d[u"entradas"][1][u"mostrar_quando"] = u"e:igual:modelo:saia;a_definir"
        erros = validar(d)
        self.assertTrue(any(u"mostrar_quando" in e for e in erros), erros)


# --- o que a costureira le quando algo falta -----------------------------------------------------
#
# Dois erros do mesmo tipo: o app falando de si mesmo em vez de falar com ela. O primeiro mentia, o
# segundo confessava que existe uma versao 2. Os apps da casa nao tem manutencao: a v1 e a unica, e
# nada que a pessoa nao possa resolver dentro dela pode virar pergunta ou bloqueio.

MOTOR_DE_CUSTO = {
    u"versao": 1, u"nome": u"Prova do custo",
    u"entradas": [
        _opcao(u"modelo", [u"saia"], obrigatorio=True),
        _medida(u"comprimento"),
        _opcao(u"largura", [u"0.90", u"1.40"]),
        dict(_opcao(u"preco_tecido", []), tipo=u"preco"),
        dict(_opcao(u"preco_ziper", []), tipo=u"preco")],
    u"calculos": [], u"ajustes": [], u"avisos": [],
    u"catalogo": [{u"id": u"saia", u"rotulo": u"Saia", u"variantes": [],
                   u"medidas": [u"comprimento"],
                   u"metragem": {u"1.40": u"comprimento", u"0.90": u"2 * comprimento"},
                   u"aviamentos": [{u"id": u"ziper", u"rotulo": u"Zíper", u"quantidade": 1,
                                    u"unidade": u"un", u"fonte": u"X-04"}],
                   u"pontos_croqui": [], u"fonte": u"X-02"}],
    u"bloqueios": [
        {u"id": 7, u"quando": u"vazio:largura", u"trava": [u"resultado", u"emissao"],
         u"mensagem": u"falta a largura do rolo", u"resolve_com": u"escolha a largura"},
        {u"id": 8, u"quando": u"sem_preco", u"trava": [u"custo"],
         u"mensagem": u"custo não calculado: falta o preço de um item",
         u"resolve_com": u"informe o preço ou marque o item fora do custo"}],
    u"saida": {u"documentos": [u"ficha"], u"campos_obrigatorios": [], u"formatos": [u"pdf"],
               u"rotulo_principal": u"Metragem", u"unidade_principal": u"m"},
    u"nunca": [u"decidir no lugar dela"],
    u"arredondamento": {u"passo_m": 0.10, u"modo": u"cima"}}

TUDO_MENOS_A_LARGURA = [[u"modelo", u"saia"], [u"comprimento", 65],
                        [u"preco_tecido", 32], [u"preco_ziper", 4.5]]
TUDO_MENOS_UM_PRECO = [[u"modelo", u"saia"], [u"comprimento", 65], [u"largura", u"1.40"],
                       [u"preco_tecido", 32]]


class OCustoNaoAcusaOQueNaoFalta(unittest.TestCase):
    u"""Com a largura do rolo em branco, a tela mostrava DOIS blocos vermelhos: o certo, que pedia a
    largura, e um segundo dizendo "custo não calculado: falta o preço de um item".

    O segundo era mentira. Nenhum preço faltava. O que faltava era a largura, três blocos acima, e
    o custo só estava esperando o número sair. O bloqueio do preço é para o preço que falta de
    verdade; consequência de outro bloqueio não vira bloqueio.
    """

    def test_sem_a_largura_so_aparece_o_bloqueio_da_largura(self):
        ids = _telas_no_node(MOTOR_DE_CUSTO, TUDO_MENOS_A_LARGURA,
                             u"M.bloqueios(e).map(function (b) { return b.id; })")
        self.assertEqual(ids, [7])

    def test_o_custo_diz_que_esta_esperando_e_nao_que_falta_preco(self):
        c = _telas_no_node(MOTOR_DE_CUSTO, TUDO_MENOS_A_LARGURA, u"M.custo(e)")
        self.assertEqual(c[u"falta"], [])
        self.assertTrue(c[u"esperando"])
        self.assertNotIn(u"não calculado", c[u"texto"])

    def test_preco_que_falta_de_verdade_continua_travando_o_custo(self):
        ids = _telas_no_node(MOTOR_DE_CUSTO, TUDO_MENOS_UM_PRECO,
                             u"M.bloqueios(e).map(function (b) { return b.id; })")
        self.assertEqual(ids, [8])
        c = _telas_no_node(MOTOR_DE_CUSTO, TUDO_MENOS_UM_PRECO, u"M.custo(e)")
        self.assertIn(u"ziper", u" ".join(c[u"falta"]))
        self.assertFalse(c.get(u"esperando"))

    def test_sem_modelo_escolhido_o_custo_tambem_so_espera(self):
        u"""Quem cobra a escolha do modelo é o bloqueio do modelo. O custo repetir isso em vermelho
        é a mesma cascata."""
        c = _telas_no_node(MOTOR_DE_CUSTO, [], u"M.custo(e)")
        self.assertEqual(c[u"falta"], [])
        self.assertTrue(c[u"esperando"])


class ONaoDizemosAoLeadQueOAppEstaIncompleto(unittest.TestCase):
    u"""O app dizia "na v1 o app não atende criança ou adolescente / atenda esta cliente fora do
    app, ou fale com o dono".

    Os apps da casa não têm manutenção: a v1 é a única versão que vai existir. Uma frase assim
    confessa ao comprador que o produto está pela metade e o manda embora para resolver fora. Se a
    única saída de um bloqueio é mentir na resposta ou sair do app, a pergunta não deveria existir.
    O validador não julga o desenho, mas recusa as palavras que denunciam esse caso.
    """

    def _com_bloqueio(self, mensagem, resolve_com=u"escolha outra opção"):
        d = json.loads(json.dumps(MOTOR_DE_TELAS))
        d[u"bloqueios"].append({u"id": 1, u"quando": u"igual:modelo:saia",
                                u"trava": [u"emissao"], u"mensagem": mensagem,
                                u"resolve_com": resolve_com})
        return d

    def test_bloqueio_que_confessa_a_versao_e_recusado(self):
        erros = validar(self._com_bloqueio(u"na v1 o app não atende criança ou adolescente"))
        self.assertTrue(any(u"v1" in e for e in erros), erros)

    def test_bloqueio_que_manda_falar_com_outra_pessoa_e_recusado(self):
        erros = validar(self._com_bloqueio(u"não dá para seguir",
                                              u"atenda esta cliente fora do app, ou fale com o dono"))
        self.assertTrue(any(u"fale com" in e for e in erros), erros)

    def test_aviso_que_promete_a_proxima_versao_e_recusado(self):
        d = json.loads(json.dumps(MOTOR_DE_TELAS))
        d[u"avisos"] = [{u"id": u"breve", u"quando": u"sempre",
                         u"texto": u"o cálculo do forro chega em breve", u"fonte": u"X-09"}]
        erros = validar(d)
        self.assertTrue(any(u"em breve" in e for e in erros), erros)

    def test_mensagem_que_so_diz_o_que_fazer_passa(self):
        u"""A trava não pode virar uma proibição de escrever: o que o app precisa dizer, ele diz."""
        self.assertEqual(validar(self._com_bloqueio(u"falta a largura do rolo",
                                                       u"escolha a largura, ou marque ainda não sei")),
                         [])


class OTextosJsonNaoFalaDoApp(unittest.TestCase):
    u"""O `textos.json` é a camada traduzível, e é tudo o que a pessoa lê fora do motor.

    Ele trazia "este campo nao abre nesta versao do app", que conta ao comprador que existe outra
    versão, e estava inteiro sem acento, como o motor.js estava. É a mesma família dos erros que o
    dono apontou olhando a tela.
    """

    def _valores(self):
        with io.open(arq(ESQUELETO, u"textos.json"), encoding="utf-8") as f:
            d = json.load(f)
        # o _leia e comentario do arquivo, nao frase de tela, e ele cita as proibidas
        return [v for k, v in d.items()
                if isinstance(v, str) and not k.startswith(u"_")]

    def test_nenhuma_frase_conta_que_o_app_tem_versao(self):
        for v in self._valores():
            baixo = v.lower()
            for proibida in (u"versão do app", u"versao do app", u"nesta versão", u"em breve",
                             u"por enquanto", u"fale com", u"suporte"):
                self.assertNotIn(proibida, baixo, v)

    def test_as_palavras_vem_acentuadas(self):
        u"""O arquivo é português de tela: palavra sem acento aqui é erro de produto, não estilo."""
        sem_acento = re.compile(r"\b(nao|numero|versao|voce|entao|tambem|proximo|codigo)\b")
        for v in self._valores():
            achada = sem_acento.search(v.lower())
            self.assertIsNone(achada, u"%s em %r" % (achada.group(0) if achada else u"", v))


class ALogoDaOfertaSobrevive(unittest.TestCase):
    u"""A logo e a cara da oferta, como o tema. Mas ela morava entre os arquivos do template, que o
    montador reescreve a cada rodada: a logo do Consultor da Reforma voltava por cima da da oferta
    na primeira vez que o fluxo rerodasse, e ninguem veria ate abrir o app.

    Entao a fonte dela e Upsell/logo.webp, ao lado do motor.json. A do template so entra quando a
    oferta nao tem a sua, para o app nunca abrir sem logo nenhuma.
    """

    def test_a_logo_da_oferta_entra_no_lugar_da_do_template(self):
        pasta = _oferta()
        with io.open(os.path.join(pasta, u"Upsell", u"logo.webp"), "wb") as f:
            f.write(b"a logo da oferta")
        AU.montar(pasta)
        with io.open(os.path.join(pasta, u"Upsell", u"app", u"logo.webp"), "rb") as f:
            self.assertEqual(f.read(), b"a logo da oferta")

    def test_rerodar_o_montar_nao_devolve_a_logo_do_template(self):
        pasta = _oferta()
        with io.open(os.path.join(pasta, u"Upsell", u"logo.webp"), "wb") as f:
            f.write(b"a logo da oferta")
        AU.montar(pasta)
        AU.montar(pasta)
        with io.open(os.path.join(pasta, u"Upsell", u"app", u"logo.webp"), "rb") as f:
            self.assertEqual(f.read(), b"a logo da oferta")

    def test_sem_logo_da_oferta_a_do_template_segura(self):
        u"""Melhor a logo do template do que um buraco: o app.js esconde a imagem que nao carrega,
        e uma lateral sem nada em cima parece defeito."""
        pasta = _oferta()
        AU.montar(pasta)
        self.assertTrue(os.path.isfile(os.path.join(pasta, u"Upsell", u"app", u"logo.webp")))


# --- a lateral ------------------------------------------------------------------------------------

class ALateralTemALarguraQueDeclara(unittest.TestCase):
    u"""`w-[232px]` nao existe no CSS compilado do painel, porque o projeto de origem nao usou essa
    classe. Sem largura, a lateral virava um flex item que crescia sozinho: media 564px numa tela
    de 1448 e deixava a coluna das perguntas com 409px, metade do que ela precisa.

    E a mesma armadilha que o extra.css existe para resolver: classe com cara de Tailwind que nao
    foi compilada nao pinta nada, e nao reclama.
    """

    def test_a_largura_da_lateral_mora_no_extra_css(self):
        with io.open(arq(TEMPLATE, u"extra.css"), encoding="utf-8") as f:
            css = u"".join(f.read().split())
        self.assertIn(u".lt-lateral{width:232px", css)

    def test_a_lateral_usa_a_classe_em_vez_do_utilitario_que_nao_existe(self):
        u"""A conferência é da marcação da lateral. O comentário acima dela cita o `w-[232px]` de
        propósito, para quem for mexer saber por que ele não está lá."""
        with io.open(arq(TEMPLATE, u"index.html"), encoding="utf-8") as f:
            html = f.read()
        i = html.index(u"<aside")
        abertura = html[i:html.index(u">", i)]
        self.assertIn(u"lt-lateral", abertura)
        self.assertNotIn(u"w-[", abertura)


class ALateralSoGuardaOsPassos(unittest.TestCase):
    u"""Com uma tela so, a lateral nao tinha nada para segurar e ficava uma faixa escura vazia.

    A logo sai dela e vai para a barra de cima, que existe sempre, em vez de duas cópias que o
    app.js teria de escolher. Os botões de dados, que também moravam aqui, foram retirados do app
    depois (ver OsDadosFicamSoNoAparelho).

    A barra de cima fica escura, e nao e decoracao: a logo e creme, desenhada para o marrom. Num
    topo claro ela sumiria. A faixa escura deixa de ser uma coluna de 232px que nao servia para
    nada e vira uma faixa de 60 e poucos que segura marca e titulo.
    """

    def _html(self):
        with io.open(arq(TEMPLATE, u"index.html"), encoding="utf-8") as f:
            return f.read()

    def _aside(self):
        t = self._html()
        i = t.index(u"<aside")
        return t[i:t.index(u"</aside>", i)]

    def test_a_logo_saiu_da_lateral(self):
        self.assertNotIn(u"data-slot-logo", self._aside())
        self.assertIn(u"data-slot-logo", self._html())

    def test_a_barra_de_cima_e_escura_porque_a_logo_e_creme(self):
        t = self._html()
        i = t.index(u"<header")
        cabeca = t[i:t.index(u"</header>", i)]
        self.assertIn(u"bg-side", cabeca)
        self.assertIn(u"data-slot-logo", cabeca)

    def test_a_lateral_inteira_tem_como_sumir(self):
        self.assertIn(u"data-slot-lateral", self._html())

    def test_o_app_js_esconde_a_lateral_inteira_e_nao_so_os_passos(self):
        with io.open(arq(ESQUELETO, u"app.js"), encoding="utf-8") as f:
            t = f.read()
        self.assertIn(u'casca("lateral")', t)


class ONomeNaoSaiDuasVezes(unittest.TestCase):
    u"""A logo de uma oferta e um wordmark: ela JA e o nome do app desenhado. Com o `<h1>` ao lado
    escrevendo o mesmo nome, a barra de cima dizia "Ficha da Peça" duas vezes em 30 pixels.

    O `<h1>` nao e apagado, so sai da vista: ele continua sendo o titulo do documento e o que um
    leitor de tela anuncia. Quem nao tem logo continua vendo o nome escrito, que e o certo: sem a
    imagem, a barra ficaria sem identificar o app.
    """

    def test_o_esconder_so_da_vista_mora_no_extra_css(self):
        u"""`sr-only` tambem nao foi compilado no CSS do painel, como o `w-[232px]` nao foi."""
        with io.open(arq(TEMPLATE, u"extra.css"), encoding="utf-8") as f:
            css = u"".join(f.read().split())
        self.assertIn(u".lt-so-leitor{", css)
        self.assertIn(u"clip-path:inset(50%)", css)

    def test_o_app_js_tira_o_titulo_da_vista_quando_ha_logo(self):
        with io.open(arq(ESQUELETO, u"app.js"), encoding="utf-8") as f:
            t = f.read()
        self.assertIn(u"lt-so-leitor", t)

    def test_a_logo_leva_o_nome_do_app_no_alt(self):
        u"""Se o nome sai da vista, ele tem de continuar em algum lugar que o leitor de tela leia."""
        with io.open(arq(ESQUELETO, u"app.js"), encoding="utf-8") as f:
            t = f.read()
        self.assertIn(u"logo.alt", t)


class AListaAbreVazia(unittest.TestCase):
    u"""Uma lista com 6 ou mais opções vira `<select>`. Sem uma opção vazia na frente, o navegador
    mostra a PRIMEIRA opção como se fosse a resposta: a tela dizia "saia-reta" enquanto o motor
    tinha `a definir`, e o app cobrava uma resposta que a pessoa já via escrita.

    Então toda lista abre com uma opção vazia, com palavra própria no textos.json, escolhida
    enquanto a pergunta não foi respondida. Voltar para ela responde `a definir`, igual a esvaziar
    um campo de texto.

    Estas conferências são do texto do `app.js`: ali só há DOM, e nenhum caso do node o alcança. A
    prova de que pinta certo é abrir o app, e foi assim que o erro apareceu.
    """

    def _app_js(self):
        with io.open(arq(ESQUELETO, u"app.js"), encoding="utf-8") as f:
            return f.read()

    def test_a_opcao_vazia_entra_antes_das_opcoes_da_pergunta(self):
        t = self._app_js()
        self.assertIn(u'vazia.value = ""', t)
        self.assertLess(t.index(u"sel.appendChild(vazia)"), t.index(u"sel.appendChild(op)"))

    def test_a_opcao_vazia_fica_escolhida_enquanto_nao_ha_resposta(self):
        self.assertIn(u"vazia.selected = !respondido", self._app_js())

    def test_voltar_para_a_opcao_vazia_responde_a_definir(self):
        t = self._app_js()
        self.assertIn(u'sel.value === "" ? Motor.A_DEFINIR : sel.value', t)

    def test_a_palavra_da_opcao_vazia_mora_no_textos_json(self):
        u"""No app.js ela seria uma palavra em português presa no esqueleto, que serve a ofertas
        em outros idiomas."""
        with io.open(arq(ESQUELETO, u"textos.json"), encoding="utf-8") as f:
            textos = json.load(f)
        self.assertIn(u"escolha_vazia", textos)
        self.assertTrue(textos[u"escolha_vazia"].strip())
        self.assertIn(u'escolha_vazia', self._app_js())


class DesfazerUmaRespostaEUmMovimentoLegitimo(unittest.TestCase):
    u"""Responder `a definir` numa pergunta de opção é desfazer a resposta, como esvaziar um campo
    de texto. O motor recusava, porque `a definir` não está entre as opções da pergunta, e o
    `app.js` engolia o erro numa nota de rodapé: a lista voltava a mostrar "ainda não escolhi" e a
    resposta velha seguia guardada por dentro, decidindo o que a tela mostrava.

    Quem prova de verdade é o caso do node, que roda o motor. Este teste trava a exceção no texto
    para que ninguém a reponha sem ver o porquê.
    """

    def test_o_motor_aceita_a_definir_numa_pergunta_de_opcao(self):
        with io.open(arq(ESQUELETO, u"motor.js"), encoding="utf-8") as f:
            t = f.read()
        self.assertIn(u'e.tipo === "opcao" && valor !== A_DEFINIR', t)

    def test_o_caso_do_esqueleto_prova_a_volta(self):
        with io.open(arq(ESQUELETO, u"casos-do-esqueleto.json"), encoding="utf-8") as f:
            casos = json.load(f)[u"casos"]
        nomes = [c[u"nome"] for c in casos]
        self.assertIn(u"voltar para a opcao vazia desfaz a resposta", nomes)


class NenhumErroMorreCalado(unittest.TestCase):
    u"""Três erros do app saíam sem ninguém ver, e um saía na cara de quem comprou.

    1. MEDIDA QUE O MOTOR RECUSA. O motor exige medida maior que zero. Quem digitasse "0" na
       cintura via o campo ficar com o zero escrito e nada mais: a exceção ia para uma nota cinza
       do lado dos botões de dados, longe do campo, e o motor ficava sem resposta. Agora o número
       ruim nem chega ao motor e o recado sai embaixo do campo.
    2. ERRO NOSSO NA TELA DELA. O que sobra naquele `catch` é app mandando valor que o motor não
       aceita, que é defeito nosso. Vai para o console, não para a tela.
    3. APARELHO QUE NÃO GUARDA. Aba anônima engolia o `localStorage` em silêncio: ela preenchia a
       ficha inteira no celular, fechava a aba e perdia tudo sem aviso.

    E o app que não carrega mostrava a exceção crua ("nao achei motor.json") como única coisa na
    tela. O caso real é abrir o index.html direto do arquivo baixado. O recado está escrito na
    marcação, não no textos.json, porque nesse caso o textos.json também não chegou.
    """

    def _app_js(self):
        with io.open(arq(ESQUELETO, u"app.js"), encoding="utf-8") as f:
            return f.read()

    def test_o_numero_ruim_nao_chega_ao_motor(self):
        t = self._app_js()
        self.assertIn(u'e.tipo === "medida" ? n <= 0 : n < 0', t)
        self.assertIn(u'erro.textContent = t(e.tipo === "medida" ? "medida_invalida"', t)

    def test_o_erro_do_motor_vai_para_o_console_e_nao_para_a_tela(self):
        t = self._app_js()
        pedaco = t[t.index(u"function responder(id, valor)"):]
        pedaco = pedaco[:pedaco.index(u"// ---- um controle")]
        self.assertIn(u"console.error", pedaco)
        self.assertNotIn(u'casca("nota-dados").textContent = String(ex', pedaco)

    def test_o_aparelho_que_nao_guarda_avisa(self):
        t = self._app_js()
        self.assertIn(u'nao_estou_guardando', t)

    def test_o_app_que_nao_carrega_diz_o_que_fazer(self):
        t = self._app_js()
        self.assertNotIn(u'casca("perguntas").textContent = String(ex', t)
        self.assertIn(u'casca("falhou")', t)

    def test_o_recado_de_carga_mora_na_marcacao_porque_o_textos_json_pode_nao_ter_chegado(self):
        with io.open(arq(TEMPLATE, u"index.html"), encoding="utf-8") as f:
            html = f.read()
        i = html.index(u"data-slot-falhou")
        self.assertTrue(html[i:i + 400].count(u">") > 0)
        self.assertIn(u"Abra este app pelo endere", html)

    def test_os_campos_de_numero_tem_onde_mostrar_o_recado(self):
        with io.open(arq(TEMPLATE, u"index.html"), encoding="utf-8") as f:
            html = f.read()
        for slot in (u"campo-medida", u"campo-preco"):
            i = html.index(u'data-slot="%s"' % slot)
            pedaco = html[i:html.index(u"</template>", i)]
            self.assertIn(u"data-erro", pedaco, slot)

    def test_as_palavras_dos_recados_moram_no_textos_json(self):
        with io.open(arq(ESQUELETO, u"textos.json"), encoding="utf-8") as f:
            textos = json.load(f)
        for chave in (u"medida_invalida", u"preco_invalido", u"falhou_carregar",
                      u"nao_estou_guardando"):
            self.assertIn(chave, textos)
            self.assertTrue(textos[chave].strip(), chave)


class OTelefoneTemEstruturaPropria(unittest.TestCase):
    u"""A maioria de quem compra abre no telefone, e lá a coluna do resultado caía ABAIXO do
    formulário inteiro: o topo dela ficava em 1901px numa tela de 812, duas telas e meia de rolagem
    antes de o número aparecer, com o formulário ainda vazio. O app existe para mostrar esse número
    enquanto ela responde.

    No telefone o resultado deixa de ser coluna e vira uma barra fixa no rodapé, onde o polegar
    está, que abre o resultado inteiro por cima. No computador a barra não existe e a coluna da
    direita continua como sempre foi. Uma marcação, duas estruturas, trocadas em 1024px.
    """

    def _html(self):
        with io.open(arq(TEMPLATE, u"index.html"), encoding="utf-8") as f:
            return f.read()

    def _css(self):
        with io.open(arq(TEMPLATE, u"extra.css"), encoding="utf-8") as f:
            return f.read()

    def test_a_logo_aparece_no_telefone(self):
        u"""Estava com `hidden sm:block`: no celular o app abria sem identidade nenhuma."""
        html = self._html()
        i = html.index(u"data-slot-logo")
        tag = html[html.rindex(u"<img", 0, i):html.index(u">", i)]
        self.assertNotIn(u"hidden", tag)

    def test_a_barra_do_resultado_existe_so_no_telefone(self):
        css = u"".join(self._css().split())
        self.assertIn(u".lt-barra-resultado{display:none", css)
        self.assertIn(u"@media(max-width:1023px)", css)
        self.assertIn(u"data-slot-barra-resultado", self._html())

    def test_a_folha_do_resultado_abre_e_fecha(self):
        css = u"".join(self._css().split())
        self.assertIn(u".lt-resultado[data-aberto]{display:flex", css)
        with io.open(arq(ESQUELETO, u"app.js"), encoding="utf-8") as f:
            app = f.read()
        self.assertIn(u'painel.setAttribute("data-aberto"', app)
        self.assertIn(u'painel.removeAttribute("data-aberto")', app)

    def test_a_barra_fixa_nao_come_o_ultimo_campo(self):
        css = u"".join(self._css().split())
        self.assertIn(u".lt-com-barra{padding-bottom:calc(", css)
        self.assertIn(u"env(safe-area-inset-bottom)", css)
        self.assertIn(u"lt-com-barra", self._html())

    def test_o_dedo_tem_44px_no_telefone(self):
        u"""Medi 24 controles abaixo de 44px na tela de 375. A caixa de marcar fica de fora: ela é
        um quadradinho dentro de uma linha que já tem a altura toda."""
        css = u"".join(self._css().split())
        self.assertIn(u'.lt-toque-tudoinput:not([type="checkbox"]):not([type="file"]){min-height:44px',
                      css)
        self.assertIn(u"lt-toque-tudo", self._html())

    def test_o_subtitulo_nao_diz_ao_lado_para_quem_esta_no_telefone(self):
        with io.open(arq(ESQUELETO, u"textos.json"), encoding="utf-8") as f:
            textos = json.load(f)
        self.assertIn(u"subtitulo_celular", textos)
        self.assertNotIn(u"ao lado", textos[u"subtitulo_celular"])
        with io.open(arq(ESQUELETO, u"app.js"), encoding="utf-8") as f:
            app = f.read()
        self.assertIn(u'matchMedia("(min-width: 1024px)")', app)

    def test_a_barra_mostra_o_numero_ou_o_proximo_passo(self):
        with io.open(arq(ESQUELETO, u"app.js"), encoding="utf-8") as f:
            app = f.read()
        self.assertIn(u'resumoValor.textContent = numero.textContent', app)
        self.assertIn(u'travas.length ? travas[0].mensagem', app)


class AFolhaDoResultadoPareceUmaFolha(unittest.TestCase):
    u"""Aberta com o mesmo creme do fundo, a folha parecia conteúdo vazando por cima do
    formulário. Branca, com o topo arredondado e o risquinho de pegar, ela se lê como uma folha
    que subiu, e o risquinho diz sem palavra nenhuma que aquilo abre e fecha.

    E a largura: 74 dos 375px da tela eram margem, 16 da página mais 20 do cartão de cada lado. Num
    telefone isso é um quinto da largura indo embora antes da primeira pergunta.
    """

    def _css(self):
        with io.open(arq(TEMPLATE, u"extra.css"), encoding="utf-8") as f:
            return u"".join(f.read().split())

    def test_a_folha_e_branca_e_tem_pega(self):
        css = self._css()
        self.assertIn(u"background-color:var(--surface)", css)
        self.assertIn(u".lt-resultado::before{", css)

    def test_a_margem_do_telefone_encolhe(self):
        css = self._css()
        self.assertIn(u".lt-area{padding-left:0.75rem", css)
        self.assertIn(u".lt-grupo-cabeca,.lt-grupo-campos{padding-left:0.875rem", css)
        with io.open(arq(TEMPLATE, u"index.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn(u"lt-area", html)
        self.assertIn(u"lt-grupo-campos", html)

    def test_o_subtitulo_do_telefone_cabe_em_duas_linhas(self):
        with io.open(arq(ESQUELETO, u"textos.json"), encoding="utf-8") as f:
            textos = json.load(f)
        self.assertLessEqual(len(textos[u"subtitulo_celular"]), 40)


class ALogoVaiParaOMeioQuandoNaoHaLateral(unittest.TestCase):
    u"""A logo encostada na esquerda só faz sentido quando existe a coluna escura embaixo dela para
    se alinhar. Sem lateral ela fica órfã, parecendo empurrada para o canto.

    Duas situações levam a isso: o app de uma tela só, onde a lateral some inteira, e qualquer
    telefone, porque abaixo de 768px (`md:flex` no `<aside>`) ela nunca aparece. A primeira o
    `app.js` marca com a classe, junto de esconder a lateral; a segunda é da media query.
    """

    def _css(self):
        with io.open(arq(TEMPLATE, u"extra.css"), encoding="utf-8") as f:
            return u"".join(f.read().split())

    def test_a_classe_do_topo_centrado_existe(self):
        css = self._css()
        self.assertIn(u".lt-topo-centrado{flex-direction:column;align-items:center", css)

    def test_o_telefone_centra_sempre_porque_la_nunca_ha_lateral(self):
        css = self._css()
        self.assertIn(u"@media(max-width:767px){.lt-topo{flex-direction:column", css)

    def test_o_app_js_centra_junto_de_esconder_a_lateral(self):
        u"""As duas decisões saem do mesmo `umaTela`: se a lateral some, a logo se desencosta."""
        with io.open(arq(ESQUELETO, u"app.js"), encoding="utf-8") as f:
            t = f.read()
        i = t.index(u"var umaTela = ")
        pedaco = t[i:i + 900]
        self.assertIn(u'lado.hidden = umaTela', pedaco)
        self.assertIn(u'topo.classList.toggle("lt-topo-centrado", umaTela)', pedaco)

    def test_a_barra_de_cima_tem_nome_para_a_regra_pegar(self):
        with io.open(arq(TEMPLATE, u"index.html"), encoding="utf-8") as f:
            html = f.read()
        i = html.index(u"<header")
        abertura = html[i:html.index(u">", i)]
        self.assertIn(u"data-slot-topo", abertura)
        self.assertIn(u"lt-topo", abertura)


class ALogoEMedidaPelaLargura(unittest.TestCase):
    u"""A logo é um wordmark de 1024x256: o nome da oferta desenhado, com a assinatura embaixo.
    Renderizada a 32px de altura ela saía com 128px de largura, um oitavo do tamanho em que foi
    desenhada, e a linha de baixo virava um borrão cinza.

    Altura é medida de ícone. Wordmark se mede pela largura, que é onde está a palavra. Com a
    lateral na tela ela divide a barra com o título e a instrução, e aí é menor.
    """

    def test_a_marcacao_nao_manda_mais_na_altura(self):
        with io.open(arq(TEMPLATE, u"index.html"), encoding="utf-8") as f:
            html = f.read()
        i = html.index(u"data-slot-logo")
        tag = html[html.rindex(u"<img", 0, i):html.index(u">", i)]
        self.assertIn(u"lt-logo", tag)
        self.assertNotIn(u"h-8", tag)
        self.assertNotIn(u"h-10", tag)

    def test_a_largura_manda_e_a_altura_segue(self):
        with io.open(arq(TEMPLATE, u"extra.css"), encoding="utf-8") as f:
            css = u"".join(f.read().split())
        self.assertIn(u".lt-logo{width:min(264px,72%);height:auto", css)

    def test_com_lateral_na_tela_ela_divide_a_barra(self):
        with io.open(arq(TEMPLATE, u"extra.css"), encoding="utf-8") as f:
            css = u"".join(f.read().split())
        self.assertIn(u".lt-topo:not(.lt-topo-centrado).lt-logo{width:200px", css)


class OsDadosFicamSoNoAparelho(unittest.TestCase):
    u"""Os botões de baixar e restaurar os dados saíram do app, por decisão do dono.

    O que isso significa, escrito aqui para quem vier depois: as respostas vivem no
    `localStorage` daquele navegador e em nenhum outro lugar. Não há como levá-las para outro
    telefone, e navegador limpo começa do zero.

    A nota sobre os dados fica, sem botão nenhum: ela diz onde as respostas moram e é o único
    lugar que avisa quando o navegador não está guardando nada. Por isso o texto dela não fala
    mais em baixar arquivo, e o aviso de aba anônima passou a dizer o que de fato acontece: se
    fechar a página, as respostas se perdem.
    """

    def _app_js(self):
        with io.open(arq(ESQUELETO, u"app.js"), encoding="utf-8") as f:
            return f.read()

    def test_os_botoes_nao_existem_mais_na_marcacao(self):
        with io.open(arq(TEMPLATE, u"index.html"), encoding="utf-8") as f:
            html = f.read()
        for slot in (u"data-slot-baixar", u"data-slot-restaurar", u"data-slot-arquivo"):
            self.assertNotIn(slot, html, slot)

    def test_o_codigo_de_baixar_e_restaurar_saiu_junto(self):
        u"""Marcação sem código é meio caminho: o que fica é função morta que ninguém chama."""
        t = self._app_js()
        for nome in (u"baixarMeusDados", u"restaurarMeusDados", u"baixarArquivo", u"FileReader"):
            self.assertNotIn(nome, t, nome)

    def test_a_nota_sobre_os_dados_fica_e_nao_manda_baixar_nada(self):
        with io.open(arq(TEMPLATE, u"index.html"), encoding="utf-8") as f:
            self.assertIn(u"data-slot-nota-dados", f.read())
        with io.open(arq(ESQUELETO, u"textos.json"), encoding="utf-8") as f:
            textos = json.load(f)
        self.assertIn(u"nota_dados", textos)
        self.assertNotIn(u"aixe", textos[u"nota_dados"])
        self.assertNotIn(u"aixe", textos[u"nao_estou_guardando"])

    def test_as_palavras_dos_botoes_sairam_do_textos_json(self):
        with io.open(arq(ESQUELETO, u"textos.json"), encoding="utf-8") as f:
            textos = json.load(f)
        for chave in (u"baixar_dados", u"restaurar_dados", u"restaurado", u"restaurar_falhou"):
            self.assertNotIn(chave, textos, chave)


if __name__ == "__main__":
    unittest.main()
