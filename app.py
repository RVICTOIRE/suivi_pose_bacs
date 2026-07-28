import os
import streamlit as st
import pandas as pd
import requests
import pydeck as pdk
from dotenv import load_dotenv

load_dotenv(override=True)

# ----------------------------------------------------------------------------
# CONFIG GÉNÉRALE
# ----------------------------------------------------------------------------
st.set_page_config(
    page_title="Suivi pose des bacs - Dakar",
    page_icon="🗑️",
    layout="wide",
)

# ----------------------------------------------------------------------------
# RÉFÉRENTIELS ISSUS DU FORMULAIRE XLSFORM (feuille "choices")
# ----------------------------------------------------------------------------
COMMUNES = {
    "com_01": "Plateau",
    "com_02": "Grand Dakar",
    "com_03": "Biscuiterie",
    "com_04": "HLM",
    "com_05": "Sicap Liberté",
    "com_06": "Dieuppeul Derklé",
    "com_07": "Grand Yoff",
    "com_08": "Hann Bel-Air",
    "com_09": "Médina",
    "com_10": "Fann-Point E-Amitié",
    "com_11": "Gueule Tapée-Fass-Colobane",
    "com_12": "Yoff",
    "com_13": "Ngor",
    "com_14": "Ouakam",
    "com_15": "Mermoz-Sacré-Cœur",
    "com_16": "Patte d'Oie",
    "com_17": "Parcelles Assainies",
    "com_18": "Camberène",
    "com_19": "Gorée",
}

TYPE_LIEU = {
    "prn": "PRN",
    "pp": "PP",
    "voie_publique": "Voie publique / rue",
    "marche": "Marché",
    "ecole": "École / établissement scolaire",
    "espace_public": "Espace public / place",
    "arret_transport": "Arrêt de transport / gare routière",
    "plage": "Plage / front de mer",
    "lieu_culte": "Lieu de culte",
    "autre": "Autre (préciser)",
}

ETAT_BAC = {
    "neuf": "Neuf",
    "recupere_bon_etat": "Récupéré / occasion, bon état",
    "recupere_use": "Récupéré / occasion, usé",
}

ETAT_COLOR = {
    "neuf": [34, 139, 34],              # vert
    "recupere_bon_etat": [255, 165, 0], # orange
    "recupere_use": [200, 30, 30],      # rouge
}

# Champs tels qu'exportés par Kobo (avec le chemin de groupe complet)
COL_COMMUNE = "grp_localisation/commune"
COL_QUARTIER = "grp_localisation/quartier"
COL_ADRESSE = "grp_localisation/adresse_repere"
COL_GEOPOINT = "grp_localisation/gps_localisation"
COL_DATE = "grp_pose/date_pose"
COL_TYPE_LIEU = "grp_pose/type_lieu"
COL_TYPE_LIEU_AUTRE = "grp_pose/type_lieu_autre"
COL_ETAT_BAC = "grp_pose/etat_bac"
COL_NB_BACS = "grp_pose/nb_bacs"
COL_PHOTO = "grp_pose/photo_bac"
COL_OBS = "grp_pose/observations"
COL_SUPERVISEUR = "group_my78k40/nom_superviseur"
COL_FONCTION = "group_my78k40/Fonction"

# Certains exports Kobo n'utilisent pas le chemin de groupe (selon la version)
# -> on gère les deux cas via un mapping de repli, ci-dessous dans normalize_columns()
FALLBACK_MAP = {
    "commune": COL_COMMUNE,
    "quartier": COL_QUARTIER,
    "adresse_repere": COL_ADRESSE,
    "gps_localisation": COL_GEOPOINT,
    "date_pose": COL_DATE,
    "type_lieu": COL_TYPE_LIEU,
    "type_lieu_autre": COL_TYPE_LIEU_AUTRE,
    "etat_bac": COL_ETAT_BAC,
    "nb_bacs": COL_NB_BACS,
    "photo_bac": COL_PHOTO,
    "observations": COL_OBS,
    "nom_superviseur": COL_SUPERVISEUR,
    "Fonction": COL_FONCTION,
}


# ----------------------------------------------------------------------------
# CHARGEMENT DES DONNÉES DEPUIS L'API KOBOTOOLBOX
# ----------------------------------------------------------------------------
@st.cache_data(ttl=300, show_spinner=False)
def fetch_kobo_data(server_url: str, asset_uid: str, api_token: str) -> pd.DataFrame:
    """Récupère les soumissions d'un formulaire KoboToolbox via l'API v2."""
    server_url = server_url.rstrip("/")
    url = f"{server_url}/api/v2/assets/{asset_uid}/data.json"
    headers = {"Authorization": f"Token {api_token}"}

    all_results = []
    params = {"limit": 3000}
    while url:
        resp = requests.get(url, headers=headers, params=params, timeout=30)
        resp.raise_for_status()
        payload = resp.json()
        all_results.extend(payload.get("results", []))
        url = payload.get("next")
        params = {}  # "next" contient déjà les query params

    if not all_results:
        return pd.DataFrame()

    return pd.json_normalize(all_results)


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Uniformise les noms de colonnes, que l'export Kobo utilise ou non les
    chemins de groupe (grp_localisation/commune vs commune)."""
    rename = {}
    for short_name, full_path in FALLBACK_MAP.items():
        if full_path in df.columns:
            rename[full_path] = short_name
        elif short_name in df.columns:
            pass  # déjà au bon format
    df = df.rename(columns=rename)
    return df


def parse_geopoint(value):
    """Un geopoint ODK/Kobo est une chaîne 'lat lon altitude precision'."""
    if not isinstance(value, str) or not value.strip():
        return pd.Series({"lat": None, "lon": None})
    parts = value.strip().split()
    try:
        lat = float(parts[0])
        lon = float(parts[1])
        return pd.Series({"lat": lat, "lon": lon})
    except (ValueError, IndexError):
        return pd.Series({"lat": None, "lon": None})


def build_dataframe(raw_df: pd.DataFrame) -> pd.DataFrame:
    df = normalize_columns(raw_df.copy())

    required = ["gps_localisation"]
    for col in required + list(FALLBACK_MAP.keys()):
        if col not in df.columns:
            df[col] = None

    coords = df["gps_localisation"].apply(parse_geopoint)
    df = pd.concat([df, coords], axis=1)
    df = df.dropna(subset=["lat", "lon"])

    df["commune_label"] = df["commune"].map(COMMUNES).fillna(df["commune"])
    df["type_lieu_label"] = df["type_lieu"].map(TYPE_LIEU).fillna(df["type_lieu"])
    df["etat_bac_label"] = df["etat_bac"].map(ETAT_BAC).fillna(df["etat_bac"])
    df["color"] = df["etat_bac"].map(ETAT_COLOR).apply(
        lambda c: c if isinstance(c, list) else [80, 80, 80]
    )
    df["nb_bacs"] = pd.to_numeric(df["nb_bacs"], errors="coerce").fillna(0).astype(int)

    return df


# ----------------------------------------------------------------------------
# CONNEXION KOBO — lue depuis le fichier .env
# ----------------------------------------------------------------------------
server_url = os.getenv("KOBO_SERVER_URL", "https://kf.kobotoolbox.org")
asset_uid = os.getenv("KOBO_ASSET_UID", "")
api_token = os.getenv("KOBO_API_TOKEN", "")

st.sidebar.title("🔌 Connexion KoboToolbox")

if not asset_uid or not api_token:
    st.sidebar.error(
        "Configuration manquante : renseignez KOBO_SERVER_URL, KOBO_ASSET_UID "
        "et KOBO_API_TOKEN dans le fichier .env (voir .env.example)."
    )
else:
    
    st.sidebar.caption(f"Formulaire : {asset_uid}")

load_clicked = st.sidebar.button("🔄 Charger / actualiser les données", use_container_width=True)

st.sidebar.divider()

# ----------------------------------------------------------------------------
# ÉTAT DE SESSION
# ----------------------------------------------------------------------------
if "data" not in st.session_state:
    st.session_state["data"] = pd.DataFrame()

# Chargement automatique au premier lancement si le .env est bien configuré
auto_load = (
    not load_clicked
    and st.session_state["data"].empty
    and "auto_loaded" not in st.session_state
    and asset_uid
    and api_token
)
if auto_load:
    st.session_state["auto_loaded"] = True

if load_clicked or auto_load:
    if not asset_uid or not api_token:
        st.sidebar.error("Merci de renseigner l'ID du formulaire et le token API.")
    else:
        with st.spinner("Récupération des données depuis Kobo..."):
            try:
                raw = fetch_kobo_data(server_url, asset_uid.strip(), api_token.strip())
                if raw.empty:
                    st.sidebar.warning("Aucune soumission trouvée pour ce formulaire.")
                    st.session_state["data"] = pd.DataFrame()
                else:
                    st.session_state["data"] = build_dataframe(raw)
                    st.sidebar.success(f"{len(st.session_state['data'])} points chargés.")
            except requests.HTTPError as e:
                st.sidebar.error(f"Erreur API Kobo : {e}")
            except Exception as e:
                st.sidebar.error(f"Erreur lors du chargement : {e}")

df = st.session_state["data"]

# ----------------------------------------------------------------------------
# TITRE
# ----------------------------------------------------------------------------
st.title("🗑️ Suivi de la pose des bacs - Dakar")
st.caption("Données importées en direct depuis KoboToolbox.")

if df.empty:
    st.info(
        "Cliquez sur **Charger / actualiser les données** pour afficher la carte."
    )
    st.stop()

# ----------------------------------------------------------------------------
# SIDEBAR — FILTRE LOCALISATION (COMMUNE)
# ----------------------------------------------------------------------------
st.sidebar.title("📍 Localisation")
communes_dispo = sorted(df["commune_label"].dropna().unique().tolist())
selected_communes = st.sidebar.multiselect(
    "Choisir une ou plusieurs communes",
    options=communes_dispo,
    default=communes_dispo,
)

st.sidebar.title("🔧 Filtres additionnels")
etats_dispo = sorted(df["etat_bac_label"].dropna().unique().tolist())
selected_etats = st.sidebar.multiselect(
    "État du bac", options=etats_dispo, default=etats_dispo
)

types_dispo = sorted(df["type_lieu_label"].dropna().unique().tolist())
selected_types = st.sidebar.multiselect(
    "Type de lieu", options=types_dispo, default=types_dispo
)

filtered = df[
    df["commune_label"].isin(selected_communes)
    & df["etat_bac_label"].isin(selected_etats)
    & df["type_lieu_label"].isin(selected_types)
]

# ----------------------------------------------------------------------------
# KPI
# ----------------------------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Points relevés", len(filtered))
c2.metric("Bacs posés (total)", int(filtered["nb_bacs"].sum()))
c3.metric("Communes couvertes", filtered["commune_label"].nunique())
c4.metric("Superviseurs actifs", filtered["nom_superviseur"].nunique())

st.divider()

# ----------------------------------------------------------------------------
# CARTE INTERACTIVE (pydeck) — infobulle au survol
# ----------------------------------------------------------------------------
if filtered.empty:
    st.warning("Aucun point ne correspond aux filtres sélectionnés.")
else:
    view_state = pdk.ViewState(
        latitude=filtered["lat"].mean(),
        longitude=filtered["lon"].mean(),
        zoom=11,
        pitch=0,
    )

    layer = pdk.Layer(
        "ScatterplotLayer",
        data=filtered,
        get_position=["lon", "lat"],
        get_fill_color="color",
        get_radius=60,
        radius_min_pixels=5,
        radius_max_pixels=20,
        pickable=True,
        auto_highlight=True,
        stroked=True,
        get_line_color=[255, 255, 255],
        line_width_min_pixels=1,
    )

    tooltip = {
        "html": (
            "<b>Commune :</b> {commune_label}<br/>"
            "<b>Quartier :</b> {quartier}<br/>"
            "<b>Adresse / repère :</b> {adresse_repere}<br/>"
            "<b>Date de pose :</b> {date_pose}<br/>"
            "<b>Type de lieu :</b> {type_lieu_label}<br/>"
            "<b>État du bac :</b> {etat_bac_label}<br/>"
            "<b>Nombre de bacs :</b> {nb_bacs}<br/>"
            "<b>Superviseur :</b> {nom_superviseur}<br/>"
            "<b>Observations :</b> {observations}"
        ),
        "style": {"backgroundColor": "#1f2937", "color": "white", "fontSize": "13px"},
    }

    st.pydeck_chart(
        pdk.Deck(
            map_provider="carto",
            map_style="light",
            initial_view_state=view_state,
            layers=[layer],
            tooltip=tooltip,
        ),
        use_container_width=True,
    )

    st.caption("🟢 Neuf · 🟠 Récupéré, bon état · 🔴 Récupéré, usé")

    st.divider()

    # ------------------------------------------------------------------
    # TABLEAU DÉTAILLÉ
    # ------------------------------------------------------------------
    st.subheader("Détail des points")
    cols_to_show = [
        "commune_label", "quartier", "adresse_repere", "date_pose",
        "type_lieu_label", "etat_bac_label", "nb_bacs",
        "nom_superviseur", "Fonction", "observations", "lat", "lon",
    ]
    cols_to_show = [c for c in cols_to_show if c in filtered.columns]
    st.dataframe(
        filtered[cols_to_show].rename(columns={
            "commune_label": "Commune",
            "quartier": "Quartier",
            "adresse_repere": "Adresse / repère",
            "date_pose": "Date de pose",
            "type_lieu_label": "Type de lieu",
            "etat_bac_label": "État du bac",
            "nb_bacs": "Nb bacs",
            "nom_superviseur": "Superviseur",
            "Fonction": "Fonction",
            "observations": "Observations",
        }),
        use_container_width=True,
        hide_index=True,
    )
