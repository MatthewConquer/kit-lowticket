# Sincronização com o GitHub

> Lida antes do primeiro uso e depois de ingerir ou alterar um estilo.
> Texto movido do SKILL.md em 2026-12-04 (skill-pasta), sem alteração de conteúdo.

## Sincronização com o GitHub (vault compartilhado)

A skill sincroniza sozinha, sem o usuário pedir:

- **Antes de qualquer uso** (listar estilos, gerar prompt, ingerir): `python motor/sincronizar.py puxar`.
  Atualiza o motor e todos os cofres. Se houver alteração local não publicada, publica primeiro.
- **Depois de ingerir ou alterar um estilo** (pasta `estilos/{seu-cofre}/{nome}/` + linha no `INDEX.md`
  do seu cofre): `python motor/sincronizar.py publicar "ingere estilo {nome}"`. Commit e push na hora, em
  cada repositório que mudou. Num cofre em que você só tem leitura, o script avisa e deixa a alteração local.
- `python motor/sincronizar.py status` mostra o que está diferente do GitHub, repositório por repositório.
- `python motor/sincronizar.py entrar <url>` clona o cofre de outra pessoa em `estilos/{nome}/`;
  `python motor/sincronizar.py criar {nome} [url]` cria o seu.

Conflito só acontece se duas pessoas editarem o mesmo arquivo do motor ao mesmo tempo (cada uma tem o
próprio `INDEX.md`, então o catálogo não conflita): o script para, mostra o arquivo, resolve-se a mão e
publica de novo. Nunca `--force`. Sem internet, a skill funciona com a cópia local e publica na próxima vez.

Para um colaborador novo: `LEIA-ME-COLABORADOR.md`.
