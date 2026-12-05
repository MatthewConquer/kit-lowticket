# -*- coding: utf-8 -*-
"""Onda 2 das regras de página (01/10/2026): a seção do que se recebe termina nos bullets, e a seção
de bônus não fecha com a conta do valor deles.

Os casos deste arquivo são os que existem de verdade nas 46 páginas, copiados literalmente. A
variedade é o motivo de a regra ser cirúrgica em vez de um regex solto:

  1. <p class="center" ...>Os seis bônus somam R$ 242,00 em 48 páginas e entram de graça...</p>
  2. <p ...>💰 VALOR TOTAL DOS BÔNUS: R$ 195,40<br>💰 VALOR DE TUDO ...: R$ 343,30</p>
  3. <p ...>Valor total do que está dentro: R$ 343,30. Você paga hoje R$ 37,90...</p>
  4. <div class="assure"><span class="ck">✓</span><p>Os seis bônus somam R$ 196,00. ...</p></div>
  5. <p class="sub">Con el Plan Completo entran seis piezas más, ... Los 6 bonos suman US$ 58.00
     de material y entran completos en el Plan Completo.</p>

Os quatro primeiros são parágrafos que só existem para somar: saem inteiros. O quinto tem copy boa
antes da conta, então sai só a frase, e é esse que impede a regra de ser "apague o parágrafo".

A pílula <div class="pill">🎁 6 Bonos Exclusivos, valor total US$ 86.40</div> NÃO é tocada: é a
etiqueta que nomeia quantos bônus existem, não a frase de fechamento, e apagá-la tira a contagem.
"""
import os, re, sys, tempfile, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from construcao import conformar_pagina as C


def pag(corpo, lang="pt-BR"):
    return u'<!doctype html><html lang="%s"><body>%s</body></html>' % (lang, corpo)


class TestSomaDosBonus(unittest.TestCase):
    def test_tira_a_frase_que_o_operador_citou(self):
        h = pag(u'<p class="center" style="margin-top:30px;font-size:16px;font-weight:700">'
                u'Os seis bônus somam R$ 242,00 em 48 páginas e entram de graça no Plano Completo.</p>')
        novo = C.sem_soma_dos_bonus(h, [])
        self.assertNotIn(u"somam", novo)
        self.assertNotIn(u"242,00", novo)

    def test_tira_o_bloco_de_valor_total_com_br(self):
        h = pag(u'<p class="center" style="font-weight:700">💰 VALOR TOTAL DOS BÔNUS: R$ 195,40<br>'
                u'💰 VALOR DE TUDO (100 lâminas mais 6 bônus): R$ 343,30</p>')
        novo = C.sem_soma_dos_bonus(h, [])
        self.assertNotIn(u"VALOR TOTAL", novo)
        self.assertNotIn(u"343,30", novo)

    def test_tira_em_espanhol_e_ingles(self):
        for texto in (u'<p class="center">💰 VALOR TOTAL DE LOS BONOS: US$ 83.00</p>',
                      u'<p class="center">The six bonuses add up to $86.40 and come free.</p>'):
            novo = C.sem_soma_dos_bonus(pag(texto), [])
            self.assertNotIn(u"$", novo, texto)

    def test_o_bloco_assure_que_so_sobra_toco_sai_inteiro(self):
        u"""Era aqui que estava o comportamento que o operador reprovou em 01/10/2026.

        O código tirava a conta e deixava "No plano completo eles entram por R$ 10,00 a mais", que
        aponta para a frase que acabou de sair. A caixa do ✓ é o bullet de economia e precisa de uma
        frase que se sustente sozinha, escrita pelo passo de copy. O caso completo está em
        TestBulletDeEconomia."""
        h = pag(u'<div class="assure"><span class="ck">✓</span><p>Os seis bônus somam R$ 196,00. '
                u'No plano completo eles entram por R$ 10,00 a mais.</p></div>')
        novo = C.sem_soma_dos_bonus(h, [])
        self.assertNotIn(u"somam", novo)
        self.assertNotIn(u"196,00", novo)
        self.assertNotIn(u'class="assure"', novo)

    def test_paragrafo_com_copy_boa_perde_so_a_frase(self):
        """O caso que impede a regra de ser 'apague o parágrafo': há copy antes da conta."""
        h = pag(u'<p class="sub">Con el Plan Completo entran seis piezas más, y ninguna repite lo que ya '
                u'viene dentro de las fichas. Los 6 bonos suman US$ 58.00 de material y entran completos '
                u'en el Plan Completo.</p>', lang="es")
        novo = C.sem_soma_dos_bonus(h, [])
        self.assertIn(u"ninguna repite lo que ya viene dentro de las fichas", novo)
        self.assertNotIn(u"suman", novo)
        self.assertNotIn(u"58.00", novo)
        self.assertIn(u'<p class="sub">', novo)

    def test_a_pilula_que_conta_os_bonus_fica(self):
        h = pag(u'<div class="pill">🎁 6 Bonos Exclusivos, valor total US$ 86.40</div>')
        self.assertEqual(C.sem_soma_dos_bonus(h, []), h)

    def test_o_valor_de_um_bonus_sozinho_fica(self):
        """'Valor: R$ 47,00 GRÁTIS' é a etiqueta de cada card, não a soma de todos."""
        h = pag(u'<div class="bonus"><p class="valor">Valor: R$ 47,00 <b>GRÁTIS</b></p></div>')
        self.assertEqual(C.sem_soma_dos_bonus(h, []), h)

    def test_preco_do_plano_fica(self):
        h = pag(u'<div class="plan full"><p class="price">R$ 37,90</p><p>Pagamento único</p></div>')
        self.assertEqual(C.sem_soma_dos_bonus(h, []), h)

    def test_rodar_duas_vezes_da_no_mesmo(self):
        h = pag(u'<p class="center">Os seis bônus somam R$ 242,00 e entram de graça.</p><p>fica</p>')
        uma = C.sem_soma_dos_bonus(h, [])
        self.assertEqual(uma, C.sem_soma_dos_bonus(uma, []))
        self.assertIn(u"<p>fica</p>", uma)

    def test_avisa_o_que_tirou(self):
        avisos = []
        C.sem_soma_dos_bonus(pag(u'<p class="center">Os seis bônus somam R$ 242,00.</p>'), avisos)
        self.assertTrue(avisos)
        self.assertIn(u"bônus", avisos[0].lower())


class TestFimDaSecaoDoQueRecebe(unittest.TestCase):
    def secao(self, extra, lang="pt-BR"):
        return pag(u'<section><h2>TUDO QUE VOCÊ VAI RECEBER</h2><ul><li>✓ um</li><li>✓ dois</li></ul>'
                   u'<a class="cta" href="#">Quero meu acesso agora</a>%s</section>' % extra, lang=lang)

    def test_tira_o_paragrafo_de_preco_depois_do_cta(self):
        h = self.secao(u'<p>Uma peça repintada custa de R$ 800,00 a R$ 1.500,00 e sai do seu bolso. '
                       u'O mapa completo custa R$ 37,90, menos que a sua lavagem mais barata.</p>')
        novo = C.receber_termina_nos_bullets(h, [])
        self.assertNotIn(u"800,00", novo)
        self.assertNotIn(u"37,90", novo)
        self.assertIn(u"Quero meu acesso agora", novo)
        self.assertIn(u"<li>✓ dois</li>", novo)

    def test_tira_varios_paragrafos_de_rabo(self):
        h = self.secao(u'<p>No próximo carro que entrar no seu box você já aplica pela folha.</p>'
                       u'<p>E devolve a peça sem uma marca, por R$ 37,90.</p>')
        novo = C.receber_termina_nos_bullets(h, [])
        self.assertNotIn(u"37,90", novo)
        self.assertNotIn(u"próximo carro", novo)

    def test_secao_que_ja_termina_no_cta_nao_muda(self):
        h = self.secao(u"")
        self.assertEqual(C.receber_termina_nos_bullets(h, []), h)

    def test_nao_mexe_em_outra_secao(self):
        h = pag(u'<section><h2>GARANTIA</h2><ul><li>✓ um</li></ul>'
                u'<p>Você tem 30 dias para pedir reembolso, custe o que custar: R$ 0,00 de risco.</p></section>')
        self.assertEqual(C.receber_termina_nos_bullets(h, []), h)

    def test_vale_nos_quatro_idiomas(self):
        for lang, titulo in (("es", u"TODO LO QUE VAS A RECIBIR"), ("fr-FR", u"TOUT CE QUE VOUS RECEVEZ"),
                             ("en-US", u"EVERYTHING YOU GET")):
            h = pag(u'<section><h2>%s</h2><ul><li>um</li></ul><a class="cta" href="#">CTA</a>'
                    u'<p>It costs $37.90 today.</p></section>' % titulo, lang=lang)
            self.assertNotIn(u"37.90", C.receber_termina_nos_bullets(h, []), lang)

    def test_rodar_duas_vezes_da_no_mesmo(self):
        h = self.secao(u'<p>custa R$ 37,90 hoje.</p>')
        uma = C.receber_termina_nos_bullets(h, [])
        self.assertEqual(uma, C.receber_termina_nos_bullets(uma, []))


if __name__ == "__main__":
    unittest.main()


class TestNaoTocaOCardDoPlano(unittest.TestCase):
    u"""O card do plano traz "Valeur totale : 115,30 €" e bullets "🎁 Bonus #1". Sem guarda, ele conta
    como um bloco em que tudo soma e sai inteiro, levando bullets, preço e botão.

    Foi o que a medição nas 46 páginas mostrou: 31 delas perdiam o card do plano completo. O card não
    tem um único ponto final, então o corte por frase devolve o card todo como "uma frase", e essa
    frase soma. Os casos do topo deste arquivo são parágrafos de 100 a 300 caracteres; nenhum deles
    tinha a forma do card, e foi por isso que a suíte passou com o defeito dentro."""

    CARD = (u'<div class="plan full"><span class="badge">⚡ Le plus vendu</span>'
            u'<h3 class="title">PACK COMPLET</h3>'
            u'<ul><li>+100 Guides de Paramètres d’Usinage</li>'
            u'<li>🎁 Bonus #1 : Le copeau ne ment jamais</li>'
            u'<li>🎁 Bonus #6 : À sec, arrosé ou lubrifié</li>'
            u'<li>Accès immédiat et à vie</li></ul>'
            u'<p class="was">Valeur totale : 115,30 €</p><p class="price">14,90 €</p>'
            u'<p style="font-size:15px">Paiement unique<br><b>✓ Vous économisez 100,40 €</b></p>'
            u'<a href="#COLOCAR-CHECKOUT-COMPLETO" class="cta sm">ACCÈS IMMÉDIAT ET À VIE</a></div>')

    def test_o_card_inteiro_fica(self):
        h = pag(self.CARD, lang="fr-FR")
        self.assertEqual(C.sem_soma_dos_bonus(h, []), h)

    def test_o_preco_os_bullets_e_o_botao_ficam(self):
        novo = C.sem_soma_dos_bonus(pag(self.CARD, lang="fr-FR"), [])
        for pedaco in (u"14,90 €", u"Valeur totale : 115,30 €", u"ACCÈS IMMÉDIAT ET À VIE",
                       u"Bonus #1", u"Vous économisez 100,40 €"):
            self.assertIn(pedaco, novo, pedaco)

    def test_nao_avisa_o_que_nao_fez(self):
        avisos = []
        C.sem_soma_dos_bonus(pag(self.CARD, lang="fr-FR"), avisos)
        self.assertEqual(avisos, [])

    def test_bloco_longo_sem_ponto_final_nao_sai(self):
        u"""Sem pontuação, o bloco inteiro é "uma frase" só, e um bloco longo assim nunca é a conta
        dos bônus: é seção, é card, é lista. O teto de tamanho é a segunda guarda, para o caso de um
        bloco sem bullet e sem preço."""
        h = pag(u'<div>Os bônus deste pacote cobrem tudo o que aparece na bancada e o valor total do '
                u'material avulso passa de R$ 900,00 quando se compra peça por peça em qualquer loja '
                u'da cidade, sem contar o frete e o tempo que se perde procurando cada item certo '
                u'para cada máquina diferente da oficina, uma por uma, prateleira por prateleira</div>')
        self.assertEqual(C.sem_soma_dos_bonus(h, []), h)

    def test_bloco_com_bullet_nao_sai_nem_com_ponto_final(self):
        u"""A lista do que o plano entrega pode ter frase com ponto e com a soma dentro. Bloco com
        <ul> não é a frase de fechamento dos bônus."""
        h = pag(u'<div class="caixa"><p>Os seis bônus somam R$ 242,00.</p>'
                u'<ul><li>Bônus 1.</li><li>Bônus 2.</li></ul></div>')
        novo = C.sem_soma_dos_bonus(h, [])
        self.assertIn(u"<ul>", novo)
        self.assertIn(u"Bônus 2.", novo)


class TestBulletDeEconomia(unittest.TestCase):
    u"""A caixa do ✓ embaixo dos dois planos é o bullet de economia, e as 46 páginas mostram que a
    casa já escreve ela do jeito certo na grande maioria: uma comparação de custo no mundo da persona
    ("Una sola tarjeta madre condenada por error cuesta más que el Plan Completo", "Uma única manhã
    sem ter o que falar custa mais que a pasta inteira"). Sete páginas fogem disso e fazem conta.

    Tirar a conta não pode deixar um toco no lugar. Em 09-60-mapas a caixa era "Os seis bônus somam
    R$ 196,00. No plano completo eles entram por R$ 10,00 a mais.": tirando a primeira frase, "eles"
    fica apontando para o nada. Quando o que sobra começa assim, a caixa inteira sai, e quem escreve
    a frase nova é o agente, pela regra do prompt (regra do operador, 01/10/2026)."""

    def test_a_comparacao_criativa_fica_intacta(self):
        h = pag(u'<div class="assure"><span class="ck">✓</span><p>Uma única manhã sem ter o que falar '
                u'custa mais que a pasta inteira. O ano todo de conversa vem junto.</p></div>')
        self.assertEqual(C.sem_soma_dos_bonus(h, []), h)

    def test_a_comparacao_fica_e_a_soma_sai(self):
        h = pag(u'<div class="assure"><span class="ck">✓</span><p>Uma dose errada custa mais que o '
                u'plano completo. Os seis bônus somam R$ 196,00.</p></div>')
        novo = C.sem_soma_dos_bonus(h, [])
        self.assertIn(u"Uma dose errada custa mais que o plano completo.", novo)
        self.assertNotIn(u"196,00", novo)
        self.assertIn(u'class="assure"', novo)

    def test_o_toco_com_pronome_orfao_leva_a_caixa_junto(self):
        u"""O caso real da 09-60-mapas: sem a primeira frase, "eles" não aponta para nada."""
        h = pag(u'<div class="assure"><span class="ck">✓</span><p>Os seis bônus somam R$ 196,00. '
                u'No plano completo eles entram por R$ 10,00 a mais.</p></div>')
        novo = C.sem_soma_dos_bonus(h, [])
        self.assertNotIn(u"196,00", novo)
        self.assertNotIn(u"eles entram", novo)
        self.assertNotIn(u'class="assure"', novo)

    def test_o_aviso_diz_que_e_o_bullet_de_economia(self):
        avisos = []
        C.sem_soma_dos_bonus(pag(u'<div class="assure"><span class="ck">✓</span><p>Os seis bônus '
                                 u'somam R$ 196,00. No plano completo eles entram por R$ 10,00 a '
                                 u'mais.</p></div>'), avisos)
        self.assertTrue(any(u"bullet de economia" in a for a in avisos), avisos)

    def test_toco_orfao_em_espanhol_e_em_frances(self):
        for corpo, fora in (
            (u'<div class="assure"><span class="ck">✓</span><p>Los 6 bonos suman US$ 58.00. Ellos '
             u'entran completos en el Plan Completo.</p></div>', u"Ellos entran"),
            (u'<div class="assure"><span class="ck">✓</span><p>Les six bonus totalisent 115,30 €. '
             u'Ils entrent sans supplément dans le Pack Complet.</p></div>', u"Ils entrent"),
        ):
            novo = C.sem_soma_dos_bonus(pag(corpo), [])
            self.assertNotIn(fora, novo)
            self.assertNotIn(u'class="assure"', novo)

    def test_frase_que_sobra_e_inteira_nao_leva_a_caixa(self):
        u"""Sobrar uma frase que se sustenta sozinha não é toco: a caixa fica, só a conta sai."""
        h = pag(u'<div class="assure"><span class="ck">✓</span><p>Só a pilha de bônus vale R$ 212,00. '
                u'Por R$ 10,00 a mais você leva a legenda visual e o glossário.</p></div>')
        novo = C.sem_soma_dos_bonus(h, [])
        self.assertIn(u"Por R$ 10,00 a mais você leva a legenda visual e o glossário.", novo)
        self.assertIn(u'class="assure"', novo)
        self.assertNotIn(u"212,00", novo)


def recebe(corpo, titulo=u"TUDO O QUE VOCÊ VAI RECEBER"):
    u"""A seção do que o comprador recebe, no formato do template."""
    return pag(u'<section class="cream-warm"><div class="wrap center"><h2>%s</h2>'
               u'<div class="deliver">%s</div></div></section>' % (titulo, corpo))


class TestPrecoDentroDoCard(unittest.TestCase):
    u"""Nenhuma menção de preço dentro do card do que se recebe (regra do operador, 01/10/2026).

    A regra irmã corta o que vem DEPOIS do botão. Esta cuida do meio do card, e o levantamento nas 46
    páginas achou o preço em três formas, todas aqui copiadas: o rótulo que já traz o número, o par
    rótulo mais valor, e o bullet que cita o valor. Uma delas é o próprio exemplo que o operador deu
    na regra (a peça repintada), que tinha sobrado porque está antes do botão."""

    def test_o_rotulo_que_ja_traz_o_preco_sai(self):
        h = recebe(u'<ul><li><b>✓</b><span>Acesso vitalício</span></li></ul><hr>'
                   u'<p class="spec-label">Valor do pacote principal: R$60,00</p>')
        novo = C.receber_sem_preco(h, [])
        self.assertNotIn(u"R$60,00", novo)
        self.assertNotIn(u"Valor do pacote principal", novo)
        self.assertIn(u"Acesso vitalício", novo)

    def test_o_par_rotulo_e_valor_sai_inteiro(self):
        u"""Tirar só o valor deixaria "VALOR DO PRODUTO PRINCIPAL" apontando para o nada."""
        h = recebe(u'<ul><li><b>✓</b><span>Versão para imprimir</span></li></ul><hr>'
                   u'<p class="spec-label">Valor do produto principal</p>'
                   u'<p style="font-size:15px">R$ 147,90 se comprado separadamente.</p>'
                   u'<p class="spec-label">Por onde começar</p>'
                   u'<p style="font-size:15px">Ainda hoje você lê o Protocolo de Varredura.</p>')
        novo = C.receber_sem_preco(h, [])
        self.assertNotIn(u"147,90", novo)
        self.assertNotIn(u"Valor do produto principal", novo)
        self.assertIn(u"Por onde começar", novo)
        self.assertIn(u"Ainda hoje você lê o Protocolo de Varredura.", novo)

    def test_o_bullet_que_so_fala_de_preco_sai_e_os_outros_ficam(self):
        h = recebe(u'<ul><li><b>✓</b><span>PDF digital mais Área de Membros</span></li>'
                   u'<li><b>✓</b><span>Cada mapa visual vale R$ 2,00. São mais de 60 mapas, '
                   u'R$ 120,00 em material de consulta</span></li>'
                   u'<li><b>✓</b><span>Acesso imediato e vitalício</span></li></ul>')
        novo = C.receber_sem_preco(h, [])
        self.assertNotIn(u"R$ 2,00", novo)
        self.assertNotIn(u"120,00", novo)
        self.assertIn(u"PDF digital mais Área de Membros", novo)
        self.assertIn(u"Acesso imediato e vitalício", novo)

    def test_bullet_que_fica_so_com_o_visto_sai_inteiro(self):
        u"""O ✓ mora num <b> separado do texto: tirando a frase do preço, sobrava o ✓ sozinho na
        lista, e a página mostrava dois vistos seguidos."""
        h = recebe(u'<ul><li><b>✓</b><span>PDF digital mais Área de Membros</span></li>'
                   u'<li><b>✓</b><span>Cada mapa visual vale R$ 2,00. São mais de 60 mapas, '
                   u'R$ 120,00 em material de consulta</span></li></ul>')
        novo = C.receber_sem_preco(h, [])
        self.assertNotIn(u"R$ 2,00", novo)
        self.assertEqual(novo.count(u"✓"), 1, novo)

    def test_o_bullet_com_conteudo_perde_so_a_frase_do_preco(self):
        u"""m01-soldamundial em francês: a primeira frase é entrega, a segunda é preço."""
        h = recebe(u'<ul><li><b>✓</b><span>En A4, prête à imprimer et à poser sur l\'établi. '
                   u'Valeur des 60 fiches : 39,00 €</span></li></ul>',
                   titulo=u"VOYEZ TOUT CE QUE VOUS RECEVEZ AUJOURD'HUI")
        novo = C.receber_sem_preco(h, [])
        self.assertIn(u"En A4, prête à imprimer et à poser sur l'établi.", novo)
        self.assertNotIn(u"39,00", novo)
        self.assertNotIn(u"Valeur des 60 fiches", novo)

    def test_a_peca_repintada_sai_mesmo_antes_do_botao(self):
        u"""O exemplo que o operador deu na regra. Ele está ANTES do CTA, então a regra irmã (que
        corta depois do botão) não o alcançava."""
        h = recebe(u'<ul><li><b>✓</b><span>Download para uso offline</span></li></ul>'
                   u'<p style="margin-top:28px">Uma peça repintada custa de R$ 800,00 a R$ 1.500,00 e '
                   u'sai do seu bolso. O mapa completo custa R$ 37,90, menos que a sua lavagem mais '
                   u'barata.</p><a href="#planos" class="cta">Quero meu acesso agora</a>')
        novo = C.receber_sem_preco(h, [])
        self.assertNotIn(u"800,00", novo)
        self.assertNotIn(u"37,90", novo)
        self.assertIn(u"Download para uso offline", novo)
        self.assertIn(u"Quero meu acesso agora", novo)

    def test_fora_dessa_secao_nada_e_tocado(self):
        u"""O card do plano é feito de preço. Ele não está nesta seção e não se mexe."""
        h = pag(u'<section class="cream-warm" id="planos"><div class="wrap center">'
                u'<h2>ESCOLHA A MELHOR OPÇÃO PARA VOCÊ</h2>'
                u'<p class="was">Valor: R$141,90</p><p class="price">R$ 27,90</p>'
                u'<a href="#x" class="cta sm">QUERO SÓ O BÁSICO</a></div></section>')
        self.assertEqual(C.receber_sem_preco(h, []), h)

    def test_o_aviso_conta_quantas_sairam(self):
        avisos = []
        C.receber_sem_preco(recebe(u'<p class="spec-label">Valor do pacote: R$47,90</p>'
                                   u'<p>Uma peça repintada custa R$ 800,00.</p>'), avisos)
        self.assertTrue(any(u"preço" in a for a in avisos), avisos)
        self.assertIn(u"2", u" ".join(avisos))

    def test_secao_sem_preco_nao_muda_nada(self):
        h = recebe(u'<ul><li><b>✓</b><span>Acesso imediato e vitalício</span></li>'
                   u'<li><b>✓</b><span>Versão para imprimir</span></li></ul>'
                   u'<a href="#planos" class="cta">Quero meu acesso agora</a>')
        self.assertEqual(C.receber_sem_preco(h, []), h)
