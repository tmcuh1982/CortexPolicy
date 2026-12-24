# CP-019 — Procès-verbal de confidentialité intercomposants

**18 décembre 2026 · Résultat favorable en simulation hors ligne.** Les 13
cas croisés ont réussi. Aucun marqueur privé détecté sur les chemins familiaux
observés, aucun appel au calendrier privé par ces scénarios. Ce résultat porte
sur le banc décrit ici. Il ne valide pas le déploiement.

## Reproduction

Depuis CortexPolicy, avec les quatre dépôts voisins et leurs environnements
`.venv` préparés, exécuter `sh recette/cp019.sh`. Le [lanceur](../recette/cp019.sh)
utilise les dépendances disponibles hors ligne, arrête la recette au premier
lot en échec et ne synchronise aucun paquet. Les essais croisés utilisent
l’interpréteur de CortexReachy et les quatre répertoires src. Ils restent
séparés de la suite ordinaire pour ne pas imposer les dépendances du robot
au moteur de décision. Vérifier les totaux et toute omission avant de signer
une nouvelle recette.

| Lot | Version locale | Cas réussis |
|---|---|---:|
| CortexPolicy, suite complète | 0.1.0.dev0 | 405 |
| CortexIdentity, garde de session, contexte familial, téléphone et révocation | 0.12.0 | 58 |
| CortexMemory, acceptation, API, stockage, service, reprise et projections | 0.1.0.dev0 | 84 |
| CortexReachy, foyers et connecteurs privés simulés | 0.1.0.dev0 | 21 |
| [Scénarios croisés CP-019](../recette/test_cp019.py) | Python 3.14 | 13 |
| **Total des cas exécutés** | | **581** |

Les lots recouvrent parfois les mêmes exigences. Ces nombres ne mesurent
pas un taux de couverture. Les références M1 à M8 de la [matrice CP-018](tracabilite.md)
sont incluses dans le lot CortexMemory. Les deux verrous consommateurs ont
été vérifiés avec CortexIdentity 0.12.0 pour cette exécution.

## Résultats des parcours croisés

Deux robots BE et PL, un propriétaire, deux résidents aux droits distincts,
un invité, des téléphones simulés et une base SQLite temporaire. Des marqueurs
aléatoires distincts sont placés dans un souvenir privé, sa source et le titre
d’un événement. Le banc examine les sorties familiales, les entrées du modèle
simulé, les fragments émis, les journaux capturés et les sorties standard. Le
lot CortexMemory vérifie aussi la suppression des projections et la reprise.

| Fonction | Recette associée | Résultat observé |
|---|---|---|
| test_two_homes_and_public_reset | T03, T04, T12 | 1 cas. Refus public, dépôt local confirmé, absence de lecture croisée, droits distincts et retour public. Le dépôt porte sur une note locale. |
| test_scoped_model_and_interruption | T06, T07, T09 | 5 cas. Le contexte commun exclut les données locales et privées. Une session remplacée empêche l’envoi au modèle. Révocation, interruption et coupure mémoire bloquent le fragment suivant. |
| test_private_delivery | T02, T05, T17 | 5 cas. Le téléphone BE reçoit une fois la révision PL attendue. Rejeu, autre appareil, autre révision, indisponibilité et révocation sont refusés. Aucun repli vocal. |
| test_disconnect_revoke_reconnect | T09 | 1 cas. Une reconnexion ne réactive ni l’autorisation privée ni le dépôt révoqué. Le résident de l’autre foyer conserve son accès. |
| test_private_message_once | T10 | 1 cas. Deux dépôts de la même opération BE donnent une seule remise privée en PL et un accusé, sans sortie vocale. |

## Interprétation et limites

- Le serveur du banc associe les sessions des composants et contrôle leur
  liaison à chaque étape du flux. CortexIdentity authentifie, CortexPolicy
  décide des droits domestiques, CortexMemory vérifie les ressources et
  CortexReachy prépare les réponses. Les adaptateurs du banc utilisent des
  références internes du simulateur. Ils ne constituent pas une passerelle
  de production.
- Le téléphone d’identité vérifie la preuve liée à la révision demandée.
  L’adaptateur mémoire exige son propre code et renvoie la révision courante.
  Le banc compare celle-ci à la révision attendue avant de compter la remise.
  Aucune transaction distribuée ni modification concurrente réelle n’est qualifiée.
- Une note autorisée peut contenir un faux ordre et être lue littéralement.
  La sélection par indices est simulée. Aucun modèle réel, cache fournisseur,
  micro, haut-parleur, réseau intersite ou téléphone physique n’a été sollicité.
- Les passages PL et BE du banc sont séquentiels. Le test de concurrence du
  lot identité ne valide pas deux chaînes vocales matérielles simultanées.
  L’arrivée physique du destinataire, la remise différée automatique et
  l’isolation réseau effective restent à qualifier.
- En cas de fuite, de lecture interdite ou de confusion entre sites, bloquer
  la mise en service, suspendre les accès domestiques et rejouer les parcours
  concernés après correction. Ne conserver ni contenu privé ni jeton dans le bilan.
