# -*- coding: utf-8 -*-
u"""As conferências mecânicas da fase de upsell em app.

É isto que transforma as CHECAGENS numeradas da skill `projetar-micro-saas` de esperança em
contagem. Dentro de um chat, "toda frase do conteúdo tem fonte" é uma intenção; como `conferir` de
um passo, é um script que conta e reroda o passo com o motivo dentro do prompt.

Duas das quatro existem por erro cometido nos produtos de origem, e estão na tabela de erros do
pacote: complemento justificado por outro produto ("o SonoPet tem"), e frase do conteúdo sem fonte
dentro do motor de um app que emite documento com valor profissional.

A regra do "não acessado": um item pode ficar sem fonte quando a linha declara qual fonte não
abriu. A VPS leva 429 do YouTube no segundo pedido e 403 do Reddit, medidos em 09/11/2026, e isso
tem que virar informação escrita em vez de buraco silencioso.
"""
import io
import os
import shutil
import tempfile
import unittest

from construcao import conferir_upsell as C

CABECALHO = (u"# Pesquisa do domínio\n\n## Registro das fontes\n\n"
             u"| item | fonte | camada | como foi lida | efeito no sistema |\n"
             u"|---|---|---|---|---|\n")


class Base(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.pasta, u"Upsell"))
        self.addCleanup(shutil.rmtree, self.pasta, True)

    def gravar(self, nome, texto):
        with io.open(os.path.join(self.pasta, u"Upsell", nome), "w", encoding="utf-8") as f:
            f.write(texto)

    def rodar(self, modo):
        import contextlib
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            rc = C.main([u"conferir_upsell.py", modo, self.pasta])
        return rc, saida.getvalue()

    def pesquisa(self, *linhas):
        self.gravar(u"pesquisa-dominio.md", CABECALHO + u"\n".join(linhas) + u"\n")

    def motor(self, casos=3, fronteira=True, entradas=True):
        t = u"# Motor\n\n"
        if entradas:
            t += (u"## Entradas\n\n| informação | classe | o que o sistema faz |\n|---|---|---|\n"
                  u"| nome do tutor | S | preenche sozinho |\n| idade | C | calcula da data |\n")
        t += u"\n## Árvore\n\n1. CADASTRO\n2. TIPO\n\n"
        for i in range(1, casos + 1):
            t += u"### Caso %d\n\nentrada: x\nresultado: y\n\n" % i
        if fronteira:
            t += u"## O sistema NUNCA\n\n- dá o laudo: é ato privativo do engenheiro agrônomo (CREA 1275)\n"
        self.gravar(u"motor.md", t)

    def complementos(self, n=2, justificativa=u"o vidraceiro refaz esse orçamento toda semana"):
        t = u"# Complementos\n\n## Rotina\n\nantes, durante, depois\n\n## Escolhidos\n\n"
        for i in range(1, n + 1):
            t += u"### Aba %d\n\n%s\n\n" % (i, justificativa)
        self.gravar(u"complementos.md", t)

    def concepcao(self, partes=10, marcas=True, politica=True, dez_quatro=True):
        """Completa passou a incluir a leitura da política e a 10.4 (as perguntas de casa não sobem)."""
        t = u"# CONCEPÇÃO: SonoVidro\n\n"
        for n in range(1, partes + 1):
            t += u"## Parte %d. Seção\n\nDecisão: fazer assim %s\n\n" % (n, u"[DECIDIDO]" if marcas else u"")
        if politica:
            t += u"Lida antes de escrever a Parte 10: docs/POLITICA-UPSELL.md\n\n"
        if dez_quatro:
            t += u"### 10.4 Para a política\n\nnada novo nesta rodada\n"
        self.gravar(u"CONCEPCAO-SonoVidro.md", t)


class TestReferenciaTecnica(Base):
    def test_linha_sem_fonte_reprova(self):
        self.pesquisa(u"| a frase do laudo | | 1 | original | bloqueia |")
        rc, saida = self.rodar(u"referencia-tecnica")
        self.assertEqual(rc, 1)
        self.assertIn(u"sem fonte", saida)

    def test_linha_completa_passa(self):
        self.pesquisa(u"| a frase do laudo | Resolução CREA 1275 | 1 | original | campo obrigatório |")
        self.assertEqual(self.rodar(u"referencia-tecnica")[0], 0)

    def test_fonte_que_nao_abriu_passa_quando_declarada(self):
        u"""O 429 do YouTube e o 403 do Reddit viram informação escrita, não buraco silencioso."""
        self.pesquisa(u"| rotina do plantão | — | — | não acessado: 429 no YouTube | nenhum |")
        self.assertEqual(self.rodar(u"referencia-tecnica")[0], 0)

    def test_travessao_sozinho_nao_vale_como_fonte(self):
        self.pesquisa(u"| a frase do laudo | — | 1 | original | bloqueia |")
        self.assertEqual(self.rodar(u"referencia-tecnica")[0], 1)

    def test_registro_vazio_reprova(self):
        self.pesquisa()
        rc, saida = self.rodar(u"referencia-tecnica")
        self.assertEqual(rc, 1)
        self.assertIn(u"vazio", saida)

    def test_sem_a_secao_do_registro_reprova(self):
        self.gravar(u"pesquisa-dominio.md", u"# Pesquisa\n\ntexto solto\n")
        rc, saida = self.rodar(u"referencia-tecnica")
        self.assertEqual(rc, 1)
        self.assertIn(u"Registro das fontes", saida)


class TestMotor(Base):
    def test_menos_de_tres_casos_reprova(self):
        self.motor(casos=2)
        rc, saida = self.rodar(u"motor")
        self.assertEqual(rc, 1)
        self.assertIn(u"caso", saida)

    def test_sem_a_lista_do_que_nunca_faz_reprova(self):
        self.motor(casos=3, fronteira=False)
        self.assertEqual(self.rodar(u"motor")[0], 1)

    def test_sem_a_tabela_scp_reprova(self):
        self.motor(casos=3, entradas=False)
        rc, saida = self.rodar(u"motor")
        self.assertEqual(rc, 1)
        self.assertIn(u"S/C/P", saida)

    def test_motor_completo_passa(self):
        self.motor()
        rc, saida = self.rodar(u"motor")
        self.assertEqual(rc, 0, saida)


class TestComplementos(Base):
    def test_mais_de_quatro_reprova(self):
        self.complementos(5)
        rc, saida = self.rodar(u"complementos")
        self.assertEqual(rc, 1)
        self.assertIn(u"máximo", saida)

    def test_justificativa_que_cita_outro_produto_reprova(self):
        u"""Correção literal da tabela de erros do pacote: copiar as abas de outro produto."""
        self.complementos(2, justificativa=u"o SonoPet tem essa aba e funciona bem")
        rc, saida = self.rodar(u"complementos")
        self.assertEqual(rc, 1)
        self.assertIn(u"SonoPet", saida)

    def test_outro_produto_citado_nos_descartados_nao_reprova(self):
        u"""O prompt do passo manda avaliar "não canibaliza outro produto do dono?" e escrever os
        descartados com o motivo. "Agenda de laudos: canibaliza o SonoPet" é a resposta CERTA, e
        reprovava: duas rodadas de claude -p de até 5400 s cada por uma frase correta."""
        self.gravar(u"complementos.md",
                    u"# Complementos\n\n## Rotina\n\nantes, durante, depois\n\n"
                    u"## Escolhidos\n\n### Carteira de laudos\n\no vidraceiro refaz toda semana\n\n"
                    u"## Descartados\n\n- Agenda de laudos: canibaliza o SonoPet\n")
        rc, saida = self.rodar(u"complementos")
        self.assertEqual(rc, 0, saida)

    def test_tres_complementos_justificados_passam(self):
        self.complementos(3)
        rc, saida = self.rodar(u"complementos")
        self.assertEqual(rc, 0, saida)

    def test_nenhum_complemento_reprova(self):
        self.complementos(0)
        self.assertEqual(self.rodar(u"complementos")[0], 1)


class TestFiltro(Base):
    u"""O filtro.json é lido pelo `condicao_ok`, que engole QUALQUER erro e devolve falso.

    Um arquivo com ```json em volta, ou com uma frase antes do {, faz o passo que pergunta ao dono
    ser PULADO em silêncio, e a fase segue 15 horas projetando um app que não fecha em um clique.
    É o anti-objetivo 1 da spec acontecendo sem ninguém ver. Daí a conferência."""

    def filtro(self, texto):
        self.gravar(u"filtro.json", texto)

    def test_json_quebrado_reprova(self):
        self.filtro(u"```json\n{\"reprovou\": false}\n```")
        rc, saida = self.rodar(u"filtro")
        self.assertEqual(rc, 1)
        self.assertIn(u"JSON", saida)

    def test_reprovou_que_e_texto_reprova(self):
        u""""false" como string é verdadeiro para o condicao_ok, que perguntaria ao dono à toa."""
        self.filtro(u'{"reprovou": "false", "motivo": ""}')
        rc, saida = self.rodar(u"filtro")
        self.assertEqual(rc, 1)
        self.assertIn(u"true ou false", saida)

    def test_sem_o_campo_reprovou_reprova(self):
        self.filtro(u'{"passou": true}')
        self.assertEqual(self.rodar(u"filtro")[0], 1)

    def test_reprovou_true_sem_motivo_reprova(self):
        self.filtro(u'{"reprovou": true, "motivo": ""}')
        rc, saida = self.rodar(u"filtro")
        self.assertEqual(rc, 1)
        self.assertIn(u"motivo", saida)

    def test_formato_certo_passa(self):
        self.filtro(u'{"reprovou": false, "motivo": "", "respostas": {"1": "sim"}}')
        rc, saida = self.rodar(u"filtro")
        self.assertEqual(rc, 0, saida)

    def test_reprovou_true_com_motivo_passa(self):
        self.filtro(u'{"reprovou": true, "motivo": "depende de o cliente estudar antes"}')
        rc, saida = self.rodar(u"filtro")
        self.assertEqual(rc, 0, saida)


class TestConcepcao(Base):
    def test_parte_faltando_reprova(self):
        self.concepcao(partes=9)
        rc, saida = self.rodar(u"concepcao")
        self.assertEqual(rc, 1)
        self.assertIn(u"Parte 10", saida)

    def test_decisao_sem_marca_reprova(self):
        self.concepcao(partes=10, marcas=False)
        rc, saida = self.rodar(u"concepcao")
        self.assertEqual(rc, 1)
        self.assertIn(u"marca", saida)

    def test_concepcao_completa_passa(self):
        self.concepcao()
        rc, saida = self.rodar(u"concepcao")
        self.assertEqual(rc, 0, saida)


class TestOComandoEmSi(Base):
    def test_modo_desconhecido_reprova_com_a_lista_dos_modos(self):
        rc, saida = self.rodar(u"inventado")
        self.assertEqual(rc, 1)
        self.assertIn(u"referencia-tecnica", saida)

    def test_arquivo_que_nao_existe_reprova_dizendo_qual(self):
        rc, saida = self.rodar(u"referencia-tecnica")
        self.assertEqual(rc, 1)
        self.assertIn(u"pesquisa-dominio.md", saida)

    def test_cada_modo_diz_o_arquivo_que_faltou(self):
        for modo, arquivo in ((u"motor", u"motor.md"), (u"complementos", u"complementos.md"),
                              (u"concepcao", u"CONCEPCAO")):
            with self.subTest(modo=modo):
                rc, saida = self.rodar(modo)
                self.assertEqual(rc, 1)
                self.assertIn(arquivo, saida)


if __name__ == "__main__":
    unittest.main()
