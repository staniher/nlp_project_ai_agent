# Agent étudiant UAC — version hybride intelligente (règles + LLM)

Ce projet propose un agent conversationnel pour les étudiants de l'Université de l'Assomption au Congo.

La stratégie est **hybride** :
- les questions fréquentes sur les **horaires**, le **calendrier académique**, les **annonces** et les **examens** sont traitées par des **règles + outils de scraping**, sans coût LLM ;
- le LLM OpenAI n'est utilisé qu'en **secours** pour les questions ambiguës ou générales.

Ainsi, le coût reste **quasi nul** dans l'usage normal.

## 1. Fonctionnalités

- widget popup circulaire greffable en bas à droite ;
- backend FastAPI ;
- scraping UAC pour les horaires par promotion ;
- scraping du calendrier académique ;
- scraping des annonces UAC ;
- extraction des informations d'examens depuis le calendrier académique ;
- mémoire courte de session ;
- secours LLM optionnel pour les questions non couvertes par règles.

## 2. Sources UAC utilisées

- Horaires : `/horairecours`
- Calendrier académique : `/calendrieracademique`
- Annonces / actualités : pages `lecture?uacnews=...`
- Examens : extraits du calendrier académique

## 3. Architecture

1. Le widget envoie le message à `/api/chat`.
2. L'agent classe la demande par règles.
3. Si l'intention est claire, l'outil correspondant est appelé directement.
4. Si la question est ambiguë, le secours OpenAI peut être utilisé.
5. La réponse est renvoyée au widget.

## 4. Pourquoi cette version coûte peu

Dans un contexte universitaire, la majorité des questions ressemblent à :
- « Je suis en L3GI, quelle est mon activité de demain ? »
- « Montre-moi le calendrier académique »
- « Quelles sont les dernières annonces ? »
- « Y a-t-il des infos sur les examens ? »

Ces cas sont gérés **sans appel LLM**.

## 5. Lancement local

```bash
conda create -n uac_agent_hybrid python=3.10 -y
conda activate uac_agent_hybrid
cd uac_schedule_agent_hybrid
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Puis ouvrir :

```text
http://127.0.0.1:8000
```

## 6. Secours LLM optionnel

Le secours LLM est facultatif.

Si tu veux l'activer :

### Windows cmd / Anaconda Prompt

```bat
set OPENAI_API_KEY=""
set OPENAI_MODEL=gpt-5.4-nano
set USE_OPENAI_TOOL_CALLING=true
set USE_HYBRID_LLM_FALLBACK=true
uvicorn app.main:app --reload
```

### Sans OpenAI

Le projet fonctionne aussi sans clé API pour les usages métiers principaux.

## 7. Exemple d'intégration du widget

Ajoute simplement ce script dans le site cible :

```html
<script src="https://votre-backend/static/widget.js"></script>
```

## 8. Tests logiciels

Lancer les tests :

```bash
pytest
```

## 9. Limites actuelles

Ce projet est un **starter project pédagogique cohérent et fonctionnel**, mais pas encore un produit final industriel.

Limites actuelles :

- la classification repose surtout sur des règles simples ;
- la mémoire de conversation est minimale ;
- le parsing dépend de la structure actuelle du site UAC ;
- il n'y a pas encore de base vectorielle ni de RAG ;
- le secours LLM ne sert pas encore à faire du raisonnement multi-outils complexe.

## 10. Extensions possibles

Pour une version plus avancée, on peut ajouter :

- vraie mémoire conversationnelle persistante ;
- détection floue des promotions avec fautes de frappe ;
- journalisation ;
- authentification ;
- multi-outils enrichis (salles, résultats, règlements, PDF) ;
- RAG sur documents UAC ;
- tableau de bord admin.
