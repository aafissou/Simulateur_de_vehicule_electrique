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
     `I > 0` signifie que la batterie se décharge. E dépend de l'état de charge
     (voir `fem_batterie`) ;
   - moteur DC (a = « + », b = « − ») : R = résistance d'induit, E = −k·ω (la force
     contre-électromotrice s'oppose au courant). `I > 0` : le moteur entraîne dans le
     sens positif. La vitesse ω est fournie par la physique : pour un pas de temps
     donné, elle est connue, donc le circuit reste linéaire ;
   - contrôleur PWM (a = « s− », b = « s+ ») : source de tension commandée
     V_s+ − V_s− = d·(V_+ − V_−), qui tire d·I sur son alimentation (conservation de la
     puissance). Le rapport cyclique d est connu pendant le pas : système linéaire.
     La sortie est unidirectionnelle (hacheur à diode de roue libre) : elle ne peut que
     fournir du courant. Si le calcul donne I < 0, ou si d = 0, la sortie est ouverte
     et le moteur tourne en roue libre.
3. Les branches sans source (E = 0, R > 0) sont « tamponnées » directement dans la
   matrice des conductances G. Les autres ajoutent une inconnue de courant (MNA).
4. On résout le système linéaire A·x = z avec numpy.

Ce module ne dépend pas de pygame.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .composants import (
    Batterie, Borne, Composant, Controleur, Interrupteur, Lampe, Montage, MoteurDC, Resistance,
)

# Résistance d'un interrupteur fermé (Ω). Ouvert, il est simplement retiré du circuit.
R_INTERRUPTEUR_FERME = 1e-3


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
    """Branche entre les nœuds `a` et `b` : V_a − V_b = R·I − E − gain·(V_cp − V_cm).

    Le dernier terme n'existe que pour une source commandée (contrôleur) : la tension
    de la branche dépend alors de la tension entre les nœuds de commande `cp` et `cm`,
    et la branche tire le courant gain·I entre ces deux nœuds.
    """

    id_composant: int
    a: int
    b: int
    resistance: float
    fem: float = 0.0
    gain: float = 0.0
    cp: int | None = None
    cm: int | None = None

    @property
    def avec_inconnue_de_courant(self) -> bool:
        return self.fem != 0.0 or self.resistance <= 0.0 or self.cp is not None


# État de charge en dessous duquel la tension s'effondre jusqu'à 0 (batterie vide).
SEUIL_FIN_DE_CHARGE = 0.02


def fem_batterie(batterie: Batterie, charge: float = 1.0) -> float:
    """Force électromotrice (V) selon l'état de charge `charge` (0 = vide, 1 = pleine).

    Modèle simple : E = V · (0,85 + 0,15·charge), puis chute linéaire jusqu'à 0 sur les
    derniers 2 % pour que la batterie vide ne fournisse plus d'énergie, sans saut brusque.
    """
    charge = min(1.0, max(0.0, charge))
    effondrement = min(1.0, charge / SEUIL_FIN_DE_CHARGE)
    return batterie.tension * (0.85 + 0.15 * charge) * effondrement


def branche_du_composant(composant: Composant, noeud_de_borne: dict[Borne, int],
                         vitesses: dict[int, float] | None = None,
                         charges: dict[int, float] | None = None,
                         commandes: dict[int, float] | None = None,
                         bloques: set[int] | frozenset = frozenset()) -> Branche | None:
    """Traduit un composant en branche électrique (None si non modélisé).

    `vitesses` : vitesse angulaire (rad/s) de chaque moteur, indexée par son id.
    `charges` : état de charge (0 à 1) de chaque batterie ; absent = pleine.
    `commandes` : rapport cyclique (0 à 1) de chaque contrôleur ; absent = 0.
    `bloques` : contrôleurs dont la sortie est ouverte (elle devrait absorber du courant).
    """
    n = {b.nom: noeud_de_borne[b] for b in composant.bornes}
    if isinstance(composant, Controleur):
        d = min(1.0, max(0.0, (commandes or {}).get(composant.id, 0.0)))
        if d <= 0.0 or composant.id in bloques:
            return None
        return Branche(composant.id, n["s-"], n["s+"], 0.0, 0.0, gain=d, cp=n["+"], cm=n["-"])
    if isinstance(composant, MoteurDC):
        omega = (vitesses or {}).get(composant.id, 0.0)
        return Branche(composant.id, n["+"], n["-"], composant.r_induit, -composant.k * omega)
    if isinstance(composant, Batterie):
        charge = (charges or {}).get(composant.id, 1.0)
        return Branche(composant.id, n["-"], n["+"], composant.r_interne,
                       fem_batterie(composant, charge))
    if isinstance(composant, (Resistance, Lampe)):
        return Branche(composant.id, n["a"], n["b"], composant.resistance)
    if isinstance(composant, Interrupteur):
        # Ouvert : aucune branche, donc aucun courant (et pas de résistance géante qui
        # dégraderait le conditionnement de la matrice).
        if not composant.ferme:
            return None
        return Branche(composant.id, n["a"], n["b"], R_INTERRUPTEUR_FERME)
    return None


# --------------------------------------------------------------------------------------
# Résultat
# --------------------------------------------------------------------------------------

# Seuils de diagnostic
COURANT_NUL = 1e-9            # A : en dessous, on considère qu'aucun courant ne circule
SEUIL_COURT_CIRCUIT = 0.9     # fraction du courant de court-circuit V / R_int
CONDITIONNEMENT_MAX = 1e12    # au-delà, le système est jugé numériquement singulier


@dataclass
class ResultatCircuit:
    """Tensions et courants calculés, accompagnés des messages de diagnostic.

    - `erreurs` : problèmes graves (court-circuit, calcul impossible). Le résultat est
      alors marqué non valide.
    - `avertissements` : situations normales mais à signaler (borne libre, circuit ouvert).
    """

    noeud_de_borne: dict[Borne, int] = field(default_factory=dict)
    tensions_noeuds: np.ndarray = field(default_factory=lambda: np.zeros(0))
    courants: dict[int, float] = field(default_factory=dict)  # id composant → I (a → b)
    commandes: dict[int, float] = field(default_factory=dict)  # id contrôleur → d
    erreurs: list[str] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)

    @property
    def valide(self) -> bool:
        return not self.erreurs

    @property
    def messages(self) -> list[str]:
        """Tous les messages, erreurs en premier."""
        return self.erreurs + self.avertissements

    def tension(self, borne: Borne) -> float:
        """Potentiel d'une borne (V), par rapport à la masse de son circuit."""
        return float(self.tensions_noeuds[self.noeud_de_borne[borne]])

    def courant(self, id_composant: int) -> float:
        """Courant traversant un composant (A) ; 0 si le composant n'est pas modélisé."""
        return self.courants.get(id_composant, 0.0)


# --------------------------------------------------------------------------------------
# Résolution
# --------------------------------------------------------------------------------------

def composantes_connexes(branches: list[Branche], nb_noeuds: int) -> list[set[int]]:
    """Regroupe les nœuds reliés entre eux par des branches (sous-circuits indépendants)."""
    uf = UnionFind()
    for noeud in range(nb_noeuds):
        uf.trouver(noeud)
    for br in branches:
        uf.unir(br.a, br.b)
    groupes: dict[int, set[int]] = {}
    for noeud in range(nb_noeuds):
        groupes.setdefault(uf.trouver(noeud), set()).add(noeud)
    return list(groupes.values())


def choisir_masses(montage: Montage, noeud_de_borne: dict[Borne, int],
                   composantes: list[set[int]]) -> set[int]:
    """Une masse par sous-circuit : la borne « − » d'une batterie si possible,
    sinon le plus petit nœud du sous-circuit.

    Sans cela, un sous-circuit isolé (sans lien avec la masse) aurait des potentiels
    indéterminés et la matrice serait singulière.
    """
    noeuds_moins = [noeud_de_borne[Borne(b.id, "-")] for b in montage.de_type(Batterie)]
    masses = set()
    for groupe in composantes:
        candidats = [n for n in noeuds_moins if n in groupe]
        masses.add(candidats[0] if candidats else min(groupe))
    return masses


def resoudre_branches(branches: list[Branche], nb_noeuds: int,
                      masses: set[int]) -> tuple[np.ndarray, dict[int, float]]:
    """Résout le système MNA. Renvoie (potentiels des nœuds, courants des branches).

    Lève `numpy.linalg.LinAlgError` si le système est singulier ou trop mal conditionné.
    """
    # Inconnues : potentiels des nœuds (sauf les masses), puis courants des branches
    # qui contiennent une source ou ont une résistance nulle.
    index_noeud = {}
    for noeud in range(nb_noeuds):
        if noeud not in masses:
            index_noeud[noeud] = len(index_noeud)
    branches_mna = [br for br in branches if br.avec_inconnue_de_courant]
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
        # Équation de branche : V_a − V_b − R·I + gain·(V_cp − V_cm) = −E
        A[ligne, ligne] -= br.resistance
        z[ligne] = -br.fem
        if br.cp is not None:
            icp, icm = index_noeud.get(br.cp), index_noeud.get(br.cm)
            # Source commandée : terme de tension, et courant gain·I tiré de cp vers cm.
            if icp is not None:
                A[ligne, icp] += br.gain
                A[icp, ligne] += br.gain
            if icm is not None:
                A[ligne, icm] -= br.gain
                A[icm, ligne] -= br.gain

    if taille > 0 and np.linalg.cond(A) > CONDITIONNEMENT_MAX:
        raise np.linalg.LinAlgError("système mal conditionné")
    x = np.linalg.solve(A, z) if taille > 0 else np.zeros(0)
    if not np.all(np.isfinite(x)):
        raise np.linalg.LinAlgError("solution non finie")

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


def puissance(composant: Composant, resultat: ResultatCircuit) -> float:
    """Puissance dissipée (W) par une résistance ou une lampe : P = R·I²."""
    r = getattr(composant, "resistance", 0.0)
    return r * resultat.courant(composant.id) ** 2


def couple(moteur: MoteurDC, resultat: ResultatCircuit) -> float:
    """Couple moteur (N·m) : C = k·I. Négatif si le moteur est alimenté à l'envers
    ou s'il fonctionne en génératrice (freinage)."""
    return moteur.k * resultat.courant(moteur.id)


def luminosite(lampe: Lampe, resultat: ResultatCircuit) -> float:
    """Luminosité de la lampe entre 0 (éteinte) et 1 (puissance nominale atteinte)."""
    if lampe.puissance_nominale <= 0:
        return 0.0
    return min(1.0, puissance(lampe, resultat) / lampe.puissance_nominale)


def courant_entrant(composant: Composant, nom_borne: str, resultat: ResultatCircuit) -> float:
    """Courant (A) qui entre dans le composant par la borne donnée (venant des fils)."""
    i = resultat.courant(composant.id)
    if isinstance(composant, Batterie):
        return {"-": i, "+": -i}[nom_borne]
    if isinstance(composant, MoteurDC):
        return {"+": i, "-": -i}[nom_borne]
    if isinstance(composant, (Resistance, Lampe, Interrupteur)):
        return {"a": i, "b": -i}[nom_borne]
    if isinstance(composant, Controleur):
        d = min(1.0, max(0.0, resultat.commandes.get(composant.id, 0.0)))
        return {"s-": i, "s+": -i, "+": d * i, "-": -d * i}[nom_borne]
    return 0.0


def courants_fils(montage: Montage, resultat: ResultatCircuit) -> list[float]:
    """Courant dans chaque fil (même ordre que `montage.fils`), orienté de `a` vers `b`.

    Les fils sont idéaux : le calcul MNA ne donne que le courant des composants. Dans
    chaque nœud, on cherche donc les courants des fils qui respectent la loi des nœuds
    à chaque borne (B·f = courants entrant dans les composants, B matrice d'incidence).
    S'il y a des boucles de fils, la solution n'est pas unique : on prend celle de norme
    minimale (moindres carrés), qui répartit le courant entre les chemins parallèles.
    """
    resultats = [0.0] * len(montage.fils)
    if not resultat.courants:
        return resultats

    # Courant demandé par chaque borne au réseau de fils.
    demande = {}
    for composant in montage.composants.values():
        for borne in composant.bornes:
            demande[borne] = courant_entrant(composant, borne.nom, resultat)

    # Regroupement des fils par nœud.
    fils_par_noeud: dict[int, list[int]] = {}
    for i, fil in enumerate(montage.fils):
        fils_par_noeud.setdefault(resultat.noeud_de_borne[fil.a], []).append(i)

    for indices in fils_par_noeud.values():
        bornes = sorted({b for i in indices for b in (montage.fils[i].a, montage.fils[i].b)},
                        key=str)
        ligne = {b: k for k, b in enumerate(bornes)}
        B = np.zeros((len(bornes), len(indices)))
        for j, i in enumerate(indices):
            fil = montage.fils[i]
            B[ligne[fil.a], j] -= 1.0     # le courant quitte la borne a par le fil...
            B[ligne[fil.b], j] += 1.0     # ... et arrive à la borne b
        d = np.array([demande.get(b, 0.0) for b in bornes])
        f, *_ = np.linalg.lstsq(B, d, rcond=None)
        for j, i in enumerate(indices):
            resultats[i] = float(f[j])
    return resultats


def bornes_libres(montage: Montage) -> list[Borne]:
    """Bornes électriques auxquelles aucun fil n'est relié."""
    reliees = {f.a for f in montage.fils} | {f.b for f in montage.fils}
    return [b for b in montage.toutes_les_bornes() if b not in reliees]


def resoudre(montage: Montage, vitesses: dict[int, float] | None = None,
             charges: dict[int, float] | None = None,
             commandes: dict[int, float] | None = None) -> ResultatCircuit:
    """Calcule tensions et courants du montage et produit les diagnostics.

    `vitesses` : vitesse angulaire (rad/s) de chaque moteur (id → ω). Absent = moteur
    à l'arrêt.
    `charges` : état de charge de chaque batterie (id → 0..1). Absent = pleine.
    `commandes` : rapport cyclique de chaque contrôleur (id → 0..1). Absent = 0.

    Ne lève jamais d'exception de calcul : en cas de problème, le résultat contient
    un message d'erreur clair et des courants nuls.
    """
    noeud_de_borne = construire_noeuds(montage)
    resultat = ResultatCircuit(noeud_de_borne=noeud_de_borne, commandes=dict(commandes or {}))
    nb_noeuds = len(set(noeud_de_borne.values()))
    resultat.tensions_noeuds = np.zeros(nb_noeuds)

    # Bornes libres (avertissement : le composant concerné est hors circuit).
    for borne in bornes_libres(montage):
        composant = montage.composants[borne.id_composant]
        resultat.avertissements.append(
            f"Borne libre : {composant.libelle}, borne « {borne.nom} » non connectée.")

    if nb_noeuds == 0:
        return resultat

    # Sortie d'un contrôleur court-circuitée, quel que soit son rapport cyclique.
    controleurs = montage.de_type(Controleur)
    for ctrl in controleurs:
        if noeud_de_borne[Borne(ctrl.id, "s+")] == noeud_de_borne[Borne(ctrl.id, "s-")]:
            resultat.erreurs.append(
                f"Court-circuit : les bornes de sortie de {ctrl.libelle} sont reliées directement.")

    # Résolution ; on recommence en ouvrant la sortie des contrôleurs qui devraient
    # absorber du courant (au plus une fois par contrôleur).
    bloques: set[int] = set()
    for _ in range(len(controleurs) + 1):
        branches = [br for c in montage.composants.values()
                    if (br := branche_du_composant(c, noeud_de_borne, vitesses, charges,
                                                   commandes, bloques)) is not None]

        # Court-circuit franc d'une source idéale : ses deux bornes sur le même nœud,
        # sans résistance interne. Le système n'a alors pas de solution.
        for br in branches:
            if br.fem != 0.0 and br.resistance <= 0.0 and br.a == br.b:
                resultat.erreurs.append(
                    f"Court-circuit : les bornes de {montage.composants[br.id_composant].libelle} "
                    f"sont reliées directement.")
        if resultat.erreurs:
            return resultat

        composantes = composantes_connexes(branches, nb_noeuds)
        masses = choisir_masses(montage, noeud_de_borne, composantes)

        try:
            potentiels, courants = resoudre_branches(branches, nb_noeuds, masses)
        except np.linalg.LinAlgError:
            resultat.erreurs.append(
                "Circuit impossible à calculer : vérifiez qu'aucune boucle n'est formée "
                "uniquement de sources ou de fils.")
            return resultat

        a_bloquer = {c.id for c in controleurs
                     if c.id not in bloques and courants.get(c.id, 0.0) < -COURANT_NUL}
        if not a_bloquer:
            break
        bloques |= a_bloquer

    resultat.tensions_noeuds = potentiels
    resultat.courants = courants
    # Un contrôleur qui coupe sa sortie explique qu'une batterie ne débite rien.
    sortie_coupee = any(c.id in bloques or (commandes or {}).get(c.id, 0.0) <= 0.0
                        for c in controleurs)

    # Diagnostics sur chaque batterie.
    for batterie in montage.de_type(Batterie):
        courant = courants.get(batterie.id, 0.0)
        branchee = any(montage.fils_de(b) for b in batterie.bornes)
        charge = (charges or {}).get(batterie.id, 1.0)
        fem = fem_batterie(batterie, charge)
        if charge < SEUIL_FIN_DE_CHARGE:
            resultat.avertissements.append(f"Batterie vide : {batterie.libelle} est déchargée.")
            continue
        courant_cc = abs(fem) / batterie.r_interne if batterie.r_interne > 0 else float("inf")
        if courant_cc > 0 and abs(courant) >= SEUIL_COURT_CIRCUIT * courant_cc:
            intensite = f"{abs(courant):.1f}".replace(".", ",")
            resultat.erreurs.append(
                f"Court-circuit : {batterie.libelle} débite {intensite} A sans charge suffisante.")
        elif branchee and abs(courant) < COURANT_NUL and not sortie_coupee:
            resultat.avertissements.append(
                f"Circuit ouvert : {batterie.libelle} ne débite aucun courant.")
    return resultat
