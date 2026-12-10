<p align="center">
  <img src="docs/img/logo_greentech.png" alt="GreenTech Solutions" width="300">
</p>

# Tableau de bord DPE neuf / ancien

Projet SEA Reporting du BUT Science des Données (2e année), IUT Lumière Lyon 2, décembre 2026.
Romain Beleza, Michael Borkhosh et Mohamed El Bouhali.

## Le projet

Dans le sujet, nous travaillons pour GreenTech Solutions, qui doit faire pour Enedis un état des lieux de la performance énergétique des logements en France. Nous avons utilisé les diagnostics de performance énergétique (DPE) publiés en open data par l'ADEME et construit un rapport Power BI de deux pages.

Le rapport sert à comparer les logements neufs et anciens, à comparer deux territoires (la France entière ou un département, face à un autre département) et à voir où se trouvent les passoires énergétiques (étiquettes F et G) et ce qui les explique : âge du bâtiment, isolation, chauffage.

## Liens

| Livrable | Lien |
|---|---|
| Rapport publié sur Power BI Online | [Dashboard_DPE](https://app.powerbi.com/groups/me/reports/704a24f8-133e-4ca4-a19b-cf6fc0664e95) (accès sur invitation, compte univ-lyon2) |
| Vidéo de présentation | [video/demo_dashboard_DPE.mp4](video/demo_dashboard_DPE.mp4) ou sur [YouTube](https://youtu.be/eoO4mw_aoQY) |
| Maquette | [docs/maquette_dashboard_DPE.pdf](docs/maquette_dashboard_DPE.pdf) |
| Documentation technique | [docs/doc_technique.pdf](docs/doc_technique.pdf) |
| Documentation fonctionnelle | [docs/doc_fonctionnelle.pdf](docs/doc_fonctionnelle.pdf) |
| Fichier Power BI | [Dashboard_DPE.pbix](Dashboard_DPE.pbix) |

## Aperçu

Page « Performance DPE », avec l'Aisne en zone A et le Rhône en zone B :

![Page Performance DPE](docs/img/page1_aisne_vs_rhone.png)

Page « Parc de logements » :

![Page Parc de logements](docs/img/page2_aisne_vs_rhone.png)

## Contenu du dépôt

```
Dashboard_DPE.pbix           le rapport Power BI
docs/                        documentations technique et fonctionnelle, maquette, images
scripts/prepare_dpe.py       nettoyage des données et création des tables du modèle
scripts/requirements.txt     bibliothèques Python nécessaires
video/                       vidéo de présentation du rapport
```

## Ce que nous avons fait

| Niveau | Demande du cahier des charges | État |
|---|---|---|
| Standard | Import des CSV, nettoyage (doublons, valeurs manquantes et aberrantes) | Fait, en Python avant Power BI à cause du volume (3,1 millions de lignes) |
| Standard | Mesures DAX, plusieurs types de visuels, filtres, navigation sur 2 pages | Fait |
| Standard | Publication sur Power BI Online | Fait |
| Intermédiaire | Modèle en étoile (une table de faits, 4 dimensions) | Fait |
| Intermédiaire | Mise en page soignée : charte graphique, logo, boutons de navigation | Fait |
| Intermédiaire | Carte interactive | Fait, carte en bulles par département |
| Intermédiaire | Segment hiérarchique région / département | Partiel : la hiérarchie existe dans le modèle mais les segments choisissent un département |
| Expert | Comparaison de deux zones | Fait, zone A et zone B sur tous les visuels |
| Expert | Rôles de sécurité (RLS) | Fait : Admin, un rôle dynamique par e-mail et deux rôles par région |
| Expert | Optimisation avec l'Analyseur de performances | Fait : visuel le plus lent passé de 1,6 s à 0,9 s |

## Données et limites

Les données viennent de l'ADEME : DPE des logements depuis juillet 2021. Après nettoyage il reste 3 100 115 DPE, dont 1 486 497 dans le neuf (base complète) et 1 613 618 dans l'ancien. Pour l'ancien nous avons pris un échantillon aléatoire de 10 % car le fichier complet était trop lourd. C'est pour ça que le rapport compare des pourcentages, des moyennes et des médianes, et jamais des nombres de logements.

Il faut aussi garder en tête que ce sont des DPE réalisés (vente, location, construction) et pas tout le parc de logements, et que les coûts et consommations sont des estimations du DPE, pas des factures. Environ 6 % des DPE n'ont pas de commune reconnue : ils sont rattachés à leur département.

## Mettre à jour les données

Les CSV ne sont pas dans le dépôt : la table de faits fait environ 500 Mo, au-dessus de la limite de GitHub.

1. Télécharger les deux jeux de données sur data.ademe.fr :
   [logements neufs](https://data.ademe.fr/datasets/dpe02neuf) (export complet) et
   [logements existants](https://data.ademe.fr/datasets/dpe03existant) (échantillon de 10 % avec le filtre `_rand ≤ 99999`).
   Il faut exporter les mêmes 25 colonnes dans les deux fichiers : `numero_dpe`, `numero_dpe_remplace`, `date_etablissement_dpe`, `etiquette_dpe`, `etiquette_ges`, `type_batiment`, `periode_construction`, `annee_construction`, `surface_habitable_logement`, `conso_5_usages_par_m2_ep`, `conso_5_usages_ep`, `emission_ges_5_usages par_m2`, `cout_total_5_usages`, `cout_chauffage`, `type_energie_principale_chauffage`, `type_installation_chauffage`, `qualite_isolation_enveloppe`, `zone_climatique`, `code_insee_ban`, `nom_commune_ban`, `code_postal_ban`, `code_departement_ban`, `code_region_ban`, `_geopoint`, `code_postal_brut`.
2. Installer pandas et numpy (`pip install -r scripts/requirements.txt`) puis lancer :
   ```
   python scripts/prepare_dpe.py --neuf dpe02neuf.csv --ancien dpe03existant.csv --out data
   ```
   Le script prend environ 3 minutes et écrit les CSV et un rapport qualité dans `data/`.
3. Ouvrir `Dashboard_DPE.pbix`, faire pointer le paramètre `DossierData` vers le dossier `data` (Transformer les données) puis actualiser.

## Équipe

| Membre | Rôle |
|---|---|
| Romain Beleza | préparation et qualité des données, création du tableau de bord Power BI, rédaction des documentations, rédaction du cahier des charges |
| Michael Borkhosh | création de la vidéo, rédaction du cahier des charges |
| Mohamed El Bouhali | création de la vidéo, rédaction du cahier des charges |

Outils : Power BI Desktop, Python (pandas), GitHub Desktop.
