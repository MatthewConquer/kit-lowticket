# -*- coding: utf-8 -*-
"""O cartão e a ação que transformam um order bump pronto em oferta.

A oferta que sai de um bump é OFERTA NORMAL: mesmo fluxo, mesmo primeiro passo, mesma concepção.
Ela não para na tela de estilos porque os estilos e o ticket vêm da oferta de origem e não sobrou nada para
escolher ali, o mesmo motivo pelo qual o levar_idioma já nasce pendente. Nada no sistema a trata diferente depois. O que muda é a modelagem, porque a persona e
a promessa são do bump e não da mãe, e as instruções, que contam ao agente onde está o material que o
bump já tem escrito.
"""
import io, json, os, tempfile, unittest
os.environ["FILA_DIR"] = tempfile.mkdtemp(); os.environ["OFERTAS_DIR"] = tempfile.mkdtemp()
os.environ["LOGS_DIR"] = tempfile.mkdtemp()
from unittest import mock
from motor import config as _cfg
from painel import dados as D, servidor, telas

MD = (u"# ORDER BUMPS\n\n## Bumps nossos\n\n"
      u'### ORDER BUMP 5: "+30 Cartilhas de Poda de Fruteiras"\n'
      u"**Preço: R$ 12,90**\n**Origem do bump: nosso**\n"
      u"- **Por que venderia sozinho:** dor própria de madrugada.\n\n"
      u'### ORDER BUMP 3: "Planilha da Primeira Tentativa"\n'
      u"**Preço: R$ 12,90**\n**Origem do bump: nosso**\n"
      u"- **Por que venderia sozinho:** controle que ninguém faz.\n")

INDICE = (u"# 08 Entregável principal\n\n"
          u"**Produto:** +101 Cartilhas Visuais de Poda de Fruteiras (docs/02-oferta.md).\n\n"
          u"## Números do índice\n- 123 páginas no total; **101 cartilhas** de 6 blocos.\n")


def escrever(caminho, texto):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with io.open(caminho, "w", encoding="utf-8") as f: f.write(texto)


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR
        self._aviso = mock.patch.object(servidor.telegram, "avisar"); self._aviso.start()

    def tearDown(self):
        self._aviso.stop()
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = self._orig

    def gravar_ticket(self, t):
        with io.open(os.path.join(_cfg.FILA_DIR, t["id"] + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        return t

    def salvo(self, tid):
        with io.open(os.path.join(_cfg.FILA_DIR, tid + ".json"), encoding="utf-8") as f: return json.load(f)

    def mae(self, tid="constr-atlas", pasta="atlas", idioma="pt", md=MD, indice=INDICE,
            bumps=("05-30-cartilhas-de-poda-de-fruteiras",)):
        # a forma real de uma mãe: o entregável como a palavra 'concorrente' (11 das 24 estão assim) e os
        # três mockups com chave do arsenal
        en = {"titulo": u"Atlas de Poda", "modo": "persona",
              "estilos": {"entregavel": "concorrente", "mockup_principal": "x", "mockup_bonus": "x",
                          "mockup_completo": "x"},
              "estilo_entregavel": "concorrente", "mockup_principal": "x", "mockup_bonus": "x",
              "mockup_completo": "x", "moeda": "BRL", "preco_basico": u"R$ 27,90",
              "preco_completo": u"R$ 37,90", "preco_basico_num": u"27,90", "preco_completo_num": u"37,90",
              "concepcao_id": "2026-10-19-02-atlas", "concepcao_dir": "/ofertas/GARIMPO/<data>/02-atlas",
              "url_concorrente": "https://exemplo.com/atlas", "instrucoes": u"",
              "bumps_escolhidos": [{"id": "05-x"}], "bumps_texto": u"linha do bump"}
        if idioma != "pt":
            # uma tradução carrega isto na entrada, posto lá pela ação levar_idioma
            en.update(idioma=idioma, modo="traducao", origem_id="constr-atlas", origem_idioma="pt",
                      origem_dir=os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "atlas"))
        t = self.gravar_ticket({"id": tid, "oferta": os.path.join("CONSTRUCAO", pasta), "fluxo": "construir-oferta",
                                "estado": "concluido", "passo": 22, "entrada": en})
        d = D.pasta_oferta(t)
        escrever(os.path.join(d, "docs", "05-bumps.md"), md)
        escrever(os.path.join(d, "docs", "08-entregavel.md"), indice)
        escrever(os.path.join(d, "ENTREGA.md"), u"# Entrega\n")
        escrever(os.path.join(d, "docs", "07-estilo.md"),
                 u"# 07 · Estilo do entregável\n\n**Estilo escolhido:** `exemplo/cartilhas-de-poda-de-fruteiras`\n")
        for b in bumps: escrever(os.path.join(d, "Bumps", b, b + ".pdf"), u"pdf")
        return t


class TestBumpsQueViramOferta(Base):
    def test_id_da_oferta_usa_o_slug_da_pasta(self):
        t = self.mae()
        self.assertEqual(D.id_oferta_do_bump(t, "05-30-cartilhas-de-poda-de-fruteiras"), "constr-atlas-b05")

    def test_id_de_uma_traducao_nao_colide_com_o_da_raiz(self):
        raiz = self.mae(tid="constr-atlas", pasta="atlas")
        trad = self.mae(tid="trad-en-atlas", pasta="atlas-en")
        self.assertEqual(D.id_oferta_do_bump(raiz, "05-30-cartilhas-de-poda-de-fruteiras"), "constr-atlas-b05")
        self.assertEqual(D.id_oferta_do_bump(trad, "05-30-cartilhas-de-poda-de-fruteiras"), "constr-atlas-en-b05")

    def test_oferta_de_bump_de_oferta_de_bump_encadeia_sem_quebrar_slug_base(self):
        t = self.mae(tid="constr-atlas-b05", pasta="atlas-b05")
        novo = D.id_oferta_do_bump(t, "05-30-cartilhas-de-poda-de-fruteiras")
        self.assertEqual(novo, "constr-atlas-b05-b05")
        self.assertEqual(D.slug_base(novo), "atlas-b05-b05")
        self.assertEqual(D.id_derivado("compl-", novo), "compl-atlas-b05-b05")

    def test_lista_o_bump_pronto_com_nome_preco_e_tese(self):
        t = self.mae()
        bs = D.bumps_que_viram_oferta(t)
        self.assertEqual([b["id"] for b in bs], ["05-30-cartilhas-de-poda-de-fruteiras"])
        self.assertEqual(bs[0]["nome"], u"+30 Cartilhas de Poda de Fruteiras")
        self.assertEqual(bs[0]["preco"], u"R$ 12,90")
        self.assertEqual(bs[0]["origem"], u"nosso")
        self.assertIn(u"dor própria de madrugada", bs[0]["tese"])
        self.assertFalse(bs[0]["planilha"])
        self.assertEqual(bs[0]["oferta_id"], "constr-atlas-b05")
        self.assertIsNone(bs[0]["ticket_da_oferta"])

    def test_conta_as_paginas_que_o_bump_ja_tem(self):
        t = self.mae()
        d = os.path.join(D.pasta_oferta(t), "Bumps", "05-30-cartilhas-de-poda-de-fruteiras", "prompts")
        for i in range(1, 33): escrever(os.path.join(d, "OB5-%02d-x.txt" % i), u"prompt")
        self.assertEqual(D.bumps_que_viram_oferta(t)[0]["paginas"], 32)

    def test_bump_sem_pasta_de_prompts_conta_zero(self):
        self.assertEqual(D.bumps_que_viram_oferta(self.mae())[0]["paginas"], 0)

    def test_bump_de_planilha_vem_marcado(self):
        t = self.mae(bumps=("03-planilha-da-primeira-tentativa",))
        escrever(os.path.join(D.pasta_oferta(t), "Bumps", "03-planilha-da-primeira-tentativa", "x.xlsx"), u"x")
        self.assertTrue(D.bumps_que_viram_oferta(t)[0]["planilha"])

    def test_bump_pronto_sem_bloco_no_documento_ainda_aparece(self):
        """05-bumps.md legado, em que o id da pasta não casa com bloco nenhum: o botão não pode sumir nem estourar."""
        t = self.mae(md=u"# ORDER BUMPS\n\nsem bloco nenhum aqui\n")
        b = D.bumps_que_viram_oferta(t)[0]
        self.assertEqual(b["id"], "05-30-cartilhas-de-poda-de-fruteiras")
        self.assertEqual(b["tese"], u"")
        self.assertEqual(b["nome"], u"30 cartilhas de poda de fruteiras")

    def test_oferta_que_ja_existe_vem_no_item(self):
        t = self.mae()
        self.gravar_ticket({"id": "constr-atlas-b05", "oferta": "CONSTRUCAO/atlas-b05",
                            "fluxo": "construir-oferta", "estado": "pendente", "passo": 0, "entrada": {}})
        self.assertEqual(D.bumps_que_viram_oferta(t)[0]["ticket_da_oferta"]["id"], "constr-atlas-b05")


class TestRecusas(Base):
    def form(self, bump="05-30-cartilhas-de-poda-de-fruteiras", tid="constr-atlas"):
        return {"acao": ["virar_oferta"], "id": [tid], "bump": [bump]}

    def test_bump_que_nao_esta_pronto_e_recusado(self):
        self.mae(bumps=())
        self.assertIn(u"ainda não foi produzido", servidor.acao(self.form()))
        self.assertFalse(os.path.exists(os.path.join(_cfg.FILA_DIR, "constr-atlas-b05.json")))

    def test_pagina_da_mae_nao_pronta_e_recusada(self):
        t = self.mae(); os.remove(os.path.join(D.pasta_oferta(t), "ENTREGA.md"))
        t["estado"] = "em_andamento"; self.gravar_ticket(t)
        self.assertIn(u"ainda não está pronta", servidor.acao(self.form()))
        self.assertFalse(os.path.exists(os.path.join(_cfg.FILA_DIR, "constr-atlas-b05.json")))

    def test_oferta_que_ja_existe_nao_duplica(self):
        self.mae()
        self.gravar_ticket({"id": "constr-atlas-b05", "oferta": "CONSTRUCAO/atlas-b05",
                            "fluxo": "construir-oferta", "estado": "pendente", "passo": 0, "entrada": {}})
        self.assertIn(u"já existe: constr-atlas-b05", servidor.acao(self.form()))

    def test_a_recusa_de_ja_existe_vem_antes_da_de_promessa(self):
        """Senão um bump que já virou oferta, numa mãe de promessa ilegível, diz 'não consegui ler as peças',
        que manda o operador consertar um documento que não é o problema dele."""
        self.mae(indice=u"# 08\nsem promessa\n")
        self.gravar_ticket({"id": "constr-atlas-b05", "oferta": "CONSTRUCAO/atlas-b05",
                            "fluxo": "construir-oferta", "estado": "pendente", "passo": 0, "entrada": {}})
        self.assertIn(u"já existe: constr-atlas-b05", servidor.acao(self.form()))

    def test_mae_sem_promessa_legivel_e_recusada(self):
        """O número é a espinha: sem ele, recado, nunca um alvo adivinhado."""
        self.mae(indice=u"# 08\nsem promessa\n")
        self.assertIn(u"quantas peças", servidor.acao(self.form()))
        self.assertFalse(os.path.exists(os.path.join(_cfg.FILA_DIR, "constr-atlas-b05.json")))

    def test_planilha_e_recusada(self):
        t = self.mae(bumps=("03-planilha-da-primeira-tentativa",))
        escrever(os.path.join(D.pasta_oferta(t), "Bumps", "03-planilha-da-primeira-tentativa", "x.xlsx"), u"x")
        self.assertIn(u"planilha", servidor.acao(self.form(bump="03-planilha-da-primeira-tentativa")))
        self.assertFalse(os.path.exists(os.path.join(_cfg.FILA_DIR, "constr-atlas-b03.json")))

    def test_bump_de_outra_oferta_e_recusado(self):
        self.mae()
        self.assertIn(u"ainda não foi produzido", servidor.acao(self.form(bump="99-nada")))

    def test_ticket_que_nao_existe_e_recusado(self):
        self.assertIn(u"não encontrado", servidor.acao(self.form(tid="constr-nada")))

    def test_ticket_ilegivel_no_lugar_da_oferta_nao_e_sobrescrito(self):
        """O guarda era uma leitura de JSON, e JSON pela metade (o salvar_json trunca e escreve) voltava
        None, que lido como 'não existe' fazia a oferta nova passar por cima do ticket do vizinho."""
        self.mae(bumps=("05-30-cartilhas-de-poda-de-fruteiras", "05-30-cartilhas-de-poda-de-fruteiras-2"))
        with io.open(os.path.join(_cfg.FILA_DIR, "constr-atlas-b05.json"), "w", encoding="utf-8") as f:
            f.write(u'{"id": "constr-atlas-b05", "ofe')
        self.assertIsNotNone(servidor.acao(self.form()))
        with io.open(os.path.join(_cfg.FILA_DIR, "constr-atlas-b05.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), u'{"id": "constr-atlas-b05", "ofe')


class TestTituloNoCartao(Base):
    """A tela de estilos era onde o operador via a headline sintetizada antes de soltar. Sem essa parada, o
    título que a oferta vai ter aparece no cartão, antes do clique."""

    def test_o_cartao_diz_o_titulo_que_a_oferta_vai_ter(self):
        html = telas._cartao_virar_oferta(self.mae(), True)
        self.assertIn(u"+101 Cartilhas de Poda de Fruteiras", html)

    def test_o_pop_up_de_confirmacao_nao_promete_mais_uma_parada(self):
        html = telas._cartao_virar_oferta(self.mae(), True)
        self.assertNotIn(u"esperando você conferir a headline e soltar", html)
        self.assertIn(u"direto para a fila", html)


class TestTicket(Base):
    def form(self, bump="05-30-cartilhas-de-poda-de-fruteiras", tid="constr-atlas"):
        return {"acao": ["virar_oferta"], "id": [tid], "bump": [bump]}

    def test_o_ticket_e_de_oferta_normal(self):
        """Regra do operador, 05/11/2026: o processo de construção que já existe se repete, e ela entra
        como oferta normal, igual todas as outras. Nenhum fluxo próprio, nenhum passo próprio."""
        self.mae()
        self.assertIsNone(servidor.acao(self.form()))
        t = self.salvo("constr-atlas-b05")
        self.assertEqual(t["fluxo"], servidor.FLUXO_CONSTRUCAO)
        self.assertEqual(t["fluxo"], "construir-oferta")
        self.assertEqual(t["oferta"], os.path.join("CONSTRUCAO", "atlas-b05"))
        self.assertEqual(t["estado"], "pendente")
        self.assertEqual(t["passo"], 0)
        self.assertEqual(t["prioridade"], 2)
        self.assertTrue(D.eh_raiz(t["id"]))

    def test_nasce_na_fila_porque_nao_sobrou_nada_para_escolher_na_tela(self):
        """Regra do operador, 06/11/2026: pôs dois bumps para rodar e os dois pararam em "escolher estilos".

        Os quatro estilos vêm da oferta de origem e já abrem marcados, e o ticket vem dela também, então a
        tela não tem o que perguntar: só um clique. Pior num idioma que não é o português, onde o entregável
        herdado foi destilado do concorrente e o botão ainda exigia digitar CONFIRMAR num pop-up, por uma
        decisão que foi tomada quando a oferta de ORIGEM foi construída. O levar_idioma já resolve isso do
        mesmo jeito e pelo mesmo motivo: "nasce pendente, e não aguardando_estilo: os estilos da origem
        viajam na entrada".
        """
        self.mae()
        servidor.acao(self.form())
        t = self.salvo("constr-atlas-b05")
        self.assertEqual(t["estado"], "pendente")
        self.assertEqual(t["passo"], 0)
        self.assertEqual(t["entrada"]["estilos"]["entregavel"], "exemplo/cartilhas-de-poda-de-fruteiras")
        self.assertEqual(t["entrada"]["estilo_entregavel"], "exemplo/cartilhas-de-poda-de-fruteiras")
        self.assertEqual(t["entrada"]["preco_completo"], u"R$ 37,90")

    def test_numa_traducao_tambem_nasce_na_fila(self):
        """É no idioma estrangeiro que a parada custava mais caro, por causa do pop-up do CONFIRMAR."""
        self.mae(idioma="es")
        servidor.acao(self.form())
        t = self.salvo("constr-atlas-b05")
        self.assertEqual(t["estado"], "pendente")
        self.assertEqual(t["entrada"]["modo"], "persona")
        self.assertEqual(t["entrada"]["idioma"], "es")

    def test_a_entrada_continua_editavel_depois_de_nascer(self):
        """A headline é sintetizada do nome do bump e pode sair errada, então o operador ainda precisa poder
        trocá-la: o painel libera a edição enquanto o passo é 0 e o estado é um destes."""
        self.mae()
        servidor.acao(self.form())
        t = self.salvo("constr-atlas-b05")
        self.assertIn(t["estado"], ("aguardando_estilo", "pendente", "pausado"))
        self.assertEqual(t["passo"], 0)

    def test_a_entrada_nao_leva_campo_inventado_para_esta_feature(self):
        """Oferta normal quer dizer entrada normal: quem carrega o que esta oferta tem de diferente é a
        modelagem e as instruções, que toda construção já tem."""
        self.mae()
        servidor.acao(self.form())
        en = self.salvo("constr-atlas-b05")["entrada"]
        for k in ("promovido_de", "alvo_paginas", "alvo_unidade", "alvo_fonte", "veio_do_bump"):
            self.assertNotIn(k, en, k)
        self.assertEqual(en["concepcao_id"], "2026-10-19-02-atlas")
        self.assertEqual(en["concepcao_dir"], "/ofertas/GARIMPO/<data>/02-atlas")
        self.assertEqual(en["url_concorrente"], "https://exemplo.com/atlas")

    def test_o_ticket_nao_leva_origem(self):
        """versoes() resolve por origem antes de tudo: com ela, o cartão da oferta nova listaria as
        traduções da mãe como se fossem dela."""
        self.mae()
        self.gravar_ticket({"id": "trad-en-atlas", "oferta": "CONSTRUCAO/atlas-en", "fluxo": "levar-idioma",
                            "estado": "concluido", "passo": 16, "entrada": {"idioma": "en"}})
        servidor.acao(self.form())
        t = self.salvo("constr-atlas-b05")
        self.assertNotIn("origem", t)
        v = D.versoes(t)
        self.assertEqual(v["pt"]["id"], "constr-atlas-b05")
        self.assertIsNone(v["en"])

    def test_a_modelagem_e_a_do_bump_com_a_promessa_no_tamanho_da_mae(self):
        self.mae()
        servidor.acao(self.form())
        en = self.salvo("constr-atlas-b05")["entrada"]
        m = en["modelagem"]
        self.assertEqual(m["n"], "b05")
        self.assertEqual(m["nome"], u"+30 Cartilhas de Poda de Fruteiras")
        self.assertEqual(m["headline"], u"+101 Cartilhas de Poda de Fruteiras")
        self.assertIn(u"dor própria de madrugada", m["quem_compra"])
        self.assertEqual(en["titulo"], u"+101 Cartilhas de Poda de Fruteiras")

    def test_as_instrucoes_contam_de_onde_ela_veio_e_o_que_reusar(self):
        """É o campo que o preâmbulo de toda construção já injeta, e prevalece sobre as regras dele.
        Sem ele a oferta reescreveria da estaca zero 30 páginas que já estão escritas."""
        t = self.mae()
        servidor.acao(self.form())
        ins = self.salvo("constr-atlas-b05")["entrada"]["instrucoes"]
        for p in (u"order bump", u"05", u"+30 Cartilhas de Poda de Fruteiras", D.pasta_oferta(t),
                  u"src/bumps/conteudo.py", u"MATERIAL COMPLEMENTAR", u"101 cartilha",
                  u"não repit", u"rodapé"):
            self.assertIn(p, ins, p)

    def test_as_instrucoes_dizem_quando_o_bump_nao_tem_tese(self):
        self.mae(md=u"# ORDER BUMPS\n\n## Bumps do concorrente\n\n"
                    u'### ORDER BUMP 5: "+30 Cartilhas de Poda de Fruteiras"\n'
                    u"**Preço: R$ 12,90**\n**Origem do bump: concorrente (abc)**\n"
                    u"- **Descrição:** o mesmo bump que ele vende, movido para o tórax.\n")
        servidor.acao(self.form())
        ins = self.salvo("constr-atlas-b05")["entrada"]["instrucoes"]
        self.assertIn(u"não tem tese de vender sozinho escrita", ins)
        self.assertIn(u"movido para o tórax", ins)

    def test_a_entrada_nao_leva_os_bumps_da_mae(self):
        self.mae()
        servidor.acao(self.form())
        en = self.salvo("constr-atlas-b05")["entrada"]
        self.assertNotIn("bumps_escolhidos", en)
        self.assertNotIn("bumps_texto", en)

    def test_o_ticket_segue_o_da_oferta_de_origem(self):
        """Regra do operador, 05/11/2026: o ticket sempre segue o da oferta originária."""
        self.mae()
        servidor.acao(self.form())
        en = self.salvo("constr-atlas-b05")["entrada"]
        self.assertEqual(en["preco_basico"], u"R$ 27,90")
        self.assertEqual(en["preco_completo"], u"R$ 37,90")
        self.assertEqual(en["preco_basico_num"], u"27,90")
        self.assertEqual(en["preco_completo_num"], u"37,90")
        self.assertEqual(en["moeda"], "BRL")

    def test_o_ticket_de_uma_traducao_segue_a_moeda_dela(self):
        t = self.mae(tid="trad-en-atlas", pasta="atlas-en", idioma="en")
        t["entrada"].update(moeda="USD", preco_basico=u"$9.90", preco_completo=u"$14.90",
                            preco_basico_num=u"9.90", preco_completo_num=u"14.90")
        self.gravar_ticket(t)
        self.assertIsNone(servidor.acao(self.form(tid="trad-en-atlas")))
        en = self.salvo("constr-atlas-en-b05")["entrada"]
        self.assertEqual((en["moeda"], en["preco_basico"], en["preco_completo"]), ("USD", u"$9.90", u"$14.90"))

    def test_os_estilos_vem_marcados_da_mae(self):
        """Regra do operador, 05/11/2026: os estilos já vêm selecionados a partir da oferta principal."""
        self.mae()
        servidor.acao(self.form())
        en = self.salvo("constr-atlas-b05")["entrada"]
        self.assertEqual(en["mockup_principal"], "x")
        self.assertEqual(en["mockup_bonus"], "x")
        self.assertEqual(en["mockup_completo"], "x")
        self.assertEqual(en["estilos"]["mockup_principal"], "x")

    def test_o_entregavel_vira_a_folha_que_a_mae_ingeriu_e_nao_a_palavra_concorrente(self):
        """'concorrente' quer dizer 'ingira as páginas dele'. A oferta nova herda a folha que a mãe já
        ingeriu, e o nome dela está no docs/07-estilo.md da mãe."""
        self.mae()
        servidor.acao(self.form())
        en = self.salvo("constr-atlas-b05")["entrada"]
        self.assertEqual(en["estilo_entregavel"], u"exemplo/cartilhas-de-poda-de-fruteiras")
        self.assertEqual(en["estilos"]["entregavel"], u"exemplo/cartilhas-de-poda-de-fruteiras")

    def test_estilo_da_mae_que_ja_e_do_cofre_viaja_igual(self):
        t = self.mae()
        t["entrada"]["estilo_entregavel"] = u"exemplo/outro-estilo"
        t["entrada"]["estilos"]["entregavel"] = u"exemplo/outro-estilo"
        self.gravar_ticket(t)
        os.remove(os.path.join(D.pasta_oferta(t), "docs", "07-estilo.md"))
        servidor.acao(self.form())
        en = self.salvo("constr-atlas-b05")["entrada"]
        self.assertEqual(en["estilo_entregavel"], u"exemplo/outro-estilo")

    def test_a_entrada_nao_leva_as_chaves_de_traducao_da_mae(self):
        """A oferta que sai de um bump de uma tradução é oferta própria, não tradução de nada: herdar
        origem_dir, origem_id, origem_idioma e modo traducao faria o saidas_ok comparar a saída dela com
        a da raiz, o refazer_bumps classificá-la como tradução e o painel apontá-la para a oferta errada."""
        self.mae(tid="trad-en-atlas", pasta="atlas-en", idioma="en")
        self.assertIsNone(servidor.acao(self.form(tid="trad-en-atlas")))
        en = self.salvo("constr-atlas-en-b05")["entrada"]
        for k in ("origem_dir", "origem_id", "origem_idioma"):
            self.assertNotIn(k, en, k)
        self.assertNotEqual(en.get("modo"), "traducao")
        self.assertEqual(en["idioma"], "en")

    def test_a_oferta_da_raiz_e_a_da_traducao_convivem(self):
        self.mae(tid="constr-atlas", pasta="atlas")
        self.mae(tid="trad-en-atlas", pasta="atlas-en", idioma="en")
        self.assertIsNone(servidor.acao(self.form(tid="constr-atlas")))
        self.assertIsNone(servidor.acao(self.form(tid="trad-en-atlas")))
        self.assertTrue(os.path.exists(os.path.join(_cfg.FILA_DIR, "constr-atlas-b05.json")))
        self.assertTrue(os.path.exists(os.path.join(_cfg.FILA_DIR, "constr-atlas-en-b05.json")))

    def test_dois_bumps_com_o_mesmo_numero_nao_sobrescrevem_um_ao_outro(self):
        """O _ler desambigua com sufixo (05-x e 05-x-2); o NN da pasta repete e o id da oferta também,
        então o segundo é recusado e o ticket do primeiro fica intacto, com o bump dele nas instruções."""
        self.mae(bumps=("05-30-cartilhas-de-poda-de-fruteiras", "05-30-cartilhas-de-poda-de-fruteiras-2"))
        self.assertIsNone(servidor.acao(self.form()))
        self.assertIsNotNone(servidor.acao(self.form(bump="05-30-cartilhas-de-poda-de-fruteiras-2")))
        self.assertIn(u"`05-30-cartilhas-de-poda-de-fruteiras`",
                      self.salvo("constr-atlas-b05")["entrada"]["instrucoes"])

    def test_a_unidade_da_promessa_e_a_do_bump_e_nao_a_da_mae(self):
        """A mãe entrega cartilha; o bump de DOCX entrega modelo de laudo, e a promessa dele é de 101
        modelos de laudo."""
        md = (u"# ORDER BUMPS\n\n## Bumps nossos\n\n"
              u'### ORDER BUMP 1: "+40 Modelos de Laudo de Poda de Videira"\n'
              u"**Preço: R$ 12,90**\n**Origem do bump: nosso**\n"
              u"- **Por que venderia sozinho:** quem termina o exame precisa escrever.\n")
        self.mae(md=md, bumps=("01-40-modelos-de-laudo-de-poda-de-videira",))
        self.assertIsNone(servidor.acao(self.form(bump="01-40-modelos-de-laudo-de-poda-de-videira")))
        en = self.salvo("constr-atlas-b01")["entrada"]
        self.assertEqual(en["modelagem"]["headline"], u"+101 Modelos de Laudo de Poda de Videira")
        self.assertIn(u"101 modelo de laudo", en["instrucoes"])


class TestCartao(Base):
    def html(self, tid="constr-atlas"):
        with mock.patch.object(D, "contadores", return_value={}):
            return telas.construcao(tid)

    def cartao(self, tid="constr-atlas", pronta=True):
        """O cartão sozinho. A página inteira não serve para conferir TEXTO do bump: a aba Documentos
        despeja o docs/05-bumps.md nela, e a asserção passaria sem o cartão mostrar nada."""
        return telas._cartao_virar_oferta(D.ticket(tid), pronta)

    def form(self, bump="05-30-cartilhas-de-poda-de-fruteiras", tid="constr-atlas"):
        return {"acao": ["virar_oferta"], "id": [tid], "bump": [bump]}

    def test_o_cartao_esta_na_pagina_da_construcao(self):
        self.mae(); h = self.html()
        self.assertIn(u"Virar oferta", h)
        self.assertIn(u'name="acao" value="virar_oferta"', h)
        self.assertIn(u'name="bump" value="05-30-cartilhas-de-poda-de-fruteiras"', h)

    def test_um_botao_por_bump_pronto_com_nome_preco_promessa_e_tese(self):
        self.mae(); c = self.cartao()
        self.assertIn(u"+30 Cartilhas de Poda de Fruteiras", c)
        self.assertIn(u"R$ 12,90", c)
        self.assertIn(u"101", c)
        self.assertIn(u"dor própria de madrugada", c)
        self.assertEqual(c.count(u'value="virar_oferta"'), 1)

    def test_oferta_sem_bump_pronto_nao_mostra_o_cartao(self):
        self.mae(bumps=()); h = self.html()
        self.assertNotIn(u"Virar oferta", h)

    def test_pagina_nao_pronta_mostra_o_bump_apagado_e_sem_botao(self):
        t = self.mae(); os.remove(os.path.join(D.pasta_oferta(t), "ENTREGA.md"))
        t["estado"] = "em_andamento"; self.gravar_ticket(t)
        c = self.cartao(pronta=False)
        self.assertIn(u"+30 Cartilhas de Poda de Fruteiras", c)
        self.assertNotIn(u'value="virar_oferta"', c)
        self.assertNotIn(u'value="virar_oferta"', self.html())

    def test_planilha_aparece_sem_botao_e_com_o_motivo(self):
        t = self.mae(bumps=("03-planilha-da-primeira-tentativa",))
        escrever(os.path.join(D.pasta_oferta(t), "Bumps", "03-planilha-da-primeira-tentativa", "x.xlsx"), u"x")
        c = self.cartao()
        self.assertIn(u"planilha", c)
        self.assertNotIn(u'value="virar_oferta"', c)

    def test_bump_do_concorrente_mostra_a_descricao_no_lugar_da_tese(self):
        md = (u"# ORDER BUMPS\n\n## Bumps do concorrente\n\n"
              u'### ORDER BUMP 5: "+30 Cartilhas de Poda de Fruteiras"\n'
              u"**Preço: R$ 12,90**\n**Origem do bump: concorrente (abc)**\n"
              u"- **Descrição:** o mesmo bump que ele vende, movido para o tórax.\n")
        self.mae(md=md); c = self.cartao()
        self.assertIn(u"não tem tese de vender sozinho escrita", c)
        self.assertIn(u"movido para o tórax", c)
        self.assertIn(u'value="virar_oferta"', c)

    def test_oferta_que_ja_existe_vira_link(self):
        self.mae()
        servidor.acao(self.form())
        h = self.html()
        self.assertIn(u'href="/construcao/constr-atlas-b05"', h)
        self.assertNotIn(u'value="virar_oferta"', h)


if __name__ == "__main__":
    unittest.main()
