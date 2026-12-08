"""Chargement des programmes Python des contrôleurs (dossier `programmes/`).

Un programme est un fichier `programmes/<nom>.py` qui définit :

    def commande(entrees: dict, memoire: dict) -> float:
        ...
        return rapport_cyclique      # entre 0 et 1 (valeur bornée automatiquement)

`entrees` contient :
  - "temps"     : temps de simulation (s) ;
  - "dt"        : temps écoulé depuis l'appel précédent (s) ;
  - "vitesse"   : vitesse mesurée par le capteur (m/s), ou None s'il n'y a pas de capteur ;
  - "consigne"  : consigne réglée sur le contrôleur (m/s) ;
  - "tension"   : tension d'alimentation du contrôleur (V) ;
  - "kp", "ki", "kd" : gains réglés sur le contrôleur (pour un régulateur PID).
`memoire` est un dictionnaire propre à chaque contrôleur, conservé entre deux appels
(pour un intégrateur, un état...). Il est vidé à la réinitialisation.

Ce module ne dépend pas de pygame.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Callable

DOSSIER_PROGRAMMES = Path(__file__).resolve().parent.parent / "programmes"

FonctionCommande = Callable[[dict, dict], float]


class ErreurProgramme(Exception):
    """Programme introuvable, invalide, ou qui a levé une exception."""


def lister_programmes(dossier: Path = DOSSIER_PROGRAMMES) -> list[str]:
    """Noms des programmes disponibles (sans l'extension .py), par ordre alphabétique."""
    if not dossier.is_dir():
        return []
    return sorted(p.stem for p in dossier.glob("*.py") if not p.stem.startswith("_"))


_cache: dict[Path, tuple[float, FonctionCommande]] = {}


def charger_programme(nom: str, dossier: Path = DOSSIER_PROGRAMMES) -> FonctionCommande:
    """Importe `programmes/<nom>.py` et renvoie sa fonction `commande`.

    Le fichier est relu automatiquement s'il a été modifié (on peut éditer un programme
    pendant que le simulateur tourne).
    """
    chemin = (dossier / f"{nom}.py").resolve()
    if chemin.parent != dossier.resolve() or not chemin.is_file():
        raise ErreurProgramme(f"Programme « {nom} » introuvable dans {dossier.name}/.")
    date = chemin.stat().st_mtime
    if chemin in _cache and _cache[chemin][0] == date:
        return _cache[chemin][1]

    spec = importlib.util.spec_from_file_location(f"programme_{nom}", chemin)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as erreur:  # noqa: BLE001 — on rapporte toute erreur du programme
        raise ErreurProgramme(f"Programme « {nom} » invalide : {erreur}") from erreur
    fonction = getattr(module, "commande", None)
    if not callable(fonction):
        raise ErreurProgramme(f"Le programme « {nom} » doit définir commande(entrees, memoire).")
    _cache[chemin] = (date, fonction)
    return fonction
