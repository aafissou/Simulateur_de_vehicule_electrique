"""Boucle de simulation : couplage du circuit électrique et de la physique du véhicule.

À chaque pas de temps `DT` :
  1. on lit la vitesse angulaire ω de chaque moteur (pas précédent) ;
  2. on résout le circuit avec E = k·ω pour chaque moteur (circuit linéaire) ;
  3. on en déduit les couples C = k·I ;
  4. les moteurs liés à une roue font avancer le véhicule, qui fournit le nouveau ω ;
     les moteurs libres accélèrent leur propre rotor ;
  5. chaque batterie perd la charge I·dt (ou la regagne si le moteur freine en
     génératrice). Vide, sa tension tombe à 0 et le véhicule s'arrête.

Lien mécanique : un moteur entraîne une roue s'il est posé à moins de
`DISTANCE_LIEN_MECANIQUE` pixels d'elle dans l'éditeur.

Ce module ne dépend pas de pygame.
"""

from __future__ import annotations

import math
from collections import deque

from .circuit import ResultatCircuit, couple, resoudre
from .composants import Batterie, Borne, Montage, MoteurDC, Roue
from .physique import ParametresVehicule, Terrain, Vehicule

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

    def __init__(self, montage: Montage, terrain: Terrain | None = None) -> None:
        self.montage = montage
        self.terrain = terrain or Terrain()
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
        self.resultat: ResultatCircuit = resoudre(self.montage, self.vitesses_moteurs(), self.charges)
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
        self.avertissements_mecaniques = self._diagnostic_mecanique()
        self.actualiser_circuit()

    def actualiser_circuit(self) -> None:
        """Recalcule le circuit dans l'état actuel, sans faire avancer le temps
        (utile à l'arrêt, par exemple quand on bascule un interrupteur)."""
        self.resultat = resoudre(self.montage, self.vitesses_moteurs(), self.charges)

    def _diagnostic_mecanique(self) -> list[str]:
        messages = []
        if self.vehicule is None:
            messages.append("Véhicule incomplet : il faut un châssis et au moins une roue.")
        for moteur in self.montage.de_type(MoteurDC):
            if self.liens.get(moteur.id) is None:
                messages.append(f"{moteur.libelle} n'entraîne aucune roue : "
                                f"rapprochez-le d'une roue.")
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
    def messages(self) -> list[str]:
        """Erreurs du circuit, puis avertissements électriques et mécaniques."""
        return self.resultat.erreurs + self.resultat.avertissements + self.avertissements_mecaniques

    # ---- Intégration -----------------------------------------------------------------

    def pas(self, dt: float = DT) -> None:
        """Un pas de temps couplé circuit → physique."""
        self.resultat = resoudre(self.montage, self.vitesses_moteurs(), self.charges)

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
