"""
Nettoyage des fichiers DPE de l'ADEME (neuf et existant) et création des tables
du modèle en étoile pour Power BI.

On lit les deux CSV sans les modifier et on écrit dans le dossier de sortie :
fait_dpe.csv, les dimensions (géo, date, étiquette, période) et un rapport qualité.

Exemple :
    python prepare_dpe.py --neuf dpe02neuf.csv --ancien dpe03existant.csv --out data
    (ajouter --limit 50000 pour tester sur peu de lignes)
"""
import argparse
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

# Référentiels
ETIQUETTES = [
    # lettre, ordre, conso_min, conso_max, ges_min, ges_max, couleur, libellé
    ("A", 1, 0, 70, 0, 6, "#009C6D", "Extrêmement performant"),
    ("B", 2, 70, 110, 6, 11, "#52B153", "Très performant"),
    ("C", 3, 110, 180, 11, 30, "#78BD76", "Performant"),
    ("D", 4, 180, 250, 30, 50, "#F4E70F", "Assez performant"),
    ("E", 5, 250, 330, 50, 70, "#F0B40F", "Peu performant"),
    ("F", 6, 330, 420, 70, 100, "#EB8235", "Très peu performant"),
    ("G", 7, 420, None, 100, None, "#D7221F", "Extrêmement peu performant"),
]

PERIODES = [
    ("avant 1948", 1, None, 1947),
    ("1948-1974", 2, 1948, 1974),
    ("1975-1977", 3, 1975, 1977),
    ("1978-1982", 4, 1978, 1982),
    ("1983-1988", 5, 1983, 1988),
    ("1989-2000", 6, 1989, 2000),
    ("2001-2005", 7, 2001, 2005),
    ("2006-2012", 8, 2006, 2012),
    ("2013-2021", 9, 2013, 2021),
    ("après 2021", 10, 2022, None),
]

REGIONS = {
    "01": "Guadeloupe", "02": "Martinique", "03": "Guyane", "04": "La Réunion",
    "06": "Mayotte", "11": "Île-de-France", "24": "Centre-Val de Loire",
    "27": "Bourgogne-Franche-Comté", "28": "Normandie", "32": "Hauts-de-France",
    "44": "Grand Est", "52": "Pays de la Loire", "53": "Bretagne",
    "75": "Nouvelle-Aquitaine", "76": "Occitanie",
    "84": "Auvergne-Rhône-Alpes", "93": "Provence-Alpes-Côte d'Azur",
    "94": "Corse",
}

DEPARTEMENTS = {
    "01": ("Ain", "84"), "02": ("Aisne", "32"), "03": ("Allier", "84"),
    "04": ("Alpes-de-Haute-Provence", "93"), "05": ("Hautes-Alpes", "93"),
    "06": ("Alpes-Maritimes", "93"), "07": ("Ardèche", "84"),
    "08": ("Ardennes", "44"), "09": ("Ariège", "76"), "10": ("Aube", "44"),
    "11": ("Aude", "76"), "12": ("Aveyron", "76"),
    "13": ("Bouches-du-Rhône", "93"), "14": ("Calvados", "28"),
    "15": ("Cantal", "84"), "16": ("Charente", "75"),
    "17": ("Charente-Maritime", "75"), "18": ("Cher", "24"),
    "19": ("Corrèze", "75"), "2A": ("Corse-du-Sud", "94"),
    "2B": ("Haute-Corse", "94"), "21": ("Côte-d'Or", "27"),
    "22": ("Côtes-d'Armor", "53"), "23": ("Creuse", "75"),
    "24": ("Dordogne", "75"), "25": ("Doubs", "27"), "26": ("Drôme", "84"),
    "27": ("Eure", "28"), "28": ("Eure-et-Loir", "24"),
    "29": ("Finistère", "53"), "30": ("Gard", "76"),
    "31": ("Haute-Garonne", "76"), "32": ("Gers", "76"),
    "33": ("Gironde", "75"), "34": ("Hérault", "76"),
    "35": ("Ille-et-Vilaine", "53"), "36": ("Indre", "24"),
    "37": ("Indre-et-Loire", "24"), "38": ("Isère", "84"), "39": ("Jura", "27"),
    "40": ("Landes", "75"), "41": ("Loir-et-Cher", "24"), "42": ("Loire", "84"),
    "43": ("Haute-Loire", "84"), "44": ("Loire-Atlantique", "52"),
    "45": ("Loiret", "24"), "46": ("Lot", "76"), "47": ("Lot-et-Garonne", "75"),
    "48": ("Lozère", "76"), "49": ("Maine-et-Loire", "52"),
    "50": ("Manche", "28"), "51": ("Marne", "44"), "52": ("Haute-Marne", "44"),
    "53": ("Mayenne", "52"), "54": ("Meurthe-et-Moselle", "44"),
    "55": ("Meuse", "44"), "56": ("Morbihan", "53"), "57": ("Moselle", "44"),
    "58": ("Nièvre", "27"), "59": ("Nord", "32"), "60": ("Oise", "32"),
    "61": ("Orne", "28"), "62": ("Pas-de-Calais", "32"),
    "63": ("Puy-de-Dôme", "84"), "64": ("Pyrénées-Atlantiques", "75"),
    "65": ("Hautes-Pyrénées", "76"), "66": ("Pyrénées-Orientales", "76"),
    "67": ("Bas-Rhin", "44"), "68": ("Haut-Rhin", "44"), "69": ("Rhône", "84"),
    "70": ("Haute-Saône", "27"), "71": ("Saône-et-Loire", "27"),
    "72": ("Sarthe", "52"), "73": ("Savoie", "84"),
    "74": ("Haute-Savoie", "84"), "75": ("Paris", "11"),
    "76": ("Seine-Maritime", "28"), "77": ("Seine-et-Marne", "11"),
    "78": ("Yvelines", "11"), "79": ("Deux-Sèvres", "75"),
    "80": ("Somme", "32"), "81": ("Tarn", "76"), "82": ("Tarn-et-Garonne", "76"),
    "83": ("Var", "93"), "84": ("Vaucluse", "93"), "85": ("Vendée", "52"),
    "86": ("Vienne", "75"), "87": ("Haute-Vienne", "75"), "88": ("Vosges", "44"),
    "89": ("Yonne", "27"), "90": ("Territoire de Belfort", "27"),
    "91": ("Essonne", "11"), "92": ("Hauts-de-Seine", "11"),
    "93": ("Seine-Saint-Denis", "11"), "94": ("Val-de-Marne", "11"),
    "95": ("Val-d'Oise", "11"), "971": ("Guadeloupe", "01"),
    "972": ("Martinique", "02"), "973": ("Guyane", "03"),
    "974": ("La Réunion", "04"), "976": ("Mayotte", "06"),
}

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]

# valeurs acceptées, en dehors on vide la valeur
BORNES = {
    "surface_habitable_logement": (8, 1000),       # m²
    "conso_5_usages_par_m2_ep": (0, 1500),         # kWhEP/m²/an
    "emission_ges_5_usages_par_m2": (0, 300),      # kgCO2/m²/an
    "cout_total_5_usages": (0, 50000),             # €/an (logement)
    "cout_chauffage": (0, 40000),                  # €/an
    "conso_5_usages_ep": (0, 1_000_000),           # kWhEP/an (logement)
}
DATE_MIN = pd.Timestamp("2021-07-01")  # début du nouveau DPE

CODES_STR = ["numero_dpe", "numero_dpe_remplace", "code_insee_ban",
             "code_postal_ban", "code_departement_ban", "code_region_ban",
             "code_postal_brut"]


# Fonctions utilitaires
def lire(path, type_dpe, limit):
    df = pd.read_csv(path, dtype={c: "string" for c in CODES_STR},
                     nrows=limit, low_memory=False)
    df = df.rename(columns={"emission_ges_5_usages par_m2":
                            "emission_ges_5_usages_par_m2"})
    df.insert(1, "type_dpe", type_dpe)
    return df


def nettoyer_code(s, width):
    # ex : '80420.0' donne '80420' et '1000' donne '01000'
    s = s.astype("string").str.strip().str.replace(r"\.0$", "", regex=True)
    s = s.where(s.str.len() > 0)
    return s.str.zfill(width)


def dept_depuis_insee(insee):
    d = insee.str[:2]
    dom = insee.str[:2] == "97"
    d = d.where(~dom, insee.str[:3])
    return d


def dept_depuis_cp(cp, insee):
    # département à partir du code postal (Corse : on regarde le code INSEE)
    d = cp.str[:2]
    d = d.where(d != "97", cp.str[:3])
    corse = d == "20"
    d = d.where(~corse, insee.str[:2].where(insee.str[:2].isin(["2A", "2B"])))
    # Corse sans code INSEE : 200xx et 201xx = 2A, 202xx et 206xx = 2B
    reste = corse & d.isna()
    d = d.mask(reste & cp.str[:3].isin(["200", "201"]), "2A")
    d = d.mask(reste & cp.str[:3].isin(["202", "206"]), "2B")
    return d


def md_table(df):
    cols = list(df.columns)
    lignes = ["| " + " | ".join(map(str, cols)) + " |",
              "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df.iterrows():
        lignes.append("| " + " | ".join(map(str, r.values)) + " |")
    return "\n".join(lignes)


# Traitement principal
def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--neuf", required=True, help="CSV DPE logements neufs")
    ap.add_argument("--ancien", required=True, help="CSV DPE logements existants")
    ap.add_argument("--out", default="data_clean", help="dossier de sortie")
    ap.add_argument("--limit", type=int, default=None,
                    help="nb max de lignes lues par fichier (test)")
    args = ap.parse_args()

    t0 = time.time()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    q = {}  # compteurs pour le rapport qualité

    print("Lecture des fichiers...")
    neuf = lire(args.neuf, "neuf", args.limit)
    ancien = lire(args.ancien, "existant", args.limit)
    q["lignes_neuf"] = len(neuf)
    q["lignes_existant"] = len(ancien)
    df = pd.concat([neuf, ancien], ignore_index=True)
    del neuf, ancien
    n0 = len(df)
    q["lignes_brutes"] = n0
    nulls_avant = df.isna().mean().mul(100).round(1)

    # 1. Doublons
    print("Doublons...")
    df["numero_dpe"] = df["numero_dpe"].str.strip()
    q["sans_numero"] = int(df["numero_dpe"].isna().sum())
    df = df[df["numero_dpe"].notna()]
    dup_exact = df.duplicated()
    q["doublons_exacts"] = int(dup_exact.sum())
    df = df[~dup_exact]
    dup_id = df.duplicated("numero_dpe", keep="last")
    q["doublons_numero"] = int(dup_id.sum())
    df = df[~dup_id]

    # DPE remplacés par un DPE plus récent qui est aussi dans le fichier
    remplaces = set(df["numero_dpe_remplace"].dropna().str.strip())
    df["est_remplace"] = df["numero_dpe"].isin(remplaces)
    q["dpe_remplaces"] = int(df["est_remplace"].sum())

    # 2. Dates
    print("Dates...")
    df["date_etablissement_dpe"] = pd.to_datetime(
        df["date_etablissement_dpe"], errors="coerce")
    today = pd.Timestamp(date.today())
    bad_date = (df["date_etablissement_dpe"].isna()
                | (df["date_etablissement_dpe"] < DATE_MIN)
                | (df["date_etablissement_dpe"] > today))
    q["dates_invalides"] = int(bad_date.sum())
    df = df[~bad_date]

    # 3. Étiquettes
    print("Étiquettes...")
    for c in ["etiquette_dpe", "etiquette_ges"]:
        df[c] = df[c].astype("string").str.strip().str.upper()
    bad_etq = ~df["etiquette_dpe"].isin(list("ABCDEFG"))
    q["etiquettes_invalides"] = int(bad_etq.sum())
    df = df[~bad_etq]
    df.loc[~df["etiquette_ges"].isin(list("ABCDEFG")), "etiquette_ges"] = pd.NA

    # 4. Valeurs numériques aberrantes -> vides
    print("Valeurs aberrantes...")
    q["aberrants"] = {}
    for c, (lo, hi) in BORNES.items():
        df[c] = pd.to_numeric(df[c], errors="coerce")
        m = df[c].notna() & ((df[c] < lo) | (df[c] > hi))
        q["aberrants"][c] = int(m.sum())
        df.loc[m, c] = np.nan
    df["annee_construction"] = pd.to_numeric(df["annee_construction"],
                                             errors="coerce")
    m = df["annee_construction"].notna() & (
        (df["annee_construction"] < 1600)
        | (df["annee_construction"] > df["date_etablissement_dpe"].dt.year + 1))
    q["aberrants"]["annee_construction"] = int(m.sum())
    df.loc[m, "annee_construction"] = np.nan
    df["annee_construction"] = df["annee_construction"].astype("Int64")

    # 5. Textes catégoriels
    for c in ["type_batiment", "periode_construction",
              "type_energie_principale_chauffage", "type_installation_chauffage",
              "qualite_isolation_enveloppe", "zone_climatique"]:
        df[c] = df[c].astype("string").str.strip()
        df[c] = df[c].where(df[c].str.len() > 0)
    df["type_installation_chauffage"] = df["type_installation_chauffage"].fillna("non renseigné")
    df["periode_construction"] = df["periode_construction"].fillna("non renseignée")

    # 6. Géographie
    print("Géographie...")
    insee = nettoyer_code(df["code_insee_ban"], 5)
    cp_ban = nettoyer_code(df["code_postal_ban"], 5)
    cp_brut = nettoyer_code(df["code_postal_brut"], 5)
    cp_brut = cp_brut.where(cp_brut.str.match(r"^\d{5}$") & (cp_brut != "00000"))
    df["code_postal"] = cp_ban.fillna(cp_brut)
    df["code_insee"] = insee

    dep_ban = df["code_departement_ban"].astype("string").str.strip()
    dep_ban = dep_ban.where(dep_ban.isin(list(DEPARTEMENTS)))
    dep = dep_ban.fillna(dept_depuis_insee(insee).where(
        dept_depuis_insee(insee).isin(list(DEPARTEMENTS))))
    q["dept_deduits_cp"] = int((dep.isna() & df["code_postal"].notna()).sum())
    dep = dep.fillna(dept_depuis_cp(df["code_postal"], insee))
    dep = dep.where(dep.isin(list(DEPARTEMENTS)))
    df["code_departement"] = dep
    q["sans_insee"] = int(insee.isna().sum())
    q["sans_departement"] = int(dep.isna().sum())

    geo = df["_geopoint"].astype("string").str.split(",", n=1, expand=True)
    df["latitude"] = pd.to_numeric(geo[0], errors="coerce").round(6)
    df["longitude"] = pd.to_numeric(geo[1], errors="coerce").round(6)

    # clé géo : la commune si on l'a, sinon le département, sinon INCONNU
    df["geo_id"] = df["code_insee"].fillna("DEP_" + df["code_departement"]).fillna("INCONNU")

    # 7. Indicateurs dérivés
    df["date_id"] = df["date_etablissement_dpe"].dt.strftime("%Y%m%d").astype(int)
    df["est_passoire"] = df["etiquette_dpe"].isin(["F", "G"])
    df["cout_total_par_m2"] = (df["cout_total_5_usages"]
                               / df["surface_habitable_logement"]).round(2)

    # Dimensions
    print("Dimensions...")
    # dim_geo
    communes = (df[df["code_insee"].notna()]
                .groupby("code_insee")
                .agg(nom_commune=("nom_commune_ban",
                                  lambda s: s.mode().iat[0] if s.notna().any() else pd.NA),
                     code_postal=("code_postal",
                                  lambda s: s.mode().iat[0] if s.notna().any() else pd.NA),
                     code_departement=("code_departement",
                                       lambda s: s.mode().iat[0] if s.notna().any() else pd.NA),
                     latitude=("latitude", "median"),
                     longitude=("longitude", "median"))
                .reset_index()
                .rename(columns={"code_insee": "geo_id"}))
    communes.insert(1, "niveau", "commune")
    communes.insert(2, "code_insee", communes["geo_id"])
    deps_sans = sorted(df.loc[df["code_insee"].isna() & df["code_departement"].notna(),
                              "code_departement"].unique())
    dep_rows = pd.DataFrame({"geo_id": ["DEP_" + d for d in deps_sans],
                             "niveau": "département", "code_insee": pd.NA,
                             "nom_commune": "(commune inconnue)",
                             "code_postal": pd.NA, "code_departement": deps_sans,
                             "latitude": np.nan, "longitude": np.nan})
    dep_rows.loc[len(dep_rows)] = {"geo_id": "INCONNU", "niveau": "inconnu",
                                   "code_insee": pd.NA, "nom_commune": "(inconnu)",
                                   "code_postal": pd.NA, "code_departement": pd.NA,
                                   "latitude": np.nan, "longitude": np.nan}
    dim_geo = pd.concat([communes.astype(object), dep_rows.astype(object)],
                        ignore_index=True)
    dim_geo[["latitude", "longitude"]] = dim_geo[["latitude", "longitude"]].astype(float)
    dim_geo["nom_departement"] = dim_geo["code_departement"].map(
        lambda d: DEPARTEMENTS[d][0] if isinstance(d, str) and d in DEPARTEMENTS else "(inconnu)")
    dim_geo["code_region"] = dim_geo["code_departement"].map(
        lambda d: DEPARTEMENTS[d][1] if isinstance(d, str) and d in DEPARTEMENTS else pd.NA)
    dim_geo["nom_region"] = dim_geo["code_region"].map(REGIONS).fillna("(inconnue)")
    dim_geo["outre_mer"] = dim_geo["code_departement"].astype("string").str.len().eq(3).fillna(False)
    dim_geo = dim_geo[["geo_id", "niveau", "code_insee", "nom_commune", "code_postal",
                       "code_departement", "nom_departement", "code_region",
                       "nom_region", "outre_mer", "latitude", "longitude"]]

    # dim_date (calendrier continu)
    jours = pd.date_range(df["date_etablissement_dpe"].min(),
                          df["date_etablissement_dpe"].max(), freq="D")
    dim_date = pd.DataFrame({"date": jours})
    dim_date.insert(0, "date_id", dim_date["date"].dt.strftime("%Y%m%d").astype(int))
    dim_date["annee"] = dim_date["date"].dt.year
    dim_date["semestre"] = (dim_date["date"].dt.month - 1) // 6 + 1
    dim_date["trimestre"] = dim_date["date"].dt.quarter
    dim_date["mois"] = dim_date["date"].dt.month
    dim_date["nom_mois"] = dim_date["mois"].map(lambda m: MOIS[m - 1])
    dim_date["annee_mois"] = dim_date["date"].dt.strftime("%Y-%m")
    dim_date["libelle_trimestre"] = dim_date["annee"].astype(str) + "-T" + dim_date["trimestre"].astype(str)
    dim_date["semaine_iso"] = dim_date["date"].dt.isocalendar().week.astype(int)
    dim_date["jour_semaine"] = dim_date["date"].dt.dayofweek.map(lambda d: JOURS[d])
    dim_date["est_weekend"] = dim_date["date"].dt.dayofweek >= 5
    dim_date["date"] = dim_date["date"].dt.strftime("%Y-%m-%d")

    # dim_etiquette
    dim_etiquette = pd.DataFrame(ETIQUETTES, columns=[
        "etiquette", "ordre", "conso_ep_min_kwh_m2", "conso_ep_max_kwh_m2",
        "ges_min_kg_m2", "ges_max_kg_m2", "couleur_hex", "libelle"])
    dim_etiquette["est_passoire"] = dim_etiquette["etiquette"].isin(["F", "G"])
    dim_etiquette["groupe"] = dim_etiquette["etiquette"].map(
        lambda e: "A-B (performant)" if e in "AB" else
        ("C-E (intermédiaire)" if e in "CDE" else "F-G (passoire)"))

    # dim_periode_construction
    dim_periode = pd.DataFrame(PERIODES, columns=["periode_construction", "ordre",
                                                  "annee_debut", "annee_fin"])
    autres = sorted(set(df["periode_construction"]) - set(dim_periode["periode_construction"]))
    if autres:
        dim_periode = pd.concat([dim_periode, pd.DataFrame({
            "periode_construction": autres,
            "ordre": range(len(dim_periode) + 1, len(dim_periode) + 1 + len(autres))})],
            ignore_index=True)
    dim_periode["annee_debut"] = dim_periode["annee_debut"].astype("Int64")
    dim_periode["annee_fin"] = dim_periode["annee_fin"].astype("Int64")
    dim_periode.insert(0, "periode_id", dim_periode["ordre"])
    dim_periode["epoque"] = dim_periode["annee_fin"].map(
        lambda f: "avant 1975 (avant 1re réglementation thermique)" if pd.notna(f) and f <= 1974
        else ("1975-2012" if pd.notna(f) and f <= 2012 else
              ("après 2012 (RT2012/RE2020)" if pd.notna(f) else "non renseignée")))
    dim_periode.loc[dim_periode["periode_construction"] == "après 2021", "epoque"] = "après 2012 (RT2012/RE2020)"
    df["periode_id"] = df["periode_construction"].map(
        dict(zip(dim_periode["periode_construction"], dim_periode["periode_id"])))

    # Table de faits
    fait = df[[
        "numero_dpe", "type_dpe", "date_id", "geo_id", "periode_id",
        "etiquette_dpe", "etiquette_ges", "type_batiment", "annee_construction",
        "type_energie_principale_chauffage", "type_installation_chauffage",
        "qualite_isolation_enveloppe", "zone_climatique",
        "surface_habitable_logement", "conso_5_usages_par_m2_ep",
        "conso_5_usages_ep", "emission_ges_5_usages_par_m2",
        "cout_total_5_usages", "cout_chauffage", "cout_total_par_m2",
        "est_passoire", "est_remplace", "numero_dpe_remplace",
        "latitude", "longitude",
    ]].rename(columns={"emission_ges_5_usages_par_m2": "emission_ges_par_m2",
                       "conso_5_usages_par_m2_ep": "conso_ep_par_m2",
                       "conso_5_usages_ep": "conso_ep_totale",
                       "surface_habitable_logement": "surface_habitable",
                       "type_energie_principale_chauffage": "energie_chauffage",
                       "type_installation_chauffage": "installation_chauffage",
                       "qualite_isolation_enveloppe": "qualite_isolation",
                       "cout_total_5_usages": "cout_total"})

    # Intégrité référentielle
    q["fk_geo_ko"] = int((~fait["geo_id"].isin(dim_geo["geo_id"])).sum())
    q["fk_date_ko"] = int((~fait["date_id"].isin(dim_date["date_id"])).sum())
    q["fk_etiquette_ko"] = int((~fait["etiquette_dpe"].isin(dim_etiquette["etiquette"])).sum())
    q["fk_periode_ko"] = int(fait["periode_id"].isna().sum())

    # Écriture
    print("Écriture des CSV...")
    opts = dict(index=False, encoding="utf-8-sig", sep=",", float_format="%.2f")
    fait.to_csv(out / "fait_dpe.csv", **opts)
    dim_geo.to_csv(out / "dim_geo.csv", index=False, encoding="utf-8-sig",
                   float_format="%.6f")
    dim_date.to_csv(out / "dim_date.csv", index=False, encoding="utf-8-sig")
    dim_etiquette.to_csv(out / "dim_etiquette.csv", index=False, encoding="utf-8-sig")
    dim_periode.to_csv(out / "dim_periode_construction.csv", index=False, encoding="utf-8-sig")

    # Rapport qualité
    nulls_apres = fait.isna().mean().mul(100).round(1)
    rep = []
    rep.append("# Rapport de qualité des données DPE\n")
    rep.append(f"Généré le {pd.Timestamp.now():%Y-%m-%d %H:%M} - durée {time.time() - t0:.0f} s"
               + (f" - **mode test : {args.limit} lignes max par fichier**" if args.limit else ""))
    rep.append(f"\nSources : `{Path(args.neuf).name}` (neuf) et `{Path(args.ancien).name}` (existant), "
               "lues sans modification.\n")
    rep.append("## 1. Volumétrie\n")
    rep.append(md_table(pd.DataFrame([
        ["Lignes lues - neuf", f"{q['lignes_neuf']:,}"],
        ["Lignes lues - existant", f"{q['lignes_existant']:,}"],
        ["Total brut", f"{q['lignes_brutes']:,}"],
        ["Sans numéro DPE (supprimées)", f"{q['sans_numero']:,}"],
        ["Doublons exacts (supprimés)", f"{q['doublons_exacts']:,}"],
        ["Doublons de numéro DPE (dernier gardé)", f"{q['doublons_numero']:,}"],
        [f"Dates invalides ou hors {DATE_MIN:%Y-%m-%d} → aujourd'hui (supprimées)", f"{q['dates_invalides']:,}"],
        ["Étiquette DPE hors A-G (supprimées)", f"{q['etiquettes_invalides']:,}"],
        ["**Lignes dans fait_dpe**", f"**{len(fait):,}**"],
        ["Taux de conservation", f"{len(fait) / n0:.2%}"],
    ], columns=["Étape", "Lignes"])))
    rep.append("\nRépartition finale par type : "
               + ", ".join(f"{k} = {v:,}" for k, v in fait["type_dpe"].value_counts().items()) + ".")
    rep.append(f"\nDPE remplacés par un DPE plus récent présent dans la base : {q['dpe_remplaces']:,} "
               "(conservés, signalés par `est_remplace` - à filtrer pour compter des logements uniques).\n")

    rep.append("## 2. Valeurs aberrantes (mises à vide, ligne conservée)\n")
    ab = pd.DataFrame([[c, f"{BORNES[c][0]} – {BORNES[c][1]}" if c in BORNES else "1600 – année du DPE + 1",
                        f"{v:,}"] for c, v in q["aberrants"].items()],
                      columns=["Colonne", "Plage acceptée", "Valeurs écartées"])
    rep.append(md_table(ab))

    rep.append("\n## 3. Géographie\n")
    rep.append(f"- DPE sans code INSEE (adresse non géocodée BAN) : {q['sans_insee']:,} "
               f"({q['sans_insee'] / len(df):.1%}) → rattachés au département (`DEP_xx`) quand il est déductible.")
    rep.append(f"- Départements déduits du code postal brut : {q['dept_deduits_cp']:,}.")
    rep.append(f"- DPE sans département identifiable (`INCONNU`) : {q['sans_departement']:,}.")
    rep.append(f"- dim_geo : {len(communes):,} communes, {len(dep_rows) - 1} lignes département, 1 ligne inconnu.\n")

    rep.append("## 4. Taux de valeurs manquantes\n")
    rep.append("Avant nettoyage (colonnes sources) :\n")
    rep.append(md_table(nulls_avant[nulls_avant > 0].sort_values(ascending=False)
                        .rename("% vide").reset_index().rename(columns={"index": "Colonne"})))
    rep.append("\nAprès nettoyage (fait_dpe) :\n")
    rep.append(md_table(nulls_apres[nulls_apres > 0].sort_values(ascending=False)
                        .rename("% vide").reset_index().rename(columns={"index": "Colonne"})))

    rep.append("\n## 5. Intégrité du modèle en étoile\n")
    rep.append(md_table(pd.DataFrame([
        ["fait_dpe.geo_id → dim_geo", q["fk_geo_ko"]],
        ["fait_dpe.date_id → dim_date", q["fk_date_ko"]],
        ["fait_dpe.etiquette_dpe → dim_etiquette", q["fk_etiquette_ko"]],
        ["fait_dpe.periode_id → dim_periode_construction", q["fk_periode_ko"]],
    ], columns=["Relation", "Clés orphelines"])))

    rep.append("\n## 6. Aperçu des distributions\n")
    dist = (fait.groupby(["type_dpe", "etiquette_dpe"]).size().unstack(0).fillna(0)
            .astype(int))
    dist_pct = (dist / dist.sum() * 100).round(1)
    tab = dist.astype(str) + " (" + dist_pct.astype(str) + " %)"
    rep.append(md_table(tab.reset_index().rename(columns={"etiquette_dpe": "Étiquette"})))
    num = fait[["surface_habitable", "conso_ep_par_m2", "emission_ges_par_m2",
                "cout_total", "cout_total_par_m2"]].describe().T[
        ["count", "mean", "50%", "min", "max"]].round(1)
    rep.append("\n" + md_table(num.reset_index().rename(columns={"index": "Mesure", "50%": "médiane"})))

    rep.append("\n## 7. Règles de nettoyage appliquées\n")
    rep.append("- Fusion neuf + existant avec une colonne `type_dpe` ; renommage de `emission_ges_5_usages par_m2` (espace).")
    rep.append("- Codes (INSEE, postal, département, région) lus en texte et complétés à gauche par des zéros (ex. `1000` → `01000`).")
    rep.append("- Doublons : suppression des lignes identiques puis d'un même `numero_dpe` (on garde la dernière occurrence).")
    rep.append(f"- Dates : DPE nouvelle méthode uniquement (≥ {DATE_MIN:%d/%m/%Y}) et pas dans le futur.")
    rep.append("- Valeurs hors plages plausibles mises à vide (la ligne reste comptée).")
    rep.append("- `periode_construction` et `type_installation_chauffage` vides → « non renseignée / non renseigné ».")
    rep.append("- Indicateurs ajoutés : `est_passoire` (F ou G), `cout_total_par_m2`, `est_remplace`.")
    rep.append("- Fichiers en UTF-8 avec BOM, séparateur virgule, décimale point (Power BI / Excel).")

    (out / "rapport_data_quality.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print(f"Terminé en {time.time() - t0:.0f} s - {len(fait):,} lignes → {out.resolve()}")


if __name__ == "__main__":
    main()
