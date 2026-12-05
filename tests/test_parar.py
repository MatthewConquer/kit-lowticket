# -*- coding: utf-8 -*-
"""Parar o agente de um ticket: a árvore dele e só ela, nunca o grupo (o grupo é o do despachante)."""
import os, tempfile, unittest
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
from motor import parar as P

# (pid, ppid, comando): o despachante, dois agentes e os filhos de cada um
PROCS = [
    (100, 1, "/usr/bin/python3 /home/agentes/agentes/despachante.py"),
    (200, 100, "/usr/bin/python3 /home/agentes/agentes/agente.py --ticket trad-fr-NN-apicultura-latam --nome ag-trad"),
    (201, 200, "claude -p --output-format stream-json"),
    (202, 201, "node /home/agentes/.npm-global/bin/claude"),
    (300, 100, "/usr/bin/python3 /home/agentes/agentes/agente.py --ticket constr-02-poda-fruteiras --nome ag-constr"),
    (301, 300, "codex exec"),
    (400, 1, "grep agente.py --ticket trad-fr-NN-apicultura-latam"),        # a própria busca não é alvo
]


class TestAchar(unittest.TestCase):
    def test_acha_so_o_agente_daquele_ticket(self):
        self.assertEqual(P.pids_do_ticket("trad-fr-NN-apicultura-latam", PROCS), [200])
        self.assertEqual(P.pids_do_ticket("constr-02-poda-fruteiras", PROCS), [300])

    def test_ticket_sem_agente_nao_acha_nada(self):
        self.assertEqual(P.pids_do_ticket("constr-nao-existe", PROCS), [])
        self.assertEqual(P.pids_do_ticket("", PROCS), [])

    def test_prefixo_nao_casa_com_outro_ticket(self):
        procs = PROCS + [(500, 100, "python3 agente.py --ticket trad-fr-NN-apicultura-latam-outro")]
        self.assertEqual(P.pids_do_ticket("trad-fr-NN-apicultura-latam", procs), [200])

    def test_arvore_vem_das_folhas_para_a_raiz(self):
        self.assertEqual(P.arvore(200, PROCS), [202, 201, 200])


class TestParar(unittest.TestCase):
    def setUp(self):
        self.mortos = []

    def matar(self, pid, sig):
        self.mortos.append((pid, sig))

    def test_mata_a_arvore_do_agente_e_nao_o_despachante(self):
        alvos, teimosos = P.parar_ticket("trad-fr-NN-apicultura-latam", procs=PROCS, matar=self.matar,
                                         dormir=lambda s: None, reler=lambda: [])
        self.assertEqual(alvos, [202, 201, 200])
        self.assertEqual(teimosos, [])
        self.assertEqual([p for p, _ in self.mortos], [202, 201, 200])
        for pid in (100, 300, 301, 400):
            self.assertNotIn(pid, [p for p, _ in self.mortos], pid)

    def test_quem_resiste_ao_term_leva_kill(self):
        P.parar_ticket("trad-fr-NN-apicultura-latam", procs=PROCS, matar=self.matar,
                       dormir=lambda s: None, reler=lambda: [(201, 200, "claude")])
        # quem resistiu leva dois sinais (TERM e depois KILL); quem já morreu leva só um.
        # A contagem, e não a constante, porque no Windows KILL cai em TERM e os dois seriam iguais.
        self.assertEqual([p for p, _ in self.mortos].count(201), 2)
        self.assertEqual([p for p, _ in self.mortos].count(202), 1)
        self.assertEqual(self.mortos[-1], (201, P.KILL))

    def test_sem_processo_nao_mata_ninguem(self):
        alvos, teimosos = P.parar_ticket("constr-nao-existe", procs=PROCS, matar=self.matar,
                                         dormir=lambda s: None, reler=lambda: [])
        self.assertEqual((alvos, teimosos), ([], []))
        self.assertEqual(self.mortos, [])

    def test_erro_ao_matar_um_nao_impede_os_outros(self):
        def teimoso(pid, sig):
            if pid == 201: raise OSError("sumiu no meio")
            self.mortos.append((pid, sig))
        P.parar_ticket("trad-fr-NN-apicultura-latam", procs=PROCS, matar=teimoso,
                       dormir=lambda s: None, reler=lambda: [])
        self.assertEqual([p for p, _ in self.mortos], [202, 200])




class TestAcaoDoPainel(unittest.TestCase):
    """Pausar e retomar pela tela, com o matador trocado por um de mentira."""

    def setUp(self):
        import io, json, tempfile as tf
        from motor import config as cfg
        from painel import servidor
        self.io, self.json, self.servidor, self.cfg = io, json, servidor, cfg
        self._orig = cfg.FILA_DIR
        cfg.FILA_DIR = tf.mkdtemp(); os.environ["FILA_DIR"] = cfg.FILA_DIR
        self.chamou = []
        self._parar = servidor.parar.parar_ticket
        servidor.parar.parar_ticket = lambda tid: (self.chamou.append(tid), ([1, 2], []))[1]

    def tearDown(self):
        self.servidor.parar.parar_ticket = self._parar
        self.cfg.FILA_DIR = self._orig

    def grava(self, estado):
        t = {"id": "constr-x", "oferta": "CONSTRUCAO/x", "fluxo": "construir-idioma", "estado": estado, "passo": 3,
             "entrada": {"titulo": u"Oferta X"}}
        p = os.path.join(self.cfg.FILA_DIR, "constr-x.json")
        with self.io.open(p, "w", encoding="utf-8") as f: f.write(self.json.dumps(t, ensure_ascii=False))
        return t

    def lido(self):
        with self.io.open(os.path.join(self.cfg.FILA_DIR, "constr-x.json"), encoding="utf-8") as f:
            return self.json.load(f)

    def form(self, ac):
        return {"acao": [ac], "id": ["constr-x"]}

    def test_pausar_grava_o_estado_e_mata_o_agente(self):
        self.grava("em_andamento")
        f = self.form("pausar")
        self.assertIsNone(self.servidor.acao(f))
        self.assertEqual(self.lido()["estado"], "pausado")
        self.assertEqual(self.chamou, ["constr-x"])
        self.assertIn(u"2 processo", f["_aviso"][0])

    def test_pausar_uma_que_esta_na_fila_tambem_vale(self):
        self.grava("pendente")
        self.assertIsNone(self.servidor.acao(self.form("pausar")))
        self.assertEqual(self.lido()["estado"], "pausado")

    def test_nao_pausa_o_que_ja_terminou(self):
        self.grava("concluido")
        self.assertIn(u"não está na fila", self.servidor.acao(self.form("pausar")))
        self.assertEqual(self.lido()["estado"], "concluido")
        self.assertEqual(self.chamou, [])

    def test_retomar_volta_para_a_fila_no_mesmo_passo(self):
        self.grava("pausado")
        f = self.form("retomar")
        self.assertIsNone(self.servidor.acao(f))
        t = self.lido()
        self.assertEqual((t["estado"], t["passo"]), ("pendente", 3))
        self.assertIn(u"passo 4", f["_aviso"][0])

    def test_retomar_continua_valendo_para_quem_falhou(self):
        self.grava("falhou")
        self.assertIsNone(self.servidor.acao(self.form("retomar")))
        self.assertEqual(self.lido()["estado"], "pendente")

    def test_cancelar_tira_da_fila_e_para_o_agente(self):
        self.grava("em_andamento")
        f = self.form("fila_cancelar")
        self.assertIsNone(self.servidor.acao(f))
        t = self.lido()
        self.assertEqual(t["estado"], "cancelado")
        self.assertNotIn("ordem", t)
        self.assertEqual(self.chamou, ["constr-x"])
        self.assertIn(u"2 processo", f["_aviso"][0])

    def test_cancelado_sai_da_fila_e_o_passo_fica_guardado(self):
        from painel import dados as D
        self.grava("pendente")
        self.servidor.acao(self.form("fila_cancelar"))
        self.assertEqual([x["id"] for x in D.fila_pendente()], [])
        self.assertEqual(self.lido()["passo"], 3)

    def test_cancelar_a_concepcao_do_garimpo_tambem(self):
        from painel import dados as D
        t = self.grava("em_andamento"); t["lote"] = "2026-09-22"; t["id"] = "constr-x"
        p = os.path.join(self.cfg.FILA_DIR, "constr-x.json")
        with self.io.open(p, "w", encoding="utf-8") as f: f.write(self.json.dumps(t, ensure_ascii=False))
        self.assertIsNone(self.servidor.acao(self.form("fila_cancelar")))
        self.assertEqual(self.lido()["estado"], "cancelado")

    def test_nao_cancela_duas_vezes_nem_o_que_terminou(self):
        self.grava("cancelado")
        self.assertIn(u"já saiu da fila", self.servidor.acao(self.form("fila_cancelar")))
        self.grava("concluido")
        self.assertIn(u"já saiu da fila", self.servidor.acao(self.form("fila_cancelar")))
        self.assertEqual(self.chamou, [])

    def test_retomar_traz_o_cancelado_de_volta_no_mesmo_passo(self):
        from painel import dados as D
        self.grava("em_andamento")
        self.servidor.acao(self.form("fila_cancelar"))
        self.assertIsNone(self.servidor.acao(self.form("retomar")))
        t = self.lido()
        self.assertEqual((t["estado"], t["passo"]), ("pendente", 3))
        self.assertEqual([x["id"] for x in D.fila_pendente()], ["constr-x"])

    def test_a_fila_mostra_o_botao_de_cancelar(self):
        from painel import telas
        try:
            from unittest import mock
        except ImportError:
            import mock
        self.grava("pendente")
        with mock.patch.object(telas.D, "contadores", return_value={}):
            h = telas.fila()
        self.assertIn(u'value="fila_cancelar"', h)
        self.assertIn(u"Cancelar", h)


if __name__ == "__main__":
    unittest.main()
