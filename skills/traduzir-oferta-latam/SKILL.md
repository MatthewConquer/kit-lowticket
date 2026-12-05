---
name: traduzir-oferta-latam
description: Traduz uma página de vendas (index.html pronto) do português para espanhol latino-americano adaptado ao público, sem tocar em HTML, CSS, scripts ou links. Use quando o usuário disser "traduz essa página para espanhol", "versão LATAM", "página em espanhol", "vamos rodar no México/Colômbia", "traduzir a oferta", ou entregar uma pasta de landing para virar ES. Não é tradução literal - é a copy reescrita como um nativo escreveria, com o jargão do nicho, moeda e referências locais trocadas, e uma lista de risco automática no fim.
---

# Traduzir Oferta para o LATAM

Uma passagem só. O que faz a página funcionar em espanhol não é pesquisa prévia, é três instruções
bem dadas ao traduzir e uma lista do que sempre muda. Validado em 12/09/2026 em duas páginas de
entregável visual, as duas para o México e com preço em USD.

## As três instruções que valem a tradução

1. **Tom natural.** Escreva como um redator de anúncio nativo escreveria, não como quem traduz. Se a
   frase em espanhol só existe porque a frase em português existia, reescreva.
2. **Termo que o nativo usa.** "computadora" e não "ordenador"; "celular" e não "móvil"; "bajar de
   peso" e não "adelgazar" no México. Na dúvida entre dois termos, o mais usado na região inteira.
3. **Jargão do nicho como a área fala.** "ventana de poda", "chupón", "injerto", "cédula
   profesional". O termo técnico é o que o profissional daquela área reconhece na hora.

Mais o país de referência, que calibra tuteo, moeda e as poucas palavras que marcam a página como
local (`references/paises.md`).

## Fluxo

```
1. python scripts/extrair.py <pasta-pt>/index.html <pasta-es>/pt-es.json
       -> JSON {segmento PT: ""} com todo texto visível: nós de texto, alt, title, meta, <title>

2. Preencher o JSON (é aqui que a tradução acontece)
       - as três instruções acima + país de referência
       - glossário em references/glossario-es.md: usar o termo já decidido, e acrescentar os novos
       - a lista "o que sempre muda" abaixo
       - sem travessão (regra da casa: vírgula, dois-pontos ou parênteses)

3. python scripts/aplicar.py <pasta-pt> <pasta-es> <pasta-es>/pt-es.json [es-MX] [--numeros-iguais]
       -> recria <pasta-es> a partir da PT, substitui os segmentos, troca lang=, e imprime:
          chaves não encontradas, tamanho do H1, a LISTA DE RISCO (tem que dar 0) e os
          NÚMEROS DIFERENTES DO PT, segmento a segmento.
          O script termina sempre com sucesso: a lista é para você ler, não para bloquear.

4. Servir PT e ES lado a lado em localhost e conferir em 390 px: botão ou título estourando,
   viúva em título (uma palavra sozinha na última linha: encurte a frase).

5. LEIA-ME-ES.txt na pasta -es: decisões (país, moeda, âncoras), glossário do nicho, imagens em PT a
   regerar, pendências antes de publicar. O aplicar.py preserva esse arquivo e o pt-es.json.
```

O JSON é a fonte de verdade: para corrigir uma frase depois, edite o JSON e rode o passo 3 de novo.

## O que sempre muda, e o prompt não pega sozinho

| Item | O que fazer |
|---|---|
| Moeda e preço | Nunca traduzir R$. Preço em USD (padrão LATAM) ou na moeda do país, com decimal por ponto no México. O ticket é decisão do usuário; as âncoras "de … por" são propostas e ficam marcadas para aprovação. |
| Parcelamento | "3x de R$…" não tem equivalente: vira "Pago único, en la moneda de tu país" até o gateway definir. |
| Credencial | o conselho de classe da área (CRM, CRO, CREA...), ISBN da CBL: trocar pelo equivalente do país ("cédula profesional vigente" no México) ou generalizar. |
| Rodapé legal | Lei 9.610/98 e Código Penal brasileiro viram texto genérico de direitos autorais. |
| Números brasileiros | calendário de provas, "P1/P2", cantina, preço de referência: trocar ou tirar. |
| Depoimentos | Nome brasileiro e print em português não passam. Marcar para regerar. |
| Imagens com texto | Carrossel do entregável, mockups, capas de bônus, antes/depois: listar no LEIA-ME para regerar quando o entregável estiver em espanhol. A página não pode prometer em espanhol e mostrar em português. |
| Headline | Espanhol cresce 15 a 20%. Conferir os 100 caracteres e a quebra no celular. |
| Objeção nova | "Isso é brasileiro?" Se a página cita Brasil, cidade ou conselho, tratar. |

## Lista de risco (aplicar.py)

Lista o que reprova a entrega: `R$` · travessão `—` · `vosotros` · palavra em português (você, não,
ção, também, agora, hoje…) · termo de Espanha (ordenador, móvil, coche) · lei brasileira (Lei, 9.610).
Mede o H1 e avisa chaves do JSON que não bateram com o HTML.

A trava é de leitura: o script **termina sempre com sucesso** e mostra a lista na tela. Quem decide
não publicar é você. (As skills irmãs de francês, inglês e português saem com erro; aqui não, para
não quebrar nada que já chame este `aplicar.py`.)

**Onde ela olha:** o corpo da página **mais** o conteúdo de `alt`, `title`, `placeholder` e
`aria-label`, mais o `<title>` e a meta description. Esses quatro últimos são justamente onde
"esqueci de traduzir" se esconde, porque não aparecem na tela — mas vão para a aba do navegador, para
o Google e para o preview do compartilhamento.

## Números diferentes do PT (aplicar.py)

Lista, segmento a segmento, todo número que mudou entre o PT e o ES. Lê as duas convenções
(`20.000`/`1,1` do PT e da Espanha, `20,000`/`1.1` do México), então o mesmo valor escrito na grafia
do país não acusa.

Quase toda linha dessa lista vai ser o **ticket mudando de propósito** (`R$ 47,00` → `US$ 15`) ou o
parcelamento sumindo — e isso está certo. O que você procura é a linha que não devia estar lá: prova
social, dose, quantidade de módulos e ano **não** mudam. `--numeros-iguais` acrescenta a lista à
contagem de riscos, para ela ficar mais visível depois que o ticket já estiver fechado.

Sem isso, `3.000 alunos` virando `4.000` passava calado: até 22/09/2026 a página não conferia número
nenhum (só os entregáveis conferiam).

## O que a skill NÃO garante, e como fechar a lacuna

A fluência e o jargão saem certos; a escolha entre dois termos regionais igualmente válidos
("rancho" ou "cuadra", "tablet" ou "tableta") é aposta calibrada no país de referência. O LEIA-ME
lista as 4 ou 5 palavras que mais marcam a página como local, para uma leitura de 15 minutos por um
nativo antes de subir tráfego. Se a página não converter, aí sim vale a pesquisa (Biblioteca da Meta
com keyword em espanhol, comentários de YouTube em espanhol, Trends com `--geo`), que fica fora
desta skill de propósito.

## Referências

- `references/glossario-es.md`: termos já decididos por nicho (cresce a cada página)
- `references/paises.md`: o que muda por país de referência
- `scripts/extrair.py`, `scripts/aplicar.py`
