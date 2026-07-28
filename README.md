# Suivi de la pose des bacs — Dakar

Application Streamlit qui affiche sur une carte les points relevés via le
formulaire KoboToolbox **"suivi_pose_bacs_dakar"**, avec un filtre par
commune dans la barre latérale et une infobulle (survol de la souris)
affichant le détail de chaque point.

## Installation

```bash
pip install -r requirements.txt
```

## Lancement

```bash
streamlit run app.py
```

## Connexion à KoboToolbox (fichier `.env`)

Les identifiants de connexion ne sont plus saisis dans l'interface : ils
sont lus depuis un fichier `.env` à la racine du projet.

1. Copiez `.env.example` en `.env` :
   ```bash
   cp .env.example .env
   ```
2. Renseignez les 3 variables dans `.env` :
   ```
   KOBO_SERVER_URL=https://kf.kobotoolbox.org
   KOBO_ASSET_UID=aXXXXXXXXXXXXXXXXXXXXXX
   KOBO_API_TOKEN=votre_token_api
   ```
   - **KOBO_SERVER_URL** : `https://kf.kobotoolbox.org` (ou
     `https://eu.kobotoolbox.org` selon votre organisation, ou l'URL de
     votre instance auto-hébergée).
   - **KOBO_ASSET_UID** : visible dans l'URL du formulaire sur Kobo, sous
     la forme `.../#/forms/aXXXXXXXXXXXXXXXXXXXXXX/`.
   - **KOBO_API_TOKEN** : à générer depuis Kobo dans
     *Compte → Paramètres du compte → Jetons de sécurité (API Token)*.
3. Le fichier `.env` est ignoré par git (voir `.gitignore`) — ne le
   partagez jamais publiquement, il contient un secret.

Au lancement, l'application charge automatiquement les données si le
`.env` est bien renseigné. Un bouton **"Charger / actualiser les
données"** dans la sidebar permet aussi de rafraîchir manuellement.

## Fonctionnalités

- **Carte interactive** (pydeck) : chaque bac posé est un point coloré
  selon son état (vert = neuf, orange = récupéré en bon état,
  rouge = récupéré usé). Survolez un point pour voir toutes ses
  informations (commune, quartier, adresse, date, type de lieu, état,
  nombre de bacs, superviseur, observations).
- **Filtre "Localisation"** dans la sidebar : sélection d'une ou plusieurs
  communes de Dakar.
- **Filtres additionnels** : état du bac, type de lieu.
- **Indicateurs clés** : nombre de points, total de bacs posés, communes
  couvertes, superviseurs actifs.
- **Tableau détaillé** de tous les points filtrés, exportable depuis
  l'interface Streamlit (bouton de téléchargement du tableau).

## Remarque

Le mapping des communes, types de lieux et états de bacs est basé sur la
feuille `choices` du formulaire XLSForm original
(`suivi_pose_bacs_dakar`). Si le formulaire évolue (nouvelles communes,
nouveaux champs), pensez à mettre à jour les dictionnaires `COMMUNES`,
`TYPE_LIEU` et `ETAT_BAC` en haut de `app.py`.
