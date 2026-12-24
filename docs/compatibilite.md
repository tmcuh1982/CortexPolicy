# CP-017 — Contrat Python v1

Référence du 18 décembre 2026 pour le simulateur séquentiel. Le fichier
[contrat-v1.toml](contrat-v1.toml) fixe le vocabulaire et les correspondances
de champs. La révision 1 désigne ce contrat documentaire. Elle ne modifie
ni le numéro du paquet ni le format JSON de Grant. Il n'y a pas de négociation
de version à l'exécution.

## Versions vérifiées ensemble

| Composant | Version | Vérification |
|---|---|---|
| Python | 3.14.7 | Environnement local, cible de développement 3.14 |
| Pydantic | 2.14.4 | Validation et aller-retour JSON |
| CortexPolicy | 0.1.0.dev0 | Sources et import de la roue avec py.typed |
| CortexIdentity | 0.11.0 | Principal, résolution, révocation et téléphone simulé |
| CortexMemory | 0.1.0.dev0 | Sources voisines dans pytest et paquet local dans CortexReachy |
| CortexReachy | 0.1.0.dev0 | Consommateur des interfaces booléennes et projections |

Python >=3.12 et Pydantic >=2.10,<3 sont les plages déclarées. Seule la
combinaison ci-dessus a été vérifiée ici. CortexIdentity est une dépendance
locale modifiable sans borne de version déclarée. Les anciens verrous en
0.7.0 ne prouvent pas que les sources exécutées étaient celles de 0.7.0.
Une version dev0 identique ne garantit pas des sources identiques. Conserver
les révisions des dépôts ou les artefacts correspondants pour reproduire un lot.

## Interfaces et responsabilités

| Interface | Garanties et obligations du serveur |
|---|---|
| CortexIdentity | Résoudre la session avant chaque décision. Principal fournit device, site BE ou PL et person facultatif. Une résolution refusée arrête le parcours. |
| Grant et Policy | Configuration immuable réservée au processus de confiance. configure remplace les droits, revoke les retire localement. Les champs inconnus sont refusés. |
| allows et decide | Arguments p, action, scope. origin, owner et destination sont nommés et facultatifs. Déduire les métadonnées de la ressource vérifiée. |
| allows_delivery et decide_delivery | Arguments p et action. recipient, destination et channel sont nommés et obligatoires. Le serveur vérifie le canal réel et le consentement. |
| Decision | allowed est vrai uniquement pour ALLOWED. Les deux méthodes allows renvoient toujours un booléen. Les codes internes ne sont jamais des autorisations à réutiliser. |
| memory_rights et delivery_rights | Le premier dictionnaire cible Access et la politique mémoire. Le second cible uniquement la politique du service. Les droits familiaux restent dans CortexPolicy. |
| configure_resident dans CortexReachy | Appliquer les deux projections et fournir recording et inbox séparément. Réapparier après remplacement. |
| checked_read et require_list_add | Contrôler à nouveau avant restitution et vérifier la confirmation d'ajout. Aucun accès privé par la voix. |
| revoke_person dans host | Invalider les trois services. Suspendre les accès en cas d'échec et reprendre la révocation avant remise en service. |

## Migration et retour arrière

1. Conserver la configuration de confiance et les versions précédentes.
   Valider les Grant avant toute application. Pour les anciennes configurations,
   read omis reprend homes et common_read omis reprend common. Conserver
   explicitement les ensembles vides et les booléens faux lors de l'export.
2. Examiner séparément les droits de modification, de partage, de messagerie,
   de rappel et les droits familiaux. Ils sont désactivés par défaut. Ne pas
   supprimer silencieusement les champs refusés par un ancien consommateur.
3. Depuis CortexPolicy, avec les dépôts voisins sous leur nom d'origine,
   vérifier les commandes ci-dessous. Depuis CortexReachy, vérifier aussi
   le verrou, réinstaller CortexMemory si ses sources ont changé à version
   constante et lancer les tests du consommateur.
4. Si un contrat diverge, suspendre les accès concernés. Restaurer ensemble
   les sources, les verrous et les configurations compatibles, réappliquer
   les révocations intervenues depuis la sauvegarde et renouveler les sessions.
   Vérifier les refus avant toute reprise.

```sh
uv lock --check
uv sync --locked
uv run pytest -q tests/test_contract_v1.py
uv run pytest
uv run mypy src
uv run ruff check .
uv run ruff format --check .
```

Une modification de signature, de sens d'un droit, de valeur par défaut ou de
projection doit être examinée avant de modifier la référence. Pour une rupture,
conserver la v1 et publier une nouvelle révision avec sa migration. Les tests
signalent aussi les ajouts pour éviter qu'un nouveau droit passe inaperçu.
