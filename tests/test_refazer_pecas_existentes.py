# -*- coding: utf-8 -*-
u"""Ticket de correção que precisa refazer peça JÁ GERADA, sem reescrever os prompts.

O caso que pediu isto: o entregável de mNN-pomar-online-en saiu com a coluna de dose escrita
"SEE FORMULARY" em todos os 22 cards de poda. Os prompts foram corrigidos e passaram a trazer a
dose escrita. O ticket rimg-mNN-pomar-online-en foi enfileirado para gerar de novo e fechou como
"concluido" em ZERO segundo, com a nota "todas as peças já existiam" (07/10/2026 11:13). O passo do
Codex é retomável de propósito, para uma geração interrompida continuar de onde parou, e é essa mesma
retomada que faz um ticket de correção não corrigir nada: as 27 imagens de 06/10 continuaram lá, e a
conferência depois reprovou 25 delas pelo defeito que o ticket existia para consertar.

refazer_mockups.guardar não serve aqui: ele arquiva o pacote inteiro, prompts incluídos, para o caso
de o prompt estar errado. Aqui o prompt é o novo, o certo. O que tem de sair da frente é só a peça
gerada.

Então: "refazer": true num passo do Codex arquiva as peças que os prompts daquele pacote geram, antes
de medir o que falta. Nada é apagado, os prompts e os anexos não são tocados, e o passo volta a ter
trabalho para fazer.
"""
import io
import os
import tempfile
import unittest

from unittest import mock

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

import agente
from motor import codex_cli


def pacote(nome, pecas=(u"001-cover.png", u"006-enrofloxacin.png"), gerar=True, sub=u"Entregavel"):
    u"""Um pacote do Codex com prompts, anexos e (opcionalmente) as peças já geradas em saida/."""
    raiz = os.path.join(os.environ["OFERTAS_DIR"], u"CONSTRUCAO", nome, sub)
    for d in (u"prompts", u"anexos", u"saida"):
        if not os.path.isdir(os.path.join(raiz, d)):
            os.makedirs(os.path.join(raiz, d))
    with io.open(os.path.join(raiz, u"PROMPT-CODEX.txt"), "w", encoding="utf-8") as f:
        f.write(u"pedido")
    with io.open(os.path.join(raiz, u"anexos", u"A-REF.png"), "wb") as f:
        f.write(b"referencia")
    for p in pecas:
        with io.open(os.path.join(raiz, u"prompts", p.replace(u".png", u".txt")), "w", encoding="utf-8") as f:
            f.write(u"ANEXE, NESTA ORDEM: anexos/A-REF.png\nSALVE COMO: saida/%s\n====\ndesenhe\n" % p)
        if gerar:
            with io.open(os.path.join(raiz, u"saida", p), "wb") as f:
                f.write(b"imagem antiga com SEE FORMULARY")
    return raiz


class TestArquivarSaidas(unittest.TestCase):
    def test_tira_a_peca_gerada_da_frente_sem_apagar(self):
        raiz = pacote(u"a1")
        guardadas = codex_cli.arquivar_saidas(raiz)
        self.assertEqual(sorted(guardadas), [u"saida/001-cover.png", u"saida/006-enrofloxacin.png"])
        # nenhuma peça continua onde o prompt vai escrever
        self.assertEqual([f for f in os.listdir(os.path.join(raiz, u"saida"))
                          if f.endswith(u".png")], [])
        # e nenhuma foi perdida
        achadas = []
        for r, _, fs in os.walk(os.path.join(raiz, u"saida")):
            achadas += [f for f in fs if f.endswith(u".png")]
        self.assertEqual(sorted(achadas), [u"001-cover.png", u"006-enrofloxacin.png"])

    def test_o_passo_volta_a_ter_trabalho(self):
        u"""É o efeito que o ticket de correção precisa: faltando() enxerga tudo como peça a gerar."""
        raiz = pacote(u"a2")
        self.assertEqual(codex_cli.faltando(raiz), [])
        codex_cli.arquivar_saidas(raiz)
        self.assertEqual(len(codex_cli.faltando(raiz)), 2)

    def test_prompt_e_anexo_nao_sao_tocados(self):
        u"""Os prompts são a fonte de verdade e chegaram corrigidos: refazer peça não os reescreve."""
        raiz = pacote(u"a3")
        codex_cli.arquivar_saidas(raiz)
        self.assertEqual(sorted(os.listdir(os.path.join(raiz, u"prompts"))),
                         [u"001-cover.txt", u"006-enrofloxacin.txt"])
        self.assertEqual(os.listdir(os.path.join(raiz, u"anexos")), [u"A-REF.png"])
        self.assertTrue(os.path.exists(os.path.join(raiz, u"PROMPT-CODEX.txt")))

    def test_rodada_seguinte_nao_sobrescreve_a_anterior(self):
        raiz = pacote(u"a4")
        codex_cli.arquivar_saidas(raiz)
        pacote(u"a4")
        codex_cli.arquivar_saidas(raiz)
        guardas = [d for d in os.listdir(os.path.join(raiz, u"saida"))
                   if d.startswith(u"_substituidas")]
        self.assertEqual(len(guardas), 2)
        for g in guardas:
            self.assertTrue(os.path.exists(os.path.join(raiz, u"saida", g, u"001-cover.png")))

    def test_so_restringe_as_pecas_arquivadas(self):
        u"""Passo com "so" refaz as peças daquele prefixo e deixa as outras no lugar."""
        raiz = pacote(u"a5")
        guardadas = codex_cli.arquivar_saidas(raiz, so=[u"006"])
        self.assertEqual(guardadas, [u"saida/006-enrofloxacin.png"])
        self.assertTrue(os.path.exists(os.path.join(raiz, u"saida", u"001-cover.png")))

    def test_pacote_sem_peca_gerada_nao_reclama(self):
        raiz = pacote(u"a6", gerar=False)
        self.assertEqual(codex_cli.arquivar_saidas(raiz), [])
        self.assertEqual(len(codex_cli.faltando(raiz)), 2)


class TestOrfas(unittest.TestCase):
    u"""Peça em saida/ que nenhum prompt mais reivindica: é o que um build CORRIGIDO deixa para trás.

    O caso que pediu isto: o deck do RDS tinha 30 cards e 3 deles (orbifloxacin, ceftiofur,
    florfenicol) não têm dose escrita em fonte nenhuma, então o build novo parou de gerar prompt para
    eles. Mas os 3 PNG antigos, com "SEE FORMULARY" desenhado, continuaram em saida/, e é saida/ que o
    montador do livro lê. O livro sairia com os 3 cards carregando justamente o defeito que a correção
    existia para tirar. refazer_saidas() não os via: ela olha o que os prompts apontam, e nenhum
    prompt aponta para eles.

    O que fica: arquivo gerado que nenhum prompt reivindica sai de cena junto. O que começa com "_" é
    registro da rodada (_codex.log, _relatorio.txt, _reprovadas/) e fica.
    """

    def test_peca_sem_prompt_sai_de_cena(self):
        raiz = pacote(u"o1")
        with io.open(os.path.join(raiz, u"saida", u"009-orbifloxacin.png"), "wb") as f:
            f.write(b"card antigo com SEE FORMULARY, sem prompt que o gere")
        guardadas = codex_cli.arquivar_saidas(raiz)
        self.assertIn(u"saida/009-orbifloxacin.png", guardadas)
        self.assertFalse(os.path.exists(os.path.join(raiz, u"saida", u"009-orbifloxacin.png")))
        guarda = [d for d in os.listdir(os.path.join(raiz, u"saida")) if d.startswith(u"_substituidas")][0]
        self.assertTrue(os.path.exists(os.path.join(raiz, u"saida", guarda, u"009-orbifloxacin.png")))

    def test_registro_da_rodada_fica(self):
        raiz = pacote(u"o2")
        for n in (u"_codex.log", u"_relatorio.txt", u"_reprovadas.txt"):
            with io.open(os.path.join(raiz, u"saida", n), "w", encoding="utf-8") as f:
                f.write(u"registro")
        os.makedirs(os.path.join(raiz, u"saida", u"_reprovadas"))
        codex_cli.arquivar_saidas(raiz)
        for n in (u"_codex.log", u"_relatorio.txt", u"_reprovadas.txt", u"_reprovadas"):
            self.assertTrue(os.path.exists(os.path.join(raiz, u"saida", n)), n)

    def test_so_restringe_tambem_as_orfas(self):
        u"""Passo com "so" mexe só na faixa pedida: a órfã de outra faixa não é dele para arquivar."""
        raiz = pacote(u"o3")
        for n in (u"009-orbifloxacin.png", u"900-outra-faixa.png"):
            with io.open(os.path.join(raiz, u"saida", n), "wb") as f:
                f.write(b"antiga")
        guardadas = codex_cli.arquivar_saidas(raiz, so=[u"00"])
        self.assertIn(u"saida/009-orbifloxacin.png", guardadas)
        self.assertTrue(os.path.exists(os.path.join(raiz, u"saida", u"900-outra-faixa.png")))

    def test_pacote_sem_orfa_nao_inventa_guarda(self):
        raiz = pacote(u"o4", gerar=False)
        self.assertEqual(codex_cli.arquivar_saidas(raiz), [])
        self.assertEqual([d for d in os.listdir(os.path.join(raiz, u"saida"))
                          if d.startswith(u"_substituidas")], [])


class TestPassoRefazer(unittest.TestCase):
    u"""O passo com "refazer": true nunca fecha com "todas as peças já existiam"."""

    def setUp(self):
        self.vistas = []

        def rodar_varios(pastas, **k):
            self.vistas.append([os.path.basename(p) for p in pastas])
            return {"faltam": [], "limite": False, "minutos": 3, "texto": u""}

        p = mock.patch.object(agente.codex_cli, "rodar_varios", rodar_varios)
        p.start()
        self.addCleanup(p.stop)

    def contexto(self, nome):
        return {"oferta_dir": os.path.join(os.environ["OFERTAS_DIR"], u"CONSTRUCAO", nome)}

    def test_sem_refazer_continua_pulando_o_que_existe(self):
        u"""A retomada é certa para geração interrompida e não muda."""
        pacote(u"p1")
        passo = {"nome": "imagens", "tipo": "codex", "pasta": "Entregavel"}
        estado, nota = agente.passo_codex(passo, {}, {"id": "t1"}, self.contexto(u"p1"))
        self.assertEqual(estado, "ok")
        self.assertIn(u"já existiam", nota)
        self.assertEqual(self.vistas, [])

    def test_com_refazer_as_pecas_sao_geradas_de_novo(self):
        pacote(u"p2")
        passo = {"nome": "imagens", "tipo": "codex", "pasta": "Entregavel", "refazer": True}
        estado, nota = agente.passo_codex(passo, {}, {"id": "t2"}, self.contexto(u"p2"))
        self.assertEqual(estado, "ok")
        self.assertNotIn(u"já existiam", nota)
        self.assertEqual(self.vistas, [["Entregavel"]])
        self.assertIn(u"2 peça", nota)

    def test_a_nota_diz_quantas_pecas_sairam_da_frente(self):
        u"""Sem isso, um ticket de correção que arquivou 27 imagens fica indistinguível de um que não
        tinha nada para arquivar."""
        pacote(u"p3")
        passo = {"nome": "imagens", "tipo": "codex", "pasta": "Entregavel", "refazer": True}
        _, nota = agente.passo_codex(passo, {}, {"id": "t3"}, self.contexto(u"p3"))
        self.assertIn(u"2 peça(s) antiga(s) arquivada(s)", nota)

    def test_refazer_nao_mexe_no_passo_de_conferencia(self):
        u"""Conferir não arquiva nada: ela lê o que está lá e regera só o que reprovar."""
        raiz = pacote(u"p4")
        passo = {"nome": "conferir", "tipo": "codex", "pasta": "Entregavel",
                 "conferir": True, "refazer": True}
        agente.passo_codex(passo, {}, {"id": "t4"}, self.contexto(u"p4"))
        self.assertTrue(os.path.exists(os.path.join(raiz, u"saida", u"001-cover.png")))


if __name__ == "__main__":
    unittest.main()
