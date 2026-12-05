---
name: paginas-de-vendas
description: Biblioteca de templates de páginas de vendas criadas pelo usuário. Use quando o usuário pedir para listar templates disponíveis, carregar um template específico para uma nova oferta, ou criar uma nova landing reaproveitando um modelo já validado. Cada template é uma landing pronta (HTML + CSS Tailwind compilado) que basta customizar — trocar cores, copy, imagens e links de checkout.
---

# Páginas de Vendas — Biblioteca de Templates

Esta é a **sua biblioteca** de templates de páginas de vendas. Cada template é uma landing já
validada em produção: basta personalizar (cores, copy, imagens, links) para usar em uma oferta nova.

O kit vem com a biblioteca **vazia** e com o `INDEX.md` servindo de molde do catálogo. Os templates
prontos ficam no site público do arsenal, em `https://site-arsenal-three.vercel.app`: baixe de lá a
pasta do template, ponha em `templates/{nome}/` e escreva a entrada dele no `INDEX.md`.

## Quando usar esta skill

Use quando o usuário pedir coisas como:
- "**quais templates de página de vendas eu tenho?**"
- "**lista os templates**"
- "**carrega o template X pra essa oferta**"
- "**quero usar a página da oferta de poda de fruteiras como base pra essa nova oferta**"
- "**duplica essa landing aqui**"
- "**criar nova landing baseada em alguma que já fiz**"

## Workflow padrão

### Fluxo 1 — Listar templates disponíveis

Quando o usuário perguntar quais templates existem:

1. Leia `INDEX.md` (catálogo resumido)
2. Apresente em formato de lista clara: nome, tipo de produto, persona, paleta predominante
3. Se o catálogo só tiver a entrada de exemplo, diga que a biblioteca está vazia e aponte o site
   público do arsenal (`https://site-arsenal-three.vercel.app`), de onde os templates prontos vêm
4. Pergunte qual ele quer usar

### Fluxo 2 — Carregar template

Quando o usuário escolher um template (ex: "carrega o poda-fruteiras-pomar"):

1. **Identifique a pasta de destino** — geralmente é `src/` do projeto atual (`cwd`). Se não existir, pergunte ou crie.
2. **Copie os arquivos** de `templates/{nome}/` pro destino:
   - `index.html`
   - `styles.css`
   - `input.css` (opcional, só se for recompilar Tailwind)
   - `tailwind.config.js` (opcional, só se for recompilar Tailwind)
3. **Leia o `INFO.md`** do template, quando ele existir — é onde ficam as decisões críticas, a
   paleta e as métricas. Template sem `INFO.md`: leia as regras críticas na entrada dele do
   `INDEX.md` e, no fim, escreva o `INFO.md` que faltava (fluxo 3)
4. **Confirme com o usuário** o que ele quer customizar:
   - Branding (cores)
   - Copy (headlines, bullets, descrições)
   - Imagens (mockups, fotos)
   - Bônus (quantidade e conteúdo)
   - Preços e links de checkout
   - Pixel de rastreio (ID novo do seu rastreador)
5. **Aplique as customizações** via Edit/Write

### Fluxo 3 — Adicionar novo template à biblioteca

Quando o usuário disser "salva essa landing como template" ou "adiciona X à biblioteca":

1. Crie `templates/{nome-do-template}/`
2. Copie os arquivos finais do projeto pra lá (`index.html`, `styles.css`, `input.css`, `tailwind.config.js`)
3. Crie um `INFO.md` documentando:
   - Sobre o produto / nicho / persona
   - Paleta de cores (HEX dos fundos principais)
   - Estrutura (quantos blocos, quantos bônus, quantos depoimentos)
   - Métricas de design (perf Lighthouse, LCP, CLS)
   - Decisões críticas que tomamos durante a criação
4. Atualize `INDEX.md` adicionando uma linha do novo template
5. Confirme com o usuário

## Estrutura da biblioteca

```
paginas-de-vendas/
├── SKILL.md            ← este arquivo (entrada)
├── INDEX.md            ← catálogo dos templates
└── templates/
    └── {nome}/         ← um por template
        ├── index.html
        ├── styles.css
        ├── input.css
        ├── tailwind.config.js
        └── INFO.md     ← descrição + decisões + métricas (escreva-o se o template vier sem)
```

## Regras

- **Nunca modifique os templates dentro de `templates/`** — eles são read-only. Para customizar, sempre copie pra fora primeiro.
- **Leia o `INFO.md`** do template antes de customizar, ou a entrada dele no `INDEX.md` se ele não
  tiver `INFO.md` — é lá que estão as regras críticas que não devem ser violadas (ex: "o âmbar é
  exclusivo de CTAs").
- **O pixel de rastreio fica sempre no `<head>`** — mover quebra o tracking.
- **Tailwind via CSS compilado**, nunca CDN — se o usuário pedir classe nova, recompile com `npx tailwindcss …`.
