import csv
from ortools.sat.python import cp_model

# Mutualisation : deux points proches peuvent être servis par un seul véhicule.
# Étape 1 : on choisit les paires de points à regrouper.
# Étape 2 : on planifie les tournées sur le quai, comme dans version6.py.
# Les distances entre points sont celles d'Anas (distances_inter_points.csv).

POINTS = {
    "p1":  {"HRDV": 780,  "km": 3.2},
    "p2":  {"HRDV": 600,  "km": 9.8},
    "p3":  {"HRDV": 810,  "km": 17.2},
    "p4":  {"HRDV": 1020, "km": 7.3},
    "p5":  {"HRDV": 960,  "km": 11.0},
    "p6":  {"HRDV": 1050, "km": 4.5},
    "p7":  {"HRDV": 870,  "km": 6.6},
    "p8":  {"HRDV": 540,  "km": 4.6},
    "p9":  {"HRDV": 480,  "km": 4.3},
    "p10": {"HRDV": 570,  "km": 6.9},
    "p11": {"HRDV": 810,  "km": 11.7},
    "p12": {"HRDV": 570,  "km": 18.2},
    "p13": {"HRDV": 570,  "km": 7.4},
    "p14": {"HRDV": 630,  "km": 22.8},
    "p15": {"HRDV": 570,  "km": 4.0},
    "p18": {"HRDV": 720,  "km": 10.5},
}

delta = 20
avance_max = 30
vitesse = 30
Q = 1  # 1 seul quai de déchargement
file_attente = 2
ouverture = 360

ecart_max = 50  # deux points sont regroupés si leurs HRDV sont à moins de 50 min
dist_max = 8    # et s'ils sont à moins de 8 km l'un de l'autre
lam = 0.1       # pénalité par minute d'écart entre les deux HRDV


def hhmm(minutes):
    return f"{minutes//60:02d}:{minutes%60:02d}"


# distances entre points (km)
D = {}
with open("distances_inter_points.csv", newline="", encoding="utf-8") as f:
    for ligne in csv.DictReader(f):
        D[ligne["point"]] = {p: float(ligne[p]) for p in POINTS}

# ---- ÉTAPE 1 : choix des paires ----

paires = []
noms = list(POINTS)
for u in range(len(noms)):
    for v in range(u + 1, len(noms)):
        i, j = noms[u], noms[v]
        ecart = abs(POINTS[i]["HRDV"] - POINTS[j]["HRDV"])
        if ecart <= ecart_max and D[i][j] <= dist_max:
            # le véhicule part du point le plus loin de l'entrepôt
            depart, second = (i, j) if POINTS[i]["km"] >= POINTS[j]["km"] else (j, i)
            gain = POINTS[depart]["km"] - D[i][j]  # km économisés
            paires.append((depart, second, gain, gain - lam * ecart))

m1 = cp_model.CpModel()
x = [m1.new_bool_var(f"x{k}") for k in range(len(paires))]

for p in POINTS:  # un point est dans au plus une paire
    m1.add_at_most_one(x[k] for k in range(len(paires)) if p in paires[k][:2])

m1.maximize(sum(round(1000 * paires[k][3]) * x[k] for k in range(len(paires))))
solveur1 = cp_model.CpSolver()
statut1 = solveur1.solve(m1)
print("paires :", solveur1.status_name(statut1))

choisies = [paires[k] for k in range(len(paires)) if solveur1.value(x[k]) == 1]
tours = [[d, s2] for d, s2, g, po in choisies]
tours += [[p] for p in POINTS if all(p not in t for t in tours)]  # les autres points restent seuls

for d, s2, g, po in choisies:
    print(f"  {d} -> {s2} : gain {g:.1f} km")

# vérifications : aucun point manquant ou en double, et km économisés = somme des gains
assert sorted(p for t in tours for p in t) == sorted(POINTS)
km_tour = [D[t[0]][t[1]] + POINTS[t[1]]["km"] if len(t) == 2 else POINTS[t[0]]["km"] for t in tours]
economie = sum(v["km"] for v in POINTS.values()) - sum(km_tour)
assert abs(economie - sum(g for d, s2, g, po in choisies)) < 1e-6
print(f"  {len(tours)} tournées, {economie:.1f} km économisés\n")

# ---- ÉTAPE 2 : planning des tournées (comme version6.py) ----

m = cp_model.CpModel()
a, s, w, r = {}, {}, {}, {}
attentes, quais = [], []

for i, t in enumerate(tours):
    hr = [POINTS[p]["HRDV"] for p in t]

    a[i] = m.new_int_var(max(ouverture, min(hr) - avance_max), 1440, f"a_{i}")
    s[i] = m.new_int_var(0, 1440, f"s_{i}")
    w[i] = m.new_int_var(0, 1440, f"w_{i}")
    r[i] = m.new_int_var(0, 1440, f"r_{i}")

    m.add(r[i] == s[i] - max(hr))  # retard par rapport au dernier HRDV de la tournée
    m.add(s[i] >= a[i])
    m.add(w[i] == s[i] - a[i])

    attentes.append(m.new_interval_var(a[i], w[i], s[i], f"att_{i}"))
    quais.append(m.new_fixed_size_interval_var(s[i], delta * len(t), f"quai_{i}"))  # 2 points = 2 déchargements

n = len(tours)
m.add_cumulative(quais, [1] * n, Q)
m.add_cumulative(attentes, [1] * n, file_attente)

m.minimize(1000 * sum(r.values()) + sum(w.values()))
solveur = cp_model.CpSolver()
statut = solveur.solve(m)

print(solveur.status_name(statut))

total = 0
print(f"{'tournée':<10}{'HRDV':>13}{'départ':>9}{'arrivée':>9}{'quai':>9}{'attente':>9}")
for i, t in enumerate(tours):
    arrivee = solveur.value(a[i])
    attente = solveur.value(w[i])
    total += attente
    hr = "/".join(hhmm(POINTS[p]["HRDV"]) for p in t)
    print(f"{'+'.join(t):<10}{hr:>13}"
          f"{hhmm(arrivee - round(km_tour[i]/vitesse*60)):>9}"
          f"{hhmm(arrivee):>9}"
          f"{hhmm(solveur.value(s[i])):>9}"
          f"{attente:>9}")
print(f"\nattente totale : {total} min")

retard_total = sum(solveur.value(r[i]) for i in range(n))
en_retard = sum(1 for i in range(n) if solveur.value(r[i]) > 0)
print(f"retard total : {retard_total} min sur {en_retard} tournées")
