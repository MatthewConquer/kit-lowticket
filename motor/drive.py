# -*- coding: utf-8 -*-
"""Sincroniza a pasta da oferta para o Google Drive com rclone (remoto chamado "drive")."""
import os, shutil, subprocess
from . import config

_avisado = [False]


def _pode_escrever():
    """O token do rclone pode ter sido autorizado só para leitura (puxar takes do Drive): nesse caso não há o que sincronizar."""
    p = os.path.expanduser("~/.config/rclone/rclone.conf")
    try: return "drive.readonly" not in open(p).read()
    except Exception: return False


def sincronizar(oferta_dir):
    if not config.DRIVE_PASTA or not shutil.which("rclone") or not _pode_escrever():
        if not _avisado[0]:
            print(u"drive: rclone/DRIVE_PASTA ausente ou token só de leitura; saída fica só no servidor"); _avisado[0] = True
        return False
    dest = "drive:%s/%s" % (config.DRIVE_PASTA.strip("/"), os.path.basename(oferta_dir.rstrip("/")))
    p = subprocess.run(["rclone", "sync", oferta_dir, dest, "--exclude", ".git/**", "--exclude", "**/__pycache__/**",
                        "--exclude", "**/node_modules/**", "--exclude", "Criativos/takes/**", "--exclude", "**/_render/**", "--transfers", "4", "--retries", "1", "--low-level-retries", "3", "-q"], capture_output=True, text=True, timeout=3600)
    if p.returncode: print(u"drive: rclone falhou:", (p.stderr or p.stdout)[-500:])
    return p.returncode == 0
