# -*- coding: utf-8 -*-
u"""A suíte roda na mesma máquina da produção, e cala o Telegram antes de qualquer import.

O `motor/config.py` lê o `~/agentes.env` no momento do import, então deixar o token fora do
ambiente do shell não protege nada: ele entra do mesmo jeito. Sem as duas linhas abaixo, qualquer
teste que chegue em `telegram.avisar`, direto ou passando por uma ação do painel, manda a mensagem
de verdade para o celular do dono. Foi o que aconteceu em 10/11/2026: a rodada da suíte despejou no
chat as mensagens de "Oferta X" e de "constr-x" e empurrou para cima a pergunta que um ticket
esperava.

O `carregar_env` usa `setdefault`, então a chave já presente, mesmo vazia, vence o arquivo. Isto
precisa acontecer aqui, no pacote, porque o pacote é importado antes dos módulos de teste em
qualquer forma do `python3 -m unittest` (discover, módulo, classe, método).

Guardado por `tests/test_sem_telegram_na_suite.py`.
"""
import os

os.environ["TELEGRAM_BOT_TOKEN"] = ""
os.environ["TELEGRAM_CHAT_ID"] = ""
