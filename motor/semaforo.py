# -*- coding: utf-8 -*-
"""Semáforo entre processos por arquivos (logs/semaforos/<nome>/): no máximo n donos ao mesmo tempo.
Com fifo=True quem chegou primeiro leva a próxima vaga (ordem da fila), senão qualquer um pega a vaga que abrir.
Dono morto libera a vaga sozinho (o arquivo guarda o pid).

    with semaforo.Vaga("postos-codex", 5, fifo=True, dono="compl-04-x"): ...
"""
import io, os, time
from . import config

RAIZ = os.path.join(config.LOGS_DIR, "semaforos")


def _vivo(pid):
    try: os.kill(int(pid), 0); return True
    except Exception: return False


NOVO_DEMAIS = 60        # segundos: arquivo ilegível mais novo que isso é alguém escrevendo agora, não lixo


def _limpar_mortos(pasta):
    """Tira da pasta quem morreu. Arquivo ILEGÍVEL só sai depois de velho.

    Apagar ilegível na hora foi o que prendeu um agente por 13 horas em 30/09/2026: a senha dele foi
    apagada no instante entre criar o arquivo e escrever nele, e ele ficou esperando uma vez na fila
    que não existia mais. Hoje o registro é atômico e essa janela não existe, mas a regra fica: o
    ilegível novo é de quem está chegando, e só o ilegível velho é lixo (esse precisa sair, senão
    bloqueia a fila para sempre)."""
    for f in os.listdir(pasta):
        p = os.path.join(pasta, f)
        try:
            pid = io.open(p).read().split()[0]
            if not _vivo(pid): os.remove(p)
        except Exception:
            try:
                if time.time() - os.path.getmtime(p) > NOVO_DEMAIS: os.remove(p)
            except OSError:
                pass


class Vaga(object):
    def __init__(self, nome, n, fifo=False, dono="", espera=10):
        self.nome, self.n, self.fifo, self.dono, self.espera = nome, max(1, int(n)), fifo, dono, espera
        self.dir = os.path.join(RAIZ, nome); self.fila = os.path.join(self.dir, "fila"); self.lock = None; self.senha = None
        os.makedirs(self.fila, exist_ok=True)

    def _primeiro_da_fila(self):
        _limpar_mortos(self.fila)
        fs = sorted(os.listdir(self.fila))
        return fs[0] if fs else None

    def _registrar(self):
        """Entra na fila com nome e conteúdo de uma vez: o arquivo nunca aparece vazio para quem limpa.

        Antes era `io.open(...).write(...)`, que cria o arquivo vazio e só depois escreve. Quem
        estivesse limpando a fila nesse intervalo lia vazio e apagava a senha de quem acabara de
        chegar, e o dono esperava para sempre."""
        self.senha = "%017.6f-%d" % (time.time(), os.getpid())
        tmp = os.path.join(self.dir, ".senha-%d" % os.getpid())
        with io.open(tmp, "w") as f:
            f.write("%d %s" % (os.getpid(), self.dono))
        os.replace(tmp, os.path.join(self.fila, self.senha))

    def __enter__(self):
        if self.fifo:
            self._registrar()
        while True:
            # a senha pode sumir (limpeza alheia, pasta recriada): sem isto, a espera vira eterna,
            # porque o primeiro da fila nunca mais é igual a uma senha que não existe
            if self.fifo and not os.path.exists(os.path.join(self.fila, self.senha)):
                self._registrar()
            if not self.fifo or self._primeiro_da_fila() == self.senha:
                _limpar_mortos(self.dir)
                for i in range(self.n):
                    p = os.path.join(self.dir, "vaga-%d" % i)
                    try:
                        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, ("%d %s" % (os.getpid(), self.dono)).encode()); os.close(fd)
                        self.lock = p; break
                    except FileExistsError:
                        continue
                if self.lock: break
            time.sleep(self.espera)
        if self.senha:
            try: os.remove(os.path.join(self.fila, self.senha))
            except OSError: pass
        return self

    def __exit__(self, *a):
        for p in (self.lock, os.path.join(self.fila, self.senha) if self.senha else None):
            if p:
                try: os.remove(p)
                except OSError: pass


def ocupadas(nome):
    d = os.path.join(RAIZ, nome)
    if not os.path.isdir(d): return []
    _limpar_mortos(d)
    out = []
    for f in sorted(os.listdir(d)):
        if f.startswith("vaga-"):
            try:
                txt = io.open(os.path.join(d, f)).read(); out.append(txt.split(" ", 1)[1] if " " in txt else "")
            except Exception: pass
    return out


def esperando(nome):
    d = os.path.join(RAIZ, nome, "fila")
    if not os.path.isdir(d): return []
    _limpar_mortos(d)
    out = []
    for f in sorted(os.listdir(d)):
        try: out.append(io.open(os.path.join(d, f)).read().split(" ", 1)[1])
        except Exception: pass
    return out
