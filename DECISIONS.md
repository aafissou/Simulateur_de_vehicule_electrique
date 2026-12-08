# Décisions de conception

Ce document fixe les choix techniques qui ne sont pas précisés dans le cahier des charges
(`CDC_5_Simulateur_de_vehicule_electrique.md`).

## 1. Couplage électrique ↔ mécanique

Pas de temps fixe `dt` (1/120 s, plusieurs sous-pas par image affichée). À chaque pas :

1. On lit la vitesse angulaire du moteur `ω` (issue du pas précédent).
2. Le moteur est modélisé par une source de tension `E = k·ω` en série avec sa résistance
   d'induit `R_a`. Comme `ω` est connu, le circuit est **linéaire** : une seule résolution
   numpy (analyse nodale modifiée), sans itération.
3. On en déduit le courant moteur `I` puis le couple `C = k·I`.
4. La physique fait avancer le véhicule et fournit le nouveau `ω`.

C'est un schéma d'Euler semi-implicite, stable pour un `dt` petit. La même constante `k`
sert pour le couple et la force contre-électromotrice (cohérence énergétique).

## 2. Robustesse du calcul de circuit

- **Interrupteur fermé** : résistance de 1 mΩ. **Ouvert** : la branche est retirée de la
  matrice (pas de résistance de 1e12 Ω, qui dégraderait le conditionnement).
- **Composantes connexes** (union-find) : chaque composante a sa propre masse. Une
  composante sans source a un courant nul → message « circuit ouvert ».
- **Borne libre** : borne reliée à aucun fil → avertissement explicite.
- **Court-circuit** : la batterie a une résistance interne, donc la matrice reste
  résoluble ; si le courant batterie dépasse 90 % de `V / R_int`, on signale un
  court-circuit.
- **Filet de sécurité** : la résolution est protégée (`LinAlgError`, conditionnement).
  Le solveur renvoie toujours un résultat (éventuellement en erreur avec un message),
  jamais une exception jusqu'à l'interface.

## 3. Lien moteur / roues / châssis

- Le **châssis** est obligatoire : il porte la masse et supporte les roues.
- Une **roue est motrice** si un moteur lui est relié par un lien mécanique
  (moteur posé à proximité immédiate de la roue). Pas de second type de fil.
- Paramètres réglables dans l'éditeur et sauvegardés dans le JSON. Valeurs par défaut :

| Paramètre | Symbole | Défaut |
|---|---|---|
| Rapport de réduction | `n` | 10 |
| Rayon de roue | `r` | 0,3 m |
| Masse du véhicule | `m` | 60 kg |
| Coefficient de roulement | `Crr` | 0,015 |
| Surface × coefficient de traînée | `Cx·S` | 0,5 m² |
| Masse volumique de l'air | `ρ` | 1,2 kg/m³ |
| Résistance d'induit du moteur | `R_a` | 0,2 Ω |
| Constante du moteur | `k` | 0,05 V·s/rad |
| Batterie | `V`, `R_int` | 12 V, 0,05 Ω |

Ces valeurs correspondent à un petit kart : environ 1,2 m/s² au démarrage et une vitesse
à vide de `V/k · r/n` = 7,2 m/s (≈ 26 km/h).

Équations :

```
F_motrice = n · C / r
m · dv/dt = F_motrice − m·g·(Crr·cos θ + sin θ) − ½·ρ·Cx·S·v²
ω_moteur  = n · v / r
```

- **Physique écrite à la main** (pas pymunk) : le véhicule est un point qui suit le profil
  du terrain `h(x)` (plat, pente réglable, bosses). Plus simple, testable, et les équations
  apparaissent directement dans le README. Pymunk reste une extension possible.

## 4. Choix ajoutés pendant le développement

- **Batterie** : `E = V·(0,85 + 0,15·q)`, puis chute linéaire jusqu'à 0 sur les derniers
  2 % de charge (pas de saut brusque, le véhicule s'arrête quand elle est vide).
  Capacité par défaut 0,5 A·h, pour une autonomie de quelques minutes en démonstration.
- **Moteur sans roue** : son rotor (inertie 1e-3 kg·m²) accélère seul jusqu'à sa vitesse
  à vide ; le courant retombe presque à zéro, comme un vrai moteur sans charge.
- **Courant dans les fils** : les fils étant idéaux, la MNA ne donne pas leur courant.
  On résout la loi des nœuds sur le réseau de fils de chaque nœud (moindres carrés,
  norme minimale si des fils forment une boucle). Sert uniquement à l'affichage.
- **Modification pendant la simulation** : ajouter un fil ou un composant ne remet pas
  le véhicule à zéro (`Simulation.relire_montage`) ; seul « Réinitialiser » le fait.
- **Erreurs / avertissements** : un court-circuit ou un système insoluble est une
  *erreur* (résultat non valide) ; borne libre, circuit ouvert et batterie vide sont des
  *avertissements*. Dans tous les cas la simulation continue sans exception.

- **Contrôleur (F15)** : modèle en valeur moyenne d'un hacheur à diode de roue libre.
  Source de tension commandée `V_s+ − V_s− = d·(V_+ − V_−)` qui tire `d·I` sur son
  alimentation. Sortie unidirectionnelle : si le calcul donne un courant de sortie
  négatif, on refait le calcul avec la sortie ouverte (au plus une fois par contrôleur).
  À `d = 0`, la sortie est ouverte : roue libre, pas de freinage brutal.
- **Capteur de vitesse** : liaison logique (pas de fil) ; tous les contrôleurs lisent le
  premier capteur du montage. Sans capteur, ils reçoivent `vitesse = None`.
- **Programmes** : fichiers Python de `programmes/`, exécutés sans bac à sable (ce sont
  les programmes de l'utilisateur) ; toute exception est rattrapée et affichée.

- **Régulateur PID (F16)** : classe `PID` autonome (`simulateur/regulateur.py`), avec
  dérivée filtrée sur la mesure et anti-emballement par intégration conditionnelle. Son
  interface (`calculer(consigne, mesure, dt)`, `reinitialiser()`) permet de lui
  substituer l'implémentation du projet 1. Gains par défaut `Kp = Ki = 0,5`, `Kd = 0`,
  choisis par simulation : dépassement ≈ 4 %, temps d'établissement ≈ 5 s.

## 5. Organisation du code

Package `simulateur/` avec les modules du cahier des charges, plus deux modules
utilitaires :

- `composants.py` : définition des composants et des bornes
- `circuit.py` : analyse nodale modifiée (aucune dépendance à pygame)
- `physique.py` : véhicule et terrain
- `simulation.py` : boucle de couplage circuit ↔ physique, batterie
- `sauvegarde.py` : lecture / écriture JSON
- `editeur.py`, `affichage.py` : interface pygame
- `main.py` (racine) : point d'entrée

## 6. Plan de développement (un push par étape) — terminé

| # | Étape |
|---|---|
| 1 | Structure du projet, décisions, fenêtre pygame vide |
| 2 | Composants et bornes (`composants.py`) |
| 3 | Analyse nodale : batterie + résistances, tests 12 V / 6 Ω, série, parallèle |
| 4 | Diagnostics : composantes connexes, circuit ouvert, borne libre, court-circuit |
| 5 | Interrupteur et lampe |
| 6 | Moteur DC avec force contre-électromotrice |
| 7 | Physique du véhicule et terrain |
| 8 | Couplage circuit ↔ physique (le courant baisse quand la vitesse monte) |
| 9 | Batterie à capacité limitée |
| 10 | Éditeur : palette, glisser-déposer, suppression |
| 11 | Éditeur : fils entre bornes |
| 12 | Simulation à l'écran : Lancer / Pause / Réinitialiser, véhicule qui roule |
| 13 | Affichage du courant dans les fils, lampe, messages d'erreur |
| 14 | Graphiques en temps réel |
| 15 | Sauvegarde / chargement JSON + véhicule d'exemple |
| 16 | README complet, mesure des performances |
| 17 | Extension F15 : capteur de vitesse et microcontrôleur |
| 18 | Extension F16 : régulateur PID |
