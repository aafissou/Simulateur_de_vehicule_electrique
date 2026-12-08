"""Calcul du circuit électrique par analyse nodale modifiée (MNA).

Principe
--------
1. Les fils sont des conducteurs idéaux : toutes les bornes reliées par des fils forment
   un même **nœud** (regroupement par union-find).
2. Chaque composant électrique devient une **branche** entre deux nœuds `a` et `b`,
   parcourue par un courant `I` orienté de `a` vers `b` à travers le composant :

       V_a − V_b = R·I − E

   - résistance : E = 0 ;
   - batterie (a = « − », b = « + ») : E = force électromotrice, R = résistance interne.
     `I > 0` signifie que la batterie se décharge.
3. Les branches sans source (E = 0, R > 0) sont « tamponnées » directement dans la
   matrice des conductances G. Les autres ajoutent une inconnue de courant (MNA).
4. On résout le système linéaire A·x = z avec numpy.

Ce module ne dépend pas de pygame.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .composants import Batterie, Borne, Composant, Montage, Resistance


# --------------------------------------------------------------------------------------
# Nœuds
# --------------------------------------------------------------------------------------

class UnionFind:
    """Structure union-find (ensembles disjoints) avec compression de chemin."""

    def __init__(self) -> None:
        self.parent: dict = {}

    def trouver(self, x):
        self.parent.setdefault(x, x)
        racine = x
        while self.parent[racine] != racine:
            racine = self.parent[racine]
        while self.parent[x] != racine:  # compression de chemin
            self.parent[x], x = racine, self.parent[x]
        return racine

    def unir(self, x, y) -> None:
        rx, ry = self.trouver(x), self.trouver(y)
        if rx != ry:
            self.parent[ry] = rx


def construire_noeuds(montage: Montage) -> dict[Borne, int]:
    """Associe chaque borne électrique à un numéro de nœud (0, 1, 2...)."""
    uf = UnionFind()
    for borne in montage.toutes_les_bornes():
        uf.trouver(borne)
    for fil in montage.fils:
        uf.unir(fil.a, fil.b)

    numeros: dict = {}
    noeud_de_borne: dict[Borne, int] = {}
    for borne in montage.toutes_les_bornes():
        racine = uf.trouver(borne)
        if racine not in numeros:
            numeros[racine] = len(numeros)
        noeud_de_borne[borne] = numeros[racine]
    return noeud_de_borne


# --------------------------------------------------------------------------------------
# Branches
# --------------------------------------------------------------------------------------

@dataclass
class Branche:
    """Branche de Thévenin entre les nœuds `a` et `b` : V_a − V_b = R·I − E."""

    id_composant: int
    a: int
    b: int
    resistance: float
    fem: float = 0.0


def branche_du_composant(composant: Composant, noeud_de_borne: dict[Borne, int]) -> Branche | None:
    """Traduit un composant en branche électrique (None si non modélisé)."""
    n = {b.nom: noeud_de_borne[b] for b in composant.bornes}
    if isinstance(composant, Batterie):
        return Branche(composant.id, n["-"], n["+"], composant.r_interne, composant.tension)
    if isinstance(composant, Resistance):
        return Branche(composant.id, n["a"], n["b"], composant.resistance)
    return None


# --------------------------------------------------------------------------------------
# Résultat
# --------------------------------------------------------------------------------------

@dataclass
class ResultatCircuit:
    """Tensions et courants calculés, ou erreurs si le calcul est impossible."""

    noeud_de_borne: dict[Borne, int] = field(default_factory=dict)
    tensions_noeuds: np.ndarray = field(default_factory=lambda: np.zeros(0))
    courants: dict[int, float] = field(default_factory=dict)  # id composant → I (a → b)
    erreurs: list[str] = field(default_factory=list)

    @property
    def valide(self) -> bool:
        return not self.erreurs

    def tension(self, borne: Borne) -> float:
        """Potentiel d'une borne (V), par rapport à la masse de son circuit."""
        return float(self.tensions_noeuds[self.noeud_de_borne[borne]])

    def courant(self, id_composant: int) -> float:
        """Courant traversant un composant (A) ; 0 si le composant n'est pas modélisé."""
        return self.courants.get(id_composant, 0.0)


# --------------------------------------------------------------------------------------
# Résolution
# --------------------------------------------------------------------------------------

def resoudre_branches(branches: list[Branche], nb_noeuds: int, masse: int) -> tuple[np.ndarray, dict[int, float]]:
    """Résout le système MNA. Renvoie (potentiels des nœuds, courants des branches).

    Lève `numpy.linalg.LinAlgError` si le système est singulier.
    """
    # Numérotation des inconnues : potentiels des nœuds (sauf la masse), puis courants
    # des branches qui contiennent une source ou ont une résistance nulle.
    index_noeud = {}
    for noeud in range(nb_noeuds):
        if noeud != masse:
            index_noeud[noeud] = len(index_noeud)
    branches_mna = [br for br in branches if br.fem != 0.0 or br.resistance <= 0.0]
    ids_mna = {br.id_composant for br in branches_mna}
    nb_v = len(index_noeud)
    taille = nb_v + len(branches_mna)

    A = np.zeros((taille, taille))
    z = np.zeros(taille)

    # Tampon des conductances (loi des nœuds : somme des courants sortants = 0).
    for br in branches:
        if br.id_composant in ids_mna:
            continue
        g = 1.0 / br.resistance
        ia, ib = index_noeud.get(br.a), index_noeud.get(br.b)
        if ia is not None:
            A[ia, ia] += g
        if ib is not None:
            A[ib, ib] += g
        if ia is not None and ib is not None:
            A[ia, ib] -= g
            A[ib, ia] -= g

    # Branches avec inconnue de courant.
    for k, br in enumerate(branches_mna):
        ligne = nb_v + k
        ia, ib = index_noeud.get(br.a), index_noeud.get(br.b)
        # Le courant I quitte le nœud a et entre dans le nœud b.
        if ia is not None:
            A[ia, ligne] += 1.0
            A[ligne, ia] += 1.0
        if ib is not None:
            A[ib, ligne] -= 1.0
            A[ligne, ib] -= 1.0
        # Équation de branche : V_a − V_b − R·I = −E
        A[ligne, ligne] -= br.resistance
        z[ligne] = -br.fem

    x = np.linalg.solve(A, z)

    potentiels = np.zeros(nb_noeuds)
    for noeud, i in index_noeud.items():
        potentiels[noeud] = x[i]

    courants: dict[int, float] = {}
    for k, br in enumerate(branches_mna):
        courants[br.id_composant] = float(x[nb_v + k])
    for br in branches:
        if br.id_composant not in ids_mna:
            courants[br.id_composant] = float((potentiels[br.a] - potentiels[br.b]) / br.resistance)
    return potentiels, courants


def choisir_masse(montage: Montage, noeud_de_borne: dict[Borne, int]) -> int:
    """La masse est la borne « − » de la première batterie, à défaut le nœud 0."""
    for batterie in montage.de_type(Batterie):
        return noeud_de_borne[Borne(batterie.id, "-")]
    return 0


def resoudre(montage: Montage) -> ResultatCircuit:
    """Calcule tensions et courants du montage. Ne lève jamais d'exception de calcul."""
    noeud_de_borne = construire_noeuds(montage)
    resultat = ResultatCircuit(noeud_de_borne=noeud_de_borne)
    nb_noeuds = len(set(noeud_de_borne.values()))
    if nb_noeuds == 0:
        return resultat

    branches = [br for c in montage.composants.values()
                if (br := branche_du_composant(c, noeud_de_borne)) is not None]
    masse = choisir_masse(montage, noeud_de_borne)

    try:
        potentiels, courants = resoudre_branches(branches, nb_noeuds, masse)
    except np.linalg.LinAlgError:
        resultat.tensions_noeuds = np.zeros(nb_noeuds)
        resultat.erreurs.append("Circuit impossible à calculer (système singulier).")
        return resultat

    resultat.tensions_noeuds = potentiels
    resultat.courants = courants
    return resultat
