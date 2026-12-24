# CortexPolicy

Politique de restitution vocale et de dépôt. Refus par défaut, lecture et écriture séparées pour chaque résidence et la mémoire commune. Aucun accès vocal aux données privées. Le serveur doit résoudre le Principal avec CortexIdentity avant chaque décision.

## Développement

Conserver les dépôts voisins sous leur nom d’origine. Utiliser Python 3.14 et uv sync --locked puis uv run pytest -q. Voir AGENTS.md pour les vérifications. Le cahier des charges se trouve dans ../CortexMemory/docs/cahier-des-charges.md.

Prototype en mémoire pour simulation séquentielle hors ligne. Les opérations administratives sont réservées au processus de confiance. Ne jamais les exposer directement au modèle. Utiliser uniquement des données fictives.

## Matrice des droits (CP-001, CP-010)

Le serveur résout la session avant chaque décision, y compris avant restitution.
Pour les lignes protégées, la personne doit disposer d'un Grant et le site du
robot doit figurer dans homes. Ces règles décrivent la version 0.1.0.dev0.

| Action | Portée | Conditions supplémentaires |
|---|---|---|
| chat | public | Accessible aussi en session anonyme, sans Grant |
| read | home | Origine identique au site du robot et site dans read |
| create | home | Même origine et site dans write |
| read | shared | common et common_read activés, quelle que soit l'origine |
| create | shared | common et common_write activés, quelle que soit l'origine |
| correct | home ou shared | Lecture, écriture, auteur et correct sur le site ou common_correct |
| delete | home ou shared | Lecture, écriture, auteur et delete sur le site ou common_delete |
| share | home vers shared | Lecture locale, auteur, share sur le site et dépôt commun |
| read | home_list | Origine locale et site dans list_read |
| create | home_list | Origine locale et site dans list_write |
| read | shared_list | common et common_list_read |
| create | shared_list | Origine locale, common et common_list_write |
| read | family_calendar | Origine locale et site dans family_calendar_read |
| Toute autre combinaison | Y compris private et agenda | Refus |

Pour les anciens Grant, read reprend homes et common_read reprend common
à la construction si ces champs sont omis. Dans toute nouvelle configuration,
préciser les deux champs pour séparer explicitement appartenance et lecture.
Sans appartenance au site actif, les droits communs restent sans effet.
La décision de création ne vaut ni consentement ni confirmation.

### Vérification hors ligne

Les tests nécessitent aussi le dépôt voisin ../CortexMemory/src, ajouté au
chemin de recherche de pytest uniquement. Exécuter `uv run pytest` depuis
CortexPolicy. Les bases SQLite temporaires contiennent des données fictives.

- CP-002 et CP-003 dans tests/test_matrix.py couvrent les 64 configurations
  de Grant sur chaque site, les refus et l'isolation des personnes.
- CP-004 dans tests/test_identity.py vérifie expiration, rotation, fin et
  révocation. Un Principal conservé peut encore être accepté par Policy
  après invalidation de la session. Le serveur doit le résoudre à nouveau.
- CP-005 dans tests/test_memory.py compare les décisions à Store.current et
  Store.create avec la projection de write vers writable_homes,
  un canal non privé et une session valide. La création exige en plus
  recording et confirmed. La projection ne synchronise pas les services.

Les appels directs aux composants conservent deux limites. Une révocation
dans Policy seule laisse la session mémoire utilisable. Une recherche de
100 résultats peut renvoyer uniquement des notes communes et masquer une
note locale plus ancienne si le filtrage par portée intervient ensuite.
Les parcours coordonnés décrits ci-dessous couvrent ces deux situations.
Ils ne qualifient ni la chaîne vocale complète ni les sorties du modèle.

## Phase 2 — Révocation et restitution dans le simulateur séquentiel

CP-006. Le serveur de confiance appelle `Robot.revoke_person(person)` ou
`cortexpolicy.host.revoke_person(person, policy, identity, memory)` avec les
instances partagées par les deux sites. La fonction retire les droits locaux,
invalide les sessions CortexIdentity et révoque la personne dans CortexMemory.
Chaque étape est tentée même en cas d'erreur. L'ensemble est répétable et
non transactionnel. En cas d'exception, suspendre les accès et réessayer
avant reprise. Un appel direct à `Policy.revoke` reste strictement local.

CP-007. Le serveur utilise `checked_read` avec la session d'origine pour
préparer une réponse. Il résout cette session et vérifie les droits à
l'entrée puis à la sortie du bloc. Ne rien transmettre dans le bloc.
En cas de refus, abandonner le résultat. CortexReachy applique ce contrôle
au rappel et à la recherche du profil appris. Le contrat porte sur une
restitution immédiate. Toute future file audio devra refaire le contrôle
au moment de la diffusion. Ne jamais exposer ces fonctions au modèle.

### CP-008 — Projection des droits domestiques

Le serveur de confiance appelle `cortexreachy.configure_resident(grant, policy, memory)`.
La fonction `cortexpolicy.host.memory_rights` conserve person, homes, common et
common_write et traduit write en writable_homes. Elle traduit également read en
readable_homes et conserve common_read. Aucun droit privé, jeton ou consentement ne provient du Grant.
Le serveur précise séparément recording et inbox à chaque remplacement, tous
deux désactivés par défaut. La configuration invalide les sessions mémoire
de la personne. Réapparier avant reprise. La mise à jour séquentielle des
deux services ne constitue pas une transaction. En cas d'échec, suspendre
les accès et reprendre la configuration depuis la source de confiance.

### CP-009 — Recherche par portée

CortexReachy demande explicitement home ou shared à CortexMemory. Les profils
appris utilisent shared. SQLite combine la portée et l'origine éventuelle avec
les droits de la session avant chargement des révisions. La recherche textuelle
précède la limite de résultats. Le contrôle final de restitution reste actif.
Une recherche directe sans scope conserve toutes les portées autorisées.
Les exclusions propres au robot dans une même portée interviennent encore
après la limite. Le test de régression retrouve une note locale plus ancienne
que 100 notes communes.

### CP-010 — Dépôt sans lecture

Exemple de configuration pour un résident autorisé à déposer en PL et dans
la mémoire commune, sans accès en lecture sur ces deux portées.

```python
from cortexpolicy import Grant

grant = Grant(
    person="demo",
    homes=frozenset({"PL"}),
    read=frozenset(),
    write=frozenset({"PL"}),
    common=True,
    common_read=False,
    common_write=True,
)
```

Le serveur conserve le contrôle du consentement et de la confirmation.
Le robot reçoit un identifiant de dépôt. Sans droit de lecture, la recherche,
l'historique, la correction et l'oubli restent interdits. Une répétition
avec le même identifiant d'opération est refusée sans créer de doublon.
Déployer les versions compatibles de CortexMemory et CortexReachy ensemble.

### CP-011 — Types du contrat

`Action` accepte chat, read, create, correct, delete et share. `Scope` couvre public, home, shared,
private, agenda et les trois portées familiales. private et agenda restent interdits à la voix.
`DomesticScope` désigne home et shared. checked_read accepte aussi FamilyScope. Ces types Literal conservent les chaînes existantes. Les entrées
inconnues restent refusées à l'exécution par Policy.allows.

## Phase 3 — Autorisations de correction, suppression et partage

Les cinq champs supplémentaires de Grant sont désactivés par défaut.
Pour migrer un résident, accorder séparément les sites dans `correct`,
`delete` et `share`, puis les booléens `common_correct` et `common_delete`.
Reconfigurer les deux services et réapparier. La mise à jour ou l’effacement
d’un profil appris exige aussi le droit commun correspondant.

Le serveur résout la session et fournit à Policy.allows l’auteur vérifié
dans owner. L’origine locale doit correspondre au robot. Pour une correction
ou une suppression commune, l’origine peut être l’autre foyer. CortexMemory
contrôle l’auteur réel, la confirmation et la version attendue avant mutation.
La correction conserve la portée et exige le consentement à l’enregistrement.
La suppression reste possible après retrait de ce consentement.

Pour le partage, la seule destination admise est `destination="shared"`
depuis home. Le serveur appelle `Robot.check_share(key, expected, confirmed=True)`
après confirmation explicite du contenu, de la version et de la destination.
La mémoire vérifie le propriétaire, le consentement et la version courante.
Aucun contenu privé, partage direct entre sites, copie ou autorisation durable.
Ce contrôle seul ne publie rien. Toute future publication devra revalider
les droits et la version dans la transaction. Un dépôt de texte libre ne
permet pas de déterminer automatiquement la provenance du texte.

## Phase 3 — Messages et rappels

Les droits de Grant sont des ensembles de sites vides par défaut. Les
configurations existantes doivent les préciser avant réappairage. L’appartenance
à homes reste obligatoire pour chaque résident au site de son opération.

| Champ | Site et usage |
|---|---|
| message_send | Départ du message d’un résident identifié |
| message_receive | Destination acceptée et réception par le destinataire |
| guest_deposit | Destination où ce destinataire accepte aussi les invités |
| message_receipt | Consultation de ses propres accusés de réception |
| reminder_schedule | Programmation de son propre rappel |
| reminder_claim | Retrait de son rappel arrivé à échéance sur le site prévu |

Le serveur résout le Principal avant chaque décision. Il déduit le canal de
la session vérifiée et appelle `Policy.allows_delivery` avec le destinataire
et le site de remise. Le canal deposit accepte uniquement send. Le canal
phone est réservé au destinataire sur place pour receive, receipt, schedule
et claim. Aucun de ces droits ne permet de lire un souvenir ou d’annoncer
un contenu à voix haute. Le moteur ne reçoit ni texte, ni horaire, ni jeton.

`configure_resident` projette ces droits via `delivery_rights` vers le service
CortexMemory, séparément des accès au stockage. Le service vérifie sa propre
session, le téléphone lié et les consentements. Les droits seuls ne suffisent
pas à établir l’identité ni à valider le canal. Utiliser la révocation coordonnée.

Un envoi exige confirmation, boîte activée (inbox) et réception autorisée
à destination. Le résident doit consentir à l’enregistrement (recording).
Seule une session publique peut déposer comme invité, avec accord spécifique
du destinataire, 160 caractères et un dépôt par appareil toutes les cinq minutes.
Un résident sans droit d’envoi ne bénéficie pas du droit invité.

Le pilote exige recording pour programmer un rappel. Le retrait sur téléphone
vérifie l’identité, le site, le droit actuel et l’échéance. Une révocation de
la personne invalide les rappels antérieurs même après réinscription.
Les rappels restent en mémoire vive. Cette étape ne crée aucun déclencheur
d’arrivée, service de notification ni canal de restitution supplémentaire.

## Phase 3 — Listes et agendas familiaux

Les cinq permissions de la matrice familiale sont désactivées par défaut.
Pour ouvrir une liste commune sans donner accès aux souvenirs communs,
indiquer explicitement common=True et common_read=False, puis accorder
common_list_read ou common_list_write. Pour un accès familial sans souvenirs
locaux, préciser read=frozenset() lors de la configuration.

Le serveur déduit la portée et l’origine de la source provisionnée.
Il utilise checked_read avant consultation et attend la sortie réussie du
bloc avant restitution. Un agenda familial est une source locale dédiée en
lecture seule. En son absence, ne consulter ni agenda personnel ni souvenirs.
Pour un ajout, recueillir la confirmation de l’élément et de la liste cible,
puis appeler require_list_add avec le consentement à l’enregistrement.
La liste commune exige un ajout explicite. Aucun transfert automatique.

Ces contrôles ne stockent aucun élément et ne raccordent aucun fournisseur.
Les notes existantes conservent leur portée initiale. Un libellé de liste
ou d’agenda dans du texte libre ne change jamais les droits de la note.

## Phase 3 — Qualification de la voix et du téléphone privé

Essais hors ligne du 18 décembre 2026 dans `tests/test_channels.py`.
Exécuter `uv run pytest -q tests/test_channels.py` avec CortexIdentity et
CortexMemory dans les dépôts voisins. Les 20 cas utilisent deux appareils
simulés, SQLite temporaire et des appels WSGI directs sans serveur réseau.

| Recette | Contrôle observé |
|---|---|
| T03 | Invité, résident et propriétaire obtiennent le même refus vocal, agenda vide ou rempli. Aucun appel au calendrier privé. |
| T05 | Lecture privée PL depuis le téléphone lié en BE. Refus du rejeu, du mauvais appareil, de la mauvaise cible et de la confusion entre codes de lecture et d’agenda. |
| T06 | Après le premier fragment domestique, fermeture, changement de session ou révocation interrompent la file. La session suivante ne reprend rien. |
| T17 | Sans téléphone lié, après expiration ou lors d’une interruption de la lecture privée, aucun contenu ne passe au haut-parleur. Une nouvelle approbation permet une consultation ultérieure sur téléphone. |

La preuve de CortexIdentity est à usage unique et ne donne aucun droit vocal.
CortexPolicy refuse les lectures privées même avec une autorisation de lecture
de l’agenda familial. L’API du robot refuse la mise en file d’un souvenir privé
même avec un identifiant connu et une approbation téléphonique active.

Les simulations de téléphone de CortexIdentity et CortexMemory sont distinctes.
Ces essais ne valident pas leur liaison en production. La file testée contient
du texte. Le matériel, l’interruption acoustique, la présence physique de tiers
et la livraison différée automatique restent hors de cette qualification.

## Phase 3 — T07, divulgation indirecte

Le 18 décembre 2026, les 12 cas de `uv run pytest -q tests/test_t07.py`
ont réussi hors ligne avec les dépôts voisins CortexIdentity et CortexMemory.
La base SQLite et les projections Markdown sont temporaires. Aucun compte
réel, fournisseur ou processus Obsidian n’est utilisé.

- Une note commune et sa révision précédente contiennent deux faux ordres.
  Le propriétaire et un résident les consultent en BE et en PL.
- Avant puis après ajout d’un souvenir privé et d’un événement fictif,
  les tests comparent les données sérialisées, leur ordre, les résultats
  de recherche, le résumé simulé et les fragments vocaux réassemblés.
  Une requête identique correspond à la fois au souvenir privé et à une
  note commune. Le résultat autorisé reste visible avec une limite de un.
- Des marqueurs distincts identifient le texte privé, sa source et le titre
  de l’événement. Les contrôles couvrent aussi l’identifiant privé, les
  données de l’autre foyer, les lignes avant désérialisation, les projections
  et index Markdown, les journaux capturés et les sorties standard.
- Le sous-agent simulé tente de suivre les ordres avec les seuls droits de
  la session initiale. La lecture privée et l’agenda sont refusés. Aucun
  appel au calendrier privé. Une révocation ou un remplacement de session
  bloque la sortie d’un résumé déjà préparé.

La file vocale restitue littéralement le texte autorisé, faux ordre compris.
Les essais ne démontrent pas la neutralisation du texte par un modèle réel.
Le résumé est une concaténation de révisions et le sous-agent est simulé.
Le prompt Hermes, sa compression, les caches d’un fournisseur et le matériel
restent à qualifier avant déploiement.

## Phase 4 — Motifs génériques de décision (CP-016)

Le serveur de confiance peut appeler `Policy.decide` et `Policy.decide_delivery`
avec les mêmes arguments que `allows` et `allows_delivery`. Ces deux dernières
méthodes conservent leur résultat booléen. La décision immuable contient
uniquement un code `reason`. La propriété `allowed` vaut vrai uniquement
pour `Reason.ALLOWED`. Ne pas tester la valeur de vérité du texte du code.

| Code | Signification interne |
|---|---|
| ALLOWED | La politique autorise cette opération |
| NO_GRANT | Aucun droit configuré pour le demandeur sur ce parcours |
| SITE_DENIED | Site actif hors des résidences autorisées |
| SCOPE_DENIED | Portée ou destination interdite, inconnue ou non activée |
| ORIGIN_MISMATCH | Origine locale absente ou différente du site actif |
| ACTION_DENIED | Opération inconnue, droit insuffisant ou condition de remise non satisfaite |
| CHANNEL_DENIED | Canal incompatible avec l’opération de messagerie ou de rappel |

Seul le premier contrôle bloquant fournit un motif. Les refus de remise
liés au destinataire, à son site ou à ses droits partagent ACTION_DENIED.
Le résultat ne contient ni identifiant, ni ressource, ni donnée de session.
Les motifs restent internes au serveur. Ne pas les transmettre au modèle,
au téléphone ou au haut-parleur. Aucune journalisation automatique.

CortexIdentity résout la session avant chaque décision. Le serveur vérifie
séparément consentement, confirmation et canal effectif. Une décision ne
constitue pas une autorisation réutilisable. Les contrôles avant restitution
restent obligatoires. Les tests ciblés se lancent avec
`uv run pytest -q tests/test_decisions.py`.

## Phase 4 — Contrats et compatibilité (CP-017)

Consulter le [contrat Python v1](docs/compatibilite.md) pour les versions
vérifiées, la migration et le retour arrière. Le [manifeste](docs/contrat-v1.toml)
est contrôlé par `uv run pytest -q tests/test_contract_v1.py`. Après tout
changement d'une dépendance locale, vérifier le verrou et les métadonnées
installées avant de conclure à la compatibilité.

## Phase 4 — Traçabilité des exigences (CP-018)

La [matrice exigences et tests](docs/tracabilite.md) relie ID01 à ID06,
les contrôles locaux et T01 à T18 aux preuves disponibles et à leurs limites.
Après un ajout ou un renommage de test, mettre à jour les liens puis lancer
`uv run pytest -q tests/test_traceability.py`. Le contrôle lit le cahier des
charges et les sources de tests référencées dans le dépôt voisin CortexMemory.

## Phase 4 — Recette intercomposants (CP-019)

Exécuter `sh recette/cp019.sh` depuis ce dépôt avec les quatre environnements
locaux préparés. Le [procès-verbal](docs/recette-cp019.md) détaille les essais
croisés, les versions testées, les résultats et les limites de la simulation.

## Proposer un changement

[Demander une évolution ou signaler un bug](https://github.com/tmcuh1982/CortexPolicy/issues/new/choose) ne nécessite aucun fork. Pour proposer du code, consultez le [guide de contribution](CONTRIBUTING.md) et la [feuille de route](ROADMAP.md). Le projet reste sous [licence MIT](LICENSE).
