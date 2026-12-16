import streamlit as st
import pandas as pd
import requests
import time
import re
import hmac

# ==================================================
# 1. SETUP
# ==================================================

st.set_page_config(
    page_title="The Gang HQ",
    page_icon="💀",
    layout="wide"
)

SCRIPT_URL = "https://script.google.com/macros/s/AKfycbyeTXyjgbLxTPfXBQ6GmZ26i4OkugduQdX9akhO4W2BDxWninq8okJVcUnpj_KckLg/exec"

SHEET_ID = "1MMncv9mKwkRPs9j9QH7jM-onj3N1qJCL_BE2oMXZSQo"

COLLECTIONS = {
    "Hauptsammlung": {
        "gid": "2025591169",
        "collection": "main",
        "decks": 15
    },
    "Seasonal Event": {
        "gid": "444543490",
        "collection": "event",
        "decks": 7
    }
}

DECK_WERTE = {
    1: 500, 2: 550, 3: 750,
    4: 1000, 5: 1500,
    6: 2500, 7: 3000,
    8: 4000, 9: 4500,
    10: 6000, 11: 6500,
    12: 10000, 13: 1500,
    14: 4000, 15: 6000
}

# ==================================================
# 2. DESIGN
# ==================================================

st.markdown("""
<style>
.stApp {
    background-color: #121214;
    color: #eeeeee;
}
.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
    max-width: 850px;
}
.hq-header {
    background: #1d1d20;
    border: 1px solid #d4af37;
    border-radius: 15px;
    padding: 18px 8px;
    text-align: center;
    margin-bottom: 18px;
}
.hq-title {
    color: #d4af37;
    font-size: clamp(20px, 5vw, 32px);
    font-weight: 900;
}
.hq-subtitle {
    color: #aaaaaa;
    font-size: 11px;
    letter-spacing: 1.5px;
    margin-top: 6px;
}
.stButton > button {
    background-color: #d4af37;
    color: #111111;
    border: none;
    border-radius: 10px;
    min-height: 45px;
    font-weight: 600;
}
.stButton > button:disabled {
    background-color: #333333;
    color: #999999;
}
.card-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 7px;
    margin: 10px 0;
}
.game-card {
    border: 1px solid #555555;
    border-radius: 10px;
    text-align: center;
    padding: 9px 2px;
}
.card-zero {
    background: #402525;
    color: #ff9696;
}
.card-one {
    background: #40371e;
    color: #e6ca70;
}
.card-two {
    background: #193d2b;
    color: #78dca5;
}
.card-label {
    font-size: 11px;
}
.card-number {
    font-size: 25px;
    font-weight: bold;
}
h1, h2, h3 {
    color: #d4af37 !important;
}
</style>
""", unsafe_allow_html=True)

st.markdown(
    '<div class="hq-header" translate="no">'
    '<div class="hq-title">💀 THE GANG HQ</div>'
    '<div class="hq-subtitle">'
    'STRATEGY • LOYALTY • POWER | V2.2'
    '</div></div>',
    unsafe_allow_html=True
)

# ==================================================
# 3. HILFSFUNKTIONEN
# ==================================================

def safe_int(val):
    try:
        if (
            pd.isna(val)
            or str(val).strip() == ""
            or str(val).lower() == "nan"
        ):
            return 0
        return int(float(str(val).replace(",", ".")))
    except:
        return 0


def normalize_input(text):
    text = str(text).lower().strip()

    number_words = {
        "null": "0",
        "eins": "1",
        "ein": "1",
        "zwei": "2",
        "zwo": "2",
        "zero": "0",
        "one": "1",
        "two": "2"
    }

    for word, number in number_words.items():
        text = re.sub(
            r"\b" + re.escape(word) + r"\b",
            number,
            text
        )

    text = re.sub(
        r"[\s,.;:/\-–—]+",
        "",
        text
    )

    return text


def valid_code(code):
    return bool(re.fullmatch(r"[012]{9}", code))


def get_deck_code(row, deck):
    sc = 1 + ((deck - 1) * 9)

    return "".join(
        str(min(2, max(0, safe_int(row.iloc[sc+i]))))
        for i in range(9)
    )


def show_cards(code):
    cards = []

    for i, char in enumerate(code):
        value = int(char)

        if value == 0:
            css = "card-zero"
            label = "Fehlt"
        elif value == 1:
            css = "card-one"
            label = "Vorhanden"
        else:
            css = "card-two"
            label = "Tauschbar"

        cards.append(
            f'<div class="game-card {css}">'
            f'<div class="card-label">Karte {i+1}</div>'
            f'<div class="card-number">{value}</div>'
            f'<div class="card-label">{label}</div>'
            '</div>'
        )

    html = (
        '<div class="card-grid">'
        + "".join(cards)
        + '</div>'
    )

    st.markdown(html, unsafe_allow_html=True)


@st.cache_data(ttl=30, show_spinner=False)
def load_data(gid):
    cb = int(time.time())

    url = (
        f"https://docs.google.com/spreadsheets/d/"
        f"{SHEET_ID}/export?format=csv"
        f"&gid={gid}&cachebust={cb}"
    )

    df = pd.read_csv(url, dtype=str)
    df = df[df.iloc[:, 0].notna()]

    return df


# ==================================================
# 4. SAMMLUNG AUSWÄHLEN
# ==================================================

sammlung = st.radio(
    "Kartensammlung",
    list(COLLECTIONS.keys()),
    horizontal=True,
    label_visibility="collapsed"
)

config = COLLECTIONS[sammlung]

GID = config["gid"]
collection = config["collection"]
deck_count = config["decks"]
is_event = collection == "event"

if st.button(
    "🔄 Daten aktualisieren",
    use_container_width=True
):
    st.cache_data.clear()
    st.rerun()

try:
    df = load_data(GID)
except Exception as e:
    st.error(f"Fehler beim Laden: {e}")
    st.stop()

if len(df.columns) < 1 + deck_count * 9:
    st.error("Die Kartentabelle enthält zu wenige Spalten.")
    st.stop()

namen = [
    str(n).strip()
    for n in df.iloc[:, 0].unique()
    if str(n).strip().lower() not in ["", "vorlage"]
]

if not namen:
    st.error("Keine Gangmitglieder gefunden.")
    st.stop()

st.caption(
    f"👥 {len(namen)} Mitglieder | "
    f"{deck_count} Decks | "
    f"{deck_count * 9} Karten"
)

bereich = st.radio(
    "Bereich",
    [
        "🎤 Schnellerfassung",
        "📋 Deck-Übersicht",
        "🤝 Tauschanalyse"
    ],
    label_visibility="collapsed"
)

# ==================================================
# 5. ZWISCHENSPEICHER
# ==================================================

if "drafts" not in st.session_state:
    st.session_state.drafts = {}

if "checked_decks" not in st.session_state:
    st.session_state.checked_decks = {}

if "input_versions" not in st.session_state:
    st.session_state.input_versions = {}

if "notices" not in st.session_state:
    st.session_state.notices = {}


def save_changes(player, player_key, row):
    drafts = st.session_state.drafts[player_key]

    changes = {
        d: code
        for d, code in drafts.items()
        if code != get_deck_code(row, d)
    }

    if not changes:
        st.info("Keine Änderungen zu speichern.")
        return

    success = 0
    errors = []

    progress = st.progress(0)

    for i, (deck, code) in enumerate(changes.items()):
        try:
            if not valid_code(code):
                raise ValueError("Ungültiger Kartencode")

            response = requests.post(
                SCRIPT_URL,
                data={
                    "collection": collection,
                    "name": player,
                    "deck": deck,
                    "werte": ",".join(code)
                },
                timeout=25,
                allow_redirects=True
            )

            response.raise_for_status()
            result = response.json()

            if (
                result.get("status") != "success"
                or result.get("collection") != collection
                or str(result.get("player")) != player
                or result.get("deck") != deck
                or result.get("values") != list(map(int, code))
            ):
                raise ValueError(
                    result.get("message", "Speicherung nicht bestätigt")
                )

            success += 1
            drafts.pop(deck, None)

        except Exception as e:
            errors.append(f"Deck {deck}: {e}")

        progress.progress((i+1) / len(changes))

    st.cache_data.clear()

    if errors:
        st.error(
            f"{success} Decks gespeichert. "
            f"Fehler: {'; '.join(errors)}"
        )
    else:
        st.session_state.notices[player_key] = (
            f"✅ {success} Decks erfolgreich gespeichert!"
        )
        st.rerun()


# ==================================================
# 6. SCHNELLERFASSUNG UND DECK-ÜBERSICHT
# ==================================================

if bereich in [
    "🎤 Schnellerfassung",
    "📋 Deck-Übersicht"
]:

    n_sel = st.selectbox(
        "👤 Gangmitglied",
        namen,
        key=f"player_{collection}"
    )

    sz = df[
        df.iloc[:, 0].str.strip() == n_sel
    ].copy()

    if sz.empty:
        st.error("Spieler nicht gefunden.")
        st.stop()

    row = sz.iloc[0]

    player_key = f"{collection}_{n_sel}"

    drafts = st.session_state.drafts.setdefault(
        player_key, {}
    )

    checked = st.session_state.checked_decks.setdefault(
        player_key, set()
    )

    notice = st.session_state.notices.pop(
        player_key, None
    )

    if notice:
        st.success(notice)

    # ----------------------------------------------
    # SCHNELLERFASSUNG
    # ----------------------------------------------

    if bereich == "🎤 Schnellerfassung":

        deck_key = f"deck_{player_key}"

        if deck_key not in st.session_state:
            st.session_state[deck_key] = 1

        d = st.selectbox(
            "Deck auswählen",
            list(range(1, deck_count+1)),
            format_func=lambda x: f"DECK {x} / {deck_count}",
            key=deck_key
        )

        old_code = get_deck_code(row, d)
        current_code = drafts.get(d, old_code)

        version_key = f"{player_key}_{d}"

        version = st.session_state.input_versions.get(
            version_key, 0
        )

        input_key = f"input_{version_key}_{version}"

        def advance_deck(new_code=None):
            if new_code is not None:
                if new_code == old_code:
                    drafts.pop(d, None)
                else:
                    drafts[d] = new_code

            checked.add(d)

            st.session_state.input_versions[version_key] = (
                version + 1
            )

            if d < deck_count:
                st.session_state[deck_key] = d + 1
            else:
                st.session_state.notices[player_key] = (
                    "Letztes Deck erreicht. "
                    "Bitte kontrolliere den Fortschritt "
                    "und speichere deine Änderungen."
                )

        def accept_input():
            raw = st.session_state.get(input_key, "")
            code = normalize_input
