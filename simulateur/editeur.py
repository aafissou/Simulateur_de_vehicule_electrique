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
from .programmes import lister_programmes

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
                 courants_fils: list[float] | None = None,
                 charges: dict[int, float] | None = None) -> None:
        """Dessine la palette et le plan de montage.

        `luminosites` : id de lampe → luminosité (0 à 1).
        `courants_fils` : intensité dans chaque fil (même ordre que `montage.fils`).
        `charges` : id de batterie → état de charge (0 à 1).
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
                                             (luminosites or {}).get(composant.id, 0.0),
                                             (charges or {}).get(composant.id))
        survol = self.borne_sous(self.souris) if self.glisse is None else None
        if survol is not None:
            affichage.dessiner_borne(surface, self.position_borne(survol), survol.nom, survolee=True)

        if self.message and time.monotonic() - self.instant_message < DUREE_MESSAGE:
            affichage.texte(surface, self.message, (self.zone.x + 10, self.zone.bottom - 24),
                            config.COULEUR_AVERTISSEMENT, 20)
        surface.set_clip(ancien_clip)
        if self.glisse is not None:  # le composant déplacé est dessiné par-dessus tout
            affichage.dessiner_composant(surface, self.glisse, True)


# --------------------------------------------------------------------------------------
# Panneau des propriétés
# --------------------------------------------------------------------------------------

# Paramètres réglables : type → [(attribut, libellé, unité, pas, minimum, maximum)].
# Un pas de None indique un booléen (bouton « basculer ») ; CHOIX_PROGRAMME, une liste
# de programmes parcourue avec − / +.
CHOIX_PROGRAMME = "programme"
PARAMETRES = {
    "batterie": [("tension", "Tension", "V", 1.0, 0.0, 48.0),
                 ("r_interne", "Résistance interne", "Ω", 0.01, 0.0, 1.0),
                 ("capacite_ah", "Capacité", "A·h", 0.05, 0.01, 10.0)],
    "interrupteur": [("ferme", "Fermé", "", None, None, None)],
    "resistance": [("resistance", "Résistance", "Ω", 1.0, 1.0, 1000.0)],
    "lampe": [("resistance", "Résistance", "Ω", 1.0, 1.0, 100.0),
              ("puissance_nominale", "Puissance nominale", "W", 1.0, 1.0, 100.0)],
    "moteur": [("r_induit", "Résistance d'induit", "Ω", 0.05, 0.05, 5.0),
               ("k", "Constante k", "V·s/rad", 0.005, 0.005, 0.5)],
    "chassis": [("masse", "Masse", "kg", 5.0, 10.0, 500.0),
                ("crr", "Coeff. roulement", "", 0.001, 0.0, 0.1),
                ("cx_s", "Cx·S", "m²", 0.05, 0.0, 2.0)],
    "roue": [("rayon", "Rayon", "m", 0.05, 0.1, 0.6),
             ("reduction", "Réduction", "", 1.0, 1.0, 30.0)],
    "capteur": [("resolution", "Résolution", "m/s", 0.01, 0.01, 1.0)],
    "controleur": [("programme", "Programme", "", CHOIX_PROGRAMME, None, None),
                   ("consigne", "Consigne", "m/s", 0.5, 0.0, 15.0),
                   ("periode", "Période", "s", 0.01, 0.01, 0.5),
                   ("kp", "Kp", "", 0.05, 0.0, 5.0),
                   ("ki", "Ki", "", 0.05, 0.0, 5.0),
                   ("kd", "Kd", "", 0.01, 0.0, 1.0)],
}


def regler(composant: Composant, attribut: str, sens: int) -> None:
    """Augmente (sens = +1) ou diminue (sens = −1) un paramètre d'un pas, dans ses bornes."""
    for attr, _, _, pas, mini, maxi in PARAMETRES.get(composant.TYPE, []):
        if attr != attribut:
            continue
        if pas is None:
            setattr(composant, attr, not getattr(composant, attr))
        elif pas == CHOIX_PROGRAMME:
            choix = lister_programmes() or [getattr(composant, attr)]
            actuel = getattr(composant, attr)
            i = choix.index(actuel) if actuel in choix else -sens
            setattr(composant, attr, choix[(i + sens) % len(choix)])
        else:
            valeur = getattr(composant, attr) + sens * pas
            setattr(composant, attr, round(min(maxi, max(mini, valeur)), 6))
        return
    raise KeyError(f"Paramètre {attribut} inconnu pour {composant.TYPE}")


class PanneauProprietes:
    """Affiche et règle les paramètres du composant sélectionné, puis les messages."""

    HAUTEUR_LIGNE = 30

    def __init__(self, editeur: Editeur) -> None:
        self.editeur = editeur
        self.zone = pygame.Rect(config.ZONE_PANNEAU)
        self.commandes: list[tuple[pygame.Rect, str, int]] = []   # (rect, attribut, sens)

    def _lignes(self, composant: Composant):
        y = self.zone.y + 52
        for attr, libelle, unite, pas, _, _ in PARAMETRES.get(composant.TYPE, []):
            yield y, attr, libelle, unite, pas
            y += self.HAUTEUR_LIGNE

    def _rects_commandes(self, composant: Composant) -> list[tuple[pygame.Rect, str, int]]:
        commandes = []
        droite = self.zone.right - 10
        for y, attr, _, _, pas in self._lignes(composant):
            if pas is None:
                commandes.append((pygame.Rect(droite - 90, y - 2, 90, 24), attr, 0))
            else:
                commandes.append((pygame.Rect(droite - 56, y - 2, 26, 24), attr, -1))
                commandes.append((pygame.Rect(droite - 26, y - 2, 26, 24), attr, +1))
        return commandes

    def gerer_evenement(self, ev: pygame.event.Event) -> bool:
        composant = self.editeur.selection
        if composant is None or ev.type != pygame.MOUSEBUTTONDOWN or ev.button != 1:
            return False
        for rect, attr, sens in self._rects_commandes(composant):
            if rect.collidepoint(ev.pos):
                regler(composant, attr, sens)
                self.editeur.structure_modifiee = True
                return True
        return False

    def dessiner(self, surface: pygame.Surface, simulation) -> None:
        affichage.dessiner_zone(surface, self.zone)
        x = self.zone.x + 10
        composant = self.editeur.selection
        if composant is None:
            affichage.texte(surface, "Sélectionnez un composant pour le régler.",
                            (x, self.zone.y + 10), config.COULEUR_TEXTE_DISCRET, 20)
            y_messages = self.zone.y + 50
        else:
            affichage.texte(surface, composant.libelle.capitalize(), (x, self.zone.y + 10),
                            config.COULEUR_TEXTE, 24)
            mesure = self._mesure(composant, simulation)
            if mesure:
                affichage.texte(surface, mesure, (x, self.zone.y + 32), config.COULEUR_COURANT, 18)
            for y, attr, libelle, unite, pas in self._lignes(composant):
                valeur = getattr(composant, attr)
                if pas is None:
                    contenu = f"{libelle} : {'oui' if valeur else 'non'}"
                elif pas == CHOIX_PROGRAMME:
                    contenu = f"{libelle} : {valeur}"
                else:
                    contenu = f"{libelle} : {affichage.nombre(valeur, 3)} {unite}"
                affichage.texte(surface, contenu, (x, y + 3), config.COULEUR_TEXTE, 20)
            for rect, _, sens in self._rects_commandes(composant):
                libelle = {-1: "−", 1: "+", 0: "Basculer"}[sens]
                affichage.Bouton(rect, libelle, lambda: None).dessiner(surface, rect.collidepoint(self.editeur.souris))
            y_messages = self.zone.y + 60 + self.HAUTEUR_LIGNE * len(PARAMETRES.get(composant.TYPE, []))

        self._dessiner_messages(surface, simulation.erreurs, simulation.avertissements, y_messages)

    @staticmethod
    def _mesure(composant: Composant, simulation) -> str:
        """Mesures en direct du composant sélectionné (courant, tension, charge)."""
        resultat = simulation.resultat
        if not composant.est_electrique:
            return ""
        bornes = composant.bornes
        try:
            u = resultat.tension(bornes[0]) - resultat.tension(bornes[1])
        except (KeyError, IndexError):
            return ""
        if composant.TYPE == "capteur":
            v = simulation.vitesse_mesuree()
            return "" if v is None else f"mesure : {affichage.nombre(v, 2)} m/s"
        mesure = f"I = {affichage.nombre(resultat.courant(composant.id), 2)} A   U = {affichage.nombre(abs(u), 2)} V"
        if composant.TYPE == "batterie":
            mesure += f"   charge = {affichage.nombre(100 * simulation.charge(composant), 1)} %"
        if composant.TYPE == "controleur":
            d = simulation.commandes.get(composant.id, 0.0)
            mesure = f"d = {affichage.nombre(100 * d, 0)} %   " + mesure.replace("U =", "U entrée =")
        return mesure

    def _dessiner_messages(self, surface: pygame.Surface, erreurs: list[str],
                           avertissements: list[str], y: int) -> None:
        """Erreurs en rouge, puis avertissements en orange."""
        x = self.zone.x + 10
        pygame.draw.line(surface, config.COULEUR_BORD, (self.zone.x, y - 6), (self.zone.right, y - 6))
        messages = erreurs + avertissements
        if not messages:
            affichage.texte(surface, "Circuit correct.", (x, y), config.COULEUR_OK, 20)
            return
        nb_erreurs = len(erreurs)
        for i, message in enumerate(messages):
            if y > self.zone.bottom - 20:
                affichage.texte(surface, "…", (x, y), config.COULEUR_TEXTE_DISCRET, 20)
                break
            couleur = config.COULEUR_ERREUR if i < nb_erreurs else config.COULEUR_AVERTISSEMENT
            for ligne in affichage.couper(message, self.zone.width - 20, 18):
                affichage.texte(surface, ligne, (x, y), couleur, 18)
                y += 17
            y += 4

