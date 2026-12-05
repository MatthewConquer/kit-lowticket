# -*- coding: utf-8 -*-
u"""O proxy e a miniatura sabem de que clipe sao: o `_indice.json` guarda a assinatura do clipe.

O defeito: `clip_NN.mp4` e `quadros/NN.jpg` sao nomeados por POSICAO do bloco. Quando o operador
troca o take de um bloco, ou desliza a janela dentro do take, o conteudo daquela posicao muda e o
arquivo segue com o nome antigo e o conteudo antigo. Quem carrega o editor via `clip_03.mp4` no
disco e nao tinha como saber que ele mostra o take que o bloco 3 JA NAO USA.

O `_indice.json` ja guardava uma assinatura por proxy, mas ela e tamanho mais data do take mais os
parametros do ffmpeg: responde "o arquivo de origem mudou?" e nao responde "este proxy corresponde
a este bloco?". Quem responde a segunda e a `edicao.assinatura` (sha1 de arquivo, fonte_de, dur e
hdr), que cada clipe do documento de edicao ja carrega. Agora o indice guarda as duas, e estes
testes fixam as duas perguntas e que elas nao se confundem.

Esta suite nunca toca /home/agentes/ofertas: toda oferta daqui nasce num tempfile.mkdtemp() e os
videos sao gerados na hora pelo ffmpeg (-f lavfi -i testsrc), no mesmo padrao do test_proxies.
"""
from __future__ import unicode_literals
import io
import json
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import criativos as C
from construcao import edicao as E
from construcao import proxies as P
from tests.test_proxies import Base as BaseProxies, _arquivos, _video

TICKET = {"id": "constr-x", "oferta": "CONSTRUCAO/x", "entrada": {}}


class Base(BaseProxies):
    TAKES = {"t1.mp4": (120, 200), "t2.mp4": (100, 200), "t3.mp4": (110, 200)}
    BLOCOS = [{"path": "t1.mp4", "start": 0.5, "duration": 1.0, "hdr": False},
              {"path": "t2.mp4", "start": 0.2, "duration": 1.0, "hdr": False},
              {"path": "t3.mp4", "start": 0.8, "duration": 1.0, "hdr": False}]

    def trio(self, blocos=None):
        u"""Tres blocos, tres takes diferentes: trocar um nao pode ser confundido com os outros."""
        return self.criativo(blocos=[dict(b) for b in (blocos or self.BLOCOS)], takes=self.TAKES)

    def clipes(self, cd):
        u"""Os clipes do documento de edicao, como o editor os carrega: {id: clipe}."""
        return {c["id"]: c for c in E.trilha(E.derivar(cd), "v1")["clipes"]}

    def indice(self, cd):
        with io.open(os.path.join(cd, P.PASTA, P.INDICE), encoding="utf-8") as f:
            return json.load(f)

    def gravada(self, cd, arquivo):
        u"""A assinatura do clipe que o indice guardou para `arquivo`, ou None."""
        return (self.indice(cd).get("itens", {}).get(arquivo) or {}).get("assinatura_clipe")

    def trocar_take(self, od, idx, novo):
        tid, erro = C.trocar_take(od, TICKET, "01-criativo", idx, novo)
        self.assertIsNone(erro)
        return tid

    def tirar_o_campo_novo(self, cd):
        u"""Deixa o indice como ele era antes deste conserto: sem o campo novo em nenhum item."""
        p = os.path.join(cd, P.PASTA, P.INDICE)
        ind = self.indice(cd)
        for item in ind["itens"].values():
            item.pop("assinatura_clipe", None)
        ind["versao"] = 1
        with io.open(p, "w", encoding="utf-8") as f:
            f.write(json.dumps(ind, ensure_ascii=False, indent=1))


class OIndiceGuardaAAssinaturaDoClipe(Base):
    def test_o_indice_guarda_a_assinatura_do_clipe_igual_a_do_edicao(self):
        od, cd = self.trio()
        self.assertEqual([], P.gerar(cd, od)["falhas"])
        clipes = self.clipes(cd)
        self.assertEqual(3, len(clipes))
        for i in (1, 2, 3):
            self.assertEqual(clipes["c%02d" % i]["assinatura"], self.gravada(cd, "clip_%02d.mp4" % i),
                             "o indice do bloco %d nao guarda a assinatura que o documento calcula" % i)

    def test_o_arredondamento_e_o_do_documento_e_nao_o_do_ffmpeg(self):
        u"""O documento arredonda fonte_de e dur em 2 casas ANTES de assinar; a assinatura do proxy
        usa 3 casas. Assinar o valor cru daria 1.123 no lugar de 1.120 e as duas nunca casariam."""
        od, cd = self.trio(blocos=[
            {"path": "t1.mp4", "start": 1.123456, "duration": 1.0049, "hdr": False},
            {"path": "t2.mp4", "start": 0.2, "duration": 1.0, "hdr": False},
            {"path": "t3.mp4", "start": 0.8, "duration": 1.0, "hdr": False}])
        P.gerar(cd, od)
        self.assertEqual(self.clipes(cd)["c01"]["assinatura"], self.gravada(cd, "clip_01.mp4"))

    def test_o_hdr_do_inventario_conta_como_no_documento(self):
        u"""O documento marca hdr quando o trecho OU o inventario do take diz hdr (edicao._trilha_video).
        Um criativo de antes do hdr entrar na timeline tem o trecho sem a marca e o take com ela."""
        od, cd = self.trio()
        inv = os.path.join(C.inventario_dir(od), "takes.json")
        os.makedirs(os.path.dirname(inv))
        with io.open(inv, "w", encoding="utf-8") as f:
            f.write(json.dumps({"takes": [
                {"path": "t2.mp4", "duracao": 3.0, "largura": 100, "altura": 200, "hdr": True,
                 "quadros": []}]}))
        P.gerar(cd, od)
        clipes = self.clipes(cd)
        self.assertTrue(clipes["c02"]["origem"]["hdr"], "o preparo do teste nao deu hdr ao clipe")
        for i in (1, 2, 3):
            self.assertEqual(clipes["c%02d" % i]["assinatura"], self.gravada(cd, "clip_%02d.mp4" % i))

    def test_a_assinatura_de_tamanho_e_data_continua_no_indice_ao_lado_da_nova(self):
        u"""Sao duas perguntas: `assinatura` (tamanho e data do take, mais ffmpeg) diz se o arquivo de
        origem mudou; `assinatura_clipe` diz de que bloco o proxy e. Uma nao substitui a outra."""
        od, cd = self.trio()
        P.gerar(cd, od)
        item = self.indice(cd)["itens"]["clip_01.mp4"]
        self.assertRegex(item["assinatura"], r"^[0-9a-f]{40}$")
        self.assertRegex(item["assinatura_clipe"], r"^[0-9a-f]{40}$")
        self.assertNotEqual(item["assinatura"], item["assinatura_clipe"])

    def test_so_proxy_de_bloco_leva_a_assinatura_do_clipe(self):
        u"""Narracao, onda e proxy de take nao sao de um bloco: nao ha clipe para comparar."""
        od, cd = self.trio()
        P.gerar(cd, od)
        for arq in ("narracao.m4a", "onda.json", "take-t1.mp4"):
            self.assertNotIn("assinatura_clipe", self.indice(cd)["itens"][arq], arq)


class DepoisDeMexerNoBloco(Base):
    def test_trocar_o_take_de_um_bloco_deixa_o_proxy_dele_com_assinatura_diferente_da_do_clipe(self):
        od, cd = self.trio()
        P.gerar(cd, od)
        antes = self.clipes(cd)["c01"]["assinatura"]
        self.trocar_take(od, 0, "t3.mp4")
        agora = self.clipes(cd)["c01"]["assinatura"]
        self.assertNotEqual(antes, agora, "o clipe nao mudou de assinatura com o take trocado")
        self.assertNotEqual(agora, self.gravada(cd, "clip_01.mp4"))
        self.assertEqual(antes, self.gravada(cd, "clip_01.mp4"), "o indice nao devia ter mudado sem gerar")
        self.assertEqual(P.VELHO, P.estado_do_clipe(cd, self.clipes(cd)["c01"])["proxy"])

    def test_deslizar_a_janela_de_um_bloco_deixa_o_proxy_dele_com_assinatura_diferente(self):
        od, cd = self.trio()
        P.gerar(cd, od)
        antes = self.clipes(cd)["c02"]["assinatura"]
        self.mexer_timeline(cd, 1, "start", 1.4)
        agora = self.clipes(cd)["c02"]["assinatura"]
        self.assertNotEqual(antes, agora)
        self.assertNotEqual(agora, self.gravada(cd, "clip_02.mp4"))
        self.assertEqual(P.VELHO, P.estado_do_clipe(cd, self.clipes(cd)["c02"])["proxy"])

    def test_os_blocos_que_nao_mudaram_continuam_com_assinatura_igual(self):
        od, cd = self.trio()
        P.gerar(cd, od)
        self.trocar_take(od, 0, "t3.mp4")
        self.mexer_timeline(cd, 2, "start", 1.1)
        clipes = self.clipes(cd)
        self.assertEqual(clipes["c02"]["assinatura"], self.gravada(cd, "clip_02.mp4"))
        self.assertEqual({"proxy": P.VALE, "quadro": P.VALE}, P.estado_do_clipe(cd, clipes["c02"]))
        self.assertEqual(P.VELHO, P.estado_do_clipe(cd, clipes["c01"])["proxy"])
        self.assertEqual(P.VELHO, P.estado_do_clipe(cd, clipes["c03"])["proxy"])

    def test_a_miniatura_acompanha_a_mesma_regra_do_proxy(self):
        u"""quadros/NN.jpg e o primeiro quadro de clip_NN.mp4: mente junto, entao tem a mesma
        assinatura de clipe no indice e a mesma resposta do leitor."""
        od, cd = self.trio()
        P.gerar(cd, od)
        clipes = self.clipes(cd)
        for i in (1, 2, 3):
            self.assertEqual(clipes["c%02d" % i]["assinatura"], self.gravada(cd, "quadros/%02d.jpg" % i),
                             "a miniatura %d nao guarda a assinatura do clipe" % i)
        self.trocar_take(od, 0, "t3.mp4")
        estados = P.estado_do_clipe(cd, self.clipes(cd)["c01"])
        self.assertEqual({"proxy": P.VELHO, "quadro": P.VELHO}, estados)
        self.assertEqual({"proxy": P.VALE, "quadro": P.VALE}, P.estado_do_clipe(cd, self.clipes(cd)["c02"]))

    def test_a_miniatura_continua_com_nome_de_posicao(self):
        u"""O editor (editor.js, editor.py) pede `_proxy/quadros/NN.jpg` por posicao. Nomear por
        assinatura quebraria a pagina e deixaria um jpg orfao por troca; registrar no indice nao."""
        od, cd = self.trio()
        P.gerar(cd, od)
        self.trocar_take(od, 0, "t3.mp4")
        P.gerar(cd, od)
        self.assertEqual(["01.jpg", "02.jpg", "03.jpg"], _arquivos(os.path.join(cd, P.PASTA, "quadros")))

    def test_regerar_depois_de_uma_troca_atualiza_a_assinatura_no_indice(self):
        od, cd = self.trio()
        P.gerar(cd, od)
        antes = {a: self.gravada(cd, a) for a in ("clip_01.mp4", "clip_02.mp4", "quadros/01.jpg", "quadros/02.jpg")}
        self.trocar_take(od, 0, "t3.mp4")
        r = P.gerar(cd, od)
        self.assertEqual([], r["falhas"])
        self.assertEqual(["clip_01.mp4", "quadros/01.jpg"], sorted(r["gerados"]),
                         "regerar tem de refazer o bloco trocado e a miniatura dele, e so")
        clipes = self.clipes(cd)
        self.assertEqual(clipes["c01"]["assinatura"], self.gravada(cd, "clip_01.mp4"))
        self.assertEqual(clipes["c01"]["assinatura"], self.gravada(cd, "quadros/01.jpg"))
        self.assertNotEqual(antes["clip_01.mp4"], self.gravada(cd, "clip_01.mp4"))
        self.assertEqual(antes["clip_02.mp4"], self.gravada(cd, "clip_02.mp4"))
        self.assertEqual(antes["quadros/02.jpg"], self.gravada(cd, "quadros/02.jpg"))
        self.assertEqual({"proxy": P.VALE, "quadro": P.VALE}, P.estado_do_clipe(cd, clipes["c01"]))

    def test_regerar_depois_de_deslizar_a_janela_atualiza_a_assinatura_no_indice(self):
        od, cd = self.trio()
        P.gerar(cd, od)
        self.mexer_timeline(cd, 1, "start", 1.4)
        r = P.gerar(cd, od)
        self.assertEqual(["clip_02.mp4", "quadros/02.jpg"], sorted(r["gerados"]))
        self.assertEqual(self.clipes(cd)["c02"]["assinatura"], self.gravada(cd, "clip_02.mp4"))
        self.assertEqual({"proxy": P.VALE, "quadro": P.VALE}, P.estado_do_clipe(cd, self.clipes(cd)["c02"]))


class DuasPerguntasDuasAssinaturas(Base):
    def test_take_regravado_continua_sendo_pego_pela_assinatura_de_tamanho_e_data(self):
        u"""Regravar o take no mesmo nome NAO muda o clipe (mesmo arquivo, mesma janela, mesmo hdr):
        a assinatura do clipe nao ve isso, e e para isso que a de tamanho e data fica."""
        od, cd = self.trio()
        P.gerar(cd, od)
        clipe_antes = self.clipes(cd)["c02"]
        _video(os.path.join(C.takes_dir(od), "t2.mp4"), 100, 200, dur=2)
        self.assertEqual(clipe_antes["assinatura"], self.clipes(cd)["c02"]["assinatura"])
        pl = P.plano(cd, od)
        self.assertEqual(["clip_02.mp4", "quadros/02.jpg", "take-t2.mp4"],
                         sorted(t["arquivo"] for t in pl["gerar"]))
        r = P.gerar(cd, od)
        self.assertEqual(["clip_02.mp4", "quadros/02.jpg", "take-t2.mp4"], sorted(r["gerados"]))
        self.assertEqual(clipe_antes["assinatura"], self.gravada(cd, "clip_02.mp4"))

    def test_a_assinatura_de_tamanho_e_data_continua_decidindo_o_que_gerar(self):
        u"""Sem nada mexido, a segunda geracao nao refaz nada, com o campo novo no indice."""
        od, cd = self.trio()
        um = P.gerar(cd, od)
        dois = P.gerar(cd, od)
        self.assertEqual([], dois["gerados"])
        self.assertEqual(sorted(um["gerados"]), sorted(dois["mantidos"]))


class IndiceVelho(Base):
    def test_indice_sem_o_campo_novo_e_desconhecido_e_nao_quebra(self):
        od, cd = self.trio()
        P.gerar(cd, od)
        self.tirar_o_campo_novo(cd)
        clipes = self.clipes(cd)
        for i in (1, 2, 3):
            self.assertEqual({"proxy": P.DESCONHECIDO, "quadro": P.DESCONHECIDO},
                             P.estado_do_clipe(cd, clipes["c%02d" % i]))

    def test_indice_velho_nao_faz_o_plano_pedir_para_refazer_o_que_ja_vale(self):
        u"""47 proxies do criativo 90-fase0-trocar-take vieram do indice antigo: refaze-los so porque
        falta um campo custaria minutos de ffmpeg por nada."""
        od, cd = self.trio()
        P.gerar(cd, od)
        self.tirar_o_campo_novo(cd)
        pl = P.plano(cd, od)
        self.assertEqual([], pl["gerar"])
        self.assertIn("clip_01.mp4", [t["arquivo"] for t in pl["manter"]])

    def test_gerar_sobre_indice_velho_nao_refaz_e_passa_a_conhecer_o_bloco(self):
        u"""A assinatura de tamanho e data bate com a timeline de agora, entao o proxy foi feito
        daquele take, daquela janela e daquela cadeia: e do bloco. O campo novo e preenchido sem
        gastar um ffmpeg."""
        od, cd = self.trio()
        P.gerar(cd, od)
        feitos = {a: os.path.getmtime(os.path.join(cd, P.PASTA, a)) for a in ("clip_01.mp4", "quadros/01.jpg")}
        self.tirar_o_campo_novo(cd)
        r = P.gerar(cd, od)
        self.assertEqual([], r["gerados"])
        self.assertEqual([], r["falhas"])
        for a, quando in feitos.items():
            self.assertEqual(quando, os.path.getmtime(os.path.join(cd, P.PASTA, a)), a + " foi refeito")
        clipes = self.clipes(cd)
        for i in (1, 2, 3):
            self.assertEqual({"proxy": P.VALE, "quadro": P.VALE}, P.estado_do_clipe(cd, clipes["c%02d" % i]))

    def test_gerar_sobre_indice_velho_nao_carimba_bloco_que_mudou(self):
        u"""Troca feita ANTES de gerar sobre o indice velho: o bloco e refeito, nao carimbado."""
        od, cd = self.trio()
        P.gerar(cd, od)
        self.tirar_o_campo_novo(cd)
        self.trocar_take(od, 0, "t3.mp4")
        r = P.gerar(cd, od)
        self.assertEqual(["clip_01.mp4", "quadros/01.jpg"], sorted(r["gerados"]))
        self.assertEqual(self.clipes(cd)["c01"]["assinatura"], self.gravada(cd, "clip_01.mp4"))

    def test_indice_ilegivel_ou_ausente_nao_quebra_o_leitor(self):
        od, cd = self.trio()
        P.gerar(cd, od)
        clipe = self.clipes(cd)["c01"]
        with io.open(os.path.join(cd, P.PASTA, P.INDICE), "w", encoding="utf-8") as f:
            f.write("{isto nao e json")
        self.assertEqual({"proxy": P.DESCONHECIDO, "quadro": P.DESCONHECIDO}, P.estado_do_clipe(cd, clipe))
        os.remove(os.path.join(cd, P.PASTA, P.INDICE))
        self.assertEqual({"proxy": P.DESCONHECIDO, "quadro": P.DESCONHECIDO}, P.estado_do_clipe(cd, clipe))

    def test_sem_o_arquivo_no_disco_e_falta_e_nao_desconhecido(self):
        od, cd = self.trio()
        P.gerar(cd, od)
        os.remove(os.path.join(cd, P.PASTA, "clip_02.mp4"))
        self.assertEqual({"proxy": P.FALTA, "quadro": P.VALE}, P.estado_do_clipe(cd, self.clipes(cd)["c02"]))
        P.limpar(cd)
        self.assertEqual({"proxy": P.FALTA, "quadro": P.FALTA}, P.estado_do_clipe(cd, self.clipes(cd)["c02"]))

    def test_clipe_sem_assinatura_e_desconhecido(self):
        u"""Documento que nao carrega a assinatura (versao antiga do formato): nao ha o que comparar."""
        od, cd = self.trio()
        P.gerar(cd, od)
        clipe = dict(self.clipes(cd)["c01"])
        clipe.pop("assinatura")
        self.assertEqual(P.DESCONHECIDO, P.estado_do_clipe(cd, clipe)["proxy"])


if __name__ == "__main__":
    unittest.main()
