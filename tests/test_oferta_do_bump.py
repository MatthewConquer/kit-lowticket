# -*- coding: utf-8 -*-
"""A camada de leitura da promoção: o que a promoção precisa saber da mãe e do bloco do bump."""
import io, os, tempfile, unittest
os.environ["FILA_DIR"] = tempfile.mkdtemp(); os.environ["OFERTAS_DIR"] = tempfile.mkdtemp()
os.environ["LOGS_DIR"] = tempfile.mkdtemp()
from construcao import bumps as B, oferta_do_bump as P


def escrever(caminho, texto):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with io.open(caminho, "w", encoding="utf-8") as f: f.write(texto)


CABECALHO = u"# ORDER BUMPS\n\n## Bumps nossos\n\n"

BLOCO_DOIS_PONTOS = CABECALHO + (
    u'### ORDER BUMP 5: "+30 Cartilhas de Poda de Fruteiras"\n'
    u"**Preço: R$ 12,90**\n"
    u"**Origem do bump: nosso**\n"
    u"- **Por que venderia sozinho:** a dor é do paciente respiratório de madrugada, com termo de busca próprio.\n"
    u"- **Objeção que resolve:** poda de formação é coisa de especialista.\n")

INDICE = (u"# 08 Entregável principal\n\n## Números do índice\n"
          u"- 123 páginas no total; **101 cartilhas** de 6 blocos, 12 módulos por órgão.\n")


class TestTese(unittest.TestCase):
    def pasta(self, md):
        d = tempfile.mkdtemp(); escrever(os.path.join(d, "docs", "05-bumps.md"), md); return d

    def test_tese_com_dois_pontos(self):
        d = self.pasta(BLOCO_DOIS_PONTOS)
        t = P.tese(d, "05-30-cartilhas-de-poda-de-fruteiras")
        self.assertIn(u"paciente respiratório de madrugada", t)
        self.assertIn(u"coisa de especialista", t)

    def test_tese_como_cabecalho_solto(self):
        md = CABECALHO + (u'### ORDER BUMP 5: "+30 Cartilhas"\n**Preço: R$ 12,90**\n**Origem do bump: nosso**\n'
                          u"**Por que venderia sozinho**\n\nPúblico maior que o do principal.\n")
        self.assertIn(u"Público maior", P.tese(self.pasta(md), "05-30-cartilhas"))

    def test_tese_com_ponto_final_no_rotulo(self):
        md = CABECALHO + (u'### ORDER BUMP 5: "+30 Cartilhas"\n**Preço: R$ 12,90**\n**Origem do bump: nosso**\n'
                          u"**Por que venderia sozinho.** Tem leilão próprio.\n")
        self.assertIn(u"leilão próprio", P.tese(self.pasta(md), "05-30-cartilhas"))

    def test_tese_com_rotulo_traduzido(self):
        md = CABECALHO + (u'### ORDER BUMP 5: "+30 Fiches"\n**Preço: 4,90 €**\n**Origem do bump: nosso**\n'
                          u"- **Public vers lequel il porte le mécanisme, et pourquoi il se vendrait seul :** douleur propre.\n")
        self.assertIn(u"douleur propre", P.tese(self.pasta(md), "05-30-fiches"))

    def test_documento_legado_sem_tese_devolve_vazio(self):
        md = u"# ORDER BUMPS\n\n### ORDER BUMP 1: Checklist\n- Nome: Checklist\n- Preço: R$ 9,90\n"
        self.assertEqual(P.tese(self.pasta(md), "01-checklist"), u"")

    def test_bump_que_nao_existe_devolve_vazio(self):
        self.assertEqual(P.tese(self.pasta(BLOCO_DOIS_PONTOS), "99-nada"), u"")

    def test_bloco_devolve_o_texto_cru(self):
        d = self.pasta(BLOCO_DOIS_PONTOS)
        self.assertIn(u"**Origem do bump: nosso**", B.bloco(d, "05-30-cartilhas-de-poda-de-fruteiras"))
        self.assertEqual(B.bloco(d, "99-nada"), u"")


class TestAlvo(unittest.TestCase):
    """O alvo é a PROMESSA da oferta mãe, do jeito que a casa a escreve: '+N peça', ou o número no
    começo do título. Contagem solta no meio de um documento não é promessa, e ler qualquer número
    seguido de palavra adivinhava em um terço das ofertas reais."""

    def pasta(self, indice=None, oferta=None):
        d = tempfile.mkdtemp()
        if indice is not None: escrever(os.path.join(d, "docs", "08-entregavel.md"), indice)
        if oferta is not None: escrever(os.path.join(d, "docs", "02-oferta.md"), oferta)
        return d

    def test_le_a_linha_produto_do_indice(self):
        d = self.pasta(indice=u"**Produto:** +120 Fichas Visuais de Diagnóstico (docs/02-oferta.md).\n")
        self.assertEqual(P.alvo(d, u"+120 Fichas Visuais"), (120, u"ficha", u"docs/08-entregavel.md"))

    def test_a_linha_produto_vem_antes_do_titulo_porque_esta_no_idioma_da_oferta(self):
        """O título de uma tradução carrega a promessa em português ('+120 Fichas ... (FRANCÊS)') e o
        documento dela carrega no idioma dela: o número é o mesmo, e a peça do documento é a certa."""
        d = self.pasta(indice=u"**Produit :** +120 Fiches Visuelles de Diagnostic.\n")
        self.assertEqual(P.alvo(d, u"+120 Fichas Visuais (FRANCÊS)"), (120, u"fiche", u"docs/08-entregavel.md"))

    def test_nao_le_mais_n_de_linha_que_nao_e_a_do_produto(self):
        """O 02-oferta.md tem '+N' em cada um dos 6 bônus e em cada order bump, e o 08 tem '+N' em
        várias contas: pegar o primeiro dava '12 proibições' e '6 bônus' como tamanho da oferta."""
        d = self.pasta(indice=u"- Bônus 1: +12 Proibições do Rótulo\n- Bônus 2: +6 Checklists\n",
                       oferta=u"Bônus: +12 Proibições. Order bump: +40 Modelos.\n")
        self.assertEqual(P.alvo(d, u"Acesso Analgésicos"), (None, u"", u""))

    def test_cai_no_titulo_do_ticket(self):
        """'100 RDS Visuais Postos de Combustíveis' promete 100 RDS sem escrever o sinal de mais."""
        d = self.pasta(indice=u"# 08\nsem promessa\n")
        self.assertEqual(P.alvo(d, u"100 RDS Visuais Postos de Combustíveis"), (100, u"rds", u"título da oferta"))

    def test_o_titulo_vale_com_o_mais_no_meio(self):
        d = self.pasta(indice=u"# 08\nsem promessa\n")
        self.assertEqual(P.alvo(d, u"ATLAS DE PODA DE FRUTEIRAS: +100 CARTILHAS VISUAIS"),
                         (100, u"cartilha", u"título da oferta"))

    def test_sem_promessa_em_lugar_nenhum_recusa(self):
        d = self.pasta(indice=u"# 08\nsem promessa\n", oferta=u"# Oferta\nPromessa: Atlas Visual\n")
        self.assertEqual(P.alvo(d, u"Pack Profissional de AutoCAD"), (None, u"", u""))

    def test_a_linha_produto_sem_o_mais_tambem_vale(self):
        d = self.pasta(indice=u"**Produto:** 100 RDS Visuais para Postos de Combustíveis.\n")
        self.assertEqual(P.alvo(d, u"Pack"), (100, u"rds", u"docs/08-entregavel.md"))

    def test_produto_completo_nao_e_a_linha_do_produto(self):
        """'**Produto completo: 001 a 124, sem salto.** Todas as páginas da seção 2 estão em...' é a
        conta das páginas geradas, e dava (2, 'estão') como tamanho da oferta."""
        d = self.pasta(indice=u"**Produto completo: 001 a 124, sem salto.** Todas as páginas da seção 2 estão lá.\n")
        self.assertEqual(P.alvo(d, u"+120 Fichas Visuais"), (120, u"ficha", u"título da oferta"))

    def test_peca_que_nao_esta_no_plural_vira_peca(self):
        """'**Produto:** \\"80 Orchard Pruning Diagrams\\"' põe a peça no fim, à inglesa, e a palavra
        depois do número é o assunto. O número é o que manda no fluxo; a unidade é palavra de frase."""
        d = self.pasta(indice=u'**Produto:** "80 Orchard Pruning Diagrams"\n')
        self.assertEqual(P.alvo(d, u"Figueira (INGLÊS)"), (80, u"peça", u"docs/08-entregavel.md"))

    def test_peca_no_plural_em_qualquer_dos_quatro_idiomas(self):
        for linha, esperado in ((u"**Produto:** +120 Diagnostics Visuels", u"diagnostic"),
                                (u"**Produto:** +100 Guías Visuales", u"guía"),
                                (u"**Produto:** +100 RDS Visuais", u"rds"),
                                (u"**Produto:** +30 Cortes de Salmão", u"corte")):
            self.assertEqual(P.alvo(self.pasta(indice=linha + u"\n"), u"x")[1], esperado, linha)

    # As linhas abaixo são as que fizeram o alvo adivinhar nas ofertas reais, copiadas de lá. Em todas
    # a resposta certa é recusar: o número é lido da promessa ou não existe, nunca é palpite.
    def test_nao_adivinha_do_comando_de_build(self):
        d = self.pasta(indice=u"- **Build:** `python3 src/entregavel/build.py` gera Entregavel/\n")
        self.assertEqual(P.alvo(d, u"Pack"), (None, u"", u""))

    def test_nao_adivinha_do_tamanho_da_folha(self):
        d = self.pasta(indice=u"- Saída: A4 retrato, 1024 x 1536 px\n")
        self.assertEqual(P.alvo(d, u"Ficha de Decisao"), (None, u"", u""))

    def test_nao_adivinha_da_contagem_de_refs(self):
        d = self.pasta(indice=u"- as 12 folhas de refs/paginas/ entram como _REF\n")
        self.assertEqual(P.alvo(d, u"Pack"), (None, u"", u""))

    def test_nao_usa_contagem_em_negrito_do_meio_do_documento(self):
        """'**3 dígitos**' e '**82 prompts**' são negrito de documento, não promessa de oferta."""
        d = self.pasta(indice=u"- numeração de **3 dígitos**; o build gera **82 prompts** nesta fase.\n")
        self.assertEqual(P.alvo(d, u"Pack Profissional de AutoCAD"), (None, u"", u""))

    def test_zero_nao_e_contagem(self):
        d = self.pasta(indice=u"- a oferta tem +0 faltas\n")
        self.assertEqual(P.alvo(d, u"Pack"), (None, u"", u""))

    def test_pagina_nao_e_peca(self):
        d = self.pasta(indice=u"**Produto:** +123 páginas no total, +100 Cartilhas Visuais.\n")
        self.assertEqual(P.alvo(d, u"Atlas"), (100, u"cartilha", u"docs/08-entregavel.md"))


class TestPlanilha(unittest.TestCase):
    def pasta(self, *arquivos):
        d = tempfile.mkdtemp()
        for rel in arquivos: escrever(os.path.join(d, *rel.split("/")), u"x")
        return d

    def test_xlsx_na_pasta_do_bump_e_planilha(self):
        d = self.pasta("Bumps/03-planilha/03-planilha.xlsx", "Bumps/03-planilha/03-planilha.pdf")
        self.assertTrue(P.planilha(d, "03-planilha"))

    def test_so_pdf_nao_e_planilha(self):
        d = self.pasta("Bumps/05-cartilhas/05-cartilhas.pdf")
        self.assertFalse(P.planilha(d, "05-cartilhas"))

    def test_docx_nao_e_planilha(self):
        d = self.pasta("Bumps/01-laudos/01-laudos.pdf", "Bumps/01-laudos/laudos.docx")
        self.assertFalse(P.planilha(d, "01-laudos"))


class TestHeadlineEModelagem(unittest.TestCase):
    def test_troca_o_numero_do_nome_pelo_alvo(self):
        self.assertEqual(P.headline(u"+30 Cartilhas de Poda de Fruteiras", 101),
                         u"+101 Cartilhas de Poda de Fruteiras")

    def test_troca_so_o_primeiro_numero_do_nome(self):
        self.assertEqual(P.headline(u"+30 Cartilhas de Poda de Fruteiras em 30 Minutos", 101),
                         u"+101 Cartilhas de Poda de Fruteiras em 30 Minutos")

    def test_nome_sem_numero_fica_igual(self):
        self.assertEqual(P.headline(u"Mapa do Boi para Churrascaria", 120),
                         u"Mapa do Boi para Churrascaria")

    def test_a_unidade_sai_do_nome_do_bump_quando_ela_nao_e_a_da_mae(self):
        """O bump de DOCX entrega modelo de laudo, e a mãe entrega cartilha: quem manda é a unidade do bump."""
        self.assertEqual(P.unidade_do_bump(u"+40 Modelos de Laudo de Poda de Videira", u"cartilha"),
                         u"modelo de laudo")

    def test_a_unidade_igual_a_da_mae_fica_a_da_mae(self):
        """'cartilha de poda de fruteiras' seria a mesma peça com nome mais comprido: não ganha nada e desalinha a promessa."""
        self.assertEqual(P.unidade_do_bump(u"+30 Cartilhas de Poda de Fruteiras", u"cartilha"), u"cartilha")

    def test_a_unidade_cai_na_da_mae_quando_o_nome_nao_tem_peca(self):
        self.assertEqual(P.unidade_do_bump(u"Mapa do Boi para Churrascaria", u"cartilha"), u"cartilha")

    def test_a_unidade_de_nome_em_ingles_fica_a_da_mae(self):
        """Em inglês a peça vem DEPOIS do assunto ('40 Clock Diagnostics'), então a primeira palavra é o
        assunto e não a peça: ler ali daria 'clock', e o preâmbulo diria 'esta oferta entrega 80 clock'."""
        for nome in (u"+40 Clock Diagnostics", u"+40 Pocket Watch Diagnostics",
                     u"+28 Projector Diagnostics by Symptom", u"500 Ready Made Lines"):
            self.assertEqual(P.unidade_do_bump(nome, u"diagnóstico"), u"diagnóstico", nome)

    def test_a_unidade_do_bump_so_troca_na_forma_peca_de_complemento(self):
        self.assertEqual(P.unidade_do_bump(u"+40 Modelos de Laudo de Poda de Videira", u"cartilha"), u"modelo de laudo")
        self.assertEqual(P.unidade_do_bump(u"+30 Checklists", u"cartilha"), u"cartilha")


class TestQuartaMudanca(unittest.TestCase):
    """O texto do bump fala de dentro da oferta de origem, e isso precisa sair junto com o rótulo.

    A 02-atlas-...-b05 saiu com a página 002 dizendo "Os mesmos 6 blocos das cartilhas do abdômen", e a
    002 está no carrossel da página de vendas. Quem compra esta oferta nunca comprou a de origem. O agente
    viu o problema e deixou como estava, citando a instrução: "ficou porque só três mudanças foram
    autorizadas". Então a instrução é que estava errada.
    """

    def bump(self):
        return {"id": "05-torax", "nome": u"+30 Cartilhas de Tórax", "preco": u"R$ 12,90", "paginas": 32,
                "tese": u"dor própria", "descricao": u""}

    def test_manda_tirar_a_frase_que_trata_a_oferta_de_origem_como_ja_comprada(self):
        txt = P.instrucoes(self.bump(), "/ofertas/CONSTRUCAO/atlas", 100, u"cartilha")
        self.assertIn(u"quatro mudanças e só elas", txt)
        self.assertNotIn(u"três mudanças e só elas", txt)
        self.assertIn(u"quem compra esta oferta não comprou aquela", txt)

    def test_continua_pedindo_as_tres_de_antes(self):
        txt = P.instrucoes(self.bump(), "/ofertas/CONSTRUCAO/atlas", 100, u"cartilha")
        for pedaco in (u"MATERIAL COMPLEMENTAR", u"cor de identidade do bump", u"rodapé"):
            self.assertIn(pedaco, txt, pedaco)


class TestEstiloDaMae(unittest.TestCase):
    """Onze das 24 mães com bump pronto têm estilo_entregavel igual a 'concorrente', que quer dizer
    'ingira as páginas dele e grave um estilo novo'. Herdar essa palavra é falso numa promoção: ela não
    reingere nada, usa a folha que a mãe já ingeriu, e o nome dela está no docs/07-estilo.md."""

    def pasta(self, estilo=None):
        d = tempfile.mkdtemp()
        if estilo is not None: escrever(os.path.join(d, "docs", "07-estilo.md"), estilo)
        return d

    def test_le_o_estilo_escolhido_do_documento_da_mae(self):
        d = self.pasta(u"# 07 · Estilo do entregável\n\n"
                       u"**Estilo escolhido:** `exemplo/100-cartilhas-de-poda-de-fruteiras`\n"
                       u"(escolha do operador: entregável = concorrente; estilo novo ingerido no vault)\n")
        self.assertEqual(P.estilo_da_mae(d), u"exemplo/100-cartilhas-de-poda-de-fruteiras")

    def test_sem_o_documento_devolve_vazio(self):
        self.assertEqual(P.estilo_da_mae(tempfile.mkdtemp()), u"")

    def test_sem_a_linha_do_estilo_escolhido_devolve_vazio(self):
        self.assertEqual(P.estilo_da_mae(self.pasta(u"# 07\n\nainda sem estilo ingerido\n")), u"")


class TestDescricao(unittest.TestCase):
    def pasta(self, md):
        d = tempfile.mkdtemp(); escrever(os.path.join(d, "docs", "05-bumps.md"), md); return d

    def test_le_a_descricao_do_bump(self):
        """O cartão mostra a descrição no lugar da tese quando a tese não existe, que é o caso dos
        bumps do concorrente e dos documentos legados."""
        md = (CABECALHO + u'### ORDER BUMP 5: "+30 Cartilhas"\n**Preço: R$ 12,90**\n'
              u"**Origem do bump: concorrente (abc)**\n"
              u"- **Descrição:** o mesmo bump que ele vende, movido para o tórax.\n")
        self.assertIn(u"movido para o tórax", P.descricao(self.pasta(md), "05-30-cartilhas"))

    def test_sem_descricao_devolve_vazio(self):
        self.assertEqual(P.descricao(self.pasta(BLOCO_DOIS_PONTOS), "05-30-cartilhas-de-poda-de-fruteiras"), u"")

    def test_modelagem_sintetizada(self):
        b = {"n": 5, "id": "05-cartilhas", "nome": u"+30 Cartilhas de Poda de Fruteiras",
             "preco": u"R$ 12,90", "origem": u"nosso"}
        m = P.modelagem(b, u"dor própria de madrugada", 101)
        self.assertEqual(m["n"], "b05")
        self.assertEqual(m["rank"], "DO BUMP")
        self.assertEqual(m["nome"], u"+30 Cartilhas de Poda de Fruteiras")
        self.assertEqual(m["headline"], u"+101 Cartilhas de Poda de Fruteiras")
        self.assertIn(u"dor própria de madrugada", m["quem_compra"])
        self.assertIn(u"checkout", m["vantagem"])

    def test_modelagem_sem_tese_deixa_quem_compra_vazio(self):
        b = {"n": 1, "id": "01-checklist", "nome": u"Checklist", "preco": u"R$ 9,90", "origem": u"nosso"}
        self.assertEqual(P.modelagem(b, u"", 50)["quem_compra"], u"")


if __name__ == "__main__":
    unittest.main()
