# -*- coding: utf-8 -*-
u"""Encurtar um criativo: o corte do eixo, que e o audio da narracao.

O eixo do tempo e a fala, e ele e indivisivel: o `timeline_calc` tira a duracao de cada trecho do
fim da ultima palavra dele e o legendas.ass sai da mesma fonte. Entao encurtar e remover PALAVRAS,
e quem remove tem de reescrever o wav, a transcricao e o casamento de uma vez, senao a imagem passa
a mentir sobre o que a voz diz.

Esta suite nunca toca /home/agentes/ofertas: todo criativo daqui nasce num tempfile.mkdtemp() e o
audio e gerado na hora pelo proprio ffmpeg (-f lavfi -i sine), nunca copiado de material real
(mesmo padrao do tests/test_proxies.py e do tests/test_arquivar.py).

O criativo sintetico tem 12 palavras de 0,4 s com 0,1 s de intervalo, uma a cada 0,5 s, e 6,0 s de
audio: com essa regua todo numero esperado sai de cabeca (a palavra i comeca em (i-1)*0,5).
"""
from __future__ import unicode_literals
import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
import wave

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import criativos as C
from construcao import corte_narracao as N

N_PALAVRAS = 12
PASSO = 0.5
FALADO = 0.4
TOTAL = N_PALAVRAS * PASSO


def _ff(*args):
    cmd = [C.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-y"] + list(args)
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode:
        raise AssertionError("ffmpeg do teste falhou: %s" % (p.stderr or b"")[-400:])


def _dur_wav(caminho):
    u"""Duracao pelo cabecalho do wav: quadros/taxa e exato, sem passar por ffprobe."""
    with wave.open(caminho, "rb") as w:
        return w.getnframes() / float(w.getframerate())


def _amostras(caminho):
    u"""As amostras do canal esquerdo, como inteiros, e a taxa."""
    import array
    with wave.open(caminho, "rb") as w:
        canais, taxa = w.getnchannels(), w.getframerate()
        a = array.array("h")
        a.frombytes(w.readframes(w.getnframes()))
    return list(a[::canais]), taxa


def _sha(caminho):
    with io.open(caminho, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


class Base(unittest.TestCase):
    def setUp(self):
        self.cd = tempfile.mkdtemp()
        # volume=6 porque o `sine` do lavfi sai em 4095 de 32768 (medido no test_proxies): com ganho
        # o salto de uma juncao sem rampa seria visivel, que e justamente o que um teste quer medir
        _ff("-f", "lavfi", "-i", "sine=frequency=440:duration=%s" % TOTAL, "-af", "volume=6",
            "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", os.path.join(self.cd, "narracao_limpa.wav"))
        C._salvar(os.path.join(self.cd, "transcricao.json"), self.transcricao())
        C._salvar(os.path.join(self.cd, "casamento.json"), self.casamento())
        C._salvar(os.path.join(self.cd, "timeline.json"), self.timeline())
        C._salvar(os.path.join(self.cd, "meta.json"), {})

    def tearDown(self):
        shutil.rmtree(self.cd, ignore_errors=True)

    def transcricao(self):
        segs = []
        for s in range(3):
            ws = []
            for j in range(4):
                i = s * 4 + j
                ws.append({"start": round(i * PASSO, 2), "end": round(i * PASSO + FALADO, 2),
                           "word": "p%02d" % (i + 1), "probability": 0.9})
            segs.append({"start": ws[0]["start"], "end": ws[-1]["end"],
                         "text": " ".join(w["word"] for w in ws), "words": ws})
        return {"duration": TOTAL, "language": "pt", "segments": segs}

    def casamento(self):
        return [{"ate_palavra": 4, "path": "A.MOV", "start": 0.2, "secao": True},
                {"ate_palavra": 8, "path": "B.MOV", "start": 0.0},
                {"ate_palavra": 12, "path": "C.MOV", "start": 1.0}]

    def timeline(self):
        return {"segments": [{"path": "A.MOV", "start": 0.2, "duration": 1.9, "hdr": False},
                             {"path": "B.MOV", "start": 0.0, "duration": 2.0, "hdr": False},
                             {"path": "C.MOV", "start": 1.0, "duration": 2.4, "hdr": False}],
                "fade_start": 5.6, "fade_duration": 0.4, "transition_times": []}

    # --- atalhos ---
    def tr(self):
        return C._json(os.path.join(self.cd, "transcricao.json"))

    def palavras(self):
        return [w for s in self.tr()["segments"] for w in s["words"]]

    def cas(self):
        return C._json(os.path.join(self.cd, "casamento.json"))

    def wav(self):
        return os.path.join(self.cd, "narracao_limpa.wav")

    def arquivos(self):
        return sorted(os.listdir(self.cd))


class Corte(Base):
    u"""O caminho que funciona: tirar as palavras 5 e 6 do meio."""

    # as palavras 5 e 6 vao de 2,00 a 2,90 s; a 4 acaba em 1,90 e a 7 comeca em 3,00. Com a guarda de
    # 25 ms de cada lado (a mesma do limpar_respiros) o corte vai de 1,925 a 2,975 s: 1,05 s.
    REMOVIDO = 1.05
    # o atrim corta em amostra, e 1 amostra a 44,1 kHz e 23 us: 20 ms e folga de sobra para o
    # arredondamento do filtro, e aperta o bastante para pegar um corte de guarda errada (50 ms)
    TOL = 0.02

    def corta(self, **kw):
        return N.cortar(self.cd, [{"de_palavra": 5, "ate_palavra": 6}], **kw)

    def test_encurta_o_wav_na_duracao_esperada(self):
        self.corta()
        self.assertAlmostEqual(_dur_wav(self.wav()), TOTAL - self.REMOVIDO, delta=self.TOL)

    def test_desloca_os_tempos_das_palavras_seguintes(self):
        self.corta()
        ws = self.palavras()
        self.assertEqual(ws[4]["word"], "p07")
        self.assertAlmostEqual(ws[4]["start"], 3.0 - self.REMOVIDO, delta=0.01)
        self.assertAlmostEqual(ws[4]["end"], 3.4 - self.REMOVIDO, delta=0.01)
        # a ultima palavra acaba em 5,90 (a 12 vai de 5,50 a 5,90), nao em 6,00: a cauda de 0,10 s
        # do wav nao e fala e nao se mexe
        self.assertAlmostEqual(ws[-1]["end"], 5.9 - self.REMOVIDO, delta=0.01)

    def test_as_palavras_removidas_somem_da_transcricao(self):
        self.corta()
        nomes = [w["word"] for w in self.palavras()]
        self.assertEqual(len(nomes), N_PALAVRAS - 2)
        self.assertNotIn("p05", nomes)
        self.assertNotIn("p06", nomes)
        self.assertIn("p04", nomes)
        self.assertIn("p07", nomes)

    def test_as_palavras_antes_do_corte_nao_se_movem(self):
        antes = self.palavras()[:4]
        self.corta()
        depois = self.palavras()[:4]
        self.assertEqual([w["word"] for w in depois], [w["word"] for w in antes])
        for a, d in zip(antes, depois):
            self.assertEqual((a["start"], a["end"]), (d["start"], d["end"]))

    def test_a_duracao_da_transcricao_acompanha_o_wav(self):
        self.corta()
        self.assertAlmostEqual(self.tr()["duration"], _dur_wav(self.wav()), delta=self.TOL)

    def test_renumera_o_ate_palavra_do_casamento(self):
        self.corta()
        self.assertEqual([t["ate_palavra"] for t in self.cas()], [4, 6, 10])
        self.assertEqual([t["path"] for t in self.cas()], ["A.MOV", "B.MOV", "C.MOV"])
        self.assertTrue(self.cas()[0]["secao"], u"perdeu a marca de secao do trecho")

    def test_guarda_os_arquivos_anteriores_com_vk(self):
        self.corta()
        for nome in ("narracao_limpa-v1.wav", "transcricao-v1.json", "casamento-v1.json",
                     "timeline-v1.json"):
            self.assertIn(nome, self.arquivos(), nome)
        self.assertAlmostEqual(_dur_wav(os.path.join(self.cd, "narracao_limpa-v1.wav")), TOTAL,
                               delta=self.TOL)
        self.assertEqual(len(C._json(os.path.join(self.cd, "transcricao-v1.json"))["segments"]), 3)

    def test_apaga_a_timeline_para_ela_ser_recalculada_do_eixo_novo(self):
        u"""O conferir_timeline so le o casamento quando o timeline.json NAO existe: deixar a timeline
        velha no disco e entregar um video com as duracoes do eixo antigo."""
        self.corta()
        self.assertNotIn("timeline.json", self.arquivos())
        self.assertIn("timeline-v1.json", self.arquivos())

    def test_devolve_o_que_mudou(self):
        m = self.corta()
        self.assertEqual(m["palavras_removidas"], [5, 6])
        self.assertEqual(m["texto_removido"], "p05 p06")
        self.assertAlmostEqual(m["removido_s"], self.REMOVIDO, delta=0.01)
        self.assertEqual(m["palavras_antes"], N_PALAVRAS)
        self.assertEqual(m["palavras_depois"], N_PALAVRAS - 2)
        self.assertEqual(m["k"], 1)
        self.assertEqual(m["trechos_removidos"], [])
        self.assertIn("narracao_limpa-v1.wav", m["guardados"].values())

    def test_o_wav_resultante_decodifica_sem_erro(self):
        self.corta()
        p = subprocess.run([C.ffmpeg_cmd(), "-v", "error", "-i", self.wav(), "-f", "null", "-"],
                           capture_output=True)
        self.assertEqual(p.returncode, 0, (p.stderr or b"")[-400:])
        self.assertEqual((p.stderr or b"").strip(), b"", u"o ffmpeg reclamou do wav")

    def test_a_juncao_nao_estala(self):
        u"""Juntar dois pedacos de fala deixa um salto de amostra, que e o estalo. A rampa de 6 ms de
        cada lado (a mesma do limpar_respiros) leva as duas bordas a zero, entao o maior salto da
        juncao nao pode passar do maior salto do corpo do audio."""
        self.corta()
        xs, taxa = _amostras(self.wav())
        j = int(round((1.925) * taxa))
        viz = max(abs(xs[i + 1] - xs[i]) for i in range(j - 90, j + 90))
        corpo = max(abs(xs[i + 1] - xs[i]) for i in range(len(xs) - 1))
        self.assertLessEqual(viz, corpo, u"o salto da juncao (%d) passou do corpo (%d)" % (viz, corpo))


class Acumula(Base):
    def test_dois_cortes_seguidos_acumulam_e_geram_v1_e_v2(self):
        N.cortar(self.cd, [{"de_palavra": 5, "ate_palavra": 6}])
        d1 = _dur_wav(self.wav())
        # agora as palavras 5 e 6 sao as antigas 7 e 8
        m = N.cortar(self.cd, [{"de_palavra": 5, "ate_palavra": 6}])
        self.assertEqual(m["k"], 2)
        for nome in ("narracao_limpa-v1.wav", "narracao_limpa-v2.wav", "transcricao-v1.json",
                     "transcricao-v2.json", "casamento-v1.json", "casamento-v2.json"):
            self.assertIn(nome, self.arquivos(), nome)
        self.assertEqual([w["word"] for w in self.palavras()],
                         ["p01", "p02", "p03", "p04", "p09", "p10", "p11", "p12"])
        # 1,00 s, nao 1,05: o primeiro corte deixou 50 ms de silencio na juncao (25 ms de guarda de
        # cada lado) onde antes havia 100 ms, e o segundo corte guarda o que encontra. A guarda nao
        # se acumula sozinha, e e ela que impede o corte de encostar na fala.
        self.assertAlmostEqual(_dur_wav(self.wav()), d1 - 1.0, delta=0.02)
        # o trecho 2 cobria as palavras 5 e 6, que sao justamente as que sairam: ele sai junto, senao
        # ficariam dois trechos acabando na mesma palavra, que o timeline_calc recusa
        self.assertEqual([t["ate_palavra"] for t in self.cas()], [4, 8])
        self.assertEqual(m["trechos_removidos"], [2])
        # o v1 guardado continua sendo a versao de 12 palavras, nao a de 10
        self.assertEqual(len(C._json(os.path.join(self.cd, "transcricao-v1.json"))["segments"][0]["words"]), 4)
        self.assertAlmostEqual(_dur_wav(os.path.join(self.cd, "narracao_limpa-v1.wav")), TOTAL, delta=0.03)
        self.assertAlmostEqual(_dur_wav(os.path.join(self.cd, "narracao_limpa-v2.wav")), d1, delta=0.03)


class TrechoVazio(Base):
    def test_trecho_que_ficou_sem_palavras_e_removido_do_casamento(self):
        m = N.cortar(self.cd, [{"de_palavra": 5, "ate_palavra": 8}])
        self.assertEqual([t["ate_palavra"] for t in self.cas()], [4, 8])
        self.assertEqual([t["path"] for t in self.cas()], ["A.MOV", "C.MOV"])
        self.assertEqual(m["trechos_removidos"], [2])

    def test_no_modo_recusar_o_trecho_esvaziado_e_recusa(self):
        with self.assertRaises(N.Recusado) as e:
            N.cortar(self.cd, [{"de_palavra": 5, "ate_palavra": 8}], trechos_vazios="recusar")
        self.assertIn("trecho 2", "%s" % e.exception)
        self.assertEqual([t["ate_palavra"] for t in self.cas()], [4, 8, 12], u"mexeu no casamento")


class SemCasamento(Base):
    u"""Criativo antigo: o casamento.json nasceu em 08/11/2026 e os de antes so tem timeline.json."""

    def setUp(self):
        Base.setUp(self)
        os.remove(os.path.join(self.cd, "casamento.json"))

    def test_deriva_o_casamento_da_timeline(self):
        m = N.cortar(self.cd, [{"de_palavra": 5, "ate_palavra": 6}])
        self.assertTrue(m["casamento_derivado"])
        self.assertEqual([t["ate_palavra"] for t in self.cas()], [4, 6, 10])
        self.assertEqual([t["path"] for t in self.cas()], ["A.MOV", "B.MOV", "C.MOV"])

    def test_sem_casamento_e_sem_timeline_recusa(self):
        os.remove(os.path.join(self.cd, "timeline.json"))
        with self.assertRaises(N.Recusado) as e:
            N.cortar(self.cd, [{"de_palavra": 5, "ate_palavra": 6}])
        self.assertIn("casamento", "%s" % e.exception)


class EmSegundos(Base):
    def test_intervalo_em_segundos_cai_na_palavra_inteira(self):
        m = N.cortar(self.cd, [{"de": 2.0, "ate": 2.9}])
        self.assertEqual(m["palavras_removidas"], [5, 6])

    def test_segundo_no_meio_do_silencio_encosta_na_palavra(self):
        u"""2,45 s e silencio (a 5 acaba em 2,40 e a 6 comeca em 2,50): o corte comeca na palavra 6."""
        m = N.cortar(self.cd, [{"de": 2.45, "ate": 2.9}])
        self.assertEqual(m["palavras_removidas"], [6])

    def test_corte_no_meio_de_uma_palavra_e_recusado(self):
        with self.assertRaises(N.Recusado) as e:
            N.cortar(self.cd, [{"de": 2.2, "ate": 2.9}])
        msg = "%s" % e.exception
        self.assertIn("meio da palavra", msg)
        self.assertIn("p05", msg)
        self.assertEqual(self.arquivos(), ["casamento.json", "meta.json", "narracao_limpa.wav",
                                           "timeline.json", "transcricao.json"])


class Recusas(Base):
    def recusa(self, intervalos, **kw):
        antes = (self.arquivos(), _sha(self.wav()), _sha(os.path.join(self.cd, "transcricao.json")),
                 _sha(os.path.join(self.cd, "casamento.json")))
        with self.assertRaises(N.Recusado) as e:
            N.cortar(self.cd, intervalos, **kw)
        depois = (self.arquivos(), _sha(self.wav()), _sha(os.path.join(self.cd, "transcricao.json")),
                  _sha(os.path.join(self.cd, "casamento.json")))
        self.assertEqual(antes, depois, u"a recusa mexeu em arquivo")
        return "%s" % e.exception

    def test_corte_que_esvazia_o_programa_e_recusado(self):
        msg = self.recusa([{"de_palavra": 1, "ate_palavra": 12}])
        self.assertIn("sem nenhuma palavra", msg)

    def test_intervalos_sobrepostos_sao_recusados(self):
        msg = self.recusa([{"de_palavra": 3, "ate_palavra": 6}, {"de_palavra": 5, "ate_palavra": 8}])
        self.assertIn("sobrep", msg)

    def test_intervalos_fora_de_ordem_sao_recusados(self):
        msg = self.recusa([{"de_palavra": 7, "ate_palavra": 8}, {"de_palavra": 3, "ate_palavra": 4}])
        self.assertIn("fora de ordem", msg)

    def test_intervalo_de_tras_para_frente_e_recusado(self):
        msg = self.recusa([{"de_palavra": 8, "ate_palavra": 5}])
        self.assertIn("de trás para frente", msg)

    def test_palavra_fora_da_narracao_e_recusada(self):
        self.assertIn("13", self.recusa([{"de_palavra": 11, "ate_palavra": 13}]))
        self.assertIn("0", self.recusa([{"de_palavra": 0, "ate_palavra": 2}]))

    def test_cortar_so_video_e_recusado_com_a_mensagem_do_eixo(self):
        msg = self.recusa([{"de_palavra": 5, "ate_palavra": 6, "so_video": True}])
        self.assertIn("eixo", msg)
        self.assertIn("narra", msg)
        msg2 = self.recusa([{"de_palavra": 5, "ate_palavra": 6, "audio": False}])
        self.assertEqual(msg, msg2)

    def test_modo_de_trecho_vazio_desconhecido_e_recusado(self):
        u"""Um modo escrito errado nao pode cair no padrao em silencio: o padrao REMOVE trecho."""
        msg = self.recusa([{"de_palavra": 5, "ate_palavra": 6}], trechos_vazios="recusa")
        self.assertIn("recusar", msg)

    def test_sem_intervalo_nenhum_e_recusado(self):
        self.assertIn("intervalo", self.recusa([]))

    def test_criativo_sem_wav_e_recusado(self):
        os.remove(self.wav())
        with self.assertRaises(N.Recusado) as e:
            N.cortar(self.cd, [{"de_palavra": 5, "ate_palavra": 6}])
        self.assertIn("narracao_limpa.wav", "%s" % e.exception)
        self.assertNotIn("transcricao-v1.json", self.arquivos())

    def test_wav_que_nao_e_o_da_transcricao_e_recusado(self):
        u"""Audio mais curto que a fala: cortar nele desalinharia tudo em silencio."""
        _ff("-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-ar", "44100", "-ac", "2",
            "-c:a", "pcm_s16le", self.wav())
        self.assertIn("mesmo áudio", self.recusa([{"de_palavra": 5, "ate_palavra": 6}]))


class Puras(unittest.TestCase):
    u"""As contas, sem disco: e aqui que o eixo novo se confere palavra por palavra."""

    def palavras(self, n=12):
        return [{"start": round(i * PASSO, 2), "end": round(i * PASSO + FALADO, 2),
                 "word": "p%02d" % (i + 1)} for i in range(n)]

    def test_janela_de_audio_guarda_25_ms_de_cada_lado(self):
        ws = self.palavras()
        self.assertEqual([(round(a, 3), round(b, 3))
                          for a, b in N._janelas(ws, [(5, 6)], TOTAL)], [(1.925, 2.975)])

    def test_a_guarda_nunca_entra_na_palavra_vizinha(self):
        u"""Palavras encostadas (o whisper devolve fim igual ao inicio seguinte): sem silencio para
        guardar, o corte encosta na borda em vez de comer 25 ms de fala ou deixar 25 ms da palavra
        removida no ar."""
        ws = [{"start": 0.0, "end": 1.0, "word": "a"}, {"start": 1.0, "end": 2.0, "word": "b"},
              {"start": 2.0, "end": 3.0, "word": "c"}]
        self.assertEqual(N._janelas(ws, [(2, 2)], 3.0), [(1.0, 2.0)])

    def test_pedacos_sao_o_complemento_das_janelas(self):
        self.assertEqual(N._pedacos([(1.0, 2.0), (4.0, 5.0)], 6.0), [(0.0, 1.0), (2.0, 4.0), (5.0, 6.0)])
        self.assertEqual(N._pedacos([(0.0, 2.0)], 6.0), [(2.0, 6.0)])
        self.assertEqual(N._pedacos([(4.0, 6.0)], 6.0), [(0.0, 4.0)])

    def test_renumerar_casamento_pula_as_palavras_removidas(self):
        cas = [{"ate_palavra": 4}, {"ate_palavra": 8}, {"ate_palavra": 12}]
        novo, vazios = N.renumerar_casamento(cas, [(5, 6)], 12, "remover")
        self.assertEqual([t["ate_palavra"] for t in novo], [4, 6, 10])
        self.assertEqual(vazios, [])

    def test_renumerar_casamento_tira_o_trecho_vazio(self):
        cas = [{"ate_palavra": 4}, {"ate_palavra": 8}, {"ate_palavra": 12}]
        novo, vazios = N.renumerar_casamento(cas, [(5, 8)], 12, "remover")
        self.assertEqual([t["ate_palavra"] for t in novo], [4, 8])
        self.assertEqual(vazios, [2])

    def test_renumerar_casamento_cobre_a_narracao_inteira(self):
        u"""A conta tem de sair monotonica e terminar na ultima palavra, que e o que o
        timeline_calc.montar exige: senao o render reprova depois de o corte ja estar no disco."""
        cas = [{"ate_palavra": 3}, {"ate_palavra": 6}, {"ate_palavra": 9}, {"ate_palavra": 12}]
        novo, _ = N.renumerar_casamento(cas, [(2, 2), (7, 8)], 12, "remover")
        ates = [t["ate_palavra"] for t in novo]
        self.assertEqual(ates, sorted(set(ates)))
        self.assertEqual(ates[-1], 9)

    def test_nova_transcricao_mantem_segmento_e_palavra_coerentes(self):
        tr = {"duration": TOTAL, "language": "pt",
              "segments": [{"start": 0.0, "end": 1.9, "text": "p01 p02 p03 p04",
                            "words": self.palavras()[:4]},
                           {"start": 2.0, "end": 3.9, "text": "p05 p06 p07 p08",
                            "words": self.palavras()[4:8]}]}
        novo = N.nova_transcricao(tr, [(5, 6)], [(1.925, 2.975)])
        self.assertEqual(novo["language"], "pt")
        self.assertEqual(len(novo["segments"]), 2)
        s = novo["segments"][1]
        self.assertEqual(s["text"], "p07 p08")
        self.assertEqual(s["start"], s["words"][0]["start"])
        self.assertEqual(s["end"], s["words"][-1]["end"])
        self.assertAlmostEqual(s["words"][0]["start"], 3.0 - 1.05, delta=0.001)

    def test_nova_transcricao_tira_o_segmento_que_ficou_vazio(self):
        tr = {"duration": TOTAL, "segments": [{"text": "p01 p02 p03 p04", "words": self.palavras()[:4]},
                                              {"text": "p05 p06 p07 p08", "words": self.palavras()[4:8]}]}
        novo = N.nova_transcricao(tr, [(5, 8)], [(1.925, 3.975)])
        self.assertEqual(len(novo["segments"]), 1)


if __name__ == "__main__":
    unittest.main()
