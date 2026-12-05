# -*- coding: utf-8 -*-
u"""Refazer os mockups de uma oferta pronta, quando o operador escolheu o estilo errado.

O caso que pediu isto: a oferta do inverter em francês saiu com a família de mockup de bônus de uma
oferta de musculação, escolhida por engano na tela de estilos (05/10/2026). Trocar a escolha não
bastava: as imagens já estavam geradas, e o passo do Codex é retomável, então ele pula o que já
existe em saida/ e nada seria refeito.
"""
import glob, io, json, os, tempfile, unittest
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from manutencao import refazer_mockups as RM
from motor import config


def oferta(nome="x", com_saida=True):
    od = os.path.join(config.OFERTAS_DIR, "CONSTRUCAO", nome)
    for d in ("Mockups/prompts", "Mockups/anexos", "Mockups/saida", "pagina/img"):
        os.makedirs(os.path.join(od, d), exist_ok=True)
    with io.open(os.path.join(od, "Mockups", "PROMPT-CODEX.txt"), "w", encoding="utf-8") as f: f.write(u"pedido antigo")
    with io.open(os.path.join(od, "Mockups", "prompts", "01-principal.txt"), "w", encoding="utf-8") as f: f.write(u"prompt antigo")
    with io.open(os.path.join(od, "Mockups", "anexos", "A-REF-principal.png"), "wb") as f: f.write(b"ref antiga")
    if com_saida:
        for n in ("01-principal.png", "08-completo-final.png"):
            with io.open(os.path.join(od, "Mockups", "saida", n), "wb") as f: f.write(b"png antigo")
    with io.open(os.path.join(od, "pagina", "img", "01-principal-960.webp"), "wb") as f: f.write(b"webp da pagina")
    return od


class TestGuardar(unittest.TestCase):
    def test_tira_o_pacote_antigo_da_frente_sem_apagar(self):
        od = oferta("g1")
        destino = RM.guardar(od)
        self.assertTrue(os.path.isdir(destino))
        # o que saiu de cena continua existindo, inteiro
        self.assertTrue(os.path.exists(os.path.join(destino, "saida", "01-principal.png")))
        self.assertTrue(os.path.exists(os.path.join(destino, "prompts", "01-principal.txt")))
        self.assertTrue(os.path.exists(os.path.join(destino, "PROMPT-CODEX.txt")))
        # e a pasta de trabalho fica vazia, para o Codex não pular as peças velhas
        self.assertEqual(os.listdir(os.path.join(od, "Mockups", "saida")), [])
        self.assertEqual(os.listdir(os.path.join(od, "Mockups", "prompts")), [])
        self.assertFalse(os.path.exists(os.path.join(od, "Mockups", "PROMPT-CODEX.txt")))

    def test_a_pagina_nao_e_tocada(self):
        u"""A página continua com os mockups antigos até o passo que carrega os novos: refazer não
        pode deixar a oferta no ar sem imagem."""
        od = oferta("g2")
        RM.guardar(od)
        self.assertTrue(os.path.exists(os.path.join(od, "pagina", "img", "01-principal-960.webp")))

    def test_rodada_seguinte_nao_sobrescreve_a_anterior(self):
        od = oferta("g3")
        d1 = RM.guardar(od)
        oferta("g3")      # refaz o pacote como se a rodada 1 tivesse rodado
        d2 = RM.guardar(od)
        self.assertNotEqual(d1, d2)
        self.assertTrue(os.path.exists(os.path.join(d1, "saida", "01-principal.png")))
        self.assertTrue(os.path.exists(os.path.join(d2, "saida", "01-principal.png")))

    def test_sem_pacote_nenhum_nao_quebra(self):
        od = os.path.join(config.OFERTAS_DIR, "CONSTRUCAO", "g4"); os.makedirs(od)
        self.assertIsNone(RM.guardar(od))


class TestTicket(unittest.TestCase):
    def ticket_constr(self, id_="constr-x"):
        return {"id": id_, "oferta": "CONSTRUCAO/x", "estado": "concluido",
                "entrada": {"titulo": u"Oferta X", "mockup_principal": "livro-aberto-basico",
                            "mockup_bonus": "caixa-software-neon", "mockup_completo": "pilha-de-guias-completo"}}

    def test_cria_o_ticket_com_a_entrada_da_oferta(self):
        tid, erro = RM.ticket(self.ticket_constr())
        self.assertIsNone(erro)
        self.assertEqual(tid, "rmock-x")
        with io.open(os.path.join(config.FILA_DIR, tid + ".json"), encoding="utf-8") as f: t = json.load(f)
        self.assertEqual((t["fluxo"], t["estado"], t["origem"]), ("refazer-mockups", "pendente", "constr-x"))
        # os estilos viajam na entrada: é deles que o prompt do pacote lê o que gerar
        self.assertEqual(t["entrada"]["mockup_bonus"], "caixa-software-neon")

    def test_recusa_quando_ja_existe_um_rodando(self):
        RM.ticket(self.ticket_constr("constr-y"))
        tid, erro = RM.ticket(self.ticket_constr("constr-y"))
        self.assertIn(u"já existe", erro or u"")

    def test_ticket_concluido_pode_rodar_de_novo(self):
        tid, _ = RM.ticket(self.ticket_constr("constr-z"))
        p = os.path.join(config.FILA_DIR, tid + ".json")
        with io.open(p, encoding="utf-8") as f: t = json.load(f)
        t["estado"] = "concluido"
        with io.open(p, "w", encoding="utf-8") as f: f.write(json.dumps(t, ensure_ascii=False))
        tid2, erro = RM.ticket(self.ticket_constr("constr-z"))
        self.assertIsNone(erro); self.assertEqual(tid2, tid)


class TestFluxo(unittest.TestCase):
    def setUp(self):
        with io.open(os.path.join(RAIZ, "fluxos", "refazer-mockups.json"), encoding="utf-8") as f:
            self.f = json.load(f)

    def test_os_cinco_passos_na_ordem(self):
        self.assertEqual([(p["nome"], p["tipo"]) for p in self.f["passos"]],
                         [("guardar-mockups-antigos", "script"), ("pacote-mockups", "claude"),
                          ("imagens-mockups", "codex"), ("conferir-imagens", "codex"),
                          ("carregar-na-pagina", "claude")])

    def test_o_pacote_le_os_tres_estilos_escolhidos(self):
        p = next(x for x in self.f["passos"] if x["nome"] == "pacote-mockups")
        for chave in ("{mockup_principal}", "{mockup_bonus}", "{mockup_completo}"):
            self.assertIn(chave, p["prompt"], chave)

    def test_o_codex_roda_so_na_pasta_de_mockups(self):
        u"""Depoimentos e entregável não entram: refazer mockup não regera o resto da oferta."""
        for nome in ("imagens-mockups", "conferir-imagens"):
            p = next(x for x in self.f["passos"] if x["nome"] == nome)
            self.assertEqual(p["pastas"], ["Mockups"], nome)

    def test_a_pagina_so_recebe_os_slots_de_mockup(self):
        p = next(x for x in self.f["passos"] if x["nome"] == "carregar-na-pagina")
        self.assertIn(u"01-principal-960.webp", p["prompt"])
        self.assertIn(u"08-completo-final", p["prompt"])
        self.assertNotIn(u"carrossel", p["prompt"].lower())


class TestBotaoDoPainel(unittest.TestCase):
    u"""O botão só aparece quando faz sentido: com a página pronta (é dela que saem os nomes dos
    slots de imagem) e com a construção parada."""

    def setUp(self):
        from painel import telas, servidor
        self.telas, self.servidor = telas, servidor
        config.FILA_DIR = os.environ["FILA_DIR"] = tempfile.mkdtemp()
        config.OFERTAS_DIR = os.environ["OFERTAS_DIR"] = tempfile.mkdtemp()

    def constr(self, estado="concluido", com_pagina=True):
        od = os.path.join(config.OFERTAS_DIR, "CONSTRUCAO", "x")
        os.makedirs(os.path.join(od, "pagina", "img"), exist_ok=True)
        if com_pagina:
            with io.open(os.path.join(od, "pagina", "index.html"), "w", encoding="utf-8") as f:
                f.write(u"<html lang='fr-FR'><body></body></html>")
        t = {"id": "constr-x", "oferta": "CONSTRUCAO/x", "estado": estado, "passo": 9,
             "entrada": {"titulo": u"Oferta X", "estilos": {"entregavel": "a", "mockup_principal": "b",
                                                            "mockup_bonus": "c", "mockup_completo": "d"},
                         "mockup_principal": "b", "mockup_bonus": "c", "mockup_completo": "d"}}
        with io.open(os.path.join(config.FILA_DIR, "constr-x.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        return t, od

    def test_a_acao_enfileira_o_ticket(self):
        self.constr()
        form = {"acao": ["refazer_mockups"], "id": ["constr-x"]}
        self.assertIsNone(self.servidor.acao(form))
        self.assertTrue(os.path.exists(os.path.join(config.FILA_DIR, "rmock-x.json")))
        self.assertIn(u"rmock-x", form["_aviso"][0])

    def test_a_acao_recusa_ticket_que_nao_existe(self):
        self.assertIn(u"não encontrado", self.servidor.acao({"acao": ["refazer_mockups"], "id": ["constr-nada"]}) or u"")


if __name__ == "__main__":
    unittest.main()
