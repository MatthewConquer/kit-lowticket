# -*- coding: utf-8 -*-
u"""O esquema do `motor.json`, que é o que faz o app ser interpretado em vez de gerado.

Três coisas aqui vieram de medir o `motor.md` de verdade, e não do rascunho do desenho:

- **são três classes, não duas.** S (o sistema já sabe), C (o sistema calcula, por regra com fonte)
  e P (só a pessoa sabe). Linha C não é entrada: é cálculo, e vai na lista própria;
- **bloqueio tem escopo.** O BLOQUEIO 8 do `motor.md` trava só o total do custo, e a ficha sai;
- **avisos existem e não bloqueiam.** São dez, cada um com a condição e a fonte.
"""
import io
import os
import shutil
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import motor_json as MJ

MINIMO = {"versao": 1, "nome": u"Ficha da Peça", "entradas": [], "calculos": [], "catalogo": [],
          "ajustes": [], "bloqueios": [], "avisos": [],
          "saida": {"documentos": [u"ficha"], "campos_obrigatorios": [], "formatos": [u"pdf"], "rotulo_principal": u"Metragem",
                   "unidade_principal": u"m"},
          "nunca": [u"decidir no lugar dela"],
          "arredondamento": {"passo_m": 0.10, "modo": u"cima"}}

ENTRADA = {"id": u"cintura", "rotulo": u"Cintura", "tipo": u"medida", "classe": u"P",
           "obrigatorio": True, "lembrar": True, "opcoes": [],
           "ajuda": u"menor perímetro horizontal do abdome", "fonte": u"K-01"}
CALCULO = {"id": u"metragem", "rotulo": u"Metragem", "formula": u"1.5 * comprimento + 0.50",
           "depende_de": [u"comprimento"], "fonte": u"T-16", "unidade": u"m"}
BLOQUEIO = {"id": 8, "quando": u"item.sem_preco", "trava": [u"custo"],
            "mensagem": u"custo não calculado: falta o preço de um item",
            "resolve_com": u"informe o preço ou marque fora do custo"}


# --- o esquema mora na skill `apps`, que e conteudo e nao vem no pacote --------------------------
#
# `MJ.validar` mede o motor.json contra o `esquema.json`, que vive na skill `apps`
# (docs/SKILLS-NECESSARIAS.md). Sem a skill nao existe norma contra a qual medir: o que falta e o
# pre-requisito de instalacao, nao o validador, e um vermelho aqui diria o contrario. Entao os
# testes que chamam o validador PULAM dizendo qual arquivo faltou; com a skill instalada rodam
# inteiros, com os mesmos asserts.
#
# Antes do kit isto nao aparecia porque o `motor_json` lia o esquema no import e o modulo de teste
# inteiro morria como um erro de import. O kit tornou a leitura preguicosa (para o painel nao cair
# na subida por falta de skill de conteudo), e os testes passaram a ser contados um por um.
SEM_SKILL = (u"skill `apps` nao instalada (e conteudo, fica fora do pacote - ver "
             u"docs/SKILLS-NECESSARIAS.md): falta %s")


def exige_esquema():
    u"""Pula o teste quando o `esquema.json` da skill `apps` nao esta nesta maquina."""
    if not os.path.isfile(MJ.CAMINHO_ESQUEMA):
        raise unittest.SkipTest(SEM_SKILL % MJ.CAMINHO_ESQUEMA)


def validar(motor):
    u"""`MJ.validar`, com o esquema exigido antes para o teste pular em vez de falhar."""
    exige_esquema()
    return MJ.validar(motor)


class Validar(unittest.TestCase):
    def test_o_minimo_e_valido(self):
        self.assertEqual(validar(MINIMO), [])

    def test_o_minimo_com_uma_de_cada_e_valido(self):
        d = dict(MINIMO, entradas=[ENTRADA], calculos=[CALCULO], bloqueios=[BLOQUEIO])
        self.assertEqual(validar(d), [])

    def test_chave_de_topo_que_falta_e_apontada_pelo_nome(self):
        d = dict(MINIMO)
        del d[u"bloqueios"]
        self.assertEqual(validar(d), [u"bloqueios: faltando"])

    def test_versao_diferente_de_um_e_recusada(self):
        self.assertIn(u"versao: só 1", validar(dict(MINIMO, versao=2)))

    def test_entrada_com_classe_C_e_recusada(self):
        u"""C não é entrada: é cálculo, e vai na lista própria, com fórmula e fonte."""
        d = dict(MINIMO, entradas=[dict(ENTRADA, classe=u"C")])
        self.assertIn(u'entradas[0].classe: "C" não é entrada, é cálculo', validar(d))

    def test_entrada_de_tipo_desconhecido_e_recusada(self):
        d = dict(MINIMO, entradas=[dict(ENTRADA, tipo=u"slider")])
        self.assertIn(u'entradas[0].tipo: "slider" não é opcao, medida, preco, texto, data nem lista',
                      validar(d))

    def test_entrada_sem_fonte_e_recusada(self):
        d = dict(MINIMO, entradas=[dict(ENTRADA, fonte=u"")])
        self.assertIn(u"entradas[0].fonte: faltando", validar(d))

    def test_calculo_sem_fonte_e_recusado(self):
        u"""Número sem fonte dentro de um documento que a cliente vê é o erro mais caro."""
        d = dict(MINIMO, calculos=[dict(CALCULO, fonte=u"")])
        self.assertIn(u"calculos[0].fonte: faltando", validar(d))

    def test_bloqueio_sem_escopo_valido_e_recusado(self):
        d = dict(MINIMO, bloqueios=[dict(BLOQUEIO, trava=[u"tudo"])])
        self.assertIn(u'bloqueios[0].trava[0]: "tudo" não é emissao, resultado nem custo',
                      validar(d))

    def test_bloqueio_que_trava_duas_coisas_e_valido(self):
        u"""O BLOQUEIO 4 de verdade trava a metragem e a emissão: por isso `trava` é lista."""
        d = dict(MINIMO, bloqueios=[dict(BLOQUEIO, id=4, trava=[u"resultado", u"emissao"])])
        self.assertEqual(validar(d), [])

    def test_bloqueio_que_trava_so_o_custo_e_valido(self):
        u"""O BLOQUEIO 8 de verdade: a ficha sai, só o total não."""
        self.assertEqual(validar(dict(MINIMO, bloqueios=[BLOQUEIO])), [])

    def test_arredondamento_para_o_mais_proximo_e_recusado(self):
        u"""O caso 5 do Foco da revisão: para o mais próximo dá metragem a menos em metade."""
        d = dict(MINIMO, arredondamento={"passo_m": 0.10, "modo": u"proximo"})
        self.assertIn(u'arredondamento.modo: só "cima"', validar(d))

    def test_saida_sem_formatos_e_recusada(self):
        d = dict(MINIMO, saida={"documentos": [u"ficha"], "campos_obrigatorios": [],
                                "rotulo_principal": u"X", "unidade_principal": u"m"})
        self.assertIn(u"saida.formatos: faltando", validar(d))

    def test_nunca_vazio_e_recusado(self):
        u"""A lista do que o sistema nunca faz é a trava do anti-objetivo 2, não enfeite."""
        self.assertIn(u"nunca: faltando", validar(dict(MINIMO, nunca=[])))

    def test_lista_que_veio_como_objeto_e_recusada(self):
        self.assertIn(u"entradas: era para ser lista", validar(dict(MINIMO, entradas={})))

    def test_todos_os_erros_de_uma_vez(self):
        u"""Quem escreve o motor.json tem que ver tudo o que falta numa passada só."""
        d = dict(MINIMO, entradas=[dict(ENTRADA, fonte=u"", tipo=u"slider")])
        del d[u"avisos"]
        self.assertEqual(len(validar(d)), 3)


MODELO = {"id": u"saia-gode", "rotulo": u"Saia godê", "variantes": [u"meia-roda"],
          "medidas": [u"cintura", u"comprimento"],
          "metragem": {u"1.40": u"1.5 * comprimento + 50"},
          "aviamentos": [], "pontos_croqui": [u"cos"], "fonte": u"T-16"}


class Formula(unittest.TestCase):
    u"""A fórmula é avaliada no navegador da costureira. Se ela pudesse ser qualquer expressão, um
    `motor.json` mexido viraria execução de código na máquina dela. A recusa é aqui, antes de o app
    existir, e o avaliador do `motor.js` também não usa `eval`."""

    def test_formula_boa_passa(self):
        self.assertEqual(validar(dict(MINIMO, catalogo=[MODELO])), [])

    def test_formula_com_codigo_e_recusada(self):
        d = dict(MINIMO, catalogo=[dict(MODELO, metragem={u"1.40": u"process.exit(1)"})])
        self.assertTrue([e for e in validar(d) if u"não é fórmula" in e], validar(d))

    def test_formula_com_parentese_sem_fechar_e_recusada(self):
        d = dict(MINIMO, catalogo=[dict(MODELO, metragem={u"1.40": u"1.5 * (comprimento + 50"})])
        self.assertTrue([e for e in validar(d) if u"não é fórmula" in e], validar(d))

    def test_calculo_com_formula_estranha_e_recusado(self):
        d = dict(MINIMO, calculos=[dict(CALCULO, formula=u"fetch('http://x')")])
        self.assertTrue([e for e in validar(d) if u"calculos[0].formula" in e], validar(d))

    def test_formula_vazia_e_recusada(self):
        d = dict(MINIMO, catalogo=[dict(MODELO, metragem={u"1.40": u"  "})])
        self.assertTrue([e for e in validar(d) if u"não é fórmula" in e], validar(d))

    def test_so_os_quatro_operadores(self):
        self.assertTrue(MJ.formula_valida(u"(a + b) * 2 / 3 - 1"))
        self.assertFalse(MJ.formula_valida(u"a ** 2"))
        self.assertFalse(MJ.formula_valida(u"a % 2"))
        self.assertFalse(MJ.formula_valida(u"a.b"))
        self.assertFalse(MJ.formula_valida(u"a[0]"))


class Ler(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.pasta, True)
        self.p = os.path.join(self.pasta, u"motor.json")

    def gravar(self, texto):
        with io.open(self.p, "w", encoding="utf-8") as f:
            f.write(texto)

    def test_ler_arquivo_valido(self):
        # `MJ.ler` valida o que leu, e validar precisa do esquema da skill `apps`.
        exige_esquema()
        import json
        self.gravar(json.dumps(MINIMO, ensure_ascii=False))
        d, erros = MJ.ler(self.p)
        self.assertEqual(erros, [])
        self.assertEqual(d[u"nome"], u"Ficha da Peça")

    def test_ler_arquivo_que_nao_e_json(self):
        self.gravar(u"{ nao fecha")
        d, erros = MJ.ler(self.p)
        self.assertEqual(d, {})
        self.assertTrue(erros[0].startswith(u"o arquivo não é JSON válido"), erros)

    def test_ler_arquivo_que_nao_existe(self):
        d, erros = MJ.ler(os.path.join(self.pasta, u"nao-existe.json"))
        self.assertEqual(d, {})
        self.assertIn(u"não achei", erros[0])


class OEsquemaEDado(unittest.TestCase):
    def test_o_esquema_mora_num_json_ao_lado_do_esqueleto(self):
        u"""É o mesmo arquivo que o agente lê para saber o que escrever: uma fonte da verdade só."""
        if not os.path.isfile(MJ.CAMINHO_ESQUEMA):
            # a skill `apps` e conteudo e nao vem no pacote: sem ela nao ha esquema para conferir
            return self.skipTest(u"skill `apps` nao instalada: %s" % MJ.CAMINHO_ESQUEMA)
        self.assertIn(u"entradas", MJ._esquema()[u"topo"])
        self.assertIn(u"bloqueio", MJ._esquema()[u"itens"])


class Secoes(unittest.TestCase):
    u"""A seção é o que decide quantas telas o app tem: uma seção, um passo.

    Antes disto o `app.js` cortava as perguntas **a cada 6**, por contagem, e o nome de cada passo
    era escrito à mão num `textos.json` paralelo. Batia por sorte: no dia que uma entrada entrasse
    no meio da lista, o rótulo passava a mentir e nenhum teste pegava. Agora o corte vem do motor,
    e estas duas regras são o que torna o corte legível:

    - ou **todas** as entradas declaram seção, ou nenhuma. Metade declarando deixaria as outras
      sem tela;
    - as entradas de uma seção ficam **juntas** na lista. Seção que volta depois de outra viraria
      duas telas com o mesmo nome.
    """

    def test_nenhuma_entrada_com_secao_e_valido(self):
        u"""É a tela única: sem seção declarada, o app não tem passos."""
        d = dict(MINIMO, entradas=[dict(ENTRADA, id=u"cintura"), dict(ENTRADA, id=u"quadril")])
        self.assertEqual(validar(d), [])

    def test_todas_as_entradas_com_secao_e_valido(self):
        d = dict(MINIMO, entradas=[
            dict(ENTRADA, id=u"cintura", secao=u"As medidas"),
            dict(ENTRADA, id=u"quadril", secao=u"As medidas"),
            dict(ENTRADA, id=u"preco_tecido", tipo=u"preco", secao=u"Os preços")])
        self.assertEqual(validar(d), [])

    def test_secao_em_parte_das_entradas_e_recusada(self):
        d = dict(MINIMO, entradas=[dict(ENTRADA, id=u"cintura", secao=u"As medidas"),
                                   dict(ENTRADA, id=u"quadril")])
        self.assertIn(u"entradas[1].secao: faltando, porque outra entrada declara seção",
                      validar(d))

    def test_secao_que_volta_depois_de_outra_e_recusada(self):
        d = dict(MINIMO, entradas=[
            dict(ENTRADA, id=u"cintura", secao=u"As medidas"),
            dict(ENTRADA, id=u"preco_tecido", tipo=u"preco", secao=u"Os preços"),
            dict(ENTRADA, id=u"quadril", secao=u"As medidas")])
        self.assertIn(u'entradas[2].secao: "As medidas" já fechou: as entradas de uma seção '
                      u"ficam juntas", validar(d))

    def test_secao_em_branco_nao_conta_como_declarada(self):
        u"""Seção em branco não é seção: o app não teria nome para o passo."""
        d = dict(MINIMO, entradas=[dict(ENTRADA, id=u"cintura", secao=u""),
                                   dict(ENTRADA, id=u"quadril", secao=u"As medidas")])
        self.assertIn(u"entradas[0].secao: faltando, porque outra entrada declara seção",
                      validar(d))


if __name__ == "__main__":
    unittest.main()
