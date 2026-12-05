# -*- coding: utf-8 -*-
"""O semáforo entre processos, e as duas formas de ele deixar um agente esperando para sempre.

Em 30/09/2026 o `compl-fr-NN-apicultura-latam` ficou 13 HORAS acordando de 10 em 10 segundos, lendo a
fila e voltando a dormir, esperando um posto do Codex que estava livre o tempo todo. O strace mostrou
o laço; a fila estava vazia, inclusive do pedido dele.

A causa: quem entra na fila cria o arquivo e só depois escreve o conteúdo.

    io.open(os.path.join(self.fila, self.senha), "w").write("%d %s" % (os.getpid(), self.dono))

Entre criar (vazio) e escrever existe uma janela. Quem estiver limpando a fila nesse instante lê um
arquivo vazio, cai na exceção e APAGA. E quem limpa não é raro: `ocupadas()` e `esperando()` também
limpam, e a tela de Contas do painel recarrega sozinha a cada 60 s.

Perdida a senha, `_primeiro_da_fila()` nunca mais é igual a ela e o dono espera até alguém matar o
processo. Duas travas, então: o registro não pode passar por um estado vazio, e sumir a senha não pode
virar espera eterna.
"""
import io, os, sys, tempfile, threading, time, unittest

os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import semaforo


class Base(unittest.TestCase):
    def setUp(self):
        semaforo.RAIZ = tempfile.mkdtemp()
        self.nome = "teste"
        self.dir = os.path.join(semaforo.RAIZ, self.nome)
        self.fila = os.path.join(self.dir, "fila")


class TestRegistro(Base):
    def test_o_arquivo_da_fila_nunca_aparece_vazio(self):
        """É a janela que apagava a senha de quem acabou de chegar."""
        v = semaforo.Vaga(self.nome, 1, fifo=True, dono="x")
        v._registrar()
        p = os.path.join(self.fila, v.senha)
        txt = io.open(p).read()
        self.assertTrue(txt.strip(), u"arquivo da fila ficou vazio")
        self.assertEqual(txt.split()[0], str(os.getpid()))
        self.assertIn("x", txt)


class TestLimpeza(Base):
    def escrever(self, nome, texto, idade=0):
        os.makedirs(self.fila, exist_ok=True)
        p = os.path.join(self.fila, nome)
        with io.open(p, "w") as f: f.write(texto)
        if idade: os.utime(p, (time.time() - idade, time.time() - idade))
        return p

    def test_dono_morto_sai_da_fila(self):
        p = self.escrever("a", u"999999 morto")      # pid que não existe
        semaforo._limpar_mortos(self.fila)
        self.assertFalse(os.path.exists(p))

    def test_dono_vivo_fica(self):
        p = self.escrever("b", u"%d vivo" % os.getpid())
        semaforo._limpar_mortos(self.fila)
        self.assertTrue(os.path.exists(p))

    def test_arquivo_recem_criado_e_ilegivel_nao_e_apagado(self):
        """O caso do defeito: alguém está escrevendo agora, não é lixo."""
        p = self.escrever("c", u"")
        semaforo._limpar_mortos(self.fila)
        self.assertTrue(os.path.exists(p), u"apagou a senha de quem estava chegando")

    def test_lixo_velho_sai(self):
        """Ilegível e parado há muito tempo é lixo de verdade: fica, bloquearia a fila."""
        p = self.escrever("d", u"", idade=600)
        semaforo._limpar_mortos(self.fila)
        self.assertFalse(os.path.exists(p))


class TestNaoEsperaParaSempre(Base):
    def pegar(self, v, saiu):
        with v:
            saiu.append(time.time())

    def test_senha_apagada_nao_vira_espera_eterna(self):
        """A regressão de 30/09: 13 horas presas. Com a senha sumida, tem que se reinscrever."""
        v = semaforo.Vaga(self.nome, 1, fifo=True, dono="x", espera=0.05)
        v._registrar()
        for f in os.listdir(self.fila): os.remove(os.path.join(self.fila, f))   # some a senha
        saiu = []
        th = threading.Thread(target=self.pegar, args=(v, saiu), daemon=True)
        th.start(); th.join(timeout=5)
        self.assertTrue(saiu, u"ficou esperando para sempre com a senha apagada")

    def test_o_teto_continua_valendo(self):
        a = semaforo.Vaga(self.nome, 1, fifo=True, dono="a", espera=0.05)
        with a:
            b = semaforo.Vaga(self.nome, 1, fifo=True, dono="b", espera=0.05)
            saiu = []
            th = threading.Thread(target=self.pegar, args=(b, saiu), daemon=True)
            th.start(); th.join(timeout=0.6)
            self.assertFalse(saiu, u"entrou com a única vaga ocupada")
        th.join(timeout=5)
        self.assertTrue(saiu, u"não entrou depois que a vaga abriu")

    def test_sem_fifo_nao_usa_fila(self):
        v = semaforo.Vaga(self.nome, 1, dono="x", espera=0.05)
        with v:
            self.assertEqual(os.listdir(self.fila), [])


if __name__ == "__main__":
    unittest.main()
