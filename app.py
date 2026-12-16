
import streamlit as st
import pandas as pd
import requests
import time
import re
import hmac

# ==========================================
# 1. SETUP
# ==========================================

st.set_page_config(
    page_title="The Gang HQ",
    page_icon="💀",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# ==========================================
# 2. KONFIGURATION
# ==========================================

MAIN_GID = "2025591169"
EVENT_GID = "444543490"

SHEET_ID = "1MMncv9mKwkRPs9j9QH7jM-onj3N1qJCL_BE2oMXZSQo"

SCRIPT_URL = "https://script.google.com/macros/s/AKfycbyeTXyjgbLxTPfXBQ6GmZ26i4OkugduQdX9akhO4W2BDxWninq8okJVcUnpj_KckLg/exec"

try:
    ADMIN_PASSWORT = str(
        st.secrets.get("ADMIN_PASSWORT", "")
    )
except Exception:
    ADMIN_PASSWORT = ""

DECK_WERTE = {
    1: 500, 2: 550, 3: 750,
    4: 1000, 5: 1500,
    6: 2500, 7: 3000,
    8: 4000, 9: 4500,
    10: 6000, 11: 6500,
    12: 10000, 13: 1500,
    14: 4000, 15: 6000
}

# ==========================================
# 3. MOBILES DESIGN
# ==========================================

st.html("""
<style>

.stApp {
    background: #111113;
    color: #eeeeee;
}

.block-container {
    max-width: 720px;
    padding-top: 3.5rem;
    padding-bottom: 2rem;
}

h1, h2, h3 {
    color: #D4AF37 !important;
}

.hq-header {
    text-align: center;
    background: #1D1D20;
    border: 1px solid #D4AF37;
    border-radius: 12px;
    padding: 10px;
    margin-bottom: 10px;
}

.hq-title {
    color: #D4AF37;
    font-size: clamp(20px, 5vw, 28px);
    font-weight: 900;
    white-space: nowrap;
}

.hq-subtitle {
    color: #aaaaaa;
    font-size: 10px;
    letter-spacing: 1px;
}

.stButton > button {
    width: 100%;
    min-height: 44px;
    border-radius: 9px;
    background: #D4AF37;
    color: #111111;
    font-weight: 700;
    border: none;
}

.stButton > button:hover {
    background: #E8C65A;
    color: #111111;
}

.stButton > button:disabled {
    background: #333333;
    color: #888888;
}

.card-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
    width: 100%;
    margin: 6px 0;
}

.game-card {
    border-radius: 8px;
    text-align: center;
    padding: 5px 2px;
    border: 1px solid #555555;
    min-width: 0;
}

.card-zero {
    background: #303035;
    color: #cccccc;
}

.card-one {
    background: #45391D;
    color: #D4AF37;
}

.card-two {
    background: #193D2B;
    color: #75DBA0;
}

.card-empty {
    background: #222225;
    color: #999999;
}

.card-number {
    font-size: 24px;
    line-height: 28px;
    font-weight: bold;
}

.card-label {
    font-size: 10px;
    line-height: 14px;
}

div[data-testid="stTextInput"] input {
    font-size: 20px;
}

div[data-testid="stVerticalBlock"] {
    gap: 0.65rem;
}

</style>
""")

# ==========================================
# 4. ORIGINAL HILFSFUNKTION
# ==========================================

def safe_int(val):
    try:
        if pd.isna(val) or str(val).strip() == "" or str(val).lower() == "nan":
            return 0
        return int(float(str(val).replace(',', '.')))
    except:
        return 0

# ==========================================
# 5. GOOGLE SHEETS
# ==========================================

@st.cache_data(ttl=30, show_spinner=False)
def load_data(gid):

    cb = time.time_ns()

    url = (
        f"https://docs.google.com/spreadsheets/d/"
        f"{SHEET_ID}/export?format=csv"
        f"&gid={gid}&cachebust={cb}"
    )

    df = pd.read_csv(url, dtype=str)
    df = df[df.iloc[:, 0].notna()]

    return df

# ==========================================
# 6. SPRACHEINGABE
# ==========================================

NUMBER_WORDS = {
    "Deutsch": {
        "null": "0",
        "eins": "1",
        "ein": "1",
        "zwei": "2",
        "zwo": "2"
    },
    "English": {
        "zero": "0",
        "one": "1",
        "two": "2"
    },
    "Français": {
        "zéro": "0",
        "zero": "0",
        "un": "1",
        "deux": "2"
    },
    "Español": {
        "cero": "0",
        "uno": "1",
        "dos": "2"
    },
    "Italiano": {
        "zero": "0",
        "uno": "1",
        "due": "2"
    },
    "Polski": {
        "zero": "0",
        "jeden": "1",
        "dwa": "2"
    }
}


def parse_numbers(text, language):

    text = text.lower().strip()

    for word, number in NUMBER_WORDS[language].items():

        text = re.sub(
            r"\b" + re.escape(word) + r"\b",
            number,
            text
        )

    text = re.sub(r"[\s,.;:\-]+", "", text)

    if re.fullmatch(r"[012]{9}", text):
        return text

    return None


def card_value(value):

    try:

        if pd.isna(value):
            return "-"

        number = float(
            str(value).strip().replace(",", ".")
        )

        if number == 0:
            return "0"

        if number == 1:
            return "1"

        if number >= 2:
            return "2"

    except (ValueError, TypeError):
        pass

    return "-"


def render_cards(code):

    labels = {
        "0": "Fehlt",
        "1": "Vorhanden",
        "2": "Tauschbar",
        "-": "Unbekannt"
    }

    styles = {
        "0": "card-zero",
        "1": "card-one",
        "2": "card-two",
        "-": "card-empty"
    }

    cards = []

    for i, value in enumerate(code, 1):

        value = value if value in styles else "-"

        cards.append(
            f'<div class="game-card {styles[value]}">'
            f'<div class="card-label">Karte {i}</div>'
            f'<div class="card-number">{value}</div>'
            f'<div class="card-label">{labels[value]}</div>'
            f'</div>'
        )

    content = (
        '<div class="card-grid">'
        + "".join(cards)
        + '</div>'
    )

    st.html(content)

# ==========================================
# 7. SPEICHERFUNKTION
# ==========================================

def save_deck(collection, player, deck, code):

    if not re.fullmatch(r"[012]{9}", code):
        raise ValueError("Ungültiger Kartencode.")

    response = requests.post(
        SCRIPT_URL,
        data={
            "collection": collection,
            "name": player,
            "deck": deck,
            "werte": ",".join(code)
        },
        timeout=30
    )

    response.raise_for_status()

    result = response.json()

    if not isinstance(result, dict):
        raise ValueError("Ungültige Serverantwort.")

    if result.get("status") != "success":

        raise ValueError(
            result.get("message", "Speicherfehler")
        )

    if (
        result.get("collection") != collection
        or result.get("player") != player
        or result.get("deck") != deck
        or result.get("values") != [int(c) for c in code]
    ):

        raise ValueError(
            "Serverantwort stimmt nicht mit Eingabe überein."
        )

    return True

# ==========================================
# 8. SITZUNG
# ==========================================

defaults = {
    "drafts": {},
    "deck": 1,
    "input_version": 0,
    "admin": False,
    "notice": ""
}

for key, value in defaults.items():

    if key not in st.session_state:
        st.session_state[key] = value

# ==========================================
# 9. KOMPAKTER HEADER
# ==========================================

st.html("""
<div class="hq-header notranslate" translate="no">
    <div class="hq-title notranslate" translate="no">
        💀 THE GANG HQ
    </div>
    <div class="hq-subtitle notranslate" translate="no">
        STRATEGY • LOYALTY • POWER | V2.1
    </div>
</div>
""")

# ==========================================
# 10. KARTENSAMMLUNG
# ==========================================

collection_name = st.radio(
    "Kartensammlung",
    ["Hauptsammlung", "Seasonal Event"],
    horizontal=True,
    label_visibility="collapsed"
)

is_main = collection_name == "Hauptsammlung"

if is_main:
    collection = "main"
    gid = MAIN_GID
    deck_count = 15
else:
    collection = "event"
    gid = EVENT_GID
    deck_count = 7

if st.button(
    "🔄 Daten aktualisieren",
    use_container_width=True
):

    load_data.clear()
    st.session_state.input_version += 1
    st.rerun()

try:

    df = load_data(gid)

    if len(df.columns) < 1 + deck_count * 9:
        raise ValueError("Kartenspalten fehlen.")

except Exception as error:

    st.error(f"Fehler beim Laden: {error}")
    st.stop()

namen = [
    str(n).strip()
    for n in df.iloc[:, 0].unique()
    if str(n).strip().lower() not in ["", "vorlage"]
]

if not namen:

    st.warning("Keine Gangmitglieder gefunden.")
    st.stop()

st.caption(
    f"👥 {len(namen)} Mitglieder | "
    f"{deck_count} Decks | "
    f"{deck_count * 9} Karten"
)

# ==========================================
# 11. HAUPTMENÜ
# ==========================================

mode = st.radio(
    "Bereich",
    [
        "🎤 Schnellerfassung",
        "📋 Deck-Übersicht",
        "🤝 Tauschanalyse"
    ],
    label_visibility="collapsed"
)

if st.session_state.notice:

    st.success(st.session_state.notice)
    st.session_state.notice = ""

# ==========================================
# 12. SPIELERAUSWAHL
# ==========================================

if mode != "🤝 Tauschanalyse":

    n_sel = st.selectbox(
        "👤 Gangmitglied",
        ["Wählen..."] + namen,
        key=f"player_{collection}"
    )

    if n_sel == "Wählen...":
        st.stop()

    sz = df[
        df.iloc[:, 0].str.strip() == n_sel
    ].copy()

    if len(sz) != 1:

        st.error("Spieler nicht eindeutig gefunden.")
        st.stop()

    with st.expander("🌐 Diktiersprache"):

        language = st.selectbox(
            "Sprache",
            list(NUMBER_WORDS.keys()),
            key="dictation_language"
        )

    context = (collection, n_sel)

    if st.session_state.get("context") != context:

        st.session_state.context = context
        st.session_state.deck = 1
        st.session_state.input_version += 1

    drafts = st.session_state.drafts.setdefault(
        context, {}
    )

    def original_code(deck):

        sc = 1 + ((deck - 1) * 9)

        return "".join(
            card_value(sz.iloc[0, sc + i])
            for i in range(9)
        )

    def current_code(deck):

        if deck in drafts:
            return drafts[deck]

        return original_code(deck)

# ==========================================
# 13. SCHNELLERFASSUNG
# ==========================================

if mode == "🎤 Schnellerfassung":

    deck = st.selectbox(
        "Deck auswählen",
        list(range(1, deck_count + 1)),
        index=st.session_state.deck - 1,
        format_func=lambda d: f"DECK {d} / {deck_count}",
        key=(
            f"deck_select_{collection}_{n_sel}_"
            f"{st.session_state.input_version}"
        )
    )

    st.session_state.deck = deck

    old_code = current_code(deck)

    owned_old = sum(c in "12" for c in old_code)

    if is_main:

        st.caption(
            f"{owned_old}/9 vorhanden | "
            f"💰 {DECK_WERTE.get(deck, 0)} Kugeln"
        )

    else:

        st.caption(
            f"{owned_old}/9 vorhanden | 💎 Diamant"
        )

    spoken = st.text_input(
        "🎤 Neun Zahlen diktieren oder eingeben",
        placeholder="201201201",
        key=(
            f"voice_{collection}_{n_sel}_{deck}_"
            f"{st.session_state.input_version}"
        ),
        help="Mikrofon der Handytastatur verwenden."
    )

    code = parse_numbers(
        spoken,
        language
    )

    if code:

        render_cards(code)

        owned = sum(
            c in "12" for c in code
        )

        st.caption(
            f"✅ {code} | "
            f"{owned}/9 vorhanden | "
            f"{code.count('2')} tauschbar"
        )

    else:

        render_cards(old_code)

        if spoken:

            st.warning(
                "Bitte genau 9 Zahlen aus 0, 1 und 2 eingeben."
            )

        else:

            st.caption(
                f"Bisheriger Bestand: {old_code}"
            )

    if st.button(
        "✓ ÜBERNEHMEN & WEITER",
        disabled=code is None,
        use_container_width=True
    ):

        drafts[deck] = code

        st.session_state.notice = (
            f"Deck {deck} erfasst."
        )

        if deck < deck_count:

            st.session_state.deck = deck + 1

        else:

            st.session_state.notice = (
                "Letztes Deck erreicht. "
                "Bitte Eingaben kontrollieren und speichern."
            )

        st.session_state.input_version += 1
        st.rerun()

    st.progress(
        len(drafts) / deck_count
    )

    st.caption(
        f"{len(drafts)}/{deck_count} Decks vorgemerkt"
    )

# ==========================================
# 14. DECK-ÜBERSICHT
# ==========================================

elif mode == "📋 Deck-Übersicht":

    st.subheader(n_sel)

    total_owned = 0

    for deck in range(1, deck_count + 1):

        code = current_code(deck)

        owned = sum(
            c in "12" for c in code
        )

        total_owned += owned

        with st.expander(
            f"DECK {deck} — {owned}/9"
        ):

            render_cards(code)

            if is_main:

                st.caption(
                    f"💰 {DECK_WERTE.get(deck, 0)} Kugeln"
                )

            edited = st.text_input(
                "Kartencode bearbeiten",
                value=code if "-" not in code else "",
                key=(
                    f"edit_{collection}_{n_sel}_{deck}_"
                    f"{st.session_state.input_version}"
                )
            )

            if st.button(
                "Übernehmen",
                key=f"apply_{collection}_{n_sel}_{deck}"
            ):

                valid = parse_numbers(
                    edited,
                    language
                )

                if valid:

                    drafts[deck] = valid
                    st.session_state.input_version += 1
                    st.rerun()

                else:

                    st.error(
                        "Ungültiger Kartencode."
                    )

    st.metric(
        "Karten vorhanden",
        f"{total_owned}/{deck_count * 9}"
    )

# ==========================================
# 15. SPEICHERN
# ==========================================

if mode != "🤝 Tauschanalyse":

    st.divider()

    st.caption(
        f"💾 {n_sel} | {collection_name}"
    )

    if drafts:

        with st.expander(
            f"Vorgemerkte Decks prüfen ({len(drafts)})"
        ):

            for deck, code in sorted(drafts.items()):

                st.write(
                    f"Deck {deck}: {code}"
                )

        confirm_save = st.checkbox(
            "Eingaben kontrolliert",
            key=(
                f"confirm_{collection}_{n_sel}_"
                f"{st.session_state.input_version}"
            )
        )

    else:

        confirm_save = False

    if st.button(
        "💾 ALLE ÄNDERUNGEN SPEICHERN",
        disabled=not drafts or not confirm_save,
        use_container_width=True
    ):

        pending = list(
            sorted(drafts.items())
        )

        progress = st.progress(0)

        errors = []
        verified = []

        for i, (deck, code) in enumerate(pending):

            try:

                if code != original_code(deck):

                    save_deck(
                        collection,
                        n_sel,
                        deck,
                        code
                    )

                verified.append(deck)

            except Exception as error:

                errors.append(
                    f"Deck {deck}: {error}"
                )

            progress.progress(
                (i + 1) / len(pending)
            )

        load_data.clear()

        confirmed_decks = []

        try:

            fresh_df = load_data(gid)

            fresh_sz = fresh_df[
                fresh_df.iloc[:, 0].str.strip() == n_sel
            ]

            if len(fresh_sz) != 1:

                raise ValueError(
                    "Spieler beim Kontrolllesen nicht eindeutig."
                )

            for deck in verified:

                sc = 1 + ((deck - 1) * 9)

                saved_code = "".join(
                    card_value(
                        fresh_sz.iloc[0, sc + i]
                    )
                    for i in range(9)
                )

                if saved_code == drafts[deck]:

                    confirmed_decks.append(deck)

                else:

                    errors.append(
                        f"Deck {deck}: Speicherung "
                        "nicht bestätigt."
                    )

            for deck in confirmed_decks:

                drafts.pop(deck, None)

        except Exception as error:

            errors.append(str(error))

        st.session_state.input_version += 1

        if errors:

            st.error(
                "\n".join(errors)
            )

            st.write(
                f"{len(confirmed_decks)} Decks bestätigt."
            )

        else:

            st.session_state.notice = (
                f"{len(confirmed_decks)} Decks "
                "erfolgreich gespeichert."
            )

            st.rerun()

# ==========================================
# 16. ADMIN BEREICH
# ==========================================

if mode == "🤝 Tauschanalyse":

    st.subheader("🔐 Administration")

    if not ADMIN_PASSWORT:

        st.error(
            "Admin-Passwort wurde nicht in "
            "Streamlit Secrets gefunden."
        )

        st.stop()

    if not st.session_state.admin:

        pwd = st.text_input(
            "Admin-Passwort",
            type="password"
        )

        if pwd:

            if hmac.compare_digest(
                pwd.encode("utf-8"),
                ADMIN_PASSWORT.encode("utf-8")
            ):

                st.session_state.admin = True
                st.rerun()

            else:

                st.error("Falsches Passwort.")

        st.stop()

    if st.button("🔒 Admin abmelden"):

        st.session_state.admin = False
        st.rerun()

    if not is_main:

        confirmed_event = st.checkbox(
            "Alle saisonalen Kartenbestände "
            "wurden korrekt aktualisiert."
        )

        if not confirmed_event:

            st.warning(
                "Bitte zuerst die tatsächlichen "
                "saisonalen Kartenbestände erfassen."
            )

            st.stop()

    # ======================================
    # 17. ORIGINAL TAUSCHANALYSE
    # ======================================

    if is_main:

        st.markdown(
            "### 🎯 PRIORISIERTE TAUSCHLISTE"
        )

        st.caption("Fortschritt vor Kugeln")

    else:

        st.markdown(
            "### 🎯 SEASONAL EVENT – TAUSCHLISTE"
        )

    gbt, bdr = [], []

    for _, row in df.iterrows():

        sp = str(row.iloc[0]).strip()

        if sp.lower() in ["vorlage", ""]:
            continue

        for d in range(1, deck_count + 1):

            sc = 1 + ((d - 1) * 9)

            if sc + 8 < len(df.columns):

                cols_deck = df.columns[sc:sc+9]

                if is_main:

                    dia_dichte = sum(
                        1 for c in cols_deck
                        if "(d)" in str(c).lower()
                    )

                else:

                    dia_dichte = 9

                besitz = sum(
                    1 for i in range(9)
                    if safe_int(row.iloc[sc+i]) > 0
                )

                deck_wert = (
                    DECK_WERTE.get(d, 0)
                    if is_main else 0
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

                    if is_main:

                        is_diamond = (
                            "(d)" in str(cn).lower()
                            or (
                                d == 15
                                and card_pos >= 4
                            )
                        )

                    else:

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

    # ======================================
    # ORIGINAL TAUSCHALGORITHMUS
    # UNVERÄNDERT
    # ======================================

    def process_trades(filter_dia):
        weg_geber = set()
        akt_bdr = [b for b in bdr if b["is_dia"] == filter_dia]
        akt_bdr = sorted(akt_bdr, key=lambda x: x['score'], reverse=True)
        results = []

        for b in akt_bdr:
            mögliche_geber = [
                g for g in gbt
                if g['col_idx'] == b['col_idx'] and g['s'] not in weg_geber and g['s'] != b["s"]
            ]
            if meger := mögliche_geber:
                meger.sort(key=lambda x: sum(1 for g2 in gbt if g2['s'] == x['s']))
                best_g = meger[0]
                results.append((best_g, b))
                weg_geber.add(best_g['s'])
        return results

    # ======================================
    # 18. TAUSCHLISTEN & KOPIERFUNKTION
    # ======================================

    def show_trade_list(is_dia):

        trades = process_trades(is_dia)

        if not trades:

            st.write("Keine Tausche verfügbar.")
            return

        copy_lines = []
        display_lines = []

        for g, b in trades:

            k_bel = DECK_WERTE.get(
                b['deck_nr'], 0
            )

            if is_main:

                suffix = (
                    f" (D{b['deck_nr']} - {k_bel} K.)"
                )

            else:

                suffix = (
                    f" (D{b['deck_nr']})"
                )

            details = (
                f"{g['k']} von {g['s']} "
                f"➔ {b['s']}{suffix}"
            )

            if b['f'] >= 8:

                prefix = "🔥 PRIO 1 (8/9):"
                formatted = (
                    f"🔥 **PRIO 1 (8/9):** {details}"
                )
                level = "success"

            elif b['f'] == 7:

                prefix = "⭐ PRIO 2 (7/9):"
                formatted = (
                    f"⭐ **PRIO 2 (7/9):** {details}"
                )
                level = "info"

            elif b['f'] == 6:

                prefix = "📈 PRIO 3 (6/9):"
                formatted = (
                    f"📈 **PRIO 3 (6/9):** {details}"
                )
                level = "warning"

            else:

                prefix = "🤝 Tausch:"
                formatted = (
                    f"🤝 **Tausch:** {details}"
                )
                level = "normal"

            copy_lines.append(
                f"{prefix} {details}"
            )

            display_lines.append(
                (level, formatted)
            )

        if is_main:

            heading = (
                "💎 DIAMANT – TAUSCHLISTE"
                if is_dia
                else "🌕 GOLD – TAUSCHLISTE"
            )

        else:

            heading = (
                "💎 SEASONAL EVENT – TAUSCHLISTE"
            )

        copy_text = (
            heading
            + "\n\n"
            + "\n".join(copy_lines)
        )

        st.caption(
            f"{len(trades)} Tauschvorschläge"
        )

        with st.expander(
            "📋 KOMPLETTE LISTE KOPIEREN",
            expanded=False
        ):

            st.caption(
                "Kopiersymbol oben rechts verwenden."
            )

            st.code(
                copy_text,
                language=None
            )

        for level, formatted in display_lines:

            if level == "success":
                st.success(formatted)

            elif level == "info":
                st.info(formatted)

            elif level == "warning":
                st.warning(formatted)

            else:
                st.write(formatted)

    # ======================================
    # 19. GOLD UND DIAMANT
    # ======================================

    if is_main:

        t1, t2 = st.tabs(
            ["🌕 GOLD", "💎 DIAMANT"]
        )

        with t1:

            show_trade_list(False)

        with t2:

            show_trade_list(True)

    else:

        st.markdown("#### 💎 DIAMANT")

        show_trade_list(True)

# ==========================================
# 20. FOOTER
# ==========================================

st.html("""
<div class="notranslate" translate="no"
style="text-align:center;color:#888;
font-size:11px;padding:12px 0;">
    💀 THE GANG HQ 2.1
</div>
""")
