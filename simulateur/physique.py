"""Physique longitudinale du véhicule et profil du terrain.

Le véhicule est réduit à un point qui suit le profil du terrain h(x). On intègre :

    m · dv/dt = F_motrice − m·g·sin θ − F_roulement − ½·ρ·Cx·S·v·|v|

avec F_roulement = m·g·Crr·cos θ, opposée au mouvement, et θ l'angle de la route.

Transmission (rapport de réduction n, rayon de roue r) :

    F_motrice = n · C / r          ω_moteur = n · v / r

Intégration : Euler semi-implicite (on met à jour v puis x avec le nouveau v).
L'inertie de rotation des roues et du moteur est négligée devant la masse du véhicule.

Ce module ne dépend ni du circuit ni de pygame.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .composants import Chassis, Montage, Roue

G = 9.81          # m/s², pesanteur
RHO_AIR = 1.2     # kg/m³, masse volumique de l'air
VITESSE_NULLE = 1e-6  # m/s, en dessous le véhicule est considéré à l'arrêt


# --------------------------------------------------------------------------------------
# Terrain
# --------------------------------------------------------------------------------------

@dataclass
class Bosse:
    """Bosse en cloche (gaussienne) : h(x) = hauteur · exp(−((x − position) / largeur)²)."""

    position: float   # m
    hauteur: float    # m (négative pour un creux)
    largeur: float    # m


@dataclass
class Terrain:
    """Route : pente constante éventuellement agrémentée de bosses."""

    pente_deg: float = 0.0
    bosses: list[Bosse] = field(default_factory=list)

    @staticmethod
    def bosses_par_defaut() -> list[Bosse]:
        """Quelques bosses et creux répartis sur les 200 premiers mètres."""
        return [Bosse(15, 0.4, 2.0), Bosse(35, 0.8, 4.0), Bosse(55, -0.5, 3.0),
                Bosse(80, 1.2, 6.0), Bosse(110, 0.5, 2.5), Bosse(140, 1.5, 8.0),
                Bosse(175, -0.8, 5.0)]

    def hauteur(self, x: float) -> float:
        """Altitude de la route (m) à l'abscisse x."""
        h = x * math.tan(math.radians(self.pente_deg))
        for b in self.bosses:
            h += b.hauteur * math.exp(-((x - b.position) / b.largeur) ** 2)
        return h

    def derivee(self, x: float) -> float:
        """Pente locale dh/dx (sans unité)."""
        d = math.tan(math.radians(self.pente_deg))
        for b in self.bosses:
            u = (x - b.position) / b.largeur
            d += b.hauteur * math.exp(-u * u) * (-2.0 * u / b.largeur)
        return d

    def angle(self, x: float) -> float:
        """Angle θ de la route (rad), positif en montée."""
        return math.atan(self.derivee(x))


# --------------------------------------------------------------------------------------
# Véhicule
# --------------------------------------------------------------------------------------

@dataclass
class ParametresVehicule:
    masse: float = 60.0         # kg
    crr: float = 0.015          # coefficient de résistance au roulement
    cx_s: float = 0.5           # m²
    rayon_roue: float = 0.3     # m
    reduction: float = 10.0     # rapport de réduction moteur → roue

    @classmethod
    def depuis_montage(cls, montage: Montage) -> ParametresVehicule | None:
        """Lit les paramètres dans le châssis et la première roue du montage.

        Renvoie None si le montage n'a pas de châssis ou pas de roue : il ne peut pas rouler.
        """
        chassis = montage.de_type(Chassis)
        roues = montage.de_type(Roue)
        if not chassis or not roues:
            return None
        c, r = chassis[0], roues[0]
        return cls(masse=c.masse, crr=c.crr, cx_s=c.cx_s,
                   rayon_roue=r.rayon, reduction=r.reduction)


@dataclass
class EtatVehicule:
    x: float = 0.0     # m, abscisse horizontale
    v: float = 0.0     # m/s, vitesse le long de la route (positive vers l'avant)


class Vehicule:
    """Dynamique longitudinale d'un véhicule sur un terrain."""

    def __init__(self, params: ParametresVehicule | None = None,
                 terrain: Terrain | None = None) -> None:
        self.params = params or ParametresVehicule()
        self.terrain = terrain or Terrain()
        self.etat = EtatVehicule()

    # ---- Transmission ----------------------------------------------------------------

    def omega_moteur(self) -> float:
        """Vitesse angulaire du moteur (rad/s) : ω = n · v / r."""
        return self.params.reduction * self.etat.v / self.params.rayon_roue

    def force_motrice(self, couple_moteur: float) -> float:
        """Force à la roue (N) produite par un couple moteur (N·m) : F = n · C / r."""
        return self.params.reduction * couple_moteur / self.params.rayon_roue

    # ---- Forces ----------------------------------------------------------------------

    def force_pesanteur(self) -> float:
        """Composante du poids le long de la route (N), négative en montée."""
        return -self.params.masse * G * math.sin(self.terrain.angle(self.etat.x))

    def force_roulement_max(self) -> float:
        """Intensité de la résistance au roulement (N), toujours positive."""
        return self.params.masse * G * self.params.crr * math.cos(self.terrain.angle(self.etat.x))

    def force_trainee(self) -> float:
        """Traînée aérodynamique (N), opposée à la vitesse."""
        v = self.etat.v
        return -0.5 * RHO_AIR * self.params.cx_s * v * abs(v)

    # ---- Intégration -----------------------------------------------------------------

    def pas(self, couple_moteur: float, dt: float) -> None:
        """Avance la simulation de `dt` secondes avec le couple moteur total donné."""
        p, etat = self.params, self.etat
        f_moteur = self.force_motrice(couple_moteur)
        f_ext = f_moteur + self.force_pesanteur()
        f_roul = self.force_roulement_max()

        if abs(etat.v) < VITESSE_NULLE:
            # À l'arrêt : le roulement agit comme une adhérence statique tant que les
            # autres forces ne la dépassent pas.
            if abs(f_ext) <= f_roul:
                etat.v = 0.0
                return
            f_totale = f_ext - math.copysign(f_roul, f_ext)
        else:
            f_totale = f_ext - math.copysign(f_roul, etat.v) + self.force_trainee()

        v_avant = etat.v
        etat.v += f_totale / p.masse * dt
        # Le roulement et la traînée peuvent arrêter le véhicule mais pas l'inverser :
        # si le signe change pendant le pas, on s'arrête et le pas suivant décidera.
        if v_avant != 0.0 and v_avant * etat.v < 0.0:
            etat.v = 0.0

        # Déplacement horizontal : la vitesse est portée par la route inclinée.
        etat.x += etat.v * math.cos(self.terrain.angle(etat.x)) * dt

    def reinitialiser(self, x: float = 0.0) -> None:
        self.etat = EtatVehicule(x=x)
