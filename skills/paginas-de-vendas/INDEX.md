# Catálogo de Templates — o molde

Este arquivo é o **catálogo da sua biblioteca de páginas de vendas**: uma entrada por template,
sempre no mesmo formato, para o agente (ou você) escolher o modelo certo sem abrir o HTML de cada um.

O kit não vem com template nenhum preenchido aqui: os templates prontos ficam no **site público do
arsenal**, em `https://site-arsenal-three.vercel.app`. Baixe de lá o que for usar, ponha a pasta em
`templates/{nome}/` e escreva a entrada dele neste catálogo. Template que você mesmo criar entra do
mesmo jeito (fluxo 3 do `SKILL.md`).

A entrada abaixo é **fictícia** e existe só como molde. Apague-a, ou deixe-a no fim do arquivo, mas
não a trate como template disponível.

## As colunas de cada entrada

Cada template é uma seção `## N. {nome-da-pasta}` com uma tabela destes campos:

| Campo | O que escrever |
|---|---|
| **Produto** | o que a página vende, em uma linha (formato + volume: "+90 cartilhas", "162 páginas") |
| **Tipo** | low-ticket, dupla oferta, página de app, upsell… |
| **Preços** | o que cada plano cobra, do básico ao completo |
| **Idioma** | só quando não for português do Brasil |
| **Persona** | quem compra, em uma linha (idade, contexto, dor) |
| **Ângulo** | a ideia que a página vende (mecanismo, promessa, gancho) |
| **Paleta** | 3 ou 4 HEX dos fundos e do CTA |
| **Estrutura** | quantos blocos, quantos bônus, que componentes (carrossel, FAQ, countdown) |
| **Bônus** | quantos e como aparecem (badge, barra de valor, soma da âncora) |
| **Garantia** | o prazo escrito na página |
| **Tracking** | qual pixel a página carrega; o ID fica no HTML, nunca aqui |
| **Checkout** | qual gateway; os links e os IDs de oferta ficam no HTML, nunca aqui |
| **Status** | pronto para produção, ou o que falta (imagens, depoimentos, QA) |
| **Tamanho** | KB de HTML + KB de CSS, para saber o peso antes de copiar |
| **Pasta** | `templates/{nome}/` |

Depois da tabela, **uma frase "Use este template quando…"** dizendo o caso de uso ideal e as regras
críticas que não se quebram nesse template (ordem dos planos, cor reservada ao CTA, Tailwind
pré-compilado, quebra de linha do arquivo).

Regras do catálogo: nunca escreva aqui ID de pixel, ID de produto ou de oferta, link de checkout,
nem nome de pessoa que apareça como depoimento — isso é dado da sua operação e vive no HTML do
template, não num arquivo que você compartilha. O catálogo guarda só o que ajuda a **escolher**.

---

## 1. poda-fruteiras-pomar *(entrada de EXEMPLO — fictícia, não é um template do kit)*

| Campo | Valor |
|---|---|
| **Produto** | +90 Cartilhas de Poda de Fruteiras ilustradas, uma por espécie e época do ano |
| **Tipo** | Low-ticket, dupla oferta |
| **Preços** | Plano Básico R$ 19,90 · Plano Pomar (completo) R$ 29,90 |
| **Persona** | Dono de pomar de fundo de quintal, 35-65, poda no olho e perde safra por corte errado |
| **Ângulo** | O corte na hora errada tira a safra do ano seguinte: a cartilha diz onde e quando cortar |
| **Paleta** | Verde folha + creme + terracota + CTA âmbar (`#1F4D2E`, `#F4EEDC`, `#B4542A`, `#F2A23C`) |
| **Estrutura** | 14 blocos; carrossel A4 com 5 amostras; card "tudo que vem dentro" por espécie; FAQ de 9 perguntas |
| **Bônus** | 5, com barra de valor e soma abaixo da âncora do pacote |
| **Garantia** | 15 dias |
| **Tracking** | pixel declarado no `<head>` do HTML |
| **Checkout** | gateway configurado nos botões do HTML |
| **Status** | exemplo: não existe pasta para este template |
| **Tamanho** | ~70 KB HTML + 16 KB CSS |
| **Pasta** | `templates/poda-fruteiras-pomar/` *(não existe)* |

**Use este template quando**: a oferta é **material de consulta organizado por categoria** (uma ficha
por espécie, por sintoma, por ocasião) para uma persona que decide no olho e já errou antes. Regras
críticas do exemplo: o âmbar é exclusivo de CTA, o plano completo vem primeiro na seção de oferta, e
a soma dos bônus fica abaixo da âncora do pacote.

---

<!-- Próximos templates entram aqui, no mesmo formato. -->

## Como adicionar um novo template

1. Ponha a pasta em `templates/{nome}/` (do site do arsenal ou da sua própria landing).
2. Crie a seção `## N. {nome}` com a tabela completa dos campos acima.
3. Escreva a frase "Use este template quando…" e as regras críticas dele.
4. Mantenha uma ordem só no arquivo (mais recente sempre em cima, ou sempre embaixo).
