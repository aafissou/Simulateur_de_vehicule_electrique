"""Boucle de simulation : couplage du circuit électrique et de la physique du véhicule.

À chaque pas de temps `DT` :
  1. on lit la vitesse angulaire ω de chaque moteur (pas précédent) ;
  2. on résout le circuit avec E = k·ω pour chaque moteur (circuit linéaire) ;
  3. on en déduit les couples C = k·I ;
  4. les moteurs liés à une roue font avancer le véhicule, qui fournit le nouveau ω ;
     les moteurs libres accélèrent leur propre rotor ;
  5. chaque batterie perd la charge I·dt (ou la regagne si le moteur freine en
     génératrice). Vide, sa tension tombe à 0 et le véhicule s'arrête.

Avant le calcul du circuit, chaque contrôleur exécute son programme (à sa période) :
il lit le capteur de vitesse et fixe son rapport cyclique d.

Lien mécanique : un moteur entraîne une roue s'il est posé à moins de
`DISTANCE_LIEN_MECANIQUE` pixels d'elle dans l'éditeur.

Ce module ne dépend pas de pygame.
"""

from __future__ import annotations

import math
from collections import deque

from .circuit import ResultatCircuit, couple, resoudre
from pathlib import Path

from .composants import Batterie, Borne, CapteurVitesse, Controleur, Montage, MoteurDC, Roue
from .physique import ParametresVehicule, Terrain, Vehicule
from .programmes import DOSSIER_PROGRAMMES, ErreurProgramme, charger_programme

DT = 1.0 / 120.0                  # s, pas de temps de la simulation
DISTANCE_LIEN_MECANIQUE = 80.0    # px, distance max moteur ↔ roue pour un lien mécanique
INERTIE_ROTOR = 1e-3              # kg·m², inertie d'un moteur qui tourne à vide


def roues_liees(montage: Montage) -> dict[int, Roue | None]:
    """Associe chaque moteur à la roue la plus proche dans le rayon de liaison (ou None)."""
    roues = montage.de_type(Roue)
    liens: dict[int, Roue | None] = {}
    for moteur in montage.de_type(MoteurDC):
        meilleure, d_min = None, DISTANCE_LIEN_MECANIQUE
        for roue in roues:
            d = math.hypot(roue.x - moteur.x, roue.y - moteur.y)
            if d <= d_min:
                meilleure, d_min = roue, d
        liens[moteur.id] = meilleure
    return liens


class Simulation:
    """État complet d'une simulation : montage, véhicule, terrain et temps écoulé."""

    def __init__(self, montage: Montage, terrain: Terrain | None = None,
                 dossier_programmes: Path = DOSSIER_PROGRAMMES) -> None:
        self.montage = montage
        self.terrain = terrain or Terrain()
        self.dossier_programmes = dossier_programmes
        self.reinitialiser()

    # ---- Initialisation --------------------------------------------------------------

    def reinitialiser(self) -> None:
        """Remet le véhicule à l'arrêt au départ et relit le montage."""
        self.temps = 0.0
        params = ParametresVehicule.depuis_montage(self.montage)
        self.vehicule = Vehicule(params, self.terrain) if params else None
        self.liens = roues_liees(self.montage)
        self.omega_libre: dict[int, float] = {}      # moteurs sans roue : vitesse propre
        self.charges: dict[int, float] = {b.id: 1.0 for b in self.montage.de_type(Batterie)}
        # Contrôleurs : rapport cyclique, mémoire du programme, instant du dernier appel
        self.commandes: dict[int, float] = {}
        self.memoires: dict[int, dict] = {}
        self.derniere_execution: dict[int, float] = {}
        self.erreurs_programmes: dict[int, str] = {}
        self.resultat: ResultatCircuit = resoudre(self.montage, self.vitesses_moteurs(),
                                                  self.charges, self.commandes)
        self.avertissements_mecaniques = self._diagnostic_mecanique()

    def relire_montage(self) -> None:
        """Prend en compte une modification du montage (ajout, fil, déplacement...) sans
        remettre le véhicule à zéro : sa position et sa vitesse sont conservées."""
        params = ParametresVehicule.depuis_montage(self.montage)
        if params is None:
            self.vehicule = None
        elif self.vehicule is None:
            self.vehicule = Vehicule(params, self.terrain)
        else:
            self.vehicule.params = params
        self.liens = roues_liees(self.montage)
        ids_batteries = {b.id for b in self.montage.de_type(Batterie)}
        self.charges = {i: self.charges.get(i, 1.0) for i in ids_batteries}
        ids_moteurs = {m.id for m in self.montage.de_type(MoteurDC)}
        self.omega_libre = {i: w for i, w in self.omega_libre.items() if i in ids_moteurs}
        ids_controleurs = {c.id for c in self.montage.de_type(Controleur)}
        for etat in (self.commandes, self.memoires, self.derniere_execution, self.erreurs_programmes):
            for i in list(etat):
                if i not in ids_controleurs:
                    del etat[i]
        self.avertissements_mecaniques = self._diagnostic_mecanique()
        self.actualiser_circuit()

    def actualiser_circuit(self) -> None:
        """Recalcule le circuit dans l'état actuel, sans faire avancer le temps
        (utile à l'arrêt, par exemple quand on bascule un interrupteur)."""
        self.resultat = resoudre(self.montage, self.vitesses_moteurs(), self.charges, self.commandes)

    def _diagnostic_mecanique(self) -> list[str]:
        messages = []
        if self.vehicule is None:
            messages.append("Véhicule incomplet : il faut un châssis et au moins une roue.")
        for moteur in self.montage.de_type(MoteurDC):
            if self.liens.get(moteur.id) is None:
                messages.append(f"{moteur.libelle} n'entraîne aucune roue : "
                                f"rapprochez-le d'une roue.")
        if self.montage.de_type(Controleur) and not self.montage.de_type(CapteurVitesse):
            messages.append("Aucun capteur de vitesse : les contrôleurs reçoivent vitesse = None.")
        return messages

    # ---- Accès -----------------------------------------------------------------------

    def vitesses_moteurs(self) -> dict[int, float]:
        """Vitesse angulaire actuelle de chaque moteur (rad/s)."""
        vitesses = {}
        for moteur in self.montage.de_type(MoteurDC):
            roue = self.liens.get(moteur.id)
            if roue is not None and self.vehicule is not None:
                vitesses[moteur.id] = roue.reduction * self.vehicule.etat.v / roue.rayon
            else:
                vitesses[moteur.id] = self.omega_libre.get(moteur.id, 0.0)
        return vitesses

    @property
    def vitesse(self) -> float:
        """Vitesse du véhicule (m/s), 0 s'il ne peut pas rouler."""
        return self.vehicule.etat.v if self.vehicule else 0.0

    @property
    def position(self) -> float:
        return self.vehicule.etat.x if self.vehicule else 0.0

    @property
    def erreurs(self) -> list[str]:
        """Erreurs du circuit et des programmes des contrôleurs."""
        return self.resultat.erreurs + list(self.erreurs_programmes.values())

    @property
    def avertissements(self) -> list[str]:
        return self.resultat.avertissements + self.avertissements_mecaniques

    @property
    def messages(self) -> list[str]:
        """Erreurs, puis avertissements électriques et mécaniques."""
        return self.erreurs + self.avertissements

    def vitesse_mesuree(self) -> float | None:
        """Mesure du capteur de vitesse (arrondie à sa résolution), None sans capteur."""
        capteurs = self.montage.de_type(CapteurVitesse)
        if not capteurs:
            return None
        resolution = capteurs[0].resolution
        v = self.vitesse
        return round(v / resolution) * resolution if resolution > 0 else v

    # ---- Intégration -----------------------------------------------------------------

    def _executer_controleurs(self) -> None:
        """Exécute le programme de chaque contrôleur dont la période est écoulée."""
        for ctrl in self.montage.de_type(Controleur):
            dernier = self.derniere_execution.get(ctrl.id)
            if dernier is not None and self.temps - dernier < ctrl.periode - 1e-12:
                continue
            try:
                tension = (self.resultat.tension(Borne(ctrl.id, "+"))
                           - self.resultat.tension(Borne(ctrl.id, "-")))
            except (KeyError, IndexError):
                tension = 0.0
            entrees = {
                "temps": self.temps,
                "dt": self.temps - dernier if dernier is not None else 0.0,
                "vitesse": self.vitesse_mesuree(),
                "consigne": ctrl.consigne,
                "tension": tension,
                "kp": ctrl.kp,
                "ki": ctrl.ki,
                "kd": ctrl.kd,
            }
            try:
                fonction = charger_programme(ctrl.programme, self.dossier_programmes)
                d = float(fonction(entrees, self.memoires.setdefault(ctrl.id, {})))
                if d != d:                      # NaN
                    raise ValueError("le programme a renvoyé NaN")
                self.commandes[ctrl.id] = min(1.0, max(0.0, d))
                self.erreurs_programmes.pop(ctrl.id, None)
            except ErreurProgramme as erreur:
                self.commandes[ctrl.id] = 0.0
                self.erreurs_programmes[ctrl.id] = f"{ctrl.libelle} : {erreur}"
            except Exception as erreur:  # noqa: BLE001 — un programme utilisateur peut tout lever
                self.commandes[ctrl.id] = 0.0
                self.erreurs_programmes[ctrl.id] = (
                    f"{ctrl.libelle} : erreur dans « {ctrl.programme} » : "
                    f"{type(erreur).__name__} : {erreur}")
            self.derniere_execution[ctrl.id] = self.temps

    def pas(self, dt: float = DT) -> None:
        """Un pas de temps couplé circuit → physique."""
        self._executer_controleurs()
        self.resultat = resoudre(self.montage, self.vitesses_moteurs(), self.charges, self.commandes)

        # Couple transmis aux roues, ramené à la roue de référence du véhicule.
        force_totale = 0.0
        for moteur in self.montage.de_type(MoteurDC):
            c = couple(moteur, self.resultat)
            roue = self.liens.get(moteur.id)
            if roue is not None and self.vehicule is not None:
                force_totale += roue.reduction * c / roue.rayon
            else:
                # Moteur libre : seul son rotor accélère (dω/dt = C / J).
                self.omega_libre[moteur.id] = self.omega_libre.get(moteur.id, 0.0) + c / INERTIE_ROTOR * dt

        self._decharger_batteries(dt)

        if self.vehicule is not None:
            p = self.vehicule.params
            couple_equivalent = force_totale * p.rayon_roue / p.reduction
            self.vehicule.pas(couple_equivalent, dt)
        self.temps += dt

    def _decharger_batteries(self, dt: float) -> None:
        """Met à jour l'état de charge : dQ = −I·dt, rapporté à la capacité (A·h → C)."""
        for batterie in self.montage.de_type(Batterie):
            capacite_coulombs = batterie.capacite_ah * 3600.0
            charge = self.charges.get(batterie.id, 1.0)
            if capacite_coulombs > 0:
                charge -= self.resultat.courant(batterie.id) * dt / capacite_coulombs
            self.charges[batterie.id] = min(1.0, max(0.0, charge))

    def mesures(self) -> dict[str, float]:
        """Grandeurs affichées dans les graphiques.

        - vitesse (km/h) ;
        - courant total débité par les batteries (A) ;
        - tension aux bornes de la première batterie (V) ;
        - charge moyenne des batteries (%).
        """
        batteries = self.montage.de_type(Batterie)
        courant = sum(self.resultat.courant(b.id) for b in batteries)
        tension = 0.0
        if batteries and self.resultat.tensions_noeuds.size:
            b = batteries[0]
            try:
                tension = (self.resultat.tension(Borne(b.id, "+"))
                           - self.resultat.tension(Borne(b.id, "-")))
            except (KeyError, IndexError):     # montage modifié depuis le dernier calcul
                tension = 0.0
        charge = 100.0 * sum(self.charge(b) for b in batteries) / len(batteries) if batteries else 0.0
        return {"vitesse": self.vitesse * 3.6, "courant": courant, "tension": tension, "charge": charge}

    def charge(self, batterie: Batterie) -> float:
        """État de charge d'une batterie (0 à 1)."""
        return self.charges.get(batterie.id, 1.0)

    def avancer(self, duree: float) -> None:
        """Avance de `duree` secondes en sous-pas de `DT` (appelé une fois par image)."""
        nb = max(1, round(duree / DT))
        for _ in range(nb):
            self.pas(duree / nb)


class Historique:
    """Mémorise les mesures des `duree` dernières secondes pour les graphiques."""

    def __init__(self, duree: float = 30.0) -> None:
        self.duree = duree
        self.temps: deque[float] = deque()
        self.valeurs: dict[str, deque[float]] = {}

    def ajouter(self, t: float, mesures: dict[str, float]) -> None:
        if self.temps and t < self.temps[-1]:
            self.vider()                        # la simulation a été réinitialisée
        self.temps.append(t)
        for nom, valeur in mesures.items():
            self.valeurs.setdefault(nom, deque()).append(valeur)
        while self.temps and self.temps[0] < t - self.duree:
            self.temps.popleft()
            for serie in self.valeurs.values():
                serie.popleft()

    def serie(self, nom: str) -> list[float]:
        return list(self.valeurs.get(nom, []))

    def vider(self) -> None:
        self.temps.clear()
        self.valeurs.clear()
