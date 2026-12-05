# -*- coding: utf-8 -*-
"""Passo de script: quando o código de saída quer dizer "não havia o que fazer", o ticket não morre.

Por que existe: onze avaliações do garimpo morreram no passo baixar-imagens com "0 imagens em ...". A
página do concorrente era um SPA de 3451 bytes, sem nenhuma tag <img>, então não havia imagem para
baixar. Isso é um fato sobre a página dele, não um erro nosso, e matava a avaliação inteira antes da
triagem e da modelagem, que leem pagina.txt e não dependem de imagem nenhuma.

O conserto não é "engolir erro de script": é o passo declarar QUAIS códigos de saída significam nada a
fazer. `baixar_imagens.py` já devolvia 2 para esse caso e 1 para defeito de verdade; o fluxo só não
sabia ler a diferença.
"""
import io, os, sys, tempfile, unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agente


def script(codigo, texto=u"nada a fazer"):
    """Um passo cujo comando imprime `texto` e sai com `codigo`."""
    return [sys.executable, "-c", "import sys; print(%r); sys.exit(%d)" % (str(texto), codigo)]


class TestPassoScript(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.t = {"id": "teste-rc", "oferta": "x", "entrada": {}, "historico": []}
        self.c = agente.contexto(dict(self.t))
        self.c["oferta_dir"] = self.dir

    def roda(self, passo):
        return agente.passo_script(passo, {}, self.t, self.c)

    def test_sucesso_continua_sucesso(self):
        est, nota = self.roda({"nome": "p", "cmd": script(0, u"feito")})
        self.assertEqual(est, "ok")
        self.assertIn(u"feito", nota)

    def test_sem_rc_ok_qualquer_codigo_falha(self):
        """O comportamento de hoje não muda para quem não declarou nada."""
        for codigo in (1, 2, 3):
            est, _ = self.roda({"nome": "p", "cmd": script(codigo)})
            self.assertEqual(est, "falhou", codigo)

    def test_o_codigo_declarado_nao_mata_o_ticket(self):
        est, nota = self.roda({"nome": "p", "cmd": script(2, u"0 imagens em /x/imagens"), "rc_ok": [2]})
        self.assertEqual(est, "ok")
        self.assertIn(u"0 imagens", nota)

    def test_o_motivo_fica_escrito_na_linha_do_tempo(self):
        """Passar batido em silêncio seria pior que falhar: o operador precisa ver que foi pulado."""
        _, nota = self.roda({"nome": "p", "cmd": script(2, u"0 imagens em /x/imagens"), "rc_ok": [2]})
        self.assertIn(u"nada a fazer", nota.lower())

    def test_codigo_nao_declarado_continua_falhando(self):
        """rc_ok=[2] não é licença para engolir defeito: 1 é traceback e continua matando o passo."""
        est, _ = self.roda({"nome": "p", "cmd": script(1, u"Traceback..."), "rc_ok": [2]})
        self.assertEqual(est, "falhou")


class TestFluxoDoGarimpo(unittest.TestCase):
    def test_baixar_imagens_do_garimpo_declara_o_codigo(self):
        import json
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with io.open(os.path.join(raiz, "fluxos", "avaliar-concepcao.json"), encoding="utf-8") as f:
            d = json.load(f)
        p = next(x for x in d["passos"] if x["nome"] == "baixar-imagens")
        self.assertEqual(p.get("rc_ok"), [2])

    def test_a_construcao_continua_exigindo_as_imagens(self):
        """Na construção o estilo do entregável sai das imagens dele: lá a falta é falha de verdade."""
        import json
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for fluxo in ("construir-oferta", "construir-idioma"):
            with io.open(os.path.join(raiz, "fluxos", fluxo + ".json"), encoding="utf-8") as f:
                d = json.load(f)
            for p in d["passos"]:
                if "imagens-concorrente" in (p.get("nome") or ""):
                    self.assertIsNone(p.get("rc_ok"), (fluxo, p["nome"]))


if __name__ == "__main__":
    unittest.main()
