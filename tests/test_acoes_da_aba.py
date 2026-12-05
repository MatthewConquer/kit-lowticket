# -*- coding: utf-8 -*-
u"""Todo botão da aba Criativos tem de estar ligado, nas duas pontas.

O caso que pediu isto: o botão "Escrever a copy" foi para a tela em 07/10/2026 e não executava nada.
O nome da ação precisa aparecer em DUAS listas de nomes dentro do painel.servidor, escritas a umas
500 linhas de distância uma da outra: a que deixa a ação entrar no bloco que a executa, e a que manda
o navegador de volta para a aba depois. A ação nova não entrou em nenhuma das duas. O resultado foi o
pior tipo de falha: o botão existe, o POST sai, `acao()` devolve None calada, e o operador é mandado
para `/concepcao/<id>`, a página de outra coisa.

Dezenas de testes passavam por cima disso porque testavam a função que a ação chama, nunca a ação.
Unidade verde sobre fio solto.

As duas listas viraram UMA, e este teste confere o invariante que importa: o que a tela oferece é o
que o servidor executa, e depois volta para a tela.
"""
import io
import json
import os
import re
import shutil
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from motor import config
from painel import servidor
from painel import tela_criativos as TC

COPY_MD = u"# a1\n\nfala do criativo do banco\n"

LINHA_DO_BANCO = {
    u"slug": u"a1", u"formato": u"cartilhas de poda", u"nicho": u"pomar",
    u"persona": u"podador", u"destino": u"pomar.exemplo.com", u"anunciante": u"Pomar",
    u"palavras": 140, u"narracao": u"copy", u"gancho": u"abre assim", u"volume": u"",
    u"momento": u"", u"promessa": u"p", u"oferta_chama": u"", u"preco_falado": False,
    u"onde": u"fontes",
}


class Base(unittest.TestCase):
    def setUp(self):
        # config.FILA_DIR e OFERTAS_DIR são constantes de módulo lidas no import, e o agentes.env já
        # injetou OFERTAS_DIR no ambiente antes de qualquer setdefault daqui: isolar pelo os.environ
        # não funciona. Este é o padrão da casa.
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR)
        config.OFERTAS_DIR = tempfile.mkdtemp()
        config.FILA_DIR = tempfile.mkdtemp()
        config.LOGS_DIR = tempfile.mkdtemp()
        self.addCleanup(self._devolver)
        self.id = u"constr-teste-aba"
        self.t = {u"id": self.id, u"oferta": u"CONSTRUCAO/teste-aba", u"fluxo": u"construir-oferta",
                  u"estado": u"concluido", u"passo": 0,
                  u"entrada": {u"titulo": u"Oferta de teste"}}
        with io.open(os.path.join(config.FILA_DIR, self.id + u".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(self.t, ensure_ascii=False))
        self.pasta = os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"teste-aba")
        os.makedirs(os.path.join(self.pasta, u"Criativos", u"takes"))
        with io.open(os.path.join(self.pasta, u"Criativos", u"takes", u"t1.mp4"), "wb") as f:
            f.write(b"video")

    def _devolver(self):
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = self._orig

    def com_banco(self):
        u"""Os dois bancos de estruturas onde o banco_criativos os procura, com um criativo cada."""
        from manutencao import banco_criativos as B
        for modo in (u"produto", u"storytelling"):
            raiz = B.banco(modo)
            os.makedirs(os.path.join(raiz, u"fontes", u"a1"))
            with io.open(os.path.join(raiz, u"indice.json"), "w", encoding="utf-8") as f:
                f.write(json.dumps([LINHA_DO_BANCO], ensure_ascii=False))
            with io.open(os.path.join(raiz, u"fontes", u"a1", u"copy.md"), "w", encoding="utf-8") as f:
                f.write(COPY_MD)


class TestFioLigado(Base):
    def test_toda_acao_oferecida_na_aba_esta_na_lista(self):
        u"""O invariante: o que a tela oferece, o servidor executa. Botão fora da lista é botão morto."""
        html = TC.tela(self.t)
        oferecidas = set(re.findall(r'name="acao"\s+value="([a-z_]+)"', html))
        self.assertTrue(oferecidas, u"a tela não ofereceu ação nenhuma: o teste não está vendo o form")
        fora = sorted(a for a in oferecidas if a not in servidor.ACOES_CRIATIVOS)
        self.assertEqual(fora, [], u"ações da aba que o servidor não executa: %s" % u", ".join(fora))

    def test_a_lista_e_uma_so(self):
        u"""Estavam duas, a 500 linhas de distância, e foi por isso que a ação nova ficou pela metade.
        Agora há a definição e os dois usos: o bloco que executa e o redirect que volta para a aba."""
        with io.open(servidor.__file__.replace(u".pyc", u".py"), encoding="utf-8") as f:
            fonte = f.read()
        self.assertEqual(fonte.count(u"ACOES_CRIATIVOS"), 3,
                         u"a lista deixou de ser usada nos dois lugares, ou voltou a ser escrita a mão")

    def test_escrever_copy_esta_ligada(self):
        self.assertIn(u"escrever_copy", servidor.ACOES_CRIATIVOS)


class TestEscreverCopy(Base):
    def form(self, **kw):
        base = {u"id": [self.id], u"acao": [u"escrever_copy"], u"modo_copy": [u"produto"],
                u"busca_formato": [u"nada que exista no banco"], u"busca_nicho": [u""],
                u"busca_persona": [u""], u"quantas": [u"3"]}
        base.update({k: [v] for k, v in kw.items()})
        return base

    def test_a_acao_executa_de_verdade(self):
        u"""Antes, acao() não reconhecia o nome e devolvia None calada: o POST saía e nada acontecia."""
        self.com_banco()
        f = self.form()
        servidor.acao(f)
        self.assertTrue(f.get(u"_aviso"), u"a ação não deixou mensagem nenhuma: ela não rodou")

    def test_banco_sem_nada_parecido_volta_para_a_aba_com_a_mensagem(self):
        u"""Não achar modelo não é erro de sistema, é resultado: a correção é nos três campos, que
        estão na aba. Devolver string aqui jogaria o operador numa página 400 sem caminho de volta."""
        self.com_banco()
        f = self.form()
        self.assertIsNone(servidor.acao(f), u"virou página de erro em vez de voltar para a aba")
        self.assertIn(u"banco", f[u"_aviso"][0].lower())

    def test_a_mensagem_diz_o_que_foi_buscado(self):
        u"""Sem ver o que entrou na busca o operador não sabe qual dos três campos corrigir."""
        self.com_banco()
        f = self.form()
        servidor.acao(f)
        self.assertIn(u"nada que exista no banco", f[u"_aviso"][0])

    def test_acha_modelo_e_enfileira(self):
        u"""O caminho feliz pelo fio inteiro: form do navegador, acao(), ticket na fila."""
        self.com_banco()
        f = self.form(busca_formato=u"cartilhas de poda", busca_nicho=u"pomar")
        self.assertIsNone(servidor.acao(f))
        fila = [x for x in os.listdir(config.FILA_DIR) if x.startswith(u"copy-")]
        self.assertEqual(len(fila), 1, u"a ação não deixou ticket na fila")
        with io.open(os.path.join(config.FILA_DIR, fila[0]), encoding="utf-8") as g:
            tk = json.load(g)
        self.assertEqual(tk[u"fluxo"], u"escrever-copy-criativo")
        self.assertIn(u"pomar.exemplo.com", f[u"_aviso"][0])

    def test_banco_que_nao_existe_e_mensagem_e_nao_traceback(self):
        u"""Sem o banco no disco (renomeado, não montado), a ação dava FileNotFoundError na cara do
        operador. É condição de instalação, não erro dele, mas tem de ser legível."""
        f = self.form()
        self.assertIsNone(servidor.acao(f))
        self.assertIn(u"banco", f[u"_aviso"][0].lower())

    def test_sem_take_a_mensagem_tambem_volta_para_a_aba(self):
        self.com_banco()
        shutil.rmtree(os.path.join(self.pasta, u"Criativos", u"takes"))
        f = self.form()
        self.assertIsNone(servidor.acao(f))
        self.assertIn(u"take", f[u"_aviso"][0].lower())

    def test_modo_manual_volta_para_a_aba(self):
        self.com_banco()
        f = self.form(modo_copy=u"manual")
        self.assertIsNone(servidor.acao(f))
        self.assertIn(u"manual", f[u"_aviso"][0].lower())


if __name__ == "__main__":
    unittest.main()
