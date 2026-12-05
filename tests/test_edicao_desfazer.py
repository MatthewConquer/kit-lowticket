# -*- coding: utf-8 -*-
u"""Desfazer UMA operacao sem perder as outras: o registro por versao e a reaplicacao.

Ate aqui voltar atras era voltar a uma versao INTEIRA (edicao-vK.json): desfazer a troca de take do
bloco 3 derrubava junto a reordenacao que veio depois. O desfazer parcial nao troca a foto inteira
por diferenca (a foto e a verdade, e o `revisoes` e tolerante a formato estranho de proposito):
cada versao passa a carregar as OPERACOES que a produziram a partir da anterior, e desfazer e
partir da foto base e reaplicar todas as outras, na ordem.

O que esta suite guarda, e que e o que pode estragar um criativo sem ninguem ver: a dependencia
entre operacoes. O `clipe` de uma operacao e uma POSICAO da grade, nao o material: depois de
reordenar c01 <-> c02, "trocar_take c02" fala do bloco que ANTES estava em c01. Reaplicar o
trocar_take em c02 sem o reordenar trocaria o take de OUTRO bloco, sem erro nenhum. Os testes de
`TestDependencia` fixam as duas respostas: identidade do bloco onde ela resolve, recusa com a
mensagem onde nao resolve.

Nenhum teste desta suite toca /home/agentes/ofertas: todo criativo daqui nasce num
tempfile.mkdtemp(), herdado do `Base` do tests/test_edicao.py.
"""
from __future__ import unicode_literals
import inspect
import json
import os
import re
import sys
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from construcao import criativos as C
from construcao import edicao as E
from construcao import edicao_operar as O

from tests.test_edicao import Base as BaseEdicao

NOVO_TAKE = {"tipo": "take", "arquivo": "t9.mov", "dur_fonte": 8.0, "largura": 1080, "altura": 1920,
             "hdr": False, "leitura": u"", "descartado": None}


def troca(clipe, arquivo="t9.mov", fonte_de=0.2):
    return {"op": "trocar_take", "clipe": clipe, "fonte_de": fonte_de,
            "origem": dict(NOVO_TAKE, arquivo=arquivo)}


def desliza(clipe, fonte_de):
    return {"op": "deslizar_janela", "clipe": clipe, "fonte_de": fonte_de}


def reordena(de, para):
    return {"op": "reordenar", "de": de, "para": para}


def legenda(**estilo):
    return {"op": "estilo_legenda", "estilo": estilo}


def cor(clipe, **ajustes):
    return {"op": "corrigir_cor", "clipe": clipe, "cor": ajustes}


def velocidade(clipe, v):
    return {"op": "definir_velocidade", "clipe": clipe, "velocidade": v}


def _canon(doc):
    u"""O documento sem o que e carimbo (derivado_de) e sem o registro: o que ele DIZ do eixo."""
    d = json.loads(json.dumps(doc))
    d.pop("registro", None)
    d.pop("derivado_de", None)
    return d


class Historia(BaseEdicao):
    def atual(self):
        return C._json(os.path.join(self.cd, "edicao.json")) or self.doc()

    def fazer(self, *ops):
        u"""Uma versao: aplica as operacoes ao documento atual, na ordem, e salva com o registro.

        Parte do edicao.json gravado, que traz o registro da versao anterior: e o que o navegador
        faz, e o salvar tem de trocar esse registro velho pelo da versao nova."""
        doc = self.atual()
        for op in ops:
            doc = E.aplicar(doc, op)
        return E.salvar(self.cd, doc, operacoes=list(ops))

    def versao(self, k):
        return C._json(os.path.join(self.cd, "edicao-v%d.json" % k))

    def bytes_de(self, nome):
        with open(os.path.join(self.cd, nome), "rb") as f:
            return f.read()

    def arquivos(self):
        return dict((n, self.bytes_de(n)) for n in sorted(os.listdir(self.cd))
                    if os.path.isfile(os.path.join(self.cd, n)))

    def estado(self):
        return dict((o["id"], o["ativa"]) for o in E.historico(self.cd)["operacoes"])

    def arquivos_do_clipe(self, doc=None):
        return [c["origem"]["arquivo"] for c in self.clipes(doc or self.atual())]


# ---------- o registro ----------
class TestRegistro(Historia):
    def test_salvar_registra_as_operacoes_da_versao(self):
        ops = [reordena(0, 1), desliza("c03", 4.0)]
        k, _ = self.fazer(*ops)
        self.assertEqual(k, 1)
        reg = self.versao(1)["registro"]
        self.assertEqual(reg["de"], "edicao-v0.json")
        self.assertEqual([e["id"] for e in reg["operacoes"]], ["1.1", "1.2"])
        # a operacao guardada e exatamente a que o `aplicar` entende: nada acrescentado dentro dela
        self.assertEqual([e["operacao"] for e in reg["operacoes"]], ops)
        h = E.historico(self.cd)
        self.assertTrue(h["ha_registro"])
        self.assertEqual([(o["id"], o["ativa"]) for o in h["operacoes"]], [("1.1", True), ("1.2", True)])

    def test_cada_versao_aponta_para_a_anterior(self):
        self.fazer(desliza("c01", 5.0))
        self.fazer(desliza("c02", 6.0))
        self.assertEqual(self.versao(2)["registro"]["de"], "edicao-v1.json")
        self.assertEqual([e["id"] for e in self.versao(2)["registro"]["operacoes"]], ["2.1"])

    def test_o_registro_velho_que_volta_do_navegador_e_trocado_pelo_da_versao_nova(self):
        u"""O editor abre o edicao.json, que traz o registro da versao anterior, e posta a foto inteira
        de volta. Se o salvar carregasse esse registro, a versao 2 diria ter feito o que a 1 fez."""
        self.fazer(desliza("c01", 5.0))
        doc = E.aplicar(self.atual(), desliza("c02", 6.0))
        self.assertIn("registro", doc)
        E.salvar(self.cd, doc, operacoes=[desliza("c02", 6.0)])
        self.assertEqual([e["id"] for e in self.versao(2)["registro"]["operacoes"]], ["2.1"])

    def test_versao_salva_sem_operacoes_nao_herda_o_registro_da_anterior(self):
        u"""Sem operacoes a dizer, a versao nova fica sem registro: herdar o que o navegador devolveu
        a faria contar uma historia que nao e a dela."""
        self.fazer(desliza("c01", 5.0))
        doc = E.aplicar(self.atual(), desliza("c02", 6.0))
        self.assertIn("registro", doc)
        E.salvar(self.cd, doc)
        self.assertNotIn("registro", self.versao(2))

    def test_operacoes_que_nao_reproduzem_a_foto_nao_viram_registro(self):
        u"""A foto e a verdade. Quem diz uma coisa e salva outra grava a foto e perde o registro:
        reaplicar operacoes que nao dao este documento produziria, no desfazer, um documento errado."""
        doc = E.aplicar(self.doc(), reordena(0, 1))
        E.salvar(self.cd, doc, operacoes=[desliza("c01", 5.0)])
        self.assertEqual(self.arquivos_do_clipe(self.versao(1)), ["t2.mov", "t1.mov", "t3.mov"])
        reg = self.versao(1)["registro"]
        self.assertNotIn("operacoes", reg)
        self.assertIn(u"documento salvo", reg["descartado"])
        self.assertFalse(E.historico(self.cd)["ha_registro"])
        with self.assertRaises(E.Recusado):
            E.desfazer(self.cd, "1.1")

    def test_operacao_que_o_aplicar_nao_conhece_nao_vira_registro(self):
        E.salvar(self.cd, self.doc(), operacoes=[{"op": "inventada"}])
        self.assertIn("descartado", self.versao(1)["registro"])
        self.assertFalse(E.historico(self.cd)["ha_registro"])

    def test_operacoes_vazias_dizem_que_nada_mudou_e_nenhuma_diz_que_nao_se_sabe(self):
        E.salvar(self.cd, self.doc(), operacoes=[])
        self.assertEqual(self.versao(1)["registro"]["operacoes"], [])
        E.salvar(self.cd, self.doc())
        self.assertNotIn("registro", self.versao(2))

    def test_toda_operacao_do_aplicar_tem_classe_de_dependencia(self):
        u"""Operacao nova sem classe e desfazer que reaplica sem saber do que ela depende. O guarda
        le o fonte do `aplicar`: quem acrescentar uma operacao la e obrigado a classifica-la."""
        fonte = inspect.getsource(O.aplicar)
        achadas = set(re.findall(r'op == "(\w+)"', fonte))
        for trecho in re.findall(r'op in \(([^)]*)\)', fonte):
            achadas |= set(re.findall(r'"(\w+)"', trecho))
        recusadas = set(["redimensionar", "esticar", "encurtar"])
        self.assertEqual(achadas - recusadas, set(O.CLASSE))


# ---------- desfazer ----------
class TestDesfazer(Historia):
    def tres_versoes(self):
        self.fazer(troca("c01"))            # 1.1
        self.fazer(desliza("c02", 7.0))     # 2.1
        self.fazer(legenda(posicao="alto"))  # 3.1

    def test_desfazer_uma_troca_de_take_entre_duas_outras_preserva_as_duas(self):
        self.fazer(desliza("c01", 5.0))     # 1.1
        self.fazer(troca("c02"))            # 2.1
        self.fazer(desliza("c03", 4.0))     # 3.1
        k, _ = E.desfazer(self.cd, "2.1")
        self.assertEqual(k, 4)
        cs = self.clipes(self.atual())
        self.assertEqual(self.arquivos_do_clipe(), ["t1.mov", "t2.mov", "t3.mov"])
        self.assertEqual([c["fonte_de"] for c in cs], [5.0, 3.0, 4.0])
        esperado = E.aplicar(E.aplicar(self.doc(), desliza("c01", 5.0)), desliza("c03", 4.0))
        self.assertEqual(_canon(self.atual()), _canon(esperado))

    def test_desfazer_a_primeira_de_tres_preserva_as_duas_seguintes(self):
        self.tres_versoes()
        E.desfazer(self.cd, "1.1")
        doc = self.atual()
        cs = self.clipes(doc)
        self.assertEqual(cs[0]["origem"]["arquivo"], "t1.mov")
        self.assertEqual(cs[0]["fonte_de"], 1.0)
        self.assertEqual(cs[1]["fonte_de"], 7.0)
        self.assertEqual(E.trilha(doc, "l1")["estilo"]["posicao"], "alto")
        esperado = E.aplicar(E.aplicar(self.doc(), desliza("c02", 7.0)), legenda(posicao="alto"))
        self.assertEqual(_canon(doc), _canon(esperado))

    def test_desfazer_a_ultima_equivale_a_versao_anterior(self):
        self.tres_versoes()
        E.desfazer(self.cd, "3.1")
        self.assertEqual(_canon(self.atual()), _canon(self.versao(2)))

    def test_desfazer_uma_versao_com_varias_operacoes_desfaz_so_aquela(self):
        self.fazer(troca("c01"), desliza("c02", 7.0), legenda(posicao="alto"))
        E.desfazer(self.cd, "1.2")
        esperado = E.aplicar(E.aplicar(self.doc(), troca("c01")), legenda(posicao="alto"))
        self.assertEqual(_canon(self.atual()), _canon(esperado))

    def test_desfazer_gera_uma_versao_nova_e_nao_apaga_a_antiga(self):
        self.fazer(troca("c01"))
        self.fazer(desliza("c02", 7.0))
        antes = dict((n, self.bytes_de(n)) for n in ("edicao-v1.json", "edicao-v2.json"))
        k, caminho = E.desfazer(self.cd, "1.1")
        self.assertEqual(k, 3)
        self.assertTrue(caminho.endswith("edicao-v3.json"))
        for n, b in antes.items():
            self.assertEqual(self.bytes_de(n), b, "%s foi tocado" % n)
        revs = C._json(os.path.join(self.cd, "meta.json"))["revisoes"]
        self.assertEqual([r["documento"] for r in revs], ["edicao-v1.json", "edicao-v2.json", "edicao-v3.json"])
        self.assertEqual(revs[-1]["tipo"], "edicao")
        self.assertIn("1.1", revs[-1]["resumo"])
        self.assertEqual(self.arquivos_do_clipe(), ["t1.mov", "t2.mov", "t3.mov"])
        self.assertEqual(self.arquivos_do_clipe(self.versao(1)), ["t9.mov", "t2.mov", "t3.mov"])

    def test_o_v0_nunca_e_tocado(self):
        self.tres_versoes()
        v0 = self.bytes_de("edicao-v0.json")
        E.desfazer(self.cd, "2.1")
        E.desfazer(self.cd, "1.1")
        E.refazer(self.cd, "2.1")
        self.fazer(legenda(posicao="baixo"))
        self.assertEqual(self.bytes_de("edicao-v0.json"), v0)

    def test_desfazer_duas_vezes_seguidas(self):
        self.tres_versoes()
        E.desfazer(self.cd, "2.1")
        E.desfazer(self.cd, "1.1")
        esperado = E.aplicar(self.doc(), legenda(posicao="alto"))
        self.assertEqual(_canon(self.atual()), _canon(esperado))
        self.assertEqual(self.estado(), {"1.1": False, "2.1": False, "3.1": True})

    def test_desfazer_e_refazer_volta_ao_mesmo_documento(self):
        self.tres_versoes()
        antes = _canon(self.atual())
        E.desfazer(self.cd, "2.1")
        self.assertNotEqual(_canon(self.atual()), antes)
        k, _ = E.refazer(self.cd, "2.1")
        self.assertEqual(k, 5)
        self.assertEqual(_canon(self.atual()), antes)
        self.assertEqual(self.estado(), {"1.1": True, "2.1": True, "3.1": True})

    def test_o_documento_do_desfazer_passa_pela_compilar(self):
        self.tres_versoes()
        E.desfazer(self.cd, "1.1")
        tl = E.compilar(self.cd, self.atual(), gravar=False)
        self.assertEqual([s["path"] for s in tl["segments"]], ["t1.mov", "t2.mov", "t3.mov"])
        self.assertEqual([s["start"] for s in tl["segments"]], [1.0, 7.0, 0.5])

    def test_as_assinaturas_do_documento_do_desfazer_estao_corretas(self):
        self.tres_versoes()
        antes = [c["assinatura"] for c in self.clipes(self.atual())]
        E.desfazer(self.cd, "1.1")
        for c in self.clipes(self.atual()):
            o = c["origem"]
            self.assertEqual(c["assinatura"], E.assinatura(o["arquivo"], c["fonte_de"], c["dur"], o["hdr"],
                                                           E.imagem_do_clipe(c)))
        depois = [c["assinatura"] for c in self.clipes(self.atual())]
        # o bloco que voltou ao take original tem de ter voltado a assinatura de antes da troca
        self.assertNotEqual(depois[0], antes[0])
        self.assertEqual(depois[0], self.clipes(self.doc())[0]["assinatura"])
        self.assertEqual(depois[1:], antes[1:])

    def test_o_desfazer_vira_parte_do_historico_e_a_operacao_fica_inativa(self):
        self.tres_versoes()
        E.desfazer(self.cd, "2.1")
        self.assertEqual(self.estado(), {"1.1": True, "2.1": False, "3.1": True})
        self.assertEqual(self.versao(4)["registro"], {"de": "edicao-v3.json", "desfez": "2.1"})

    def test_o_historico_continua_depois_de_um_desfazer(self):
        self.fazer(troca("c01"))            # 1.1
        self.fazer(desliza("c02", 7.0))     # 2.1
        E.desfazer(self.cd, "1.1")          # versao 3
        self.fazer(legenda(posicao="alto"))  # 4.1, feita sobre o documento sem a troca
        E.desfazer(self.cd, "2.1")          # versao 5
        esperado = E.aplicar(self.doc(), legenda(posicao="alto"))
        self.assertEqual(_canon(self.atual()), _canon(esperado))
        self.assertEqual(self.estado(), {"1.1": False, "2.1": False, "4.1": True})

    def test_desfazer_o_que_ja_foi_desfeito_e_refazer_o_que_ja_vale_sao_recusados(self):
        self.fazer(troca("c01"))
        E.desfazer(self.cd, "1.1")
        with self.assertRaises(E.Recusado) as e:
            E.desfazer(self.cd, "1.1")
        self.assertIn(u"já", u"%s" % e.exception)
        E.refazer(self.cd, "1.1")
        with self.assertRaises(E.Recusado) as e:
            E.refazer(self.cd, "1.1")
        self.assertIn(u"já", u"%s" % e.exception)
        with self.assertRaises(E.Recusado):
            E.desfazer(self.cd, "9.9")

    def test_corrigir_cor_acumula_e_desfazer_a_primeira_deixa_so_a_segunda(self):
        self.fazer(cor("c01", brilho=0.1))
        self.fazer(cor("c01", contraste=1.2))
        E.desfazer(self.cd, "1.1")
        self.assertEqual(self.clipes(self.atual())[0]["cor"],
                         {"brilho": 0.0, "contraste": 1.2, "saturacao": 1.0, "temperatura": 6500})


# ---------- dependencia ----------
class TestDependencia(Historia):
    def test_reordenar_antes_de_trocar_take_resolve_pela_identidade_do_bloco(self):
        u"""O caso que o desfazer ingenuo erra em silencio. Depois do reordenar, c02 e o bloco do t1.
        Tirar o reordenar e reaplicar "trocar_take c02" trocaria o take do t2, que nunca foi tocado."""
        self.fazer(reordena(0, 1))          # 1.1  [t2, t1, t3]
        self.fazer(troca("c02"))            # 2.1  c02 e o bloco que antes era c01
        self.assertEqual(self.arquivos_do_clipe(), ["t2.mov", "t9.mov", "t3.mov"])
        E.desfazer(self.cd, "1.1")
        cs = self.clipes(self.atual())
        self.assertEqual(self.arquivos_do_clipe(), ["t9.mov", "t2.mov", "t3.mov"])
        self.assertEqual((cs[0]["fonte_de"], cs[1]["fonte_de"]), (0.2, 3.0))
        self.assertEqual(_canon(self.atual()), _canon(E.aplicar(self.doc(), troca("c01"))))

    def test_desfazer_a_troca_de_take_mantem_o_reordenar_que_veio_antes(self):
        self.fazer(reordena(0, 1))
        self.fazer(troca("c02"))
        E.desfazer(self.cd, "2.1")
        self.assertEqual(_canon(self.atual()), _canon(E.aplicar(self.doc(), reordena(0, 1))))

    def test_reordenar_depois_de_trocar_take_tambem_acompanha_o_bloco(self):
        self.fazer(troca("c01"))            # 1.1  c01 passa a ser o t9
        self.fazer(reordena(0, 2))          # 2.1  o bloco do t9 vai para c03
        E.desfazer(self.cd, "1.1")
        self.assertEqual(self.arquivos_do_clipe(), ["t2.mov", "t3.mov", "t1.mov"])
        self.assertEqual(_canon(self.atual()), _canon(E.aplicar(self.doc(), reordena(0, 2))))

    def test_deslizar_depois_de_trocar_take_depende_da_troca_e_a_recusa_diz_quem(self):
        u"""A janela de 4 s foi escolhida olhando o t9. Mante-la no t1 mostraria um pedaco qualquer
        dele: e o mesmo principio do `trocar_take`, que apaga recorte e cor por terem sido
        escolhidos olhando OUTRO material."""
        self.fazer(troca("c01"))            # 1.1
        self.fazer(desliza("c01", 4.0))     # 2.1
        antes = self.arquivos()
        with self.assertRaises(E.DependeDeOutra) as e:
            E.desfazer(self.cd, "1.1")
        m = u"%s" % e.exception
        self.assertIn("2.1", m)
        self.assertIn("1.1", m)
        self.assertIn(u"depende", m)
        self.assertEqual(self.arquivos(), antes, "a recusa gravou alguma coisa")
        # o caminho que a mensagem aponta funciona: a dependente primeiro, depois a outra
        E.desfazer(self.cd, "2.1")
        E.desfazer(self.cd, "1.1")
        self.assertEqual(_canon(self.atual()), _canon(self.doc()))

    def test_a_dependencia_e_do_mesmo_bloco_e_nao_de_qualquer_troca(self):
        self.fazer(troca("c01"))            # 1.1
        self.fazer(desliza("c02", 7.0))     # 2.1  outro bloco: nao depende
        E.desfazer(self.cd, "1.1")
        self.assertEqual(_canon(self.atual()), _canon(E.aplicar(self.doc(), desliza("c02", 7.0))))

    def test_reordenar_depois_de_reordenar_depende_da_ordem_que_o_primeiro_criou(self):
        u"""O destino de um reordenar e um indice na ordem que o anterior deixou: sem o primeiro, o
        mesmo indice cai em outro lugar. Aqui nao ha identidade que salve, e a saida e recusar."""
        self.fazer(reordena(0, 1))          # 1.1
        self.fazer(reordena(1, 2))          # 2.1
        with self.assertRaises(E.DependeDeOutra) as e:
            E.desfazer(self.cd, "1.1")
        self.assertIn("2.1", u"%s" % e.exception)
        self.assertIn("1.1", u"%s" % e.exception)
        E.desfazer(self.cd, "2.1")
        E.desfazer(self.cd, "1.1")
        self.assertEqual(_canon(self.atual()), _canon(self.doc()))

    def test_refazer_que_mudaria_o_chao_de_outra_operacao_e_recusado(self):
        self.fazer(troca("c01"))            # 1.1
        E.desfazer(self.cd, "1.1")          # versao 2
        self.fazer(desliza("c01", 4.0))     # 3.1, escolhida olhando o t1 original
        antes = self.arquivos()
        with self.assertRaises(E.DependeDeOutra) as e:
            E.refazer(self.cd, "1.1")
        self.assertIn("3.1", u"%s" % e.exception)
        self.assertIn("1.1", u"%s" % e.exception)
        self.assertEqual(self.arquivos(), antes)

    def test_o_que_nao_cabe_mais_depois_de_desfazer_e_recusado_sem_gravar(self):
        u"""Sem o reordenar, a velocidade de 9x volta para um bloco de 2,3 s que come 20,7 s de um take
        de 20: a conferencia do proprio `aplicar` recusa e o desfazer nao grava meia versao."""
        self.fazer(reordena(2, 0))          # 1.1  o t3 vai para c01, que dura 2,0 s
        self.fazer(velocidade("c01", 9.0))  # 2.1  2,0 x 9 = 18 s (mais 0,5 s de inicio): cabe
        antes = self.arquivos()
        with self.assertRaises(E.Recusado) as e:
            E.desfazer(self.cd, "1.1")
        self.assertIn("t3.mov", u"%s" % e.exception)
        self.assertEqual(self.arquivos(), antes)

    def test_o_que_deixa_de_passar_na_compilar_e_recusado_sem_gravar(self):
        u"""Nenhuma regra de dependencia pega este: a troca do c03 nao depende da janela do c01. Mas sem
        o deslize o c01 vai ate 3,0 s do t1 e o c03 entra no t1 aos 2,0 s, e voltar para tras num take
        e o que a `compilar` recusa: o desfazer nao grava uma versao que o render recusaria."""
        self.fazer(desliza("c01", 0.0))                          # 1.1  c01 usa o t1 de 0,0 a 2,0 s
        self.fazer(troca("c03", arquivo="t1.mov", fonte_de=2.0))  # 2.1  c03 entra no t1 aos 2,0 s
        antes = self.arquivos()
        with self.assertRaises(E.Recusado) as e:
            E.desfazer(self.cd, "1.1")
        self.assertIn(u"volta para trás", u"%s" % e.exception)
        self.assertEqual(self.arquivos(), antes)

    def test_o_historico_diz_o_que_esta_bloqueado_e_por_que(self):
        self.fazer(troca("c01"))
        self.fazer(desliza("c01", 4.0))
        ops = dict((o["id"], o) for o in E.historico(self.cd)["operacoes"])
        self.assertIsNone(ops["2.1"]["bloqueada"])
        self.assertIn("2.1", ops["1.1"]["bloqueada"])

    def test_registro_adulterado_nao_e_reaplicado(self):
        u"""Se alguem mexeu num edicao-vK.json a mao, reaplicar as operacoes desfaria o ajuste dele
        sem avisar: o desfazer confere que o registro REPRODUZ o documento atual antes de usa-lo."""
        self.fazer(troca("c01"))
        self.fazer(desliza("c02", 7.0))
        v2 = self.versao(2)
        E.clipe(v2, "c02")["fonte_de"] = 9.0
        with open(os.path.join(self.cd, "edicao-v2.json"), "w") as f:
            json.dump(v2, f)
        self.assertFalse(E.historico(self.cd)["consistente"])
        with self.assertRaises(E.Recusado) as e:
            E.desfazer(self.cd, "1.1")
        self.assertIn(u"reproduz", u"%s" % e.exception)


# ---------- documento sem registro ----------
class TestSemRegistro(BaseEdicao):
    def test_versao_sem_registro_abre_compila_e_nao_tem_desfazer_parcial(self):
        u"""Todo criativo que existe hoje esta assim: a versao e uma foto e nada mais."""
        E.salvar(self.cd, E.aplicar(self.doc(), reordena(0, 1)))
        salvo = C._json(os.path.join(self.cd, "edicao.json"))
        self.assertNotIn("registro", salvo)
        self.assertEqual(E.historico(self.cd), {"ha_registro": False, "consistente": False,
                                                "porque": u"a última versão não registra as operações",
                                                "operacoes": []})
        tl = E.compilar(self.cd, salvo, gravar=False)
        self.assertEqual([s["path"] for s in tl["segments"]], ["t2.mov", "t1.mov", "t3.mov"])
        with self.assertRaises(E.Recusado) as e:
            E.desfazer(self.cd, "1.1")
        self.assertIn(u"versão inteira", u"%s" % e.exception)

    def test_criativo_sem_nenhuma_edicao_tem_historico_vazio(self):
        self.assertFalse(E.historico(self.cd)["ha_registro"])
        with self.assertRaises(E.Recusado):
            E.desfazer(self.cd, "1.1")

    def test_versao_antiga_aceita_versoes_novas_com_registro_e_o_historico_comeca_nela(self):
        E.salvar(self.cd, E.aplicar(self.doc(), reordena(0, 1)))           # v1, sem registro
        anterior = C._json(os.path.join(self.cd, "edicao.json"))
        op = desliza("c01", 5.0)
        E.salvar(self.cd, E.aplicar(anterior, op), operacoes=[op])         # v2
        self.assertEqual(C._json(os.path.join(self.cd, "edicao-v2.json"))["registro"]["de"],
                         "edicao-v1.json")
        E.desfazer(self.cd, "2.1")
        atual = C._json(os.path.join(self.cd, "edicao.json"))
        self.assertEqual(_canon(atual), _canon(C._json(os.path.join(self.cd, "edicao-v1.json"))))
        # antes da v1 nao ha operacoes registradas: so por versao inteira
        self.assertEqual([o["id"] for o in E.historico(self.cd)["operacoes"]], ["2.1"])


if __name__ == "__main__":
    unittest.main()
