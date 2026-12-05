# -*- coding: utf-8 -*-
u"""O documento de edicao: deriva dos arquivos que ja existem, compila de volta sem perda.

O eixo do tempo e o audio da narracao, e ele e indivisivel: o `timeline_calc` tira a duracao de
cada trecho de onde a ultima palavra dele termina (`cortes[i] = palavras[ate_palavra-1]["end"]`) e
o `legendas.ass` sai da mesma fonte. Por isso a fronteira de um bloco e uma PALAVRA, nao um
segundo, e esticar a borda arrastando tem de ser recusado: a imagem passaria a mentir sobre o que a
voz esta dizendo.

A licao de 08/11/2026 esta no proprio `criativo_passo.py`: ate aquela data o bloco do hook fazia
`insert(0, pop(k))` e movia o trecho COM A DURACAO JUNTO, entao os trechos 1 ate k passavam a
cobrir outras palavras e o corte caia no lugar certo com a imagem errada. Reordenar e trocar
conteudo entre posicoes, preservando as duracoes. O teste `test_reordenar_*` e esse achado.

Nenhum teste desta suite toca /home/agentes/ofertas: todo criativo daqui nasce num
tempfile.mkdtemp(), no mesmo padrao do tests/test_arquivar.py.
"""
from __future__ import unicode_literals
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import criativos as C
from construcao import edicao as E

PALAVRAS = u"uno dos tres cuatro cinco seis siete ocho nueve diez once doce".split()
# Palavras de 0,5 s encostadas uma na outra: os cortes caem em 2,0 / 4,0 / 6,0 e a narracao tem 6 s.
PASSO = 0.5
NARRACAO = len(PALAVRAS) * PASSO


def _escrever(caminho, texto):
    d = os.path.dirname(caminho)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with io.open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)


def _gravar(caminho, dados):
    _escrever(caminho, json.dumps(dados, ensure_ascii=False, indent=1))


def _contar(pasta):
    u"""Quantos arquivos e quantos bytes ha debaixo de `pasta`, para comparar antes e depois."""
    n = b = 0
    for raiz, _, arqs in os.walk(pasta):
        for a in arqs:
            n += 1
            b += os.path.getsize(os.path.join(raiz, a))
    return n, b


def _transcricao():
    ws = [{"start": round(i * PASSO, 2), "end": round((i + 1) * PASSO, 2), "word": w, "probability": 0.9}
          for i, w in enumerate(PALAVRAS)]
    # Dois segments de proposito: a contagem de palavras corre por TODOS eles, na ordem.
    return {"language": "es", "duration": NARRACAO,
            "segments": [{"start": 0.0, "end": 3.0, "text": u" ".join(PALAVRAS[:6]), "words": ws[:6]},
                         {"start": 3.0, "end": 6.0, "text": u" ".join(PALAVRAS[6:]), "words": ws[6:]}]}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cd = os.path.join(self.tmp, "Criativos", "01-um-criativo")
        self.inv = os.path.join(self.tmp, "Criativos", "takes", "_inventario")
        os.makedirs(self.cd)
        _gravar(os.path.join(self.cd, "transcricao.json"), _transcricao())
        _escrever(os.path.join(self.cd, "copy.txt"), u" ".join(PALAVRAS) + u"\n")
        _escrever(os.path.join(self.cd, "chaves.txt"), u"termostato\n")
        _gravar(os.path.join(self.cd, "meta.json"), {
            "nome": "01-um-criativo", "ticket": "criat-x-01", "velocidade": 1.1, "idioma": "es",
            "legenda": "redonda", "legenda_opts": {"tamanho": "100", "cores": "#ffe500,#00f0e8"},
            "formato": {"tipo": "inteiro"}, "revisoes": []})
        _gravar(os.path.join(self.cd, "timeline.json"), self.timeline())
        _gravar(os.path.join(self.inv, "takes.json"), {"takes": [
            {"path": "t1.mov", "duracao": 20.0, "largura": 1080, "altura": 1920, "hdr": False, "quadros": []},
            {"path": "t2.mov", "duracao": 20.0, "largura": 576, "altura": 1024, "hdr": True, "quadros": []},
            {"path": "t3.mov", "duracao": 20.0, "largura": 1080, "altura": 1920, "hdr": False, "quadros": []}]})
        # t3 NAO entra no leitura.json: take que o passo ler-takes ainda nao leu nao pode quebrar nada.
        _gravar(os.path.join(self.inv, "leitura.json"), {"takes": [
            {"arquivo": "t1.mov", "mostra": u"um termostato", "texto": u"FICHA D-002 HERRAMIENTA: Manifold",
             "pecas": [], "problema": ""},
            {"arquivo": "t2.mov", "mostra": u"uma geladeira", "texto": u"essa camada de gelo",
             "pecas": [], "problema": u"Legenda queimada em portugues, em oferta em espanhol."}]})
        for n in ("narracao_limpa.wav", "narracao_limpa-1x.wav"):
            _escrever(os.path.join(self.cd, n), u"x")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def timeline(self):
        return {"transition_times": [2.0, 4.0], "fade_start": round(NARRACAO - 0.4, 2),
                "fade_duration": 0.4, "allow_repeats": False, "segments": [
                    {"path": "t1.mov", "start": 1.0, "duration": 2.0, "hdr": False},
                    {"path": "t2.mov", "start": 3.0, "duration": 2.0, "hdr": True},
                    {"path": "t3.mov", "start": 0.5, "duration": 2.3, "hdr": False}]}

    def doc(self):
        return E.derivar(self.cd)

    def clipes(self, doc):
        return E.trilha(doc, "v1")["clipes"]


class TestDerivar(Base):
    def test_nao_escreve_nada(self):
        u"""`derivar` e funcao pura: a interface abre o criativo para olhar, nao para migrar."""
        antes = _contar(self.tmp)
        self.doc()
        self.assertEqual(_contar(self.tmp), antes)

    def test_criativo_sem_edicao_json_abre(self):
        u"""E o caso de TODO criativo que existe hoje: nenhum tem edicao.json."""
        self.assertFalse(os.path.exists(os.path.join(self.cd, "edicao.json")))
        doc = self.doc()
        self.assertEqual(doc["versao_formato"], E.VERSAO_FORMATO)
        self.assertEqual(doc["criativo"], "Criativos/01-um-criativo")
        self.assertEqual(doc["tela"], {"largura": 1080, "altura": 1920, "fps": 30})
        self.assertEqual([t["id"] for t in doc["trilhas"]], ["v1", "a1", "l1", "s1"])
        self.assertFalse(doc["derivado_de"]["editado"])

    def test_os_clipes_somam_a_duracao_da_narracao(self):
        u"""A cobertura total da narracao e a regra do `timeline_calc`: nao sobra fala sem imagem."""
        cs = self.clipes(self.doc())
        soma = sum(c["dur"] for c in cs)
        self.assertGreaterEqual(round(soma, 2), NARRACAO)
        self.assertLessEqual(round(soma, 2), NARRACAO + E.FOLGA + 0.01)
        self.assertEqual([round(c["t"], 2) for c in cs], [0.0, 2.0, 4.0])

    def test_a_fronteira_de_cada_clipe_e_uma_palavra(self):
        u"""Sem casamento.json (o criativo real nao tem), a janela sai do cruzamento com a transcricao."""
        cs = self.clipes(self.doc())
        self.assertEqual([(c["palavra_de"], c["palavra_ate"]) for c in cs], [(0, 4), (4, 8), (8, 12)])

    def test_cada_transicao_fica_amarrada_a_um_par_de_clipes(self):
        tr = E.trilha(self.doc(), "v1")["transicoes"]
        self.assertEqual([t["entre"] for t in tr], [["c01", "c02"], ["c02", "c03"]])
        self.assertEqual(tr[0]["tipo"], "blur")
        self.assertEqual(tr[0]["sigma"], 10)

    def test_ponto_de_transicao_sem_borda_vira_marcador(self):
        u"""Descartar em silencio um ponto que o operador pos e perder trabalho dele."""
        tl = self.timeline()
        tl["transition_times"] = [2.0, 3.33]
        _gravar(os.path.join(self.cd, "timeline.json"), tl)
        v1 = E.trilha(self.doc(), "v1")
        self.assertEqual([t["entre"] for t in v1["transicoes"]], [["c01", "c02"]])
        self.assertEqual([m["t"] for m in v1["marcadores"]], [3.33])

    def test_meio_quadro_de_tolerancia_casa_a_borda(self):
        u"""O ponto vem arredondado em 2 casas; meio quadro a 60 fps e a folga que o render ja usa."""
        tl = self.timeline()
        tl["transition_times"] = [2.0 + 0.008]
        _gravar(os.path.join(self.cd, "timeline.json"), tl)
        v1 = E.trilha(self.doc(), "v1")
        self.assertEqual([t["entre"] for t in v1["transicoes"]], [["c01", "c02"]])
        self.assertEqual(v1["marcadores"], [])

    def test_take_descartado_aparece_com_o_motivo(self):
        u"""Em 18/11 uma troca escolheu um take descartado por legenda queimada e o criativo saiu
        com duas legendas empilhadas, sem nenhum aviso."""
        c2 = self.clipes(self.doc())[1]
        self.assertIn(u"Legenda queimada", c2["origem"]["descartado"])
        self.assertIn(u"camada de gelo", c2["origem"]["leitura"])

    def test_take_ausente_do_leitura_json_nao_quebra(self):
        c3 = self.clipes(self.doc())[2]
        self.assertEqual(c3["origem"]["leitura"], u"")
        self.assertIsNone(c3["origem"]["descartado"])

    def test_a_origem_traz_o_que_o_inventario_sabe(self):
        c2 = self.clipes(self.doc())[1]
        self.assertEqual(c2["origem"]["dur_fonte"], 20.0)
        self.assertEqual((c2["origem"]["largura"], c2["origem"]["altura"]), (576, 1024))
        self.assertTrue(c2["origem"]["hdr"])
        self.assertEqual(c2["fonte_de"], 3.0)

    def test_a_assinatura_e_estavel_e_muda_com_o_fonte_de(self):
        u"""E o hash que deixa o render incremental reaproveitar _render/clip_NN.mp4: mesma entrada,
        mesmo hash, entre processos e entre maquinas."""
        a = [c["assinatura"] for c in self.clipes(self.doc())]
        b = [c["assinatura"] for c in self.clipes(self.doc())]
        self.assertEqual(a, b)
        self.assertEqual(len(set(a)), 3)
        doc = E.aplicar(self.doc(), {"op": "deslizar_janela", "clipe": "c01", "fonte_de": 2.0})
        self.assertNotEqual(self.clipes(doc)[0]["assinatura"], a[0])

    def test_a_trilha_de_audio_e_a_narracao_com_o_tratamento_do_render(self):
        a1 = E.trilha(self.doc(), "a1")
        self.assertEqual(a1["papel"], "narracao")
        c = a1["clipes"][0]
        self.assertEqual(c["origem"]["arquivo"], "narracao_limpa.wav")
        self.assertEqual(c["origem"]["base_1x"], "narracao_limpa-1x.wav")
        self.assertEqual(c["origem"]["velocidade"], 1.1)
        self.assertEqual(a1["tratamento"], {"highpass": 75, "lowpass": 15500, "volume": 1.08, "limiter": 0.90})

    def test_a_trilha_de_legenda_sai_da_mesma_regra_do_gerar_legendas(self):
        l1 = E.trilha(self.doc(), "l1")
        self.assertEqual(l1["modo"], "derivada")
        self.assertEqual(l1["estilo"]["modelo"], "redonda")
        self.assertEqual(l1["estilo"]["fonte_tipografica"], "Montserrat")
        self.assertEqual(l1["estilo"]["tamanho"], 64)
        # MAX_PALAVRAS 5 e MAX_DUR 1,9 s: com palavras de 0,5 s encostadas, quebra de 3 em 3
        self.assertEqual([b["texto"] for b in l1["blocos"]],
                         [u"uno dos tres", u"cuatro cinco seis", u"siete ocho nueve", u"diez once doce"])
        self.assertEqual([b["palavras"] for b in l1["blocos"]], [[0, 3], [3, 6], [6, 9], [9, 12]])

    def test_sem_legendas_ass_no_disco_nao_ha_divergencia(self):
        self.assertFalse(self.doc()["derivado_de"]["legenda_divergente"])

    def test_legendas_ass_ajustado_a_mao_nasce_com_marca_de_divergencia(self):
        u"""Melhor abrir em modo leitura que apagar em silencio um .ass que alguem ajustou."""
        _escrever(os.path.join(self.cd, "legendas.ass"),
                  u"[Events]\nDialogue: 0,0:00:00.00,0:00:01.50,Default,,0,0,0,,OUTRA COISA AQUI\n")
        doc = self.doc()
        self.assertTrue(doc["derivado_de"]["legenda_divergente"])
        self.assertIn(u"legendas.ass", doc["derivado_de"]["legenda_divergencia"])

    def test_legendas_ass_gerado_do_eixo_nao_divergi(self):
        u"""A prova do outro lado: o .ass que o proprio gerador escreve nao acusa divergencia."""
        script = os.path.join(C.SCRIPTS, "gerar_legendas.py")
        if not os.path.exists(script):
            self.skipTest(u"a skill criativo-video-perfeito nao esta instalada")
        with open(os.devnull, "w") as nulo:
            rc = subprocess.call([sys.executable, script, os.path.join(self.cd, "transcricao.json"),
                                  os.path.join(self.cd, "copy.txt"), os.path.join(self.cd, "legendas.ass"),
                                  "--estilo", "redonda"], stdout=nulo, stderr=subprocess.STDOUT)
        self.assertEqual(rc, 0)
        doc = self.doc()
        self.assertFalse(doc["derivado_de"]["legenda_divergente"], doc["derivado_de"].get("legenda_divergencia"))

    def test_nao_copia_o_total_nem_o_hook_fim_do_composicao(self):
        u"""No criativo examinado o `total` do _composicao.json estava 1,85 s fora da duracao que o
        QA mediu: os dois sao recalculados a cada render, e documento que guarda numero errado
        espalha o numero errado."""
        _gravar(os.path.join(self.cd, "_composicao.json"), {"camadas": [], "hook_fim": 99.0, "total": 999.0})
        p = self.doc()["programa"]
        self.assertEqual(p["duracao"], 6.3)
        self.assertEqual(p["narracao"], NARRACAO)
        self.assertNotEqual(p["hook_fim"], 99.0)


class TestCompilar(Base):
    def test_ida_e_volta_sem_perda(self):
        u"""A prova que importa: compilar(derivar(cd)) devolve o timeline.json que estava la."""
        original = C._json(os.path.join(self.cd, "timeline.json"))
        novo = E.compilar(self.cd, self.doc())
        self.assertEqual(novo, original)

    def test_preserva_o_fade_e_o_allow_repeats(self):
        tl = self.timeline()
        tl["allow_repeats"] = True
        tl["fade_start"] = 5.1
        tl["fade_duration"] = 0.25
        _gravar(os.path.join(self.cd, "timeline.json"), tl)
        novo = E.compilar(self.cd, self.doc())
        self.assertEqual((novo["fade_start"], novo["fade_duration"], novo["allow_repeats"]), (5.1, 0.25, True))

    def test_grava_o_timeline_json(self):
        doc = E.aplicar(self.doc(), {"op": "reordenar", "de": 0, "para": 1})
        E.compilar(self.cd, doc)
        segs = C._json(os.path.join(self.cd, "timeline.json"))["segments"]
        self.assertEqual([s["path"] for s in segs], ["t2.mov", "t1.mov", "t3.mov"])

    def test_recusa_dur_mudada_sem_corte_de_programa(self):
        doc = self.doc()
        cs = self.clipes(doc)
        cs[0]["dur"] = 3.0
        cs[1]["t"] = 3.0
        cs[2]["t"] = 5.0
        with self.assertRaises(E.Recusado) as e:
            E.compilar(self.cd, doc)
        self.assertIn(u"corte de programa", u"%s" % e.exception)

    def test_recusa_lacuna_na_trilha_de_video(self):
        doc = self.doc()
        self.clipes(doc)[1]["t"] = 2.5
        with self.assertRaises(E.Recusado) as e:
            E.compilar(self.cd, doc)
        self.assertIn(u"lacuna", u"%s" % e.exception)

    def test_recusa_sobreposicao_na_trilha_de_video(self):
        doc = self.doc()
        self.clipes(doc)[1]["t"] = 1.5
        with self.assertRaises(E.Recusado) as e:
            E.compilar(self.cd, doc)
        self.assertIn(u"sobrepõe", u"%s" % e.exception)

    def test_recusa_janela_que_passa_do_fim_do_take(self):
        doc = self.doc()
        self.clipes(doc)[0]["fonte_de"] = 19.0
        with self.assertRaises(E.Recusado) as e:
            E.compilar(self.cd, doc)
        self.assertIn(u"t1.mov", u"%s" % e.exception)

    def test_recusa_repeticao_de_take_para_tras(self):
        u"""Um take e uma demonstracao que anda: ler os pedacos fora de ordem desmonta o que ele
        mostra (achado do operador em 08/10/2026)."""
        doc = self.doc()
        cs = self.clipes(doc)
        cs[0]["origem"] = dict(cs[2]["origem"])
        cs[0]["fonte_de"] = 10.0
        cs[2]["fonte_de"] = 0.5
        with self.assertRaises(E.Recusado) as e:
            E.compilar(self.cd, doc)
        self.assertIn(u"volta para trás", u"%s" % e.exception)

    def test_recusa_narracao_sem_imagem(self):
        doc = self.doc()
        E.trilha(doc, "v1")["clipes"] = self.clipes(doc)[:2]
        with self.assertRaises(E.Recusado) as e:
            E.compilar(self.cd, doc)
        self.assertIn(u"narra", u"%s" % e.exception)


class TestAplicar(Base):
    def test_reordenar_preserva_as_duracoes_e_muda_so_o_conteudo(self):
        u"""Ate 08/11/2026 o bloco do hook fazia `insert(0, pop(k))` e levava a duracao junto: os
        trechos passavam a cobrir OUTRAS palavras e o corte caia no lugar certo com a imagem
        errada. Reordenar e trocar conteudo entre posicoes."""
        antes = self.clipes(self.doc())
        depois = self.clipes(E.aplicar(self.doc(), {"op": "reordenar", "de": 0, "para": 1}))
        self.assertEqual([c["dur"] for c in depois], [c["dur"] for c in antes])
        self.assertEqual([c["t"] for c in depois], [c["t"] for c in antes])
        self.assertEqual([(c["palavra_de"], c["palavra_ate"]) for c in depois],
                         [(c["palavra_de"], c["palavra_ate"]) for c in antes])
        self.assertEqual([c["id"] for c in depois], ["c01", "c02", "c03"])
        self.assertEqual([c["origem"]["arquivo"] for c in depois], ["t2.mov", "t1.mov", "t3.mov"])
        self.assertEqual([c["fonte_de"] for c in depois], [3.0, 1.0, 0.5])

    def test_reordenar_mantem_a_transicao_amarrada_ao_par(self):
        u"""`entre` e par de clipes justamente porque timestamp nao sobrevive a reordenacao."""
        tr = E.trilha(E.aplicar(self.doc(), {"op": "reordenar", "de": 0, "para": 1}), "v1")["transicoes"]
        self.assertEqual([t["entre"] for t in tr], [["c01", "c02"], ["c02", "c03"]])

    def test_recusa_redimensionar_bloco(self):
        u"""A borda de um bloco e uma palavra: esticar faria a imagem mentir sobre a fala."""
        with self.assertRaises(E.Recusado) as e:
            E.aplicar(self.doc(), {"op": "redimensionar", "clipe": "c01", "dur": 3.0})
        self.assertIn(u"palavra", u"%s" % e.exception)

    def test_deslizar_a_janela_alem_do_fim_do_take_e_recusado(self):
        with self.assertRaises(E.Recusado) as e:
            E.aplicar(self.doc(), {"op": "deslizar_janela", "clipe": "c01", "fonte_de": 19.0})
        self.assertIn(u"t1.mov", u"%s" % e.exception)

    def test_trocar_take_mantem_a_duracao(self):
        nova = {"tipo": "take", "arquivo": "t9.mov", "dur_fonte": 8.0, "largura": 1080, "altura": 1920,
                "hdr": False, "leitura": u"", "descartado": None}
        doc = E.aplicar(self.doc(), {"op": "trocar_take", "clipe": "c01", "origem": nova, "fonte_de": 0.2})
        c1 = self.clipes(doc)[0]
        self.assertEqual(c1["origem"]["arquivo"], "t9.mov")
        self.assertEqual(c1["dur"], 2.0)
        self.assertEqual(c1["fonte_de"], 0.2)

    def test_definir_transicao_e_tirar_transicao(self):
        doc = E.aplicar(self.doc(), {"op": "definir_transicao", "entre": ["c01", "c02"], "tipo": None})
        self.assertEqual([t["entre"] for t in E.trilha(doc, "v1")["transicoes"]], [["c02", "c03"]])
        doc = E.aplicar(doc, {"op": "definir_transicao", "entre": ["c01", "c02"], "tipo": "blur", "dur": 0.3})
        tr = E.trilha(doc, "v1")["transicoes"]
        self.assertEqual([t["entre"] for t in tr], [["c01", "c02"], ["c02", "c03"]])
        self.assertEqual(tr[0]["dur"], 0.3)

    def test_estilo_legenda_muda_so_o_estilo(self):
        doc = E.aplicar(self.doc(), {"op": "estilo_legenda", "estilo": {"posicao": "alto", "tamanho_pct": 110}})
        l1 = E.trilha(doc, "l1")
        self.assertEqual(l1["estilo"]["posicao"], "alto")
        self.assertEqual(l1["estilo"]["tamanho_pct"], 110)
        self.assertEqual(l1["estilo"]["modelo"], "redonda")
        self.assertEqual(len(l1["blocos"]), 4)

    def test_aplicar_nao_mexe_no_documento_que_recebeu(self):
        u"""Funcao pura: e a interface que decide o que fazer com o documento novo."""
        doc = self.doc()
        E.aplicar(doc, {"op": "reordenar", "de": 0, "para": 2})
        self.assertEqual([c["origem"]["arquivo"] for c in self.clipes(doc)], ["t1.mov", "t2.mov", "t3.mov"])


class TestSalvar(Base):
    def test_a_primeira_edicao_escreve_o_v0_antes_de_qualquer_mudanca(self):
        u"""Sem isso a versao original so existiria como funcao de arquivos que a edicao sobrescreve."""
        doc = E.aplicar(self.doc(), {"op": "reordenar", "de": 0, "para": 1})
        k, caminho = E.salvar(self.cd, doc, resumo=u"troquei a ordem")
        self.assertEqual(k, 1)
        self.assertTrue(caminho.endswith("edicao-v1.json"))
        v0 = C._json(os.path.join(self.cd, "edicao-v0.json"))
        self.assertEqual([c["origem"]["arquivo"] for c in E.trilha(v0, "v1")["clipes"]],
                         ["t1.mov", "t2.mov", "t3.mov"])
        v1 = C._json(os.path.join(self.cd, "edicao-v1.json"))
        self.assertEqual([c["origem"]["arquivo"] for c in E.trilha(v1, "v1")["clipes"]],
                         ["t2.mov", "t1.mov", "t3.mov"])
        self.assertEqual(C._json(os.path.join(self.cd, "edicao.json")), v1)
        self.assertTrue(v1["derivado_de"]["editado"])

    def test_a_segunda_edicao_nao_sobrescreve_o_v0_e_cria_o_v2(self):
        E.salvar(self.cd, E.aplicar(self.doc(), {"op": "reordenar", "de": 0, "para": 1}))
        antes = C._json(os.path.join(self.cd, "edicao-v0.json"))
        doc = C._json(os.path.join(self.cd, "edicao.json"))
        k, caminho = E.salvar(self.cd, E.aplicar(doc, {"op": "reordenar", "de": 1, "para": 2}))
        self.assertEqual(k, 2)
        self.assertTrue(caminho.endswith("edicao-v2.json"))
        self.assertEqual(C._json(os.path.join(self.cd, "edicao-v0.json")), antes)
        self.assertTrue(os.path.exists(os.path.join(self.cd, "edicao-v1.json")))

    def test_revisoes_acumula_uma_entrada_por_edicao(self):
        E.salvar(self.cd, self.doc(), resumo=u"primeira")
        E.salvar(self.cd, C._json(os.path.join(self.cd, "edicao.json")), resumo=u"segunda")
        revs = C._json(os.path.join(self.cd, "meta.json"))["revisoes"]
        self.assertEqual([r["tipo"] for r in revs], ["edicao", "edicao"])
        self.assertEqual([r["k"] for r in revs], [1, 2])
        self.assertEqual([r["documento"] for r in revs], ["edicao-v1.json", "edicao-v2.json"])
        self.assertEqual([r["base"] for r in revs], ["edicao-v0.json", "edicao-v0.json"])
        self.assertEqual([r["resumo"] for r in revs], [u"primeira", u"segunda"])
        self.assertTrue(all(r["ticket"] and r["quando"] for r in revs))

    def test_salvar_nao_enfileira_ticket(self):
        u"""Quem despacha render e o despachante: o documento so grava o documento."""
        from motor import config
        antes = sorted(os.listdir(config.FILA_DIR))
        E.salvar(self.cd, self.doc())
        self.assertEqual(sorted(os.listdir(config.FILA_DIR)), antes)


if __name__ == "__main__":
    unittest.main()
