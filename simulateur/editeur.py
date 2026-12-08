"""Éditeur de montage : palette, glisser-déposer et suppression des composants.

Utilisation (souris) :
  - glisser une case de la palette vers le plan de montage pour poser un composant ;
  - glisser un composant pour le déplacer ; le lâcher hors du plan le supprime ;
  - clic sur un interrupteur : l'ouvrir ou le fermer ;
  - clic droit sur un composant, ou touche Suppr sur la sélection : le supprimer.

L'éditeur modifie le `Montage` et lève le drapeau `structure_modifiee` quand la
simulation doit relire le montage (ajout, suppression, déplacement).
"""

from __future__ import annotations

import math

import pygame

from . import affichage, config
from .composants import PALETTE, Composant, Interrupteur, Montage

SEUIL_CLIC = 5  # px : en dessous, un appui-relâché est un clic et non un glissement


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

    def changer_montage(self, montage: Montage) -> None:
        """Remplace le montage édité (chargement d'un fichier, par exemple)."""
        self.montage = montage
        self.selection = None
        self.glisse = None
        self.structure_modifiee = True

    # ---- Recherche sous la souris ----------------------------------------------------

    def composant_sous(self, pos) -> Composant | None:
        """Composant sous la souris (le dernier posé est au-dessus)."""
        for composant in reversed(list(self.montage.composants.values())):
            if affichage.rect_composant(composant).collidepoint(pos):
                return composant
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

    def supprimer_selection(self) -> None:
        if self.selection is not None:
            self.supprimer(self.selection)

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
            if self.selection is not None:
                self.supprimer_selection()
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

        composant = self.composant_sous(pos)
        self.selection = composant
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
        composant = self.composant_sous(pos) if self.zone.collidepoint(pos) else None
        if composant is not None:
            self.supprimer(composant)
            return True
        return False

    # ---- Dessin ----------------------------------------------------------------------

    def dessiner(self, surface: pygame.Surface, luminosites: dict[int, float] | None = None) -> None:
        affichage.dessiner_palette(surface, self.types_palette)
        affichage.dessiner_zone(surface, self.zone, "Plan de montage")
        ancien_clip = surface.get_clip()
        surface.set_clip(self.zone)
        for composant in self.montage.composants.values():
            if composant is not self.glisse:
                affichage.dessiner_composant(surface, composant, composant is self.selection,
                                             (luminosites or {}).get(composant.id, 0.0))
        surface.set_clip(ancien_clip)
        if self.glisse is not None:  # le composant déplacé est dessiné par-dessus tout
            affichage.dessiner_composant(surface, self.glisse, True)
