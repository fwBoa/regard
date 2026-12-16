# Charte — Regard

Le dépôt reprend la charte de [zamblezie.fr](https://zamblezie.fr) sans en inventer une
seconde. Un skill qui se présente avec une autre identité que son auteur brouille
les deux.

## Le nom

**Regard.** Un mot, pas de tiret, pas de suffixe. Il porte la règle du skill — on ne
valide pas un modèle en lisant son code, on le regarde — et il se lit sans effort
en anglais, où *regard* est l'attention qu'on porte à quelque chose.

- Dépôt : `fwBoa/regard`
- Dossier du skill : `regard` (le nom du dossier doit être le `name` du frontmatter)
- Commande : `npx skills add fwBoa/regard`
- Jamais : `Regard 3D`, `regard-3d`, `@regard`, `the-regard-skill`

## Couleurs

Le sarcelle porte l'identité, le vert terminal est un accent unique. Ces valeurs
sortent du portfolio ; ne pas les arrondir ni en dériver de nouvelles.

| Rôle | Hex | Usage |
| --- | --- | --- |
| Titres, liens, signe | `#2d6b6b` | H1, H2, liens, contour du cube |
| Corps de texte | `#457878` | Paragraphes (4,99:1 sur blanc) |
| Texte long | `#275e5e` | Blocs de citation, texte dense (7,37:1) |
| Texte secondaire | `#6b9e9e` | Légendes, métadonnées — décoratif uniquement |
| Surface | `#f0f5f5` | Fond de la face supérieure du cube, encadrés |
| Bordure | `#d0e0e0` | Séparateurs |
| Fond | `#ffffff` | Fond des images de projet |
| Accent terminal | `#00ff41` | La pupille du signe, et rien d'autre |

Règle : **un seul vert par composition.** Il marque le point où l'on regarde. S'il
apparaît deux fois, il ne marque plus rien.

## Typographie

| Usage | Police | Réglage |
| --- | --- | --- |
| Titrage, nom du skill | Syne | 700, interlettrage serré (−0,03 em) |
| Texte courant | Inter | 400, 16–18 px, interligne 1,6 |
| Code, chemins, commandes | JetBrains Mono | 400, 13–14 px |

Les trois polices sont déjà servies par le portfolio (`public/fonts`). Pour une
image ou une bannière, Syne en titrage et JetBrains Mono pour l'unique ligne de
commande. Pas de troisième famille, pas d'italique décoratif.

## Le signe

`media/mark.svg` — un cube isométrique blanc et sarcelle, dont la face supérieure
porte une pupille verte. Le cube dit « 3D », la pupille dit « regard ».

- Zone de respiration : au moins un quart de la hauteur du signe, sur les quatre côtés.
- Taille minimale : 16 px. En dessous, retirer la pupille et ne garder que le cube.
- Fonds autorisés : blanc, `#f0f5f5`. Pas de fond sombre — le sarcelle y perd son contraste.
- Interdits : déformer le cube, changer l'angle, colorer la pupille autrement qu'en `#00ff41`,
  ajouter une ombre portée, poser le signe sur une photographie.

## Images de projet

Les trois rendus (PIXO, FILTER 02, JD Studio) sont livrés en WebP, 1280–1400 px de
large, sur fond clair. Dans le README, ils sont alignés à 220 px de large, trois
colonnes, sans bordure ni ombre : c'est le rendu qui doit tenir l'attention, pas le cadre.

Toute nouvelle image ajoutée au dépôt suit la même règle : rendu brut, fond neutre,
aucune surimpression de texte.

## Écriture

- Anglais pour le README et le `SKILL.md`, avec une section française en fin de README.
- Pas d'emoji, pas d'exclamation, pas de superlatif. Des chiffres et des faits.
- Tutoiement interdit dans la documentation anglaise ; en français, adresse directe
  sans familiarité.
- Une phrase de promesse, puis des preuves. Jamais l'inverse.

## Conventions du README

1. En-tête centré : le signe, le nom en H1, la promesse en une ligne, les liens internes.
2. Une image de projet juste après l'introduction.
3. `### Quick start` avec la seule commande d'installation.
4. Le reste dans l'ordre : fonctionnement, contenu, prérequis, ce que le skill touche, limites.
5. Les avertissements passent par les admonitions GitHub (`> [!NOTE]`, `> [!IMPORTANT]`),
   une ou deux par document, jamais une par paragraphe.
6. Pas de section licence ni contribution : ce sont des fichiers, pas des paragraphes.
