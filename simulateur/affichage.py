"""Dessin pygame : composants, palette et éléments d'interface.

Ce module ne contient que du rendu : aucune logique de simulation ni d'édition.
"""

from __future__ import annotations

import math

import pygame

from . import config
from .composants import (
    NOMS_AFFICHES, Batterie, CapteurVitesse, Chassis, Composant, Controleur, Interrupteur, Lampe, MoteurDC,
    Resistance, Roue,
)

# --------------------------------------------------------------------------------------
# Géométrie des composants dans l'éditeur
# --------------------------------------------------------------------------------------

TAILLE_PAR_DEFAUT = (84, 44)
TAILLES = {
    "chassis": (150, 30),
    "roue": (46, 46),
    "capteur": (60, 40),
    "controleur": (100, 64),
}
RAYON_BORNE = 6


def taille(composant: Composant) -> tuple[int, int]:
    return TAILLES.get(composant.TYPE, TAILLE_PAR_DEFAUT)


def rect_composant(composant: Composant) -> pygame.Rect:
    """Rectangle occupé par le composant ; (x, y) est son centre."""
    l, h = taille(composant)
    return pygame.Rect(round(composant.x - l / 2), round(composant.y - h / 2), l, h)


def position_borne(composant: Composant, nom: str) -> tuple[float, float]:
    """Position à l'écran d'une borne : à gauche / à droite du composant.

    Deux bornes : la première à gauche, la seconde à droite.
    Quatre bornes : les deux premières à gauche (haut, bas), les deux autres à droite.
    """
    l, h = taille(composant)
    noms = composant.NOMS_BORNES
    i = noms.index(nom)
    if len(noms) <= 2:
        dx = -l / 2 if i == 0 else l / 2
        return composant.x + dx, composant.y
    cote = -1 if i < len(noms) // 2 else 1
    rang = i % (len(noms) // 2)
    dy = (rang - 0.5) * h * 0.5
    return composant.x + cote * l / 2, composant.y + dy


# --------------------------------------------------------------------------------------
# Texte
# --------------------------------------------------------------------------------------

_polices: dict[int, pygame.font.Font] = {}


def police(taille_pt: int = 20) -> pygame.font.Font:
    """Police par défaut de pygame, mise en cache par taille."""
    if not pygame.font.get_init():
        pygame.font.init()
    if not _polices:
        # Les polices deviennent invalides après pygame.quit() : on vide alors le cache.
        pygame.register_quit(_polices.clear)
    if taille_pt not in _polices:
        _polices[taille_pt] = pygame.font.Font(None, taille_pt)
    return _polices[taille_pt]


def texte(surface: pygame.Surface, contenu: str, pos: tuple[float, float],
          couleur=config.COULEUR_TEXTE, taille_pt: int = 20, centre: bool = False) -> pygame.Rect:
    image = police(taille_pt).render(contenu, True, couleur)
    rect = image.get_rect()
    if centre:
        rect.center = (round(pos[0]), round(pos[1]))
    else:
        rect.topleft = (round(pos[0]), round(pos[1]))
    surface.blit(image, rect)
    return rect


def couper(contenu: str, largeur_max: int, taille_pt: int = 20) -> list[str]:
    """Découpe un texte en lignes qui tiennent dans `largeur_max` pixels."""
    lignes, courante = [], ""
    for mot in contenu.split():
        essai = f"{courante} {mot}".strip()
        if police(taille_pt).size(essai)[0] <= largeur_max or not courante:
            courante = essai
        else:
            lignes.append(courante)
            courante = mot
    if courante:
        lignes.append(courante)
    return lignes


def nombre(valeur: float, decimales: int = 2) -> str:
    """Nombre au format français (virgule décimale), sans zéros inutiles."""
    s = f"{valeur:.{decimales}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(".", ",")


def etiquette(composant: Composant) -> str:
    """Courte description affichée sous le composant."""
    if isinstance(composant, Batterie):
        return f"{nombre(composant.tension)} V"
    if isinstance(composant, (Resistance, Lampe)):
        return f"{nombre(composant.resistance)} Ω"
    if isinstance(composant, Interrupteur):
        return "fermé" if composant.ferme else "ouvert"
    if isinstance(composant, MoteurDC):
        return f"k={nombre(composant.k, 3)}"
    if isinstance(composant, Chassis):
        return f"{nombre(composant.masse, 0)} kg"
    if isinstance(composant, Roue):
        return f"r={nombre(composant.rayon)} m"
    if isinstance(composant, Controleur):
        return composant.programme
    if isinstance(composant, CapteurVitesse):
        return "vitesse"
    return ""


# --------------------------------------------------------------------------------------
# Composants
# --------------------------------------------------------------------------------------

def dessiner_composant(surface: pygame.Surface, composant: Composant,
                       selectionne: bool = False, luminosite: float = 0.0,
                       charge: float | None = None) -> None:
    """Dessine un composant avec son symbole, son étiquette et ses bornes.

    `luminosite` (0 à 1) : éclat d'une lampe. `charge` (0 à 1) : jauge d'une batterie.
    """
    rect = rect_composant(composant)
    couleur = config.COULEURS_COMPOSANTS.get(composant.TYPE, (120, 120, 120))
    cx, cy = rect.center

    if isinstance(composant, Roue):
        pygame.draw.circle(surface, couleur, rect.center, rect.width // 2)
        pygame.draw.circle(surface, (150, 150, 155), rect.center, rect.width // 2, 3)
        pygame.draw.circle(surface, (150, 150, 155), rect.center, 5)
    elif isinstance(composant, Lampe):
        pygame.draw.rect(surface, config.COULEUR_ZONE, rect, border_radius=8)
        if luminosite > 0.01:
            halo = pygame.Surface((90, 90), pygame.SRCALPHA)
            alpha = int(40 + 160 * luminosite)
            pygame.draw.circle(halo, (255, 230, 120, alpha), (45, 45), int(18 + 12 * luminosite))
            surface.blit(halo, (cx - 45, cy - 45))
        fond = _melange((60, 60, 60), (255, 240, 150), luminosite)
        pygame.draw.circle(surface, fond, rect.center, 14)
        pygame.draw.circle(surface, couleur, rect.center, 14, 2)
        d = 10 / math.sqrt(2)
        pygame.draw.line(surface, couleur, (cx - d, cy - d), (cx + d, cy + d), 2)
        pygame.draw.line(surface, couleur, (cx - d, cy + d), (cx + d, cy - d), 2)
    else:
        pygame.draw.rect(surface, config.COULEUR_ZONE, rect, border_radius=8)
        pygame.draw.rect(surface, couleur, rect, 2, border_radius=8)
        _symbole(surface, composant, rect, couleur)

    if charge is not None:
        jauge = pygame.Rect(rect.x + 8, rect.y - 9, rect.width - 16, 5)
        pygame.draw.rect(surface, config.COULEUR_BORD, jauge)
        couleur_jauge = config.COULEUR_OK if charge > 0.3 else (
            config.COULEUR_AVERTISSEMENT if charge > 0.1 else config.COULEUR_ERREUR)
        pygame.draw.rect(surface, couleur_jauge, (jauge.x, jauge.y, round(jauge.width * charge), jauge.height))

    if selectionne:
        pygame.draw.rect(surface, config.COULEUR_SELECTION, rect.inflate(8, 8), 2, border_radius=10)

    texte(surface, etiquette(composant), (cx, rect.bottom + 10),
          config.COULEUR_TEXTE_DISCRET, 18, centre=True)

    for borne in composant.bornes:
        dessiner_borne(surface, position_borne(composant, borne.nom), borne.nom)


def epaisseur_fil(courant: float) -> int:
    """Épaisseur du fil (px) selon l'intensité : 2 px sans courant, jusqu'à 8 px."""
    return 2 + min(6, round(abs(courant) / 5))


def dessiner_fil(surface: pygame.Surface, a: tuple[float, float], b: tuple[float, float],
                 courant: float = 0.0, selectionne: bool = False) -> None:
    """Fil droit entre deux points ; plus épais et coloré quand un courant le parcourt."""
    if abs(courant) > 1e-3:
        intensite = min(1.0, 0.55 + abs(courant) / 20)
        couleur = _melange(config.COULEUR_FIL, config.COULEUR_COURANT, intensite)
    else:
        couleur = config.COULEUR_FIL
    if selectionne:
        pygame.draw.line(surface, config.COULEUR_SELECTION, a, b, epaisseur_fil(courant) + 4)
    pygame.draw.line(surface, couleur, a, b, epaisseur_fil(courant))


def dessiner_borne(surface: pygame.Surface, pos: tuple[float, float], nom: str,
                   survolee: bool = False) -> None:
    couleur = config.COULEUR_BORNE_SURVOL if survolee else config.COULEUR_BORNE
    pygame.draw.circle(surface, couleur, (round(pos[0]), round(pos[1])),
                       RAYON_BORNE + (2 if survolee else 0))
    pygame.draw.circle(surface, config.COULEUR_FOND, (round(pos[0]), round(pos[1])), 2)
    if nom in ("+", "-", "s+", "s-"):
        texte(surface, nom.replace("-", "−"), (pos[0], pos[1] - 14),
              config.COULEUR_TEXTE_DISCRET, 16, centre=True)


def _symbole(surface, composant, rect, couleur) -> None:
    cx, cy = rect.center
    if isinstance(composant, Batterie):
        pygame.draw.line(surface, couleur, (cx - 5, cy - 14), (cx - 5, cy + 14), 3)
        pygame.draw.line(surface, couleur, (cx + 5, cy - 8), (cx + 5, cy + 8), 5)
    elif isinstance(composant, Interrupteur):
        pygame.draw.circle(surface, couleur, (cx - 16, cy + 4), 3)
        pygame.draw.circle(surface, couleur, (cx + 16, cy + 4), 3)
        fin = (cx + 16, cy + 4) if composant.ferme else (cx + 12, cy - 12)
        pygame.draw.line(surface, couleur, (cx - 16, cy + 4), fin, 3)
    elif isinstance(composant, MoteurDC):
        pygame.draw.circle(surface, couleur, rect.center, 15, 2)
        texte(surface, "M", rect.center, couleur, 24, centre=True)
    elif isinstance(composant, Resistance):
        points = [(cx - 22 + 44 * i / 8, cy + (0 if i in (0, 8) else (-8 if i % 2 else 8)))
                  for i in range(9)]
        pygame.draw.lines(surface, couleur, False, points, 2)
    elif isinstance(composant, Chassis):
        texte(surface, "châssis", rect.center, couleur, 20, centre=True)
    elif isinstance(composant, Controleur):
        texte(surface, "µC", (cx, cy - 8), couleur, 26, centre=True)
        texte(surface, "PWM", (cx, cy + 14), couleur, 16, centre=True)
    elif isinstance(composant, CapteurVitesse):
        pygame.draw.circle(surface, couleur, (cx - 8, cy), 9, 2)
        pygame.draw.line(surface, couleur, (cx - 8, cy), (cx - 2, cy - 6), 2)
        texte(surface, "v", (cx + 12, cy), couleur, 22, centre=True)
    else:
        texte(surface, NOMS_AFFICHES.get(composant.TYPE, composant.TYPE), rect.center, couleur, 18, centre=True)


def _melange(c1, c2, t: float):
    t = min(1.0, max(0.0, t))
    return tuple(round(a + (b - a) * t) for a, b in zip(c1, c2))


# --------------------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------------------

def rects_palette(types: list[str]) -> list[tuple[str, pygame.Rect]]:
    """Position de chaque case de la palette."""
    x, y, l, _ = config.ZONE_PALETTE
    return [(t, pygame.Rect(x + 10, y + 12 + i * 56, l - 20, 46)) for i, t in enumerate(types)]


def dessiner_palette(surface: pygame.Surface, types: list[str]) -> None:
    pygame.draw.rect(surface, config.COULEUR_ZONE, config.ZONE_PALETTE)
    for type_, rect in rects_palette(types):
        couleur = config.COULEURS_COMPOSANTS.get(type_, (120, 120, 120))
        pygame.draw.rect(surface, config.COULEUR_FOND, rect, border_radius=6)
        pygame.draw.rect(surface, couleur, rect, 2, border_radius=6)
        nom = {"capteur": "capteur"}.get(type_, NOMS_AFFICHES.get(type_, type_))
        texte(surface, nom, rect.center, config.COULEUR_TEXTE, 20, centre=True)


def dessiner_zone(surface: pygame.Surface, zone, titre: str | None = None) -> None:
    pygame.draw.rect(surface, config.COULEUR_ZONE, zone)
    pygame.draw.rect(surface, config.COULEUR_BORD, zone, 1)
    if titre:
        texte(surface, titre, (zone[0] + 8, zone[1] + 6), config.COULEUR_TEXTE_DISCRET, 18)


# --------------------------------------------------------------------------------------
# Boutons
# --------------------------------------------------------------------------------------

class Bouton:
    """Bouton rectangulaire de la barre d'outils."""

    def __init__(self, rect, libelle: str, action, actif=lambda: True) -> None:
        self.rect = pygame.Rect(rect)
        self.libelle = libelle
        self.action = action        # fonction appelée au clic
        self.actif = actif          # fonction : le bouton est-il cliquable ?

    def contient(self, pos) -> bool:
        return self.rect.collidepoint(pos)

    def cliquer(self) -> None:
        if self.actif():
            self.action()

    def dessiner(self, surface: pygame.Surface, survole: bool = False) -> None:
        actif = self.actif()
        fond = config.COULEUR_BORD if (survole and actif) else config.COULEUR_ZONE
        pygame.draw.rect(surface, fond, self.rect, border_radius=6)
        pygame.draw.rect(surface, config.COULEUR_BORD, self.rect, 1, border_radius=6)
        couleur = config.COULEUR_TEXTE if actif else config.COULEUR_TEXTE_DISCRET
        texte(surface, self.libelle, self.rect.center, couleur, 20, centre=True)


# --------------------------------------------------------------------------------------
# Vue de la route
# --------------------------------------------------------------------------------------

PIXELS_PAR_METRE = 30
COULEUR_CIEL = (36, 42, 56)
COULEUR_SOL = (70, 85, 60)
COULEUR_ROUTE = (110, 110, 115)
COULEUR_CAISSE = (80, 130, 200)


def dessiner_route(surface: pygame.Surface, zone, simulation) -> None:
    """Vue de côté : le terrain défile, la caméra suit le véhicule."""
    zone = pygame.Rect(zone)
    ancien_clip = surface.get_clip()
    surface.set_clip(zone)
    pygame.draw.rect(surface, COULEUR_CIEL, zone)

    terrain = simulation.terrain
    x_vehicule = simulation.position
    h_vehicule = terrain.hauteur(x_vehicule)
    base_y = zone.y + zone.height * 0.62     # hauteur écran du véhicule
    centre_x = zone.x + zone.width * 0.35

    def ecran(x: float, h: float) -> tuple[float, float]:
        return (centre_x + (x - x_vehicule) * PIXELS_PAR_METRE,
                base_y - (h - h_vehicule) * PIXELS_PAR_METRE)

    # Sol
    x_min = x_vehicule - (centre_x - zone.x) / PIXELS_PAR_METRE - 1
    x_max = x_vehicule + (zone.right - centre_x) / PIXELS_PAR_METRE + 1
    nb = 120
    profil = [ecran(x_min + (x_max - x_min) * i / nb, terrain.hauteur(x_min + (x_max - x_min) * i / nb))
              for i in range(nb + 1)]
    pygame.draw.polygon(surface, COULEUR_SOL, profil + [(zone.right + 10, zone.bottom + 10),
                                                        (zone.x - 10, zone.bottom + 10)])
    pygame.draw.lines(surface, COULEUR_ROUTE, False, profil, 4)

    # Repères de distance tous les 5 m
    premier = math.ceil(x_min / 5) * 5
    for x in range(int(premier), int(x_max) + 1, 5):
        px, py = ecran(x, terrain.hauteur(x))
        pygame.draw.line(surface, config.COULEUR_TEXTE_DISCRET, (px, py), (px, py + 10), 2)
        texte(surface, f"{x} m", (px, py + 20), config.COULEUR_TEXTE_DISCRET, 16, centre=True)

    if simulation.vehicule is None:
        texte(surface, "Ajoutez un châssis et une roue pour que le véhicule roule.",
              (zone.centerx, zone.y + 40), config.COULEUR_AVERTISSEMENT, 22, centre=True)
    else:
        _dessiner_vehicule(surface, simulation, ecran)

    # Indicateurs
    v = simulation.vitesse
    texte(surface, f"v = {nombre(v * 3.6, 1)} km/h   x = {nombre(x_vehicule, 1)} m   "
                   f"t = {nombre(simulation.temps, 1)} s   pente = {nombre(terrain.pente_deg, 0)}°",
          (zone.x + 10, zone.y + 8), config.COULEUR_TEXTE, 20)
    surface.set_clip(ancien_clip)
    pygame.draw.rect(surface, config.COULEUR_BORD, zone, 1)


def _dessiner_vehicule(surface, simulation, ecran) -> None:
    vehicule = simulation.vehicule
    terrain = simulation.terrain
    x = vehicule.etat.x
    r = max(0.15, min(0.6, vehicule.params.rayon_roue))   # rayon dessiné (borné pour rester lisible)
    empattement = 1.6
    theta = terrain.angle(x)
    cos_t, sin_t = math.cos(theta), math.sin(theta)

    roues = []
    for dx in (-empattement / 2, empattement / 2):
        xr = x + dx * cos_t
        roues.append((xr, terrain.hauteur(xr) + r))

    # Caisse : rectangle incliné posé sur les roues
    milieu_x = (roues[0][0] + roues[1][0]) / 2
    milieu_h = (roues[0][1] + roues[1][1]) / 2
    def point(avant: float, haut: float):
        return ecran(milieu_x + avant * cos_t - haut * sin_t, milieu_h + avant * sin_t + haut * cos_t)
    caisse = [point(-1.1, 0.05), point(1.1, 0.05), point(1.0, 0.55), point(-0.6, 0.75), point(-1.1, 0.55)]
    pygame.draw.polygon(surface, COULEUR_CAISSE, caisse)
    pygame.draw.polygon(surface, (40, 70, 120), caisse, 2)

    # Roues avec un rayon qui tourne pour visualiser la rotation
    angle_roue = -x / vehicule.params.rayon_roue
    for xr, hr in roues:
        centre = ecran(xr, hr)
        rayon_px = r * PIXELS_PAR_METRE
        pygame.draw.circle(surface, (30, 30, 32), centre, rayon_px)
        pygame.draw.circle(surface, (160, 160, 165), centre, rayon_px, 2)
        for k in range(3):
            a = angle_roue + k * 2 * math.pi / 3
            fin = (centre[0] + rayon_px * 0.8 * math.cos(a), centre[1] + rayon_px * 0.8 * math.sin(a))
            pygame.draw.line(surface, (160, 160, 165), centre, fin, 2)


# --------------------------------------------------------------------------------------
# Graphiques temps réel
# --------------------------------------------------------------------------------------

# (clé de mesure, titre, unité, couleur)
GRAPHIQUES = [
    ("vitesse", "Vitesse", "km/h", (110, 200, 120)),
    ("courant", "Courant batterie", "A", (80, 200, 255)),
    ("tension", "Tension batterie", "V", (240, 180, 70)),
    ("charge", "Charge restante", "%", (200, 120, 220)),
]


def dessiner_graphiques(surface: pygame.Surface, zone, historique) -> None:
    """Quatre courbes (2 × 2) sur les dernières secondes de simulation."""
    zone = pygame.Rect(zone)
    dessiner_zone(surface, zone)
    marge = 6
    l = (zone.width - 3 * marge) // 2
    h = (zone.height - 3 * marge) // 2
    for i, (cle, titre, unite, couleur) in enumerate(GRAPHIQUES):
        rect = pygame.Rect(zone.x + marge + (i % 2) * (l + marge),
                           zone.y + marge + (i // 2) * (h + marge), l, h)
        _dessiner_courbe(surface, rect, list(historique.temps), historique.serie(cle),
                         titre, unite, couleur, historique.duree)


def _dessiner_courbe(surface, rect, temps, valeurs, titre, unite, couleur, duree) -> None:
    pygame.draw.rect(surface, config.COULEUR_FOND, rect, border_radius=4)
    actuelle = valeurs[-1] if valeurs else 0.0
    texte(surface, titre, (rect.x + 6, rect.y + 4), config.COULEUR_TEXTE_DISCRET, 16)
    texte(surface, f"{nombre(actuelle, 1)} {unite}", (rect.right - 6 - police(18).size(
        f"{nombre(actuelle, 1)} {unite}")[0], rect.y + 4), couleur, 18)

    trace = pygame.Rect(rect.x + 30, rect.y + 22, rect.width - 36, rect.height - 30)
    # Échelle verticale : inclut toujours 0, arrondie pour rester stable.
    v_min = min([0.0] + valeurs)
    v_max = max([0.0] + valeurs)
    if v_max - v_min < 1e-9:
        v_max = v_min + 1.0
    v_max = _arrondi_superieur(v_max)
    v_min = -_arrondi_superieur(-v_min) if v_min < 0 else 0.0

    def y_de(v: float) -> float:
        return trace.bottom - (v - v_min) / (v_max - v_min) * trace.height

    pygame.draw.line(surface, config.COULEUR_BORD, (trace.x, y_de(0)), (trace.right, y_de(0)))
    texte(surface, nombre(v_max, 1), (rect.x + 3, trace.y - 4), config.COULEUR_TEXTE_DISCRET, 14)
    if v_min < 0:
        texte(surface, nombre(v_min, 1), (rect.x + 3, trace.bottom - 8), config.COULEUR_TEXTE_DISCRET, 14)

    if len(valeurs) >= 2:
        t_fin = temps[-1]
        t_debut = t_fin - duree
        points = [(trace.x + (t - t_debut) / duree * trace.width, y_de(v)) for t, v in zip(temps, valeurs)]
        pygame.draw.lines(surface, couleur, False, points, 2)


def _arrondi_superieur(v: float) -> float:
    """Arrondit v > 0 vers le haut à une valeur « ronde » (1 ; 1,5 ; 2 ; 2,5 ; 3 ; 4 ; 5 ;
    6 ; 8 × 10ⁿ) pour une échelle lisible et stable."""
    if v <= 0:
        return 0.0
    puissance = 10 ** math.floor(math.log10(v))
    for facteur in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if v <= facteur * puissance:
            return facteur * puissance
    return 10 * puissance
