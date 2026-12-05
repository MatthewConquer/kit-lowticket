# -*- coding: utf-8 -*-
u"""A segunda trilha de audio: musica, efeito e ambiente, com volume proprio e abaixando sob a fala.

Ate 18/11/2026 o passe final tinha UMA entrada de audio (`-i narracao_pcm.wav`), uma cadeia de
filtro e nenhuma mistura: nao havia onde por musica. Esta tarefa poe a segunda trilha no documento,
no timeline.json e no `amix` do passe final.

As duas travas que estes testes existem para guardar:

  1. SEM trilha de musica, o comando do passe final tem de ser byte a byte o de hoje, argumento por
     argumento, e o filtro de audio tem de ser a mesma string. Os 113 criativos da carteira nunca
     tiveram musica e nenhum pode renderizar diferente por causa desta mudanca.
  2. A narracao e o EIXO: a duracao do programa sai dela. Musica mais curta termina e o silencio
     fica; musica mais longa e cortada. Nenhuma das duas mexe na duracao do programa, e e por isso
     que o `amix` entra com `duration=first` e nao com o padrao (`longest`).
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from construcao import criativos as C
from construcao import edicao as E
from construcao import edicao_operar as O

sys.path.insert(0, C.SCRIPTS)
import _ferramentas
import renderizar as R


VOZ_DE_HOJE = (u"[1:a]highpass=f=75,lowpass=f=15500,volume=1.08,"
               u"aformat=channel_layouts=stereo,alimiter=limit=0.90")
ABAIXAR = {u"reducao": 0.35, u"ataque": 0.25, u"saida": 0.45}


def trilha(**kw):
    t = {u"arquivo": u"musica/fundo.mp3", u"papel": u"musica", u"t": 0.0, u"fonte_de": 0.0,
         u"dur": None, u"volume": 0.25, u"envelope": None, u"abaixar": None}
    t.update(kw)
    return t


def transcricao(*pares):
    return {u"segments": [{u"words": [{u"word": u"x", u"start": a, u"end": b} for a, b in pares]}],
            u"duration": max([b for _a, b in pares] or [0])}


def comando_de_hoje(afilt, vfilt=u"null", saida=u"saida.mp4"):
    u"""O passe final exatamente como era antes desta tarefa."""
    return [u"ffmpeg", u"-hide_banner", u"-loglevel", u"error", u"-y", u"-i", u"mudo.mp4",
            u"-i", u"pcm.wav",
            u"-filter_complex", u"%s;[0:v]%s[vout]" % (afilt, vfilt),
            u"-map", u"[vout]", u"-map", u"[aout]",
            u"-threads", _ferramentas.nucleos_ffmpeg(),
            u"-c:v", u"libx264", u"-preset", os.environ.get(u"PRESET_FINAL", u"veryfast"),
            u"-crf", u"17", u"-pix_fmt", u"yuv420p", u"-profile:v", u"high", u"-level", u"4.1",
            u"-c:a", u"aac", u"-b:a", u"192k", u"-ar", u"44100", u"-movflags", u"+faststart",
            u"-shortest", saida]


def valor(pontos, t):
    u"""O que a expressao do `expr_do_tempo` vale em `t`: linha reta entre os pontos, segurando o
    primeiro valor antes do primeiro ponto e o ultimo depois do ultimo."""
    if t <= pontos[0][0]:
        return pontos[0][1]
    for (t0, v0), (t1, v1) in zip(pontos, pontos[1:]):
        if t < t1:
            return v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return pontos[-1][1]


# ---------- 1. o comando e o filtro sem musica ----------
class TestSemMusica(unittest.TestCase):
    def test_sem_trilha_de_musica_o_filtro_de_audio_e_o_de_hoje(self):
        self.assertEqual(R.filtro_audio(), ([], VOZ_DE_HOJE + u"[aout]"))

    def test_lista_vazia_de_trilhas_tambem_nao_muda_nada(self):
        self.assertEqual(R.filtro_audio([], None, 2), ([], VOZ_DE_HOJE + u"[aout]"))

    def test_sem_trilha_de_musica_o_comando_do_passe_final_e_o_de_hoje(self):
        _e, afilt = R.filtro_audio()
        a = R.argumentos_final(u"ffmpeg", u"mudo.mp4", u"pcm.wav", afilt, u"null", u"saida.mp4")
        self.assertEqual(a, comando_de_hoje(afilt))

    def test_passar_entradas_de_audio_vazias_tambem_nao_muda_nada(self):
        _e, afilt = R.filtro_audio()
        a = R.argumentos_final(u"ffmpeg", u"mudo.mp4", u"pcm.wav", afilt, u"null", u"saida.mp4",
                               [], u"", u"[0:v]", [])
        self.assertEqual(a, comando_de_hoje(afilt))

    def test_timeline_sem_a_chave_musica_nao_tem_trilha_nenhuma(self):
        self.assertEqual(R.conferir_musica({u"segments": []}, u"/nao/existe"), ([], []))


# ---------- 2. a trilha entra como entrada nova e na mistura ----------
class TestMistura(unittest.TestCase):
    def test_uma_trilha_entra_como_entrada_nova_e_na_mistura(self):
        ents, afilt = R.filtro_audio([trilha(arquivo=u"fundo.mp3")], None, 2)
        self.assertEqual(ents, [u"-i", u"fundo.mp3"])
        self.assertIn(u"[2:a]", afilt)
        self.assertIn(u"[voz][m2]amix=inputs=2", afilt)
        self.assertTrue(afilt.endswith(u"[aout]"))

    def test_duas_trilhas_de_musica_funcionam(self):
        ents, afilt = R.filtro_audio([trilha(arquivo=u"fundo.mp3"),
                                      trilha(arquivo=u"risada.wav", papel=u"efeito", t=3.0)],
                                     None, 2)
        self.assertEqual(ents, [u"-i", u"fundo.mp3", u"-i", u"risada.wav"])
        self.assertIn(u"[2:a]", afilt)
        self.assertIn(u"[3:a]", afilt)
        self.assertIn(u"[voz][m2][m3]amix=inputs=3", afilt)

    def test_a_mistura_nao_normaliza_e_termina_com_a_primeira_entrada(self):
        u"""`normalize=1` (o padrao) dividiria a narracao pelo numero de entradas, e o nivel dela
        mudaria so por existir musica. `duration=first` e o que impede a musica de esticar."""
        _e, afilt = R.filtro_audio([trilha()], None, 2)
        self.assertIn(u"normalize=0", afilt)
        self.assertIn(u"duration=first", afilt)
        self.assertIn(u"dropout_transition=0", afilt)

    def test_a_soma_passa_por_um_limiter_depois_da_mistura(self):
        _e, afilt = R.filtro_audio([trilha()], None, 2)
        self.assertEqual(afilt.count(u"alimiter=limit=0.90"), 2)

    def test_a_narracao_mantem_o_tratamento_dela_intocado(self):
        _e, afilt = R.filtro_audio([trilha()], None, 2)
        self.assertTrue(afilt.startswith(VOZ_DE_HOJE + u"[voz];"))

    def test_a_janela_dentro_do_arquivo_vai_nas_opcoes_de_entrada(self):
        ents, _a = R.filtro_audio([trilha(arquivo=u"fundo.mp3", fonte_de=12.0, dur=30.0)], None, 2)
        self.assertEqual(ents, [u"-ss", u"12", u"-t", u"30", u"-i", u"fundo.mp3"])

    def test_onde_a_trilha_entra_no_programa_e_um_adelay(self):
        _e, afilt = R.filtro_audio([trilha(t=3.5)], None, 2)
        self.assertIn(u"adelay=3500:all=1", afilt)

    def test_trilha_que_entra_em_zero_nao_leva_adelay(self):
        _e, afilt = R.filtro_audio([trilha(t=0.0)], None, 2)
        self.assertNotIn(u"adelay", afilt)

    def test_o_indice_da_primeira_trilha_acompanha_as_camadas_de_png(self):
        u"""No passe final [0] e o video, [1] a narracao e [2..] os PNGs do compor: a musica entra
        depois deles, senao o `[2:a]` do filtro pega o stream de um PNG."""
        _e, afilt = R.filtro_audio([trilha()], None, 4)
        self.assertIn(u"[4:a]", afilt)
        self.assertIn(u"[voz][m4]amix=inputs=2", afilt)

    def test_as_entradas_de_audio_vem_depois_das_camadas_no_comando(self):
        a = R.argumentos_final(u"ffmpeg", u"mudo.mp4", u"pcm.wav", u"x[aout]", u"null", u"saida.mp4",
                               [u"-loop", u"1", u"-i", u"chip.png"], u"[2:v]null[vcomp]", u"[vcomp]",
                               [u"-i", u"fundo.mp3"])
        self.assertLess(a.index(u"chip.png"), a.index(u"fundo.mp3"))
        self.assertLess(a.index(u"fundo.mp3"), a.index(u"-filter_complex"))


# ---------- 3. volume e envelope ----------
class TestVolume(unittest.TestCase):
    def test_o_volume_pedido_chega_ao_filtro(self):
        _e, afilt = R.filtro_audio([trilha(volume=0.18)], None, 2)
        self.assertIn(u"volume=0.18", afilt)

    def test_volume_1_nao_vira_filtro_nenhum(self):
        _e, afilt = R.filtro_audio([trilha(volume=1.0)], None, 2)
        self.assertNotIn(u"volume=", afilt.split(u"[voz];", 1)[1])

    def test_o_envelope_gera_a_expressao_certa(self):
        u"""Entrada suave: 0 em t=0 e o volume cheio em t=2."""
        pontos = R.pontos_do_envelope([{u"t": 0, u"volume": 0}, {u"t": 2, u"volume": 1}])
        self.assertEqual(pontos, [(0.0, 0.0), (2.0, 1.0)])
        self.assertEqual(R.filtro_volume(pontos),
                         u"volume=volume='if(lt(t,2),0+1*t/2,1)':eval=frame")

    def test_o_envelope_entra_depois_do_volume_fixo_e_multiplica_ele(self):
        _e, afilt = R.filtro_audio([trilha(volume=0.25,
                                           envelope=[{u"t": 0, u"volume": 0},
                                                     {u"t": 2, u"volume": 1}])], None, 2)
        cadeia = afilt.split(u"[voz];", 1)[1]
        self.assertLess(cadeia.index(u"volume=0.25"), cadeia.index(u"eval=frame"))

    def test_envelope_de_saida_suave_tambem(self):
        pontos = R.pontos_do_envelope([{u"t": 8, u"volume": 1}, {u"t": 10, u"volume": 0}])
        self.assertEqual(valor(pontos, 9.0), 0.5)
        self.assertEqual(valor(pontos, 0.0), 1.0)      # antes do primeiro ponto, segura o primeiro
        self.assertEqual(valor(pontos, 40.0), 0.0)     # depois do ultimo, segura o ultimo

    def test_envelope_todo_em_1_nao_vira_filtro(self):
        self.assertIsNone(R.filtro_volume([(0.0, 1.0), (2.0, 1.0)]))

    def test_um_ponto_so_e_volume_fixo_sem_expressao(self):
        self.assertEqual(R.filtro_volume([(3.0, 0.5)]), u"volume=0.5")


# ---------- 4. abaixar sob a fala ----------
class TestAbaixar(unittest.TestCase):
    def test_as_janelas_de_fala_saem_da_transcricao(self):
        js = R.janelas_de_fala(transcricao((0.5, 1.0), (1.1, 1.6), (5.0, 5.5)))
        self.assertEqual(js, [(0.5, 1.6), (5.0, 5.5)])

    def test_pausa_curta_nao_sobe_a_musica_no_meio_da_frase(self):
        js = R.janelas_de_fala(transcricao((0.0, 1.0), (1.2, 2.0)))
        self.assertEqual(js, [(0.0, 2.0)])

    def test_a_reducao_acontece_nos_tempos_da_fala_e_nao_em_outros(self):
        js = [(0.5, 1.6), (5.0, 5.5)]
        pontos = R.pontos_de_abaixar(js, ABAIXAR)
        self.assertEqual(pontos, [(0.25, 1.0), (0.5, 0.35), (1.6, 0.35), (2.05, 1.0),
                                  (4.75, 1.0), (5.0, 0.35), (5.5, 0.35), (5.95, 1.0)])
        for t in (0.6, 1.0, 1.5, 5.1, 5.4):
            self.assertAlmostEqual(valor(pontos, t), 0.35, places=6)

    def test_a_reducao_volta_ao_normal_quando_a_fala_para(self):
        pontos = R.pontos_de_abaixar([(0.5, 1.6), (5.0, 5.5)], ABAIXAR)
        for t in (0.0, 0.2, 2.1, 3.0, 4.5, 6.0, 30.0):
            self.assertAlmostEqual(valor(pontos, t), 1.0, places=6)

    def test_fala_que_comeca_em_zero_nao_pede_tempo_negativo(self):
        pontos = R.pontos_de_abaixar([(0.0, 1.0)], ABAIXAR)
        self.assertEqual(pontos[0], (0.0, 0.35))
        self.assertAlmostEqual(valor(pontos, 0.0), 0.35, places=6)

    def test_pausa_mais_curta_que_as_rampas_nao_vira_dois_degraus(self):
        u"""Com 0,25 s de ataque e 0,45 s de saida, uma pausa de 0,4 s nao da tempo de a musica
        voltar: as duas janelas viram uma, e os pontos continuam em ordem estrita."""
        pontos = R.pontos_de_abaixar(R.janelas_de_fala(transcricao((0.0, 1.0), (1.4, 2.0))), ABAIXAR)
        self.assertEqual([t for t, _v in pontos], sorted(set(t for t, _v in pontos)))
        self.assertAlmostEqual(valor(pontos, 1.2), 0.35, places=6)

    def test_a_trilha_sem_abaixar_nao_ganha_a_expressao(self):
        _e, afilt = R.filtro_audio([trilha()], [(0.5, 1.6)], 2)
        self.assertNotIn(u"eval=frame", afilt)

    def test_a_trilha_com_abaixar_ganha_a_expressao_com_os_tempos_da_fala(self):
        _e, afilt = R.filtro_audio([trilha(abaixar=dict(ABAIXAR))], [(0.5, 1.6)], 2)
        self.assertIn(u"eval=frame", afilt)
        self.assertIn(u"lt(t,0.5)", afilt)

    def test_abaixar_sem_transcricao_e_recusado_em_voz_alta(self):
        cfg = {u"musica": [{u"arquivo": u"f.mp3", u"abaixar": {u"reducao": 0.35}}]}
        with tempfile.TemporaryDirectory() as d:
            with io.open(os.path.join(d, u"f.mp3"), u"w") as f:
                f.write(u"x")
            _t, erros = R.conferir_musica(cfg, d)
            self.assertTrue(any(u"transcri" in e for e in erros), erros)


# ---------- 5. a recusa antes de qualquer render ----------
class TestRecusa(unittest.TestCase):
    def setUp(self):
        # Pasta propria, nunca o /tmp do servidor: ate 27/11/2026 estes testes liam o /tmp de
        # verdade, e o do papel desconhecido so passava porque existia um `/tmp/x` largado la.
        # Limpar o /tmp deixou o teste vermelho sem uma linha de codigo ter mudado.
        self.pasta_vazia = tempfile.mkdtemp(prefix="recusa-trilha-")
        self.addCleanup(shutil.rmtree, self.pasta_vazia, True)

    def arquivo(self, nome):
        caminho = os.path.join(self.pasta_vazia, nome)
        with io.open(caminho, u"w") as f:
            f.write(u"x")
        return nome

    def test_arquivo_de_musica_que_nao_existe_e_recusado_com_mensagem(self):
        _t, erros = R.conferir_musica({u"musica": [{u"arquivo": u"nao_existe.mp3"}]}, self.pasta_vazia)
        self.assertEqual(len(erros), 1)
        self.assertIn(u"nao_existe.mp3", erros[0])

    def test_papel_desconhecido_e_recusado(self):
        u"""O arquivo EXISTE: o que esta sob teste e a recusa do papel, e sem o arquivo no lugar
        a recusa de "arquivo que nao existe" chega primeiro e esconde a do papel."""
        cfg = {u"musica": [{u"arquivo": self.arquivo(u"x.mp3"), u"papel": u"trilha_sonora"}]}
        _t, erros = R.conferir_musica(cfg, self.pasta_vazia)
        self.assertTrue(any(u"trilha_sonora" in e for e in erros), erros)

    def test_trilha_sem_arquivo_e_recusada(self):
        _t, erros = R.conferir_musica({u"musica": [{u"volume": 0.3}]}, self.pasta_vazia)
        self.assertEqual(len(erros), 1)

    def test_volume_fora_da_faixa_e_recusado(self):
        with tempfile.TemporaryDirectory() as d:
            with io.open(os.path.join(d, u"f.mp3"), u"w") as f:
                f.write(u"x")
            _t, erros = R.conferir_musica({u"musica": [{u"arquivo": u"f.mp3", u"volume": 9}]}, d)
            self.assertEqual(len(erros), 1)


# ---------- 6. o documento ----------
def criativo_com_musica(musica):
    raiz = tempfile.mkdtemp(prefix=u"musica_")
    cd = os.path.join(raiz, u"01-teste")
    os.makedirs(cd)
    os.makedirs(os.path.join(raiz, u"takes", u"_inventario"))
    tl = {u"transition_times": [], u"fade_start": 3.0, u"fade_duration": 0.4,
          u"allow_repeats": False,
          u"segments": [{u"path": u"a.mov", u"start": 0.0, u"duration": 2.0, u"hdr": False},
                        {u"path": u"b.mov", u"start": 0.0, u"duration": 2.0, u"hdr": False}]}
    if musica is not None:
        tl[u"musica"] = musica
    C._salvar(os.path.join(cd, u"timeline.json"), tl)
    C._salvar(os.path.join(cd, u"transcricao.json"),
              {u"segments": [{u"words": [{u"word": u"um", u"start": 0.0, u"end": 1.9},
                                         {u"word": u"dois", u"start": 2.0, u"end": 3.9}]}],
               u"duration": 3.9})
    C._salvar(os.path.join(cd, u"meta.json"), {})
    with io.open(os.path.join(cd, u"copy.txt"), u"w", encoding=u"utf-8") as f:
        f.write(u"um dois")
    os.makedirs(os.path.join(cd, u"musica"), exist_ok=True)
    with io.open(os.path.join(cd, u"musica", u"fundo.mp3"), u"w", encoding=u"utf-8") as f:
        f.write(u"x")
    return cd


class TestDocumento(unittest.TestCase):
    def test_criativo_sem_musica_abre_com_a_trilha_de_narracao_e_mais_nenhuma(self):
        doc = E.derivar(criativo_com_musica(None))
        papeis = [t.get(u"papel") for t in doc[u"trilhas"] if t.get(u"tipo") == u"audio"]
        self.assertEqual(papeis, [u"narracao"])

    def test_a_trilha_de_musica_aparece_no_documento_com_papel_proprio(self):
        doc = E.derivar(criativo_com_musica([{u"arquivo": u"musica/fundo.mp3", u"volume": 0.25}]))
        audios = [t for t in doc[u"trilhas"] if t.get(u"tipo") == u"audio"]
        self.assertEqual([t[u"papel"] for t in audios], [u"narracao", u"musica"])
        self.assertEqual(audios[1][u"id"], u"a2")
        self.assertEqual(audios[1][u"clipes"][0][u"ganho"], 0.25)

    def test_duas_trilhas_de_musica_no_documento(self):
        doc = E.derivar(criativo_com_musica([{u"arquivo": u"musica/fundo.mp3"},
                                             {u"arquivo": u"musica/fundo.mp3",
                                              u"papel": u"efeito", u"t": 1.5}]))
        audios = [t for t in doc[u"trilhas"] if t.get(u"tipo") == u"audio"]
        self.assertEqual([t[u"id"] for t in audios], [u"a1", u"a2", u"a3"])
        self.assertEqual([t[u"papel"] for t in audios], [u"narracao", u"musica", u"efeito"])

    def test_ida_e_volta_do_documento_preserva_a_trilha_de_musica(self):
        m = [{u"arquivo": u"musica/fundo.mp3", u"papel": u"musica", u"t": 0.0, u"fonte_de": 2.0,
              u"dur": 3.0, u"volume": 0.25,
              u"envelope": [{u"t": 0, u"volume": 0}, {u"t": 1.5, u"volume": 1}],
              u"abaixar": {u"reducao": 0.35, u"ataque": 0.25, u"saida": 0.45}}]
        cd = criativo_com_musica(m)
        tl = O.compilar(cd, E.derivar(cd), gravar=False)
        self.assertEqual(tl[u"musica"], m)
        # e de novo, para a segunda volta nao mexer em nada
        C._salvar(os.path.join(cd, u"timeline.json"), tl)
        self.assertEqual(O.compilar(cd, E.derivar(cd), gravar=False)[u"musica"], m)

    def test_criativo_sem_musica_compila_um_timeline_sem_a_chave(self):
        cd = criativo_com_musica(None)
        self.assertNotIn(u"musica", O.compilar(cd, E.derivar(cd), gravar=False))

    def test_arquivo_de_musica_que_nao_existe_e_recusado_ao_compilar(self):
        cd = criativo_com_musica([{u"arquivo": u"musica/sumiu.mp3"}])
        with self.assertRaises(E.Recusado) as ex:
            O.compilar(cd, E.derivar(cd), gravar=False)
        self.assertIn(u"sumiu.mp3", u"%s" % ex.exception)

    def test_definir_trilha_de_audio_acrescenta_troca_e_remove(self):
        cd = criativo_com_musica(None)
        doc = E.derivar(cd)
        doc = O.aplicar(doc, {u"op": u"definir_trilha_audio", u"trilha": u"a2",
                              u"papel": u"musica", u"arquivo": u"musica/fundo.mp3",
                              u"volume": 0.3})
        self.assertEqual(E.trilha(doc, u"a2")[u"clipes"][0][u"ganho"], 0.3)
        doc = O.aplicar(doc, {u"op": u"definir_trilha_audio", u"trilha": u"a2",
                              u"papel": u"musica", u"arquivo": u"musica/fundo.mp3",
                              u"volume": 0.5})
        self.assertEqual(E.trilha(doc, u"a2")[u"clipes"][0][u"ganho"], 0.5)
        doc = O.aplicar(doc, {u"op": u"definir_trilha_audio", u"trilha": u"a2"})
        self.assertIsNone(E.trilha(doc, u"a2"))

    def test_nao_da_para_apagar_a_narracao_por_esta_porta(self):
        doc = E.derivar(criativo_com_musica(None))
        with self.assertRaises(E.Recusado):
            O.aplicar(doc, {u"op": u"definir_trilha_audio", u"trilha": u"a1"})

    def test_a_assinatura_dos_clipes_de_video_nao_muda_por_causa_da_musica(self):
        u"""A musica nao recodifica imagem: o cache de clipes nao pode errar por causa dela."""
        sem = E.derivar(criativo_com_musica(None))
        com = E.derivar(criativo_com_musica([{u"arquivo": u"musica/fundo.mp3", u"volume": 0.25,
                                              u"abaixar": {u"reducao": 0.2}}]))
        self.assertEqual([c[u"assinatura"] for c in E.trilha(sem, u"v1")[u"clipes"]],
                         [c[u"assinatura"] for c in E.trilha(com, u"v1")[u"clipes"]])


# ---------- 7. a prova com audio de verdade ----------
def ff():
    return _ferramentas.ffmpeg()


def rodar(args):
    p = subprocess.run(args, capture_output=True, text=True, encoding=u"utf-8", errors=u"replace")
    if p.returncode != 0:
        raise AssertionError(u"ffmpeg falhou: %s" % (p.stderr or u"")[-1500:])
    return p.stderr or u""


def duracao(p):
    r = subprocess.run([u"ffprobe", u"-v", u"error", u"-show_entries", u"format=duration",
                        u"-of", u"csv=p=0", p], capture_output=True, text=True)
    return float((r.stdout or u"0").strip())


def astats(p, campo, ini=None, fim=None):
    u"""O que o astats diz de `campo` na ultima secao do relatorio (a Overall), em dB.

    Sem `-v error`: o astats escreve o relatorio no nivel INFO e com `-v error` ele sai calado, e a
    medicao simplesmente nao existe. Foi o que aconteceu na primeira rodada destes testes."""
    af = u"astats=metadata=1:reset=0"
    if ini is not None:
        af = u"atrim=start=%s:end=%s,%s" % (ini, fim, af)
    saida = rodar([ff(), u"-hide_banner", u"-i", p, u"-af", af, u"-f", u"null", u"-"])
    valores = [float(l.split(u":")[-1]) for l in saida.split(u"\n") if campo in l]
    if not valores:
        raise AssertionError(u"astats nao disse %s: %s" % (campo, saida[-800:]))
    return valores[-1]


def rms_db(p, ini, fim):
    return astats(p, u"RMS level dB", ini, fim)


class TestAudioDeVerdade(unittest.TestCase):
    u"""Teste de string nao prova que a mistura soa certo. Estes renderizam de verdade, com peca
    curta: video de 64x64 e audio de 2 s."""

    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp(prefix=u"musica_ff_")
        cls.mudo = os.path.join(cls.d, u"mudo.mp4")
        cls.pcm = os.path.join(cls.d, u"pcm.wav")
        rodar([ff(), u"-hide_banner", u"-v", u"error", u"-y", u"-f", u"lavfi",
               u"-i", u"color=c=black:s=64x64:r=30:d=4", u"-c:v", u"libx264",
               u"-preset", u"ultrafast", u"-pix_fmt", u"yuv420p", cls.mudo])
        # a "narracao": calada de proposito, para o nivel medido no fim ser SO o da musica e a
        # diferenca entre as janelas ser exatamente a reducao pedida
        rodar([ff(), u"-hide_banner", u"-v", u"error", u"-y", u"-f", u"lavfi",
               u"-i", u"anullsrc=r=44100:cl=stereo:d=2", u"-c:a", u"pcm_s16le", cls.pcm])

    def musica(self, segundos, nome, ganho=u"12dB"):
        u"""O `sine` do ffmpeg sai baixo (pico -21,07 dBFS, medido em 18/11/2026): sem o ganho a
        medicao ficaria toda abaixo de -40 dB e o teste do pico nao provaria nada."""
        p = os.path.join(self.d, nome)
        rodar([ff(), u"-hide_banner", u"-v", u"error", u"-y", u"-f", u"lavfi",
               u"-i", u"sine=frequency=220:sample_rate=44100:duration=%s" % segundos,
               u"-ac", u"2", u"-af", u"volume=%s" % ganho, u"-c:a", u"pcm_s16le", p])
        return p

    def renderizar(self, trilhas, janelas, nome):
        saida = os.path.join(self.d, nome)
        ents, afilt = R.filtro_audio(trilhas, janelas, 2)
        rodar(R.argumentos_final(ff(), self.mudo, self.pcm, afilt, u"null", saida,
                                 None, None, u"[0:v]", ents))
        return saida

    def test_musica_mais_curta_que_a_narracao_nao_encurta_o_programa(self):
        m = self.musica(0.5, u"curta.wav")
        p = self.renderizar([trilha(arquivo=m, volume=0.5)], None, u"curta.mp4")
        self.assertAlmostEqual(duracao(p), 2.0, delta=0.15)

    def test_musica_mais_longa_que_a_narracao_e_cortada_e_nao_estica(self):
        m = self.musica(10, u"longa.wav")
        p = self.renderizar([trilha(arquivo=m, volume=0.5)], None, u"longa.mp4")
        self.assertAlmostEqual(duracao(p), 2.0, delta=0.15)

    def test_sem_musica_o_programa_tem_a_duracao_da_narracao(self):
        p = self.renderizar([], None, u"sem.mp4")
        self.assertAlmostEqual(duracao(p), 2.0, delta=0.15)

    def test_a_musica_desce_sob_a_fala_e_volta_no_silencio_medido_em_dB(self):
        u"""A narracao deste teste e calada e a fala e declarada pela transcricao, entao o nivel
        medido no final.mp4 e so o da musica: a diferenca entre as duas janelas E a reducao."""
        m = self.musica(2, u"fundo.wav")
        t = trilha(arquivo=m, volume=0.5, abaixar={u"reducao": 0.25, u"ataque": 0.05,
                                                   u"saida": 0.05})
        p = self.renderizar([t], [(0.5, 1.0)], u"abaixada.mp4")
        com_fala = rms_db(p, 0.6, 0.9)
        no_silencio = rms_db(p, 1.3, 1.9)
        self.assertAlmostEqual(no_silencio - com_fala, 12.04, delta=1.0)   # 1/0.25 = 12,04 dB
        self.assertLess(no_silencio, 0.0)

    def test_o_audio_final_nao_clipa(self):
        u"""A musica entra ACIMA do fundo de escala de proposito: e o limiter depois do amix que
        tem de segurar o pico abaixo de 0 dBFS."""
        m = self.musica(2, u"alta.wav", ganho=u"24dB")
        self.assertGreater(astats(m, u"Peak level dB"), -0.1)
        p = self.renderizar([trilha(arquivo=m, volume=1.0)], None, u"pico.mp4")
        self.assertLess(astats(p, u"Peak level dB"), 0.0)


if __name__ == "__main__":
    unittest.main()
