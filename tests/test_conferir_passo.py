# -*- coding: utf-8 -*-
"""Passo claude com "conferir": [cmd]: o motor roda o comando depois do agente e, reprovado, repete o passo uma
vez; reprovado de novo, avisa no Telegram e segue.

Por que existe: o passo bumps entregava um docs/05-bumps.md com qualquer contagem (8 ideias no lugar de 3
bumps, 7 inventados com o checkout dele salvo ao lado) e o motor só conferia se o arquivo existia. Um passo
script separado não resolveria: quando ele falha, o "retomar" reroda só ele, e quem precisa refazer é o
agente. E a conferência não derruba a construção (decisão do operador, 28/09/2026): o que ela aponta depois
da nova tentativa vai para a nota do passo e para o Telegram, e o fluxo segue. Aqui o claude é de mentira e o
comando de conferência é de verdade (um python que reprova até a tentativa N), então o teste passa pelo
executar inteiro: histórico, tentativas e estado final.
"""
import io, json, os, sys, tempfile, time, unittest
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
import agente
from motor import config as _cfg

# reprova (sai 1) enquanto o contador na pasta da oferta for menor que o limite; grava o que viu
CONFERE = (u"import io, os, sys\n"
           u"d, limite = sys.argv[1], int(sys.argv[2])\n"
           u"p = os.path.join(d, 'conta.txt')\n"
           u"n = int(io.open(p).read()) + 1 if os.path.exists(p) else 1\n"
           u"io.open(p, 'w').write(str(n))\n"
           u"print('conferencia %d: ' % n + ('ok' if n >= limite else 'REPROVADO, o documento tem 7 e o checkout 3'))\n"
           u"sys.exit(0 if n >= limite else 1)\n")


class TestConferirPasso(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        self.addCleanup(self.voltar)
        self.script = os.path.join(_cfg.LOGS_DIR, "confere.py")
        with io.open(self.script, "w", encoding="utf-8") as f: f.write(CONFERE)
        self.t = {"id": "constr-x", "oferta": "CONSTRUCAO/x", "fluxo": "teste", "prioridade": 2, "estado": "pendente",
                  "passo": 0, "historico": [], "entrada": {"titulo": u"Oferta X"}}
        agente.salvar(self.t)
        self.dir = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "x")
        self.chamadas, self.avisos, self.agente_ok = [], [], True
        for alvo, kw in ((agente, dict(carregar_fluxo=lambda nome: self.fl)), (agente.telegram, dict(avisar=self.avisos.append)),
                         (agente.drive, dict(sincronizar=lambda *a, **k: None)), (agente.time, dict(sleep=lambda *a: None)),
                         (agente.claude_cli, dict(rodar=self.claude))):
            p = mock.patch.multiple(alvo, **kw); p.start(); self.addCleanup(p.stop)

    def voltar(self):
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = self._orig

    def claude(self, prompt, pasta, **k):
        self.chamadas.append(pasta)
        self.prompts = getattr(self, "prompts", []) + [prompt]
        self.no_disco = getattr(self, "no_disco", []) + [agente.carregar(self.t["id"])]   # o ticket como estava gravado
        os.makedirs(os.path.join(pasta, "docs"), exist_ok=True)
        with io.open(os.path.join(pasta, "docs", "05-bumps.md"), "w", encoding="utf-8") as f: f.write(u"### ORDER BUMP 1: \"A\"\n")
        return {"ok": self.agente_ok, "limite": False, "texto": u"pronto" if self.agente_ok else u"caiu"}

    def fluxo(self, limite, tentativas=2, conferir=None):
        self.fl = {"nome": "teste", "avisar_passos": False, "preambulo": "",
                   "passos": [{"nome": "bumps", "tipo": "claude", "prompt": "modele", "tentativas": tentativas,
                               "saida_esperada": ["docs/05-bumps.md"],
                               "conferir": conferir or ["python3", self.script, "{oferta_dir}", str(limite)]}]}

    def rodar(self):
        agente.executar(agente.carregar(self.t["id"]))
        return agente.carregar(self.t["id"])

    def test_conferencia_reprovada_repete_o_mesmo_passo_claude(self):
        self.fluxo(limite=2)
        t = self.rodar()
        self.assertEqual(t["estado"], "concluido")
        self.assertEqual(len(self.chamadas), 2)                   # o agente rodou de novo, não só a conferência
        self.assertEqual([h["ok"] for h in t["historico"]], [False, True])
        self.assertIn(u"conferência reprovou", t["historico"][0]["nota"])
        self.assertIn(u"o documento tem 7 e o checkout 3", t["historico"][0]["nota"])

    def test_o_motivo_da_reprovacao_vai_no_prompt_da_tentativa_seguinte(self):
        """Como a recusa das amostras (b50e1b3): a sessão nova do claude não sabe por que a anterior foi recusada,
        a não ser pelo ticket. O motivo fica em t["recusa"] e sai quando o passo dá certo."""
        self.fluxo(limite=2)
        t = self.rodar()
        self.assertNotIn(u"O MOTOR RECUSOU", self.prompts[0])
        self.assertIn(u"O MOTOR RECUSOU A TENTATIVA ANTERIOR DESTE PASSO: conferência reprovou:", self.prompts[1])
        self.assertIn(u"o documento tem 7 e o checkout 3", self.prompts[1])
        self.assertNotIn("recusa", t)

    def test_reprovada_de_novo_na_nova_tentativa_avisa_e_segue(self):
        """Com tentativas sobrando (o padrão deixaria 3 rodadas), o agente roda só 2 vezes: a segunda reprovação
        não derruba o ticket, o passo fica ok com as divergências na nota e o operador fica sabendo pelo Telegram."""
        self.fluxo(limite=99)
        t = self.rodar()
        self.assertEqual(t["estado"], "concluido")
        self.assertEqual(len(self.chamadas), 2)
        self.assertEqual([h["ok"] for h in t["historico"]], [False, True])
        self.assertIn(u"seguiu com a conferência reprovada", t["historico"][-1]["nota"])
        self.assertIn(u"REPROVADO, o documento tem 7 e o checkout 3", t["historico"][-1]["nota"])
        aviso = [a for a in self.avisos if u"conferência reprovou" in a]
        self.assertEqual(len(aviso), 1, self.avisos)
        self.assertIn(u"constr-x, passo bumps: a conferência reprovou também na nova tentativa; o fluxo segue", aviso[0])
        self.assertIn(u"o documento tem 7 e o checkout 3", aviso[0])
        self.assertNotIn("recusa", t)
        self.assertNotIn("conferencia", t)

    def test_o_passo_seguinte_roda_depois_da_segunda_reprovacao(self):
        self.fluxo(limite=99)
        self.fl["passos"].append({"nome": "copy-pagina", "tipo": "claude", "prompt": "escreva a copy",
                                  "saida_esperada": ["docs/05-bumps.md"]})
        t = self.rodar()
        self.assertEqual((t["estado"], t["passo"]), ("concluido", 2))
        self.assertEqual([h["nome"] for h in t["historico"]], ["bumps", "bumps", "copy-pagina"])
        self.assertIn(u"escreva a copy", self.prompts[-1])
        self.assertNotIn(u"O MOTOR RECUSOU", self.prompts[-1])      # a recusa dos bumps não vaza para o passo seguinte

    def test_sem_tentativa_sobrando_a_primeira_reprovacao_ja_segue(self):
        self.fluxo(limite=99, tentativas=0)
        t = self.rodar()
        self.assertEqual(t["estado"], "concluido")
        self.assertEqual(len(self.chamadas), 1)
        self.assertTrue(any(u"a conferência reprovou e não sobrou tentativa para repetir" in a for a in self.avisos), self.avisos)

    def test_a_marca_da_primeira_reprovacao_e_gravada_antes_da_nova_tentativa(self):
        """Queda do motor no meio da nova tentativa: o ticket gravado já diz que a conferência reprovou uma vez (e por
        quê), então o retomar não dá ao passo uma terceira rodada."""
        self.fluxo(limite=99)
        self.rodar()
        gravado = self.no_disco[1]
        self.assertEqual(gravado["conferencia"]["passo"], 0)
        self.assertIn(u"conferência reprovou", gravado["recusa"]["motivo"])

    def test_retomado_depois_de_uma_reprovacao_nao_repete_de_novo(self):
        self.fluxo(limite=99)
        t = agente.carregar(self.t["id"])
        t.update(estado="em_andamento", conferencia={"passo": 0, "desde": "2026-09-28 10:00:00"},
                 recusa={"passo": 0, "motivo": u"conferência reprovou: REPROVADO"})
        agente.salvar(t)
        t = self.rodar()
        self.assertEqual(t["estado"], "concluido")
        self.assertEqual(len(self.chamadas), 1)
        self.assertIn(u"O MOTOR RECUSOU A TENTATIVA ANTERIOR DESTE PASSO", self.prompts[0])

    def test_falha_do_agente_continua_derrubando_o_ticket(self):
        """O avisa-e-segue é só da conferência: o agente que não termina esgota as tentativas como sempre."""
        self.fluxo(limite=1, tentativas=1)
        self.agente_ok = False
        t = self.rodar()
        self.assertEqual(t["estado"], "falhou")
        self.assertEqual(len(self.chamadas), 2)

    def test_o_comando_recebe_as_variaveis_e_o_log_do_ticket_guarda_a_saida(self):
        self.fluxo(limite=1)
        self.assertEqual(self.rodar()["estado"], "concluido")
        with io.open(os.path.join(self.dir, "conta.txt")) as f: self.assertEqual(f.read(), "1")   # {oferta_dir} preenchido
        with io.open(agente.log_ticket(self.t), encoding="utf-8") as f: log = f.read()
        self.assertIn(u"===== conferir", log)
        self.assertIn(u"conferencia 1: ok", log)

    def test_conferir_booleano_dos_passos_codex_nao_roda_nada_num_passo_claude(self):
        self.fluxo(limite=99)
        self.fl["passos"][0]["conferir"] = True
        self.assertEqual(self.rodar()["estado"], "concluido")
        self.assertFalse(os.path.exists(os.path.join(self.dir, "conta.txt")))

    def test_sem_saida_esperada_a_conferencia_nem_roda(self):
        self.fluxo(limite=1, tentativas=0)
        self.fl["passos"][0]["saida_esperada"] = ["docs/nao-existe.md"]
        t = self.rodar()
        self.assertEqual(t["estado"], "falhou")
        self.assertIn(u"saída esperada não apareceu", t["historico"][-1]["nota"])
        self.assertFalse(os.path.exists(os.path.join(self.dir, "conta.txt")))


if __name__ == "__main__":
    unittest.main()
