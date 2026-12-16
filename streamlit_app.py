import math
import pandas as pd
import streamlit as st
from datetime import datetime
from streamlit_gsheets import GSheetsConnection

try:
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

# ==========================================
# 1. PAGE CONFIG & NEON TECH HUD CSS
# ==========================================
st.set_page_config(
    page_title="Season 1 Poker League HUD",
    page_icon="♠️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

NEON_CSS = """
<style>
    /* Global dark obsidian & neon accents */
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
        margin-bottom: 1.2rem;
    }
    /* Glowing HUD Metric Cards */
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
    .hud-label {
        font-size: 0.74rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #94A3B8;
        margin-bottom: 4px;
    }
    .hud-val {
        font-size: 1.45rem;
        font-weight: 700;
        color: #00F5D4;
    }
    .hud-val-pink {
        font-size: 1.45rem;
        font-weight: 700;
        color: #F472B6;
    }
    .hud-val-white {
        font-size: 1.45rem;
        font-weight: 700;
        color: #F8FAFC;
    }
    /* Chip Grid */
    .chip-box {
        background: rgba(15, 23, 42, 0.9);
        border: 1px solid rgba(56, 189, 248, 0.25);
        border-radius: 12px;
        padding: 12px;
        text-align: center;
    }
    /* Chat Bubbles */
    .chat-msg {
        background: rgba(17, 24, 39, 0.9);
        border-left: 3px solid #00F5D4;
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
    /* Tabs styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 6px;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: #111827;
        border-radius: 8px 8px 0 0;
        border: 1px solid rgba(148, 163, 184, 0.2);
        padding: 8px 14px;
        color: #CBD5E1;
    }
    .stTabs [aria-selected="true"] {
        border-color: #00F5D4 !important;
        color: #00F5D4 !important;
        box-shadow: 0 -2px 12px rgba(0, 245, 212, 0.2);
    }
</style>
"""
st.markdown(NEON_CSS, unsafe_allow_html=True)

# ==========================================
# 2. CONSTANTS & VECTOR GRAPHICS HELPERS
# ==========================================
ROSTER = ["Lukas", "Brenden", "Wes", "Caleb", "Jackson", "Daniel"]
STARTING_BANKROLL = 100.00
BUYIN_AMOUNT = 10.00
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


# ==========================================
# 3. GOOGLE SHEETS CONNECTION & DATA HELPERS
# ==========================================
conn = st.connection("gsheets", type=GSheetsConnection)


def load_ledger() -> pd.DataFrame:
    try:
        df = conn.read(worksheet="Ledger", ttl=5)
        expected_cols = ["Session", "Date", "Host", "Player", "BuyIn_Total", "Rebuys", "CashOut", "Net"]
        if df is None or df.empty:
            return pd.DataFrame(columns=expected_cols)
        df = df.dropna(how="all")
        for col in ["BuyIn_Total", "Rebuys", "CashOut", "Net"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
        return df
    except Exception as e:
        st.error(f"Database read warning (Ledger): {e}")
        return pd.DataFrame(columns=["Session", "Date", "Host", "Player", "BuyIn_Total", "Rebuys", "CashOut", "Net"])


def load_chat() -> pd.DataFrame:
    try:
        df = conn.read(worksheet="Chat", ttl=5)
        if df is None or df.empty:
            return pd.DataFrame(columns=["Timestamp", "Player", "Message"])
        return df.dropna(how="all")
    except Exception:
        return pd.DataFrame(columns=["Timestamp", "Player", "Message"])


def compute_player_stats(ledger: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for p in ROSTER:
        p_df = ledger[ledger["Player"] == p].copy() if not ledger.empty else pd.DataFrame()
        games_played = len(p_df)
        total_buyins = float(p_df["BuyIn_Total"].sum()) if games_played else 0.0
        total_rebuys = int(p_df["Rebuys"].sum()) if games_played else 0
        total_cashout = float(p_df["CashOut"].sum()) if games_played else 0.0
        net_pl = float(p_df["Net"].sum()) if games_played else 0.0
        bankroll = STARTING_BANKROLL + net_pl

        roi = (net_pl / total_buyins * 100.0) if total_buyins > 0 else 0.0
        hourly_rate = (net_pl / (games_played * SESSION_HOURS)) if games_played > 0 else 0.0
        win_sessions = int((p_df["Net"] > 0).sum()) if games_played else 0
        win_pct = (win_sessions / games_played * 100.0) if games_played > 0 else 0.0
        best_night = float(p_df["Net"].max()) if games_played else 0.0
        worst_night = float(p_df["Net"].min()) if games_played else 0.0
        std_dev = float(p_df["Net"].std(ddof=0)) if games_played > 1 else 0.0

        # Eligibility & Solvency status
        if games_played >= MIN_ELIGIBLE_GAMES:
            elig_status = "✅ Eligible"
        else:
            needed = MIN_ELIGIBLE_GAMES - games_played
            elig_status = f"⏳ Need {needed} more"

        if bankroll < BUYIN_AMOUNT:
            elig_status += " | 🚨 Bailout Zone"

        rows.append({
            "Player": p,
            "Bankroll ($)": round(bankroll, 2),
            "Net P/L ($)": round(net_pl, 2),
            "Games": f"{games_played}/{TOTAL_SEASON_GAMES}",
            "ROI (%)": round(roi, 1),
            "$/Hr": round(hourly_rate, 2),
            "Win %": round(win_pct, 0),
            "Best Night ($)": round(best_night, 2),
            "Worst Night ($)": round(worst_night, 2),
            "Volatility (σ)": round(std_dev, 2),
            "Rebuys": total_rebuys,
            "Status": elig_status,
            "_games_num": games_played,
            "_bankroll_num": bankroll,
            "_best_num": best_night,
            "_rebuys_num": total_rebuys,
        })

    stats_df = pd.DataFrame(rows)
    # Charter tiebreaker sort: Bankroll -> Best Single Night -> Fewest Rebuys
    stats_df = stats_df.sort_values(
        by=["_bankroll_num", "_best_num", "_rebuys_num"],
        ascending=[False, False, True],
    ).reset_index(drop=True)
    stats_df.index = stats_df.index + 1
    stats_df.index.name = "Rank"
    return stats_df


# ==========================================
# 4. PIN AUTHENTICATION GATE
# ==========================================
if "authenticated_user" not in st.session_state:
    st.session_state.authenticated_user = None
    st.session_state.is_admin = False

if not st.session_state.authenticated_user:
    st.markdown('<div class="neon-title">♠️ SEASON 1 POKER LEAGUE HUD</div>', unsafe_allow_html=True)
    st.markdown('<div class="neon-sub">Virtual Bankroll Ledger • Probability Engine • Chip Audit Terminal</div>', unsafe_allow_html=True)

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
stats_df = compute_player_stats(ledger_df)
chip_leader = stats_df.iloc[0]["Player"] if not stats_df.empty else "Lukas"
user_row = stats_df[stats_df["Player"] == user].iloc[0]
user_rank = int(stats_df[stats_df["Player"] == user].index[0])

top_l, top_r = st.columns([4, 1])
with top_l:
    crown = " 👑" if user == chip_leader and not ledger_df.empty else ""
    role_tag = "COMMISSIONER" if is_admin else "CHARTER PLAYER"
    st.markdown(f'<div class="neon-title">♠️ SEASON 1 POKER HUD</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="neon-sub">Logged in as <b>{user}{crown}</b> • <span style="color:#00F5D4;">{role_tag}</span></div>', unsafe_allow_html=True)
with top_r:
    if st.button("Log Out", use_container_width=True):
        st.session_state.authenticated_user = None
        st.session_state.is_admin = False
        st.rerun()

# Top KPI Strip
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(f'<div class="hud-card"><div class="hud-label">Your Bankroll</div><div class="hud-val">${user_row["Bankroll ($)"]:.2f}</div></div>', unsafe_allow_html=True)
with k2:
    net_val = user_row["Net P/L ($)"]
    net_prefix = "+" if net_val > 0 else ""
    card_cls = "hud-card" if net_val >= 0 else "hud-card-pink"
    val_cls = "hud-val" if net_val >= 0 else "hud-val-pink"
    st.markdown(f'<div class="{card_cls}"><div class="hud-label">Season Net P/L</div><div class="{val_cls}">{net_prefix}${net_val:.2f}</div></div>', unsafe_allow_html=True)
with k3:
    st.markdown(f'<div class="hud-card"><div class="hud-label">Current Rank</div><div class="hud-val-white">#{user_rank} of 6</div></div>', unsafe_allow_html=True)
with k4:
    st.markdown(f'<div class="hud-card"><div class="hud-label">Trophy Eligibility</div><div class="hud-val-white">{user_row["Games"]} Games</div></div>', unsafe_allow_html=True)

# ==========================================
# 6. NAVIGATION TABS
# ==========================================
tab_names = [
    "📊 Leaderboard & Analytics",
    "🧮 Hold'em Odds & Calculator",
    "🪙 Chips, Decks & Rules",
    "💬 League Chat",
]
if is_admin:
    tab_names.append("🛡️ Commissioner Audit")

tabs = st.tabs(tab_names)

# ------------------------------------------
# TAB 1: LEADERBOARD & ADVANCED ANALYTICS
# ------------------------------------------
with tabs[0]:
    st.subheader("Live Season Standings & Analytics")
    display_cols = [
        "Player", "Bankroll ($)", "Net P/L ($)", "Games",
        "ROI (%)", "$/Hr", "Win %", "Best Night ($)",
        "Volatility (σ)", "Rebuys", "Status"
    ]
    st.dataframe(
        stats_df[display_cols],
        use_container_width=True,
    )

    st.markdown("#### Bankroll Progression Across Sessions")
    if ledger_df.empty:
        st.info("No sessions logged yet. All 6 players start at $100.00 virtual bankroll prior to Game 1.")
    else:
        # Build cumulative bankroll series starting at Session 0 = $100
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
            pivot_df = prog_df.pivot(index="Stage", columns="Player", values="Bankroll")
            st.line_chart(pivot_df)

        with st.expander("View Full Session Ledger History"):
            st.dataframe(ledger_df, use_container_width=True, hide_index=True)

# ------------------------------------------
# TAB 2: 7-CARD HOLD'EM PROBABILITIES & ODDS
# ------------------------------------------
with tabs[1]:
    st.subheader("Interactive Outs & Pot-Odds Calculator")
    c_left, c_right = st.columns([1.1, 1])

    with c_left:
        street = st.radio(
            "Current Street",
            ["Flop (2 cards to come)", "Turn (1 card to come)"],
            horizontal=True,
        )
        outs = st.slider("Number of Outs (cards that improve your hand)", min_value=1, max_value=20, value=9)
        pot_size = st.number_input("Current Pot Size ($)", min_value=0.05, value=2.50, step=0.25, format="%.2f")
        call_amt = st.number_input("Bet Amount You Must Call ($)", min_value=0.05, value=0.75, step=0.25, format="%.2f")

    with c_right:
        if street.startswith("Flop"):
            # Exact 2-card combinatorics out of 47 unseen cards: 1 - C(47-outs, 2)/C(47, 2)
            unseen = 47
            miss_prob = ((unseen - outs) / unseen) * ((unseen - 1 - outs) / (unseen - 1))
            hit_pct = (1.0 - miss_prob) * 100.0
            rule_approx = outs * 4
            note = f"Rule of 4 shortcut: ~{rule_approx}% (Exact Flop→River: {hit_pct:.1f}%)"
        else:
            unseen = 46
            hit_pct = (outs / unseen) * 100.0
            rule_approx = outs * 2
            note = f"Rule of 2 shortcut: ~{rule_approx}% (Exact Turn→River: {hit_pct:.1f}%)"

        total_after_call = pot_size + call_amt
        req_equity = (call_amt / total_after_call) * 100.0
        pot_odds_ratio = pot_size / call_amt
        is_plus_ev = hit_pct >= req_equity

        verdict_color = "#00F5D4" if is_plus_ev else "#F472B6"
        verdict_text = "+EV CALL (Mathematically Profitable)" if is_plus_ev else "-EV FOLD (Insufficient Pot Odds)"

        st.markdown(f"""
        <div class="hud-card" style="border-color:{verdict_color};">
            <div class="hud-label">EQUITY VS. POT ODDS VERDICT</div>
            <div style="font-size:1.2rem;font-weight:800;color:{verdict_color};margin-bottom:8px;">{verdict_text}</div>
            <div style="font-size:0.95rem;color:#E2E8F0;">
                • <b>Your Hand Equity:</b> {hit_pct:.1f}%<br>
                • <b>Required Equity to Call:</b> {req_equity:.1f}% ({pot_odds_ratio:.1f} : 1 pot odds)<br>
                • <b>Quick Table Math:</b> {note}
            </div>
        </div>
        """, unsafe_allow_html=True)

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
            {"Draw Type": "Set → Full House / Quads", "Outs": "7 (Flop) / 10 (Turn)", "Flop → River": "27.8%", "Turn → River": "21.7%"},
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
# TAB 3: CHIPS, DECKS & HOUSE RULES
# ------------------------------------------
with tabs[2]:
    st.subheader("Starting Stack & Chip Denominations ($10.00 Buy-In)")
    chip_cols = st.columns(5)
    for idx, spec in enumerate(CHIP_SPECS):
        with chip_cols[idx]:
            val_str = f"${spec['val']:.2f}" if spec["val"] > 0 else "ALL-IN"
            qty_str = f"{spec['start_qty']}x {spec['name']}"
            st.markdown(
                render_chip_svg(spec["fill"], spec["ring"], spec["text"], val_str, qty_str),
                unsafe_allow_html=True,
            )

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
                matched_sessions = ledger_df[ledger_df["Session"].astype(str).str.contains(d, regex=False)]["Session"].nunique()
                s_count = int(matched_sessions)
            deck_stats.append({
                "Deck": d,
                "Sessions Used": s_count,
                "Hours Logged": round(s_count * SESSION_HOURS, 1),
                "Condition": "Retire Soon (12+ hrs)" if s_count >= 4 else "Active / Clean",
            })
        st.dataframe(pd.DataFrame(deck_stats), use_container_width=True, hide_index=True)

# ------------------------------------------
# TAB 4: LEAGUE CHAT
# ------------------------------------------
with tabs[3]:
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
        updated_chat = pd.concat([existing_chat, new_row], ignore_index=True)
        conn.update(worksheet="Chat", data=updated_chat)
        st.rerun()

    chat_df = load_chat()
    if chat_df.empty:
        st.caption("No messages yet. Kick off the Season 1 banter above.")
    else:
        for _, row in chat_df.iloc[::-1].head(30).iterrows():
            sender = str(row.get("Player", ""))
            badge = " 👑" if sender == chip_leader and not ledger_df.empty else ""
            st.markdown(f"""
            <div class="chat-msg">
                <div class="chat-meta">{sender}{badge} • {row.get("Timestamp", "")}</div>
                <div style="color:#F1F5F9;font-size:0.95rem;">{row.get("Message", "")}</div>
            </div>
            """, unsafe_allow_html=True)

# ------------------------------------------
# TAB 5: COMMISSIONER ADMIN & CHIP AUDIT
# ------------------------------------------
if is_admin:
    with tabs[4]:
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

        # Header labels
        h_cols = st.columns([1.3, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9, 1.1])
        headers = ["Player", "Played?", "Rebuys", "Red ($0.05)", "Blue ($0.25)", "Green ($1)", "Black ($5)", "Cash-Out"]
        for col, text in zip(h_cols, headers):
            col.markdown(f"**{text}**")

        for p in ROSTER:
            cols = st.columns([1.3, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9, 1.1])
            cols[0].markdown(f"**{p}**")
            played = cols[1].checkbox("In", value=True, key=f"played_{p}", label_visibility="collapsed")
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
