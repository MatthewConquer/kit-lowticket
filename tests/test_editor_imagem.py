# -*- coding: utf-8 -*-
u"""Os tres controles de imagem do bloco na tela do editor: enquadramento, velocidade e cor.

O motor ganhou os tres campos em 18/11/2026 e NINGUEM conseguia usa-los: a tela nao os expunha. Aqui
mora a conferencia da passagem, e ela guarda uma promessa do motor que a tela nao pode quebrar:

    NEUTRO E INDISTINGUIVEL DE AUSENTE.

Abrir o painel de enquadramento e nao mexer em nada nao pode gravar o campo. Se gravasse, a
assinatura de todos os blocos mudaria (a assinatura leva os tres campos de imagem), e isso obriga a
recodificar o criativo inteiro e a regerar os 47 proxies. O teste central deste arquivo pega os
valores que o painel MOSTRA quando ele abre, manda-os pelo `aplicar` e exige o documento identico,
assinatura por assinatura.

A outra metade e o fio que faltava: o `editor_salvar` chamava `E.salvar` SEM `operacoes`, entao as
versoes saiam sem registro e o desfazer parcial nao existia na pratica. O navegador manda a lista de
operacoes que fez e o salvar repassa.

Nenhum teste daqui toca /home/agentes/ofertas: o criativo nasce num tempfile.mkdtemp(), no padrao do
tests/test_editor_salvar.py, de onde vem a fixture.
"""
from __future__ import unicode_literals
import io
import json
import os
import unittest

from construcao import criativos as C
from construcao import edicao as E
from painel import editor as ED
from painel import editor_ops as OP
from painel import editor_salvar as ES
from painel import servidor
from painel import tela_editor
from tests.test_editor_salvar import Base


class TestValoresDoPainel(Base):
    u"""O painel abre com o que o bloco tem, e com o neutro quando ele nao tem nada."""

    def test_bloco_sem_campo_nenhum_abre_no_neutro(self):
        c = E.trilha(self.doc(), u"v1")[u"clipes"][0]
        v = OP.valores(c)
        self.assertEqual(v[u"enquadramento"], E.ENQ_PADRAO)
        self.assertEqual(v[u"velocidade"], 1.0)
        self.assertEqual(v[u"cor"], E.COR_PADRAO)

    def test_bloco_com_enquadramento_abre_com_ele(self):
        doc = E.aplicar(self.doc(), {u"op": u"enquadrar", u"clipe": u"c01", u"modo": u"encher",
                                     u"foco": [0.5, 0.25], u"ampliacao": 1.4})
        v = OP.valores(E.trilha(doc, u"v1")[u"clipes"][0])
        self.assertEqual(v[u"enquadramento"], {u"modo": u"encher", u"foco": [0.5, 0.25], u"ampliacao": 1.4})

    def test_o_painel_diz_as_faixas_que_o_motor_aceita(self):
        u"""A tela nao inventa limite: ela mostra o do motor, para o operador nao descobrir a faixa
        por tentativa e recusa."""
        f = OP.faixas()
        self.assertEqual(f[u"velocidade"], list(E.VELOCIDADE_FAIXA))
        self.assertEqual(f[u"ampliacao"], [1.0, E.AMPLIACAO_MAX])
        self.assertEqual(f[u"modos"], list(E.MODOS_ENQUADRAMENTO))
        for k, (lo, hi) in E.COR_FAIXA.items():
            self.assertEqual(f[u"cor"][k], [lo, hi])


class TestNeutroNaoGrava(Base):
    u"""Abrir o painel e nao mexer em nada: nem campo gravado, nem assinatura mudada."""

    def assinaturas(self, doc):
        return {c[u"id"]: c[u"assinatura"] for c in E.trilha(doc, u"v1")[u"clipes"]}

    def sem_mexer(self, tipo):
        u"""O documento depois de abrir o painel `tipo` em cada bloco e nao mexer em nada."""
        doc = self.doc()
        for c in list(E.trilha(doc, u"v1")[u"clipes"]):
            op = OP.operacao(tipo, c, OP.valores(c)[tipo])
            self.assertIsNone(op, u"abrir o painel de %s gerou a operacao %r" % (tipo, op))
        return doc

    def test_abrir_o_painel_de_enquadramento_nao_gera_operacao(self):
        self.sem_mexer(u"enquadramento")

    def test_abrir_o_painel_de_velocidade_nao_gera_operacao(self):
        self.sem_mexer(u"velocidade")

    def test_abrir_o_painel_de_cor_nao_gera_operacao(self):
        self.sem_mexer(u"cor")

    def test_mandar_os_valores_do_painel_pelo_aplicar_nao_grava_campo_nenhum(self):
        u"""O caminho de verdade, se alguem mandar a operacao de todo jeito: o motor apaga o neutro.
        E a prova de que a tela nao precisa de regra propria, so nao pode forcar a gravacao."""
        doc = self.doc()
        for tipo, op in ((u"enquadramento", u"enquadrar"), (u"velocidade", u"definir_velocidade"),
                         (u"cor", u"corrigir_cor")):
            for c in list(E.trilha(doc, u"v1")[u"clipes"]):
                doc = E.aplicar(doc, OP.descricao(op, c[u"id"], OP.valores(c)[tipo]))
        for c in E.trilha(doc, u"v1")[u"clipes"]:
            for campo in E.CAMPOS_IMAGEM:
                self.assertNotIn(campo, c, u"o neutro gravou %s em %s" % (campo, c[u"id"]))

    def test_e_nao_muda_a_assinatura_de_nenhum_bloco(self):
        u"""A assinatura leva os tres campos de imagem: mudar uma obriga a recodificar o bloco e a
        regerar o proxy dele. Com 13 blocos isso e o criativo inteiro de novo."""
        base = self.doc()
        depois = self.doc()
        for tipo, op in ((u"enquadramento", u"enquadrar"), (u"velocidade", u"definir_velocidade"),
                         (u"cor", u"corrigir_cor")):
            for c in list(E.trilha(depois, u"v1")[u"clipes"]):
                depois = E.aplicar(depois, OP.descricao(op, c[u"id"], OP.valores(c)[tipo]))
        self.assertEqual(self.assinaturas(depois), self.assinaturas(base))

    def test_e_o_timeline_sai_chave_por_chave_igual(self):
        u"""O timeline.json de um criativo que ninguem enquadrou, acelerou nem corrigiu continua o
        de antes: e por ele que o render decide o que reaproveitar."""
        antes = E.compilar(self.cd, self.doc(), gravar=False)
        doc = self.doc()
        for c in list(E.trilha(doc, u"v1")[u"clipes"]):
            doc = E.aplicar(doc, OP.descricao(u"enquadrar", c[u"id"], OP.valores(c)[u"enquadramento"]))
        self.assertEqual(E.compilar(self.cd, doc, gravar=False), antes)


class TestEnquadrar(Base):
    def test_encher_grava_o_campo_e_desce_para_o_timeline(self):
        c = E.trilha(self.doc(), u"v1")[u"clipes"][0]
        op = OP.operacao(u"enquadramento", c, {u"modo": u"encher", u"foco": [0.5, 0.3], u"ampliacao": 1.0})
        self.assertEqual(op[u"op"], u"enquadrar")
        doc = E.aplicar(self.doc(), op)
        self.assertEqual(E.trilha(doc, u"v1")[u"clipes"][0][u"enquadramento"][u"modo"], u"encher")
        tl = E.compilar(self.cd, doc, gravar=False)
        self.assertEqual(tl[u"segments"][0][u"enquadramento"][u"foco"], [0.5, 0.3])

    def test_a_tela_mostra_o_caso_do_take_horizontal(self):
        u"""Um take 1920x1080 num programa vertical entra com tarja preta em cima e embaixo. E o
        caso que o `encher` resolve, e o operador tem de ver isso escrito no bloco, nao descobrir."""
        doc = self.doc()
        o = E.trilha(doc, u"v1")[u"clipes"][0][u"origem"]
        o[u"largura"], o[u"altura"] = 1920, 1080
        aviso = OP.aviso_de_tarja(E.trilha(doc, u"v1")[u"clipes"][0], doc.get(u"tela") or {})
        self.assertTrue(aviso)
        self.assertIn(u"tarja", aviso)
        # e a frase vai para o navegador junto do documento, por bloco
        html = tela_editor.tela(doc=doc, pasta=self.cd, ticket=self.id, criativo=u"Criativos/01-um")
        self.assertIn(u"</html>", html)
        self.assertIn(u'"tarjas"', html)
        self.assertIn(u"tarja", html)
        # o controle e montado no painel de propriedades, que e desenhado pelo navegador: o que a
        # tela garante e que o arquivo que o monta esta servido e tem o controle
        alvo, tipo = tela_editor.estatico(u"editor_mais.js")
        self.assertTrue(alvo, u"o editor_mais.js nao esta na lista de arquivos servidos")
        with io.open(alvo, encoding="utf-8") as f:
            js = f.read()
        for ctl in (u"edEnqModo", u"edEnqFx", u"edEnqZ", u"edVel", u"edCorZero"):
            self.assertIn(ctl, js)
        self.assertIn(u"/estatico/editor_mais.js", html)

    def test_foco_fora_de_0_a_1_e_recusado_pelo_motor(self):
        c = E.trilha(self.doc(), u"v1")[u"clipes"][0]
        op = OP.operacao(u"enquadramento", c, {u"modo": u"encher", u"foco": [1.4, 0.5], u"ampliacao": 1.0})
        with self.assertRaises(E.Recusado):
            E.aplicar(self.doc(), op)


class TestOProxyDoTake(Base):
    u"""Quando o enquadramento ou a velocidade mudam, a previa precisa do material CRU do take: o
    `_proxy/clip_NN.mp4` ja vem composto em 9:16, com a tarja nos pixels, e enquadrar por cima dele
    seria mentira. O caminho desse arquivo passa pelo slug do `criativos.py`, e o navegador nao tem
    como adivinha-lo: `IMG_3942.MOV` vira `take-img-3942.mp4`, nao `take-IMG_3942.mp4`. Visto na
    tela em 18/11/2026: o editor montava o nome sozinho, dava 404 e a previa ficava preta."""

    def test_o_caminho_do_proxy_do_take_vem_do_servidor_com_o_slug_certo(self):
        doc = self.doc()
        E.trilha(doc, u"v1")[u"clipes"][0][u"origem"][u"arquivo"] = u"IMG_3942.MOV"
        mapa = ED.proxies_de_take(doc)
        self.assertEqual(mapa[u"c01"], u"_proxy/take-img-3942.mp4")

    def test_e_e_o_mesmo_nome_que_o_gerador_de_proxies_escreve(self):
        u"""A regra e uma so: a do `proxies.gerar` (take-%s.mp4 com o slug do nome sem extensao)."""
        doc = self.doc()
        for c in E.trilha(doc, u"v1")[u"clipes"]:
            arq = c[u"origem"][u"arquivo"]
            esperado = u"_proxy/take-%s.mp4" % C.slug(os.path.splitext(arq)[0])
            self.assertEqual(ED.proxies_de_take(doc)[c[u"id"]], esperado)

    def test_a_tela_manda_o_mapa_para_o_navegador(self):
        html = tela_editor.tela(pasta=self.cd, ticket=self.id, criativo=u"Criativos/01-um")
        self.assertIn(u'"takes_proxy"', html)
        alvo, _ = tela_editor.estatico(u"editor.js")
        with io.open(alvo, encoding="utf-8") as f:
            self.assertIn(u"takes_proxy", f.read())


class TestVelocidade(Base):
    def test_a_duracao_do_bloco_no_programa_nao_muda(self):
        u"""A borda e uma palavra: em 0,5x o bloco mostra metade do material esticado nos mesmos
        segundos."""
        doc = E.aplicar(self.doc(), {u"op": u"definir_velocidade", u"clipe": u"c01", u"velocidade": 0.5})
        c = E.trilha(doc, u"v1")[u"clipes"][0]
        self.assertEqual(c[u"dur"], 2.0)
        self.assertEqual(c[u"velocidade"], 0.5)
        self.assertEqual(doc[u"programa"][u"duracao"], self.doc()[u"programa"][u"duracao"])

    def test_pedir_mais_material_do_que_o_take_tem_e_recusado_com_mensagem(self):
        u"""c03 come 2,3 s a partir de 0,5 s num take de 20 s: em 10x pediria 23 s."""
        with self.assertRaises(E.Recusado) as ex:
            E.aplicar(self.doc(), {u"op": u"definir_velocidade", u"clipe": u"c03", u"velocidade": 10.0})
        frase = u"%s" % ex.exception
        self.assertIn(u"t3.mov", frase)
        self.assertIn(u"10x", frase)

    def test_a_tela_recusa_antes_de_salvar_com_a_mesma_conta_do_motor(self):
        u"""A tela nao espera o salvar para dizer que nao cabe: o operador mexe no numero e a linha
        de recusa acende na hora, com a MESMA conta do `_cabe_no_take` (dur vezes a velocidade)."""
        doc = self.doc()
        for cid, vel, cabe in ((u"c03", 10.0, False), (u"c03", 2.0, True), (u"c01", 10.0, False),
                               (u"c01", 9.0, True), (u"c01", 1.5, True)):
            c = E.clipe(doc, cid)
            ok, frase = OP.cabe_no_take(c, vel)
            self.assertEqual(ok, cabe, u"%s em %sx: a tela disse %s" % (cid, vel, ok))
            if not cabe:
                self.assertIn(u"take", frase)
            # e o motor concorda, sempre
            try:
                E.aplicar(doc, {u"op": u"definir_velocidade", u"clipe": cid, u"velocidade": vel})
                motor = True
            except E.Recusado:
                motor = False
            self.assertEqual(ok, motor, u"a tela e o motor discordam de %s em %sx" % (cid, vel))


class TestCor(Base):
    def test_corrigir_cor_acumula_sobre_o_que_havia(self):
        u"""Igualar dois takes e mexer num ajuste por vez, olhando: o painel manda um campo e os
        outros tres ficam onde estavam."""
        doc = E.aplicar(self.doc(), {u"op": u"corrigir_cor", u"clipe": u"c01", u"cor": {u"brilho": 0.2}})
        doc = E.aplicar(doc, {u"op": u"corrigir_cor", u"clipe": u"c01", u"cor": {u"saturacao": 1.3}})
        cor = E.trilha(doc, u"v1")[u"clipes"][0][u"cor"]
        self.assertEqual((cor[u"brilho"], cor[u"saturacao"]), (0.2, 1.3))
        self.assertEqual(cor[u"temperatura"], E.COR_PADRAO[u"temperatura"])

    def test_o_painel_manda_so_o_ajuste_que_mudou(self):
        c = E.trilha(self.doc(), u"v1")[u"clipes"][0]
        op = OP.operacao(u"cor", c, dict(E.COR_PADRAO, brilho=0.2))
        self.assertEqual(op[u"cor"], {u"brilho": 0.2})


class TestOperacoesChegamAoRegistro(Base):
    u"""O fio que faltava: o `editor_salvar` chamava `E.salvar` sem `operacoes`."""

    def test_a_lista_do_navegador_e_lida_e_conferida(self):
        ops, erro = OP.ler(json.dumps([{u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5}]))
        self.assertIsNone(erro)
        self.assertEqual(len(ops), 1)
        self.assertEqual(OP.ler(u"")[0], None)
        self.assertEqual(OP.ler(u"[]")[0], [])
        self.assertTrue(OP.ler(u"{nao e json")[1])
        self.assertTrue(OP.ler(json.dumps([{u"op": u"voar"}]))[1])

    def test_o_salvar_passa_as_operacoes_ao_E_salvar(self):
        visto = {}
        original = E.salvar

        def espiao(cd, doc, ticket=None, resumo=u"", operacoes=None, desfez=None, refez=None):
            visto[u"operacoes"] = operacoes
            return original(cd, doc, ticket=ticket, resumo=resumo, operacoes=operacoes,
                            desfez=desfez, refez=refez)

        E.salvar = espiao
        ES.E.salvar = espiao
        self.addCleanup(self._devolver_salvar, original)
        op = {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5}
        doc = E.aplicar(self.doc(), op)
        erro, _ = self.salvar(doc, ops=json.dumps([op]))
        self.assertIsNone(erro)
        self.assertEqual(visto[u"operacoes"], [op])

    def _devolver_salvar(self, original):
        E.salvar = original
        ES.E.salvar = original

    def test_uma_operacao_feita_no_navegador_chega_ao_registro_da_versao(self):
        op = {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5}
        doc = E.aplicar(self.doc(), op)
        self.assertIsNone(self.salvar(doc, ops=json.dumps([op]))[0])
        v1 = C._json(os.path.join(self.cd, u"edicao-v1.json"))
        reg = v1.get(u"registro")
        self.assertTrue(reg, u"a versao saiu sem registro: o desfazer parcial nao existe")
        self.assertNotIn(u"descartado", reg, reg.get(u"descartado"))
        self.assertEqual(reg[u"de"], E.DOC_BASE)
        self.assertEqual(len(reg[u"operacoes"]), 1)
        self.assertEqual(reg[u"operacoes"][0][u"operacao"], op)
        self.assertEqual(reg[u"operacoes"][0][u"id"], u"1.1")

    def test_um_enquadramento_feito_no_navegador_tambem_chega(self):
        c = E.trilha(self.doc(), u"v1")[u"clipes"][0]
        op = OP.operacao(u"enquadramento", c, {u"modo": u"encher", u"foco": [0.5, 0.3], u"ampliacao": 1.2})
        doc = E.aplicar(self.doc(), op)
        self.assertIsNone(self.salvar(doc, ops=json.dumps([op]))[0])
        reg = C._json(os.path.join(self.cd, u"edicao-v1.json"))[u"registro"]
        self.assertNotIn(u"descartado", reg, reg.get(u"descartado"))
        self.assertEqual(reg[u"operacoes"][0][u"operacao"][u"op"], u"enquadrar")

    def test_o_numero_inteiro_que_o_navegador_manda_nao_derruba_o_registro(self):
        u"""JSON nao tem float nem int: o navegador manda `"ampliacao": 1` e o `aplicar` produz
        `1.0`. A foto postada ficava diferente da que a reaplicacao produz por UM ponto zero, e o
        registro era descartado inteiro, matando o desfazer parcial a cada enquadramento salvo.
        Visto usando a tela em 18/11/2026, no c10 do criativo de teste."""
        op = {u"op": u"enquadrar", u"clipe": u"c01", u"modo": u"encher", u"foco": [0.5, 0.5],
              u"ampliacao": 1}
        doc = E.aplicar(self.doc(), op)
        # exatamente o que sai do navegador: inteiro no lugar do float
        E.trilha(doc, u"v1")[u"clipes"][0][u"enquadramento"][u"ampliacao"] = 1
        self.assertIsNone(self.salvar(doc, ops=json.dumps([op]))[0])
        reg = C._json(os.path.join(self.cd, u"edicao-v1.json"))[u"registro"]
        self.assertNotIn(u"descartado", reg, reg.get(u"descartado"))
        self.assertEqual(reg[u"operacoes"][0][u"operacao"][u"op"], u"enquadrar")

    def test_o_t_inteiro_do_documento_gravado_nao_derruba_o_registro(self):
        u"""O mesmo defeito do inteiro, na outra ponta e pior: `t` vale 0 no primeiro clipe de TODO
        criativo, o `_recalcular` do motor escreve 0.0 e o `_igual` compara json.dumps, onde "0" e
        "0.0" sao textos diferentes. O registro era descartado em todo salvar, sempre, e o desfazer
        parcial simplesmente nao acontecia. Visto na tela em 18/11/2026, em c01 (t=0) e c08 (t=41)
        do criativo de teste."""
        op = {u"op": u"corrigir_cor", u"clipe": u"c02", u"cor": {u"contraste": 1.15}}
        doc = E.aplicar(self.doc(), op)
        for c in E.trilha(doc, u"v1")[u"clipes"]:
            if float(c[u"t"]) == int(c[u"t"]):
                c[u"t"] = int(c[u"t"])        # exatamente o que volta do navegador
        self.assertIsNone(self.salvar(doc, ops=json.dumps([op]))[0])
        reg = C._json(os.path.join(self.cd, u"edicao-v1.json"))[u"registro"]
        self.assertNotIn(u"descartado", reg, reg.get(u"descartado"))

    def test_valor_neutro_que_chegue_no_documento_sai_dele_no_servidor(self):
        u"""A segunda metade da mesma promessa: neutro e ausente, e o servidor tambem garante."""
        doc = self.doc()
        c = E.trilha(doc, u"v1")[u"clipes"][0]
        c[u"enquadramento"] = {u"modo": u"caber", u"foco": [0.5, 0.5], u"ampliacao": 1}
        c[u"velocidade"] = 1
        c[u"cor"] = dict(E.COR_PADRAO)
        antes = {x[u"id"]: x[u"assinatura"] for x in E.trilha(self.doc(), u"v1")[u"clipes"]}
        self.assertIsNone(self.salvar(doc, ops=json.dumps([]))[0])
        salvo = E.trilha(C._json(os.path.join(self.cd, u"edicao-v1.json")), u"v1")[u"clipes"]
        for x in salvo:
            for campo in E.CAMPOS_IMAGEM:
                self.assertNotIn(campo, x)
            self.assertEqual(x[u"assinatura"], antes[x[u"id"]])

    def test_salvar_sem_a_lista_fica_sem_registro_e_encerra_o_historico(self):
        u"""Nao e descuido: sem a lista nao se sabe o que foi feito, e reaplicar sem saber e como o
        desfazer erra em silencio."""
        doc = E.aplicar(self.doc(), {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5})
        self.assertIsNone(self.salvar(doc)[0])
        self.assertIsNone(C._json(os.path.join(self.cd, u"edicao-v1.json")).get(u"registro"))

    def test_lista_mal_formada_recusa_sem_gravar(self):
        antes = self.timeline()
        doc = E.aplicar(self.doc(), {u"op": u"deslizar_janela", u"clipe": u"c01", u"fonte_de": 4.5})
        erro, _ = self.salvar(doc, ops=u"{nao e json")
        self.assertTrue(erro)
        self.assertEqual(self.timeline(), antes)
        self.assertEqual(self.meta().get(u"revisoes"), [])

    def test_a_reordenacao_do_navegador_reproduz_a_do_motor(self):
        u"""O navegador TROCA duas posicoes e o motor move uma; uma troca e dois movimentos. Sem
        isto a reordenacao salva nunca reproduziria a foto e o registro sairia descartado."""
        doc = self.doc()
        ops = OP.operacoes_da_troca(doc, u"c01", u"c03")
        novo = doc
        for op in ops:
            novo = E.aplicar(novo, op)
        arquivos = [c[u"origem"][u"arquivo"] for c in E.trilha(novo, u"v1")[u"clipes"]]
        self.assertEqual(arquivos, [u"t3.mov", u"t2.mov", u"t1.mov"])
        self.assertIsNone(self.salvar(novo, ops=json.dumps(ops))[0])
        reg = C._json(os.path.join(self.cd, u"edicao-v1.json"))[u"registro"]
        self.assertNotIn(u"descartado", reg, reg.get(u"descartado"))


if __name__ == "__main__":
    unittest.main()
