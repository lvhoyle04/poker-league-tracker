import math
import random
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd
import streamlit as st
from streamlit_gsheets import GSheetsConnection

ROSTER = ["Lukas", "Brenden", "Wes", "Caleb", "Jackson", "Daniel"]
CHARTER_URL = "https://docs.google.com/document/d/1R8M-vG02UV5Y5ZSwczSabpP0HGThGe4ZSJuEXSGdRGs/edit"
STARTING_BANKROLL = 100.00
STARTING_ELO = 1500.0
BUYIN_AMOUNT = 10.00
AVG_BIG_BLIND = 0.25
BAILOUT_AMOUNT = 50.00
BAILOUT_PENALTY_RATE = 0.25
SESSION_HOURS = 3.0
TOTAL_SEASON_GAMES = 6
MIN_ELIGIBLE_GAMES = 4

DECK_OPTIONS = [
    "Bicycle Dragon",
    "Bicycle Standard",
    "Rally & Roar Orange",
    "Rally & Roar Blue",
    "Retired Casino Deck",
]

CHIP_SPECS = [
    {"name": "Red", "val": 0.05, "start_qty": 30, "total_case": 200, "fill": "#EF4444", "ring": "#FCA5A5", "text": "#FFFFFF"},
    {"name": "Blue", "val": 0.25, "start_qty": 22, "total_case": 150, "fill": "#2563EB", "ring": "#93C5FD", "text": "#FFFFFF"},
    {"name": "Green", "val": 1.00, "start_qty": 3, "total_case": 100, "fill": "#10B981", "ring": "#6EE7B7", "text": "#052E16"},
    {"name": "Black", "val": 5.00, "start_qty": 0, "total_case": 50, "fill": "#1E293B", "ring": "#00F5D4", "text": "#00F5D4"},
    {"name": "White (All-In)", "val": 0.00, "start_qty": 1, "total_case": 6, "fill": "#F8FAFC", "ring": "#38BDF8", "text": "#0F172A"},
]

CLONE_COLS = [
    "Player", "Hands", "VPIP", "PFR", "CBet_Opp",
    "CBet_Made", "Saw_Flop", "WTSD", "WSD_Won", "Last_Updated",
]


def now_local_str() -> str:
    try:
        dt = datetime.now(ZoneInfo("America/New_York"))
    except Exception:
        dt = datetime.now()
    return dt.strftime("%Y-%m-%d %I:%M %p")


def fmt_signed_usd(val: float) -> str:
    if val > 0.004:
        return f"+${val:.2f}"
    elif val < -0.004:
        return f"-${abs(val):.2f}"
    return "$0.00"


def normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def calculate_side_pots(contributions: dict) -> list:
    active = {p: round(float(amt), 2) for p, amt in contributions.items() if float(amt) > 0}
    if not active:
        return []
    pots = []
    pot_idx = 1
    while active:
        min_bet = min(active.values())
        elig_players = list(active.keys())
        pot_total = round(min_bet * len(elig_players), 2)
        label = "Main Pot" if pot_idx == 1 else f"Side Pot {pot_idx - 1}"
        pots.append({
            "Pot": label,
            "Amount ($)": f"${pot_total:.2f}",
            "Eligible Players": ", ".join(elig_players),
        })
        next_active = {}
        for p, amt in active.items():
            rem = round(amt - min_bet, 2)
            if rem > 0.001:
                next_active[p] = rem
        active = next_active
        pot_idx += 1
    return pots


def get_gsheets_conn():
    return st.connection("gsheets", type=GSheetsConnection)


def load_ledger(conn) -> pd.DataFrame:
    expected_cols = ["Session", "Date", "Host", "Player", "BuyIn_Total", "Rebuys", "CashOut", "Net"]
    try:
        df = conn.read(worksheet="Ledger", ttl=5)
        if df is None or df.empty:
            return pd.DataFrame(columns=expected_cols)
        df = df.dropna(how="all")
        for col in ["BuyIn_Total", "Rebuys", "CashOut", "Net"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
        return df
    except Exception as e:
        st.error(f"Database read warning (Ledger): {e}")
        return pd.DataFrame(columns=expected_cols)


def load_chat(conn) -> pd.DataFrame:
    try:
        df = conn.read(worksheet="Chat", ttl=5)
        if df is None or df.empty:
            return pd.DataFrame(columns=["Timestamp", "Player", "Message"])
        return df.dropna(how="all")
    except Exception:
        return pd.DataFrame(columns=["Timestamp", "Player", "Message"])


def load_logins(conn) -> tuple:
    """Reads the dedicated 'Logins' tab. Returns (df, sheet_exists_bool)."""
    expected_cols = ["Timestamp", "Player", "Event"]
    try:
        df = conn.read(worksheet="Logins", ttl=5)
        if df is None or df.empty:
            return pd.DataFrame(columns=expected_cols), True
        df = df.dropna(how="all")
        for col in expected_cols:
            if col not in df.columns:
                df[col] = ""
        return df[expected_cols], True
    except Exception:
        return pd.DataFrame(columns=expected_cols), False


def load_clones(conn) -> tuple:
    """Reads the dedicated 'Clones' tab. Returns (df, sheet_exists_bool)."""
    try:
        df = conn.read(worksheet="Clones", ttl=5)
        if df is None or df.empty:
            return pd.DataFrame(columns=CLONE_COLS), True
        df = df.dropna(how="all")
        for col in CLONE_COLS:
            if col not in df.columns:
                df[col] = 0 if col not in ("Player", "Last_Updated") else ""
        for col in CLONE_COLS[1:-1]:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
        return df[CLONE_COLS], True
    except Exception:
        return pd.DataFrame(columns=CLONE_COLS), False


def flush_clone_buffer(conn, player: str, buf: dict) -> None:
    """Writes accumulated clone hand deltas to Google Sheets in a single batch call."""
    if not buf or int(buf.get("hands", 0)) == 0:
        return
    try:
        df, ready = load_clones(conn)
        if not ready:
            return
        now_str = now_local_str()
        mask = df["Player"].astype(str) == str(player)
        if mask.any():
            idx = df[mask].index[0]
            df.loc[idx, "Hands"] = int(df.loc[idx, "Hands"]) + int(buf["hands"])
            df.loc[idx, "VPIP"] = int(df.loc[idx, "VPIP"]) + int(buf["vpip"])
            df.loc[idx, "PFR"] = int(df.loc[idx, "PFR"]) + int(buf["pfr"])
            df.loc[idx, "CBet_Opp"] = int(df.loc[idx, "CBet_Opp"]) + int(buf["cbet_opp"])
            df.loc[idx, "CBet_Made"] = int(df.loc[idx, "CBet_Made"]) + int(buf["cbet_made"])
            df.loc[idx, "Saw_Flop"] = int(df.loc[idx, "Saw_Flop"]) + int(buf["saw_flop"])
            df.loc[idx, "WTSD"] = int(df.loc[idx, "WTSD"]) + int(buf["wtsd"])
            df.loc[idx, "WSD_Won"] = int(df.loc[idx, "WSD_Won"]) + int(buf["wsd_won"])
            df.loc[idx, "Last_Updated"] = now_str
        else:
            new_row = pd.DataFrame([{
                "Player": player,
                "Hands": int(buf["hands"]),
                "VPIP": int(buf["vpip"]),
                "PFR": int(buf["pfr"]),
                "CBet_Opp": int(buf["cbet_opp"]),
                "CBet_Made": int(buf["cbet_made"]),
                "Saw_Flop": int(buf["saw_flop"]),
                "WTSD": int(buf["wtsd"]),
                "WSD_Won": int(buf["wsd_won"]),
                "Last_Updated": now_str,
            }])
            df = pd.concat([df, new_row], ignore_index=True)
        conn.update(worksheet="Clones", data=df)
    except Exception:
        pass


def update_player_clone(
    conn,
    player: str,
    vpip: int = 0,
    pfr: int = 0,
    cbet_opp: int = 0,
    cbet_made: int = 0,
    saw_flop: int = 0,
    wtsd: int = 0,
    wsd_won: int = 0,
) -> None:
    """Single-hand wrapper around flush_clone_buffer for backwards compatibility."""
    flush_clone_buffer(
        conn,
        player,
        {
            "hands": 1,
            "vpip": int(vpip),
            "pfr": int(pfr),
            "cbet_opp": int(cbet_opp),
            "cbet_made": int(cbet_made),
            "saw_flop": int(saw_flop),
            "wtsd": int(wtsd),
            "wsd_won": int(wsd_won),
        },
    )


def record_player_login(conn, player: str) -> None:
    """Appends a login timestamp to the dedicated 'Logins' tab without touching Chat."""
    try:
        existing_df, ready = load_logins(conn)
        if not ready:
            return
        new_row = pd.DataFrame([{
            "Timestamp": now_local_str(),
            "Player": player,
            "Event": "PIN Unlock",
        }])
        conn.update(worksheet="Logins", data=pd.concat([existing_df, new_row], ignore_index=True))
    except Exception:
        pass


def clear_login_logs(conn, login_df: pd.DataFrame, target_player: str = None) -> int:
    """Removes login rows for a single player (or all players) from the 'Logins' tab."""
    expected_cols = ["Timestamp", "Player", "Event"]
    if login_df.empty:
        return 0
    if target_player:
        mask = login_df["Player"].fillna("").astype(str) == str(target_player)
        removed = int(mask.sum())
        if removed == 0:
            return 0
        cleaned = login_df[~mask].reset_index(drop=True)
    else:
        removed = len(login_df)
        cleaned = pd.DataFrame(columns=expected_cols)
    conn.update(worksheet="Logins", data=cleaned)
    return removed


def compute_login_summary(login_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregates per-player login counts, traffic share, and first/last seen timestamps."""
    total_all = len(login_df) if not login_df.empty else 0
    rows = []
    for p in ROSTER:
        p_df = login_df[login_df["Player"].astype(str) == p] if not login_df.empty else pd.DataFrame()
        cnt = len(p_df)
        share_pct = round((cnt / total_all * 100.0), 1) if total_all > 0 else 0.0
        rows.append({
            "Player": p,
            "Total Logins": cnt,
            "Share (%)": share_pct,
            "Last Seen": str(p_df["Timestamp"].iloc[-1]) if cnt > 0 else "Never",
            "First Seen": str(p_df["Timestamp"].iloc[0]) if cnt > 0 else "—",
        })
    return pd.DataFrame(rows).sort_values(by=["Total Logins", "Player"], ascending=[False, True]).reset_index(drop=True)


def append_chat_row(conn, chat_df: pd.DataFrame, player: str, message: str) -> None:
    new_row = pd.DataFrame([{
        "Timestamp": now_local_str(),
        "Player": player,
        "Message": message,
    }])
    conn.update(worksheet="Chat", data=pd.concat([chat_df, new_row], ignore_index=True))


def delete_ai_session_row(conn, chat_df: pd.DataFrame, timestamp: str, player: str, hands: int, outcome: str) -> bool:
    """Removes the first matching [AI_SESSION] row from Chat and syncs Google Sheets."""
    if chat_df.empty:
        return False
    msg_col = chat_df["Message"].fillna("").astype(str)
    mask = (
        (chat_df["Timestamp"].astype(str) == str(timestamp))
        & msg_col.str.startswith("[AI_SESSION]")
        & msg_col.str.contains(f"Player={player}", regex=False)
        & msg_col.str.contains(f"Hands={int(hands)}", regex=False)
        & msg_col.str.contains(f"Outcome={outcome}", regex=False)
    )
    matches = chat_df[mask]
    if matches.empty:
        return False
    cleaned_df = chat_df.drop(index=matches.index[0]).reset_index(drop=True)
    conn.update(worksheet="Chat", data=cleaned_df)
    return True


def delete_early_cashout_row(conn, chat_df: pd.DataFrame, timestamp: str, player: str) -> bool:
    """Removes the first matching [EARLY_CASHOUT] row from Chat and syncs Google Sheets."""
    if chat_df.empty:
        return False
    msg_col = chat_df["Message"].fillna("").astype(str)
    mask = (
        (chat_df["Timestamp"].astype(str) == str(timestamp))
        & msg_col.str.startswith("[EARLY_CASHOUT]")
        & msg_col.str.contains(f"Player={player}", regex=False)
    )
    matches = chat_df[mask]
    if matches.empty:
        return False
    cleaned_df = chat_df.drop(index=matches.index[0]).reset_index(drop=True)
    conn.update(worksheet="Chat", data=cleaned_df)
    return True


def parse_chat_metadata(chat_df: pd.DataFrame):
    bounties = {p: 0 for p in ROSTER}
    rsvps = {p: "Pending" for p in ROSTER}
    bailouts = {p: False for p in ROSTER}
    live_rebuys = {p: 0 for p in ROSTER}
    props = {}
    hof_entries = []
    ai_sessions = []
    early_cashouts = []
    deck_notes = []
    latest_menu = "No menu posted yet for the upcoming session."

    empty_ai_df = pd.DataFrame(
        columns=["Timestamp", "Player", "Table Lineup", "Hands", "Won", "Net ($)", "VPIP %", "PFR %", "Flop C-Bet %", "WTSD %", "Won at SD %", "Outcome"]
    )

    if chat_df.empty:
        return (
            bounties, rsvps, bailouts, [], [], live_rebuys, latest_menu,
            empty_ai_df, early_cashouts, deck_notes,
        )

    for idx, row in chat_df.iterrows():
        msg = str(row.get("Message", ""))
        sender = str(row.get("Player", ""))
        ts = str(row.get("Timestamp", ""))

        try:
            if "[7-2 BOUNTY]" in msg and sender in bounties:
                bounties[sender] += 1
                hof_entries.append({
                    "Timestamp": ts,
                    "Category": "🎯 7-2 Offsuit Bounty",
                    "Player": sender,
                    "Details": msg.replace("[7-2 BOUNTY]", "").strip(),
                })
            elif "[HALL_OF_FAME]" in msg:
                hof_entries.append({
                    "Timestamp": ts,
                    "Category": "🏆 Record Hand",
                    "Player": sender,
                    "Details": msg.replace("[HALL_OF_FAME]", "").strip(),
                })
            elif msg.startswith("[RSVP]") and sender in rsvps:
                if "IN" in msg:
                    rsvps[sender] = "🟢 In"
                elif "OUT" in msg:
                    rsvps[sender] = "🔴 Out"
                elif "MAYBE" in msg:
                    rsvps[sender] = "🟡 Maybe"
            elif msg.startswith("[MENU]"):
                latest_menu = f"{sender} ({ts}): {msg.replace('[MENU]', '').strip()}"
            elif msg.startswith("[REBUY_LIVE]"):
                for p in ROSTER:
                    if f"Player={p}" in msg:
                        live_rebuys[p] = min(1, live_rebuys[p] + 1)
            elif msg.startswith("[REBUY_RESET]"):
                live_rebuys = {p: 0 for p in ROSTER}
            elif "[BAILOUT_GRANTED]" in msg:
                for p in ROSTER:
                    if f"Player: {p}" in msg:
                        bailouts[p] = True
            elif "[BAILOUT_CLEARED]" in msg:
                for p in ROSTER:
                    if f"Player: {p}" in msg:
                        bailouts[p] = False
            elif msg.startswith("[EARLY_CASHOUT]"):
                parts = dict(item.split("=", 1) for item in msg.replace("[EARLY_CASHOUT]", "").strip().split(" | ") if "=" in item)
                early_cashouts.append({
                    "Timestamp": ts,
                    "Player": parts.get("Player", sender),
                    "CashOut ($)": float(parts.get("CashOut", 0.0)),
                    "Minute": int(parts.get("Minute", 0)),
                    "Rebuys": int(parts.get("Rebuys", 0)),
                })
            elif msg.startswith("[DECK_NOTE]"):
                deck_notes.append({"Timestamp": ts, "Player": sender, "Note": msg.replace("[DECK_NOTE]", "").strip()})
            elif msg.startswith("[PROP_OPEN]"):
                parts = dict(item.split("=", 1) for item in msg.replace("[PROP_OPEN]", "").strip().split(" | ") if "=" in item)
                pid = parts.get("ID", f"P{idx}")
                props[pid] = {
                    "ID": pid,
                    "Player A": parts.get("A", ""),
                    "Player B": parts.get("B", ""),
                    "Stake ($)": float(parts.get("Stake", 0.0)),
                    "Terms": parts.get("Terms", ""),
                    "Status": "🟡 Open",
                    "Winner": "—",
                }
            elif msg.startswith("[PROP_SETTLED]"):
                parts = dict(item.split("=", 1) for item in msg.replace("[PROP_SETTLED]", "").strip().split(" | ") if "=" in item)
                pid = parts.get("ID", "")
                if pid in props:
                    props[pid]["Status"] = "✅ Settled"
                    props[pid]["Winner"] = parts.get("Winner", "—")
            elif msg.startswith("[AI_SESSION]"):
                parts = dict(item.split("=", 1) for item in msg.replace("[AI_SESSION]", "").strip().split(" | ") if "=" in item)
                ai_sessions.append({
                    "Timestamp": ts,
                    "Player": parts.get("Player", sender),
                    "Table Lineup": parts.get("Preset", "Mixed"),
                    "Hands": int(parts.get("Hands", 0)),
                    "Won": int(parts.get("Won", 0)),
                    "Net ($)": float(parts.get("Net", 0.0)),
                    "VPIP %": float(parts.get("VPIP", 0.0)),
                    "PFR %": float(parts.get("PFR", 0.0)),
                    "Flop C-Bet %": float(parts.get("CBet", 0.0)),
                    "WTSD %": float(parts.get("WTSD", 0.0)),
                    "Won at SD %": float(parts.get("WonSD", 0.0)),
                    "Outcome": parts.get("Outcome", "Session Saved"),
                })
        except Exception:
            continue

    ai_df = pd.DataFrame(ai_sessions) if ai_sessions else empty_ai_df
    return (
        bounties, rsvps, bailouts, list(props.values()), hof_entries,
        live_rebuys, latest_menu, ai_df, early_cashouts, deck_notes,
    )


def compute_elo_ratings(ledger: pd.DataFrame) -> tuple:
    """Returns (current_elos, peak_elos, giant_slayers) computed across sessions."""
    elos = {p: STARTING_ELO for p in ROSTER}
    peaks = {p: STARTING_ELO for p in ROSTER}
    giant_slayers = []

    if ledger.empty:
        return {p: int(v) for p, v in elos.items()}, {p: int(v) for p, v in peaks.items()}, giant_slayers

    sessions = list(dict.fromkeys(ledger["Session"].tolist()))
    k_factor = 24.0
    for s in sessions:
        s_df = ledger[ledger["Session"] == s]
        participants = s_df["Player"].tolist()
        nets = dict(zip(s_df["Player"], s_df["Net"]))
        n = len(participants)
        if n < 2:
            continue

        pre_elos = {p: elos[p] for p in participants}
        avg_table_elo = sum(pre_elos.values()) / n
        deltas = {p: 0.0 for p in participants}

        for i in range(n):
            for j in range(i + 1, n):
                p1, p2 = participants[i], participants[j]
                e1 = 1.0 / (1.0 + 10.0 ** ((elos[p2] - elos[p1]) / 400.0))
                if nets[p1] > nets[p2]:
                    s1 = 1.0
                elif nets[p1] < nets[p2]:
                    s1 = 0.0
                else:
                    s1 = 0.5
                margin_mult = min(1.5, 1.0 + abs(nets[p1] - nets[p2]) / 40.0)
                shift = (k_factor / (n - 1)) * margin_mult * (s1 - e1)
                deltas[p1] += shift
                deltas[p2] -= shift

        for p in participants:
            elos[p] += deltas[p]
            if elos[p] > peaks[p]:
                peaks[p] = elos[p]
            if pre_elos[p] < avg_table_elo and nets[p] >= 10.0 and deltas[p] >= 8.0:
                giant_slayers.append({
                    "Session": s,
                    "Player": p,
                    "Pre-Elo": int(round(pre_elos[p])),
                    "Table Avg Elo": int(round(avg_table_elo)),
                    "Session Net": fmt_signed_usd(float(nets[p])),
                    "Elo Gain": f"+{int(round(deltas[p]))}",
                })

    return (
        {p: int(round(v)) for p, v in elos.items()},
        {p: int(round(v)) for p, v in peaks.items()},
        giant_slayers,
    )


def compute_king_of_hill_counts(ledger: pd.DataFrame) -> dict:
    king_counts = {p: 0 for p in ROSTER}
    if ledger.empty:
        return king_counts
    sessions = list(dict.fromkeys(ledger["Session"].tolist()))
    running = {p: STARTING_BANKROLL for p in ROSTER}
    for s in sessions:
        s_df = ledger[ledger["Session"] == s]
        for _, r in s_df.iterrows():
            if r["Player"] in running:
                running[r["Player"]] += float(r["Net"])
        leader = max(running.items(), key=lambda x: x[1])[0]
        king_counts[leader] += 1
    return king_counts


def compute_previous_ranks(ledger: pd.DataFrame, bailouts: dict) -> dict:
    if ledger.empty or ledger["Session"].nunique() < 2:
        return {p: None for p in ROSTER}
    last_session = ledger["Session"].iloc[-1]
    prev_ledger = ledger[ledger["Session"] != last_session]
    prev_rows = []
    for p in ROSTER:
        p_df = prev_ledger[prev_ledger["Player"] == p]
        net_pl = float(p_df["Net"].sum()) if len(p_df) else 0.0
        has_b = bailouts.get(p, False)
        raw_br = STARTING_BANKROLL + (BAILOUT_AMOUNT if has_b else 0.0) + net_pl
        eff_br = round(raw_br * (1.0 - BAILOUT_PENALTY_RATE), 2) if has_b else round(raw_br, 2)
        best_n = float(p_df["Net"].max()) if len(p_df) else 0.0
        reb = int(p_df["Rebuys"].sum()) if len(p_df) else 0
        prev_rows.append({"Player": p, "BR": eff_br, "Best": best_n, "Reb": reb})
    prev_df = pd.DataFrame(prev_rows).sort_values(by=["BR", "Best", "Reb"], ascending=[False, False, True]).reset_index(drop=True)
    return {row["Player"]: idx + 1 for idx, row in prev_df.iterrows()}


def compute_deep_player_stats(ledger: pd.DataFrame, bounties: dict, bailouts: dict, season_filter: str = "Season 1") -> pd.DataFrame:
    df_filtered = ledger.copy()
    if not df_filtered.empty and season_filter != "All-Time Career":
        df_filtered = df_filtered[~df_filtered["Session"].astype(str).str.startswith("S2")]

    sessions_ordered = list(dict.fromkeys(df_filtered["Session"].tolist())) if not df_filtered.empty else []
    total_logged_sessions = len(sessions_ordered)
    remaining_season_games = max(0, TOTAL_SEASON_GAMES - total_logged_sessions)
    elo_map, peak_elo_map, _ = compute_elo_ratings(df_filtered)
    king_map = compute_king_of_hill_counts(df_filtered)
    prev_ranks = compute_previous_ranks(df_filtered, bailouts)
    last_session = sessions_ordered[-1] if sessions_ordered else None
    late_sessions = set(sessions_ordered[3:])

    rows = []
    for p in ROSTER:
        p_df = df_filtered[df_filtered["Player"] == p].copy() if not df_filtered.empty else pd.DataFrame()
        games_played = len(p_df)
        total_buyins = float(p_df["BuyIn_Total"].sum()) if games_played else 0.0
        total_rebuys = int(p_df["Rebuys"].sum()) if games_played else 0
        net_pl = float(p_df["Net"].sum()) if games_played else 0.0

        last_night_net = 0.0
        if last_session and not p_df.empty:
            last_night_net = float(p_df[p_df["Session"] == last_session]["Net"].sum())

        late_df = p_df[p_df["Session"].isin(late_sessions)] if not p_df.empty else pd.DataFrame()
        clutch_avg = round(float(late_df["Net"].mean()), 2) if len(late_df) > 0 else 0.0

        has_bailout = bailouts.get(p, False)
        loan_injection = BAILOUT_AMOUNT if has_bailout else 0.0
        raw_bankroll = STARTING_BANKROLL + loan_injection + net_pl
        effective_bankroll = round(raw_bankroll * (1.0 - BAILOUT_PENALTY_RATE), 2) if has_bailout else round(raw_bankroll, 2)

        roi = (net_pl / total_buyins * 100.0) if total_buyins > 0 else 0.0
        hourly_rate = (net_pl / (games_played * SESSION_HOURS)) if games_played > 0 else 0.0
        bb_net = round(net_pl / AVG_BIG_BLIND, 1)
        win_sessions = int((p_df["Net"] > 0).sum()) if games_played else 0
        win_pct = (win_sessions / games_played * 100.0) if games_played else 0.0
        best_night = float(p_df["Net"].max()) if games_played else 0.0
        worst_night = float(p_df["Net"].min()) if games_played else 0.0
        avg_net = float(p_df["Net"].mean()) if games_played else 0.0
        std_dev = float(p_df["Net"].std(ddof=0)) if games_played > 1 else 0.0

        sharpe_score = (avg_net / std_dev) if std_dev > 0.01 else (avg_net / 10.0 if games_played > 0 else 0.0)
        gross_wins = float(p_df[p_df["Net"] > 0]["Net"].sum()) if games_played else 0.0
        gross_losses = abs(float(p_df[p_df["Net"] < 0]["Net"].sum())) if games_played else 0.0
        profit_factor = round(gross_wins / gross_losses, 2) if gross_losses > 0 else (99.0 if gross_wins > 0 else 0.0)

        max_dd = 0.0
        if games_played > 0:
            cum_curve = [STARTING_BANKROLL]
            running = STARTING_BANKROLL
            for n in p_df["Net"].tolist():
                running += float(n)
                cum_curve.append(running)
            peak = cum_curve[0]
            for val in cum_curve:
                if val > peak:
                    peak = val
                dd = peak - val
                if dd > max_dd:
                    max_dd = dd

        clean_sessions = int((p_df["Rebuys"] == 0).sum()) if games_played else 0
        survival_pct = (clean_sessions / games_played * 100.0) if games_played > 0 else 100.0

        streak = 0
        if games_played > 0:
            for val in reversed(p_df["Net"].tolist()):
                if val > 0:
                    streak += 1
                else:
                    break

        max_possible_games = games_played + remaining_season_games
        if games_played >= MIN_ELIGIBLE_GAMES:
            elig_status = "✅ Clinched"
        elif max_possible_games < MIN_ELIGIBLE_GAMES:
            elig_status = "❌ Ineligible (<4)"
        else:
            needed = MIN_ELIGIBLE_GAMES - games_played
            elig_status = f"⏳ Need {needed} of {remaining_season_games}"

        if has_bailout:
            elig_status += " | 🏦 Bailout (-25%)"
        elif effective_bankroll < BUYIN_AMOUNT:
            elig_status += " | 🚨 Insolvent"

        rows.append({
            "Player": p,
            "Bankroll ($)": effective_bankroll,
            "Raw BR ($)": round(raw_bankroll, 2),
            "Net P/L ($)": round(net_pl, 2),
            "BB Net": bb_net,
            "Last Night": fmt_signed_usd(last_night_net) if total_logged_sessions > 0 else "—",
            "Elo": int(elo_map.get(p, STARTING_ELO)),
            "Peak Elo": int(peak_elo_map.get(p, STARTING_ELO)),
            "King Sessions": king_map.get(p, 0),
            "Games": f"{games_played}/{TOTAL_SEASON_GAMES}",
            "ROI (%)": round(roi, 1),
            "$/Hr": round(hourly_rate, 2),
            "Win %": round(win_pct, 0),
            "Profit Factor": profit_factor,
            "Sharpe": round(sharpe_score, 2),
            "Max DD ($)": round(max_dd, 2),
            "Survival %": round(survival_pct, 0),
            "Clutch Avg ($)": clutch_avg,
            "Best Night ($)": round(best_night, 2),
            "Worst Night ($)": round(worst_night, 2),
            "Volatility (σ)": round(std_dev, 2),
            "Avg Net ($)": round(avg_net, 2),
            "Rebuys": total_rebuys,
            "7-2 Bounties": bounties.get(p, 0),
            "Eligibility": elig_status,
            "_games_num": games_played,
            "_bankroll_num": effective_bankroll,
            "_best_num": best_night,
            "_rebuys_num": total_rebuys,
            "_std_num": std_dev,
            "_streak": streak,
            "_bailout": has_bailout,
            "_last_net": last_night_net,
        })

    stats_df = pd.DataFrame(rows)
    stats_df = stats_df.sort_values(
        by=["_bankroll_num", "_best_num", "_rebuys_num"],
        ascending=[False, False, True],
    ).reset_index(drop=True)
    stats_df.index = stats_df.index + 1
    stats_df.index.name = "Rank"

    moves_col = []
    for idx, r in stats_df.iterrows():
        prev_r = prev_ranks.get(r["Player"])
        if prev_r is None:
            moves_col.append("—")
        else:
            diff = prev_r - idx
            if diff > 0:
                moves_col.append(f"▲ +{diff}")
            elif diff < 0:
                moves_col.append(f"▼ {diff}")
            else:
                moves_col.append("— 0")
    stats_df["Move"] = moves_col

    max_bounties = stats_df["7-2 Bounties"].max()
    max_std = stats_df["_std_num"].max()
    min_std = stats_df[stats_df["_games_num"] > 1]["_std_num"].min() if (stats_df["_games_num"] > 1).any() else -1

    badges_col = []
    for idx, r in stats_df.iterrows():
        tags = []
        if total_logged_sessions > 0 and idx == 1:
            tags.append("👑 Leader")
        if r["_streak"] >= 2:
            tags.append(f"🔥 {r['_streak']}x Heater")
        if max_bounties > 0 and r["7-2 Bounties"] == max_bounties:
            tags.append("🎯 7-2 Menace")
        if total_logged_sessions > 0 and r["_games_num"] == total_logged_sessions:
            tags.append("🛡️ Iron Man")
        if r["_games_num"] > 1 and r["_std_num"] == max_std and max_std > 0:
            tags.append("🎢 Action")
        elif r["_games_num"] > 1 and r["_std_num"] == min_std and min_std >= 0:
            tags.append("🧱 Steady")
        if r["_bailout"]:
            tags.append("🏦 Bailout")
        badges_col.append(" • ".join(tags) if tags else "—")

    stats_df["Badges"] = badges_col
    return stats_df


def compute_host_venue_stats(ledger: pd.DataFrame) -> tuple:
    """Builds Host Venue Personas and Host vs. Away tendency matrix from session logs."""
    venue_rows = []
    split_rows = []

    for p in ROSTER:
        if ledger.empty:
            venue_rows.append({
                "Host": p,
                "Venue Persona": "🃏 Unproven Felt",
                "Nights Hosted": 0,
                "Host Self Net ($)": 0.0,
                "Guests Combined ($)": 0.0,
                "Rebuys on Felt": 0,
                "Avg Table Swing ($)": 0.0,
            })
            split_rows.append({
                "Player": p,
                "Host Nights": 0,
                "Host Avg Net": "—",
                "Away Nights": 0,
                "Away Avg Net": "—",
                "Home-Court Edge": "—",
            })
            continue

        hosted_df = ledger[ledger["Host"] == p]
        n_hosted = int(hosted_df["Session"].nunique())
        host_self_df = hosted_df[hosted_df["Player"] == p]
        guests_df = hosted_df[hosted_df["Player"] != p]

        host_self_net = round(float(host_self_df["Net"].sum()), 2) if not host_self_df.empty else 0.0
        guests_net = round(float(guests_df["Net"].sum()), 2) if not guests_df.empty else 0.0
        reb_on_felt = int(hosted_df["Rebuys"].sum()) if not hosted_df.empty else 0
        avg_swing = round(float(hosted_df["Net"].abs().mean()), 2) if not hosted_df.empty else 0.0

        if n_hosted == 0:
            persona = "🃏 Unproven Felt"
        elif reb_on_felt >= max(2, n_hosted * 2):
            persona = "🏭 The Rebuy Factory"
        elif host_self_net >= 12.0:
            persona = "🚧 The House Tollbooth"
        elif host_self_net <= -12.0:
            persona = "🎁 The Charity Casino"
        elif avg_swing >= 16.0:
            persona = "🧊 The Cooler Den"
        else:
            persona = "🤫 The Quiet Room"

        venue_rows.append({
            "Host": p,
            "Venue Persona": persona,
            "Nights Hosted": n_hosted,
            "Host Self Net ($)": host_self_net,
            "Guests Combined ($)": guests_net,
            "Rebuys on Felt": reb_on_felt,
            "Avg Table Swing ($)": avg_swing,
        })

        p_all = ledger[ledger["Player"] == p]
        p_host = p_all[p_all["Host"] == p]
        p_away = p_all[p_all["Host"] != p]
        h_avg = float(p_host["Net"].mean()) if len(p_host) else None
        a_avg = float(p_away["Net"].mean()) if len(p_away) else None
        edge = fmt_signed_usd(h_avg - a_avg) if (h_avg is not None and a_avg is not None) else "—"

        split_rows.append({
            "Player": p,
            "Host Nights": len(p_host),
            "Host Avg Net": fmt_signed_usd(h_avg) if h_avg is not None else "—",
            "Away Nights": len(p_away),
            "Away Avg Net": fmt_signed_usd(a_avg) if a_avg is not None else "—",
            "Home-Court Edge": edge,
        })

    return pd.DataFrame(venue_rows), pd.DataFrame(split_rows)


def compute_seat_telemetry(ledger: pd.DataFrame, seat_order: list) -> dict:
    """Identifies the current Hot Seat and Cursed Seat from session outcomes and seat rotation."""
    if ledger.empty:
        return {
            "hot_seat": f"Seat 1 ({seat_order[0]}) — Opening Button",
            "hot_detail": "Pre-Season Baseline • First Dealer Puck",
            "cursed_seat": f"Seat 2 ({seat_order[1]}) — Small Blind",
            "cursed_detail": "Pre-Season Baseline • First Out-of-Position Blind",
        }

    seat_nets = {i: 0.0 for i in range(6)}
    seat_rebuys = {i: 0 for i in range(6)}
    for idx, p in enumerate(seat_order[:6]):
        p_df = ledger[ledger["Player"] == p]
        seat_nets[idx] = round(float(p_df["Net"].sum()), 2)
        seat_rebuys[idx] = int(p_df["Rebuys"].sum())

    hot_idx = max(seat_nets.items(), key=lambda x: (x[1], -seat_rebuys[x[0]]))[0]
    cursed_idx = min(seat_nets.items(), key=lambda x: (x[1], -seat_rebuys[x[0]]))[0]

    return {
        "hot_seat": f"Seat {hot_idx + 1} ({seat_order[hot_idx]})",
        "hot_detail": f"Cumulative Net {fmt_signed_usd(seat_nets[hot_idx])} • {seat_rebuys[hot_idx]} Rebuys",
        "cursed_seat": f"Seat {cursed_idx + 1} ({seat_order[cursed_idx]})",
        "cursed_detail": f"Cumulative Net {fmt_signed_usd(seat_nets[cursed_idx])} • {seat_rebuys[cursed_idx]} Rebuys",
    }


def run_monte_carlo_title_sim(stats_df: pd.DataFrame, rem_games: int, trials: int = 5000) -> pd.DataFrame:
    players = stats_df["Player"].tolist()
    if stats_df["_games_num"].sum() == 0:
        return pd.DataFrame([
            {"Player": p, "Title Win %": 16.7, "Top 2 Finish %": 33.3, "Wooden Spoon (6th) %": 16.7}
            for p in players
        ])

    rng = random.Random(42)
    cur_br = dict(zip(stats_df["Player"], stats_df["_bankroll_num"]))
    cur_games = dict(zip(stats_df["Player"], stats_df["_games_num"]))
    cur_best = dict(zip(stats_df["Player"], stats_df["_best_num"]))
    cur_reb = dict(zip(stats_df["Player"], stats_df["_rebuys_num"]))
    means = dict(zip(stats_df["Player"], stats_df["Avg Net ($)"]))
    sds = {p: max(float(s), 8.5) for p, s in zip(stats_df["Player"], stats_df["_std_num"])}

    wins = {p: 0 for p in players}
    top2 = {p: 0 for p in players}
    spoon = {p: 0 for p in players}

    for _ in range(trials):
        sim_br = cur_br.copy()
        sim_g = cur_games.copy()
        sim_b = cur_best.copy()

        for _g in range(rem_games):
            raw_draws = {p: rng.gauss(means[p], sds[p]) for p in players}
            mean_shift = sum(raw_draws.values()) / len(players)
            for p in players:
                net_g = raw_draws[p] - mean_shift
                sim_br[p] += net_g
                sim_g[p] += 1
                if net_g > sim_b[p]:
                    sim_b[p] = net_g

        all_ranked = sorted(players, key=lambda p: (sim_br[p], sim_b[p], -cur_reb[p]), reverse=True)
        spoon[all_ranked[-1]] += 1

        eligible = [p for p in all_ranked if sim_g[p] >= MIN_ELIGIBLE_GAMES]
        if not eligible:
            eligible = all_ranked
        wins[eligible[0]] += 1
        for p in eligible[:2]:
            top2[p] += 1

    out = []
    for p in players:
        out.append({
            "Player": p,
            "Title Win %": round(wins[p] / trials * 100.0, 1),
            "Top 2 Finish %": round(top2[p] / trials * 100.0, 1),
            "Wooden Spoon (6th) %": round(spoon[p] / trials * 100.0, 1),
        })
    return pd.DataFrame(out).sort_values(by=["Title Win %", "Top 2 Finish %"], ascending=[False, False]).reset_index(drop=True)


def compute_finale_scenarios(stats_df: pd.DataFrame, rem_games: int) -> pd.DataFrame:
    """Evaluates Game 6 standings, 4-of-6 eligibility, tiebreakers, and 6th-place snack duty."""
    leader_br = float(stats_df.iloc[0]["_bankroll_num"])
    rows = []
    for rank_i, r in stats_df.iterrows():
        br = float(r["_bankroll_num"])
        gap_to_first = round(leader_br - br, 2)
        g_played = int(r["_games_num"])
        need_g = max(0, MIN_ELIGIBLE_GAMES - g_played)
        can_qualify = (g_played + rem_games) >= MIN_ELIGIBLE_GAMES

        if rank_i == 6:
            duty_note = "🥄 Current 6th Place (S2 Kickoff Snack Duty)"
        elif rank_i == 1:
            duty_note = "🏆 Current #1 Seed"
        else:
            duty_note = f"${gap_to_first:.2f} behind #1"

        rows.append({
            "Seed": f"#{rank_i}",
            "Player": r["Player"],
            "Effective BR ($)": br,
            "Gap to #1": "$0.00" if rank_i == 1 else f"-${gap_to_first:.2f}",
            "Tiebreaker 1 (Best Night)": f"${r['_best_num']:.2f}",
            "Tiebreaker 2 (Rebuys)": int(r["_rebuys_num"]),
            "Games Needed (4-of-6)": "Clinched (0)" if need_g == 0 else (f"{need_g} of {rem_games}" if can_qualify else "Eliminated"),
            "Finale Outlook": duty_note,
        })
    return pd.DataFrame(rows)


def compute_season_vault(ledger: pd.DataFrame, bounties: dict, bailouts: dict) -> pd.DataFrame:
    """Side-by-side Season 1 vs. Season 2+ archive comparison."""
    s1_stats = compute_deep_player_stats(ledger, bounties, bailouts, season_filter="Season 1")
    s2_df = ledger[ledger["Session"].astype(str).str.startswith("S2")] if not ledger.empty else pd.DataFrame()
    has_s2 = not s2_df.empty

    vault_rows = []
    for p in ROSTER:
        r1 = s1_stats[s1_stats["Player"] == p].iloc[0]
        if has_s2:
            p_s2 = s2_df[s2_df["Player"] == p]
            s2_net = round(float(p_s2["Net"].sum()), 2) if not p_s2.empty else 0.0
            s2_games = len(p_s2)
        else:
            s2_net = 0.0
            s2_games = 0

        vault_rows.append({
            "Player": p,
            "S1 Final BR ($)": r1["Bankroll ($)"],
            "S1 Net P/L ($)": r1["Net P/L ($)"],
            "S1 Peak Elo": r1["Peak Elo"],
            "S1 Bounties": r1["7-2 Bounties"],
            "S2 Games": s2_games,
            "S2 Net P/L ($)": s2_net if has_s2 else "Awaiting S2",
            "Career Net ($)": round(float(r1["Net P/L ($)"]) + s2_net, 2),
        })
    return pd.DataFrame(vault_rows)


def build_imessage_recap(ledger_df: pd.DataFrame, stats_df: pd.DataFrame, venue_df: pd.DataFrame, seat_info: dict) -> str:
    last_session = ledger_df["Session"].iloc[-1]
    last_df = ledger_df[ledger_df["Session"] == last_session].sort_values(by="Net", ascending=False)
    top_winner = last_df.iloc[0]
    biggest_cooler = last_df.iloc[-1]
    host_name = str(last_df["Host"].iloc[0])

    venue_match = venue_df[venue_df["Host"] == host_name]
    venue_title = venue_match.iloc[0]["Venue Persona"] if not venue_match.empty else "Home Felt"

    pr_lines = []
    for rank_i, r in stats_df.iterrows():
        pr_lines.append(
            f"{rank_i}. {r['Player']} ({r['Move']}) — ${r['Bankroll ($)']:.2f} | Elo {r['Elo']} (Pk {r['Peak Elo']}) | {r['Games']}"
        )
    pr_block = "\n".join(pr_lines)

    return (
        f"♠️ {last_session} RECAP ♠️\n"
        f"Venue: {host_name}'s ({venue_title}) | Date: {last_df['Date'].iloc[0]}\n\n"
        f"🏆 Top Earner: {top_winner['Player']} ({fmt_signed_usd(top_winner['Net'])})\n"
        f"🥶 Biggest Cooler: {biggest_cooler['Player']} ({fmt_signed_usd(biggest_cooler['Net'])})\n"
        f"🔥 Hot Seat: {seat_info['hot_seat']} | 💀 Cursed Seat: {seat_info['cursed_seat']}\n\n"
        f"📊 POWER RANKINGS & STANDINGS:\n"
        f"{pr_block}\n\n"
        f"Live HUD & Odds: https://pokerleaguetracker.streamlit.app"
    )
