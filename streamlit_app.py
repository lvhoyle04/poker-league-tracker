import math
import random
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from datetime import datetime
from streamlit_gsheets import GSheetsConnection

try:
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

# ==========================================
# 1. PAGE CONFIG, PWA META & NEON TECH CSS
# ==========================================
st.set_page_config(
    page_title="Season 1 Poker League HUD",
    page_icon="♠️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

PWA_AND_NEON_CSS = """
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Poker HUD">
<meta name="theme-color" content="#070B14">
<style>
    .stApp {
        background: radial-gradient(circle at top right, #0F172A 0%, #070B14 55%, #05080F 100%);
        color: #E2E8F0;
    }
    h1, h2, h3 {
        letter-spacing: 0.03em;
    }
    .neon-title {
        font-size: 1.9rem;
        font-weight: 800;
        background: linear-gradient(90deg, #00F5D4 0%, #38BDF8 50%, #C084FC 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.2rem;
    }
    .neon-sub {
        color: #94A3B8;
        font-size: 0.9rem;
        margin-bottom: 1.0rem;
    }
    .hud-card {
        background: rgba(17, 24, 39, 0.85);
        border: 1px solid rgba(0, 245, 212, 0.28);
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 0 18px rgba(0, 245, 212, 0.08);
        margin-bottom: 10px;
    }
    .hud-card-pink {
        background: rgba(17, 24, 39, 0.85);
        border: 1px solid rgba(244, 114, 182, 0.35);
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 0 18px rgba(244, 114, 182, 0.08);
        margin-bottom: 10px;
    }
    .hud-card-purple {
        background: rgba(24, 20, 48, 0.88);
        border: 1px solid rgba(192, 132, 252, 0.38);
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 0 18px rgba(192, 132, 252, 0.10);
        margin-bottom: 10px;
    }
    .hud-label {
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #94A3B8;
        margin-bottom: 4px;
    }
    .hud-val {
        font-size: 1.42rem;
        font-weight: 700;
        color: #00F5D4;
    }
    .hud-val-pink {
        font-size: 1.42rem;
        font-weight: 700;
        color: #F472B6;
    }
    .hud-val-white {
        font-size: 1.42rem;
        font-weight: 700;
        color: #F8FAFC;
    }
    .chip-box {
        background: rgba(15, 23, 42, 0.9);
        border: 1px solid rgba(56, 189, 248, 0.25);
        border-radius: 12px;
        padding: 12px;
        text-align: center;
    }
    .seat-card {
        background: rgba(15, 23, 42, 0.92);
        border: 1px solid rgba(0, 245, 212, 0.35);
        border-radius: 10px;
        padding: 10px 12px;
        text-align: center;
        margin-bottom: 8px;
    }
    .rsvp-pill {
        background: rgba(15, 23, 42, 0.9);
        border: 1px solid rgba(148, 163, 184, 0.25);
        border-radius: 10px;
        padding: 8px 10px;
        text-align: center;
        font-size: 0.85rem;
    }
    .chat-msg {
        background: rgba(17, 24, 39, 0.9);
        border-left: 3px solid #00F5D4;
        border-radius: 8px;
        padding: 10px 14px;
        margin-bottom: 8px;
    }
    .chat-bounty {
        background: rgba(30, 27, 75, 0.92);
        border-left: 4px solid #F472B6;
        border-radius: 8px;
        padding: 10px 14px;
        margin-bottom: 8px;
    }
    .chat-meta {
        font-size: 0.78rem;
        color: #38BDF8;
        font-weight: 600;
        margin-bottom: 3px;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 6px;
        flex-wrap: wrap;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: #111827;
        border-radius: 8px 8px 0 0;
        border: 1px solid rgba(148, 163, 184, 0.2);
        padding: 8px 13px;
        color: #CBD5E1;
    }
    .stTabs [aria-selected="true"] {
        border-color: #00F5D4 !important;
        color: #00F5D4 !important;
        box-shadow: 0 -2px 12px rgba(0, 245, 212, 0.2);
    }
</style>
"""
st.markdown(PWA_AND_NEON_CSS, unsafe_allow_html=True)

# ==========================================
# 2. CONSTANTS & VECTOR GRAPHICS HELPERS
# ==========================================
ROSTER = ["Lukas", "Brenden", "Wes", "Caleb", "Jackson", "Daniel"]
CHARTER_URL = "https://docs.google.com/document/d/1R8M-vG02UV5Y5ZSwczSabpP0HGThGe4ZSJuEXSGdRGs/edit"
STARTING_BANKROLL = 100.00
BUYIN_AMOUNT = 10.00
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


def render_chip_svg(fill: str, ring: str, text_color: str, label: str, sublabel: str = "") -> str:
    return f"""
    <div class="chip-box">
        <svg width="74" height="74" viewBox="0 0 80 80" xmlns="http://www.w3.org/2000/svg">
            <circle cx="40" cy="40" r="36" fill="{fill}" stroke="{ring}" stroke-width="4" stroke-dasharray="10 6"/>
            <circle cx="40" cy="40" r="25" fill="none" stroke="{ring}" stroke-width="1.5" opacity="0.85"/>
            <text x="40" y="44" text-anchor="middle" fill="{text_color}" font-size="13" font-weight="bold" font-family="sans-serif">{label}</text>
        </svg>
        <div style="font-size:0.82rem; font-weight:700; color:#F8FAFC; margin-top:4px;">{sublabel}</div>
    </div>
    """


def build_starting_hand_matrix_html() -> str:
    ranks = ["A", "K", "Q", "J", "T", "9", "8", "7", "6", "5", "4", "3", "2"]
    premium = {"AA", "KK", "QQ", "JJ", "TT", "AKs", "AQs", "AJs", "KQs", "AKo", "AQo"}
    strong = {"99", "88", "77", "ATs", "KJs", "KTs", "QJs", "QTs", "JTs", "AJo", "KQo"}
    playable = {
        "66", "55", "44", "33", "22", "A9s", "A8s", "A7s", "A6s", "A5s", "A4s", "A3s", "A2s",
        "K9s", "Q9s", "J9s", "T9s", "98s", "87s", "76s", "65s", "54s", "ATo", "KJo", "QJo", "JTo"
    }

    html = '<div style="overflow-x:auto;"><table style="border-collapse:collapse;width:100%;font-family:monospace;font-size:0.78rem;text-align:center;">'
    for r_i, r1 in enumerate(ranks):
        html += "<tr>"
        for c_i, r2 in enumerate(ranks):
            if r_i == c_i:
                hand = f"{r1}{r2}"
            elif r_i < c_i:
                hand = f"{r1}{r2}s"
            else:
                hand = f"{r2}{r1}o"

            if hand == "72o":
                bg, fg, border = "#F472B6", "#05080F", "2px solid #FFFFFF"
            elif hand in premium:
                bg, fg, border = "#00F5D4", "#05080F", "1px solid #0F172A"
            elif hand in strong:
                bg, fg, border = "#0284C7", "#F8FAFC", "1px solid #0F172A"
            elif hand in playable:
                bg, fg, border = "#1E293B", "#38BDF8", "1px solid #0F172A"
            else:
                bg, fg, border = "#0B1120", "#64748B", "1px solid #0F172A"

            html += f'<td style="background:{bg};color:{fg};border:{border};padding:6px 4px;font-weight:700;">{hand}</td>'
        html += "</tr>"
    html += "</table></div>"
    return html


def calculate_side_pots(contributions: dict) -> list:
    """Computes Main Pot and sequential Side Pots from active player wager amounts."""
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


# ==========================================
# 3. GOOGLE SHEETS CONNECTION & ANALYTICS
# ==========================================
conn = st.connection("gsheets", type=GSheetsConnection)


def load_ledger() -> pd.DataFrame:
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


def load_chat() -> pd.DataFrame:
    try:
        df = conn.read(worksheet="Chat", ttl=5)
        if df is None or df.empty:
            return pd.DataFrame(columns=["Timestamp", "Player", "Message"])
        return df.dropna(how="all")
    except Exception:
        return pd.DataFrame(columns=["Timestamp", "Player", "Message"])


def parse_chat_metadata(chat_df: pd.DataFrame):
    """Extracts 7-2 bounties, latest RSVPs, and active Bailouts from Chat tags."""
    bounties = {p: 0 for p in ROSTER}
    rsvps = {p: "Pending" for p in ROSTER}
    bailouts = {p: False for p in ROSTER}

    if chat_df.empty:
        return bounties, rsvps, bailouts

    for _, row in chat_df.iterrows():
        msg = str(row.get("Message", ""))
        sender = str(row.get("Player", ""))
        if "[7-2 BOUNTY]" in msg and sender in bounties:
            bounties[sender] += 1
        elif msg.startswith("[RSVP]") and sender in rsvps:
            if "IN" in msg:
                rsvps[sender] = "🟢 In"
            elif "OUT" in msg:
                rsvps[sender] = "🔴 Out"
            elif "MAYBE" in msg:
                rsvps[sender] = "🟡 Maybe"
        elif "[BAILOUT_GRANTED]" in msg:
            for p in ROSTER:
                if f"Player: {p}" in msg:
                    bailouts[p] = True
        elif "[BAILOUT_CLEARED]" in msg:
            for p in ROSTER:
                if f"Player: {p}" in msg:
                    bailouts[p] = False

    return bounties, rsvps, bailouts


def compute_deep_player_stats(ledger: pd.DataFrame, bounties: dict, bailouts: dict, season_filter: str = "Season 1") -> pd.DataFrame:
    df_filtered = ledger.copy()
    if not df_filtered.empty and season_filter != "All-Time Career":
        # Default Season 1 includes all standard 'Session X' entries unless tagged S2+
        df_filtered = df_filtered[~df_filtered["Session"].astype(str).str.startswith("S2")]

    total_logged_sessions = int(df_filtered["Session"].nunique()) if not df_filtered.empty else 0
    remaining_season_games = max(0, TOTAL_SEASON_GAMES - total_logged_sessions)

    rows = []
    for p in ROSTER:
        p_df = df_filtered[df_filtered["Player"] == p].copy() if not df_filtered.empty else pd.DataFrame()
        games_played = len(p_df)
        total_buyins = float(p_df["BuyIn_Total"].sum()) if games_played else 0.0
        total_rebuys = int(p_df["Rebuys"].sum()) if games_played else 0
        net_pl = float(p_df["Net"].sum()) if games_played else 0.0

        has_bailout = bailouts.get(p, False)
        loan_injection = BAILOUT_AMOUNT if has_bailout else 0.0
        raw_bankroll = STARTING_BANKROLL + loan_injection + net_pl
        # Apply -25% penalty if bailout is active (per charter)
        effective_bankroll = round(raw_bankroll * (1.0 - BAILOUT_PENALTY_RATE), 2) if has_bailout else round(raw_bankroll, 2)

        roi = (net_pl / total_buyins * 100.0) if total_buyins > 0 else 0.0
        hourly_rate = (net_pl / (games_played * SESSION_HOURS)) if games_played > 0 else 0.0
        win_sessions = int((p_df["Net"] > 0).sum()) if games_played else 0
        win_pct = (win_sessions / games_played * 100.0) if games_played > 0 else 0.0
        best_night = float(p_df["Net"].max()) if games_played else 0.0
        worst_night = float(p_df["Net"].min()) if games_played else 0.0
        avg_net = float(p_df["Net"].mean()) if games_played else 0.0
        std_dev = float(p_df["Net"].std(ddof=0)) if games_played > 1 else 0.0

        # Deep Analytics: Risk-Adjusted Sharpe-like Ratio, Profit Factor & Max Drawdown
        sharpe_score = (avg_net / std_dev) if std_dev > 0.01 else (avg_net / 10.0 if games_played > 0 else 0.0)
        gross_wins = float(p_df[p_df["Net"] > 0]["Net"].sum()) if games_played else 0.0
        gross_losses = abs(float(p_df[p_df["Net"] < 0]["Net"].sum())) if games_played else 0.0
        profit_factor = round(gross_wins / gross_losses, 2) if gross_losses > 0 else (99.0 if gross_wins > 0 else 0.0)

        # Peak-to-trough max drawdown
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

        # Rebuy survival rate (% of sessions without needing a rebuy)
        clean_sessions = int((p_df["Rebuys"] == 0).sum()) if games_played else 0
        survival_pct = (clean_sessions / games_played * 100.0) if games_played > 0 else 100.0

        # Consecutive win streak
        streak = 0
        if games_played > 0:
            for val in reversed(p_df["Net"].tolist()):
                if val > 0:
                    streak += 1
                else:
                    break

        # Eligibility & Solvency status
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
            "Games": f"{games_played}/{TOTAL_SEASON_GAMES}",
            "ROI (%)": round(roi, 1),
            "$/Hr": round(hourly_rate, 2),
            "Win %": round(win_pct, 0),
            "Profit Factor": profit_factor,
            "Sharpe": round(sharpe_score, 2),
            "Max DD ($)": round(max_dd, 2),
            "Survival %": round(survival_pct, 0),
            "Best Night ($)": round(best_night, 2),
            "Worst Night ($)": round(worst_night, 2),
            "Volatility (σ)": round(std_dev, 2),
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
        })

    stats_df = pd.DataFrame(rows)
    stats_df = stats_df.sort_values(
        by=["_bankroll_num", "_best_num", "_rebuys_num"],
        ascending=[False, False, True],
    ).reset_index(drop=True)
    stats_df.index = stats_df.index + 1
    stats_df.index.name = "Rank"

    # Dynamic Badges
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


# ==========================================
# 4. PIN AUTHENTICATION GATE
# ==========================================
if "authenticated_user" not in st.session_state:
    st.session_state.authenticated_user = None
    st.session_state.is_admin = False

if not st.session_state.authenticated_user:
    st.markdown('<div class="neon-title">♠️ SEASON 1 POKER LEAGUE HUD</div>', unsafe_allow_html=True)
    st.markdown('<div class="neon-sub">Virtual Bankroll Ledger • Live Blind Clock • Deep Analytics & Equity Engine</div>', unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1.3, 1])
    with col2:
        st.markdown('<div class="hud-card"><div class="hud-label">PLAYER TERMINAL LOGIN</div><div style="color:#E2E8F0;font-size:0.95rem;">Select your seat and enter your 4-digit PIN.</div></div>', unsafe_allow_html=True)
        selected_player = st.selectbox("Player", ROSTER)
        pin_input = st.text_input("4-Digit PIN", type="password", max_chars=4)
        if st.button("Unlock Terminal", use_container_width=True, type="primary"):
            players_cfg = st.secrets.get("players", {})
            player_record = players_cfg.get(selected_player, {})
            if str(pin_input) == str(player_record.get("pin", "")):
                st.session_state.authenticated_user = selected_player
                st.session_state.is_admin = bool(player_record.get("is_admin", False))
                st.rerun()
            else:
                st.error("Invalid PIN. Check with Commissioner Lukas.")
    st.stop()

# ==========================================
# 5. MAIN HUD HEADER & DATA LOAD
# ==========================================
user = st.session_state.authenticated_user
is_admin = st.session_state.is_admin

ledger_df = load_ledger()
chat_df = load_chat()
bounty_map, rsvp_map, bailout_map = parse_chat_metadata(chat_df)

top_l, top_s, top_m, top_r = st.columns([3.0, 1.3, 1.1, 0.9])
with top_s:
    season_view = st.selectbox("View", ["Season 1", "All-Time Career"], label_visibility="collapsed")

stats_df = compute_deep_player_stats(ledger_df, bounty_map, bailout_map, season_view)
chip_leader = stats_df.iloc[0]["Player"] if not stats_df.empty else "Lukas"
user_row = stats_df[stats_df["Player"] == user].iloc[0]
user_rank = int(stats_df[stats_df["Player"] == user].index[0])

with top_l:
    crown = " 👑" if user == chip_leader and not ledger_df.empty else ""
    role_tag = "COMMISSIONER" if is_admin else "CHARTER PLAYER"
    st.markdown('<div class="neon-title">♠️ SEASON 1 POKER HUD</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="neon-sub">Logged in as <b>{user}{crown}</b> • <span style="color:#00F5D4;">{role_tag}</span> • Badges: {user_row["Badges"]}</div>', unsafe_allow_html=True)
with top_m:
    st.link_button("📜 Charter", CHARTER_URL, use_container_width=True)
with top_r:
    if st.button("Log Out", use_container_width=True):
        st.session_state.authenticated_user = None
        st.session_state.is_admin = False
        st.rerun()

# Top KPI Strip
k1, k2, k3, k4 = st.columns(4)
with k1:
    br_sub = f" (Raw: ${user_row['Raw BR ($)']:.2f})" if user_row["_bailout"] else ""
    st.markdown(f'<div class="hud-card"><div class="hud-label">Effective Bankroll{br_sub}</div><div class="hud-val">${user_row["Bankroll ($)"]:.2f}</div></div>', unsafe_allow_html=True)
with k2:
    net_val = user_row["Net P/L ($)"]
    net_prefix = "+" if net_val > 0 else ""
    card_cls = "hud-card" if net_val >= 0 else "hud-card-pink"
    val_cls = "hud-val" if net_val >= 0 else "hud-val-pink"
    st.markdown(f'<div class="{card_cls}"><div class="hud-label">Season Net P/L</div><div class="{val_cls}">{net_prefix}${net_val:.2f}</div></div>', unsafe_allow_html=True)
with k3:
    st.markdown(f'<div class="hud-card"><div class="hud-label">Current Rank</div><div class="hud-val-white">#{user_rank} of 6</div></div>', unsafe_allow_html=True)
with k4:
    st.markdown(f'<div class="hud-card"><div class="hud-label">Trophy Eligibility</div><div class="hud-val-white">{user_row["Games"]} ({user_row["Eligibility"]})</div></div>', unsafe_allow_html=True)

# Next Game RSVP Quorum Bar
with st.expander("📅 Next Game RSVP & Quorum Check-In", expanded=False):
    r_cols = st.columns(6)
    for idx, p in enumerate(ROSTER):
        with r_cols[idx]:
            st.markdown(f'<div class="rsvp-pill"><b>{p}</b><br>{rsvp_map.get(p, "Pending")}</div>', unsafe_allow_html=True)
    b_in, b_maybe, b_out = st.columns(3)
    if b_in.button("✅ Check In: I'm IN", use_container_width=True, type="primary"):
        new_r = pd.DataFrame([{"Timestamp": datetime.now().strftime("%Y-%m-%d %I:%M %p"), "Player": user, "Message": "[RSVP] 🟢 IN for next session"}])
        conn.update(worksheet="Chat", data=pd.concat([chat_df, new_r], ignore_index=True))
        st.rerun()
    if b_maybe.button("🟡 Check In: MAYBE", use_container_width=True):
        new_r = pd.DataFrame([{"Timestamp": datetime.now().strftime("%Y-%m-%d %I:%M %p"), "Player": user, "Message": "[RSVP] 🟡 MAYBE for next session"}])
        conn.update(worksheet="Chat", data=pd.concat([chat_df, new_r], ignore_index=True))
        st.rerun()
    if b_out.button("🔴 Check In: OUT", use_container_width=True):
        new_r = pd.DataFrame([{"Timestamp": datetime.now().strftime("%Y-%m-%d %I:%M %p"), "Player": user, "Message": "[RSVP] 🔴 OUT for next session"}])
        conn.update(worksheet="Chat", data=pd.concat([chat_df, new_r], ignore_index=True))
        st.rerun()

# ==========================================
# 6. NAVIGATION TABS
# ==========================================
tab_names = [
    "📊 Leaderboard & Deep Analytics",
    "⏱️ Live Table Tools",
    "🔍 Scouting & What-If",
    "🧮 Hold'em Odds & Ranges",
    "🪙 Chips, Decks & Rules",
    "💬 League Chat",
]
if is_admin:
    tab_names.append("🛡️ Commissioner Audit")

tabs = st.tabs(tab_names)

# ------------------------------------------
# TAB 1: LEADERBOARD & DEEP ANALYTICS
# ------------------------------------------
with tabs[0]:
    st.subheader(f"{season_view} Standings & Deep Analytics")
    display_cols = [
        "Player", "Badges", "Bankroll ($)", "Net P/L ($)", "Games",
        "ROI (%)", "$/Hr", "Win %", "Profit Factor", "Sharpe",
        "Max DD ($)", "Survival %", "Best Night ($)", "Volatility (σ)",
        "Rebuys", "7-2 Bounties", "Eligibility"
    ]
    st.dataframe(stats_df[display_cols], use_container_width=True)

    # Season Superlatives & Awards Race Live Tracker
    st.markdown("#### 🏆 Live Season Awards & Superlatives Race")
    aw1, aw2, aw3, aw4 = st.columns(4)
    golden_72 = stats_df.sort_values(by=["7-2 Bounties", "_bankroll_num"], ascending=[False, False]).iloc[0]
    eligible_std = stats_df[stats_df["_games_num"] > 1]
    brick_wall = eligible_std.sort_values(by=["_std_num", "_bankroll_num"], ascending=[True, False]).iloc[0] if not eligible_std.empty else stats_df.iloc[0]
    action_man = stats_df.sort_values(by=["_rebuys_num", "_std_num", "_best_num"], ascending=[False, False, False]).iloc[0]
    wooden_spoon = stats_df.iloc[-1]

    with aw1:
        st.markdown(f'<div class="hud-card"><div class="hud-label">🎯 The Golden 7-2</div><div class="hud-val">{golden_72["Player"]}</div><div style="font-size:0.8rem;color:#94A3B8;">{golden_72["7-2 Bounties"]} Bounties Won</div></div>', unsafe_allow_html=True)
    with aw2:
        st.markdown(f'<div class="hud-card"><div class="hud-label">🧱 The Brick Wall</div><div class="hud-val">{brick_wall["Player"]}</div><div style="font-size:0.8rem;color:#94A3B8;">Lowest Volatility (σ: ${brick_wall["Volatility (σ)"]:.2f})</div></div>', unsafe_allow_html=True)
    with aw3:
        st.markdown(f'<div class="hud-card-purple"><div class="hud-label">🎢 The Action Man</div><div class="hud-val-white">{action_man["Player"]}</div><div style="font-size:0.8rem;color:#94A3B8;">{action_man["Rebuys"]} Rebuys • σ: ${action_man["Volatility (σ)"]:.2f}</div></div>', unsafe_allow_html=True)
    with aw4:
        st.markdown(f'<div class="hud-card-pink"><div class="hud-label">🥄 Wooden Spoon (6th)</div><div class="hud-val-pink">{wooden_spoon["Player"]}</div><div style="font-size:0.8rem;color:#94A3B8;">S2 Kickoff Snack Duty (${wooden_spoon["Bankroll ($)"]:.2f})</div></div>', unsafe_allow_html=True)

    st.markdown("#### Bankroll Progression Across Sessions")
    if ledger_df.empty:
        st.info("No sessions logged yet. All 6 players start at $100.00 virtual bankroll prior to Game 1.")
    else:
        sessions_ordered = list(dict.fromkeys(ledger_df["Session"].tolist()))
        prog_records = []
        for p in ROSTER:
            running = STARTING_BANKROLL
            prog_records.append({"Player": p, "Stage": "Start ($100)", "Bankroll": running})
            p_rows = ledger_df[ledger_df["Player"] == p]
            for s in sessions_ordered:
                s_net = p_rows[p_rows["Session"] == s]["Net"].sum()
                running += float(s_net)
                short_label = s.split("•")[0].strip()
                prog_records.append({"Player": p, "Stage": short_label, "Bankroll": round(running, 2)})

        prog_df = pd.DataFrame(prog_records)
        if HAS_PLOTLY:
            neon_palette = ["#00F5D4", "#F472B6", "#38BDF8", "#A78BFA", "#FBBF24", "#34D399"]
            fig = go.Figure()
            for idx, p in enumerate(ROSTER):
                sub = prog_df[prog_df["Player"] == p]
                fig.add_trace(go.Scatter(
                    x=sub["Stage"],
                    y=sub["Bankroll"],
                    mode="lines+markers",
                    name=p,
                    line=dict(color=neon_palette[idx % len(neon_palette)], width=3),
                    marker=dict(size=8),
                ))
            fig.add_hline(y=100.0, line_dash="dash", line_color="#64748B", annotation_text="Starting $100")
            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(17,24,39,0.65)",
                font=dict(color="#E2E8F0"),
                yaxis_title="Virtual Bankroll ($)",
                xaxis_title="Session",
                height=380,
                margin=dict(l=20, r=20, t=20, b=20),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.line_chart(prog_df.pivot(index="Stage", columns="Player", values="Bankroll"))

        with st.expander("View Full Session Ledger History"):
            st.dataframe(ledger_df, use_container_width=True, hide_index=True)

# ------------------------------------------
# TAB 2: LIVE TABLE TOOLS (CLOCK, SIDE POTS, SEATS, 7-2)
# ------------------------------------------
with tabs[1]:
    t_col1, t_col2 = st.columns([1.2, 1])

    with t_col1:
        st.subheader("⏱️ 3-Hour Blind & Bomb-Pot Clock")
        components.html(
            """
            <style>
                @keyframes pulseFlash {
                    0% { box-shadow: 0 0 10px #00F5D4; border-color: #00F5D4; }
                    50% { box-shadow: 0 0 42px #F472B6; border-color: #F472B6; }
                    100% { box-shadow: 0 0 10px #00F5D4; border-color: #00F5D4; }
                }
                .flash-active { animation: pulseFlash 0.9s infinite; }
            </style>
            <div id="clock-shell" style="background:linear-gradient(135deg,#0F172A,#1E293B);border:2px solid #00F5D4;border-radius:16px;padding:18px;text-align:center;font-family:sans-serif;box-shadow:0 0 24px rgba(0,245,212,0.16);color:#E2E8F0;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
                    <span id="lvl-banner" style="font-size:0.80rem;font-weight:700;color:#38BDF8;letter-spacing:0.07em;text-transform:uppercase;">LEVEL 1 • HOUR 1 (100 BB DEEP)</span>
                    <button id="mute-btn" onclick="toggleMute()" style="background:#0F172A;color:#00F5D4;border:1px solid #38BDF8;border-radius:6px;padding:3px 8px;font-size:0.75rem;cursor:pointer;">🔊 Sound On</button>
                </div>
                <div id="clock-display" style="font-size:3.1rem;font-weight:900;font-family:monospace;color:#00F5D4;letter-spacing:0.06em;margin:6px 0;">03:00:00</div>
                <div id="blinds-txt" style="font-size:1.12rem;font-weight:800;color:#F8FAFC;">Blinds: $0.05 / $0.10 (1 Red / 2 Red)</div>
                <div id="rebuy-txt" style="font-size:0.86rem;color:#F472B6;margin-top:6px;">🟢 Rebuy Window Open (90m left)</div>
                <div style="margin-top:14px;display:flex;gap:8px;justify-content:center;">
                    <button onclick="startClock()" style="background:#00F5D4;color:#05080F;border:none;border-radius:8px;padding:8px 16px;font-weight:800;cursor:pointer;">▶️ Start</button>
                    <button onclick="pauseClock()" style="background:#1E293B;color:#E2E8F0;border:1px solid #475569;border-radius:8px;padding:8px 16px;font-weight:700;cursor:pointer;">⏸️ Pause</button>
                    <button onclick="resetClock()" style="background:#1E293B;color:#F472B6;border:1px solid #F472B6;border-radius:8px;padding:8px 16px;font-weight:700;cursor:pointer;">⏹️ Reset</button>
                </div>
            </div>
            <script>
                const TOTAL_SEC = 10800;
                let timerId = null;
                let announced = {};
                let isMuted = localStorage.getItem("poker_clock_muted") === "true";

                function updateMuteBtn() {
                    const btn = document.getElementById("mute-btn");
                    btn.innerText = isMuted ? "🔇 Muted" : "🔊 Sound On";
                }
                function toggleMute() {
                    isMuted = !isMuted;
                    localStorage.setItem("poker_clock_muted", String(isMuted));
                    updateMuteBtn();
                }

                function triggerAlert(key, freq, dur) {
                    if (announced[key]) return;
                    announced[key] = true;
                    const shell = document.getElementById("clock-shell");
                    shell.classList.add("flash-active");
                    setTimeout(() => shell.classList.remove("flash-active"), 6000);
                    if (isMuted) return;
                    try {
                        const ctx = new (window.AudioContext || window.webkitAudioContext)();
                        const osc = ctx.createOscillator();
                        const gain = ctx.createGain();
                        osc.type = "sine";
                        osc.frequency.value = freq;
                        osc.connect(gain);
                        gain.connect(ctx.destination);
                        osc.start();
                        gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + dur);
                        osc.stop(ctx.currentTime + dur);
                    } catch (e) {}
                }

                function getElapsed() {
                    const running = localStorage.getItem("poker_clock_running") === "true";
                    const pausedElapsed = parseFloat(localStorage.getItem("poker_clock_paused_elapsed") || "0");
                    const startTs = parseFloat(localStorage.getItem("poker_clock_start_ts") || "0");
                    if (running && startTs > 0) {
                        return pausedElapsed + (Date.now() - startTs) / 1000.0;
                    }
                    return pausedElapsed;
                }

                function render() {
                    const elapsed = getElapsed();
                    const rem = Math.max(0, TOTAL_SEC - Math.floor(elapsed));
                    const hrs = String(Math.floor(rem / 3600)).padStart(2, "0");
                    const mins = String(Math.floor((rem % 3600) / 60)).padStart(2, "0");
                    const secs = String(rem % 60).padStart(2, "0");
                    document.getElementById("clock-display").innerText = `${hrs}:${mins}:${secs}`;

                    const elapsedMins = elapsed / 60.0;
                    const banner = document.getElementById("lvl-banner");
                    const blinds = document.getElementById("blinds-txt");
                    const rebuy = document.getElementById("rebuy-txt");

                    if (rem === 0) {
                        banner.innerText = "🚨 HARD STOP — FINISH HAND + 1 FULL ORBIT";
                        banner.style.color = "#F472B6";
                        blinds.innerText = "Blinds: $0.25 / $0.50 (Final Orbit)";
                        rebuy.innerText = "🔒 Rebuys Closed";
                        triggerAlert("end", 660, 0.8);
                    } else if (elapsedMins < 60) {
                        banner.innerText = "LEVEL 1 • HOUR 1 (100 BB DEEP)";
                        banner.style.color = "#38BDF8";
                        blinds.innerText = "Blinds: $0.05 / $0.10 (1 Red / 2 Red)";
                        rebuy.innerText = `🟢 Rebuy Window Open (${Math.ceil(90 - elapsedMins)}m left)`;
                    } else if (elapsedMins < 120) {
                        banner.innerText = "LEVEL 2 • HOUR 2 (💣 $0.25 BOMB POT AT START)";
                        banner.style.color = "#00F5D4";
                        blinds.innerText = "Blinds: $0.10 / $0.20 (2 Red / 4 Red)";
                        triggerAlert("h2", 880, 0.6);
                        if (elapsedMins < 90) {
                            rebuy.innerText = `🟢 Rebuy Window Open (${Math.ceil(90 - elapsedMins)}m left)`;
                        } else {
                            rebuy.innerText = "🔒 Rebuy Window Closed (90m Passed)";
                            triggerAlert("rebuy", 520, 0.5);
                        }
                    } else {
                        banner.innerText = "LEVEL 3 • HOUR 3 (💣 $0.25 BOMB POT + COLOR UP REDS)";
                        banner.style.color = "#C084FC";
                        blinds.innerText = "Blinds: $0.25 / $0.50 (1 Blue / 2 Blue)";
                        rebuy.innerText = "🔒 Rebuy Window Closed";
                        triggerAlert("h3", 880, 0.6);
                    }
                }

                function startClock() {
                    if (localStorage.getItem("poker_clock_running") !== "true") {
                        localStorage.setItem("poker_clock_running", "true");
                        localStorage.setItem("poker_clock_start_ts", String(Date.now()));
                    }
                    if (!timerId) timerId = setInterval(render, 250);
                    render();
                }

                function pauseClock() {
                    if (localStorage.getItem("poker_clock_running") === "true") {
                        localStorage.setItem("poker_clock_paused_elapsed", String(getElapsed()));
                        localStorage.setItem("poker_clock_running", "false");
                        localStorage.removeItem("poker_clock_start_ts");
                    }
                    render();
                }

                function resetClock() {
                    localStorage.setItem("poker_clock_running", "false");
                    localStorage.setItem("poker_clock_paused_elapsed", "0");
                    localStorage.removeItem("poker_clock_start_ts");
                    announced = {};
                    render();
                }

                updateMuteBtn();
                if (localStorage.getItem("poker_clock_running") === "true") {
                    timerId = setInterval(render, 250);
                }
                render();
            </script>
            """,
            height=250,
        )

        st.markdown("---")
        st.subheader("⚖️ Multi-Way All-In Side-Pot Calculator")
        st.caption("Enter each player's total wager in the hand ($0.00 if folded pre-all-in) to split Main & Side Pots cleanly.")
        sp_cols = st.columns(3)
        wagers = {}
        for idx, p in enumerate(ROSTER):
            with sp_cols[idx % 3]:
                wagers[p] = st.number_input(f"{p} ($)", min_value=0.0, max_value=100.0, value=0.0, step=0.25, format="%.2f", key=f"sp_{p}")
        pots_result = calculate_side_pots(wagers)
        if pots_result:
            st.dataframe(pd.DataFrame(pots_result), use_container_width=True, hide_index=True)

        st.markdown("---")
        st.subheader("🎯 Live 7-2 Bounty & Highlight Logger")
        hl_type = st.selectbox("Event Type", ["7-2 Offsuit Bounty Win ($0.25/player)", "Monster Hand / Cooler Highlight"])
        hl_note = st.text_input("Quick Details", placeholder="e.g., Shoved 7♠2♦ on the river and got folds!")
        if st.button("Post Highlight to League Feed", use_container_width=True):
            prefix = "[7-2 BOUNTY] 🎯" if hl_type.startswith("7-2") else "[HIGHLIGHT] 🔥"
            detail = hl_note.strip() if hl_note.strip() else "Took down the pot with the 7-2 hammer!"
            existing_chat = load_chat()
            new_row = pd.DataFrame([{
                "Timestamp": datetime.now().strftime("%Y-%m-%d %I:%M %p"),
                "Player": user,
                "Message": f"{prefix} {detail}",
            }])
            conn.update(worksheet="Chat", data=pd.concat([existing_chat, new_row], ignore_index=True))
            st.success("Logged to Leaderboard & League Chat!")
            st.rerun()

    with t_col2:
        st.subheader("🎲 Table Seat & Host Draw")
        if "seat_order" not in st.session_state:
            st.session_state.seat_order = ROSTER.copy()
        if "host_order" not in st.session_state:
            st.session_state.host_order = ROSTER.copy()

        if st.button("Shuffle Starting Table Seats (1–6)", use_container_width=True):
            shuffled = ROSTER.copy()
            random.shuffle(shuffled)
            st.session_state.seat_order = shuffled

        s_cols = st.columns(2)
        for idx, player_name in enumerate(st.session_state.seat_order):
            btn_tag = " (DEALER)" if idx == 0 else (" (SB)" if idx == 1 else (" (BB)" if idx == 2 else ""))
            with s_cols[idx % 2]:
                st.markdown(f"""
                <div class="seat-card">
                    <div style="font-size:0.72rem;color:#38BDF8;font-weight:700;">SEAT {idx + 1}{btn_tag}</div>
                    <div style="font-size:1.05rem;font-weight:800;color:#F8FAFC;">{player_name}</div>
                </div>
                """, unsafe_allow_html=True)

        st.markdown("---")
        if st.button("Draw Season 1 Hosting Order (Games 1–6)", use_container_width=True):
            h_shuffled = ROSTER.copy()
            random.shuffle(h_shuffled)
            st.session_state.host_order = h_shuffled

        host_df = pd.DataFrame([
            {"Session": f"Game {i+1}", "Designated Host": h_name}
            for i, h_name in enumerate(st.session_state.host_order)
        ])
        st.dataframe(host_df, use_container_width=True, hide_index=True)

# ------------------------------------------
# TAB 3: SCOUTING, PLAYER CARDS & WHAT-IF
# ------------------------------------------
with tabs[2]:
    st.subheader("🪪 Player Scouting Profile Card")
    scout_player = st.selectbox("Select Player to Scout", ROSTER, index=ROSTER.index(user))
    s_row = stats_df[stats_df["Player"] == scout_player].iloc[0]
    s_rank = int(stats_df[stats_df["Player"] == scout_player].index[0])

    sc_c1, sc_c2, sc_c3, sc_c4 = st.columns(4)
    sc_c1.markdown(f'<div class="hud-card"><div class="hud-label">Rank & Bankroll</div><div class="hud-val">#{s_rank} • ${s_row["Bankroll ($)"]:.2f}</div></div>', unsafe_allow_html=True)
    sc_c2.markdown(f'<div class="hud-card"><div class="hud-label">ROI & Hourly</div><div class="hud-val">{s_row["ROI (%)"]:.1f}% • ${s_row["$/Hr"]:.2f}/hr</div></div>', unsafe_allow_html=True)
    sc_c3.markdown(f'<div class="hud-card"><div class="hud-label">Profit Factor & Sharpe</div><div class="hud-val-white">{s_row["Profit Factor"]}x • {s_row["Sharpe"]}</div></div>', unsafe_allow_html=True)
    sc_c4.markdown(f'<div class="hud-card-pink"><div class="hud-label">Max Drawdown & Survival</div><div class="hud-val-pink">-${s_row["Max DD ($)"]:.2f} • {s_row["Survival (%)" if "Survival (%)" in s_row else "Survival %"]:.0f}%</div></div>', unsafe_allow_html=True)

    st.markdown("---")
    st.subheader("🔮 Championship 'What-If' Scenario Simulator")
    st.caption("Simulate the next session's net results to see how bankrolls, rankings, and 4-of-6 trophy eligibility shift.")

    sim_cols = st.columns(6)
    sim_deltas = {}
    for idx, p in enumerate(ROSTER):
        with sim_cols[idx]:
            sim_deltas[p] = st.number_input(f"{p} Net ($)", min_value=-50.0, max_value=150.0, value=0.0, step=2.50, key=f"sim_{p}")

    sim_sum = round(sum(sim_deltas.values()), 2)
    if abs(sim_sum) > 0.01:
        st.warning(f"Note: Simulated session sum is ${sim_sum:+.2f} (real sessions are zero-sum $0.00).")

    sim_rows = []
    for _, r in stats_df.iterrows():
        p = r["Player"]
        new_br = round(r["_bankroll_num"] + sim_deltas[p], 2)
        new_games = r["_games_num"] + (1 if sim_deltas[p] != 0 else 0)
        new_best = max(r["_best_num"], sim_deltas[p])
        sim_rows.append({
            "Player": p,
            "Current BR": f"${r['_bankroll_num']:.2f}",
            "Simulated BR": new_br,
            "Sim Games": f"{new_games}/{TOTAL_SEASON_GAMES}",
            "Trophy Eligible?": "✅ Yes" if new_games >= MIN_ELIGIBLE_GAMES else f"⏳ Need {MIN_ELIGIBLE_GAMES - new_games}",
            "_best": new_best,
            "_reb": r["_rebuys_num"],
        })
    sim_df = pd.DataFrame(sim_rows).sort_values(by=["Simulated BR", "_best", "_reb"], ascending=[False, False, True]).reset_index(drop=True)
    sim_df.index = sim_df.index + 1
    sim_df.index.name = "Proj. Rank"
    st.dataframe(sim_df[["Player", "Current BR", "Simulated BR", "Sim Games", "Trophy Eligible?"]], use_container_width=True)

    st.markdown("---")
    sc1, sc2 = st.columns(2)
    with sc1:
        st.markdown("#### 🏠 Host vs. Away Performance Split")
        if ledger_df.empty:
            st.info("Host vs. Away splits will populate after Game 1.")
        else:
            split_rows = []
            for p in ROSTER:
                p_all = ledger_df[ledger_df["Player"] == p]
                p_host = p_all[p_all["Host"] == p]
                p_away = p_all[p_all["Host"] != p]
                split_rows.append({
                    "Player": p,
                    "Host Games": len(p_host),
                    "Host Avg Net": f"${p_host['Net'].mean():.2f}" if len(p_host) else "—",
                    "Away Games": len(p_away),
                    "Away Avg Net": f"${p_away['Net'].mean():.2f}" if len(p_away) else "—",
                })
            st.dataframe(pd.DataFrame(split_rows), use_container_width=True, hide_index=True)

    with sc2:
        st.markdown("#### ⚔️ Head-to-Head Matchup Comparator")
        h1, h2 = st.columns(2)
        p_a = h1.selectbox("Player A", ROSTER, index=0)
        p_b = h2.selectbox("Player B", ROSTER, index=1)
        if ledger_df.empty or p_a == p_b:
            st.info("Select two distinct players after Game 1 to compare shared sessions.")
        else:
            shared = set(ledger_df[ledger_df["Player"] == p_a]["Session"]).intersection(
                set(ledger_df[ledger_df["Player"] == p_b]["Session"])
            )
            if not shared:
                st.info("No shared sessions logged yet.")
            else:
                a_wins, b_wins, ties = 0, 0, 0
                net_diff = 0.0
                for s in shared:
                    na = float(ledger_df[(ledger_df["Session"] == s) & (ledger_df["Player"] == p_a)]["Net"].sum())
                    nb = float(ledger_df[(ledger_df["Session"] == s) & (ledger_df["Player"] == p_b)]["Net"].sum())
                    net_diff += (na - nb)
                    if na > nb:
                        a_wins += 1
                    elif nb > na:
                        b_wins += 1
                    else:
                        ties += 1
                st.markdown(f"""
                <div class="hud-card">
                    <div class="hud-label">SHARED SESSIONS: {len(shared)}</div>
                    <div style="font-size:1.1rem;font-weight:700;color:#F8FAFC;">{p_a} ({a_wins}W) vs. {p_b} ({b_wins}W) • {ties} Ties</div>
                    <div style="font-size:0.92rem;color:#00F5D4;margin-top:4px;">Cumulative Net Edge ({p_a} vs {p_b}): ${net_diff:+.2f}</div>
                </div>
                """, unsafe_allow_html=True)

# ------------------------------------------
# TAB 4: 7-CARD HOLD'EM ODDS & 13x13 RANGES
# ------------------------------------------
with tabs[3]:
    st.subheader("Interactive Outs & Pot-Odds Calculator")
    c_left, c_right = st.columns([1.1, 1])

    with c_left:
        street = st.radio("Current Street", ["Flop (2 cards to come)", "Turn (1 card to come)"], horizontal=True)
        outs = st.slider("Number of Outs", min_value=1, max_value=20, value=9)
        pot_size = st.number_input("Current Pot Size ($)", min_value=0.05, value=2.50, step=0.25, format="%.2f")
        call_amt = st.number_input("Bet Amount to Call ($)", min_value=0.05, value=0.75, step=0.25, format="%.2f")

    with c_right:
        if street.startswith("Flop"):
            unseen = 47
            miss_prob = ((unseen - outs) / unseen) * ((unseen - 1 - outs) / (unseen - 1))
            hit_pct = (1.0 - miss_prob) * 100.0
            note = f"Rule of 4 shortcut: ~{outs * 4}% (Exact Flop→River: {hit_pct:.1f}%)"
        else:
            unseen = 46
            hit_pct = (outs / unseen) * 100.0
            note = f"Rule of 2 shortcut: ~{outs * 2}% (Exact Turn→River: {hit_pct:.1f}%)"

        req_equity = (call_amt / (pot_size + call_amt)) * 100.0
        pot_odds_ratio = pot_size / call_amt
        is_plus_ev = hit_pct >= req_equity
        v_color = "#00F5D4" if is_plus_ev else "#F472B6"
        v_text = "+EV CALL (Mathematically Profitable)" if is_plus_ev else "-EV FOLD (Insufficient Pot Odds)"

        st.markdown(f"""
        <div class="hud-card" style="border-color:{v_color};">
            <div class="hud-label">EQUITY VS. POT ODDS VERDICT</div>
            <div style="font-size:1.2rem;font-weight:800;color:{v_color};margin-bottom:8px;">{v_text}</div>
            <div style="font-size:0.95rem;color:#E2E8F0;">
                • <b>Your Hand Equity:</b> {hit_pct:.1f}%<br>
                • <b>Required Equity to Call:</b> {req_equity:.1f}% ({pot_odds_ratio:.1f} : 1 pot odds)<br>
                • <b>Quick Table Math:</b> {note}
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("#### 6-Max Starting Hand Matrix (s = Suited, o = Offsuit)")
    st.caption("Cyan = Premium Open/3-Bet • Blue = Strong Open/Call • Slate = Playable/Position • Pink = 7-2 Offsuit ($0.25/player Bounty Hand)")
    st.markdown(build_starting_hand_matrix_html(), unsafe_allow_html=True)

    st.markdown("---")
    col_t1, col_t2 = st.columns(2)
    with col_t1:
        st.markdown("#### Common Hold'em Draw Cheat Sheet")
        draws_df = pd.DataFrame([
            {"Draw Type": "Flush Draw", "Outs": 9, "Flop → River": "35.0%", "Turn → River": "19.6%"},
            {"Draw Type": "Open-Ended Straight", "Outs": 8, "Flop → River": "31.5%", "Turn → River": "17.4%"},
            {"Draw Type": "Two Overcards", "Outs": 6, "Flop → River": "24.1%", "Turn → River": "13.0%"},
            {"Draw Type": "Gutshot (Inside) Straight", "Outs": 4, "Flop → River": "16.5%", "Turn → River": "8.7%"},
            {"Draw Type": "Pocket Pair → Set", "Outs": 2, "Flop → River": "8.4%", "Turn → River": "4.3%"},
            {"Draw Type": "Set → Full House / Quads", "Outs": "7 / 10", "Flop → River": "27.8%", "Turn → River": "21.7%"},
        ])
        st.dataframe(draws_df, use_container_width=True, hide_index=True)

    with col_t2:
        st.markdown("#### Official 7-Card Hand Rankings & River Probabilities")
        rankings_df = pd.DataFrame([
            {"Rank": "1. Royal Flush", "7-Card Combos": "4,324", "River Prob.": "0.0032%"},
            {"Rank": "2. Straight Flush", "7-Card Combos": "37,260", "River Prob.": "0.0279%"},
            {"Rank": "3. Four of a Kind", "7-Card Combos": "224,848", "River Prob.": "0.168%"},
            {"Rank": "4. Full House", "7-Card Combos": "3,473,184", "River Prob.": "2.60%"},
            {"Rank": "5. Flush", "7-Card Combos": "4,047,644", "River Prob.": "3.03%"},
            {"Rank": "6. Straight", "7-Card Combos": "6,180,020", "River Prob.": "4.62%"},
            {"Rank": "7. Three of a Kind", "7-Card Combos": "6,461,620", "River Prob.": "4.83%"},
            {"Rank": "8. Two Pair", "7-Card Combos": "31,433,400", "River Prob.": "23.5%"},
            {"Rank": "9. One Pair", "7-Card Combos": "58,627,800", "River Prob.": "43.8%"},
            {"Rank": "10. High Card", "7-Card Combos": "23,294,460", "River Prob.": "17.4%"},
        ])
        st.dataframe(rankings_df, use_container_width=True, hide_index=True)

# ------------------------------------------
# TAB 5: CHIPS, DECKS & HOUSE RULES
# ------------------------------------------
with tabs[4]:
    st.subheader("Starting Stack & Chip Denominations ($10.00 Buy-In)")
    chip_cols = st.columns(5)
    for idx, spec in enumerate(CHIP_SPECS):
        with chip_cols[idx]:
            val_str = f"${spec['val']:.2f}" if spec["val"] > 0 else "ALL-IN"
            qty_str = f"{spec['start_qty']}x {spec['name']}"
            st.markdown(render_chip_svg(spec["fill"], spec["ring"], spec["text"], val_str, qty_str), unsafe_allow_html=True)

    st.markdown("---")
    r_col1, r_col2 = st.columns(2)
    with r_col1:
        st.markdown("#### ⏱️ 3-Hour Blind Escalation & Side Games")
        st.markdown("""
        * **Hour 1:** `$0.05 / $0.10` *(1 Red / 2 Red — 100 BB deep)*
        * **Hour 2:** `$0.10 / $0.20` *(2 Red / 4 Red — $0.25 Bomb Pot at start)*
        * **Hour 3:** `$0.25 / $0.50` *(1 Blue / 2 Blue — Color up Reds + $0.25 Bomb Pot)*
        * **Hard Stop:** At 3:00:00, finish the active hand + **1 full concluding orbit**.
        * **Rebuy Window:** Max **1 rebuy ($10.00)** per player during the first **90 minutes** only.
        * **7-2 Bounty ($0.25):** Win any pot with 7-2 offsuit (must show both cards) $\rightarrow$ each opponent pays **1 Blue chip ($0.25)**.
        * **Run It Twice:** Optional when all-in before the river if both players agree.
        * **White Chips (6 Total):** 1 per player strictly as a visual **All-In Marker** ($0.00 cash value).
        """)

    with r_col2:
        st.markdown("#### 🃏 Deck Rotation & Equipment Log")
        deck_stats = []
        for d in DECK_OPTIONS:
            if ledger_df.empty:
                s_count = 0
            else:
                matched = ledger_df[ledger_df["Session"].astype(str).str.contains(d, regex=False)]["Session"].nunique()
                s_count = int(matched)
            deck_stats.append({
                "Deck": d,
                "Sessions Used": s_count,
                "Hours Logged": round(s_count * SESSION_HOURS, 1),
                "Condition": "Retire Soon (12+ hrs)" if s_count >= 4 else "Active / Clean",
            })
        st.dataframe(pd.DataFrame(deck_stats), use_container_width=True, hide_index=True)

# ------------------------------------------
# TAB 6: LEAGUE CHAT
# ------------------------------------------
with tabs[5]:
    st.subheader("League Comms & Trash Talk")
    chat_col1, chat_col2 = st.columns([4, 1])
    with chat_col1:
        new_msg = st.text_input("Post a message to the table", placeholder="Drop a table callout or schedule vote...", label_visibility="collapsed")
    with chat_col2:
        send_clicked = st.button("Send", use_container_width=True, type="primary")

    if send_clicked and new_msg.strip():
        existing_chat = load_chat()
        new_row = pd.DataFrame([{
            "Timestamp": datetime.now().strftime("%Y-%m-%d %I:%M %p"),
            "Player": user,
            "Message": new_msg.strip(),
        }])
        conn.update(worksheet="Chat", data=pd.concat([existing_chat, new_row], ignore_index=True))
        st.rerun()

    if chat_df.empty:
        st.caption("No messages yet. Kick off the Season 1 banter above.")
    else:
        for _, row in chat_df.iloc[::-1].head(30).iterrows():
            sender = str(row.get("Player", ""))
            msg_body = str(row.get("Message", ""))
            badge = " 👑" if sender == chip_leader and not ledger_df.empty else ""
            is_special = any(tag in msg_body for tag in ["[7-2 BOUNTY]", "[HIGHLIGHT]", "[BAILOUT_"])
            css_cls = "chat-bounty" if is_special else "chat-msg"
            st.markdown(f"""
            <div class="{css_cls}">
                <div class="chat-meta">{sender}{badge} • {row.get("Timestamp", "")}</div>
                <div style="color:#F1F5F9;font-size:0.95rem;">{msg_body}</div>
            </div>
            """, unsafe_allow_html=True)

# ------------------------------------------
# TAB 7: COMMISSIONER ADMIN, BAILOUTS & EXPORT
# ------------------------------------------
if is_admin:
    with tabs[6]:
        st.subheader("🛡️ End-of-Night Chip Audit & Session Logger")
        st.caption("Enter each player's physical chip counts at cash-out. The audit engine verifies both dollar zero-sum balance and physical chip inventory before saving.")

        m1, m2, m3, m4 = st.columns(4)
        next_sess_num = 1 if ledger_df.empty else int(ledger_df["Session"].nunique()) + 1
        with m1:
            sess_num = st.number_input("Session #", min_value=1, max_value=20, value=next_sess_num)
        with m2:
            sess_date = st.date_input("Session Date", value=datetime.now())
        with m3:
            sess_host = st.selectbox("Host", ROSTER)
        with m4:
            sess_deck = st.selectbox("Primary Deck Used", DECK_OPTIONS)

        st.markdown("#### Per-Player Physical Chip Count Matrix")
        audit_rows = []
        total_buyins = 0.0
        total_cashouts = 0.0
        tot_red, tot_blue, tot_green, tot_black = 0, 0, 0, 0
        active_count = 0

        h_cols = st.columns([1.3, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9, 1.1])
        for col, text in zip(h_cols, ["Player", "Played?", "Rebuys", "Red ($0.05)", "Blue ($0.25)", "Green ($1)", "Black ($5)", "Cash-Out"]):
            col.markdown(f"**{text}**")

        for p in ROSTER:
            default_in = False if rsvp_map.get(p) == "🔴 Out" else True
            cols = st.columns([1.3, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9, 1.1])
            cols[0].markdown(f"**{p}**")
            played = cols[1].checkbox("In", value=default_in, key=f"played_{p}", label_visibility="collapsed")
            rebuys = cols[2].number_input("Reb", min_value=0, max_value=1, value=0, key=f"reb_{p}", label_visibility="collapsed", disabled=not played)
            c_red = cols[3].number_input("R", min_value=0, max_value=200, value=30 if played else 0, key=f"r_{p}", label_visibility="collapsed", disabled=not played)
            c_blue = cols[4].number_input("B", min_value=0, max_value=150, value=22 if played else 0, key=f"b_{p}", label_visibility="collapsed", disabled=not played)
            c_green = cols[5].number_input("G", min_value=0, max_value=100, value=3 if played else 0, key=f"g_{p}", label_visibility="collapsed", disabled=not played)
            c_black = cols[6].number_input("K", min_value=0, max_value=50, value=0, key=f"k_{p}", label_visibility="collapsed", disabled=not played)

            if played:
                active_count += 1
                p_buyin = BUYIN_AMOUNT * (1 + rebuys)
                p_cashout = round(c_red * 0.05 + c_blue * 0.25 + c_green * 1.00 + c_black * 5.00, 2)
                p_net = round(p_cashout - p_buyin, 2)

                total_buyins += p_buyin
                total_cashouts += p_cashout
                tot_red += c_red
                tot_blue += c_blue
                tot_green += c_green
                tot_black += c_black

                cols[7].markdown(f"**${p_cashout:.2f}** ({'+' if p_net >= 0 else ''}{p_net:.2f})")
                audit_rows.append({
                    "Session": f"Session {sess_num} • {sess_deck}",
                    "Date": sess_date.strftime("%Y-%m-%d"),
                    "Host": sess_host,
                    "Player": p,
                    "BuyIn_Total": round(p_buyin, 2),
                    "Rebuys": int(rebuys),
                    "CashOut": p_cashout,
                    "Net": p_net,
                })
            else:
                cols[7].markdown("*Absent*")

        st.markdown("---")
        variance = round(total_cashouts - total_buyins, 2)
        white_ok = st.checkbox("Confirmed all 6 White All-In marker chips returned to case", value=True)

        a1, a2, a3 = st.columns(3)
        a1.metric("Total Table Buy-Ins", f"${total_buyins:.2f}")
        a2.metric("Total Counted Cash-Outs", f"${total_cashouts:.2f}", delta=f"${variance:.2f} variance")
        a3.metric("Physical Chips Counted", f"{tot_red + tot_blue + tot_green + tot_black} chips", help=f"R:{tot_red} | B:{tot_blue} | G:{tot_green} | K:{tot_black}")

        if abs(variance) < 0.001 and active_count > 0 and white_ok:
            st.success(f"Zero-Sum Audit Passed (${total_buyins:.2f} == ${total_cashouts:.2f}). Ready to commit to Google Sheets.")
            if st.button("Commit Session to Google Sheets", type="primary", use_container_width=True):
                new_entries_df = pd.DataFrame(audit_rows)
                combined_df = pd.concat([ledger_df, new_entries_df], ignore_index=True)
                conn.update(worksheet="Ledger", data=combined_df)
                st.success(f"Session {sess_num} saved! Refreshing standings...")
                st.rerun()
        else:
            st.warning("Zero-sum check requires $0.00 variance (Total Buy-Ins == Total Cash-Outs) and all 6 White chips verified before committing.")

        st.markdown("---")
        ad_left, ad_right = st.columns(2)
        with ad_left:
            st.subheader("🏦 Bailout & Loan Manager ($50 Loan)")
            b_player = st.selectbox("Select Player", ROSTER, key="bailout_p")
            b_act = st.radio("Action", ["Grant $50 Virtual Bailout (-25% Season Penalty)", "Clear Penalty ($5 Cash Buyout Paid)"], horizontal=True)
            if st.button("Update Bailout Status", use_container_width=True):
                tag = "[BAILOUT_GRANTED]" if b_act.startswith("Grant") else "[BAILOUT_CLEARED]"
                msg = f"{tag} Player: {b_player} — {b_act}"
                new_b = pd.DataFrame([{"Timestamp": datetime.now().strftime("%Y-%m-%d %I:%M %p"), "Player": user, "Message": msg}])
                conn.update(worksheet="Chat", data=pd.concat([chat_df, new_b], ignore_index=True))
                st.success(f"Updated bailout status for {b_player}.")
                st.rerun()

        with ad_right:
            st.subheader("💾 Ledger Backup & Export")
            st.caption("Download a local CSV snapshot of the full Google Sheets Ledger at any point in the season.")
            csv_bytes = ledger_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="Download Full Ledger Backup (.csv)",
                data=csv_bytes,
                file_name=f"poker_league_ledger_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True,
            )

        st.markdown("---")
        st.subheader("📲 One-Click iMessage Recap Generator")
        if ledger_df.empty:
            st.caption("Once Session 1 is committed above, a ready-to-copy iMessage recap for 'Poker fellas' will appear here.")
        else:
            last_session = ledger_df["Session"].iloc[-1]
            last_df = ledger_df[ledger_df["Session"] == last_session].sort_values(by="Net", ascending=False)
            top_winner = last_df.iloc[0]
            biggest_cooler = last_df.iloc[-1]
            top3 = stats_df.head(3)

            recap_text = (
                f"♠️ {last_session} RECAP ♠️\n"
                f"Host: {last_df['Host'].iloc[0]} | Date: {last_df['Date'].iloc[0]}\n\n"
                f"🏆 Top Earner: {top_winner['Player']} ({top_winner['Net']:+.2f})\n"
                f"🥶 Biggest Cooler: {biggest_cooler['Player']} ({biggest_cooler['Net']:+.2f})\n\n"
                f"📊 TOP 3 STANDINGS:\n"
                f"1. {top3.iloc[0]['Player']} — ${top3.iloc[0]['Bankroll ($)']:.2f} ({top3.iloc[0]['Games']})\n"
                f"2. {top3.iloc[1]['Player']} — ${top3.iloc[1]['Bankroll ($)']:.2f} ({top3.iloc[1]['Games']})\n"
                f"3. {top3.iloc[2]['Player']} — ${top3.iloc[2]['Bankroll ($)']:.2f} ({top3.iloc[2]['Games']})\n\n"
                f"Live HUD & Odds: https://pokerleaguetracker.streamlit.app"
            )
            st.code(recap_text, language="text")
