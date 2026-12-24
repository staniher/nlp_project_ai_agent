# Assistant de l'UAC

Il répond aux étudiants d'après les pages publiques de l'Université de l'Assomption au Congo, avec un lien vers la source.

## Ce qui change par rapport à l'ancien chat

| Ancien | Nouveau |
| --- | --- |
| La dernière promotion demandée était gardée pour tous les visiteurs | Aucune mémoire partagée |
| L'IA répondait sans document, en secours | L'IA répond d'après des documents et cite sa source |
| Les mois abrégés (« Déc ») empêchaient le filtre « demain » | Dates lues correctement, à l'heure de Butembo |
| Toute page web pouvait appeler le service | Seul le site de l'UAC est autorisé |
| Pas de limite de questions | 8 par minute et par visiteur, 2 000 par jour (`MAX_MINUTE`, `MAX_JOUR`) |
| Les erreurs internes étaient affichées | Un message simple, le détail reste sur le serveur |

L'horaire et les annonces restent lus en direct sur le site, sans passer par l'IA.

## Mise en ligne

La commande de démarrage et les adresses ne changent pas. Le site n'a rien à modifier.

- `OPENAI_API_KEY` présente : l'IA d'OpenAI rédige les réponses (`OPENAI_MODEL`, par défaut `gpt-5.4-nano`).
- `ANTHROPIC_API_KEY` présente : Claude rédige les réponses, même si une clé OpenAI existe (`ANTHROPIC_PETIT`, par défaut `claude-haiku-5-5`, et `ANTHROPIC_GRAND`, par défaut `claude-sonnet-5-6`).
- Aucune clé : l'assistant recopie le passage officiel le plus proche, sans IA.

Questions hors de l'UAC (`noyau/general.py`) : l'IA répond avec une mention « à vérifier », et Claude peut chercher sur Internet (payant par recherche). `RECHERCHE_WEB=non` coupe la recherche, `MAX_GENERAL` limite ces questions (300 par jour). La situation d'une personne n'est jamais donnée.

Liaison avec le système de l'UAC (`noyau/systeme.py`) : `SYSTEME_URL` et `SYSTEME_CLE` donnent, en lecture seule, les frais et tranches à jour, le calendrier et l'avancement des cours. Un étudiant connecté à son portail peut demander son propre solde, l’avancement de son travail et l’état de sa carte. `/liaison` dit quelle base répond. Sans ces variables, l'assistant fonctionne avec ses documents.

`/health` indique le mode utilisé. Fixez un plafond de dépense chez le fournisseur.

**Revenir en arrière** : dans Render, redéployer la branche `ancien-chat`, ou annuler la fusion.

## Essayer

    pip install -r requirements.txt
    uvicorn app.main:app --reload      # http://127.0.0.1:8000
    pytest
    python evaluer.py                  # questions de contrôle

## Mettre à jour les documents

`corpus/` contient des résumés de pages publiques, avec leur année et leur source, à faire valider par chaque service.
`python importer_uac.py` prépare de nouvelles pages dans `a_valider/`. Relire, dater, déplacer dans `corpus/`, tester, publier.

Barème 2026-2027 : `noyau/frais.py`, à mettre à jour chaque année. À compléter en priorité : calendrier 2026-2027.
