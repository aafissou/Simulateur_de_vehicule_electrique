# Simulateur de véhicule électrique

Simulateur 2D « bac à sable » : on assemble un véhicule à partir de composants électriques
(batterie, interrupteur, moteur DC, lampe, résistance) et mécaniques (châssis, roues),
on les relie par des fils, puis on lance la simulation. **Le comportement du véhicule
découle du circuit** : un fil coupé, un moteur branché à l'envers ou une batterie vide
changent immédiatement la façon dont il roule.

![Démonstration](docs/demo.gif)

## Fonctionnalités

- **Éditeur** : palette de composants, glisser-déposer, fils tirés de borne à borne,
  suppression (clic droit ou Suppr), réglage des paramètres de chaque composant.
- **Calcul du circuit** par analyse nodale modifiée (numpy), avec force
  contre-électromotrice du moteur.
- **Diagnostics** : circuit ouvert, borne libre, court-circuit, batterie vide, moteur
  qui n'entraîne aucune roue — affichés sans jamais planter.
- **Physique du véhicule** : masse, résistance au roulement, traînée, pente réglable,
  bosses.
- **Affichage temps réel** : fils colorés et épaissis selon le courant, lampe qui
  s'allume, jauge de batterie, graphiques de vitesse, courant, tension et charge.
- **Sauvegarde / chargement** en JSON, véhicule d'exemple fourni.
- **Microcontrôleur programmable en Python** avec capteur de vitesse : démarrage
  progressif, régulation tout-ou-rien… ou votre propre programme.
- **Régulateur de vitesse PID** (anti-emballement, dérivée filtrée sur la mesure),
  gains réglables pendant la simulation.

| Éditeur | Court-circuit détecté |
|---|---|
| ![Éditeur](docs/capture_editeur.png) | ![Court-circuit](docs/capture_court_circuit.png) |

## Installation et lancement

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python main.py                        # plan de montage vide
python main.py vehicules/exemple.json # véhicule d'exemple
python main.py vehicules/regulateur_pid.json  # régulation de vitesse PID
```

### Commandes

| Action | Commande |
|---|---|
| Poser un composant | glisser une case de la palette vers le plan de montage |
| Déplacer | glisser le composant (le lâcher hors du plan le supprime) |
| Tirer un fil | clic sur une borne, puis clic sur une autre (Échap pour annuler) |
| Ouvrir / fermer un interrupteur | clic sur l'interrupteur |
| Supprimer | clic droit sur un composant ou un fil, ou sélection + Suppr |
| Régler un paramètre | sélectionner le composant, boutons − / + du panneau de droite |
| Lancer / mettre en pause | boutons de la barre d'outils, ou barre d'espace |
| Terrain | boutons Pente − / Pente + et Bosses |
| Fichiers | Sauvegarder / Charger (`vehicules/mon_vehicule.json`), Exemple |

**Lien mécanique** : un moteur entraîne la roue la plus proche si elle est à moins de
80 px dans le plan de montage. Un châssis et au moins une roue sont nécessaires pour rouler.

## Microcontrôleur programmable

Le composant **contrôleur** (µC + étage de puissance PWM) se place entre la batterie
(bornes `+`, `−`) et le moteur (bornes `s+`, `s−`). À chaque période, il exécute le
programme choisi dans le panneau des propriétés, qui renvoie un rapport cyclique `d`
entre 0 et 1. Le **capteur de vitesse** lui fournit la vitesse mesurée.

Un programme est un simple fichier `programmes/<nom>.py` (relu à chaud s'il est
modifié pendant la simulation) :

```python
def commande(entrees, memoire):
    # entrees : temps, dt, vitesse (m/s ou None sans capteur), consigne (m/s), tension (V)
    # memoire : dictionnaire conservé entre deux appels
    if entrees["vitesse"] is None:
        return 0.0
    return 1.0 if entrees["vitesse"] < entrees["consigne"] else 0.0
```

Programmes fournis : `plein_gaz`, `demarrage_progressif` (rampe de 5 s, limite le
courant d'appel), `tout_ou_rien` (hystérésis autour de la consigne).
Un programme qui lève une exception affiche un message et met `d = 0`, sans plantage.

Modèle électrique (valeur moyenne d'un hacheur) : `U_sortie = d·U_entrée` et
`I_entrée = d·I_sortie` (puissance conservée). C'est une source de tension commandée,
qui reste linéaire dans la MNA. La sortie est unidirectionnelle (diode de roue libre) :
quand `d = 0`, ou si le moteur tourne plus vite que ce que la sortie impose, elle
s'ouvre et le véhicule roule en roue libre.

## Régulateur de vitesse PID

Le programme `regulateur_pid` utilise la classe `PID` de
[simulateur/regulateur.py](simulateur/regulateur.py) :

```
u = Kp·e + Ki·∫e dt − Kd·dm/dt        e = consigne − vitesse mesurée,  u = d ∈ [0, 1]
```

- **dérivée sur la mesure**, filtrée (passe-bas, τ = 0,1 s) : pas de pic de commande quand
  la consigne change, et peu de sensibilité à la quantification du capteur ;
- **anti-emballement** par intégration conditionnelle : l'intégrale n'augmente pas tant
  que la commande est saturée (longue montée en vitesse), d'où un faible dépassement ;
- gains `Kp`, `Ki`, `Kd` réglables dans le panneau du contrôleur, à chaud.

Avec les gains par défaut (`Kp = Ki = 0,5`), le kart atteint 4 m/s en environ 5 s avec
un dépassement de 4 %, et tient la consigne à ±0,05 m/s (la résolution du capteur) sur le
plat comme en pente douce, là où la régulation tout-ou-rien oscille d'environ ±0,3 m/s.
Les tests montrent aussi les limites physiques : en côte raide, la commande sature à
`d = 1` ; en forte descente, le hacheur ne pouvant pas freiner, le véhicule dépasse la
consigne malgré `d = 0`.

![Régulateur PID](docs/capture_pid.png)

## Architecture

```
main.py                  Application : boucle pygame, barre d'outils, chargement
simulateur/
  composants.py          Composants, bornes, fils, montage (données pures)
  circuit.py             Analyse nodale modifiée, diagnostics, courant dans les fils
  physique.py            Terrain et dynamique longitudinale du véhicule
  simulation.py          Couplage circuit ↔ physique, batterie, historique des mesures
  sauvegarde.py          Format JSON
  programmes.py          Chargement des programmes des contrôleurs
  regulateur.py          Régulateur PID discret
  editeur.py             Interaction souris : palette, fils, panneau des propriétés
  affichage.py           Rendu pygame : composants, route, graphiques, boutons
  config.py              Disposition de l'écran et couleurs
tests/                   Tests pytest (calcul, physique, simulation, éditeur, application)
outils/                  Mesure de performances, captures d'écran, GIF de démonstration
programmes/              Programmes Python des contrôleurs
vehicules/               Véhicules d'exemple (simple, régulé par PID)
```

Les modules `composants`, `circuit`, `physique`, `simulation` et `sauvegarde`
**ne dépendent pas de pygame** : le cœur de calcul se teste et se réutilise sans
interface. Les choix de conception sont détaillés dans [DECISIONS.md](DECISIONS.md).

```
            ┌────────────── à chaque pas dt = 1/120 s ──────────────┐
            │                                                       │
 vitesse v ─┴─► ω = n·v/r ─► circuit (MNA, E = k·ω) ─► I moteur ─► C = k·I
                                       │                              │
                                 I batterie                   F = n·C/r
                                       │                              │
                           charge −= I·dt/Q            m·dv/dt = F − pertes ─► v
```

## Équations

### Circuit (analyse nodale modifiée)

Les fils sont idéaux : les bornes qu'ils relient forment un **nœud** (union-find).
Chaque composant est une branche entre deux nœuds `a` et `b`, parcourue par un courant
`I` de `a` vers `b` :

```
V_a − V_b = R·I − E
```

| Composant | a → b | R | E |
|---|---|---|---|
| Résistance, lampe | a → b | R | 0 |
| Interrupteur fermé | a → b | 1 mΩ | 0 (ouvert : branche retirée) |
| Batterie | − → + | R_int | E(charge) |
| Moteur DC | + → − | R_induit | −k·ω |
| Contrôleur (sortie) | s− → s+ | 0 | −d·(V₊ − V₋) (source commandée) |

Les branches sans source sont « tamponnées » dans la matrice des conductances `G` ;
les sources ajoutent une inconnue de courant. On résout `A·x = z` avec
`numpy.linalg.solve`, une masse par sous-circuit indépendant. Le système est linéaire
à chaque pas car la vitesse ω du moteur vient du pas précédent.

Grandeurs dérivées : couple `C = k·I`, puissance d'une lampe `P = R·I²`,
luminosité `min(1, P / P_nominale)`. Le courant de chaque fil est obtenu en résolvant
la loi des nœuds sur le réseau de fils de chaque nœud (moindres carrés, solution de
norme minimale s'il y a des boucles de fils).

### Batterie

```
E(q) = V · (0,85 + 0,15·q) · min(1, q / 0,02)        q : état de charge (0 à 1)
dq/dt = −I / (3600 · C_Ah)
```

La tension baisse légèrement avec la charge, puis s'effondre sur les derniers 2 % :
le véhicule s'arrête quand la batterie est vide. En descente, le moteur peut
fonctionner en génératrice et recharger la batterie.

### Véhicule

```
F_motrice = n · C / r                 n : réduction, r : rayon de roue
ω_moteur  = n · v / r
m · dv/dt = F_motrice − m·g·sin θ − m·g·Crr·cos θ · signe(v) − ½·ρ·Cx·S·v·|v|
θ = arctan(h'(x)),   h(x) = x·tan(pente) + Σ hauteur·exp(−((x − position)/largeur)²)
```

Intégration par Euler semi-implicite. À l'arrêt, la résistance au roulement agit comme
une adhérence statique ; en roue libre, elle arrête le véhicule sans le faire reculer.
Un moteur qui n'entraîne aucune roue accélère son propre rotor (`J·dω/dt = C`).

## Tests

```bash
pytest
```

Près de 150 tests, dont les critères de réussite du cahier des charges :

| Critère | Test |
|---|---|
| 12 V sur 6 Ω → 2 A ; série ; parallèle ; circuit ouvert → 0 A | `tests/test_circuit.py` |
| Le véhicule avance interrupteur fermé, s'arrête quand on l'ouvre | `test_avance_interrupteur_ferme_et_s_arrete_quand_on_l_ouvre` |
| Le courant du moteur diminue quand la vitesse augmente | `test_courant_moteur_diminue_quand_la_vitesse_augmente` |
| Court-circuit ou borne libre → message, pas de plantage | `test_court_circuit_*`, `test_borne_libre_signalee` |
| Un véhicule sauvegardé se recharge à l'identique | `test_aller_retour_identique` |
| ≥ 30 images par seconde avec 15 composants | `tests/test_performances.py` |
| Extensions : variateur PWM, programmes, régulation PID | `tests/test_controleur.py`, `tests/test_regulateur.py` |

## Performances

```bash
python outils/mesure_performances.py
```

Avec un véhicule de 15 composants (deux batteries en série, deux moteurs, trois
lampes…) : environ **400 images par seconde** (2,5 ms par image, calcul et dessin),
pour une exigence de 30. Un pas de simulation coûte environ 0,1 ms.

## Outils

```bash
SDL_VIDEODRIVER=dummy python outils/captures.py   # captures d'écran de docs/
pip install -r requirements-dev.txt               # ajoute Pillow
SDL_VIDEODRIVER=dummy python outils/gif_demo.py   # docs/demo.gif
```

## Pistes d'extension

Panneau solaire, deuxième moteur avec direction, capteur de distance, niveaux avec
défis (monter une pente, parcourir une distance avec une batterie donnée), version web
en JavaScript.
