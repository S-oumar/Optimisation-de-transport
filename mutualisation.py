import csv
import itertools
import math
from ortools.sat.python import cp_model

# Mutualisation des tournées : deux points de collecte proches peuvent être servis par un seul véhicule.
# Étape 1 : on choisit les paires de points à regrouper (CP-SAT).
# Étape 2 : on planifie les tournées obtenues sur le quai de l'entrepôt (CP-SAT).
# Les distances entre points sont celles de distances_inter_points.csv (calculées à partir des coordonnées GPS des communes).

# 16 points du 26 mai 2026 : HRDV en minutes depuis minuit, km = distance point -> entrepôt,
# attente_aller = attente avant de quitter le point de chargement (minutes)
POINTS = {
    "p1":  {"HRDV": 780,  "km": 3.2,  "attente_aller": 30},
    "p2":  {"HRDV": 600,  "km": 9.8,  "attente_aller": 40},
    "p3":  {"HRDV": 810,  "km": 17.2, "attente_aller": 33},
    "p4":  {"HRDV": 1020, "km": 7.3,  "attente_aller": 25},
    "p5":  {"HRDV": 960,  "km": 11.0, "attente_aller": 40},
    "p6":  {"HRDV": 1050, "km": 4.5,  "attente_aller": 45},
    "p7":  {"HRDV": 870,  "km": 6.6,  "attente_aller": 25},
    "p8":  {"HRDV": 540,  "km": 4.6,  "attente_aller": 15},
    "p9":  {"HRDV": 480,  "km": 4.3,  "attente_aller": 30},
    "p10": {"HRDV": 570,  "km": 6.9,  "attente_aller": 45},
    "p11": {"HRDV": 810,  "km": 11.7, "attente_aller": 20},
    "p12": {"HRDV": 570,  "km": 18.2, "attente_aller": 30},
    "p13": {"HRDV": 570,  "km": 7.4,  "attente_aller": 20},
    "p14": {"HRDV": 630,  "km": 22.8, "attente_aller": 40},
    "p15": {"HRDV": 570,  "km": 4.0,  "attente_aller": 25},
    "p18": {"HRDV": 720,  "km": 10.5, "attente_aller": 30},
}

# ---- PARAMETRES ----

delta = 20             # durée de déchargement d'un point (une tournée de 2 points décharge 2 × delta)
avance_max = 30        # arrivée au plus tôt 30 min avant le premier rendez-vous de la tournée
retard_max = 20        # retard maximal sans reprogrammation
retard_repro = 500     # retard maximal si le rendez-vous est reprogrammé
vitesse = 50           # km/h
ouverture = 480        # ouverture de l'entrepôt (08h00)
fermeture = 1200       # fermeture de l'entrepôt (20h00)
depart_min = 480       # les conducteurs ne partent pas avant 08h00
horizon = 1800         # borne haute des variables de temps
Q = 1                  # 1 seul quai de déchargement
file_attente = 2       # au plus 2 véhicules en attente en même temps
seuil_km = 8           # deux points ne sont regroupés que s'ils sont à moins de 8 km l'un de l'autre
lam = 0.1              # pénalité par minute d'écart entre deux rendez-vous regroupés
poids_retard = 0.01    # poids du retard par rapport à l'attente dans l'objectif de l'étape 2


def hhmm(minutes):
    return f"{minutes//60:02d}h{minutes%60:02d}"


# ---- DISTANCES ENTRE POINTS ----

DIST = {}
with open("distances_inter_points.csv", newline="", encoding="utf-8") as f:
    lecteur = csv.reader(f)
    entete = next(lecteur)[1:]
    for ligne in lecteur:
        DIST[ligne[0]] = {autre: float(d) for autre, d in zip(entete, ligne[1:])}

# ---- ETAPE 1 : CHOIX DES PAIRES ----

# une paire (i, j) est candidate si les rendez-vous sont proches et les points voisins
# le véhicule part du point le plus éloigné de l'entrepôt, passe par l'autre, puis va à l'entrepôt
paires = []
for i, j in itertools.combinations(POINTS, 2):
    ecart = abs(POINTS[i]["HRDV"] - POINTS[j]["HRDV"])
    d = DIST[i][j]
    if ecart <= avance_max + retard_max and d <= seuil_km:
        depart, second = (i, j) if POINTS[i]["km"] >= POINTS[j]["km"] else (j, i)
        gain = POINTS[depart]["km"] - d    # km économisés par rapport à deux trajets séparés
        paires.append({"tournee": [depart, second], "distance": d, "ecart": ecart,
                       "gain": gain, "poids": gain - lam * ecart})

m1 = cp_model.CpModel()
x = [m1.new_bool_var(f"x_{k}") for k in range(len(paires))]   # x[k] = 1 si la paire k est retenue

for p in POINTS:   # chaque point est dans au plus une paire
    m1.add_at_most_one(x[k] for k, pr in enumerate(paires) if p in pr["tournee"])

m1.maximize(sum(round(1000 * pr["poids"]) * x[k] for k, pr in enumerate(paires)))   # poids ×1000 : CP-SAT travaille en entiers

solveur1 = cp_model.CpSolver()
statut1 = solveur1.solve(m1)
print("Étape 1 (choix des paires) :", solveur1.status_name(statut1), "| objectif :", round(solveur1.objective_value / 1000, 2))

choisies = [pr for k, pr in enumerate(paires) if solveur1.value(x[k]) == 1]
regroupes = [p for pr in choisies for p in pr["tournee"]]
tournees = [pr["tournee"] for pr in choisies] + [[p] for p in POINTS if p not in regroupes]   # une tournée = liste de points, le premier est le point de départ

for pr in choisies:
    print(f"  {pr['tournee'][0]} -> {pr['tournee'][1]} : gain {pr['gain']:.1f} km, écart RDV {pr['ecart']} min")

# contrôles : aucun point oublié ou en double, et les km économisés sont bien la somme des gains
assert sorted(p for t in tournees for p in t) == sorted(POINTS), "Un point manque ou apparaît deux fois"
km_tournee = {}
for t in tournees:
    km_tournee[tuple(t)] = DIST[t[0]][t[1]] + POINTS[t[1]]["km"] if len(t) == 2 else POINTS[t[0]]["km"]
economie = sum(v["km"] for v in POINTS.values()) - sum(km_tournee.values())
assert abs(economie - sum(pr["gain"] for pr in choisies)) < 1e-6, "Les km économisés ne correspondent pas aux gains"
print(f"  {len(tournees)} tournées pour {len(POINTS)} points, {economie:.1f} km économisés\n")

# ---- ETAPE 2 : PLANNING DES TOURNEES SUR LE QUAI ----

m2 = cp_model.CpModel()
a, dep, s, w, r, repro = {}, {}, {}, {}, {}, {}
retard_point = {}
attentes, quais = [], []
tc_min, tc_max, trajet, attente_aller, arrivee_repro = {}, {}, {}, {}, {}

for t in tournees:
    nom = "+".join(t)
    hrdv = [POINTS[p]["HRDV"] for p in t]
    tc_min[nom], tc_max[nom] = min(hrdv), max(hrdv)
    trajet[nom] = math.ceil(km_tournee[tuple(t)] / vitesse * 60)
    attente_aller[nom] = sum(POINTS[p]["attente_aller"] for p in t)
    arrivee_repro[nom] = max(tc_max[nom], depart_min + trajet[nom] + attente_aller[nom])   # heure d'arrivée imposée si reprogrammé

    a[nom] = m2.new_int_var(0, horizon, f"a_{nom}")       # arrivée
    dep[nom] = m2.new_int_var(0, horizon, f"dep_{nom}")   # départ du point de chargement
    s[nom] = m2.new_int_var(0, horizon, f"s_{nom}")       # début de déchargement
    w[nom] = m2.new_int_var(0, horizon, f"w_{nom}")       # attente
    r[nom] = m2.new_int_var(0, horizon, f"r_{nom}")       # retard par rapport au dernier rendez-vous de la tournée
    repro[nom] = m2.new_bool_var(f"repro_{nom}")          # 1 si le rendez-vous est reprogrammé

    m2.add(a[nom] == dep[nom] + trajet[nom] + attente_aller[nom])
    m2.add(a[nom] >= tc_min[nom] - avance_max)
    m2.add(a[nom] >= ouverture)
    m2.add(a[nom] <= fermeture)
    m2.add(dep[nom] >= depart_min)
    m2.add(s[nom] >= a[nom])
    m2.add(w[nom] == s[nom] - a[nom])
    m2.add(r[nom] == s[nom] - tc_max[nom])
    m2.add(r[nom] <= retard_repro)
    m2.add(r[nom] <= retard_max).only_enforce_if(repro[nom].negated())   # le retard ne dépasse retard_max que si reprogrammé
    m2.add(a[nom] == arrivee_repro[nom]).only_enforce_if(repro[nom])     # reprogrammé : arrivée à l'heure imposée

    for p, h in zip(t, hrdv):   # retard de chaque point par rapport à son propre rendez-vous
        retard_point[p] = m2.new_int_var(0, horizon, f"retard_{p}")
        m2.add(retard_point[p] == s[nom] - h)

    attentes.append(m2.new_interval_var(a[nom], w[nom], s[nom], f"att_{nom}"))
    quais.append(m2.new_fixed_size_interval_var(s[nom], delta * len(t), f"quai_{nom}"))

n = len(tournees)
m2.add_cumulative(quais, [1] * n, Q)
m2.add_cumulative(attentes, [1] * n, file_attente)

# objectif : attente + 0,01 × retard, multiplié par 100 pour rester en entiers
m2.minimize(100 * sum(w.values()) + round(100 * poids_retard) * sum(retard_point.values()))

solveur2 = cp_model.CpSolver()
solveur2.parameters.max_time_in_seconds = 120
statut2 = solveur2.solve(m2)
print("Étape 2 (planning des tournées) :", solveur2.status_name(statut2))

if statut2 in (cp_model.OPTIMAL, cp_model.FEASIBLE):
    v = solveur2.value
    attente_totale = sum(v(w[nom]) for nom in w)
    retard_total = sum(v(retard_point[p]) for p in retard_point)
    print(f"attente globale : {attente_totale} min | retard sur le planning : {retard_total} min")
    for nom in sorted(w, key=lambda t: v(s[t])):
        print(nom, "TC", hhmm(tc_min[nom]), hhmm(tc_max[nom]), "départ", hhmm(v(dep[nom])), "arrivée", hhmm(v(a[nom])),
              "début du dechargement", hhmm(v(s[nom])), "attente", v(w[nom]), "retard", v(r[nom]), "repro", v(repro[nom]))
    max_attente = max(sum(1 for i in a if v(a[i]) <= v(a[j]) < v(s[i])) for j in a)
    print("Max de véhicules en attente en même temps :", max_attente, "(limite", file_attente, ")")
