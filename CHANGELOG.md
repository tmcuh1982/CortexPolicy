# 0.1.0.dev0

Politique de restitution vocale et de dépôt. Refus par défaut, lecture et écriture séparées pour chaque résidence et la mémoire commune. Aucun accès vocal aux données privées. Le serveur doit résoudre le Principal avec CortexIdentity avant chaque décision.

## En développement

- Droits explicites de correction, suppression et partage domestiques.
  Les droits de dépôt existants ne suffisent plus pour modifier ou effacer
  un souvenir. Le contrôle de partage ne publie aucune donnée.

- Droits par site pour les messages, dépôts invités, accusés et rappels.
  Accorder les droits explicitement en plus des consentements applicables.
- Droits distincts pour les listes locales, la liste commune et la lecture de l’agenda familial du site. Aucun droit familial implicite.

- Qualification hors ligne de la frontière voix et téléphone privé, scénarios T03, T05, T06 et T17. Verrou local aligné sur CortexIdentity 0.7.0.
- T07. Douze tests hors ligne de divulgation indirecte sur les notes, historiques, résumés, délégations simulées, sorties vocales et projections Markdown.
- CP-016. Ajout des décisions internes immuables et de sept motifs génériques. Les interfaces booléennes restent compatibles.
- CP-017. Contrat Python v1 documenté et testé. Verrous de CortexPolicy et CortexReachy alignés sur CortexIdentity 0.11.0. Interfaces et décisions inchangées.
- CP-018. Matrice de traçabilité et contrôles automatiques des références au cahier des charges, aux fonctions pytest locales et aux tests voisins cités.
- CP-019. Recette hors ligne des quatre composants, treize scénarios croisés et procès-verbal de confidentialité. Aucun changement de politique.
