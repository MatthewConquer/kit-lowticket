# Prova de que o kit sobe num Ubuntu limpo, igual ao da VPS, sem comprar VPS.
#
# A suíte do kit é de Linux: rodada no Windows ela nasce vermelha (yt-dlp, ffmpeg, rclone, caminhos
# POSIX), e esse vermelho não diz nada sobre o kit. Aqui ela roda no sistema de verdade.
#
#   docker build -f conferencia/Dockerfile -t kit-lowticket-prova .
#   docker run --rm kit-lowticket-prova
#
# O container não acessa conta nenhuma, não loga no Claude nem no Codex e não toca a Biblioteca de
# Anúncios: prova a INSTALAÇÃO e a SUÍTE, não a operação, que depende de assinatura.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1

# O mesmo que o INSTALAR.md manda ter na VPS, menos o que depende de login.
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 python3-venv ca-certificates git curl ffmpeg rclone \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -s /bin/bash agentes
WORKDIR /home/agentes/agentes
COPY --chown=agentes:agentes . .
USER agentes

# HOME e TMPDIR do usuário de serviço, como no servidor.
ENV HOME=/home/agentes

CMD ["bash", "conferencia/provar.sh"]
