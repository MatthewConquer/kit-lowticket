# -*- coding: utf-8 -*-
u"""A limpeza de respiros reusa a transcrição que o passo já tem.

Hoje o passo `limpar` transcreve o mp3 para `_tr_original.json`, e em seguida o `limpar_respiros.py`
transcreve O MESMO mp3 outra vez, por dentro, para saber onde estão as palavras. É o mesmo áudio, o
mesmo modelo e o mesmo idioma: o segundo whisper não descobre nada novo e custa o carregamento do
modelo mais o áudio inteiro. Com três tentativas de guarda, isso são três transcrições jogadas fora.

A opção `--transcricao` manda ler as palavras do arquivo. Sem a opção nada muda, porque o script
também roda na mão, fora do fluxo, e aí não existe transcrição pronta.

O que NÃO pode mudar: a referência do laço de guarda. O `limpar_respiros.py` trabalha sobre o mp3
original, e `_tr_original.json` é a transcrição desse mesmo mp3, então reusar é reusar a própria
transcrição, não a de outro áudio. A transcrição da narração LIMPA, que é quem o
`comparar_transcricoes.py` confronta, continua sendo feita a cada tentativa.
"""
import io
import json
import os
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from construcao import criativos as C

sys.path.insert(0, C.SCRIPTS)
import limpar_respiros as L

TRANSCRICAO = {
    u"language": u"pt",
    u"duration": 2.4,
    u"segments": [
        {u"start": 0.0, u"end": 1.0, u"text": u"um dois",
         u"words": [{u"start": 0.1, u"end": 0.4, u"word": u" um", u"probability": 0.9},
                    {u"start": 0.6, u"end": 0.9, u"word": u" dois,", u"probability": 0.9}]},
        {u"start": 1.2, u"end": 2.4, u"text": u"três",
         u"words": [{u"start": 1.4, u"end": 2.0, u"word": u" três.", u"probability": 0.9}]},
    ],
}


class TestReusoDaTranscricao(unittest.TestCase):
    def setUp(self):
        self.original = L.transcrever
        self.chamadas = []
        self.pasta = tempfile.mkdtemp(prefix=u"limpar_reuso_")
        self.arquivo = os.path.join(self.pasta, u"_tr_original.json")
        with io.open(self.arquivo, u"w", encoding=u"utf-8") as f:
            f.write(json.dumps(TRANSCRICAO, ensure_ascii=False))

    def tearDown(self):
        L.transcrever = self.original

    def espiao(self, *a, **kw):
        self.chamadas.append(a)
        return [{u"start": 0.0, u"end": 0.5, u"word": u"whisper"}]

    def test_com_transcricao_nao_chama_o_whisper(self):
        L.transcrever = self.espiao
        p = L.obter_palavras(u"nao-existe.mp3", u"small", u"pt", self.arquivo)
        self.assertEqual(self.chamadas, [])
        self.assertEqual([x[u"word"] for x in p], [u"um", u"dois,", u"três."])

    def test_os_tempos_vem_das_palavras_de_todos_os_segmentos(self):
        p = L.obter_palavras(u"nao-existe.mp3", u"small", u"pt", self.arquivo)
        self.assertEqual(p[0][u"start"], 0.1)
        self.assertEqual(p[-1][u"end"], 2.0)
        self.assertEqual(len(p), 3)

    def test_a_pontuacao_sobrevive_porque_ela_decide_a_pausa(self):
        u"""pausa_para() olha o último caractere da palavra: perder a vírgula encurta a pausa."""
        p = L.obter_palavras(u"nao-existe.mp3", u"small", u"pt", self.arquivo)
        self.assertEqual(L.pausa_para(p[1][u"word"], 150, 80, 60), 80)
        self.assertEqual(L.pausa_para(p[2][u"word"], 150, 80, 60), 150)

    def test_sem_transcricao_continua_transcrevendo_o_audio(self):
        u"""Rodar o script na mão, fora do fluxo, não tem transcrição pronta."""
        L.transcrever = self.espiao
        p = L.obter_palavras(u"narracao.mp3", u"small", u"pt", None)
        self.assertEqual(self.chamadas, [(u"narracao.mp3", u"small", u"pt")])
        self.assertEqual([x[u"word"] for x in p], [u"whisper"])

    def test_arquivo_sem_palavras_cai_para_o_whisper(self):
        u"""Transcrição vazia ou de outro formato não pode fazer a limpeza cortar no escuro."""
        vazio = os.path.join(self.pasta, u"vazio.json")
        with io.open(vazio, u"w", encoding=u"utf-8") as f:
            f.write(u'{"segments": []}')
        L.transcrever = self.espiao
        p = L.obter_palavras(u"narracao.mp3", u"small", u"pt", vazio)
        self.assertEqual(len(self.chamadas), 1)
        self.assertEqual([x[u"word"] for x in p], [u"whisper"])

    def test_a_opcao_existe_na_linha_de_comando(self):
        self.assertIn(u"--transcricao", L.__doc__ or u"")


class TestOPassoPassaATranscricao(unittest.TestCase):
    u"""O passo `limpar` é quem tem o arquivo: sem ele passar a opção, a economia não acontece."""

    def fonte(self):
        with io.open(os.path.join(RAIZ, u"construcao", u"criativo_passo.py"), encoding=u"utf-8") as f:
            return f.read()

    def test_p_limpar_passa_a_transcricao_original_para_a_limpeza(self):
        t = self.fonte()
        i = t.index(u"def p_limpar(")
        j = t.index(u"def p_legendas(")
        corpo = t[i:j]
        k = corpo.index(u"limpar_respiros.py")
        chamada = corpo[k:corpo.index(u"\n", k)]
        self.assertIn(u"--transcricao", chamada)
        self.assertIn(u"tr0", chamada)

    def test_a_transcricao_da_narracao_limpa_continua_sendo_feita(self):
        u"""Ela é a outra ponta da comparação palavra por palavra: sem ela o QA fica cego."""
        t = self.fonte()
        corpo = t[t.index(u"def p_limpar("):t.index(u"def p_legendas(")]
        self.assertIn(u"transcrever_audio.py", corpo)
        self.assertIn(u"comparar_transcricoes.py", corpo)


if __name__ == "__main__":
    unittest.main()
