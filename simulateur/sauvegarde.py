"""Sauvegarde et chargement d'un véhicule (montage + terrain) au format JSON.

Exemple de fichier :

    {
      "format": "simulateur-vehicule-electrique",
      "version": 1,
      "terrain": {"pente_deg": 0.0, "bosses": [[15.0, 0.4, 2.0]]},
      "composants": [
        {"type": "batterie", "id": 1, "x": 200, "y": 120,
         "parametres": {"tension": 12.0, "r_interne": 0.05, "capacite_ah": 0.5}}
      ],
      "fils": [[[1, "+"], [2, "a"]]]
    }

Ce module ne dépend pas de pygame.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

from .composants import PALETTE, Borne, Composant, ErreurMontage, Montage
from .physique import Bosse, Terrain

FORMAT = "simulateur-vehicule-electrique"
VERSION = 1
CHAMPS_COMMUNS = {"x", "y", "id", "NOMS_BORNES", "TYPE"}


class ErreurSauvegarde(ValueError):
    """Fichier illisible ou incohérent ; le message est destiné à l'utilisateur."""


def parametres(composant: Composant) -> dict:
    """Paramètres propres au composant (tension, résistance...)."""
    return {f.name: getattr(composant, f.name) for f in dataclasses.fields(composant)
            if f.name not in CHAMPS_COMMUNS}


def vers_dict(montage: Montage, terrain: Terrain) -> dict:
    return {
        "format": FORMAT,
        "version": VERSION,
        "terrain": {
            "pente_deg": terrain.pente_deg,
            "bosses": [[b.position, b.hauteur, b.largeur] for b in terrain.bosses],
        },
        "composants": [
            {"type": c.TYPE, "id": c.id, "x": c.x, "y": c.y, "parametres": parametres(c)}
            for c in montage.composants.values()
        ],
        "fils": [[[f.a.id_composant, f.a.nom], [f.b.id_composant, f.b.nom]] for f in montage.fils],
    }


def depuis_dict(donnees: dict) -> tuple[Montage, Terrain]:
    """Reconstruit montage et terrain. Lève `ErreurSauvegarde` avec un message clair."""
    if not isinstance(donnees, dict) or donnees.get("format") != FORMAT:
        raise ErreurSauvegarde("Ce fichier n'est pas un véhicule du simulateur.")
    if donnees.get("version", 0) > VERSION:
        raise ErreurSauvegarde("Fichier créé par une version plus récente du simulateur.")

    try:
        t = donnees.get("terrain", {})
        terrain = Terrain(pente_deg=float(t.get("pente_deg", 0.0)),
                          bosses=[Bosse(*map(float, b)) for b in t.get("bosses", [])])

        montage = Montage()
        for c in donnees.get("composants", []):
            classe = PALETTE.get(c["type"])
            if classe is None:
                raise ErreurSauvegarde(f"Type de composant inconnu : « {c['type']} ».")
            connus = {f.name for f in dataclasses.fields(classe)} - CHAMPS_COMMUNS
            inconnus = set(c.get("parametres", {})) - connus
            if inconnus:
                raise ErreurSauvegarde(f"Paramètre(s) inconnu(s) pour {c['type']} : {', '.join(sorted(inconnus))}.")
            composant = classe(x=float(c["x"]), y=float(c["y"]), id=int(c["id"]), **c.get("parametres", {}))
            montage.ajouter(composant)

        for (id_a, nom_a), (id_b, nom_b) in donnees.get("fils", []):
            montage.relier(Borne(int(id_a), nom_a), Borne(int(id_b), nom_b))
    except ErreurSauvegarde:
        raise
    except ErreurMontage as erreur:
        raise ErreurSauvegarde(f"Montage incohérent : {erreur}.") from erreur
    except (KeyError, TypeError, ValueError) as erreur:
        raise ErreurSauvegarde(f"Fichier mal formé ({erreur}).") from erreur
    return montage, terrain


def sauvegarder(chemin: str | Path, montage: Montage, terrain: Terrain) -> None:
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(vers_dict(montage, terrain), indent=2, ensure_ascii=False),
                      encoding="utf-8")


def charger(chemin: str | Path) -> tuple[Montage, Terrain]:
    try:
        texte = Path(chemin).read_text(encoding="utf-8")
    except OSError as erreur:
        raise ErreurSauvegarde(f"Impossible de lire {chemin} : {erreur.strerror}.") from erreur
    try:
        donnees = json.loads(texte)
    except json.JSONDecodeError as erreur:
        raise ErreurSauvegarde(f"JSON invalide (ligne {erreur.lineno}).") from erreur
    return depuis_dict(donnees)
