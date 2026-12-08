"""Tests de l'éditeur, en simulant des événements souris (sans écran réel)."""

import pygame
import pytest

from simulateur import affichage, config
from simulateur.composants import Batterie, Interrupteur, Montage, Resistance
from simulateur.editeur import Editeur


@pytest.fixture(scope="module", autouse=True)
def pygame_initialise():
    pygame.init()
    pygame.display.set_mode((config.LARGEUR_FENETRE, config.HAUTEUR_FENETRE))
    yield
    pygame.quit()


def appui(ed, pos, bouton=1):
    ed.gerer_evenement(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=bouton))


def deplace(ed, pos):
    ed.gerer_evenement(pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(1, 0, 0)))


def relache(ed, pos, bouton=1):
    ed.gerer_evenement(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pos, button=bouton))


def glisser(ed, depart, arrivee):
    appui(ed, depart)
    deplace(ed, arrivee)
    relache(ed, arrivee)


def centre_palette(ed, type_):
    return dict(affichage.rects_palette(ed.types_palette))[type_].center


def test_glisser_depuis_la_palette_pose_un_composant():
    ed = Editeur(Montage())
    glisser(ed, centre_palette(ed, "batterie"), (400, 200))
    (bat,) = ed.montage.composants.values()
    assert isinstance(bat, Batterie)
    assert (bat.x, bat.y) == (400, 200)
    assert ed.structure_modifiee


def test_lacher_hors_du_plan_annule_la_pose():
    ed = Editeur(Montage())
    glisser(ed, centre_palette(ed, "resistance"), (1000, 600))
    assert ed.montage.composants == {}


def test_deplacer_un_composant():
    m = Montage()
    r = m.ajouter(Resistance(x=300, y=200))
    ed = Editeur(m)
    glisser(ed, (310, 205), (510, 305))
    assert (r.x, r.y) == (500, 300)       # le décalage de prise est conservé


def test_supprimer_par_clic_droit_et_touche_suppr():
    m = Montage()
    r1 = m.ajouter(Resistance(x=300, y=200))
    m.ajouter(Resistance(x=500, y=200))
    ed = Editeur(m)
    appui(ed, (300, 200), bouton=3)
    assert r1.id not in m.composants
    appui(ed, (500, 200))
    relache(ed, (500, 200))
    ed.gerer_evenement(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DELETE, mod=0, unicode=""))
    assert m.composants == {}


def test_glisser_hors_du_plan_supprime():
    m = Montage()
    m.ajouter(Resistance(x=300, y=200))
    ed = Editeur(m)
    glisser(ed, (300, 200), (50, 600))   # vers la palette
    assert m.composants == {}


def test_clic_sur_interrupteur_le_bascule():
    m = Montage()
    inter = m.ajouter(Interrupteur(x=300, y=200, ferme=False))
    ed = Editeur(m)
    appui(ed, (300, 200))
    relache(ed, (301, 201))
    assert inter.ferme
    glisser(ed, (300, 200), (400, 250))  # un glissement ne bascule pas
    assert inter.ferme


def test_dessin_sans_erreur():
    m = Montage()
    for i, type_ in enumerate(Editeur(m).types_palette):
        ed = Editeur(m)
        ed.poser(type_, (200 + 90 * (i % 7), 150 + 120 * (i // 7)))
    surface = pygame.Surface((config.LARGEUR_FENETRE, config.HAUTEUR_FENETRE))
    Editeur(m).dessiner(surface)


def test_format_des_nombres():
    assert affichage.nombre(60.0, 0) == "60"
    assert affichage.nombre(0.30) == "0,3"
    assert affichage.nombre(12.0) == "12"
    assert affichage.nombre(0.05, 3) == "0,05"
