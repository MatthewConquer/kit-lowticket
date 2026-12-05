# -*- coding: utf-8 -*-
u"""Controle fino de legenda: tratamento de UMA palavra e ajuste de bloco que sobrevive ao render.

Hoje o estilo vale para o bloco inteiro e o .ass e regerado a cada render, entao qualquer conserto
feito a mao no arquivo morre no render seguinte. O `gerar_legendas.py` passa a ler um arquivo de
ajustes (`--ajustes`) e a aplica-los na geracao, que e o unico lugar onde eles sobrevivem.

A ANCORA E A PALAVRA DA TRANSCRICAO, nunca o indice do bloco: `blocos()` refatia a fala a cada
geracao (MAX_PALAVRAS, MAX_DUR, pausa) e o `corte_narracao.py`, que entrou em 18/11/2026, remove
palavras do eixo. O indice de bloco apontaria para outro bloco no render seguinte. A ancora e o par
(indice da palavra na transcricao, grafia esperada): o indice localiza, a grafia confere. Quando o
corte desloca a palavra, a grafia reancora o ajuste; quando o corte REMOVEU a palavra, o ajuste nao
e aplicado e sai AVISO, nunca em silencio e nunca na vizinha.

Nenhum teste desta suite toca /home/agentes/ofertas: tudo nasce em tempfile.mkdtemp(), no mesmo
padrao do tests/test_edicao.py. O criativo sintetico tem 12 palavras de 0,5 s encostadas, entao
`blocos()` fecha de 3 em 3 (4 palavras dariam 2,0 s, acima de MAX_DUR 1,9) e todo numero esperado
sai de cabeca: a palavra i comeca em i*0,5.
"""
from __future__ import unicode_literals
import hashlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import criativos as C

PALAVRAS = u"uno dos tres cuatro cinco seis siete ocho nueve diez once doce".split()
PASSO = 0.5

# md5 do .ass que o gerador escreve sem ajuste nenhum, no criativo sintetico abaixo, com
# --chaves cinco, nos dois modelos que o tratamento por palavra toca: o "padrao" (uma linha por
# bloco) e o "marca" (uma linha por palavra falada). Sem ajuste o arquivo tem de sair byte a byte
# igual a esses dois numeros, porque o p_legendas e idempotente e o documento de edicao compara o
# .ass do disco com o que o eixo gera (_divergencia_legenda).
#
# CORRIGIDO EM 05/12/2026, e a correcao e de uma LEITURA minha, nao do gerador. Os dois valores
# abaixo sao os ORIGINAIS, de 18/11/2026, e sempre estiveram certos.
#
# O que aconteceu: o modulo inteiro vinha sendo PULADO desde 18/11, porque `_CAMINHO` saia de
# `SKILLS_DIR` e naquela maquina a pasta nao existia. Quando a skill entrou no kit o teste voltou a
# rodar, no Windows, e acusou os dois. Eu li aquilo como "o ouro esta velho" e re-medi -- e o
# re-medido passava no Windows e REPROVAVA no Ubuntu, o que o portao 3 mostrou.
#
# A causa nao era o gerador: era o `md5()` somando o arquivo cru. O Python escreve CRLF em modo
# texto no Windows e LF no Linux, entao o mesmo .ass da soma diferente nos dois. Valor de ouro
# que depende do sistema operacional nao mede o gerador, mede a plataforma. Com o `md5()`
# normalizando o fim de linha (ver o metodo), os dois valores de 18/11 batem nos dois sistemas.
#
# Fica a licao: md5 de ouro sobre arquivo de TEXTO se normaliza antes de somar, sempre.
OURO = {"padrao": "9ff3b259a1617b5c43324ede8b6d8bac", "marca": "d96a19873ad0f4a6c4640494dcc75aec"}

# A COPIA DO KIT, e nao a que estiver instalada em `~/.claude/skills`. `C.SCRIPTS` sai de
# `SKILLS_DIR`, que numa maquina de trabalho pode ter a skill de OUTRA pessoa com o mesmo nome:
# o teste media aquele arquivo e nao este, e os md5 de ouro abaixo nunca batiam. Um teste do kit
# mede o que o kit traz.
_DO_KIT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "skills", "criativo-video-perfeito", "scripts", "gerar_legendas.py")
_CAMINHO = _DO_KIT if os.path.exists(_DO_KIT) else os.path.join(C.SCRIPTS, "gerar_legendas.py")


def _carregar():
    spec = importlib.util.spec_from_file_location("_gerar_legendas_do_teste", _CAMINHO)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _carregar() if os.path.exists(_CAMINHO) else None


def _transcricao(palavras):
    ws = [{"word": p, "start": round(i * PASSO, 2), "end": round((i + 1) * PASSO, 2)}
          for i, p in enumerate(palavras)]
    total = len(palavras) * PASSO
    return {"text": u" ".join(palavras), "duration": total,
            "segments": [{"start": 0.0, "end": total, "text": u" ".join(palavras), "words": ws}]}


def _escrever(caminho, texto):
    with io.open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)


class Base(unittest.TestCase):
    u"""Um criativo sintetico por teste, em tempfile.mkdtemp()."""

    def setUp(self):
        if MOD is None:
            self.skipTest(u"a skill criativo-video-perfeito nao esta instalada em %s" % C.SCRIPTS)
        self.cd = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.cd, True)
        self.criativo(PALAVRAS)

    def criativo(self, palavras, copy=None):
        u"""Escreve transcricao.json e copy.txt. `copy` diferente das palavras exercita o alinhamento."""
        self.tr = os.path.join(self.cd, "transcricao.json")
        self.copy = os.path.join(self.cd, "copy.txt")
        _escrever(self.tr, json.dumps(_transcricao(palavras), ensure_ascii=False))
        _escrever(self.copy, u" ".join(copy or palavras) + u"\n")

    def ajustes(self, lista, nome="ajustes.json"):
        p = os.path.join(self.cd, nome)
        _escrever(p, json.dumps({"ajustes": lista}, ensure_ascii=False))
        return p

    def gerar(self, *extra, **kw):
        u"""Roda o main() no processo, para alcancar tambem os modos que nao estao no menu do operador."""
        saida = os.path.join(self.cd, kw.pop("saida", "legendas.ass"))
        argv = ["gerar_legendas.py", self.tr, self.copy, saida] + list(extra)
        guardado = sys.argv, sys.stdout, sys.stderr
        sys.argv, sys.stdout, sys.stderr = argv, io.StringIO(), io.StringIO()
        try:
            MOD.main()
            err = sys.stderr.getvalue()
        finally:
            sys.argv, sys.stdout, sys.stderr = guardado
        with io.open(saida, encoding="utf-8-sig") as f:
            return f.read(), err

    def dialogos(self, texto):
        return [l for l in texto.replace("\r\n", "\n").split("\n") if l.startswith("Dialogue:")]

    def md5(self, nome="legendas.ass"):
        u"""O md5 do .ass com o fim de linha NORMALIZADO.

        Sem normalizar, o mesmo gerador da md5 diferente no Windows e no Linux -- o Python escreve
        `\r\n` em modo texto num e `\n` no outro -- e o valor de ouro passa a medir a
        plataforma em vez do gerador. Foi assim que estes dois testes ficaram verdes aqui e
        vermelhos no Ubuntu, fazendo o portao comparativo acusar regressao onde nao ha. O que eles
        provam (o gerador e idempotente, e o .ass nao muda sem ajuste) sobrevive inteiro."""
        with open(os.path.join(self.cd, nome), "rb") as f:
            bruto = f.read()
        return hashlib.md5(bruto.replace(b"\r\n", b"\n")).hexdigest()


class SemAjuste(Base):

    def test_sem_ajuste_o_ass_e_byte_a_byte_o_de_hoje(self):
        u"""A trava de compatibilidade: sem ajuste o arquivo nao muda um byte."""
        for estilo, ouro in sorted(OURO.items()):
            self.gerar("--chaves", "cinco", "--estilo", estilo)
            self.assertEqual(self.md5(), ouro, u"o .ass do modelo %s mudou sem ajuste nenhum" % estilo)

    def test_arquivo_de_ajustes_vazio_e_o_mesmo_byte_a_byte(self):
        aj = self.ajustes([])
        self.gerar("--chaves", "cinco", "--ajustes", aj)
        self.assertEqual(self.md5(), OURO["padrao"])

    def test_duas_geracoes_seguidas_dao_o_mesmo_md5(self):
        aj = self.ajustes([{"palavra": 4, "texto": "cinco", "cor": "#FF2200", "tamanho": 130}])
        self.gerar("--chaves", "cinco", "--ajustes", aj)
        um = self.md5()
        self.gerar("--chaves", "cinco", "--ajustes", aj)
        self.assertEqual(self.md5(), um)


class PorPalavra(Base):

    def test_uma_palavra_com_cor_propria_sai_com_a_cor_propria(self):
        aj = self.ajustes([{"palavra": 3, "texto": "cuatro", "cor": "#FF2200"}])
        ass, _ = self.gerar("--ajustes", aj)
        # #FF2200 -> &H000022FF& (o .ass guarda BBGGRR)
        self.assertIn(u"{\\c&H000022FF&}CUATRO{\\r}", self.dialogos(ass)[1])

    def test_uma_palavra_com_tamanho_proprio_sai_com_o_tamanho_proprio(self):
        aj = self.ajustes([{"palavra": 3, "texto": "cuatro", "tamanho": 130}])
        ass, _ = self.gerar("--ajustes", aj)
        # o modelo padrao tem fonte 82: 130% e 107
        self.assertIn(u"{\\fs107}CUATRO{\\r}", self.dialogos(ass)[1])

    def test_o_tratamento_de_uma_palavra_nao_vaza_para_as_vizinhas(self):
        aj = self.ajustes([{"palavra": 3, "texto": "cuatro", "cor": "#FF2200", "negrito": True}])
        ass, _ = self.gerar("--chaves", "cinco", "--ajustes", aj)
        linha = self.dialogos(ass)[1]
        self.assertTrue(linha.endswith(u"{\\c&H000022FF&\\b1}CUATRO{\\r} {\\c&H00E8F000&}CINCO{\\r}\\NSEIS"), linha)
        # os outros blocos saem intactos
        self.assertTrue(self.dialogos(ass)[0].endswith(u"}UNO DOS TRES"))
        self.assertTrue(self.dialogos(ass)[2].endswith(u"}SIETE OCHO\\NNUEVE"))

    def test_tratamento_proprio_vence_a_lista_de_chaves(self):
        u"""A palavra esta nas chaves E tem tratamento proprio: o proprio vence, porque e a excecao
        que o operador escreveu para AQUELA palavra, enquanto a chave e regra para todas. A palavra
        deixa de receber a cor de chave e nenhuma outra do bloco herda o destaque."""
        aj = self.ajustes([{"palavra": 4, "texto": "cinco", "cor": "#FF2200"}])
        ass, _ = self.gerar("--chaves", "cinco", "--ajustes", aj)
        linha = self.dialogos(ass)[1]
        self.assertIn(u"{\\c&H000022FF&}CINCO{\\r}", linha)
        self.assertNotIn(u"&H00E8F000&", linha)

    def test_dois_ajustes_na_mesma_palavra_o_ultimo_vence_campo_a_campo(self):
        aj = self.ajustes([{"palavra": 3, "texto": "cuatro", "cor": "#FF2200", "tamanho": 130},
                           {"palavra": 3, "texto": "cuatro", "cor": "#00AAFF"}])
        ass, _ = self.gerar("--ajustes", aj)
        linha = self.dialogos(ass)[1]
        self.assertIn(u"{\\c&H00FFAA00&\\fs107}CUATRO{\\r}", linha)
        self.assertNotIn(u"&H000022FF&", linha)

    def test_a_ancora_e_o_indice_da_transcricao_e_nao_o_texto_repetido(self):
        u"""Palavra repetida: so a ocorrencia ancorada muda."""
        self.criativo(u"uno dos uno dos uno dos".split())
        aj = self.ajustes([{"palavra": 4, "texto": "uno", "cor": "#FF2200"}])
        ass, _ = self.gerar("--ajustes", aj)
        ds = self.dialogos(ass)
        self.assertNotIn(u"&H000022FF&", ds[0])
        self.assertIn(u"{\\c&H000022FF&}UNO{\\r}", ds[1])


class Bloco(Base):

    def test_ajuste_de_texto_de_um_bloco_aparece_no_ass(self):
        aj = self.ajustes([{"palavra": 0, "texto": "uno", "bloco": {"texto": u"uno dois tres"}}])
        ass, _ = self.gerar("--ajustes", aj)
        self.assertTrue(self.dialogos(ass)[0].endswith(u"}UNO DOIS TRES"))

    def test_ajuste_de_texto_com_outra_contagem_de_palavras_reparte_o_intervalo(self):
        u"""Sem palavra para casar, o tratamento por palavra daquele bloco cai fora, com AVISO."""
        aj = self.ajustes([{"palavra": 0, "texto": "uno", "bloco": {"texto": u"uno dois"}},
                           {"palavra": 1, "texto": "dos", "cor": "#FF2200"}])
        ass, err = self.gerar("--ajustes", aj)
        linha = self.dialogos(ass)[0]
        self.assertTrue(linha.endswith(u"}UNO DOIS"), linha)
        self.assertIn(u"0:00:00.00,0:00:01.50", linha)
        self.assertNotIn(u"&H000022FF&", ass)
        self.assertIn(u"AVISO", err)

    def test_ajuste_de_tempo_de_um_bloco_aparece_no_ass(self):
        aj = self.ajustes([{"palavra": 0, "texto": "uno", "bloco": {"t": 0.2, "dur": 1.0}}])
        ass, _ = self.gerar("--ajustes", aj)
        self.assertIn(u"Dialogue: 0,0:00:00.20,0:00:01.20,", self.dialogos(ass)[0])
        # o bloco seguinte nao se move
        self.assertIn(u"Dialogue: 0,0:00:01.50,0:00:03.00,", self.dialogos(ass)[1])

    def test_ajuste_de_tempo_aceita_fim_em_vez_de_dur(self):
        aj = self.ajustes([{"palavra": 0, "texto": "uno", "bloco": {"t": 0.1, "fim": 1.4}}])
        ass, _ = self.gerar("--ajustes", aj)
        self.assertIn(u"Dialogue: 0,0:00:00.10,0:00:01.40,", self.dialogos(ass)[0])

    def test_o_ajuste_de_bloco_segue_a_palavra_quando_o_fatiamento_muda(self):
        u"""Mesmo ajuste, dois fatiamentos: a palavra 7 cai no bloco 3 com 12 palavras e no bloco 2
        quando a copy junta duas; em nenhum dos dois o ajuste muda de bloco por conta propria."""
        aj = self.ajustes([{"palavra": 7, "texto": "ocho", "bloco": {"texto": u"a b c"}}])
        ass, _ = self.gerar("--ajustes", aj)
        self.assertTrue(self.dialogos(ass)[2].endswith(u"}A B C"))
        self.criativo(PALAVRAS, copy=u"uno dostres cuatro cinco seis siete ocho nueve diez once doce".split())
        ass, _ = self.gerar("--ajustes", aj)
        alvo = [i for i, l in enumerate(self.dialogos(ass)) if l.endswith(u"}A B C")]
        self.assertEqual(len(alvo), 1, self.dialogos(ass))


class Corte(Base):

    def test_ajuste_de_palavra_removida_por_um_corte_vira_aviso(self):
        u"""O corte por palavra tirou 'cinco' do eixo: o ajuste nao e aplicado e sai AVISO. Nem
        sumir calado (o operador perderia o conserto sem saber) nem andar para a vizinha pelo
        indice (pintaria a palavra errada)."""
        aj = self.ajustes([{"palavra": 4, "texto": "cinco", "cor": "#FF2200"}])
        self.criativo([p for p in PALAVRAS if p != "cinco"])
        ass, err = self.gerar("--ajustes", aj)
        self.assertNotIn(u"&H000022FF&", ass)
        self.assertIn(u"AVISO", err)
        self.assertIn(u"cinco", err)

    def test_ajuste_de_palavra_que_o_corte_deslocou_segue_a_palavra(self):
        u"""O corte tirou 'dos', antes dela: 'cinco' passou do indice 4 ao 3. A grafia reancora."""
        aj = self.ajustes([{"palavra": 4, "texto": "cinco", "cor": "#FF2200"}])
        self.criativo([p for p in PALAVRAS if p != "dos"])
        ass, err = self.gerar("--ajustes", aj)
        self.assertIn(u"{\\c&H000022FF&}CINCO{\\r}", ass)
        self.assertIn(u"AVISO", err)

    def test_indice_de_palavra_que_nao_existe_nao_derruba_a_geracao(self):
        aj = self.ajustes([{"palavra": 999, "texto": "inexistente", "cor": "#FF2200"},
                           {"palavra": -3, "cor": "#FF2200"},
                           {"texto": "cuatro", "cor": "#FF2200"},
                           {"palavra": 3, "texto": "cuatro", "tamanho": 130}])
        ass, err = self.gerar("--ajustes", aj)
        self.assertIn(u"{\\fs107}CUATRO{\\r}", ass)
        self.assertEqual(len(self.dialogos(ass)), 4)
        self.assertIn(u"AVISO", err)

    def test_arquivo_de_ajustes_que_nao_existe_ou_esta_quebrado_nao_derruba(self):
        quebrado = os.path.join(self.cd, "quebrado.json")
        _escrever(quebrado, u"{isto nao e json")
        for caminho in (os.path.join(self.cd, "nao-existe.json"), quebrado):
            ass, err = self.gerar("--chaves", "cinco", "--ajustes", caminho)
            self.assertEqual(self.md5(), OURO["padrao"])
            self.assertIn(u"AVISO", err)


class ModosPorPalavra(Base):
    u"""palavra, pop, marca e flash: uma linha por palavra falada.

    pop e flash existem no motor mas nao no menu do operador (ESTILOS tem 5 modelos escolhidos em
    19/09/2026), entao o teste registra um modelo de teste para cada um em vez de mexer no menu.
    """

    def setUp(self):
        Base.setUp(self)
        for modo in ("pop", "flash"):
            nome = "_teste_" + modo
            MOD.ESTILOS[nome] = dict(MOD.ESTILOS["palavra"], modo=modo, nome=u"só para o teste")
            self.addCleanup(MOD.ESTILOS.pop, nome, None)

    def test_os_modos_por_palavra_continuam_funcionando_com_ajuste(self):
        aj = self.ajustes([{"palavra": 3, "texto": "cuatro", "cor": "#FF2200"}])
        for estilo in ("palavra", "marca", "_teste_pop", "_teste_flash"):
            sem, _ = self.gerar("--chaves", "cinco", "--estilo", estilo, saida="sem-%s.ass" % estilo)
            com, err = self.gerar("--chaves", "cinco", "--estilo", estilo, "--ajustes", aj,
                                  saida="com-%s.ass" % estilo)
            self.assertEqual(len(self.dialogos(com)), len(self.dialogos(sem)),
                             u"o modo %s mudou de numero de linhas" % estilo)
            self.assertIn(u"&H000022FF&", com, u"o modo %s perdeu o tratamento da palavra" % estilo)
            self.assertNotIn(u"AVISO", err)
        # a palavra tratada e a atual no modo marca: as duas tags saem, e a propria por ultimo
        com, _ = self.gerar("--estilo", "marca", "--ajustes", aj, saida="com-marca.ass")
        linha = [l for l in self.dialogos(com) if u"&H000022FF&" in l][0]
        self.assertLess(linha.index(u"\\bord14"), linha.index(u"&H000022FF&"), linha)

    def test_ajuste_de_tempo_no_modo_por_palavra_cabe_dentro_do_bloco(self):
        aj = self.ajustes([{"palavra": 0, "texto": "uno", "bloco": {"t": 0.2, "fim": 1.2}}])
        ass, _ = self.gerar("--estilo", "palavra", "--ajustes", aj)
        ds = [l for l in self.dialogos(ass) if l.startswith("Dialogue: 0,0:00:0")][:3]
        self.assertIn(u"Dialogue: 0,0:00:00.20,", ds[0])
        self.assertIn(u",0:00:01.20,", ds[2])


if __name__ == "__main__":
    unittest.main()
