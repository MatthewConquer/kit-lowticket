# -*- coding: utf-8 -*-
"""Order bumps no painel: o parser do docs/05-bumps.md, o cartão da construção e a ação que produz
o material só dos bumps que o operador marcou.

Os legados (MD_CADERNO, MD_GUIAS, MD_APIS, MD_MATERIAS, MD_COLMEIA_ES, MD_GUIA_OB) são moldes inventados
aqui, de poda de fruteiras e de apicultura: cada um reproduz uma FORMA de docs/05-bumps.md que o parser tem
de aguentar (cabeçalho com e sem numeração, preço pendurado no cabeçalho, ideia descartada no próprio
arquivo, ficha sem preço, bump sem preço, copy corrida contra copy em campos, nome repetido, moeda fora do
padrão). A forma é o que o teste mede; o assunto e ficção, e nenhum molde sai de documento de oferta."""
import io, json, os, shutil, subprocess, sys, tempfile, unittest
os.environ["FILA_DIR"] = tempfile.mkdtemp(); os.environ["OFERTAS_DIR"] = tempfile.mkdtemp(); os.environ["LOGS_DIR"] = tempfile.mkdtemp()
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock
from motor import config as _cfg
from construcao import bumps as B
from construcao import checkout_bumps as CB
from painel import dados as D, servidor, telas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKOUTS = os.path.join(RAIZ, "tests", "dados", "checkout")

MD = u"""# 05 · Order Bumps · Cartilhas de Poda de Fruteiras

**Rodada de order bumps do checkout.**

| Ideia | Nome | Vetor | Veredicto |
|---|---|---|---|
| A | Kit do Corte | Resolução de dor | **Aprovada (OB1, escolhido)** |

---

### ORDER BUMP 1 · "Kit do Corte de Macieira" [RESOLUÇÃO DE DOR]
**Preço: R$14,90**

**O que é:**
PDF de 10 páginas, no mesmo formato de página da cartilha.

---

### ORDER BUMP 2 — "Calendário do Pomar" [QUEBRA DE OBJEÇÕES]
**Preço: R$ 12,90**

**O que é:**
PDF de 8 páginas, preenchível.

---

### ORDER BUMP 3 · "Planilha de Safra e Custos" [RESOLUÇÃO DE DOR]
**Preço: R$9,90**

**O que é:**
Uma planilha com cinco abas.
"""

MD_PULADO = u"""# 05 · Order Bumps · Cartilhas de Poda de Fruteiras

**Origem:** 00-origem/checkout/ (checkout do concorrente baixado no passo bumps-checkout).

O concorrente não tem order bump no checkout. A fase foi pulada e a oferta sai sem bump, que é o que ele faz.
"""

MD_ERRADO = u"""# 05 · Order Bumps

Aqui o agente escreveu de outro jeito, em tabela, sem cabeçalho de bump nenhum.

| 1 | Kit do Corte | R$14,90 |
"""

# ---------- os formatos que existem em disco ----------
# v2: o passo bumps de hoje, com a marca de origem e a chave do _bumps.json (as do checkout Cakto da fixture)
MD_V2 = u"""# 05 · Order Bumps · Cartilhas de Poda de Fruteiras

Fonte: 00-origem/checkout/_bumps.json, estado ok, 3 bumps.

### ORDER BUMP 1: "Kit de Cartazes para a Sala"
**Preço: R$ 13,00**
**Origem do bump: concorrente (cakto:ofrt001)**

Mais de 80 cartazes prontos para a sala de aula.

### ORDER BUMP 2: "300 Exercícios de Aquecimento"
**Preço: R$ 10,00**
**Origem do bump: concorrente (cakto:ofrt002)**

### ORDER BUMP 3: "Ritmos e Levadas Prontas"
**Preço: R$ 7,00**
**Origem do bump: concorrente (cakto:ofrt003)**
"""

def nossos(inicio=1):
    """Os 3 bumps nossos da regra do operador (28/09/2026): produto irmão do principal, o mesmo mecanismo e formato
    (a cartilha visual de poda pronta) levado para outro público, cada um com força de oferta principal nova."""
    return u"\n## Bumps nossos\n\n" + u"".join(
        u'### ORDER BUMP %d: "%s"\n**Preço: R$ %s**\n**Origem do bump: nosso**\n\nA mesma cartilha visual de poda, para %s.\n\n'
        % (n, nome, preco, publico) for n, (nome, preco, publico) in enumerate((
            (u"Cartilhas de Poda de Pereiras", u"12,90", u"o pomar de pereiras"),
            (u"Cartilhas de Poda de Figueiras", u"12,90", u"o quintal com figueiras"),
            (u"Cartilhas de Poda de Videiras", u"9,90", u"a parreira e o caramanchão")), inicio))


# a regra de hoje com o checkout dele lido: os 3 dele (MD_V2) mais os 3 nossos
MD_D1 = MD_V2 + nossos(4)

# a regra de hoje com o checkout dele não conferido (403): só os 3 nossos
MD_SO_NOSSOS = u"""# 05 · Order Bumps · Cartilhas de Poda de Fruteiras

## Bumps do concorrente

Concorrente: não conferido (HTTP 403 (Forbidden) em 4 links pay.kirvano.com).
""" + nossos(1)

# v1: o passo que já lia o checkout, sem a marca; cita o id dele no bloco, e fora da ordem do checkout
MD_V1 = u"""# 05 · Order Bumps (modelados do concorrente)

Fonte: 00-origem/checkout/01-pay.cakto.com.br.html e 02-pay.cakto.com.br.html

### ORDER BUMP 1: "Ritmos e Levadas Prontas"
**Preço: R$ 7,00**

**De onde saiu:** bump dele "RITMOS E LEVADAS PRONTAS PARA AULA", offer ofrt003.

### ORDER BUMP 2: "Kit de Cartazes para a Sala"
**Preço: R$ 13,00**

**De onde saiu:** offer ofrt001, nos dois checkouts.

### ORDER BUMP 3: "300 Exercícios de Aquecimento"
**Preço: R$ 10,00**

**De onde saiu:** "300 Exercícios de Aquecimento para os Dedos".
"""

# molde do caderno: 5 ideias (a 5 foi cortada na numeração) e as fichas dos 3 escolhidos; o painel dizia 8
MD_CADERNO = u"""# 05 · ORDER BUMPS · Mapa do Pomar Planejado

Gerado com a skill gerador-orderbumps-mvt.

## PASSO 2 | IDEIAS GERADAS (8 ideias, antes do corte)

### ORDER BUMP 1 | "Checklist da Conversa com o Viveirista" [QUEBRA DE OBJEÇÕES]
**Preço: R$ 9,90**

### ORDER BUMP 2 | "100 Ideias de Sombreamento para o Pomar" [RESOLUÇÃO DE DOR]
**Preço: R$ 12,90**

### ORDER BUMP 3 | "Vistoria do Dia do Plantio" [RESOLUÇÃO DE DOR]
**Preço: R$ 9,90**

### ORDER BUMP 4 | "Lupa no Orçamento do Viveirista" [QUEBRA DE OBJEÇÕES]
**Preço: R$ 14,90**

### ORDER BUMP 6 | "Planilha de Controle do Viveiro" [ACELERADOR DE RESULTADOS]
**Preço: R$ 9,90**

## OS 3 BUMPS DO CHECKOUT

### BUMP 1 | Checklist da Conversa com o Viveirista
**Preço: R$ 9,90**

### BUMP 2 | 100 Ideias de Sombreamento para o Pomar
**Preço: R$ 12,90**

### BUMP 3 | Vistoria do Dia do Plantio
**Preço: R$ 9,90**
"""

# molde com as 3 seções: 7 ideias, os 3 'DO CHECKOUT' e as 3 especificações; o painel dizia 13
MD_GUIAS = u"""# ORDER BUMPS (skill gerador-orderbumps-mvt)

### ORDER BUMP 1: "Kit do Primeiro Dia no Pomar" [QUEBRA DE OBJEÇÕES]
**Preço: R$ 12,90**
### ORDER BUMP 2: "Cartões de Bolso de Cortes para Imprimir" [QUEBRA DE OBJEÇÕES]
**Preço: R$ 9,90**
### ORDER BUMP 3: "10 Podas de Macieira em Passo a Passo" [RESOLUÇÃO DE DOR]
**Preço: R$ 14,90**
### ORDER BUMP 4: "Planilha de Horas e Diário do Pomar" [RESOLUÇÃO DE DOR]
### ORDER BUMP 5: "Cálculo de Calda em 10 Cartões" [RESOLUÇÃO DE DOR]
### ORDER BUMP 6: "Banco de Frases para o Caderno do Pomar" [ACELERADOR DE RESULTADOS]
### ORDER BUMP 7: "6 Quadrantes do Pomar em 6 Cartões" [QUEBRA DE OBJEÇÕES]

## MATRIZ

### BUMP 1 DO CHECKOUT: Cartões de Bolso de Cortes para Imprimir
**Preço: R$ 9,90**
### BUMP 2 DO CHECKOUT: Kit do Primeiro Dia no Pomar
**Preço: R$ 12,90**
### BUMP 3 DO CHECKOUT: 10 Podas de Macieira em Passo a Passo
**Preço: R$ 14,90**

## ESPECIFICAÇÃO

### Bump 1: Cartões de Bolso de Cortes para Imprimir (8 páginas A4)
### Bump 2: Kit do Primeiro Dia no Pomar (8 páginas, retrato para celular)
### Bump 3: 10 Podas de Macieira em Passo a Passo (12 páginas, retrato para celular)
"""

# molde em espanhol: ideias descartadas no próprio cabeçalho, e os 3 escolhidos
MD_APIS = u"""# 05. Order Bumps (gerador-orderbumps-mvt)

### ORDER BUMP 1, "Calendario de Floración del Año" [QUEBRA DE OBJEÇÕES]
**Preço: US$ 5.90**
### ORDER BUMP 2, "Trampas de Polen sin Dañar la Colmena" [ACELERADOR DE RESULTADOS]
### ORDER BUMP 6, "Alimentación Artificial: Cuándo Sí y Cuándo No" [RESOLUÇÃO DE DOR] ❌ DESCARTADO
### ORDER BUMP 7, "Etiquetas Listas para el Frasco" [RESOLUÇÃO DE DOR] ❌ DESCARTADO

| OB1 Calendario | B1 (fala do veredicto) | preço |

## ESPECIFICAÇÃO DOS ENTREGÁVEIS DOS 3 BUMPS ESCOLHIDOS

### BUMP 1, "Calendario de Floración del Año"
**Precio: US$ 5.90**
### BUMP 2, "Trampas de Polen sin Dañar la Colmena"
**Precio: US$ 4.90**
### BUMP 3, "Cuando la Abeja No Acepta la Reina"
**Precio: US$ 4.90**
"""

# molde em que os escolhidos ficam em '## BUMP N' sem nome, com o nome na linha de baixo
MD_MATERIAS = u"""# ORDER BUMPS: Biblioteca da Colmeia (3 bumps do checkout)

Rodada da skill gerador-orderbumps-mvt.

### ORDER BUMP 1 "Kit de Registro da Revisão" [QUEBRA DE OBJEÇÕES]
### ORDER BUMP 2 "Pacote de Etiquetas do Apiário" [RESOLUÇÃO DE DOR]
### ORDER BUMP 3 "Checklists de Antes de Abrir a Colmeia" [ACELERADOR DE RESULTADOS]
### ORDER BUMP 4 "Papelada do Apiário por Função" [QUEBRA DE OBJEÇÕES]

# FASE 6: OS 3 BUMPS DO CHECKOUT, FECHADOS

## BUMP 1

**Nome:** Kit de Registro da Revisão
**Preço:** R$ 9,90

## BUMP 2

**Nome:** Pacote de Etiquetas do Apiário
**Preço:** R$ 12,90

## BUMP 3

**Nome:** Checklists de Antes de Abrir a Colmeia
**Preço:** R$ 13,90
"""

# molde em espanhol em que os escolhidos ficam só no resumo, dentro de um bloco de código
MD_COLMEIA_ES = u"""# 05. ORDER BUMPS LATAM (skill gerador-orderbumps-mvt)

### ORDER BUMP 1: "Cómo se Corta: ángulo, tijera y altura" [ACELERADOR DE RESULTADOS]
### ORDER BUMP 2: "Salidas Seguras: enjambre, calle y vecino" [RESOLUÇÃO DE DOR]
### ORDER BUMP 3: "Ensayo de 7 Días: que el humo te salga solo" [QUEBRA DE OBJEÇÕES]
### ORDER BUMP 4: "Cuando el Núcleo No Prospera: el plan B" [QUEBRA DE OBJEÇÕES]

## RESUMO EXECUTIVO DOS 3 BUMPS ESCOLHIDOS

```
BUMP 1
Nombre:   Cómo se Corta: ángulo, tijera y altura
Precio:   US$ 4.90

BUMP 2
Nombre:   Salidas Seguras: enjambre, calle y vecino
Precio:   US$ 6.90

BUMP 3
Nombre:   Ensayo de 7 Días: que el humo te salga solo
Precio:   US$ 4.90
```
"""

# molde com as fichas dos escolhidos como '### OB1 · Nome · 10 páginas'
MD_GUIA_OB = u"""# 05 · Order Bumps (gerador-orderbumps-mvt)

### ORDER BUMP 1 · "Kit do Corte de Macieira" [RESOLUÇÃO DE DOR]
### ORDER BUMP 2 · "Calendário do Pomar" [QUEBRA DE OBJEÇÕES]
### ORDER BUMP 3 · "Planilha de Safra e Custos" [RESOLUÇÃO DE DOR]
### ORDER BUMP 4 · "Checklist de Compra de Muda" [QUEBRA DE OBJEÇÕES]
### ORDER BUMP 5 · "Mensagens Prontas para Combinar o Mutirão" [ACELERADOR DE RESULTADOS]

## ESPECIFICAÇÃO DO ENTREGÁVEL DOS 3 BUMPS ESCOLHIDOS

### OB1 · Kit do Corte de Macieira · 10 páginas
### OB2 · Calendário do Pomar · 8 páginas
### OB3 · Planilha de Safra e Custos · arquivo .xlsx com 5 abas + PDF de 3 páginas
"""

# o documento diz 7 bumps do concorrente; o checkout dele tem 3
MD_V1_SETE = u"# 05 · Order Bumps\n\nFonte: 00-origem/checkout/\n\n" + u"".join(
    u'### ORDER BUMP %d: "Bump %d"\n**Preço: R$ 9,90**\n\n' % (n, n) for n in range(1, 8))

MD_PULADO_403 = u"""# 05 · Order Bumps

Não foi possível ver o checkout dele (HTTP 403 em 4 links): a fase foi pulada.
"""


def checkout_cakto(pasta):
    """Os dois checkouts Cakto da fixture em 00-origem/checkout/ e o _bumps.json gravado por código."""
    d = os.path.join(pasta, "00-origem", "checkout")
    os.makedirs(d, exist_ok=True)
    linhas = []
    for i, n in enumerate(("01", "02"), 1):
        shutil.copy(os.path.join(CHECKOUTS, "cakto-%s.html" % n), os.path.join(d, "%s-pay.cakto.com.br.html" % n))
        linhas.append(u"%s\thttps://pay.cakto.com.br/x%d\t%s-pay.cakto.com.br.html\t1 bytes" % (n, i, n))
    with io.open(os.path.join(d, "_lista.txt"), "w", encoding="utf-8") as f: f.write(u"\n".join(linhas) + u"\n")
    return CB.gravar(pasta)


def checkout_403(pasta):
    d = os.path.join(pasta, "00-origem", "checkout")
    os.makedirs(d, exist_ok=True)
    with io.open(os.path.join(d, "_lista.txt"), "w", encoding="utf-8") as f:
        f.write(u"".join(u"%02d\thttps://pay.kirvano.com/%d\t(não veio)\tHTTP 403 (Forbidden)\n" % (i, i) for i in range(1, 5)))
    return CB.gravar(pasta)


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR, D.DADOS)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR
        D.DADOS = tempfile.mkdtemp()
        self._aviso = mock.patch.object(servidor.telegram, "avisar"); self.avisar = self._aviso.start()

    def tearDown(self):
        self._aviso.stop()
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR, D.DADOS = self._orig

    def oferta(self, md=MD, nome="x"):
        pasta = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", nome)
        os.makedirs(os.path.join(pasta, "docs"), exist_ok=True)
        if md is not None:
            with io.open(os.path.join(pasta, "docs", "05-bumps.md"), "w", encoding="utf-8") as f: f.write(md)
        return pasta

    def ticket(self, md=MD, estado="concluido", tid="constr-x"):
        pasta = self.oferta(md, nome=tid.split("-", 1)[1])
        t = {"id": tid, "oferta": os.path.join("CONSTRUCAO", tid.split("-", 1)[1]), "fluxo": "construir-oferta",
             "estado": estado, "passo": 9, "entrada": {"titulo": u"Oferta X", "modo": "persona"}}
        with io.open(os.path.join(_cfg.FILA_DIR, tid + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        self.pasta = pasta
        return t

    def salvo(self, tid):
        with io.open(os.path.join(_cfg.FILA_DIR, tid + ".json"), encoding="utf-8") as f: return json.load(f)

    def html(self, tid="constr-x"):
        with mock.patch.object(D, "contadores", return_value={}):
            return telas.construcao(tid)

    def form(self, bumps, tid="constr-x"):
        return {"acao": ["produzir_bumps"], "id": [tid], "bumps": list(bumps)}

    def caixas(self, h):
        """As caixas de seleção do cartão de bumps: [(valor, marcada)]."""
        import re
        return [(m.group(1), u" checked" in m.group(0)) for m in re.finditer(u'<input type="checkbox" name="bumps" value="([^"]*)"[^>]*>', h)]


# ---------- o parser ----------
class TestLer(Base):
    def test_le_os_tres_bumps_com_numero_nome_preco_e_slug(self):
        bs = B.ler(self.oferta())
        self.assertEqual([b["n"] for b in bs], [1, 2, 3])
        self.assertEqual(bs[0]["nome"], u"Kit do Corte de Macieira")
        self.assertEqual(bs[0]["preco"], u"R$14,90")
        self.assertEqual(bs[0]["slug"], u"kit-do-corte-de-macieira")
        self.assertEqual(bs[1]["nome"], u"Calendário do Pomar")
        self.assertEqual(bs[1]["preco"], u"R$ 12,90")
        self.assertEqual(bs[1]["slug"], u"calendario-do-pomar")
        self.assertEqual(bs[2]["preco"], u"R$9,90")

    def test_a_tabela_de_ideias_nao_vira_bump(self):
        self.assertEqual(len(B.ler(self.oferta())), 3)

    def test_preco_em_outra_moeda(self):
        md = u'### ORDER BUMP 1 — "Kit de la Poda" [DOLOR]\n**Precio: US$ 4.90**\n'
        bs = B.ler(self.oferta(md))
        self.assertEqual((bs[0]["nome"], bs[0]["preco"]), (u"Kit de la Poda", u"US$ 4.90"))

    def test_cabecalho_sem_aspas_ainda_da_nome(self):
        md = u"### ORDER BUMP 1 - Kit do Corte [DOR]\n**Preço: R$14,90**\n"
        self.assertEqual(B.ler(self.oferta(md))[0]["nome"], u"Kit do Corte")

    def test_bump_sem_linha_de_preco_fica_com_preco_vazio(self):
        md = u'### ORDER BUMP 1 — "Kit do Corte"\n\n**O que é:** um PDF.\n'
        self.assertEqual(B.ler(self.oferta(md))[0]["preco"], u"")

    def test_markdown_fora_do_formato_devolve_lista_vazia_e_nao_levanta(self):
        self.assertEqual(B.ler(self.oferta(MD_ERRADO)), [])

    def test_sem_arquivo_devolve_lista_vazia(self):
        self.assertEqual(B.ler(self.oferta(None)), [])
        self.assertEqual(B.ler(os.path.join(_cfg.OFERTAS_DIR, "nao-existe")), [])
        self.assertEqual(B.ler(u""), [])

    def test_escolhidos_filtra_pelos_numeros_marcados(self):
        pasta = self.oferta()
        self.assertEqual([b["n"] for b in B.escolhidos(pasta, ["1", "3"])], [1, 3])
        self.assertEqual(B.escolhidos(pasta, []), [])
        self.assertEqual(B.escolhidos(pasta, ["9"]), [])

    def test_texto_do_prompt_traz_numero_nome_preco_e_pasta(self):
        # a pasta é o id do bump: o produzir-bumps grava nela o material, e a capa chega nela pelo mesmo nome (D5)
        self.assertEqual(B.texto(B.escolhidos(self.oferta(), ["2"])), u'2. "Calendário do Pomar" (R$ 12,90), pasta Bumps/02-calendario-do-pomar')


class TestPulado(Base):
    def test_a_fase_pulada_e_reconhecida_e_o_motivo_vem_do_arquivo(self):
        pasta = self.oferta(MD_PULADO)
        self.assertTrue(B.pulado(pasta))
        self.assertEqual(B.ler(pasta), [])
        self.assertIn(u"não tem order bump no checkout", B.motivo(pasta))

    def test_checkout_inacessivel_tambem_e_fase_pulada(self):
        md = u"# 05 · Order Bumps\n\nO checkout dele devolveu 403: checkout inacessível, a fase foi pulada.\n"
        pasta = self.oferta(md)
        self.assertTrue(B.pulado(pasta))
        self.assertIn(u"403", B.motivo(pasta))

    def test_oferta_com_bumps_nao_esta_pulada(self):
        self.assertFalse(B.pulado(self.oferta()))

    def test_sem_arquivo_nao_e_fase_pulada(self):
        self.assertFalse(B.pulado(self.oferta(None)))

    def test_markdown_fora_do_formato_nao_vira_fase_pulada(self):
        self.assertFalse(B.pulado(self.oferta(MD_ERRADO)))


# ---------- o cartão ----------
class TestCartao(Base):
    def test_o_cartao_mostra_uma_caixa_desmarcada_por_bump_com_o_preco(self):
        """Decisão do operador (28/09/2026): nenhuma caixa vem marcada; antes todas vinham, e o botão produzia tudo."""
        self.ticket(); h = self.html()
        self.assertIn(u"Order bumps", h)
        self.assertEqual(self.caixas(h), [(n, False) for n in
                                          ("01-kit-do-corte-de-macieira", "02-calendario-do-pomar", "03-planilha-de-safra-e-custos")])
        self.assertIn(u"nenhum vem marcado: marque os que quer produzir", h)
        self.assertIn(u"Kit do Corte de Macieira", h)
        self.assertIn(u"R$14,90", h)
        self.assertIn(u'value="produzir_bumps"', h)

    def test_o_cartao_fica_na_coluna_principal_e_nao_dentro_de_uma_aba(self):
        """O cartão de idioma nasceu dentro da aba Imagens porque foi colado junto do de Captação: aqui não."""
        self.ticket(); h = self.html()
        self.assertLess(h.index(u"Order bumps"), h.index(u'data-tab="progresso"'))
        self.assertLess(h.index(u'name="bumps"'), h.index(u'data-tab="progresso"'))

    def test_fase_pulada_mostra_a_frase_e_some_com_as_caixas(self):
        self.ticket(MD_PULADO); h = self.html()
        self.assertIn(u"Order bumps", h)
        self.assertIn(u"não tem order bump no checkout", h)
        self.assertNotIn(u'name="bumps"', h)
        self.assertNotIn(u'value="produzir_bumps"', h)

    def test_sem_o_documento_o_cartao_nao_aparece(self):
        self.ticket(None); h = self.html()
        self.assertNotIn(u"Order bumps", h)

    def test_pagina_nao_pronta_deixa_o_botao_desabilitado(self):
        self.ticket(estado="em_andamento"); h = self.html()
        self.assertIn(u"depois que a página desta oferta ficar pronta", h)
        self.assertIn((u"01-kit-do-corte-de-macieira", False), self.caixas(h))            # os bumps aparecem, mas sem botão
        self.assertNotIn(u'value="produzir_bumps"', h)

    def test_material_ja_pedido_vira_link_para_a_producao(self):
        self.ticket()
        self.assertIsNone(servidor.acao(self.form(["1"])))
        h = self.html()
        self.assertIn(u'href="/construcao/bump-x"', h)
        self.assertNotIn(u'value="produzir_bumps"', h)


# ---------- a ação ----------
class TestAcao(Base):
    def test_cria_o_ticket_com_o_fluxo_e_so_os_bumps_marcados(self):
        self.ticket()
        self.assertIsNone(servidor.acao(self.form(["1", "3"])))
        t = self.salvo("bump-x")
        self.assertEqual(t["fluxo"], "produzir-bumps")
        self.assertEqual(t["oferta"], os.path.join("CONSTRUCAO", "x"))
        self.assertEqual((t["estado"], t["passo"], t["origem"]), ("pendente", 0, "constr-x"))
        esc = t["entrada"]["bumps_escolhidos"]
        self.assertEqual([b["n"] for b in esc], [1, 3])
        self.assertEqual([b["slug"] for b in esc], ["kit-do-corte-de-macieira", "planilha-de-safra-e-custos"])
        self.assertNotIn(u"Escala", t["entrada"]["bumps_texto"])
        self.assertIn(u'1. "Kit do Corte de Macieira" (R$14,90)', t["entrada"]["bumps_texto"])
        self.assertEqual(t["entrada"]["titulo"], u"Oferta X")   # o resto da entrada viaja igual

    def test_nenhum_marcado_devolve_recado_e_nao_cria_ticket(self):
        self.ticket()
        self.assertIn(u"marque pelo menos um", servidor.acao(self.form([])))
        self.assertFalse(os.path.exists(os.path.join(_cfg.FILA_DIR, "bump-x.json")))

    def test_chamar_duas_vezes_devolve_ja_existe(self):
        self.ticket()
        self.assertIsNone(servidor.acao(self.form(["1"])))
        self.assertEqual(servidor.acao(self.form(["2"])), u"já existe: bump-x")

    def test_fase_pulada_recusa_com_a_frase_do_concorrente(self):
        self.ticket(MD_PULADO)
        self.assertIn(u"não tinha order bump", servidor.acao(self.form(["1"])))
        self.assertFalse(os.path.exists(os.path.join(_cfg.FILA_DIR, "bump-x.json")))

    def test_sem_documento_recusa(self):
        self.ticket(None)
        self.assertIn(u"docs/05-bumps.md", servidor.acao(self.form(["1"])))

    def test_recusa_enquanto_a_pagina_nao_esta_pronta(self):
        self.ticket(estado="em_andamento")
        self.assertIn(u"ainda não está pronta", servidor.acao(self.form(["1"])))
        self.assertFalse(os.path.exists(os.path.join(_cfg.FILA_DIR, "bump-x.json")))

    def test_ticket_inexistente(self):
        self.assertIn(u"não encontrado", servidor.acao(self.form(["1"], tid="constr-nao-existe")))

    def test_o_derivado_da_traduzida_leva_o_idioma_junto(self):
        self.assertEqual(D.id_derivado("bump-", "constr-x"), "bump-x")
        self.assertEqual(D.id_derivado("bump-", "trad-fr-x"), "bump-fr-x")

    def test_o_ticket_de_bumps_e_fase_da_construcao(self):
        self.ticket()
        self.assertIsNone(servidor.acao(self.form(["1"])))
        self.assertEqual(D.derivados({"id": "constr-x"})["bump"]["id"], "bump-x")


class TestFluxo(unittest.TestCase):
    def test_o_fluxo_produzir_bumps_espelha_o_dos_bonus(self):
        from motor import config
        with io.open(os.path.join(config.FLUXOS_DIR, "produzir-bumps.json"), encoding="utf-8") as f:
            fl = json.load(f)
        self.assertEqual(fl["nome"], "produzir-bumps")
        # os do bônus mais as capas dos bumps escolhidos (D5): o pacote antes do Codex, a otimização depois dos PDFs
        self.assertEqual([p["nome"] for p in fl["passos"]],
                         ["entregavel-bumps", "capas-bumps", "imagens-bumps", "conferir-bumps", "gerar-pdfs", "otimizar-capas", "entrega"])
        self.assertEqual(fl["passos"][0]["saida_esperada"], ["Bumps/PROMPT-CODEX.txt", "docs/11-bumps-entregaveis.md"])
        self.assertEqual(fl["passos"][2]["pastas"], ["Bumps/*"])
        self.assertTrue(fl["passos"][3]["conferir"])
        junto = json.dumps(fl, ensure_ascii=False)
        self.assertIn(u"{bumps_texto}", junto)                 # o agente vê quais bumps o operador marcou
        self.assertIn(u"docs/05-bumps.md", junto)
        for travessao in (u"—", u"–", u" - "):
            self.assertNotIn(travessao, junto, travessao)

# ---------- de onde veio cada bump ----------
class TestFormatos(Base):
    def test_legado_do_caderno_sao_os_3_escolhidos_e_nao_8(self):
        bs = B.ler(self.oferta(MD_CADERNO))
        self.assertEqual([b["nome"] for b in bs], [u"Checklist da Conversa com o Viveirista", u"100 Ideias de Sombreamento para o Pomar",
                                                   u"Vistoria do Dia do Plantio"])
        self.assertTrue(all(b["origem"] == u"nosso" and b["legado"] and b["aproximado"] for b in bs))
        self.assertEqual(B.formato(self.oferta(MD_CADERNO, nome="y")), u"legado")

    def test_legado_com_ideias_escolhidos_e_especificacao_sao_3_e_nao_13(self):
        bs = B.ler(self.oferta(MD_GUIAS))
        self.assertEqual([b["nome"] for b in bs], [u"Cartões de Bolso de Cortes para Imprimir", u"Kit do Primeiro Dia no Pomar",
                                                   u"10 Podas de Macieira em Passo a Passo"])
        # a especificação não tem preço: ele vem da ficha 'BUMP N DO CHECKOUT' de mesmo nome (o painel antigo mostrava)
        self.assertEqual([b["preco"] for b in bs], [u"R$ 9,90", u"R$ 12,90", u"R$ 14,90"])

    def test_legado_de_outros_jeitos_tambem_isola_os_3(self):
        casos = ((MD_APIS, [u"Calendario de Floración del Año", u"Trampas de Polen sin Dañar la Colmena", u"Cuando la Abeja No Acepta la Reina"]),
                 (MD_MATERIAS, [u"Kit de Registro da Revisão", u"Pacote de Etiquetas do Apiário", u"Checklists de Antes de Abrir a Colmeia"]),
                 (MD_COLMEIA_ES, [u"Cómo se Corta: ángulo, tijera y altura", u"Salidas Seguras: enjambre, calle y vecino",
                                u"Ensayo de 7 Días: que el humo te salga solo"]),
                 (MD_GUIA_OB, [u"Kit do Corte de Macieira", u"Calendário do Pomar", u"Planilha de Safra e Custos"]))
        for i, (md, nomes) in enumerate(casos):
            self.assertEqual([b["nome"] for b in B.ler(self.oferta(md, nome="c%d" % i))], nomes, nomes[0])
        self.assertEqual([b["preco"] for b in B.ler(self.oferta(MD_MATERIAS, nome="m"))], [u"R$ 9,90", u"R$ 12,90", u"R$ 13,90"])

    def test_preco_nao_vira_linha_de_tabela(self):
        for b in B.ler(self.oferta(MD_APIS)):
            self.assertNotIn(u"|", b["preco"])

    def test_v2_le_a_origem_e_a_chave_e_casa_com_o_original_dele(self):
        pasta = self.oferta(MD_V2); checkout_cakto(pasta)
        bs = B.ler(pasta)
        self.assertEqual(B.formato(pasta), u"v2")
        self.assertEqual([(b["origem"], b["chave"]) for b in bs],
                         [(u"concorrente", u"cakto:ofrt001"), (u"concorrente", u"cakto:ofrt002"), (u"concorrente", u"cakto:ofrt003")])
        self.assertEqual(bs[0]["dele"]["nome"], u"KIT DE CARTAZES PARA A SALA DE AULA")
        self.assertEqual(bs[0]["dele"]["checkouts"], ["01-pay.cakto.com.br.html", "02-pay.cakto.com.br.html"])
        self.assertEqual(B.divergencias(pasta), [])

    def test_v2_bump_nosso_e_bump_sem_marca(self):
        md = MD_V2 + u'\n### ORDER BUMP 4: "Planilha Nossa"\n**Preço: R$ 5,90**\n**Origem do bump: nosso**\n' \
                   + u'\n### ORDER BUMP 5: "Sem Marca"\n**Preço: R$ 5,90**\n'
        pasta = self.oferta(md); checkout_cakto(pasta)
        self.assertEqual([b["origem"] for b in B.ler(pasta)][3:], [u"nosso", u"desconhecida"])
        textos = [d["texto"] for d in B.divergencias(pasta) if not d["aviso"]]
        self.assertTrue(any(u"sem a linha 'Origem do bump': 5" in t for t in textos), textos)

    def test_v1_casa_a_chave_pelo_id_ou_pelo_nome_citado_e_nao_pela_ordem(self):
        pasta = self.oferta(MD_V1); checkout_cakto(pasta)
        bs = B.ler(pasta)
        self.assertEqual(B.formato(pasta), u"v1")
        self.assertEqual([b["chave"] for b in bs], [u"cakto:ofrt003", u"cakto:ofrt001", u"cakto:ofrt002"])
        self.assertTrue(all(b["origem"] == u"concorrente" and b["inferida"] for b in bs))
        self.assertEqual(B.divergencias(pasta), [])

    def test_ids_unicos_mesmo_com_numero_repetido(self):
        md = u'### ORDER BUMP 1: "A"\n**Preço: R$ 1,00**\n### ORDER BUMP 1: "A"\n**Preço: R$ 2,00**\n'
        ids = [b["id"] for b in B.ler(self.oferta(md))]
        self.assertEqual(ids, [u"01-a", u"01-a-2"])


class TestEscolhidos(Base):
    def test_escolhidos_casa_pelo_id(self):
        pasta = self.oferta()
        self.assertEqual([b["n"] for b in B.escolhidos(pasta, ["01-kit-do-corte-de-macieira", "03-planilha-de-safra-e-custos"])], [1, 3])

    def test_marcar_o_1_no_legado_traz_um_bump_so(self):
        """Neste molde, marcar só o '1' devolvia 3 entradas de 2 bumps diferentes."""
        esc = B.escolhidos(self.oferta(MD_GUIAS), ["1"])
        self.assertEqual([b["nome"] for b in esc], [u"Cartões de Bolso de Cortes para Imprimir"])

    def test_numero_repetido_nao_escolhe_nada_so_o_id_escolhe(self):
        md = u'### ORDER BUMP 1: "A"\n### ORDER BUMP 1: "B"\n'
        pasta = self.oferta(md)
        self.assertEqual(B.escolhidos(pasta, ["1"]), [])
        self.assertEqual([b["nome"] for b in B.escolhidos(pasta, ["01-b"])], [u"B"])

    def test_texto_marca_o_bump_nosso(self):
        self.assertIn(u'1. "Checklist da Conversa com o Viveirista" (R$ 9,90) [nosso]', B.texto(B.ler(self.oferta(MD_CADERNO))))


class TestDivergencias(Base):
    def test_sete_no_documento_contra_tres_no_checkout(self):
        pasta = self.oferta(MD_V1_SETE); checkout_cakto(pasta)
        textos = [d["texto"] for d in B.divergencias(pasta) if not d["aviso"]]
        self.assertIn(u"o checkout dele tem 3 bumps e o 05-bumps.md traz 7 do concorrente", textos)

    def test_legado_com_o_checkout_no_disco_que_ninguem_usou(self):
        """Molde legado: checkout Cakto salvo com 3 bumps e um 05-bumps.md de antes com 3 bumps que não são os dele."""
        pasta = self.oferta(MD_MATERIAS); checkout_cakto(pasta)
        textos = [d["texto"] for d in B.divergencias(pasta)]
        self.assertIn(u"o checkout dele tem 3 bumps e o 05-bumps.md não usa nenhum", textos)
        self.assertTrue(any(t.startswith(u"documento legado") for t in textos))

    def test_checkout_nao_conferido_com_bump_do_concorrente_no_documento(self):
        pasta = self.oferta(MD_D1); checkout_403(pasta)
        self.assertIn(u"Concorrente: não conferido (HTTP 403 (Forbidden) em 4 links pay.kirvano.com), mas o 05-bumps.md tem "
                      u"3 bump(s) do concorrente: bump dele só entra se for um item de \"bumps\" do _bumps.json, e aqui só "
                      u"entram os 3 nossos", [d["texto"] for d in B.divergencias(pasta) if not d["aviso"]])

    def test_preco_diferente_sem_a_nota_do_teto_e_so_aviso(self):
        pasta = self.oferta(MD_V2.replace(u"R$ 13,00", u"R$ 8,90")); checkout_cakto(pasta)
        ds = B.divergencias(pasta)
        self.assertEqual([d["aviso"] for d in ds], [True])
        self.assertIn(u"R$ 13,00", ds[0]["texto"])
        pasta = self.oferta(MD_V2.replace(u"R$ 13,00", u"R$ 8,90 (saiu do teto do preâmbulo)"), nome="z"); checkout_cakto(pasta)
        self.assertEqual(B.divergencias(pasta), [])


class TestPuladoPeloFato(Base):
    def test_inacessivel_diz_que_nao_deu_para_ver_e_nao_que_ele_nao_tem(self):
        pasta = self.oferta(MD_PULADO_403); checkout_403(pasta)
        self.assertTrue(B.pulado(pasta))
        self.assertIn(u"não foi possível ver o checkout", B.motivo(pasta))
        self.assertIn(u"HTTP 403", B.motivo(pasta))
        self.assertNotIn(u"não tem order bump", B.motivo(pasta))

    def test_acao_recusa_dizendo_que_nao_deu_para_ver(self):
        self.ticket(MD_PULADO_403); checkout_403(self.pasta)
        r = servidor.acao(self.form(["1"]))
        self.assertIn(u"não foi possível ver o checkout", r)
        self.assertFalse(os.path.exists(os.path.join(_cfg.FILA_DIR, "bump-x.json")))


class TestConferir(Base):
    def rodar(self, pasta, *extra):
        p = subprocess.run([sys.executable, os.path.join(RAIZ, "construcao", "bumps.py"), "--conferir", pasta] + list(extra),
                           capture_output=True, text=True, encoding="utf-8")
        with io.open(os.path.join(pasta, "docs", "05-bumps-conferencia.txt"), encoding="utf-8") as f:
            return p.returncode, f.read()

    def test_documento_que_bate_sai_com_0(self):
        pasta = self.oferta(MD_D1); checkout_cakto(pasta)
        rc, txt = self.rodar(pasta)
        self.assertEqual(rc, 0, txt)
        self.assertIn(u"OK: nada a corrigir.", txt)
        self.assertIn(u"Nesta oferta: 3 do concorrente, 3 nossos", txt)

    def test_os_do_concorrente_sem_os_3_nossos_sai_com_1(self):
        pasta = self.oferta(MD_V2); checkout_cakto(pasta)
        rc, txt = self.rodar(pasta)
        self.assertEqual(rc, 1)
        self.assertIn(u"o 05-bumps.md tem 0 bumps nossos e a regra é exatamente 3", txt)

    def test_contagem_que_nao_bate_sai_com_1_e_lista_o_que_corrigir(self):
        pasta = self.oferta(MD_V1_SETE); checkout_cakto(pasta)
        rc, txt = self.rodar(pasta)
        self.assertEqual(rc, 1)
        self.assertIn(u"REPROVADO", txt)
        self.assertIn(u"traz 7 do concorrente", txt)

    def test_na_conferencia_todo_bump_precisa_da_marca(self):
        pasta = self.oferta(MD_V1); checkout_cakto(pasta)
        rc, txt = self.rodar(pasta)
        self.assertEqual(rc, 1)
        self.assertIn(u"Origem do bump", txt)

    def test_legado_e_reprovado(self):
        rc, txt = self.rodar(self.oferta(MD_CADERNO))
        self.assertEqual(rc, 1)
        self.assertIn(u"documento legado", txt)

    def test_nao_conferido_so_com_os_3_nossos_sai_com_0(self):
        pasta = self.oferta(MD_SO_NOSSOS); checkout_403(pasta)
        rc, txt = self.rodar(pasta)
        self.assertEqual(rc, 0, txt)
        self.assertIn(u"Concorrente: não conferido (HTTP 403", txt)

    def test_a_fase_nao_e_mais_pulada_sem_os_nossos_sai_com_1(self):
        pasta = self.oferta(MD_PULADO_403); checkout_403(pasta)
        rc, txt = self.rodar(pasta)
        self.assertEqual(rc, 1)
        self.assertIn(u"tem 0 bumps nossos", txt)

    def test_teto_pelo_basico_do_ticket(self):
        pasta = self.oferta(MD_D1.replace(u"R$ 9,90**\n**Origem do bump: nosso**", u"R$ 16,00**\n**Origem do bump: nosso**"))
        checkout_cakto(pasta)
        self.assertEqual(self.rodar(pasta)[0], 0)                  # sem o básico, o teto não é conferido
        rc, txt = self.rodar(pasta, u"--basico", u"R$ 32,00", u"--moeda", u"BRL")
        self.assertEqual(rc, 1)
        self.assertIn(u"Teto de cada bump: abaixo de R$ 16,00 (a metade do plano básico, R$ 32,00)", txt)
        self.assertIn(u"bump 6: preço R$ 16,00 não fica abaixo da metade do plano básico (R$ 32,00)", txt)

    def test_argumento_desconhecido_sai_com_2(self):
        pasta = self.oferta(MD_D1)
        p = subprocess.run([sys.executable, os.path.join(RAIZ, "construcao", "bumps.py"), "--conferir", pasta, "--teto", "5"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 2)
        self.assertIn(u"--basico", p.stdout)

    def test_fase_pulada_com_bump_no_checkout_dele_sai_com_1(self):
        pasta = self.oferta(MD_PULADO); checkout_cakto(pasta)
        rc, txt = self.rodar(pasta)
        self.assertEqual(rc, 1)
        self.assertIn(u"não usa nenhum", txt)


# ---------- o cartão separa o que é dele do que é nosso ----------
class TestCartaoOrigem(Base):
    def test_v2_mostra_o_fato_e_a_divisao(self):
        self.ticket(MD_V2); checkout_cakto(self.pasta); h = self.html()
        self.assertIn(u"Concorrente: 3 bumps ativos no checkout (cakto, básico e completo)", h)
        self.assertIn(u"nesta oferta: 3 do concorrente, 0 criados por nós", h)
        self.assertIn(u"Do concorrente (3 no checkout dele)", h)
        self.assertIn(u"Criados por nós (0)", h)
        self.assertNotIn(u"Origem não conferida", h)
        self.assertIn(u"dele: “KIT DE CARTAZES PARA A SALA DE AULA” R$ 13,00 · 01 e 02", h)
        self.assertIn((u"01-kit-de-cartazes-para-a-sala", False), self.caixas(h))
        self.assertNotIn(u"não bate com o checkout dele", h)

    def test_legado_nunca_diz_que_veio_do_checkout_do_concorrente(self):
        self.ticket(MD_CADERNO); h = self.html()
        self.assertNotIn(u"mapeados do checkout do concorrente", h)
        self.assertIn(u"Concorrente: não conferido (checkout nunca visitado)", h)
        self.assertIn(u"nesta oferta: 0 do concorrente, 3 criados por nós, rodada antiga", h)
        self.assertIn(u"Criados por nós (3)", h)
        self.assertIn(u"Do concorrente (não conferido)", h)                # sem o _bumps.json: não é 'zero bumps'
        self.assertIn(u"nenhum bump dele nesta oferta", h)
        self.assertIn(u">legado<", h)
        self.assertIn(u"documento legado", h)
        self.assertNotIn(u"não bate com o checkout dele", h)      # vermelho é para o que o checkout dele contradiz
        self.assertEqual(h.count(u'name="bumps"'), 3)

    def test_legado_com_checkout_no_disco_mostra_a_divergencia_em_vermelho(self):
        self.ticket(MD_MATERIAS); checkout_cakto(self.pasta); h = self.html()
        self.assertIn(u"não bate com o checkout dele", h)
        self.assertIn(u"o checkout dele tem 3 bumps e o 05-bumps.md não usa nenhum", h)

    def test_fase_pulada_por_403_diz_nao_conferido(self):
        self.ticket(MD_PULADO_403); checkout_403(self.pasta); h = self.html()
        self.assertIn(u"Concorrente: não conferido (HTTP 403 (Forbidden) em 4 links pay.kirvano.com)", h)
        self.assertIn(u"não foi possível ver o checkout do concorrente", h)
        self.assertNotIn(u'name="bumps"', h)

    def test_regra_d1_nenhuma_caixa_marcada_e_duas_secoes(self):
        """D2 (28/09/2026): os do concorrente e os nossos em seções separadas, a do concorrente primeiro, com a
        contagem do checkout dele; nenhuma caixa marcada, nem a dele nem a nossa."""
        self.ticket(MD_D1); checkout_cakto(self.pasta); h = self.html()
        cx = self.caixas(h)
        self.assertEqual(len(cx), 6)
        self.assertEqual([m for _, m in cx], [False] * 6)
        self.assertNotIn(u" checked", h[h.index(u"Order bumps"):h.index(u'data-tab="progresso"')])
        self.assertLess(h.index(u"Do concorrente (3 no checkout dele)"), h.index(u"01-kit-de-cartazes-para-a-sala"))
        self.assertLess(h.index(u"03-ritmos-e-levadas-prontas"), h.index(u"Criados por nós (3)"))
        self.assertLess(h.index(u"Criados por nós (3)"), h.index(u"04-cartilhas-de-poda-de-pereiras"))
        self.assertIn(u"nesta oferta: 3 do concorrente, 3 criados por nós", h)

    def test_nao_conferido_diz_isso_na_secao_e_lista_so_os_nossos(self):
        self.ticket(MD_SO_NOSSOS); checkout_403(self.pasta); h = self.html()
        self.assertIn(u"Do concorrente (não conferido)", h)
        self.assertIn(u"nenhum bump dele nesta oferta", h)
        self.assertIn(u"Criados por nós (3)", h)
        self.assertIn(u"Concorrente: não conferido (HTTP 403 (Forbidden) em 4 links pay.kirvano.com)", h)
        self.assertEqual([m for _, m in self.caixas(h)], [False] * 3)

    def test_sem_bump_no_checkout_dele(self):
        self.ticket(u"# 05 · Order Bumps\n\n## Bumps do concorrente\n\nO concorrente não tem order bump.\n" + nossos(1))
        fato_em_disco(self.pasta, {"estado": "sem_bump", "motivo": u"nenhum order bump ativo nos 2 checkout(s) lidos",
                                   "checkouts": [{"extrator": "cakto"}, {"extrator": "cakto"}]})
        h = self.html()
        self.assertIn(u"Do concorrente (sem order bump no checkout dele)", h)
        self.assertIn(u"Criados por nós (3)", h)
        self.assertEqual(len(self.caixas(h)), 3)

    def test_a_contagem_da_secao_e_a_do_checkout_dele_e_nao_a_do_documento(self):
        self.ticket(MD_MATERIAS); checkout_cakto(self.pasta); h = self.html()
        self.assertIn(u"Do concorrente (3 no checkout dele, 0 no documento)", h)

    def test_telegram_diz_quantos_sao_dele_e_quantos_nossos(self):
        self.ticket(MD_V2); checkout_cakto(self.pasta)
        self.assertIsNone(servidor.acao(self.form(["01-kit-de-cartazes-para-a-sala", "03-ritmos-e-levadas-prontas"])))
        t = self.salvo("bump-x")
        self.assertEqual([b["chave"] for b in t["entrada"]["bumps_escolhidos"]], [u"cakto:ofrt001", u"cakto:ofrt003"])
        self.assertIn(u"2 de 3 bumps (2 do concorrente, 0 nossos)", self.avisar.call_args[0][0])


class TestLinhaDoTempo(Base):
    def test_passo_que_rodou_com_outro_nome_mostra_o_nome_do_historico(self):
        """Molde de ticket antigo: o histórico tem idx5='bumps' (a skill) e idx6='copy-pagina'; o fluxo de hoje tem ali
        'bumps-checkout' e 'bumps', os dois com 'modelando os order bumps do concorrente'."""
        t = self.ticket(MD_CADERNO)
        t.update(estado="concluido", passo=25, historico=[
            {"passo": 5, "nome": "bumps", "inicio": "2026-09-19 00:40:00", "fim": "2026-09-19 00:55:00", "ok": True, "nota": ""},
            {"passo": 6, "nome": "copy-pagina", "inicio": "2026-09-19 00:55:00", "fim": "2026-09-19 01:10:00", "ok": True, "nota": ""}])
        tl = D.linha_do_tempo(t)
        self.assertEqual((tl[5]["nome"], tl[5]["aviso"], tl[5]["fluxo_antigo"]), (u"bumps", u"", True))
        self.assertEqual((tl[6]["nome"], tl[6]["fluxo_antigo"]), (u"copy-pagina", True))
        self.assertFalse(tl[7]["fluxo_antigo"])


class TestFluxoBumps(unittest.TestCase):
    def fluxo(self, nome):
        from motor import config
        with io.open(os.path.join(config.FLUXOS_DIR, nome + ".json"), encoding="utf-8") as f: return json.load(f)

    def passo(self, fluxo, nome):
        return next(p for p in self.fluxo(fluxo)["passos"] if p["nome"] == nome)

    def test_o_passo_bumps_le_o_fato_marca_a_origem_e_e_conferido(self):
        for a in ("construir-oferta", "construir-idioma"):
            p = self.passo(a, "bumps")
            for chave in (u"00-origem/checkout/_bumps.json", u"**Origem do bump: concorrente (<chave>)**",
                          u"**Origem do bump: nosso**", u"docs/05-bumps-conferencia.txt", u"\"inativos\"", u"\"fora\"",
                          u"\"confianca\": \"extrator\" valem como estão", u"deixe de fora o que estiver desligado"):
                self.assertIn(chave, p["prompt"], (a, chave))
            self.assertEqual(p["saida_nova"], ["docs/05-bumps.md"], a)
            self.assertEqual(p["conferir"], ["python3", "{raiz}/construcao/bumps.py", "--conferir", "{oferta_dir}",
                                             "--basico", "{preco_basico}", "--moeda", "{moeda}",
                                             "--idioma", "{lang}"], a)       # 29/09: a copy do checkout no idioma dela
            self.assertEqual(p["aviso"], u"modelando os order bumps do concorrente e criando os 3 nossos", a)

    def test_o_passo_bumps_segue_a_regra_do_operador(self):
        """28/09/2026: os ativos dele (o _bumps.json é o fato) MAIS exatamente 3 nossos com força de oferta principal
        nova; checkout que o código não leu é 'não conferido' e sai só com os nossos; a fase nunca é pulada."""
        for a in ("construir-oferta", "construir-idioma"):
            t = self.passo(a, "bumps")["prompt"]
            for chave in (u"MAIS exatamente 3 nossos", u"a contagem e os nomes de lá são a verdade",
                          u"bump dele que não esteja em \"bumps\" desse arquivo não entra",
                          u"OS 3 NOSSOS ENTRAM SEMPRE, tenha ele bump ou não", u"OFERTA PRINCIPAL NOVA",
                          u"o MESMO mecanismo e o MESMO formato dele", u"um aparelho, um público ou um sub-nicho vizinho",
                          u"bom o bastante para ser vendido sozinho",
                          u"o principal é a cartilha de poda de macieira, e o bump nosso é a cartilha de poda de videira",
                          u"Não serve complemento genérico: checklist, planilha acessória, brinde, bônus de conveniência",
                          u"fica abaixo da metade do plano básico (o teto do preâmbulo)",
                          u"Estado \"sem_bump\": ele não tem order bump",
                          u"Estado \"inacessivel\", \"sem_checkout\", \"sem_pagina\", \"sem_extrator\" ou \"erro_extrator\", ou sem o _bumps.json",
                          u"'Concorrente: não conferido'", u"não tire bump dele do HTML nem da página de vendas",
                          u"'## Bumps do concorrente'", u"'## Bumps nossos'", u"numerado de 1 em diante sem repetir número",
                          u"quem escolhe quais vão para o checkout é o operador, no painel"):
                self.assertIn(chave, t, (a, chave))
            for velho in (u"A FASE É PULADA", u"(agente: <arquivo>)", u"Bump criado por nós só entra",
                          u"acrescente só os bumps ativos que estiverem lá", u"Sem o _bumps.json, leia os HTML"):
                self.assertNotIn(velho, t, (a, velho))
        idioma = self.passo("construir-idioma", "bumps")["prompt"]
        for chave in (u"traduzido para {idioma_nome}", u"especificação em {idioma_nome}", u"em {moeda} com decimal por {decimal}"):
            self.assertIn(chave, idioma, chave)
        self.assertIn(u"o preço é o do _bumps.json, em {moeda}", self.passo("construir-oferta", "bumps")["prompt"])

    def test_os_passos_de_antes_nao_inventam_nem_negam_bump(self):
        for a in ("construir-oferta", "construir-idioma"):
            self.assertIn(u"Não sugira order bump", self.passo(a, "tabela-oferta")["prompt"], a)
        for n in ("extrair-tabelas", "triagem"):
            self.assertIn(u"A página de vendas não mostra o checkout", self.passo("avaliar-concepcao", n)["prompt"], n)

    def test_a_traducao_nao_faz_capa_de_bump(self):
        """Era um método só com dois assuntos: a régua do fluxo funil-whatsapp, que foi removido com o
        subsistema do Funil em 06/11/2026, e a capa de bump na tradução, que continua valendo."""
        mock_ = self.passo("levar-idioma", "pacote-mockups")["prompt"]
        self.assertNotIn(u"As 3 capas", mock_)
        # D5: a tradução não faz capa de bump nenhuma; a da origem sai do build, a desta oferta sai no produzir-bumps
        self.assertNotIn(u"peças de bump que já vieram da origem em Mockups/", mock_)
        self.assertNotIn(u"que existirem em docs/05-bumps.md", mock_)
        self.assertNotIn(u"3 order bumps", json.dumps(self.fluxo("_exemplo"), ensure_ascii=False))


# ---------- a revisão: a linha de origem, a busca genérica, o preço dos legados e os textos que negam o bump ----------
_K = ((u"Kit de Cartazes para a Sala", u"13,00", u"cakto:ofrt001"), (u"300 Exercícios de Aquecimento", u"10,00", u"cakto:ofrt002"),
      (u"Ritmos e Levadas Prontas", u"7,00", u"cakto:ofrt003"))


def md_v2(linha_origem):
    """O MD_V2 com a linha de origem escrita de outro jeito ('%s' é a chave do checkout Cakto da fixture)."""
    return u"# 05 · Order Bumps · Cartilhas de Poda de Fruteiras\n\nFonte: 00-origem/checkout/_bumps.json, estado ok, 3 bumps.\n\n" + u"".join(
        u'### ORDER BUMP %d: "%s"\n**Preço: R$ %s**\n%s\n\nDescrição do bump.\n\n' % (n, nome, p, linha_origem % k)
        for n, (nome, p, k) in enumerate(_K, 1))


def kiwify(bumps, preco=1990):
    """Um checkout da Kiwify montado à mão: não há nenhum salvo em disco, então a busca genérica é o que o lê."""
    data = {"props": {"pageProps": {"product": {"name": u"Produto X", "price": preco, "order_bumps": bumps}}}}
    return u'<html><script id="__NEXT_DATA__" type="application/json">%s</script></html>' % json.dumps(data)


KIWI = [{"id": "ob1", "name": u"Bump Ativo A", "price": 990, "status": "active"},
        {"id": "ob2", "name": u"Bump Ativo B", "price": 790, "status": "active"},
        {"id": "ob3", "name": u"Bump Desligado C", "price": 590, "status": "inactive"},
        {"id": "ob4", "name": u"Bump Desligado D", "price": 490, "enabled": False}]


def checkout_kiwify(pasta, com_cakto=False):
    d = os.path.join(pasta, "00-origem", "checkout")
    os.makedirs(d, exist_ok=True)
    linhas = []
    if com_cakto:
        shutil.copy(os.path.join(CHECKOUTS, "cakto-01.html"), os.path.join(d, "01-pay.cakto.com.br.html"))
        linhas.append(u"01\thttps://pay.cakto.com.br/x1\t01-pay.cakto.com.br.html\t1 bytes")
    with io.open(os.path.join(d, "02-pay.kiwify.com.br.html"), "w", encoding="utf-8") as f: f.write(kiwify(KIWI))
    linhas.append(u"02\thttps://pay.kiwify.com.br/abc\t02-pay.kiwify.com.br.html\t1 bytes")
    with io.open(os.path.join(d, "_lista.txt"), "w", encoding="utf-8") as f: f.write(u"\n".join(linhas) + u"\n")
    return CB.gravar(pasta)


def graves(pasta):
    return [d["texto"] for d in B.divergencias(pasta, estrito=True) if not d["aviso"]]


class TestLinhaDeOrigem(Base):
    """A conferência reprova o passo (e, esgotadas as tentativas, a construção inteira): a linha de origem que o agente
    varia sem mudar o sentido não pode reprovar, e a que sai torta tem de ser mostrada com o formato certo."""
    VARIANTES = (u"**Origem do bump**: concorrente (%s)", u"- **Origem do bump:** concorrente (%s)",
                 u"**Origem do bump: concorrente (`%s`)**", u"**Origem do bump: concorrente (chave: %s)**",
                 u"**Origem do bump: concorrente, chave %s**", u"**Origem do bump: Concorrente (%s)**",
                 u"**Origem do bump: do concorrente (%s)**", u"**Origen del bump: competidor (%s)**",
                 u"**Bump origin: competitor (%s)**", u"**Origine du bump : concurrent (%s)**",
                 u"_Origem do bump:_ concorrente (%s)")

    def test_variantes_de_markdown_leem_a_origem_e_a_chave_e_nao_reprovam(self):
        for i, v in enumerate(self.VARIANTES):
            pasta = self.oferta(md_v2(v) + nossos(4), nome="v%d" % i); checkout_cakto(pasta)
            bs = B.ler(pasta)
            self.assertEqual(B.formato(pasta), u"v2", v)
            self.assertEqual([(b["origem"], b["chave"]) for b in bs], [(u"concorrente", k) for _, _, k in _K] + [(u"nosso", u"")] * 3, v)
            self.assertEqual(graves(pasta), [], v)
            self.assertNotIn(u"Origem não conferida", self.html_de(pasta), v)

    def html_de(self, pasta):
        nome = os.path.basename(pasta)
        t = {"id": "constr-" + nome, "oferta": os.path.join("CONSTRUCAO", nome), "fluxo": "construir-oferta", "estado": "concluido",
             "passo": 9, "entrada": {"titulo": u"Oferta X", "modo": "persona"}}
        with io.open(os.path.join(_cfg.FILA_DIR, t["id"] + ".json"), "w", encoding="utf-8") as f: f.write(json.dumps(t))
        return self.html(t["id"])

    def test_nosso_em_outras_formas(self):
        for i, v in enumerate((u"**Origem do bump:** nosso", u"**Origem do bump: criado por nós**", u"**Origen del bump: nuestro**")):
            md = md_v2(u"**Origem do bump: concorrente (%s)**") + u'### ORDER BUMP 4: "Planilha Nossa"\n**Preço: R$ 5,90**\n%s\n' % v
            pasta = self.oferta(md, nome="n%d" % i); checkout_cakto(pasta)
            self.assertEqual(B.ler(pasta)[3]["origem"], u"nosso", v)

    def test_linha_torta_mostra_a_linha_e_o_formato_certo(self):
        pasta = self.oferta(md_v2(u"**Origem do bump** — concorrente (%s)")); checkout_cakto(pasta)
        g = graves(pasta)
        self.assertTrue(any(u"fora do formato" in t and u"**Origem do bump** — concorrente (cakto:ofrt001)" in t
                            and u"'**Origem do bump: concorrente (<chave>)**'" in t for t in g), g)
        # num documento v2 com uma linha só torta, o bump torto é apontado pelo número
        md = md_v2(u"**Origem do bump: concorrente (%s)**").replace(
            u"**Origem do bump: concorrente (cakto:ofrt002)**", u"**Origem do bump -> concorrente (cakto:ofrt002)**")
        pasta = self.oferta(md, nome="t2"); checkout_cakto(pasta)
        self.assertTrue(any(t.startswith(u"linha de origem fora do formato no bump 2:") for t in graves(pasta)), graves(pasta))

    def test_concorrente_sem_chave_e_apontado(self):
        md = md_v2(u"**Origem do bump: concorrente (%s)**").replace(u"(cakto:ofrt003)", u"")
        pasta = self.oferta(md); checkout_cakto(pasta)
        self.assertIn(u"bump 3 diz 'concorrente' sem a chave do _bumps.json entre parênteses", graves(pasta))


class TestBuscaGenerica(Base):
    """Kiwify, CartPanda, processamentoseguro, Kirvano e Wiven não têm extrator: a busca genérica respeita o status do
    item e o que ela acha é pista, não fato (a conferência avisa, não reprova)."""

    def test_inativo_e_desligado_nao_contam(self):
        f = checkout_kiwify(self.oferta(None))
        self.assertEqual((f["estado"], f["total"]), (u"parcial", 2))
        self.assertEqual([b["chave"] for b in f["bumps"]], [u"kiwify:ob1", u"kiwify:ob2"])
        self.assertEqual(sorted((b["chave"], b["status"]) for b in f["inativos"]),
                         [(u"kiwify:ob3", u"inactive"), (u"kiwify:ob4", u"enabled=false")])

    def test_documento_so_com_os_ativos_passa_na_conferencia(self):
        md = u"".join(u'### ORDER BUMP %d: "%s"\n**Preço: R$ 9,90**\n**Origem do bump: concorrente (%s)**\n\n' % (n, nome, k)
                      for n, (nome, k) in enumerate(((u"Bump Ativo A", u"kiwify:ob1"), (u"Bump Ativo B", u"kiwify:ob2")), 1))
        pasta = self.oferta(md + nossos(3)); checkout_kiwify(pasta)
        self.assertEqual(graves(pasta), [])
        self.assertIn(u"2 bumps lidos por código, 2 deles por busca genérica, a conferir no HTML", B.frase_concorrente(pasta))

    def test_bump_da_busca_generica_fora_do_documento_e_aviso(self):
        md = u'### ORDER BUMP 1: "Bump Ativo A"\n**Preço: R$ 9,90**\n**Origem do bump: concorrente (kiwify:ob1)**\n' + nossos(2)
        pasta = self.oferta(md); checkout_kiwify(pasta)
        ds = B.divergencias(pasta, estrito=True)
        self.assertEqual([d for d in ds if not d["aviso"]], [])
        self.assertTrue(any(d["aviso"] and u"“Bump Ativo B” (kiwify:ob2)" in d["texto"] for d in ds), ds)

    def test_o_que_o_extrator_leu_continua_reprovando(self):
        """Cakto (extrator) mais Kiwify (busca genérica): faltar bump da Cakto reprova, faltar o da Kiwify só avisa."""
        conc = md_v2(u"**Origem do bump: concorrente (%s)**")
        pasta = self.oferta(conc + nossos(4), nome="certo"); checkout_kiwify(pasta, com_cakto=True)
        self.assertEqual(graves(pasta), [])
        pasta = self.oferta(conc.split(u"### ORDER BUMP 3")[0] + nossos(3), nome="falta"); checkout_kiwify(pasta, com_cakto=True)
        g = graves(pasta)
        self.assertIn(u"o checkout dele tem 3 bumps lidos por extrator (fora 2 da busca genérica) e o 05-bumps.md traz 2 do concorrente", g)
        self.assertTrue(any(u"cakto:ofrt003" in t for t in g), g)
        self.assertFalse(any(u"kiwify:" in t for t in g), g)


class TestLegadoPreco(Base):
    """Os preços que o painel antigo mostrava e a leitura da última sequência perdeu."""

    # molde em espanhol: o preço pendurado no cabeçalho dos escolhidos
    MD_APIARIO_ES = u"""# 05. Order Bumps: 3 bumps do checkout (LATAM)

**Skill:** gerador-orderbumps-mvt, 5 passos (mapeamento, geração por vetor, 9 fundamentos, não conflito, precificação)

## PASSO 2: GERAÇÃO POR VETORES (7 ideias, 3 escolhidas)

### ORDER BUMP 1: "Reporte de Revisión del Apiário" [QUEBRA DE OBJEÇÕES]
**Preço: US$ 5.90**

### ORDER BUMP 2: "Guion de la Primera Revisión" [ACELERADOR DE RESULTADOS]
**Preço: US$ 4.90**

## OS 3 BUMPS DO CHECKOUT (nome, preço, copy do checkout, especificação)

### BUMP 1: Reporte de Revisión del Apiário · US$ 5.90

**Título da casilla (ES):** Reporte de Revisión del Apiário

### BUMP 2: Guion de la Primera Revisión · US$ 4.90

### BUMP 3: Revisión Preventiva para Apicultores · US$ 5.90
"""

    # molde com as ideias com preço e as fichas 'OB1 · Nome · 10 páginas' sem preço
    MD_GUIA = u"""# 05 · Order Bumps · Cartilhas de Poda de Fruteiras

**Skill:** gerador-orderbumps-mvt, cinco passos (mapeamento, geração por vetor, 9 fundamentos, não-conflito, precificação), rodada sem escolha externa.

### ORDER BUMP 1 · "Kit do Corte de Macieira" [RESOLUÇÃO DE DOR]
**Preço: R$14,90**

### ORDER BUMP 2 · "Calendário do Pomar" [QUEBRA DE OBJEÇÕES]
**Preço: R$12,90**

### ORDER BUMP 3 · "Planilha de Safra e Custos" [RESOLUÇÃO DE DOR]
**Preço: R$9,90**

### ORDER BUMP 4 · "Checklist de Compra de Muda" [QUEBRA DE OBJEÇÕES]
**Preço: R$12,90**

## ESPECIFICAÇÃO DO ENTREGÁVEL DOS 3 BUMPS ESCOLHIDOS (para a produção)

### OB1 · Kit do Corte de Macieira · 10 páginas
### OB2 · Calendário do Pomar · 8 páginas
### OB3 · Planilha de Safra e Custos · arquivo .xlsx com 5 abas + PDF de 3 páginas
"""

    def test_preco_do_cabecalho(self):
        bs = B.ler(self.oferta(self.MD_APIARIO_ES))
        self.assertEqual([(b["nome"], b["preco"]) for b in bs], [(u"Reporte de Revisión del Apiário", u"US$ 5.90"),
                                                                 (u"Guion de la Primera Revisión", u"US$ 4.90"),
                                                                 (u"Revisión Preventiva para Apicultores", u"US$ 5.90")])

    def test_preco_da_ficha_de_antes_com_o_mesmo_nome(self):
        bs = B.ler(self.oferta(self.MD_GUIA))
        self.assertEqual([(b["nome"], b["preco"]) for b in bs], [(u"Kit do Corte de Macieira", u"R$14,90"),
                                                                 (u"Calendário do Pomar", u"R$12,90"),
                                                                 (u"Planilha de Safra e Custos", u"R$9,90")])

    def test_preco_sem_o_ponto_da_frase(self):
        """Molde: '**Preço: US$ 7.90. Formato: PDF de 44 páginas...**' saía 'US$ 7.90.' no cartão."""
        md = (u"# 05 · Order Bumps (gerador-orderbumps-mvt)\n\n## BUMP 1: 40 Diagnósticos de Hojas por Síntoma\n"
              u"**Preço: US$ 7.90. Formato: PDF de 44 páginas, versão A4 imprimível e versão de celular.**\n\n"
              u"## BUMP 2: Calculadora de Precio por Árbol\n"
              u"**Preço: US$ 6.90. Formato: planilha, .xlsx e Google Sheets, mais folha de instruções em PDF de 2 páginas.**\n")
        self.assertEqual([b["preco"] for b in B.ler(self.oferta(md))], [u"US$ 7.90", u"US$ 6.90"])

    def test_o_cartao_mostra_o_preco(self):
        self.ticket(self.MD_APIARIO_ES); h = self.html()
        self.assertNotIn(u"preço não informado", h)
        self.assertIn(u"US$ 4.90", h)


class TestFasePuladaCitandoASkill(Base):
    MD = u"""# 05 · Order Bumps

O concorrente não tem order bump nos 2 checkouts lidos, então a fase foi pulada: a skill gerador-orderbumps-mvt não roda.
"""

    def test_nao_e_legado_e_a_conferencia_so_cobra_os_nossos(self):
        pasta = self.oferta(self.MD)
        d = os.path.join(pasta, "00-origem", "checkout"); os.makedirs(d)
        with io.open(os.path.join(d, "_bumps.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"versao": 1, "estado": "sem_bump", "motivo": u"nenhum order bump ativo nos 2 checkout(s) lidos",
                                "total": 0, "checkouts": [{"extrator": "cakto"}, {"extrator": "cakto"}], "bumps": [],
                                "inativos": [], "fora": [], "avisos": []}))
        self.assertNotEqual(B.formato(pasta), u"legado")
        self.assertTrue(B.pulado(pasta))
        # a fase não é mais pulada: sem bump dele, a oferta sai com os 3 nossos, e só isso falta aqui
        self.assertEqual(graves(pasta), [u"o 05-bumps.md tem 0 bumps nossos e a regra é exatamente 3, cada um um produto "
                                         u"irmão do principal (o mesmo mecanismo e formato, para outro aparelho, público ou "
                                         u"sub-nicho), com a linha '**Origem do bump: nosso**'"])
        with io.open(B.caminho(pasta), "a", encoding="utf-8") as f: f.write(nossos(1))
        self.assertEqual(graves(pasta), [])


class TestTextosQueNegamOBump(Base):
    """Molde: o _bumps.json tem bump do concorrente e outro doc da oferta diz que ele não tem nenhum."""

    def escrever(self, pasta, rel, linhas):
        with io.open(os.path.join(pasta, rel), "w", encoding="utf-8") as f: f.write(u"\n".join(linhas) + u"\n")

    def test_aviso_aponta_arquivo_e_linha(self):
        pasta = self.oferta(MD_V2); checkout_cakto(pasta)
        self.escrever(pasta, os.path.join("docs", "03-validacao.md"), [
            u"# Validação", u"",
            u"7. **Ticket médio.** O concorrente não tem order bump nem upsell, o que trava o ticket dele. Dois bumps abaixo de R$ 16,00 sobem o ticket médio.",
            u"Há ainda margem inteira em order bump, que o concorrente simplesmente não tem."])
        self.escrever(pasta, os.path.join("docs", "02-oferta.md"), [
            u"**Order bump e upsell:** o concorrente não tem [não explícito].",
            u"- Regra de não conflito verificada em docs/05-bumps.md: nenhum bump repete bloque das 120 fichas, função de bono nem bônus do concorrente.",
            u"Nenhum bump pode repetir a função de nenhum dos seis bônus do elemento 5."])
        self.assertEqual(B.negam_bump(pasta), [u"docs/02-oferta.md:1", u"docs/03-validacao.md:3", u"docs/03-validacao.md:4"])
        ds = B.divergencias(pasta)
        self.assertIn({"texto": u"docs/02-oferta.md:1, docs/03-validacao.md:3, docs/03-validacao.md:4 dizem que o concorrente "
                                u"não tem order bump, e o checkout dele tem 3", "aviso": True}, ds)
        # a conferência do passo bumps não reprova nem manda mexer no 02-oferta.md
        self.assertFalse(any(u"dizem que" in d["texto"] for d in B.divergencias(pasta, estrito=True)))

    def test_sem_fato_nao_ha_o_que_contradizer(self):
        pasta = self.oferta(MD_V2)
        self.escrever(pasta, os.path.join("docs", "02-oferta.md"), [u"O concorrente não tem bump nem upsell."])
        self.assertFalse(any(u"não tem order bump" in d["texto"] for d in B.divergencias(pasta)))


# ---------- a regra do operador (28/09/2026): os ativos dele, que o _bumps.json lista, mais exatamente 3 nossos ----------
def fato_em_disco(pasta, fato):
    """Um _bumps.json escrito à mão (o estado que nenhuma fixture de checkout produz)."""
    d = os.path.join(pasta, "00-origem", "checkout")
    if not os.path.isdir(d): os.makedirs(d)
    base = {"versao": 1, "estado": "", "motivo": u"", "total": 0, "checkouts": [], "bumps": [], "inativos": [], "fora": [], "avisos": []}
    base.update(fato)
    with io.open(os.path.join(d, "_bumps.json"), "w", encoding="utf-8") as f: f.write(json.dumps(base, ensure_ascii=False))


def um_do_concorrente(n, origem):
    return u'### ORDER BUMP %d: "Bump Dele"\n**Preço: R$ 9,90**\n**Origem do bump: %s**\n\n' % (n, origem)


class TestRegraDoOperador(Base):
    def test_nem_dois_nem_quatro_nossos(self):
        a_mais = MD_D1 + u'### ORDER BUMP 7: "Cartilhas de Poda de Citros"\n**Preço: R$ 9,90**\n**Origem do bump: nosso**\n'
        a_menos = MD_D1.split(u"### ORDER BUMP 6")[0]
        for nome, md, n in (("mais", a_mais, 4), ("menos", a_menos, 2)):
            pasta = self.oferta(md, nome=nome); checkout_cakto(pasta)
            self.assertIn(u"o 05-bumps.md tem %d bumps nossos e a regra é exatamente 3" % n, u" ".join(graves(pasta)), nome)
        pasta = self.oferta(MD_D1, nome="certo"); checkout_cakto(pasta)
        self.assertEqual(graves(pasta), [])

    def test_legado_com_o_checkout_nao_conferido_nao_fala_mais_em_fase_pulada(self):
        """Molde legado com o checkout 403: a regra de hoje não pula a fase, refaz com os 3 nossos."""
        pasta = self.oferta(MD_APIS); checkout_403(pasta)
        textos = [d["texto"] for d in B.divergencias(pasta)]
        self.assertTrue(any(t.startswith(u"documento legado") for t in textos), textos)
        self.assertFalse(any(u"pulada" in t for t in textos), textos)

    def test_no_painel_os_nossos_nao_sao_mais_aviso(self):
        """Antes da regra, bump nosso era aviso ('só entram quando as instruções do operador pedem')."""
        pasta = self.oferta(MD_D1); checkout_cakto(pasta)
        self.assertEqual(B.divergencias(pasta), [])

    def test_sem_extrator_e_nao_conferido_e_bump_tirado_do_html_reprova(self):
        """Checkout salvo numa plataforma sem regra, onde a busca genérica não acha nada: o código não leu, então o
        concorrente é 'não conferido' e o bump que o agente tirasse do HTML não entra."""
        html = os.path.join("00-origem", "checkout", "01-pay.kiwify.com.br.html")
        for nome, md, esperado in (("so-nossos", MD_SO_NOSSOS, []),
                                   ("do-html", um_do_concorrente(1, u"concorrente (agente: 01-pay.kiwify.com.br.html)") + nossos(2), None)):
            pasta = self.oferta(md, nome=nome)
            os.makedirs(os.path.join(pasta, "00-origem", "checkout"))
            with io.open(os.path.join(pasta, html), "w", encoding="utf-8") as f: f.write(u"<html><body>Finalizar compra</body></html>")
            with io.open(os.path.join(pasta, "00-origem", "checkout", "_lista.txt"), "w", encoding="utf-8") as f:
                f.write(u"01\thttps://pay.kiwify.com.br/abc\t01-pay.kiwify.com.br.html\t1 bytes\n")
            self.assertEqual(CB.gravar(pasta)["estado"], u"sem_extrator")
            if esperado is not None:
                self.assertEqual(graves(pasta), esperado, nome)
                continue
            g = u" ".join(graves(pasta))
            self.assertIn(u"Concorrente: não conferido por código (checkout salvo sem leitura por código (kiwify)), mas o "
                          u"05-bumps.md tem 1 bump(s) do concorrente", g)

    def test_sem_bump_no_checkout_dele_so_os_nossos(self):
        fato = {"estado": "sem_bump", "motivo": u"nenhum order bump ativo nos 2 checkout(s) lidos",
                "checkouts": [{"extrator": "cakto"}, {"extrator": "cakto"}]}
        pasta = self.oferta(u"# 05 · Order Bumps\n\n## Bumps do concorrente\n\nO concorrente não tem order bump.\n" + nossos(1), nome="ok")
        fato_em_disco(pasta, fato)
        self.assertEqual(graves(pasta), [])
        pasta = self.oferta(um_do_concorrente(1, u"concorrente (cakto:x)") + nossos(2), nome="inventado"); fato_em_disco(pasta, fato)
        self.assertIn(u"Concorrente: sem order bump nos 2 checkouts lidos, mas o 05-bumps.md tem 1 bump(s) do concorrente",
                      u" ".join(graves(pasta)))

    def test_sem_o_bumps_json_so_os_nossos(self):
        self.assertEqual(graves(self.oferta(MD_SO_NOSSOS, nome="so")), [])
        g = graves(self.oferta(MD_D1, nome="d1"))
        self.assertIn(u"sem o _bumps.json o checkout dele não foi conferido, e o 05-bumps.md tem 3 bump(s) do concorrente: "
                      u"sem o fato, só entram os 3 nossos", g)
        self.assertEqual([d for d in B.divergencias(self.oferta(MD_D1, nome="painel")) if not d["aviso"]], [])   # no painel, não

    def test_parcial_bump_dele_tirado_do_html_reprova(self):
        """Parcial: o que o código leu (extrator e busca genérica) é a lista; bump a mais, lido do HTML, não entra."""
        conc = md_v2(u"**Origem do bump: concorrente (%s)**") + u"".join(
            u'### ORDER BUMP %d: "%s"\n**Preço: R$ 9,90**\n**Origem do bump: concorrente (%s)**\n\n' % (n, nome, k)
            for n, nome, k in ((4, u"Bump Ativo A", u"kiwify:ob1"), (5, u"Bump Ativo B", u"kiwify:ob2")))
        pasta = self.oferta(conc + nossos(6), nome="certo"); checkout_kiwify(pasta, com_cakto=True)
        self.assertEqual(graves(pasta), [])
        extra = conc + um_do_concorrente(6, u"concorrente (agente: 02-pay.kiwify.com.br.html)") + nossos(7)
        pasta = self.oferta(extra, nome="extra"); checkout_kiwify(pasta, com_cakto=True)
        g = graves(pasta)
        self.assertIn(u"o checkout dele tem 3 bumps lidos por extrator (fora 2 da busca genérica) e o 05-bumps.md traz 6 do concorrente", g)
        self.assertIn(u"bump 6 diz 'concorrente (agente: 02-pay.kiwify.com.br.html)': bump dele só entra se for um item de "
                      u"\"bumps\" do _bumps.json, com a chave dele entre parênteses", g)


class TestTeto(Base):
    """Todo bump abaixo da metade do plano básico do ticket (o teto do preâmbulo), na moeda do ticket."""

    def precos(self, *ps):
        return [{"n": i, "preco": p, "origem": u"nosso"} for i, p in enumerate(ps, 1)]

    def test_metade_do_basico_nas_moedas_dos_tickets(self):
        casos = ((u"R$ 32,00", u"BRL", (u"R$ 16,00", u"R$ 15,00", u"R$17,00"), 16.0, [1, 3]),
                 (u"US$ 9.90", u"USD", (u"US$ 4.95", u"US$ 4.90", u"$ 5.90"), 4.95, [1, 3]),
                 (u"$ 9.90", u"USD", (u"$ 4.90", u"US$ 4.99", u"4.94"), 4.95, [2]),
                 (u"9,90 €", u"EUR", (u"4,90 €", u"5,90 EUR", u"R$ 9,90"), 4.95, [2]),     # R$ num ticket em euro: não compara
                 (u"R$ 22,00", u"BRL", (u"R$ 10,00", u"", u"sem preço"), 11.0, []))
        for basico, moeda, ps, metade, fora in casos:
            caros, m = B.acima_do_teto(self.precos(*ps), basico, moeda)
            self.assertEqual((m, [b["n"] for b in caros]), (metade, fora), basico)

    def test_basico_ilegivel_nao_confere(self):
        self.assertEqual(B.acima_do_teto(self.precos(u"R$ 99,00"), u"{preco_basico}", u"BRL"), ([], None))

    def test_o_do_concorrente_acima_do_teto_pede_a_nota(self):
        pasta = self.oferta(MD_D1.replace(u"R$ 13,00", u"R$ 17,00")); checkout_cakto(pasta)
        ds = [d["texto"] for d in B.divergencias(pasta, estrito=True, basico=u"R$ 32,00", moeda=u"BRL") if not d["aviso"]]
        self.assertEqual(ds, [u"bump 1: preço R$ 17,00 não fica abaixo da metade do plano básico (R$ 32,00), que é o teto do "
                              u"preâmbulo: baixe para menos de R$ 16,00 e escreva no bump que o preço saiu do teto"])
        self.assertEqual([d for d in B.divergencias(pasta, estrito=True) if not d["aviso"]], [])     # sem o básico, não confere


# ---------- a revisão do passo 3: preço fora da moeda, nome repetido, parcial sem bump e os avisos do que o passo pede ----------
def md_d1_em(preco_dele, precos_nossos):
    """O MD_D1 com os preços trocados: os 3 dele em `preco_dele` (um por bump) e os 3 nossos em `precos_nossos`."""
    md = MD_D1
    for velho, novo in zip((u"R$ 13,00", u"R$ 10,00", u"R$ 7,00"), preco_dele):
        md = md.replace(u"**Preço: %s**" % velho, u"**Preço: %s**" % novo, 1)
    partes = md.split(u"## Bumps nossos")
    for velho, novo in zip((u"R$ 12,90", u"R$ 12,90", u"R$ 9,90"), precos_nossos):
        partes[1] = partes[1].replace(u"**Preço: %s**" % velho, u"**Preço: %s**" % novo, 1)
    return u"## Bumps nossos".join(partes)


class TestMoedaDoTicket(Base):
    """Revisão (28/09/2026): o teto só compara preço em número e na moeda do ticket. Antes, o 'R$ 13,00' copiado do
    _bumps.json numa oferta em dólar (fato Cakto em reais, básico US$ 9.90), um nosso em US$ numa
    oferta em reais ou um 'a definir' passavam como OK."""

    def graves(self, md, basico, moeda):
        pasta = self.oferta(md); checkout_cakto(pasta)
        return [d["texto"] for d in B.divergencias(pasta, estrito=True, basico=basico, moeda=moeda) if not d["aviso"]]

    def test_o_real_do_checkout_dele_numa_oferta_em_dolar_reprova(self):
        g = self.graves(MD_D1, u"US$ 9.90", u"USD")
        self.assertEqual(len(g), 6, g)
        self.assertIn(u"bump 1: o preço 'R$ 13,00' está em BRL, e esta oferta vende em USD: escreva '**Preço: <valor em USD>**' "
                      u"abaixo de US$ 4.95 (em outra moeda, o equivalente de posicionamento do dele, não o câmbio)", g)
        self.assertIn(u"bump 4: o preço 'R$ 12,90' está em BRL, e esta oferta vende em USD: escreva '**Preço: <valor em USD>**' "
                      u"abaixo de US$ 4.95", g)

    def test_nosso_em_dolar_numa_oferta_em_real_reprova(self):
        g = self.graves(md_d1_em((u"R$ 13,00", u"R$ 10,00", u"R$ 7,00"), (u"US$ 3.90", u"R$ 12,90", u"R$ 9,90")), u"R$ 32,00", u"BRL")
        self.assertEqual(g, [u"bump 4: o preço 'US$ 3.90' está em USD, e esta oferta vende em BRL: escreva '**Preço: <valor em "
                             u"BRL>**' abaixo de R$ 16,00"])

    def test_dolar_numa_oferta_em_euro_reprova(self):
        md = md_d1_em((u"3,90 €", u"2,90 €", u"2,50 €"), (u"US$ 3.90", u"4,50 €", u"3,90 €"))
        self.assertEqual(self.graves(md, u"9,90 €", u"EUR"),
                         [u"bump 4: o preço 'US$ 3.90' está em USD, e esta oferta vende em EUR: escreva '**Preço: <valor em "
                          u"EUR>**' abaixo de 4,95 €"])

    def test_preco_sem_valor_ou_sem_moeda_reprova(self):
        md = md_d1_em((u"R$ 13,00", u"R$ 10,00", u"R$ 7,00"), (u"a definir", u"12,90", u"R$ 9,90"))
        g = self.graves(md, u"R$ 32,00", u"BRL")
        self.assertIn(u"bump 4: o preço 'a definir' não tem valor em número, e esta oferta vende em BRL: escreva '**Preço: "
                      u"<valor em BRL>**' abaixo de R$ 16,00", g)
        self.assertIn(u"bump 5: o preço '12,90' não diz a moeda, e esta oferta vende em BRL: escreva '**Preço: <valor em BRL>**' "
                      u"abaixo de R$ 16,00", g)
        self.assertEqual(len(g), 2, g)

    def test_a_moeda_certa_passa_e_o_cifrao_sozinho_so_vale_no_dolar(self):
        self.assertEqual(self.graves(MD_D1, u"R$ 32,00", u"BRL"), [])
        usd = md_d1_em((u"$ 4.90", u"US$ 3.90", u"USD 2.90"), (u"$ 4.50", u"$ 3.90", u"4.90 USD"))
        self.assertEqual(self.graves(usd, u"$ 9.90", u"USD"), [])
        real = md_d1_em((u"$ 4,90", u"R$ 10,00", u"R$ 7,00"), (u"R$ 12,90", u"R$ 12,90", u"R$ 9,90"))
        self.assertEqual([t[:40] for t in self.graves(real, u"R$ 32,00", u"BRL")], [u"bump 1: o preço '$ 4,90' não diz a moeda"])

    def test_sem_o_basico_nada_disso_e_conferido(self):
        pasta = self.oferta(MD_D1); checkout_cakto(pasta)
        self.assertEqual([d for d in B.divergencias(pasta, estrito=True, moeda=u"USD") if not d["aviso"]], [])
        self.assertEqual([d for d in B.divergencias(pasta, estrito=True, basico=u"{preco_basico}", moeda=u"USD") if not d["aviso"]], [])

    def test_o_caso_real_da_latam_sai_com_1_pela_linha_de_comando(self):
        pasta = self.oferta(MD_D1); checkout_cakto(pasta)
        p = subprocess.run([sys.executable, os.path.join(RAIZ, "construcao", "bumps.py"), "--conferir", pasta,
                            "--basico", u"US$ 9.90", "--moeda", "USD"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn(u"Teto de cada bump: abaixo de US$ 4.95", p.stdout)
        self.assertNotIn(u"OK: nada a corrigir", p.stdout)


class TestRevisaoConferencia(Base):
    def test_o_mesmo_nome_em_dois_bumps_reprova(self):
        md = MD_D1.replace(u'"Cartilhas de Poda de Figueiras"', u'"cartilhas de poda de pereiras"')
        pasta = self.oferta(md); checkout_cakto(pasta)
        self.assertEqual(graves(pasta), [u"o mesmo nome em mais de um bump: Cartilhas de Poda de Pereiras (bumps 4, 5); "
                                         u"cada bump é um produto diferente"])
        self.assertEqual([d for d in B.divergencias(pasta) if not d["aviso"]], [])      # no painel não reprova nada

    def avisos(self, pasta):
        return [d["texto"] for d in B.divergencias(pasta, estrito=True) if d["aviso"]]

    def test_ordem_e_nome_original_do_dele_sao_aviso(self):
        pasta = self.oferta(MD_D1); checkout_cakto(pasta)
        av = self.avisos(pasta)
        self.assertIn(u"bump 1, 2, 3 não cita o nome original dele (“KIT DE CARTAZES PARA A SALA DE AULA”; “300 Exercícios "
                      u"de Aquecimento para os Dedos”; “RITMOS E LEVADAS PRONTAS PARA AULA”): escreva no bloco o nome e o "
                      u"preço originais", av)
        self.assertEqual(graves(pasta), [])
        citando = MD_D1.replace(u"Mais de 80 cartazes prontos", u"Original: KIT DE CARTAZES PARA A SALA DE AULA. Mais de 80 cartazes prontos")
        pasta = self.oferta(citando, nome="citando"); checkout_cakto(pasta)
        self.assertIn(u"bump 2, 3 não cita", u" ".join(self.avisos(pasta)))
        trocado = MD_D1.replace(u"cakto:ofrt001", u"TMP").replace(u"cakto:ofrt002", u"cakto:ofrt001").replace(u"TMP", u"cakto:ofrt002")
        pasta = self.oferta(trocado, nome="trocado"); checkout_cakto(pasta)
        self.assertIn(u"os bumps dele fora da ordem do _bumps.json: o documento traz cakto:ofrt002, cakto:ofrt001, cakto:ofrt003 "
                      u"e o checkout dele cakto:ofrt001, cakto:ofrt002, cakto:ofrt003", self.avisos(pasta))
        self.assertEqual(graves(pasta), [])
        self.assertFalse([t for t in self.avisos(self.oferta(MD_D1, nome="certo")) if u"ordem" in t])

    def test_nome_original_curto_nao_e_cobrado(self):
        """Nome original de menos de 8 letras casaria com qualquer texto: o aviso não vale para ele."""
        pasta = self.oferta(um_do_concorrente(1, u"concorrente (hotmart:1)") + nossos(2))
        fato_em_disco(pasta, {"estado": "ok", "total": 1, "bumps": [{"chave": "hotmart:1", "nome": u"Kit", "confianca": "extrator"}]})
        self.assertEqual([t for t in self.avisos(pasta) if u"nome original" in t], [])
        fato_em_disco(pasta, {"estado": "ok", "total": 1, "bumps": [{"chave": "hotmart:1", "nome": u"Kit Completo do Apiário", "confianca": "extrator"}]})
        self.assertEqual([t for t in self.avisos(pasta) if u"nome original" in t],
                         [u"bump 1 não cita o nome original dele (“Kit Completo do Apiário”): escreva no bloco o nome e o preço originais"])

    def test_nao_conferido_sem_a_frase_e_aviso(self):
        pasta = self.oferta(MD_SO_NOSSOS); checkout_403(pasta)
        self.assertEqual(self.avisos(pasta), [])
        sem_frase = MD_SO_NOSSOS.replace(u"Concorrente: não conferido (HTTP 403 (Forbidden) em 4 links pay.kirvano.com).",
                                         u"O checkout dele respondeu 403.")
        pasta = self.oferta(sem_frase, nome="sem-frase"); checkout_403(pasta)
        self.assertEqual(self.avisos(pasta), [u"a seção do concorrente não diz 'Concorrente: não conferido' com o motivo "
                                              u"(Concorrente: não conferido (HTTP 403 (Forbidden) em 4 links pay.kirvano.com))"])
        self.assertEqual(graves(pasta), [])
        frances = MD_SO_NOSSOS.replace(u"Concorrente: não conferido", u"Concurrent : non vérifié")
        pasta = self.oferta(frances, nome="frances"); checkout_403(pasta)
        self.assertEqual(self.avisos(pasta), [])


class TestParcialSemBump(Base):
    """Hotmart sem ORDER_BUMP_ITEM (heurística) ou um checkout lido sem bump e o outro que não veio: o extrator grava
    'parcial' com a lista vazia. Isso não prova que ele não tem bump: é 'não conferido', e entram só os nossos."""

    def parcial(self, pasta):
        fato_em_disco(pasta, {"estado": "parcial", "total": 0, "motivo": u"1 de 1 checkout(s) sem leitura certa por código: "
                                                                          u"01-pay.hotmart.com.html (busca genérica, a conferir)",
                              "checkouts": [{"plataforma": "hotmart", "extrator": "hotmart", "confianca": "heuristica"}]})

    def test_so_os_nossos_passam_e_bump_dele_reprova(self):
        self.assertTrue(B.nao_conferido({"estado": "parcial", "total": 0}))
        self.assertFalse(B.nao_conferido({"estado": "parcial", "total": 2}))
        self.assertFalse(B.nao_conferido({"estado": "sem_bump", "total": 0}))
        self.assertTrue(B.nao_conferido(None))
        pasta = self.oferta(MD_SO_NOSSOS); self.parcial(pasta)
        self.assertEqual(graves(pasta), [])
        self.assertEqual(B.frase_concorrente(pasta), u"Concorrente: não conferido (leitura parcial sem bump nenhum: 1 de 1 "
                                                      u"checkout(s) sem leitura certa por código: 01-pay.hotmart.com.html (busca "
                                                      u"genérica, a conferir))")
        pasta = self.oferta(um_do_concorrente(1, u"concorrente (hotmart:x)") + nossos(2), nome="com-dele"); self.parcial(pasta)
        self.assertIn(u"Concorrente: não conferido (leitura parcial sem bump nenhum", u" ".join(graves(pasta)))

    def test_o_cartao_diz_nao_conferido(self):
        self.ticket(MD_SO_NOSSOS); self.parcial(self.pasta); h = self.html()
        self.assertIn(u"Do concorrente (não conferido)", h)
        self.assertNotIn(u"0 no checkout dele", h)
        self.assertEqual([m for _, m in self.caixas(h)], [False] * 3)



class TestAspasDoNome(unittest.TestCase):
    """O apóstrofo do francês não fecha o nome: '+80 Fiches Visuelles de Taille et d' cortava ali."""

    def test_apostrofo_frances_dentro_das_aspas(self):
        self.assertEqual(B._nome_do_cabecalho(u': "+80 Fiches Visuelles de Taille et d’Entretien pour Vignes en Pot"'),
                         u"+80 Fiches Visuelles de Taille et d’Entretien pour Vignes en Pot")

    def test_os_outros_tipos_de_aspas_continuam(self):
        for resto, nome in ((u': “Kit do Corte”', u"Kit do Corte"), (u" — ‘Mapa Rápido’ [TAG]", u"Mapa Rápido"),
                            (u": «Fiches d’Atelier»", u"Fiches d’Atelier"), (u": `Pack A4`", u"Pack A4"),
                            (u': "Nome" · US$ 5.90', u"Nome")):
            self.assertEqual(B._nome_do_cabecalho(resto), nome, resto)


# ---------- a copy do checkout e a capa já produzida no cartão (R3 reduzido, 29/09/2026) ----------
MD_COPY = u"""# 05 · Order bumps

## Bumps do concorrente

Sem order bump no checkout dele.

## Bumps nossos

### ORDER BUMP 1: "Cartilhas Visuais de Macieiras"
**Preço: R$ 9,90**
**Origem do bump: nosso**
**Copy do checkout:**
- Chamada: QUERO +40 DE MACIEIRAS
- Nome: +40 Cartilhas de Macieiras
- Preço: R$ 9,90
- Abertura: Aproveite e leve também:
- Parágrafo 1: Mais 40 cartilhas visuais de macieiras, no mesmo formato do principal.
- Parágrafo 2: Chega de adivinhar o corte no pomar.
- Fechamento: Adicione por apenas R$ 9,90.

Descrição interna do bump 1.

### ORDER BUMP 2: "Cartilhas Visuais de Pereiras"
**Preço: R$ 9,90**
**Origem do bump: nosso**

**Copy do checkout (inglês, visível ao cliente)**

> **Yes, add the pear tree pack to my order.** Pear trees need it too.

**Descrição**

Texto interno que não é copy.

### ORDER BUMP 3: "Cartilhas Visuais de Videiras"
**Preço: R$ 9,90**
**Origem do bump: nosso**

**Copy do checkout (ES).** Sí, agrega las cartillas de vides por US$ 4.90.

**Objeção que resolve.** "Me llegan vides y las rechazo."

### ORDER BUMP 4: "Cartilhas Visuais de Figueiras"
**Preço: R$ 9,90**
**Origem do bump: nosso**

**Copy de checkout (EN, pronta para colar)**
"Wall and potted figs reach your bench too."

**Descrição**
Interno.

### ORDER BUMP 5: "Cartilhas Visuais de Citros"
**Preço: R$ 9,90**
**Origem do bump: nosso**

Descrição interna, sem copy nenhuma.
"""


class TestCartaoCopyECapa(Base):
    def capa(self, pasta_bump, nome="capa.jpg", base=None):
        d = os.path.join(base or self.pasta, "Bumps", pasta_bump)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, nome), "wb") as f: f.write(b"\xff\xd8\xff")
        return os.path.join(d, nome)

    def item(self, h, valor):
        """O HTML da caixa de um bump (do <label> ao </label>)."""
        import re
        m = re.search(u'<label class="item"[^>]*><input type="checkbox" name="bumps" value="%s".*?</label>' % re.escape(valor), h, re.S)
        self.assertIsNotNone(m, valor)
        return m.group(0)

    def test_copy_em_campos_mostra_chamada_nome_da_copy_e_os_dois_paragrafos(self):
        self.ticket(MD_COPY); h = self.html()
        it = self.item(h, u"01-cartilhas-visuais-de-macieiras")
        self.assertIn(u"QUERO +40 DE MACIEIRAS", it)
        self.assertIn(u"+40 Cartilhas de Macieiras", it)          # o nome da caixa, diferente do cabeçalho
        self.assertIn(u"Mais 40 cartilhas visuais de macieiras", it)
        self.assertIn(u"Chega de adivinhar o corte no pomar.", it)
        self.assertIn(u"R$ 9,90", it)
        self.assertNotIn(u"Descrição interna", it)                   # campo interno não vai para o cartão

    def test_copy_corrida_de_documento_antigo_aparece_sem_negrito_nem_aspas(self):
        self.ticket(MD_COPY); h = self.html()
        self.assertIn(u"Yes, add the pear tree pack to my order. Pear trees need it too.",
                      self.item(h, u"02-cartilhas-visuais-de-pereiras"))
        c3 = self.item(h, u"03-cartilhas-visuais-de-videiras")
        self.assertIn(u"Sí, agrega las cartillas de vides por US$ 4.90.", c3)
        self.assertNotIn(u"rechazo", c3)                              # a objeção é campo interno
        c4 = self.item(h, u"04-cartilhas-visuais-de-figueiras")
        self.assertIn(u"Wall and potted figs reach your bench too.", c4)
        self.assertNotIn(u"&quot;Wall", c4)
        self.assertNotIn(u"**", h[h.index(u"Order bumps"):h.index(u"Produzir material dos marcados")])

    def test_copy_corrida_sem_crase_de_codigo(self):
        # molde em espanhol: "`Sí, agrega las 60 Fichas...`" aparecia com a crase no cartão
        h = telas._copy_bump({"copy": None, "copy_corrida": u"`Sí, agrega las 60 Fichas de Celular por US$ 4.90.`"})
        self.assertIn(u">Sí, agrega las 60 Fichas de Celular por US$ 4.90.<", h)
        self.assertNotIn(u"`", h)

    def test_ler_devolve_a_copy_corrida(self):
        bs = B.ler(self.oferta(MD_COPY))
        self.assertEqual([b["copy_corrida"] for b in bs], [
            u"", u"Yes, add the pear tree pack to my order.** Pear trees need it too.",
            u"Sí, agrega las cartillas de vides por US$ 4.90.", u"Wall and potted figs reach your bench too.", u""])
        self.assertIsNone(bs[3]["copy"])                              # 'Copy de checkout' não é o molde novo

    def test_sem_copy_nenhuma_so_nome_e_preco(self):
        self.ticket(MD_COPY); it = self.item(self.html(), u"05-cartilhas-visuais-de-citros")
        self.assertIn(u"Cartilhas Visuais de Citros", it)
        self.assertNotIn(u"Descrição interna", it)

    def test_todas_as_caixas_desmarcadas_com_copy_e_capa(self):
        self.ticket(MD_COPY); self.capa(u"01-cartilhas-visuais-de-macieiras")
        cx = self.caixas(self.html())
        self.assertEqual(len(cx), 5)
        self.assertEqual([m for _, m in cx], [False] * 5)

    def test_capa_ja_produzida_aparece_como_miniatura(self):
        self.ticket(MD_COPY); self.capa(u"01-cartilhas-visuais-de-macieiras")
        h = self.html()
        self.assertIn(u'src="/arq/CONSTRUCAO/x/Bumps/01-cartilhas-visuais-de-macieiras/capa.jpg"',
                      self.item(h, u"01-cartilhas-visuais-de-macieiras"))
        self.assertNotIn(u"<img", self.item(h, u"02-cartilhas-visuais-de-pereiras"))   # candidato não tem imagem
        self.assertEqual(h.count(u'alt="capa do bump"'), 1)

    def test_capa_da_pasta_de_mesmo_nome_vale_depois_de_mudar_o_numero(self):
        self.ticket(MD_COPY); self.capa(u"07-cartilhas-visuais-de-pereiras", nome="capa.png")
        self.assertIn(u"Bumps/07-cartilhas-visuais-de-pereiras/capa.png", self.item(self.html(), u"02-cartilhas-visuais-de-pereiras"))

    def test_so_a_capa_do_produzir_bumps_nem_a_da_construcao_antiga_nem_o_pacote(self):
        from construcao import capas_bumps as CAP
        self.ticket(MD_COPY)
        od = os.path.join(self.pasta, "Mockups", "otimizadas"); os.makedirs(od)
        with open(os.path.join(od, "09-bump-1-cartilhas-visuais-de-macieiras.webp"), "wb") as f: f.write(b"x")
        self.capa(u"_capas", nome="capa.jpg")
        os.makedirs(os.path.join(self.pasta, "Bumps", "_capas", "saida"))
        with open(os.path.join(self.pasta, "Bumps", "_capas", "saida", "01-cartilhas-visuais-de-macieiras.png"), "wb") as f: f.write(b"x")
        self.assertIsNone(CAP.produzida(self.pasta, u"01-cartilhas-visuais-de-macieiras"))
        self.assertIsNotNone(CAP.capa(self.pasta, u"01-cartilhas-visuais-de-macieiras"))   # a antiga continua lá, intocada
        self.assertNotIn(u'alt="capa do bump"', self.html())

    def test_produzida_com_duas_pastas_de_mesmo_nome_nao_escolhe(self):
        from construcao import capas_bumps as CAP
        p = self.oferta(MD_COPY)
        self.capa(u"07-cartilhas-visuais-de-pereiras", base=p); self.capa(u"08-cartilhas-visuais-de-pereiras", base=p)
        self.assertIsNone(CAP.produzida(p, u"02-cartilhas-visuais-de-pereiras"))
        self.assertTrue(CAP.produzida(p, u"07-cartilhas-visuais-de-pereiras").endswith(u"07-cartilhas-visuais-de-pereiras/capa.jpg"))
        self.assertIsNone(CAP.produzida(p, u""))


if __name__ == "__main__":
    unittest.main()
