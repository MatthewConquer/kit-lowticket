# Entrar no vault (colaborador novo)

O vault tem duas partes:

- **Motor** (este repositório, `vault-motor`): a skill, o método, os scripts. Compartilhado: todo mundo lê e melhora.
- **Cofres de estilo** (`estilos/<nome>/`): um repositório privado POR PESSOA, com os estilos que ela ingeriu
  e o `INDEX.md` dela. Cada um vê o próprio cofre e os cofres a que recebeu acesso. O motor nunca versiona
  `estilos/`, então nada seu sobe para o repositório dos outros.

## 1. Instalar o motor

O motor já vem no kit: o `instalar.sh` linka `skills/entregaveis-vault` para
`~/.claude/skills/entregaveis-vault`. Só falta a dependência de imagem:

```
pip install pillow numpy
```

## 2. Criar o seu cofre

Crie um repositório **privado** e vazio no GitHub (por exemplo `vault-estilos-<seu-nome>`) e rode:

```
cd "%USERPROFILE%\.claude\skills\entregaveis-vault"
python motor/sincronizar.py criar <seu-nome> https://github.com/<seu-usuario>/vault-estilos-<seu-nome>.git
```

Isso cria `estilos/<seu-nome>/` com um `INDEX.md` vazio e faz o primeiro push. A partir daqui a skill
publica sozinha o que você ingerir (`python motor/sincronizar.py publicar "..."`).

## 3. Dar acesso ao seu cofre para quem deve ver os seus estilos

No GitHub: Settings → Collaborators → Add people → **Read** basta para a pessoa usar os seus estilos.
Quem você não adicionar não vê nada do seu cofre.

## 4. Entrar no cofre de outra pessoa (quando ela te der acesso)

```
python motor/sincronizar.py entrar https://github.com/<usuario>/vault-estilos-<nome>.git
```

Cai em `estilos/<nome>/`. `puxar` passa a atualizar esse cofre junto com o resto.

## Dia a dia

| Quando | Comando |
|---|---|
| Antes de usar qualquer estilo | `python motor/sincronizar.py puxar` (a skill faz sozinha) |
| Depois de ingerir ou alterar um estilo | `python motor/sincronizar.py publicar "ingere estilo <nome>"` |
| Ver o que está diferente do GitHub | `python motor/sincronizar.py status` |

Regras: cada pessoa edita só o próprio `INDEX.md`; o motor (SKILL.md, scripts) é de todos e qualquer
melhoria vai por `publicar` normal; nunca `--force`.
