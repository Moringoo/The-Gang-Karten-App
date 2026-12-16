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
.card-unknown {
    background: #402525;
    color: #ff9696;
    border: 1px solid #ff5555;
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
[class*="st-key-cardedit_"] .stButton > button {
    min-height: 38px;
    padding: 2px;
    font-size: 20px;
}
@media (max-width: 640px) {
    [class*="st-key-cardedit_"] [data-testid="stHorizontalBlock"] {
        flex-wrap: nowrap !important;
        gap: 5px !important;
    }
    [class*="st-key-cardedit_"] [data-testid="stColumn"] {
        min-width: 0 !important;
        flex: 1 1 0 !important;
        width: 0 !important;
    }
}
</style>
""", unsafe_allow_html=True)

st.markdown(
    '<div class="hq-header" translate="no">'
    '<div class="hq-title">💀 THE GANG HQ</div>'
    '<div class="hq-subtitle">'
    'STRATEGY • LOYALTY • POWER | V2.4'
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
        r"[\s,.;:/\-–—!?]+",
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


def card_html(i, char):
    if char == "0":
        css = "card-zero"
        label = "Fehlt"
    elif char == "1":
        css = "card-one"
        label = "Vorhanden"
    elif char == "2":
        css = "card-two"
        label = "Tauschbar"
    else:
        css = "card-unknown"
        label = "Nicht erkannt"
        char = "?"

    return (
        f'<div class="game-card {css}">'
        f'<div class="card-label">Karte {i+1}</div>'
        f'<div class="card-number">{char}</div>'
        f'<div class="card-label">{label}</div>'
        '</div>'
    )


def show_cards(code):
    cards = []

    for i in range(9):
        char = code[i] if i < len(code) else "?"
        cards.append(card_html(i, char))

    html = (
        '<div class="card-grid">'
        + "".join(cards)
        + '</div>'
    )

    st.markdown(html, unsafe_allow_html=True)


# ==================================================
# NEU: KARTEN MIT PLUS UND MINUS
# ==================================================

def show_editable_cards(
    code,
    editor_key,
    input_key,
    change_callback
):

    with st.container(key=f"cardedit_{editor_key}"):

        for row_number in range(3):

            cols = st.columns(3, gap="small")

            for col_number in range(3):

                i = row_number * 3 + col_number
                value = int(code[i])

                with cols[col_number]:

                    st.markdown(
                        card_html(i, str(value)),
                        unsafe_allow_html=True
                    )

                    minus, plus = st.columns(
                        2, gap="small"
                    )

                    with minus:

                        st.button(
                            "−",
                            key=f"minus_{editor_key}_{i}",
                            disabled=value == 0,
                            use_container_width=True,
                            on_click=change_callback,
                            args=(i, -1),
                            help=f"Karte {i+1} reduzieren"
                        )

                    with plus:

                        st.button(
                            "+",
                            key=f"plus_{editor_key}_{i}",
                            disabled=value == 2,
                            use_container_width=True,
                            on_click=change_callback,
                            args=(i, 1),
                            help=f"Karte {i+1} erhöhen"
                        )


def show_validation(code):

    if not code:
        st.info("🎤 Bereit für neun Zahlen.")
        return

    if not re.fullmatch(r"[012]+", code):
        st.error("❌ Nur 0, 1 und 2 sind erlaubt.")
        return

    count = len(code)

    if count < 9:
        st.error(
            f"❌ {count}/9 – "
            f"ES FEHLEN {9-count} ZAHLEN!"
        )

    elif count > 9:
        st.error(
            f"❌ {count}/9 – "
            f"{count-9} ZAHLEN ZU VIEL!"
        )

    else:
        st.success(
            f"✅ 9/9 – EINGABE KORREKT\n\n"
            f"Kartencode: {code}"
        )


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

if "deck_positions" not in st.session_state:
    st.session_state.deck_positions = {}

if "manual_edits" not in st.session_state:
    st.session_state.manual_edits = {}


def save_changes(player, player_key, row):

    drafts = st.session_state.drafts[player_key]

    for d in list(drafts):
        if drafts[d] == get_deck_code(row, d):
            drafts.pop(d, None)

    changes = dict(drafts)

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
                    result.get(
                        "message",
                        "Speicherung nicht bestätigt"
                    )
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
            st.session_state[deck_key] = (
                st.session_state.deck_positions.get(
                    player_key, 1
                )
            )

        d = st.selectbox(
            "Deck auswählen",
            list(range(1, deck_count+1)),
            format_func=lambda x: f"DECK {x} / {deck_count}",
            key=deck_key
        )

        st.session_state.deck_positions[player_key] = d

        old_code = get_deck_code(row, d)
        current_code = drafts.get(d, old_code)

        version_key = f"{player_key}_{d}"

        version = st.session_state.input_versions.get(
            version_key, 0
        )

        input_key = f"input_{version_key}_{version}"
        editor_key = f"{version_key}_{version}"

        # ------------------------------------------
        # NEU: EINZELNE KARTEN BEARBEITEN
        # ------------------------------------------

        def change_card(index, delta):

            raw_value = st.session_state.get(
                input_key, ""
            )

            spoken_code = normalize_input(raw_value)

            if valid_code(spoken_code):
                base = spoken_code
            else:
                base = st.session_state.manual_edits.get(
                    editor_key,
                    current_code
                )

            values = list(map(int, base))

            values[index] = max(
                0,
                min(2, values[index] + delta)
            )

            new_code = "".join(map(str, values))

            st.session_state.manual_edits[
                editor_key
            ] = new_code

            st.session_state[input_key] = new_code


        def reset_manual():

            st.session_state.manual_edits.pop(
                editor_key, None
            )

            st.session_state[input_key] = ""


        def advance_deck(new_code=None):

            if new_code is not None:

                if new_code == old_code:
                    drafts.pop(d, None)
                else:
                    drafts[d] = new_code

            checked.add(d)

            st.session_state.manual_edits.pop(
                editor_key, None
            )

            st.session_state.input_versions[version_key] = (
                version + 1
            )

            if d < deck_count:
                st.session_state[deck_key] = d + 1

                st.session_state.deck_positions[
                    player_key
                ] = d + 1

            else:
                if len(checked) == deck_count:
                    message = (
                        f"✅ {n_sel}: "
                        "Alle Decks kontrolliert!"
                    )
                else:
                    message = (
                        f"Letztes Deck erreicht. "
                        f"{deck_count-len(checked)} "
                        "Decks noch nicht kontrolliert."
                    )

                st.session_state.notices[
                    player_key
                ] = message


        def accept_input():

            raw_value = st.session_state.get(
                input_key, ""
            )

            code = normalize_input(raw_value)

            if not raw_value:
                code = st.session_state.manual_edits.get(
                    editor_key, ""
                )

            if valid_code(code):
                advance_deck(code)


        besitz = sum(
            1 for v in current_code if v != "0"
        )

        status = f"{besitz}/9 vorhanden"

        if not is_event:
            status += (
                f" | 💰 {DECK_WERTE.get(d, 0)} Kugeln"
            )

        st.caption(status)

        if input_key not in st.session_state:
            st.session_state[input_key] = (
                st.session_state.manual_edits.get(
                    editor_key, ""
                )
            )

        raw = st.text_input(
            "🎤 Neun Zahlen diktieren oder eingeben",
            placeholder="201 201 201",
            key=input_key,
            help=(
                "Leerzeichen und Trennzeichen werden "
                "automatisch entfernt. "
                "Alternativ einzelne Karten mit "
                "Plus und Minus bearbeiten."
            )
        )

        code = normalize_input(raw)

        manual_code = st.session_state.manual_edits.get(
            editor_key, ""
        )

        if not raw and valid_code(manual_code):
            code = manual_code

        show_validation(code)

        # ------------------------------------------
        # NEU: BEARBEITBARE KARTENANSICHT
        # ------------------------------------------

        if raw and not valid_code(code):

            show_cards(code)

            st.caption(
                "Bitte die Spracheingabe korrigieren "
                "oder zurücksetzen."
            )

        else:

            display_code = (
                code if valid_code(code)
                else current_code
            )

            show_editable_cards(
                display_code,
                editor_key,
                input_key,
                change_card
            )

        st.caption(
            f"Bisheriger Bestand: {old_code}"
        )

        if valid_code(code):

            changed_cards = sum(
                1 for a, b in zip(old_code, code)
                if a != b
            )

            st.caption(
                f"Neuer Bestand: {code}"
            )

            if changed_cards:
                st.success(
                    f"✏️ {changed_cards} Karten geändert"
                )
            else:
                st.caption(
                    "Keine Bestandsänderung."
                )

        if d in drafts:
            st.caption(
                f"Vorgemerkter Bestand: {drafts[d]}"
            )

        if raw or manual_code:

            st.button(
                "↩ Eingabe zurücksetzen",
                key=f"reset_input_{editor_key}",
                use_container_width=True,
                on_click=reset_manual
            )

        st.button(
            "✓ ÜBERNEHMEN & WEITER",
            key=f"accept_{version_key}",
            use_container_width=True,
            disabled=not valid_code(code),
            on_click=accept_input
        )

        st.button(
            "⏩ UNVERÄNDERT – WEITER",
            key=f"skip_{version_key}",
            use_container_width=True,
            on_click=advance_deck
        )

        st.progress(len(checked) / deck_count)

        st.caption(
            f"📋 {len(checked)}/{deck_count} "
            f"Decks kontrolliert | "
            f"✏️ {len(drafts)} geändert"
        )

        if len(checked) == deck_count:
            st.success(
                f"✅ {n_sel} vollständig kontrolliert."
            )

    # ----------------------------------------------
    # DECK-ÜBERSICHT
    # ----------------------------------------------

    else:

        st.subheader(f"📋 Decks von {n_sel}")

        for d in range(1, deck_count+1):

            old_code = get_deck_code(row, d)
            current_code = drafts.get(d, old_code)

            besitz = sum(
                1 for v in current_code if v != "0"
            )

            titel = f"DECK {d} – {besitz}/9"

            if d in checked:
                titel += " ✓"

            if not is_event:
                titel += (
                    f" | {DECK_WERTE.get(d, 0)} Kugeln"
                )

            with st.expander(titel):

                show_cards(current_code)

                raw = st.text_input(
                    "Kartencode bearbeiten",
                    value=current_code,
                    key=f"overview_{player_key}_{d}"
                )

                code = normalize_input(raw)

                show_validation(code)

                if st.button(
                    "✓ Änderung vormerken",
                    key=f"overview_save_{player_key}_{d}",
                    disabled=not valid_code(code),
                    use_container_width=True
                ):

                    if code == old_code:
                        drafts.pop(d, None)
                    else:
                        drafts[d] = code

                    checked.add(d)
                    st.rerun()

    # ----------------------------------------------
    # SPEICHERBEREICH
    # ----------------------------------------------

    st.divider()
    st.subheader("💾 Speichern")

    st.caption(f"{sammlung} · {n_sel}")

    st.write(
        f"Kontrolliert: {len(checked)}/{deck_count}"
    )

    st.write(
        f"Geänderte Decks: {len(drafts)}"
    )

    if drafts:
        with st.expander("Vorgemerkte Änderungen"):
            for deck, code in sorted(drafts.items()):
                st.write(
                    f"Deck {deck}: "
                    f"{get_deck_code(row, deck)} → {code}"
                )

    if st.button(
        "🚀 ALLE ÄNDERUNGEN SPEICHERN",
        key=f"save_{player_key}",
        use_container_width=True,
        disabled=not bool(drafts)
    ):
        save_changes(n_sel, player_key, row)

    if not drafts:
        st.caption(
            "Keine geänderten Decks zu speichern."
        )

    with st.expander("Neue Kontrollrunde"):

        st.caption(
            "Setzt nur den Kontrollfortschritt zurück. "
            "Gespeicherte Karten bleiben unverändert."
        )

        def reset_check():
            checked.clear()

            st.session_state.deck_positions[
                player_key
            ] = 1

            st.session_state[
                f"deck_{player_key}"
            ] = 1

            for deck in range(1, deck_count + 1):

                vk = f"{player_key}_{deck}"

                ver = st.session_state.input_versions.get(
                    vk, 0
                )

                st.session_state.manual_edits.pop(
                    f"{vk}_{ver}", None
                )

                st.session_state.input_versions[vk] = (
                    ver + 1
                )

        st.button(
            "Kontrollrunde zurücksetzen",
            key=f"reset_{player_key}",
            disabled=bool(drafts),
            on_click=reset_check
        )


# ==================================================
# 7. ADMIN UND TAUSCHANALYSE
# ==================================================

elif bereich == "🤝 Tauschanalyse":

    st.subheader("🔐 Admin-Bereich")

    try:
        ADMIN_PASSWORT = str(
            st.secrets["ADMIN_PASSWORT"]
        )
    except Exception:
        st.error(
            "ADMIN_PASSWORT fehlt in Streamlit Secrets."
        )
        st.stop()

    if not ADMIN_PASSWORT:
        st.error("Das Admin-Passwort ist leer.")
        st.stop()

    pwd = st.text_input(
        "Admin-Passwort für Tauschanalyse",
        type="password",
        key="admin_password"
    )

    if not hmac.compare_digest(
        pwd.encode("utf-8"),
        ADMIN_PASSWORT.encode("utf-8")
    ):
        if pwd:
            st.error("Falsches Passwort.")
        st.stop()

    pending = sum(
        len(items)
        for key, items in st.session_state.drafts.items()
        if key.startswith(collection + "_")
    )

    if pending:
        st.warning(
            f"{pending} Deckänderungen noch nicht "
            "gespeichert. Die Tauschanalyse verwendet "
            "den gespeicherten Tabellenbestand."
        )

    if is_event:
        st.markdown(
            "### 🎯 PRIORISIERTE TAUSCHLISTE "
            "(Seasonal Event)"
        )
    else:
        st.markdown(
            "### 🎯 PRIORISIERTE TAUSCHLISTE "
            "(Fortschritt vor Kugeln)"
        )

    # ==============================================
    # URSPRÜNGLICHE TAUSCHLOGIK
    # Hauptsammlung unverändert
    # Event: nur Diamant, keine Kugelwerte
    # ==============================================

    gbt, bdr = [], []

    for _, row in df.iterrows():
        sp = str(row.iloc[0]).strip()

        if sp.lower() in ["vorlage", ""]:
            continue

        for d in range(1, deck_count + 1):

            sc = 1 + ((d - 1) * 9)

            if sc + 8 < len(df.columns):

                cols_deck = df.columns[sc:sc+9]

                dia_dichte = sum(
                    1 for c in cols_deck
                    if "(d)" in str(c).lower()
                )

                if is_event:
                    dia_dichte = 9

                besitz = sum(
                    1 for i in range(9)
                    if safe_int(row.iloc[sc+i]) > 0
                )

                deck_wert = (
                    0 if is_event
                    else DECK_WERTE.get(d, 0)
                )

                if besitz == 8:
                    f_bonus = 10000000
                elif besitz == 7:
                    f_bonus = 1000000
                elif besitz == 6:
                    f_bonus = 100000
                else:
                    f_bonus = besitz * 1000

                score = (
                    f_bonus
                    + deck_wert
                    + (dia_dichte * 10)
                )

                for i in range(9):

                    cn = df.columns[sc+i]
                    val = safe_int(row.iloc[sc+i])
                    card_pos = i + 1

                    is_diamond = (
                        "(d)" in str(cn).lower()
                        or (d == 15 and card_pos >= 4)
                    )

                    if is_event:
                        is_diamond = True

                    if val >= 2:
                        gbt.append({
                            "s": sp,
                            "k": cn,
                            "col_idx": sc+i,
                            "is_dia": is_diamond
                        })

                    elif val == 0:
                        bdr.append({
                            "s": sp,
                            "k": cn,
                            "f": besitz,
                            "dichte": dia_dichte,
                            "wert": deck_wert,
                            "deck_nr": d,
                            "score": score,
                            "col_idx": sc+i,
                            "is_dia": is_diamond
                        })

    # ==============================================
    # ORIGINAL GEBERAUSWAHL
    # NICHT VERÄNDERT
    # ==============================================

    def process_trades(filter_dia):

        weg_geber = set()

        akt_bdr = [
            b for b in bdr
            if b["is_dia"] == filter_dia
        ]

        akt_bdr = sorted(
            akt_bdr,
            key=lambda x: x['score'],
            reverse=True
        )

        results = []

        for b in akt_bdr:

            mögliche_geber = [
                g for g in gbt
                if g['col_idx'] == b['col_idx']
                and g['s'] not in weg_geber
                and g['s'] != b["s"]
            ]

            if meger := mögliche_geber:

                meger.sort(
                    key=lambda x: sum(
                        1 for g2 in gbt
                        if g2['s'] == x['s']
                    )
                )

                best_g = meger[0]

                results.append((best_g, b))

                weg_geber.add(best_g['s'])

        return results

    # ==============================================
    # TAUSCHLISTE UND KOPIERFUNKTION
    # ==============================================

    def show_trade_list(is_dia):

        trades = process_trades(is_dia)

        if not trades:
            st.write("Keine Täusche verfügbar.")
            return

        copy_lines = []

        for g, b in trades:

            k_bel = DECK_WERTE.get(
                b['deck_nr'], 0
            )

            if is_event:
                suffix = f"(D{b['deck_nr']})"
            else:
                suffix = (
                    f"(D{b['deck_nr']} - {k_bel} K.)"
                )

            details = (
                f"{g['k']} von {g['s']} "
                f"➔ {b['s']} {suffix}"
            )

            if b['f'] >= 8:

                st.success(
                    f"🔥 **PRIO 1 (8/9):** {details}"
                )

                copy_lines.append(
                    f"🔥 PRIO 1 (8/9): {details}"
                )

            elif b['f'] == 7:

                st.info(
                    f"⭐ **PRIO 2 (7/9):** {details}"
                )

                copy_lines.append(
                    f"⭐ PRIO 2 (7/9): {details}"
                )

            elif b['f'] == 6:

                st.warning(
                    f"📈 **PRIO 3 (6/9):** {details}"
                )

                copy_lines.append(
                    f"📈 PRIO 3 (6/9): {details}"
                )

            else:

                st.write(
                    f"🤝 **Tausch:** {details}"
                )

                copy_lines.append(
                    f"🤝 Tausch: {details}"
                )

        st.caption(
            f"{len(trades)} Tauschvorschläge"
        )

        st.divider()

        category = "DIAMANT" if is_dia else "GOLD"

        st.markdown(
            f"#### 📋 {category}-LISTE KOPIEREN"
        )

        st.caption(
            "Nutze das Kopiersymbol oben rechts "
            "im folgenden Textfeld."
        )

        st.code(
            "\n".join(copy_lines),
            language=None,
            wrap_lines=True
        )

    if is_event:

        st.markdown("#### 💎 DIAMANT")
        show_trade_list(True)

    else:

        t1, t2 = st.tabs(
            ["🌕 GOLD", "💎 DIAMANT"]
        )

        with t1:
            show_trade_list(False)

        with t2:
            show_trade_list(True)


# ==================================================
# 8. FOOTER
# ==================================================

st.divider()

st.markdown(
    '<div translate="no" '
    'style="text-align:center;color:#888;font-size:12px;">'
    '💀 THE GANG HQ 2.4<br>'
    'Unofficial Gang Management Tool'
    '</div>',
    unsafe_allow_html=True
)
