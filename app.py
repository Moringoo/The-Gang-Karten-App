import streamlit as st
import pandas as pd
import requests
import time
import re
import hmac

st.set_page_config(page_title="The Gang HQ", page_icon="💀", layout="wide")

SCRIPT_URL = "https://script.google.com/macros/s/AKfycbyeTXyjgbLxTPfXBQ6GmZ26i4OkugduQdX9akhO4W2BDxWninq8okJVcUnpj_KckLg/exec"

DECK_WERTE = {
    1:500, 2:550, 3:750, 4:1000, 5:1500,
    6:2500, 7:3000, 8:4000, 9:4500,
    10:6000, 11:6500, 12:10000,
    13:1500, 14:4000, 15:6000
}

# DATENVERBINDUNG

def read_data(collection):
    n = 15 if collection == "main" else 7
    response = requests.get(
        SCRIPT_URL,
        params={
            "action": "read",
            "collection": collection,
            "cb": str(time.time_ns())
        },
        timeout=30
    )
    response.raise_for_status()
    result = response.json()

    if not isinstance(result, list) or not result or not all(isinstance(r, dict) for r in result):
        raise ValueError(
            f"Keine gültigen Daten: {result.get('message', 'Leere Tabelle') if isinstance(result, dict) else 'Tabelle prüfen'}"
        )

    df = pd.DataFrame(result)

    if len(df.columns) < 1 + 9*n or str(df.columns[0]).strip().lower() != "name":
        raise ValueError(
            "Tabellenstruktur stimmt nicht: Name und Kartenspalten prüfen."
        )

    df = df.iloc[:, :1+9*n].copy()
    df.iloc[:, 0] = df.iloc[:, 0].fillna("").astype(str).str.strip()
    df = df[~df.iloc[:, 0].str.lower().isin(["", "vorlage"])].copy()

    if df.iloc[:, 0].str.casefold().duplicated().any():
        raise ValueError("Spielernamen sind nicht eindeutig.")

    return df


@st.cache_data(ttl=30, show_spinner=False)
def load_data(collection):
    return read_data(collection)


def safe_int(val):
    try:
        if pd.isna(val) or str(val).strip() == "" or str(val).lower() == "nan":
            return 0
        return int(float(str(val).replace(',', '.')))
    except:
        return 0


def normalize_input(text):
    text = str(text).lower().strip()

    words = {
        "null":"0",
        "eins":"1",
        "ein":"1",
        "zwei":"2",
        "zwo":"2",
        "zero":"0",
        "one":"1",
        "two":"2"
    }

    for word, digit in words.items():
        text = re.sub(
            r"\b"+re.escape(word)+r"\b",
            digit,
            text
        )

    return re.sub(r"[\s,.;:/\-–—!?]+", "", text)


def valid_code(code):
    return bool(re.fullmatch(r"[012]{9}", code))


def get_row(df, player):
    rows = df[df.iloc[:, 0] == player]

    if len(rows) != 1:
        raise ValueError(f"Spieler nicht eindeutig: {player}")

    return rows.iloc[0]


def get_code(row, deck):
    start = 1 + ((deck-1)*9)

    return "".join(
        str(min(2, max(0, safe_int(row.iloc[start+i]))))
        for i in range(9)
    )


def stored_code(row, deck):
    start = 1 + ((deck-1)*9)
    values = []

    for i in range(9):
        value = row.iloc[start+i]

        try:
            number = float(str(value).strip().replace(",", "."))
            values.append(
                str(int(number)) if number in (0,1,2) else "?"
            )
        except (ValueError, TypeError):
            values.append("?")

    return "".join(values)


def write_deck(collection, player, deck, code):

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
        timeout=30
    )

    response.raise_for_status()
    result = response.json()

    if not isinstance(result, dict) or result.get("status") != "success":
        raise ValueError(
            result.get("message", "Speichern fehlgeschlagen")
            if isinstance(result, dict)
            else "Ungültige Serverantwort"
        )

    if (
        result.get("collection"),
        result.get("player"),
        result.get("deck"),
        result.get("values")
    ) != (
        collection,
        player,
        deck,
        list(map(int, code))
    ):
        raise ValueError("Serverantwort passt nicht zur Eingabe")


def save_and_verify(collection, player, changes, progress=lambda x: None):

    before = get_row(read_data(collection), player)
    errors = []

    for i, (deck, code) in enumerate(sorted(changes.items()), 1):

        try:
            if not valid_code(code):
                raise ValueError("Ungültiger Kartencode")

            if stored_code(before, deck) != code:
                write_deck(collection, player, deck, code)

        except Exception as e:
            errors.append(f"Deck {deck}: {e}")

        progress(i / len(changes))

    verified = []

    try:
        after = get_row(read_data(collection), player)

        for deck, code in changes.items():

            actual = stored_code(after, deck)

            if valid_code(code) and actual == code:
                verified.append(deck)
            else:
                errors.append(
                    f"Deck {deck}: Soll {code}, Tabelle {actual}"
                )

    except Exception as e:
        errors.append(f"Kontrolllesen fehlgeschlagen: {e}")

    return verified, errors


# ORIGINAL TAUSCHANALYSE

def trade_analysis(df, is_event, filter_dia):

    gbt, bdr = [], []

    for _, row in df.iterrows():

        sp = str(row.iloc[0]).strip()

        if sp.lower() in ["vorlage", ""]:
            continue

        for d in range(1, 8 if is_event else 16):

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

                score = f_bonus + deck_wert + (dia_dichte * 10)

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

    return process_trades(filter_dia)


# DESIGN

st.markdown("""
<style>
.stApp {
    background: #121214;
    color: #eee;
}

.block-container {
    max-width: 740px;
    padding-top: 2rem;
    padding-bottom: 2rem;
}

h1,h2,h3 {
    color: #d4af37!important;
}

.stButton>button,
.stFormSubmitButton>button {
    background: #d4af37;
    color: #111;
    border-radius: 10px;
    font-weight: 600;
    min-height: 44px;
}

.stButton>button:disabled {
    background: #333;
    color: #888;
}

.hq {
    color: #d4af37;
    background: #1d1d20;
    border: 1px solid #d4af37;
    border-radius: 12px;
    padding: 12px;
    text-align: center;
    font-size: 26px;
    font-weight: 900;
}

.card {
    border-radius: 8px;
    text-align: center;
    padding: 5px;
    font-weight: bold;
    font-size: 24px;
}

.card small {
    display: block;
    font-size: 11px;
    font-weight: normal;
}

.c0 {
    background: #402525;
    color: #ff9696;
}

.c1 {
    background: #40371e;
    color: #e6ca70;
}

.c2 {
    background: #193d2b;
    color: #78dca5;
}

@media(max-width:640px) {

    [class*="st-key-grid_"] [data-testid="stHorizontalBlock"] {
        flex-wrap: nowrap!important;
        gap: 4px!important;
    }

    [class*="st-key-grid_"] [data-testid="stColumn"] {
        min-width: 0!important;
        flex: 1 1 0!important;
        width: 0!important;
    }

    [class*="st-key-grid_"] .stButton>button {
        padding: 0;
        min-height: 36px;
    }
}
</style>
""", unsafe_allow_html=True)

st.markdown(
    '<div class="hq notranslate" translate="no">'
    '💀 THE GANG HQ <small>2.5</small>'
    '</div>',
    unsafe_allow_html=True
)


# SAMMLUNG

sammlung = st.radio(
    "Kartensammlung",
    ["Hauptsammlung", "Seasonal Event"],
    horizontal=True
)

is_event = sammlung == "Seasonal Event"

collection = "event" if is_event else "main"

deck_count = 7 if is_event else 15

if st.button(
    "🔄 Daten aktualisieren",
    use_container_width=True
):
    load_data.clear()
    st.rerun()

try:
    df = load_data(collection)

except Exception as e:
    st.error(f"Fehler beim Laden: {e}")
    st.stop()

namen = df.iloc[:, 0].tolist()

st.caption(
    f"👥 {len(namen)} Mitglieder | "
    f"{deck_count} Decks | "
    f"{deck_count*9} Karten"
)

bereich = st.radio(
    "Bereich",
    [
        "🎤 Schnellerfassung",
        "📋 Deck-Übersicht",
        "🤝 Tauschanalyse"
    ]
)

if "players" not in st.session_state:
    st.session_state.players = {}


# TAUSCHLISTEN UND KOPIERFUNKTION

def show_trade_list(is_dia):

    trades = trade_analysis(df, is_event, is_dia)
    lines = []

    for g,b in trades:

        suffix = (
            f"(D{b['deck_nr']})"
            if is_event
            else f"(D{b['deck_nr']} - {DECK_WERTE.get(b['deck_nr'],0)} K.)"
        )

        details = (
            f"{g['k']} von {g['s']} ➔ "
            f"{b['s']} {suffix}"
        )

        if b['f'] >= 8:
            label, show = "🔥 PRIO 1 (8/9):", st.success

        elif b['f'] == 7:
            label, show = "⭐ PRIO 2 (7/9):", st.info

        elif b['f'] == 6:
            label, show = "📈 PRIO 3 (6/9):", st.warning

        else:
            label, show = "🤝 Tausch:", st.write

        show(f"**{label}** {details}")

        lines.append(f"{label} {details}")

    if not lines:
        st.info("Keine Tausche verfügbar.")
        return

    st.caption(f"{len(lines)} Tauschvorschläge")

    st.markdown(
        "#### 📋 "
        + ("DIAMANT" if is_dia else "GOLD")
        + "-LISTE KOPIEREN"
    )

    st.code(
        "\n".join(lines),
        language=None,
        wrap_lines=True
    )


# ADMIN-BEREICH

if bereich == "🤝 Tauschanalyse":

    try:
        password = str(
            st.secrets.get("ADMIN_PASSWORT", "")
        )
    except Exception:
        password = ""

    if not password:

        st.error(
            "ADMIN_PASSWORT fehlt in Streamlit Secrets."
        )

        st.stop()

    pwd = st.text_input(
        "Admin-Passwort für Tauschanalyse",
        type="password"
    )

    if not hmac.compare_digest(
        pwd.encode("utf-8"),
        password.encode("utf-8")
    ):

        if pwd:
            st.error("Falsches Passwort.")

        st.stop()

    if any(
        s["drafts"] or s["edits"]
        for (c,p),s in st.session_state.players.items()
        if c == collection
    ):

        st.warning(
            "Es gibt ungespeicherte Eingaben. "
            "Die Tauschanalyse nutzt nur gespeicherte Daten."
        )

    if is_event:

        st.markdown(
            "### 🎯 SEASONAL EVENT – TAUSCHLISTE"
        )

        if st.checkbox(
            "Saisonale Kartenbestände sind aktuell und geprüft."
        ):
            show_trade_list(True)

    else:

        st.markdown(
            "### 🎯 PRIORISIERTE TAUSCHLISTE "
            "(Fortschritt vor Kugeln)"
        )

        gold, diamant = st.tabs(
            ["🌕 GOLD", "💎 DIAMANT"]
        )

        with gold:
            show_trade_list(False)

        with diamant:
            show_trade_list(True)

    st.stop()


# SPIELERAUSWAHL

n_sel = st.selectbox(
    "👤 Gangmitglied auswählen",
    ["Bitte auswählen ..."] + namen,
    key=f"player_{collection}"
)

if n_sel == "Bitte auswählen ...":
    st.stop()

row = get_row(df, n_sel)

key = (collection, n_sel)

s = st.session_state.players.setdefault(
    key,
    {
        "drafts": {},
        "edits": {},
        "checked": set(),
        "position": 1,
        "nav": 0,
        "form": 0,
        "notice": "",
        "error": ""
    }
)

if s["notice"]:
    st.success(s["notice"])
    s["notice"] = ""


def baseline(deck):
    return s["drafts"].get(
        deck,
        get_code(row, deck)
    )


def current(deck):
    return s["edits"].get(
        deck,
        baseline(deck)
    )


def set_editor(deck, code):

    if code == baseline(deck):
        s["edits"].pop(deck, None)

    else:
        s["edits"][deck] = code


def accept(deck, code):

    if code == get_code(row, deck):
        s["drafts"].pop(deck, None)

    else:
        s["drafts"][deck] = code

    s["edits"].pop(deck, None)

    s["checked"].add(deck)


def advance(deck):

    s["form"] += 1
    s["nav"] += 1
    s["error"] = ""

    s["position"] = min(
        deck+1,
        deck_count
    )

    s["notice"] = (
        f"Deck {deck} kontrolliert."
    )

    if len(s["checked"]) == deck_count:

        s["notice"] = (
            "Alle Decks kontrolliert. Bitte speichern."
        )

    st.rerun()


def edit_card(deck, pos, amount):

    code = list(current(deck))

    code[pos] = str(
        max(
            0,
            min(2, int(code[pos])+amount)
        )
    )

    set_editor(deck, "".join(code))

    s["error"] = ""


def validation_error(code):

    if not re.fullmatch(r"[012]*", code):
        return "❌ Nur 0, 1 und 2 sind erlaubt."

    if len(code) < 9:
        return (
            f"❌ {len(code)}/9 – "
            f"{9-len(code)} ZAHLEN FEHLEN!"
        )

    if len(code) > 9:
        return (
            f"❌ {len(code)}/9 – "
            f"{len(code)-9} ZAHLEN ZU VIEL!"
        )

    return ""


# SCHNELLERFASSUNG

if bereich == "🎤 Schnellerfassung":

    d = st.selectbox(
        "Deck auswählen",
        list(range(1,deck_count+1)),
        index=s["position"]-1,
        format_func=lambda d:f"DECK {d} / {deck_count}",
        key=f"deck_{collection}_{n_sel}_{s['nav']}"
    )

    if s["position"] != d:
        s["error"] = ""

    s["position"] = d

    code = current(d)

    st.caption(
        f"{sum(c!='0' for c in code)}/9 vorhanden"
        + (
            " | 💎 Diamant"
            if is_event
            else f" | 💰 {DECK_WERTE[d]} Kugeln"
        )
    )

    with st.form(
        key=f"voice_{collection}_{n_sel}_{d}_{s['form']}",
        clear_on_submit=False
    ):

        raw = st.text_input(
            "🎤 Neun Zahlen diktieren oder eingeben",
            placeholder="201 201 201"
        )

        if s["error"]:
            st.error(s["error"])

        check = st.form_submit_button(
            "Diktat prüfen",
            use_container_width=True
        )

        go = st.form_submit_button(
            "✓ ÜBERNEHMEN & WEITER",
            use_container_width=True
        )

    if check or go:

        spoken = normalize_input(raw)

        candidate = (
            spoken
            if raw.strip()
            else (
                current(d)
                if go and d in s["edits"]
                else ""
            )
        )

        error = validation_error(candidate)

        if error:

            s["error"] = error

            st.rerun()

        if go:

            accept(d, candidate)

            advance(d)

        set_editor(d, candidate)

        s["error"] = ""

        s["form"] += 1

        s["notice"] = (
            f"✅ 9/9 – {candidate}. "
            "Bei Bedarf mit +/− korrigieren."
        )

        st.rerun()

    # PLUS UND MINUS

    with st.container(
        key=f"grid_{collection}_{n_sel}_{d}"
    ):

        for r in range(3):

            cols = st.columns(3, gap="small")

            for j,col in enumerate(cols):

                i = r*3+j

                v = int(code[i])

                with col:

                    st.markdown(
                        f'<div class="card c{v}">'
                        f'<small>Karte {i+1}</small>'
                        f'{v}'
                        f'<small>{["Fehlt","Vorhanden","Tauschbar"][v]}</small>'
                        '</div>',
                        unsafe_allow_html=True
                    )

                    minus,plus = st.columns(
                        2,
                        gap="small"
                    )

                    with minus:

                        st.button(
                            "−",
                            key=f"minus_{i}",
                            disabled=v==0,
                            use_container_width=True,
                            on_click=edit_card,
                            args=(d,i,-1)
                        )

                    with plus:

                        st.button(
                            "+",
                            key=f"plus_{i}",
                            disabled=v==2,
                            use_container_width=True,
                            on_click=edit_card,
                            args=(d,i,1)
                        )

    st.caption(
        f"Gespeichert: {get_code(row,d)} | "
        f"Aktuell: {code}"
    )

    if d in s["edits"]:

        if st.button(
            "✓ KARTENÄNDERUNGEN ÜBERNEHMEN & WEITER",
            use_container_width=True
        ):

            accept(d, code)

            advance(d)

    if d in s["edits"]:

        if st.button(
            "↩ Einzelkarten-Änderungen zurücksetzen",
            use_container_width=True
        ):

            s["edits"].pop(d, None)

            s["form"] += 1

            s["error"] = ""

            st.rerun()

    if st.button(
        "⏩ UNVERÄNDERT – WEITER",
        disabled=d in s["edits"],
        use_container_width=True
    ):

        s["edits"].pop(d, None)

        s["checked"].add(d)

        advance(d)

# DECK-ÜBERSICHT

else:

    for d in range(1,deck_count+1):

        c = current(d)

        with st.expander(
            f"Deck {d} – {sum(v!='0' for v in c)}/9"
            + (
                ""
                if is_event
                else f" | {DECK_WERTE[d]} Kugeln"
            )
        ):

            with st.form(
                key=f"overview_{collection}_{n_sel}_{d}_{s['form']}"
            ):

                raw = st.text_input(
                    "Kartencode",
                    value=c
                )

                submitted = st.form_submit_button(
                    "Änderung übernehmen"
                )

            if submitted:

                c = normalize_input(raw)

                if valid_code(c):

                    accept(d,c)

                    s["form"] += 1

                    st.rerun()

                else:

                    st.error(validation_error(c))


# FORTSCHRITT

st.progress(
    len(s["checked"])/deck_count
)

st.caption(
    f"{len(s['checked'])}/{deck_count} "
    f"Decks kontrolliert | "
    f"{len(s['drafts'])} übernommen | "
    f"{len(s['edits'])} noch nicht übernommen"
)

if s["drafts"]:

    with st.expander(
        "Vorgemerkte Änderungen"
    ):

        for d,c in sorted(s["drafts"].items()):

            st.write(
                f"Deck {d}: {get_code(row,d)} → {c}"
            )

if s["edits"]:

    st.warning(
        "Noch nicht übernommene Kartenänderungen. "
        "Bitte zuerst beim entsprechenden Deck übernehmen."
    )


# SPEICHERN MIT KONTROLLLESEN

if st.button(
    "🚀 ALLE ÄNDERUNGEN SPEICHERN",
    disabled=not s["drafts"] or bool(s["edits"]),
    use_container_width=True
):

    try:

        progress = st.progress(0)

        verified, errors = save_and_verify(
            collection,
            n_sel,
            dict(s["drafts"]),
            progress.progress
        )

        for d in verified:

            s["drafts"].pop(d,None)

        load_data.clear()

        s["form"] += 1

        if errors:

            st.error(
                f"{len(verified)} Decks verifiziert. "
                + " | ".join(errors)
            )

            st.warning(
                "Nicht bestätigte Änderungen "
                "bleiben vorgemerkt."
            )

        else:

            s["notice"] = (
                f"✅ {len(verified)} Decks gespeichert "
                "und in der Tabelle überprüft!"
            )

            st.rerun()

    except Exception as e:

        st.error(
            f"Speichern nicht bestätigt: {e}. "
            "Änderungen bleiben vorgemerkt."
        )


# NEUE KONTROLLRUNDE

if not s["edits"] and not s["drafts"]:

    if st.button("Neue Kontrollrunde beginnen"):

        s["checked"].clear()

        s["position"] = 1

        s["nav"] += 1

        s["form"] += 1

        s["error"] = ""

        st.rerun()
