"""Composants du véhicule, bornes, fils et montage.

Ce module décrit uniquement les *données* : quels composants existent, quelles bornes
ils possèdent et comment elles sont reliées. Il ne fait aucun calcul électrique
(voir `circuit.py`) et ne dépend pas de pygame.
"""

from __future__ import annotations

from dataclasses import dataclass, field


# --------------------------------------------------------------------------------------
# Bornes et fils
# --------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Borne:
    """Point de connexion d'un composant, identifié par (id du composant, nom de borne)."""

    id_composant: int
    nom: str

    def __str__(self) -> str:
        return f"{self.id_composant}.{self.nom}"


@dataclass(frozen=True)
class Fil:
    """Fil reliant deux bornes. L'ordre des bornes n'a pas d'importance."""

    a: Borne
    b: Borne

    def relie(self, borne: Borne) -> bool:
        """Indique si le fil touche la borne donnée."""
        return borne in (self.a, self.b)

    def meme_liaison(self, autre: Fil) -> bool:
        """Deux fils sont équivalents s'ils relient les mêmes bornes (dans un sens ou l'autre)."""
        return {self.a, self.b} == {autre.a, autre.b}


# --------------------------------------------------------------------------------------
# Composants
# --------------------------------------------------------------------------------------

@dataclass
class Composant:
    """Classe de base. `x`, `y` : position dans l'éditeur (en pixels)."""

    x: float = 0.0
    y: float = 0.0
    id: int = -1  # attribué par le Montage

    # Noms des bornes électriques ; redéfini dans chaque sous-classe.
    NOMS_BORNES: tuple[str, ...] = field(default=(), init=False, repr=False)
    TYPE: str = field(default="composant", init=False, repr=False)

    @property
    def bornes(self) -> list[Borne]:
        return [Borne(self.id, nom) for nom in self.NOMS_BORNES]

    @property
    def est_electrique(self) -> bool:
        return len(self.NOMS_BORNES) > 0

    @property
    def libelle(self) -> str:
        """Nom lisible pour les messages, par exemple « batterie n°1 »."""
        return f"{NOMS_AFFICHES.get(self.TYPE, self.TYPE)} n°{self.id}"


@dataclass
class Batterie(Composant):
    """Source de tension continue avec résistance interne et capacité limitée.

    Bornes : « + » et « - ».
    """

    tension: float = 12.0          # V (force électromotrice à vide)
    r_interne: float = 0.05        # Ω
    capacite_ah: float = 0.5       # A·h (petite capacité : quelques minutes de démo)

    def __post_init__(self) -> None:
        self.NOMS_BORNES = ("+", "-")
        self.TYPE = "batterie"


@dataclass
class Interrupteur(Composant):
    """Interrupteur à deux bornes, ouvert ou fermé."""

    ferme: bool = False

    def __post_init__(self) -> None:
        self.NOMS_BORNES = ("a", "b")
        self.TYPE = "interrupteur"

    def basculer(self) -> None:
        """Ouvre l'interrupteur s'il est fermé, et inversement."""
        self.ferme = not self.ferme


@dataclass
class Resistance(Composant):
    """Résistance pure."""

    resistance: float = 10.0       # Ω

    def __post_init__(self) -> None:
        self.NOMS_BORNES = ("a", "b")
        self.TYPE = "resistance"


@dataclass
class Lampe(Composant):
    """Lampe modélisée comme une résistance ; sa luminosité dépend de la puissance reçue."""

    resistance: float = 12.0       # Ω
    puissance_nominale: float = 12.0  # W (puissance pour laquelle elle brille au maximum)

    def __post_init__(self) -> None:
        self.NOMS_BORNES = ("a", "b")
        self.TYPE = "lampe"


@dataclass
class MoteurDC(Composant):
    """Moteur à courant continu.

    Modèle électrique : résistance d'induit `r_induit` en série avec une force
    contre-électromotrice E = k·ω. Modèle mécanique : couple C = k·I.
    Bornes : « + » et « - ».
    """

    r_induit: float = 0.2          # Ω
    k: float = 0.05                # V·s/rad (= N·m/A)

    def __post_init__(self) -> None:
        self.NOMS_BORNES = ("+", "-")
        self.TYPE = "moteur"


@dataclass
class Chassis(Composant):
    """Châssis : porte la masse du véhicule et les paramètres mécaniques globaux."""

    masse: float = 60.0            # kg (petit kart)
    crr: float = 0.015             # coefficient de résistance au roulement
    cx_s: float = 0.5              # m² (coefficient de traînée × surface frontale)

    def __post_init__(self) -> None:
        self.TYPE = "chassis"


@dataclass
class Roue(Composant):
    """Roue. Elle est motrice si un moteur y est lié mécaniquement."""

    rayon: float = 0.3             # m
    reduction: float = 10.0        # rapport de réduction moteur → roue

    def __post_init__(self) -> None:
        self.TYPE = "roue"


@dataclass
class CapteurVitesse(Composant):
    """Capteur de vitesse du véhicule (codeur sur une roue), lu par les contrôleurs.

    Liaison logique : tout contrôleur du montage reçoit sa mesure, sans fil à tirer.
    """

    resolution: float = 0.05       # m/s (la mesure est arrondie à ce pas)

    def __post_init__(self) -> None:
        self.TYPE = "capteur"


@dataclass
class Controleur(Composant):
    """Microcontrôleur et étage de puissance PWM (modèle en valeur moyenne).

    Bornes d'alimentation « + » et « − », bornes de sortie « s+ » et « s− ».
    Le programme Python choisi calcule le rapport cyclique d ∈ [0, 1] :
    U_sortie = d · U_entrée, et le courant d'entrée vaut d · I_sortie.
    """

    programme: str = "demarrage_progressif"   # fichier programmes/<nom>.py
    consigne: float = 4.0                      # m/s, transmise au programme
    periode: float = 0.02                      # s, période d'exécution du programme
    kp: float = 0.5                            # gains transmis au programme (PID)
    ki: float = 0.5
    kd: float = 0.0

    def __post_init__(self) -> None:
        self.NOMS_BORNES = ("+", "-", "s+", "s-")
        self.TYPE = "controleur"


# Nom affiché de chaque type (les types eux-mêmes restent sans accent : ils servent
# d'identifiants dans les fichiers JSON).
NOMS_AFFICHES = {
    "resistance": "résistance",
    "chassis": "châssis",
    "controleur": "contrôleur",
    "capteur": "capteur de vitesse",
}

# Palette : type → classe. Sert à l'éditeur et à la sauvegarde.
PALETTE: dict[str, type[Composant]] = {
    "batterie": Batterie,
    "interrupteur": Interrupteur,
    "moteur": MoteurDC,
    "lampe": Lampe,
    "resistance": Resistance,
    "chassis": Chassis,
    "roue": Roue,
    "capteur": CapteurVitesse,
    "controleur": Controleur,
}


# --------------------------------------------------------------------------------------
# Montage
# --------------------------------------------------------------------------------------

class ErreurMontage(ValueError):
    """Opération invalide sur le montage (borne inconnue, fil en double...)."""


class Montage:
    """Ensemble des composants et des fils qui forment un véhicule."""

    def __init__(self) -> None:
        self.composants: dict[int, Composant] = {}
        self.fils: list[Fil] = []
        self._prochain_id = 1

    # ---- Composants ------------------------------------------------------------------

    def ajouter(self, composant: Composant) -> Composant:
        """Ajoute un composant et lui attribue un identifiant unique (sauf s'il en a déjà un)."""
        if composant.id < 0:
            composant.id = self._prochain_id
        elif composant.id in self.composants:
            raise ErreurMontage(f"Identifiant {composant.id} déjà utilisé")
        self._prochain_id = max(self._prochain_id, composant.id + 1)
        self.composants[composant.id] = composant
        return composant

    def supprimer(self, id_composant: int) -> None:
        """Supprime un composant ainsi que tous les fils reliés à ses bornes."""
        if id_composant not in self.composants:
            raise ErreurMontage(f"Composant {id_composant} introuvable")
        del self.composants[id_composant]
        self.fils = [f for f in self.fils
                     if f.a.id_composant != id_composant and f.b.id_composant != id_composant]

    def de_type(self, classe: type[Composant]) -> list[Composant]:
        """Liste des composants d'une classe donnée."""
        return [c for c in self.composants.values() if isinstance(c, classe)]

    # ---- Fils ------------------------------------------------------------------------

    def borne_existe(self, borne: Borne) -> bool:
        composant = self.composants.get(borne.id_composant)
        return composant is not None and borne.nom in composant.NOMS_BORNES

    def relier(self, a: Borne, b: Borne) -> Fil:
        """Crée un fil entre deux bornes existantes et distinctes."""
        for borne in (a, b):
            if not self.borne_existe(borne):
                raise ErreurMontage(f"Borne {borne} inexistante")
        if a == b:
            raise ErreurMontage("Impossible de relier une borne à elle-même")
        fil = Fil(a, b)
        if any(fil.meme_liaison(f) for f in self.fils):
            raise ErreurMontage(f"Les bornes {a} et {b} sont déjà reliées")
        self.fils.append(fil)
        return fil

    def supprimer_fil(self, fil: Fil) -> None:
        """Supprime un fil (reconnu dans un sens ou dans l'autre)."""
        for i, existant in enumerate(self.fils):
            if existant.meme_liaison(fil):
                del self.fils[i]
                return
        raise ErreurMontage("Fil introuvable")

    def fils_de(self, borne: Borne) -> list[Fil]:
        """Fils connectés à une borne."""
        return [f for f in self.fils if f.relie(borne)]

    def toutes_les_bornes(self) -> list[Borne]:
        return [b for c in self.composants.values() for b in c.bornes]
