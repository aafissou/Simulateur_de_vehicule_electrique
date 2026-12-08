"""Éditeur de montage : palette, glisser-déposer, fils et suppression.

Utilisation (souris) :
  - glisser une case de la palette vers le plan de montage pour poser un composant ;
  - glisser un composant pour le déplacer ; le lâcher hors du plan le supprime ;
  - clic sur un interrupteur : l'ouvrir ou le fermer ;
  - clic sur une borne puis sur une autre : tirer un fil (Échap ou clic dans le vide
    pour annuler) ;
  - clic sur un fil : le sélectionner ;
  - clic droit sur un composant ou un fil, ou touche Suppr sur la sélection : le supprimer.

L'éditeur modifie le `Montage` et lève le drapeau `structure_modifiee` quand la
simulation doit relire le montage (ajout, suppression, déplacement).
"""

from __future__ import annotations

import math
import time

import pygame

from . import affichage, config
from .composants import PALETTE, Borne, Composant, ErreurMontage, Fil, Interrupteur, Montage

SEUIL_CLIC = 5          # px : en dessous, un appui-relâché est un clic et non un glissement
RAYON_PRISE_BORNE = 10  # px : distance de capture d'une borne
RAYON_PRISE_FIL = 6     # px : distance de capture d'un fil
DUREE_MESSAGE = 3.0     # s : durée d'affichage d'un message de l'éditeur


def distance_segment(p, a, b) -> float:
    """Distance du point p au segment [a, b]."""
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    longueur2 = dx * dx + dy * dy
    t = 0.0 if longueur2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / longueur2))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


class Editeur:
    def __init__(self, montage: Montage) -> None:
        self.montage = montage
        self.zone = pygame.Rect(config.ZONE_EDITEUR)
        self.types_palette = list(PALETTE)
        self.selection: Composant | None = None
        self.glisse: Composant | None = None
        self.decalage = (0.0, 0.0)
        self.depart_appui = (0, 0)
        self.depuis_palette = False
        self.souris = (0, 0)
        self.structure_modifiee = False
        self.fil_en_cours: Borne | None = None
        self.fil_selectionne: Fil | None = None
        self.message = ""
        self.instant_message = 0.0

    def changer_montage(self, montage: Montage) -> None:
        """Remplace le montage édité (chargement d'un fichier, par exemple)."""
        self.montage = montage
        self.selection = None
        self.glisse = None
        self.fil_en_cours = None
        self.fil_selectionne = None
        self.structure_modifiee = True

    def afficher_message(self, message: str) -> None:
        self.message = message
        self.instant_message = time.monotonic()

    # ---- Recherche sous la souris ----------------------------------------------------

    def composant_sous(self, pos) -> Composant | None:
        """Composant sous la souris (le dernier posé est au-dessus)."""
        for composant in reversed(list(self.montage.composants.values())):
            if affichage.rect_composant(composant).collidepoint(pos):
                return composant
        return None

    def position_borne(self, borne: Borne) -> tuple[float, float]:
        return affichage.position_borne(self.montage.composants[borne.id_composant], borne.nom)

    def borne_sous(self, pos) -> Borne | None:
        """Borne la plus proche de la souris, dans le rayon de capture."""
        meilleure, d_min = None, RAYON_PRISE_BORNE
        for borne in self.montage.toutes_les_bornes():
            bx, by = self.position_borne(borne)
            d = math.hypot(pos[0] - bx, pos[1] - by)
            if d <= d_min:
                meilleure, d_min = borne, d
        return meilleure

    def fil_sous(self, pos) -> Fil | None:
        for fil in reversed(self.montage.fils):
            if distance_segment(pos, self.position_borne(fil.a), self.position_borne(fil.b)) <= RAYON_PRISE_FIL:
                return fil
        return None

    def type_palette_sous(self, pos) -> str | None:
        for type_, rect in affichage.rects_palette(self.types_palette):
            if rect.collidepoint(pos):
                return type_
        return None

    # ---- Actions ---------------------------------------------------------------------

    def poser(self, type_: str, pos) -> Composant:
        """Crée un composant du type donné, centré sur `pos`."""
        composant = PALETTE[type_](x=float(pos[0]), y=float(pos[1]))
        self.montage.ajouter(composant)
        self.structure_modifiee = True
        return composant

    def supprimer(self, composant: Composant) -> None:
        self.montage.supprimer(composant.id)
        if self.selection is composant:
            self.selection = None
        self.structure_modifiee = True

    def supprimer_fil(self, fil: Fil) -> None:
        self.montage.supprimer_fil(fil)
        if self.fil_selectionne is fil:
            self.fil_selectionne = None
        self.structure_modifiee = True

    def supprimer_selection(self) -> None:
        if self.selection is not None:
            self.supprimer(self.selection)
        elif self.fil_selectionne is not None:
            self.supprimer_fil(self.fil_selectionne)

    def cliquer_borne(self, borne: Borne) -> None:
        """Premier clic : début du fil. Second clic : fil créé (ou refusé avec un message)."""
        if self.fil_en_cours is None:
            self.fil_en_cours = borne
            return
        depart, self.fil_en_cours = self.fil_en_cours, None
        if depart == borne:
            return
        try:
            self.fil_selectionne = self.montage.relier(depart, borne)
            self.selection = None
            self.structure_modifiee = True
        except ErreurMontage as erreur:
            self.afficher_message(str(erreur))

    # ---- Événements ------------------------------------------------------------------

    def gerer_evenement(self, ev: pygame.event.Event) -> bool:
        """Traite un événement souris / clavier. Renvoie True s'il a été utilisé."""
        if ev.type == pygame.MOUSEMOTION:
            self.souris = ev.pos
            if self.glisse is not None:
                self.glisse.x = ev.pos[0] - self.decalage[0]
                self.glisse.y = ev.pos[1] - self.decalage[1]
                return True
            return False

        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            return self._appui_gauche(ev.pos)
        if ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            return self._relache_gauche(ev.pos)
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 3:
            return self._clic_droit(ev.pos)
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_DELETE, pygame.K_BACKSPACE):
            if self.selection is not None or self.fil_selectionne is not None:
                self.supprimer_selection()
                return True
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE and self.fil_en_cours is not None:
            self.fil_en_cours = None
            return True
        return False

    def _appui_gauche(self, pos) -> bool:
        type_ = self.type_palette_sous(pos)
        if type_ is not None:
            self.glisse = self.selection = self.poser(type_, pos)
            self.decalage = (0.0, 0.0)
            self.depuis_palette = True
            self.depart_appui = pos
            return True

        if not self.zone.collidepoint(pos):
            return False

        borne = self.borne_sous(pos)
        if borne is not None:
            self.cliquer_borne(borne)
            return True
        if self.fil_en_cours is not None:      # clic dans le vide : on abandonne le fil
            self.fil_en_cours = None
            return True

        composant = self.composant_sous(pos)
        self.selection = composant
        self.fil_selectionne = None if composant is not None else self.fil_sous(pos)
        if composant is not None:
            self.glisse = composant
            self.decalage = (pos[0] - composant.x, pos[1] - composant.y)
            self.depuis_palette = False
            self.depart_appui = pos
        return True

    def _relache_gauche(self, pos) -> bool:
        composant = self.glisse
        if composant is None:
            return False
        self.glisse = None
        deplacement = math.hypot(pos[0] - self.depart_appui[0], pos[1] - self.depart_appui[1])

        if not self.zone.collidepoint(pos):
            # Lâché hors du plan de montage : on le retire.
            self.supprimer(composant)
        elif deplacement < SEUIL_CLIC and not self.depuis_palette:
            # Simple clic : action propre au composant.
            if isinstance(composant, Interrupteur):
                composant.basculer()
        else:
            self.structure_modifiee = True   # la position compte pour les liens mécaniques
        return True

    def _clic_droit(self, pos) -> bool:
        self.fil_en_cours = None
        if not self.zone.collidepoint(pos):
            return False
        composant = self.composant_sous(pos)
        if composant is not None:
            self.supprimer(composant)
            return True
        fil = self.fil_sous(pos)
        if fil is not None:
            self.supprimer_fil(fil)
            return True
        return False

    # ---- Dessin ----------------------------------------------------------------------

    def dessiner(self, surface: pygame.Surface, luminosites: dict[int, float] | None = None,
                 courants_fils: list[float] | None = None) -> None:
        """Dessine la palette et le plan de montage.

        `luminosites` : id de lampe → luminosité (0 à 1).
        `courants_fils` : intensité dans chaque fil (même ordre que `montage.fils`).
        """
        affichage.dessiner_palette(surface, self.types_palette)
        affichage.dessiner_zone(surface, self.zone, "Plan de montage")
        ancien_clip = surface.get_clip()
        surface.set_clip(self.zone)

        for i, fil in enumerate(self.montage.fils):
            courant = courants_fils[i] if courants_fils and i < len(courants_fils) else 0.0
            affichage.dessiner_fil(surface, self.position_borne(fil.a), self.position_borne(fil.b),
                                   courant, fil is self.fil_selectionne)
        if self.fil_en_cours is not None:
            affichage.dessiner_fil(surface, self.position_borne(self.fil_en_cours), self.souris,
                                   0.0, True)

        for composant in self.montage.composants.values():
            if composant is not self.glisse:
                affichage.dessiner_composant(surface, composant, composant is self.selection,
                                             (luminosites or {}).get(composant.id, 0.0))
        survol = self.borne_sous(self.souris) if self.glisse is None else None
        if survol is not None:
            affichage.dessiner_borne(surface, self.position_borne(survol), survol.nom, survolee=True)

        if self.message and time.monotonic() - self.instant_message < DUREE_MESSAGE:
            affichage.texte(surface, self.message, (self.zone.x + 10, self.zone.bottom - 24),
                            config.COULEUR_AVERTISSEMENT, 20)
        surface.set_clip(ancien_clip)
        if self.glisse is not None:  # le composant déplacé est dessiné par-dessus tout
            affichage.dessiner_composant(surface, self.glisse, True)
