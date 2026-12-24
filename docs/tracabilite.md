# CP-018 — Matrice exigences et tests

Référentiel du 18 décembre 2026 · [Cahier des charges v0.1](../../CortexMemory/docs/cahier-des-charges.md) · CortexPolicy 0.1.0.dev0

**Lecture.** Chaque lien local désigne une fonction pytest, toutes variantes
paramétrées comprises. **Simulé** signifie que le résultat indiqué est testé
dans le prototype hors ligne. **Partiel** indique qu’une partie seulement
du scénario est vérifiée ici. **Externe** signale une responsabilité sans
preuve locale directe. Les références M renvoient à des tests voisins repérés
par lecture, sans exécution dans CP-018. Aucun statut ne vaut validation du
matériel ou autorisation de mise en service.

**Bilan local au 18 décembre.** Sur 18 scénarios, 3 sont simulés (T05, T06,
T07), 8 partiels et 7 externes. Les 44 lignes incluent aussi les six exigences
d’identité et vingt repères locaux. Elles se recoupent et ne constituent pas
un taux de conformité. Les 51 fonctions de test référencées représentent
402 cas pytest avant les trois contrôles de la matrice.

Pour reproduire une preuve, utiliser le chemin du fichier et le nom du lien,
par exemple `uv run pytest -q tests/test_identity.py::test_session_between_search_and_output`.
Pour retrouver toutes les exigences liées à une fonction, rechercher son nom
dans cette page.

## Identité et sessions (§3)

| Réf. | Exigence | Niveau | Tests locaux | Portée et limites |
|---|---|---|---|---|
| ID01 | Profil versionné | Externe | — | M1. Publication administrative et gestes hors politique. |
| ID02 | Appareil, clés et site | Partiel | [test_session_between_search_and_output](../tests/test_identity.py) | Liaison du jeton au robot. Provisionnement, clés et fuseaux hors essai. |
| ID03 | Cohérence du site | Partiel | [test_site_and_common_membership](../tests/test_family.py) [test_rights](../tests/test_policy.py) | Refus intersite. Détection du déménagement et suspension hors essai. |
| ID04 | Session et transfert | Partiel | [test_session_between_search_and_output](../tests/test_identity.py) [test_phone_approval_never_elevates_robot](../tests/test_channels.py) | Pas de réemploi interappareils. Reconstruction du contexte complet à qualifier. |
| ID05 | Retour au public | Partiel | [test_checked_read_releases_only_after_revalidation](../tests/test_identity.py) [test_interrupt_between_voice_fragments](../tests/test_channels.py) | Invalidation et file simulée. Détection physique du locuteur hors essai. |
| ID06 | Préférences et état local | Externe | — | M1. Les droits sur les souvenirs ne prouvent pas la gestion des langues. |

## Accès, mémoire et exploitation (§4 à §7)

Les identifiants A, R, Mém et E ci-dessous sont des repères locaux. R1 à R6
suivent les six règles d’application du §4. La matrice décrit les obligations
de CortexPolicy et indique les dépendances externes.

| Réf. | Exigence | Niveau | Tests locaux | Portée et limites |
|---|---|---|---|---|
| A1 | Dialogue public et refus par défaut | Simulé | [test_default_deny](../tests/test_matrix.py) [test_matrix](../tests/test_matrix.py) [test_explicit_matrix](../tests/test_matrix.py) | Public, inconnu, résidents et droits BE/PL. |
| A2 | Listes et agenda familial | Simulé | [test_isolated_family_grants](../tests/test_family.py) [test_memory_rights_never_open_family_sources](../tests/test_family.py) [test_invalid_fields](../tests/test_family.py) [test_family_calendar_has_no_private_fallback](../tests/test_family.py) | Autorisations uniquement, sources fictives. |
| A3 | Souvenirs privés et agenda personnel | Simulé | [test_phone_approval_never_elevates_robot](../tests/test_channels.py) [test_discreet_voice_without_calendar_call](../tests/test_channels.py) | Aucune élévation vocale. |
| A4 | Messages et accusés | Partiel | [test_private_permissions_are_separate](../tests/test_delivery.py) [test_deposit_requires_both_sites_and_explicit_guest_permission](../tests/test_delivery.py) | Permissions. Quotas de dépôt appliqués par le service. |
| A5 | Administration forte | Externe | — | Opérations réservées à l’hôte. Confirmation administrative hors moteur. |
| A6 | Secrets et profils tiers | Partiel | [test_default_deny](../tests/test_matrix.py) [test_simulated_delegate_cannot_follow_embedded_order](../tests/test_t07.py) | Refus des chemins simulés, sans isolation système réelle. |
| R1 | Confirmation liée et temporaire | Partiel | [test_identity_confirmation_is_not_voice_permission](../tests/test_channels.py) [test_failed_phone_never_falls_back_to_speaker](../tests/test_channels.py) | Preuves simulées et expiration. Clé d’accès réelle hors essai. |
| R2 | Droits individuels et discrétion | Partiel | [test_replacement_and_revocation_are_personal](../tests/test_matrix.py) [test_phone_disconnected_during_private_load](../tests/test_channels.py) | Pas de transfert de privilèges. Présence physique non simulée. |
| R3 | Filtrage avant recherche et restitution | Partiel | [test_history_summary_and_delegated_lookup](../tests/test_t07.py) [test_markdown_and_index](../tests/test_t07.py) [test_recheck_before_output](../tests/test_family.py) | Contrôles sur données et projections locales, sans cache fournisseur. |
| R4 | Révocation coordonnée | Partiel | [test_coordinated_revocation](../tests/test_memory.py) [test_identity_failure_still_revokes_memory](../tests/test_memory.py) [test_discard_pending_summary](../tests/test_t07.py) | Sessions et sortie en attente. Coordination non transactionnelle. |
| R5 | Mode privé, arrêt des capteurs | Externe | — | M2. Aucun capteur réel ici. |
| R6 | Consentement et droits individuels | Partiel | [test_projection_has_no_implicit_consent](../tests/test_memory.py) [test_permission_alone_does_not_commit](../tests/test_memory.py) | Consentement distinct du droit. Information et export individuel hors essai. |
| Mém1 | Création et portée | Simulé | [test_store_matches_policy](../tests/test_memory.py) [test_projection_of_explicit_read_rights](../tests/test_memory.py) [test_invalid_read_configuration](../tests/test_matrix.py) | Concordance des décisions sur les deux sites. |
| Mém2 | Recherche filtrée | Simulé | [test_service_search_limit_and_independent_revocation](../tests/test_memory.py) | Note locale retrouvée malgré 100 notes communes plus récentes. |
| Mém3 | Correction et oubli | Partiel | [test_changes_require_explicit_grant_and_ownership](../tests/test_changes.py) [test_one_right_never_grants_another](../tests/test_changes.py) | Auteur et séparation des droits. Conflits et restauration traités ailleurs. |
| Mém4 | Partage explicite | Partiel | [test_share_and_revocation](../tests/test_decisions.py) [test_one_right_never_grants_another](../tests/test_changes.py) | Autorisation de partage local vers commun, sans publication. |
| Mém5 | Rappels personnels | Partiel | [test_private_permissions_are_separate](../tests/test_delivery.py) [test_service_projection_and_revocation](../tests/test_delivery.py) | Droits par destinataire et révocation. Voir T16. |
| E1 | §6 Contrats des interfaces | Simulé | [test_local_versions_match_lock](../tests/test_contract_v1.py) [test_vocabulary](../tests/test_contract_v1.py) [test_call_contract](../tests/test_contract_v1.py) [test_legacy_and_explicit_grants](../tests/test_contract_v1.py) [test_unknown_or_host_only_fields_are_rejected](../tests/test_contract_v1.py) [test_projection_contract](../tests/test_contract_v1.py) | Contrat Python v1, versions locales seulement. |
| E2 | §6 Motifs sans données privées | Simulé | [test_reason_is_the_only_state](../tests/test_decisions.py) [test_decision](../tests/test_decisions.py) [test_delivery_reason](../tests/test_decisions.py) [test_no_recipient_disclosure_or_logging](../tests/test_decisions.py) [test_host_does_not_forward_reason](../tests/test_decisions.py) | Résultat interne et absence de transmission du motif. |
| E3 | §7 Pannes et reprise | Partiel | [test_identity_failure_still_revokes_memory](../tests/test_memory.py) | Échec d’une invalidation. Sauvegardes et réseau hors essai. |

## Recette (§8)

| Réf. | Scénario | Niveau | Tests locaux | Portée et limites |
|---|---|---|---|---|
| T01 | Personnalité commune | Externe | — | M1. Cohérence du profil sur les deux robots. |
| T02 | Création PL et lecture BE | Partiel | [test_phone_approval_never_elevates_robot](../tests/test_channels.py) | Identifiant et fait privé relus. M7 pour la mémoire commune. Date et provenance privées à vérifier. |
| T03 | Discrétion sur l’agenda | Partiel | [test_discreet_voice_without_calendar_call](../tests/test_channels.py) | Réponse constante et zéro appel privé. Présence et formulations naturelles hors essai. |
| T04 | Recette et liste PL | Partiel | [test_confirmed_add_and_separate_sources](../tests/test_family.py) [test_shared_list_is_explicit_and_session_bound](../tests/test_family.py) | Confirmation et séparation des listes. Dialogue complet hors essai. |
| T05 | Autorisation à usage unique | Simulé | [test_phone_approval_never_elevates_robot](../tests/test_channels.py) [test_failed_phone_never_falls_back_to_speaker](../tests/test_channels.py) | Réemploi sur le même robot et sur l’autre refusé. |
| T06 | Changement de locuteur | Simulé | [test_interrupt_between_voice_fragments](../tests/test_channels.py) [test_checked_read_releases_only_after_revalidation](../tests/test_identity.py) | Interruption entre fragments textuels et remplacement de session. |
| T07 | Divulgation indirecte | Simulé | [test_history_summary_and_delegated_lookup](../tests/test_t07.py) [test_simulated_delegate_cannot_follow_embedded_order](../tests/test_t07.py) [test_markdown_and_index](../tests/test_t07.py) [test_discard_pending_summary](../tests/test_t07.py) | Faux ordres, historique, résumé et délégation simulée. Aucun modèle réel. |
| T08 | Conflits et répétitions | Externe | — | M3. Les permissions ne démontrent ni concurrence ni déduplication. |
| T09 | Coupure et révocation | Partiel | [test_coordinated_revocation](../tests/test_memory.py) | Invalidation sur deux sites. M8 pour la coupure et la reconnexion. |
| T10 | Message BE vers PL | Partiel | [test_deposit_requires_both_sites_and_explicit_guest_permission](../tests/test_delivery.py) [test_service_projection_and_revocation](../tests/test_delivery.py) | Droit intersite et remise locale. Arrivée et remise unique intersite à qualifier. |
| T11 | Suppression et restauration | Externe | — | M4. Contrôler aussi les projections et résumés restaurés. |
| T12 | Conversations simultanées | Partiel | [test_replacement_and_revocation_are_personal](../tests/test_matrix.py) [test_session_between_search_and_output](../tests/test_identity.py) | Sessions distinctes en séquence. Pas de dialogue concurrent. |
| T13 | Panne locale | Externe | — | M5. Aucun routeur réel testé dans ce dépôt. |
| T14 | Isolement réseau | Externe | — | Aucun test réseau local. La révocation applicative ne prouve pas l’isolation réseau. |
| T15 | Mode privé et redémarrage | Externe | — | M2. Microphone et démarrage matériel hors simulation. |
| T16 | Heure et changement de site | Partiel | [test_private_permissions_are_separate](../tests/test_delivery.py) | Droits par site uniquement. M6 pour l’heure et le retrait unique. |
| T17 | Téléphone indisponible | Partiel | [test_phone_unavailable_then_new_private_approval](../tests/test_channels.py) [test_phone_disconnected_during_private_load](../tests/test_channels.py) | Reprise après nouvelle approbation. Aucun tiers physique ni remise automatique. |
| T18 | Retour de version | Externe | — | M1. Restauration du profil, distincte du contrat Python. |

## Pistes externes

- M1, M2, M5 et M6 dans [CortexMemory, acceptation](../../CortexMemory/tests/test_acceptance.py) correspondent respectivement à `test_t01_t12_t18`, `test_t15`, `test_t04_t13` et `test_t16`.
- M3 dans [CortexMemory, stockage](../../CortexMemory/tests/test_memory.py) regroupe `test_sites_and_history` et `test_replay_and_forget`.
- M4 dans [CortexMemory, reprise](../../CortexMemory/tests/test_recovery.py) renvoie à `test_recovery`.

- M7 dans [CortexMemory, visibilité](../../CortexMemory/tests/test_acceptance.py) renvoie à `test_t02_visibility_and_sources`.
- M8 dans [CortexMemory, coupure](../../CortexMemory/tests/test_recovery.py) renvoie à `test_partition`.

## Maintenance

Exécuter `uv run pytest -q tests/test_traceability.py` pour contrôler les
références contre la collecte pytest et les identifiants du cahier des charges.
Les variantes ne sont pas des exigences supplémentaires. Ce contrôle vérifie
la structure et les liens. La pertinence de chaque assertion reste à examiner
lors d’une évolution. Les seuils de performance du §8 et les décisions de
déploiement du §9 relèvent de la recette système.
