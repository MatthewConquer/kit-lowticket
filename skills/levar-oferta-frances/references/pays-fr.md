# O que muda por país de referência

"Francês" não é um lugar só. O francês da página é o padrão escrito, calibrado num país âncora: é ele que
decide o tratamento, a moeda, o formato dos números, os regionalismos que reprovam e as 4 ou 5 palavras
que marcam a página como local. Padrão desta skill: **França** (`--pays FR`). O manifesto guarda a escolha.

| | França (padrão) | Québec | Bélgica | Suíça romanda |
|---|---|---|---|---|
| `lang` | fr-FR | fr-CA | fr-BE | fr-CH |
| Tratamento | **vous** em nicho profissional e saúde; *tu* só em lifestyle/jovem, e decidido por oferta | vous (o tu é mais comum que na França, mas não em copy profissional) | vous | vous |
| Moeda | EUR, `19,90 €` (símbolo depois, com espaço) | CAD, `19,90 $` (símbolo depois, com espaço; "dólar" sem adjetivo) | EUR, `19,90 €` | CHF, `19.90 CHF` (Suíça usa ponto decimal e apóstrofo no milhar: `20'000`) |
| Decimal / milhar | `1,1` / `20 000` (espaço) | `1,1` / `20 000` | `1,1` / `20 000` (ponto também circula) | `1.1` / `20'000` |
| Percentual | `20 %` (espaço) | `20 %` | `20 %` | `20 %` |
| Setenta / noventa | soixante-dix / quatre-vingt-dix | idem França | **septante / nonante** | **septante / nonante** (e *huitante* em Vaud) |
| Computador / celular | ordinateur / téléphone, smartphone, mobile | ordinateur / **cellulaire**, téléphone intelligent | ordinateur / GSM, smartphone | ordinateur / natel, smartphone |
| E-mail | e-mail, mail, courriel (raro) | **courriel** (obrigatório na prática) | e-mail | e-mail |
| Fim de semana | week-end | **fin de semaine** | week-end | week-end |
| Fazer compras | faire les courses / du shopping | **magasiner** | faire les courses | faire les commissions |
| Credencial de profissão regulamentada | inscription à un **ordre professionnel** (numéro d'ordre) | **permis d'exercice** do ordre | ordre professionnel | inscription cantonale |
| Autoridade agrícola e sanitária | ministère de l'Agriculture, DGAL, chambres d'agriculture | ACIA (federal), MAPAQ | AFSCA | OSAV |
| Guia técnico oficial | fiche technique, guide (chambre d'agriculture, INRAE) | fiche technique (MAPAQ) | fiche technique (CRA-W) | fiche technique (Agroscope) |
| Janela de poda | **fenêtre de taille** | période de taille | fenêtre de taille | période de taille |
| Checkout usual | CB (carte bancaire), PayPal, Apple Pay; parcelamento "3x sans frais" existe | carte de crédit, PayPal, **Interac** | Bancontact, carte | TWINT, carte |
| Lei de direitos autorais | Code de la propriété intellectuelle (L.122-4) | Loi sur le droit d'auteur (L.R.C. 1985, ch. C-42) | Code de droit économique, livre XI | LDA (loi sur le droit d'auteur) |
| Marca a página como local | "en France", "chez nous", €; evitar quebequismos | courriel, cellulaire, magasiner, fin de semaine, "présentement" | septante/nonante, GSM | septante/nonante, natel, CHF |

Os scripts escrevem os números na convenção da França (vírgula decimal, milhar com espaço) para os quatro
países; a conferência aceita `20 000`, `20.000` e `20000` como o mesmo valor. A grafia suíça (`20'000`,
`19.90`) fica como ajuste manual no `pt-fr.json` se um dia a oferta for só para a Suíça.

Regionalismo que **reprova** (lista de risco do `fr_comum.py`): para FR/BE/CH, os quebequismos
(courriel, magasiner, présentement, dispendieux, breuvage, cellulaire, fin de semaine, clavarder); para
QC, os anglicismos que o OQLF rejeita (week-end, e-mail/mail, parking, shopping, smartphone, sponsor,
challenge, coach). Não é juízo de valor: é o que denuncia a origem errada da página.

## Palavras com sentido diferente, calco do português ou tabu

- **gosses**: na França "crianças"; no Québec, "testículos". Usar "enfants".
- **foufoune**: no Québec "bumbum" (infantil); na França, sexo feminino. Não aparece em copy.
- **turlute, plotte, catin, chum, blonde**: regionais e ambíguos (catin = boneca em QC, prostituta na França). Fora de copy.
- **déjeuner / dîner / souper**: na França almoço é *déjeuner* e jantar é *dîner*; no Québec e na Bélgica, *dîner* é almoço e *souper* é jantar. Em copy, "le midi" e "le soir" evitam o problema.
- **char**: carro no Québec; tanque de guerra na França. "Voiture" vale nos dois.
- **réaliser**: "efetuar"/"executar"; o sentido "perceber" é anglicismo aceito só informalmente. "Se rendre compte".
- **éventuellement**: "possivelmente", nunca "no fim das contas" (esse é o falso amigo do português e do inglês).
- **actuellement**: "atualmente"; "na verdade" é *en fait*.
- **assister à**: "assistir a" (estar presente), não "ajudar" (*aider*).
- **prétendre**: "afirmar", não "pretender" (*avoir l'intention de*).
- **exquis**: "delicioso"; "esquisito" é *bizarre*.
- **costume**: terno; "costume" (hábito) é *habitude*.
- **poda de fruteira**: nunca *élagage* (isso é poda de árvore ornamental). É **taille**.
- **ramo-ladrão**: nunca *branche voleuse*. É **gourmand**.
- **formação / curso**: *formation* cobre os dois; *cours* é aula. "Cours en ligne" soa escola; "formation en ligne" soa profissional.
- **apostila**: *support de cours* ou *guide*; *polycopié* é universitário francês.
- **ficha**: *fiche* (ficha técnica, fiche pratique) é natural e muito usado.
- **card / flashcard**: *carte* ou *fiche*; "flashcards" existe e é entendido no mercado de formação (Anki, Quizlet) e pode ficar como nome de produto.
- **bônus**: *bonus* (masculino, sem acento, plural *bonus*). "Cadeau" quando é de fato um brinde.
- **garantia de N dias**: *garantie satisfait ou remboursé de N jours*; "garantie N jours" sozinho parece garantia de produto físico.
- **depoimento**: *témoignage*; *avis* é avaliação curta com estrelas.
- **colmeia**: *ruche*; a melgueira é a *hausse*. Não é falso amigo.
- **balança**: *balance* (de bancada); a de piso é *bascule*.
- **pomar**: *verger*; *jardin fruitier* é o doméstico pequeno.
- **fazenda**: *exploitation* (profissional), *ferme* (geral).
