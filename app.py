
import streamlit as st
import pandas as pd
import requests
import time
import re
import hmac

st.set_page_config(page_title="The Gang HQ", page_icon="💀", layout="wide")
SCRIPT_URL = "https://script.google.com/macros/s/AKfycbyeTXyjgbLxTPfXBQ6GmZ26i4OkugduQdX9akhO4W2BDxWninq8okJVcUnpj_KckLg/exec"
DECK_WERTE = {1:500, 2:550, 3:750, 4:1000, 5:1500, 6:2500, 7:3000, 8:4000, 9:4500, 10:6000, 11:6500, 12:10000, 13:1500, 14:4000, 15:6000}

# Datenverbindung: Lesen und Schreiben über dasselbe Apps Script.
def read_data(collection):
    n = 15 if collection == "main" else 7
    response = requests.get(SCRIPT_URL, params={"action":"read", "collection":collection, "cb":str(time.time_ns())}, timeout=30)
    response.raise_for_status()
    result = response.json()
    if not isinstance(result, list) or not result or not all(isinstance(r, dict) for r in result):
        raise ValueError(f"Keine gültigen Daten: {result.get('message', 'Leere Tabelle') if isinstance(result, dict) else 'Tabelle prüfen'}")
    df = pd.DataFrame(result)
    if len(df.columns) < 1 + 9*n or str(df.columns[0]).strip().lower() != "name":
        raise ValueError("Tabellenstruktur stimmt nicht: Name und Kartenspalten prüfen.")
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
        if pd.isna(val) or str(val).strip() == "" or str(val).lower() == "nan": return 0
        return int(float(str(val).replace(',', '.')))
    except: return 0

def normalize_input(text):
    text = str(text).lower().strip()
    words = {"null":"0", "eins":"1", "ein":"1", "zwei":"2", "zwo":"2", "zero":"0", "one":"1", "two":"2"}
    for word, digit in words.items():
        text = re.sub(r"\b"+re.escape(word)+r"\b", digit, text)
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
    return "".join(str(min(2, max(0, safe_int(row.iloc[start+i])))) for i in range(9))

def stored_code(row, deck):
    start = 1 + ((deck-1)*9)
    values = []
    for i in range(9):
        value = row.iloc[start+i]
        try:
            number = float(str(value).strip().replace(",", "."))
            values.append(str(int(number)) if number in (0,1,2) else "?")
        except (ValueError, TypeError):
            values.append("?")
    return "".join(values)

def write_deck(collection, player, deck, code):
    if not valid_code(code):
        raise ValueError("Ungültiger Kartencode")
    response = requests.post(SCRIPT_URL, data={"collection":collection, "name":player, "deck":deck, "werte":",".join(code)}, timeout=30)
    response.raise_for_status()
    result = response.json()
    if not isinstance(result, dict) or result.get("status") != "success":
        raise ValueError(result.get("message", "Speichern fehlgeschlagen") if isinstance(result, dict) else "Ungültige Serverantwort")
    if (result.get("collection"), result.get("player"), result.get("deck"), result.get("values")) != (collection, player, deck, list(map(int, code))):
        raise ValueError("Serverantwort passt nicht zur Eingabe")

def save_and_verify(collection, player, changes, progress=lambda x: None):
    # Vor dem Schreiben frisch lesen. Nur abweichende Decks übertragen.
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
    # Kein Erfolg ohne unabhängiges, frisches Kontrolllesen.
    verified = []
    try:
        after = get_row(read_data(collection), player)
        for deck, code in changes.items():
            actual = stored_code(after, deck)
            if valid_code(code) and actual == code:
                verified.append(deck)
            else:
                errors.append(f"Deck {deck}: Soll {code}, Tabelle {actual}")
    except Exception as e:
        errors.append(f"Kontrolllesen fehlgeschlagen: {e}")
    return verified, errors

# Originale Tauschberechnung; nur Event-Sonderregeln ergänzt.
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
                dia_dichte = sum(1 for c in cols_deck if "(d)" in str(c).lower())
                if is_event: dia_dichte = 9
                besitz = sum(1 for i in range(9) if safe_int(row.iloc[sc+i]) > 0)
                deck_wert = 0 if is_event else DECK_WERTE.get(d, 0)
                if besitz == 8: f_bonus = 10000000
                elif besitz == 7: f_bonus = 1000000
                elif besitz == 6: f_bonus = 100000
                else: f_bonus = besitz * 1000
                score = f_bonus + deck_wert + (dia_dichte * 10)
                for i in range(9):
                    cn = df.columns[sc+i]
                    val = safe_int(row.iloc[sc+i])
                    card_pos = i + 1
                    is_diamond = "(d)" in str(cn).lower() or (d == 15 and card_pos >= 4)
                    if is_event: is_diamond = True
                    if val >= 2:
                        gbt.append({"s": sp, "k": cn, "col_idx": sc+i, "is_dia": is_diamond})
                    elif val == 0:
                        bdr.append({"s": sp, "k": cn, "f": besitz, "dichte": dia_dichte, "wert": deck_wert, "deck_nr": d, "score": score, "col_idx": sc+i, "is_dia": is_diamond})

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
    return process_trades(filter_dia)

# Darstellung
st.markdown("""<style>
.stApp{background:#121214;color:#eee}.block-container{max-width:740px;padding-top:2rem;padding-bottom:2rem}h1,h2,h3{color:#d4af37!important}.stButton>button,.stFormSubmitButton>button{background:#d4af37;color:#111;border-radius:10px;font-weight:600;min-height:44px}.stButton>button:disabled{background:#333;color:#888}.hq{color:#d4af37;background:#1d1d20;border:1px solid #d4af37;border-radius:12px;padding:12px;text-align:center;font-size:26px;font-weight:900}.card{border-radius:8px;text-align:center;padding:5px;font-weight:bold;font-size:24px}.card small{display:block;font-size:11px;font-weight:normal}.c0{background:#402525;color:#ff9696}.c1{background:#40371e;color:#e6ca70}.c2{background:#193d2b;color:#78dca5}
@
