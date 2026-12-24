from ortools.sat.python import cp_model  # on importe le solveur OR-Tools, comme dans les autres codes

# Mutualisation : deux points proches peuvent être servis par un seul camion.
# Étape 1 : on choisit les paires de points à regrouper.
# Étape 2 : on fait le planning sur le quai, comme dans version6.py.
# Les distances entre points sont celles d'Anas (fichier distances_inter_points.csv).

POINTS = {  # chaque point a son rendez-vous HRDV (en minutes) et sa distance km à l'entrepôt
    "p1":  {"HRDV": 780,  "km": 3.2},   # p1 : rendez-vous à 13:00, à 3,2 km de l'entrepôt
    "p2":  {"HRDV": 600,  "km": 9.8},   # p2 : rendez-vous à 10:00
    "p3":  {"HRDV": 810,  "km": 17.2},  # p3 : rendez-vous à 13:30
    "p4":  {"HRDV": 1020, "km": 7.3},   # p4 : rendez-vous à 17:00
    "p5":  {"HRDV": 960,  "km": 11.0},  # p5 : rendez-vous à 16:00
    "p6":  {"HRDV": 1050, "km": 4.5},   # p6 : rendez-vous à 17:30
    "p7":  {"HRDV": 870,  "km": 6.6},   # p7 : rendez-vous à 14:30
    "p8":  {"HRDV": 540,  "km": 4.6},   # p8 : rendez-vous à 09:00
    "p9":  {"HRDV": 480,  "km": 4.3},   # p9 : rendez-vous à 08:00
    "p10": {"HRDV": 570,  "km": 6.9},   # p10 : rendez-vous à 09:30
    "p11": {"HRDV": 810,  "km": 11.7},  # p11 : rendez-vous à 13:30
    "p12": {"HRDV": 570,  "km": 18.2},  # p12 : rendez-vous à 09:30
    "p13": {"HRDV": 570,  "km": 7.4},   # p13 : rendez-vous à 09:30
    "p14": {"HRDV": 630,  "km": 22.8},  # p14 : rendez-vous à 10:30
    "p15": {"HRDV": 570,  "km": 4.0},   # p15 : rendez-vous à 09:30
    "p18": {"HRDV": 720,  "km": 10.5},  # p18 : rendez-vous à 12:00
}

delta = 20          # durée d'un déchargement (minutes)
avance_max = 30     # un camion arrive au plus 30 min avant son rendez-vous
vitesse = 30        # vitesse du camion (km/h)
Q = 1               # 1 seul quai de déchargement
file_attente = 2    # au plus 2 camions en attente en même temps
ouverture = 360     # l'entrepôt ouvre à 06:00

ecart_max = 50      # on regroupe deux points si leurs rendez-vous sont à moins de 50 min l'un de l'autre
dist_max = 8        # et s'ils sont à moins de 8 km l'un de l'autre
lam = 0.1           # on enlève 0,1 point de gain par minute d'écart entre les deux rendez-vous


def hhmm(minutes):  # transforme des minutes en heure, exemple : 810 -> "13:30"
    return f"{minutes//60:02d}:{minutes%60:02d}"  # heures = minutes // 60, minutes restantes = minutes % 60


def trajet(km):  # durée du trajet en minutes pour une distance en km
    return round(km/vitesse*60)  # exemple : 17,2 km -> 34 minutes


# ---- LECTURE DES DISTANCES ENTRE POINTS ----

fichier = open("distances_inter_points.csv")  # on ouvre le fichier des distances
lignes = fichier.readlines()                  # lignes = liste des lignes du fichier
fichier.close()                               # on ferme le fichier

entete = lignes[0].strip().split(",")  # première ligne : ["point", "p1", "p2", ...]

D = {}  # D["p3"]["p11"] sera la distance entre p3 et p11 (km)
for k in range(1, len(lignes)):               # on parcourt les lignes, sauf la première
    morceaux = lignes[k].strip().split(",")   # exemple : ["p3", "14.0", "10.2", ...]
    nom = morceaux[0]                         # le premier morceau est le nom du point
    D[nom] = {}                               # on prépare les distances de ce point
    for c in range(1, len(morceaux)):         # on parcourt les autres morceaux
        D[nom][entete[c]] = float(morceaux[c])  # distance de nom vers entete[c], transformée en nombre

# ---- ÉTAPE 1 : CHOIX DES PAIRES ----

noms = list(POINTS)  # liste des noms des points : ["p1", "p2", ...]
paires = []          # liste des paires possibles

for u in range(len(noms)):               # premier point du couple
    for v in range(u + 1, len(noms)):    # second point : on commence après u pour ne pas tester deux fois le même couple
        i = noms[u]                      # nom du premier point
        j = noms[v]                      # nom du second point

        ecart = abs(POINTS[i]["HRDV"] - POINTS[j]["HRDV"])  # écart en minutes entre les deux rendez-vous
        if ecart <= ecart_max and D[i][j] <= dist_max:      # rendez-vous proches ET points voisins
            if POINTS[i]["km"] >= POINTS[j]["km"]:          # le camion part du point le plus loin de l'entrepôt
                depart = i                                  # i est le plus loin
                second = j                                  # j est visité en second
            else:
                depart = j                                  # j est le plus loin
                second = i                                  # i est visité en second

            gain = POINTS[depart]["km"] - D[i][j]           # km économisés par le regroupement
            poids = gain - lam * ecart                      # score de la paire : le gain moins la pénalité d'écart
            paires.append({"depart": depart, "second": second, "gain": gain, "poids": poids})  # on garde la paire

m1 = cp_model.CpModel()  # modèle de l'étape 1

x = []                                       # x[k] vaut 1 si on garde la paire k, 0 sinon
for k in range(len(paires)):                 # une variable par paire
    x.append(m1.new_bool_var(f"x_{k}"))      # variable qui vaut 0 ou 1

for p in POINTS:                             # pour chaque point
    liste = []                               # les paires qui contiennent ce point
    for k in range(len(paires)):             # on regarde chaque paire
        if paires[k]["depart"] == p or paires[k]["second"] == p:  # si le point p est dans la paire k
            liste.append(x[k])               # on ajoute la variable de cette paire
    m1.add_at_most_one(liste)                # un point est dans au plus une paire

termes = []                                  # le score de chaque paire gardée
for k in range(len(paires)):                 # pour chaque paire
    poids_entier = round(1000 * paires[k]["poids"])  # OR-Tools veut des entiers : 1,5 devient 1500
    termes.append(poids_entier * x[k])       # compte le score seulement si la paire est gardée
m1.maximize(sum(termes))                     # on maximise la somme des scores

solveur1 = cp_model.CpSolver()               # solveur de l'étape 1
statut1 = solveur1.solve(m1)                 # on résout
print("paires :", solveur1.status_name(statut1))  # affiche OPTIMAL

choisies = []                                # les paires gardées
for k in range(len(paires)):                 # pour chaque paire
    if solveur1.value(x[k]) == 1:            # si le solveur l'a gardée
        choisies.append(paires[k])           # on la met dans choisies

tours = []                                   # chaque tournée est une liste de points, exemple : ["p3", "p11"]
for pr in choisies:                          # d'abord les paires
    tours.append([pr["depart"], pr["second"]])  # une tournée avec 2 points, le départ en premier
    print(f"  {pr['depart']} -> {pr['second']} : gain {pr['gain']:.1f} km")  # affiche la paire et son gain

for p in POINTS:                             # ensuite les points seuls
    deja = False                             # p est-il déjà dans une paire ?
    for t in tours:                          # on regarde chaque tournée
        if p in t:                           # si p est dedans
            deja = True                      # alors p est déjà placé
    if deja == False:                        # si p n'est dans aucune paire
        tours.append([p])                    # il fait sa tournée tout seul, exemple : ["p1"]

# ---- VÉRIFICATIONS ----

for p in POINTS:                             # chaque point doit être dans exactement une tournée
    nb = 0                                   # nombre de tournées qui contiennent p
    for t in tours:                          # on regarde chaque tournée
        if p in t:                           # si p est dedans
            nb = nb + 1                      # on compte
    assert nb == 1, "un point manque ou est en double"  # sinon le script s'arrête

km_tour = []                                 # km de chaque tournée
for t in tours:                              # pour chaque tournée
    if len(t) == 2:                          # tournée à 2 points
        km = D[t[0]][t[1]] + POINTS[t[1]]["km"]  # distance entre les 2 points + distance du second à l'entrepôt
    else:                                    # point seul
        km = POINTS[t[0]]["km"]              # sa distance à l'entrepôt
    km_tour.append(km)                       # on garde les km de la tournée

km_avant = 0                                 # km si chaque point avait son camion
for p in POINTS:
    km_avant = km_avant + POINTS[p]["km"]    # on additionne les km de tous les points
km_apres = 0                                 # km avec les tournées
for km in km_tour:
    km_apres = km_apres + km                 # on additionne les km des tournées
economie = km_avant - km_apres               # km économisés

gain_total = 0                               # somme des gains des paires gardées
for pr in choisies:
    gain_total = gain_total + pr["gain"]
assert abs(economie - gain_total) < 0.000001, "les km économisés ne correspondent pas aux gains"  # les deux doivent être égaux

print(f"  {len(tours)} tournées, {economie:.1f} km économisés\n")  # exemple : 12 tournées, 27.1 km économisés

# ---- ÉTAPE 2 : PLANNING DES TOURNÉES (comme version6.py) ----

m = cp_model.CpModel()                       # modèle de l'étape 2
a, s, w, r = {}, {}, {}, {}                  # arrivée, début du déchargement, attente, retard
attentes, quais = [], []                     # intervalles d'attente et d'occupation du quai

for i in range(len(tours)):                  # pour chaque tournée i
    t = tours[i]                             # la tournée i, exemple : ["p3", "p11"]
    hr = []                                  # les rendez-vous des points de la tournée
    for p in t:
        hr.append(POINTS[p]["HRDV"])         # exemple : [810, 810]

    a[i] = m.new_int_var(max(ouverture, min(hr) - avance_max), 1440, f"a_{i}")  # arrivée : pas avant l'ouverture ni 30 min avant le premier rendez-vous
    s[i] = m.new_int_var(0, 1440, f"s_{i}")  # début du déchargement
    w[i] = m.new_int_var(0, 1440, f"w_{i}")  # attente
    r[i] = m.new_int_var(0, 1440, f"r_{i}")  # retard

    m.add(r[i] == s[i] - max(hr))            # retard = début du déchargement - dernier rendez-vous de la tournée
    m.add(s[i] >= a[i])                      # on ne décharge pas avant d'être arrivé
    m.add(w[i] == s[i] - a[i])               # attente = début du déchargement - arrivée

    attentes.append(m.new_interval_var(a[i], w[i], s[i], f"att_{i}"))  # intervalle pendant lequel la tournée attend
    quais.append(m.new_fixed_size_interval_var(s[i], delta * len(t), f"quai_{i}"))  # quai occupé delta par point : 40 min pour 2 points

n = len(tours)                               # nombre de tournées
m.add_cumulative(quais, [1] * n, Q)          # au plus Q tournées sur le quai en même temps
m.add_cumulative(attentes, [1] * n, file_attente)  # au plus 2 tournées en attente en même temps

m.minimize(1000 * sum(r.values()) + sum(w.values()))  # on minimise d'abord le retard (poids 1000), puis l'attente
solveur = cp_model.CpSolver()                # solveur de l'étape 2
statut = solveur.solve(m)                    # on résout

print(solveur.status_name(statut))           # affiche OPTIMAL

total = 0                                    # attente totale
print(f"{'tournée':<10}{'HRDV':>13}{'départ':>9}{'arrivée':>9}{'quai':>9}{'attente':>9}")  # titres des colonnes
for i in range(len(tours)):                  # pour chaque tournée
    t = tours[i]                             # la tournée i
    arrivee = solveur.value(a[i])            # heure d'arrivée trouvée
    attente = solveur.value(w[i])            # attente trouvée
    total = total + attente                  # on ajoute à l'attente totale

    nom = t[0]                               # nom de la tournée : le premier point
    if len(t) == 2:                          # si la tournée a 2 points
        nom = nom + "+" + t[1]               # exemple : "p3+p11"

    heures = hhmm(POINTS[t[0]]["HRDV"])      # rendez-vous du premier point
    if len(t) == 2:                          # si 2 points
        heures = heures + "/" + hhmm(POINTS[t[1]]["HRDV"])  # on ajoute le rendez-vous du second, exemple : "13:30/13:30"

    print(f"{nom:<10}{heures:>13}"           # nom et rendez-vous
          f"{hhmm(arrivee - trajet(km_tour[i])):>9}"  # départ = arrivée - durée du trajet
          f"{hhmm(arrivee):>9}"              # heure d'arrivée
          f"{hhmm(solveur.value(s[i])):>9}"  # heure de début du déchargement
          f"{attente:>9}")                   # attente en minutes
print(f"\nattente totale : {total} min")     # somme des attentes

retard_total = 0                             # retard total
en_retard = 0                                # nombre de tournées en retard
for i in range(len(tours)):                  # pour chaque tournée
    retard_total = retard_total + solveur.value(r[i])  # on ajoute son retard
    if solveur.value(r[i]) > 0:              # si elle est en retard
        en_retard = en_retard + 1            # on la compte
print(f"retard total : {retard_total} min sur {en_retard} tournées")  # affiche le retard total
