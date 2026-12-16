import itertools
import math
import random
import re
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from datetime import datetime
from streamlit_gsheets import GSheetsConnection

try:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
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
    .bot-card {
        background: rgba(15, 23, 42, 0.94);
        border: 1px solid rgba(56, 189, 248, 0.35);
        border-radius: 10px;
        padding: 10px 12px;
        margin-bottom: 8px;
    }
    .bot-card-folded {
        background: rgba(15, 23, 42, 0.45);
        border: 1px solid rgba(100, 116, 139, 0.22);
        border-radius: 10px;
        padding: 10px 12px;
        margin-bottom: 8px;
        opacity: 0.58;
    }
    .felt-box {
        background: radial-gradient(circle at center, #064E3B 0%, #022C22 100%);
        border: 3px solid #00F5D4;
        border-radius: 18px;
        padding: 18px;
        text-align: center;
        box-shadow: 0 0 28px rgba(0, 245, 212, 0.16);
        margin-bottom: 12px;
    }
    .coach-card {
        background: rgba(15, 23, 42, 0.92);
        border-left: 4px solid #C084FC;
        border-radius: 10px;
        padding: 12px 15px;
        margin-bottom: 10px;
        line-height: 1.48;
    }
    .grade-card {
        background: rgba(17, 24, 39, 0.95);
        border: 1px solid rgba(56, 189, 248, 0.42);
        border-radius: 12px;
        padding: 12px 16px;
        margin-bottom: 10px;
    }
    .rsvp-pill {
        background: rgba(15, 23, 42, 0.9);
        border: 1px solid rgba(148, 163, 184, 0.25);
        border-radius: 10px;
        padding: 8px 10px;
        text-align: center;
        font-size: 0.85rem;
    }
    .menu-banner {
        background: rgba(15, 23, 42, 0.92);
        border-left: 4px solid #38BDF8;
        border-radius: 8px;
        padding: 10px 14px;
        margin: 8px 0;
        font-size: 0.9rem;
    }
    .hof-card {
        background: linear-gradient(135deg, rgba(17, 24, 39, 0.94), rgba(30, 27, 75, 0.88));
        border: 1px solid rgba(251, 191, 36, 0.45);
        border-radius: 12px;
        padding: 14px 16px;
        margin-bottom: 10px;
        box-shadow: 0 0 18px rgba(251, 191, 36, 0.10);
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
    .install-tip {
        background: rgba(15, 23, 42, 0.9);
        border: 1px dashed rgba(56, 189, 248, 0.45);
        border-radius: 10px;
        padding: 10px 14px;
        font-size: 0.82rem;
        color: #CBD5E1;
        margin-top: 12px;
        text-align: center;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 6px;
        flex-wrap: wrap;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: #111827;
        border-radius: 8px 8px 0 0;
        border: 1px solid rgba(148, 163, 184, 0.2);
        padding: 8px 12px;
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


def fmt_signed_usd(val: float) -> str:
    if val > 0.004:
        return f"+${val:.2f}"
    elif val < -0.004:
        return f"-${abs(val):.2f}"
    return "$0.00"


def render_chip_svg(fill: str, ring: str, text_color: str, label: str, sublabel: str = "") -> str:
    return f'<div class="chip-box"><svg width="74" height="74" viewBox="0 0 80 80" xmlns="http://www.w3.org/2000/svg"><circle cx="40" cy="40" r="36" fill="{fill}" stroke="{ring}" stroke-width="4" stroke-dasharray="10 6"/><circle cx="40" cy="40" r="25" fill="none" stroke="{ring}" stroke-width="1.5" opacity="0.85"/><text x="40" y="44" text-anchor="middle" fill="{text_color}" font-size="13" font-weight="bold" font-family="sans-serif">{label}</text></svg><div style="font-size:0.82rem; font-weight:700; color:#F8FAFC; margin-top:4px;">{sublabel}</div></div>'


def render_playing_cards_html(cards: list, hidden: bool = False) -> str:
    suit_symbols = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}
    suit_colors = {"s": "#0F172A", "h": "#DC2626", "d": "#2563EB", "c": "#059669"}
    rank_labels = {14: "A", 13: "K", 12: "Q", 11: "J", 10: "10"}

    if not cards:
        return '<div style="color:#A7F3D0;font-size:0.85rem;padding:12px;">Preflop — No Community Cards Yet</div>'

    svgs = []
    for c in cards:
        if hidden:
            svgs.append('<svg width="56" height="80" viewBox="0 0 60 84" style="margin:0 3px;"><rect x="2" y="2" width="56" height="80" rx="7" fill="#1E293B" stroke="#00F5D4" stroke-width="2"/><rect x="7" y="7" width="46" height="70" rx="4" fill="none" stroke="#38BDF8" stroke-width="1" stroke-dasharray="4 3"/><text x="30" y="47" text-anchor="middle" fill="#00F5D4" font-size="18" font-family="sans-serif">♠</text></svg>')
        else:
            r_val, s_char = c
            r_txt = rank_labels.get(r_val, str(r_val))
            s_sym = suit_symbols[s_char]
            s_col = suit_colors[s_char]
            svgs.append(f'<svg width="56" height="80" viewBox="0 0 60 84" style="margin:0 3px;"><rect x="2" y="2" width="56" height="80" rx="7" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="2"/><text x="10" y="21" fill="{s_col}" font-size="14" font-weight="bold" font-family="sans-serif">{r_txt}</text><text x="10" y="35" fill="{s_col}" font-size="13" font-family="sans-serif">{s_sym}</text><text x="32" y="58" text-anchor="middle" fill="{s_col}" font-size="26" font-family="sans-serif">{s_sym}</text></svg>')
    return f'<div style="display:flex;justify-content:center;align-items:center;flex-wrap:wrap;">{"".join(svgs)}</div>'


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


def normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


# ==========================================
# 2B. RDR2-STYLE CONTINUOUS 6-MAX ENGINE, SCENARIOS & COACHING
# ==========================================
HAND_RANK_NAMES = {
    8: "Straight Flush",
    7: "Four of a Kind",
    6: "Full House",
    5: "Flush",
    4: "Straight",
    3: "Three of a Kind",
    2: "Two Pair",
    1: "One Pair",
    0: "High Card",
}


def build_deck() -> list:
    return [(r, s) for r in range(2, 15) for s in ["s", "h", "d", "c"]]


def eval_5cards(cards5) -> tuple:
    ranks = sorted([c[0] for c in cards5], reverse=True)
    suits = [c[1] for c in cards5]
    is_flush = len(set(suits)) == 1

    unique_ranks = sorted(set(ranks), reverse=True)
    is_straight = False
    straight_high = 0
    if len(unique_ranks) == 5:
        if unique_ranks[0] - unique_ranks[4] == 4:
            is_straight = True
            straight_high = unique_ranks[0]
        elif unique_ranks == [14, 5, 4, 3, 2]:
            is_straight = True
            straight_high = 5

    if is_flush and is_straight:
        return (8, straight_high)

    counts = {}
    for r in ranks:
        counts[r] = counts.get(r, 0) + 1
    groups = sorted(counts.items(), key=lambda x: (x[1], x[0]), reverse=True)

    if groups[0][1] == 4:
        return (7, groups[0][0], groups[1][0])
    if groups[0][1] == 3 and groups[1][1] == 2:
        return (6, groups[0][0], groups[1][0])
    if is_flush:
        return (5, *ranks)
    if is_straight:
        return (4, straight_high)
    if groups[0][1] == 3:
        kickers = [g[0] for g in groups[1:]]
        return (3, groups[0][0], *kickers)
    if groups[0][1] == 2 and groups[1][1] == 2:
        high_p = max(groups[0][0], groups[1][0])
        low_p = min(groups[0][0], groups[1][0])
        return (2, high_p, low_p, groups[2][0])
    if groups[0][1] == 2:
        kickers = [g[0] for g in groups[1:]]
        return (1, groups[0][0], *kickers)
    return (0, *ranks)


def eval_best_hand(cards: list) -> tuple:
    if len(cards) < 5:
        ranks = sorted([c[0] for c in cards], reverse=True)
        if len(ranks) == 2 and ranks[0] == ranks[1]:
            return (1, ranks[0])
        return (0, *ranks)
    best = None
    for comb in itertools.combinations(cards, 5):
        score = eval_5cards(comb)
        if best is None or score > best:
            best = score
    return best


def preflop_hand_strength(hole: list) -> float:
    r1, s1 = hole[0]
    r2, s2 = hole[1]
    hi, lo = max(r1, r2), min(r1, r2)
    suited = s1 == s2
    gap = hi - lo
    if hi == lo:
        score = max(5.0, hi * 1.15)
    else:
        score = hi * 0.65 + (2.0 if suited else 0.0) - min(gap * 0.75, 4.5)
        if gap <= 2 and lo >= 6:
            score += 1.5
    return max(0.05, min(1.0, score / 16.5))


def estimate_equity_mc(hole: list, board: list, num_opponents: int = 2, trials: int = 160) -> float:
    known = set(hole + board)
    rem_deck = [c for c in build_deck() if c not in known]
    cards_needed = 5 - len(board)
    wins = 0.0
    rng = random.Random()
    opp_count = max(1, min(num_opponents, 5))

    for _ in range(trials):
        sample = rng.sample(rem_deck, cards_needed + 2 * opp_count)
        full_board = board + sample[:cards_needed]
        hero_score = eval_best_hand(hole + full_board)
        beat_all = True
        tied = False
        idx = cards_needed
        for _o in range(opp_count):
            opp_hole = sample[idx:idx + 2]
            idx += 2
            opp_score = eval_best_hand(opp_hole + full_board)
            if opp_score > hero_score:
                beat_all = False
                break
            elif opp_score == hero_score:
                tied = True
        if beat_all:
            wins += 0.5 if tied else 1.0
    return round(wins / trials, 3)


def is_72_offsuit(hole: list) -> bool:
    ranks = sorted([c[0] for c in hole])
    return ranks == [2, 7] and hole[0][1] != hole[1][1]


def md_to_clean_html(text: str) -> str:
    """Converts **bold** and `code` markers into clean HTML spans for raw HTML cards."""
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong style='color:#F8FAFC;'>\1</strong>", text)
    text = re.sub(r"`(.+?)`", r"<code style='color:#00F5D4;background:rgba(0,245,212,0.10);padding:1px 5px;border-radius:4px;'>\1</code>", text)
    return text


def generate_ai_coaching_report(sessions_df: pd.DataFrame) -> list:
    if sessions_df.empty:
        return ["Play a practice session and click <strong>💾 Save Log</strong> to unlock personalized 6-max leak diagnostics."]

    tot_hands = int(sessions_df["Hands"].sum())
    if tot_hands == 0:
        return ["Log at least one completed hand to generate tendency diagnostics."]

    w_vpip = (sessions_df["VPIP %"] * sessions_df["Hands"]).sum() / tot_hands
    w_pfr = (sessions_df["PFR %"] * sessions_df["Hands"]).sum() / tot_hands
    w_cbet = (sessions_df["Flop C-Bet %"] * sessions_df["Hands"]).sum() / tot_hands
    w_wtsd = (sessions_df["WTSD %"] * sessions_df["Hands"]).sum() / tot_hands
    w_wsd = (sessions_df["Won at SD %"] * sessions_df["Hands"]).sum() / tot_hands
    net_total = float(sessions_df["Net ($)"].sum())
    bb_per_100 = (net_total / 0.10) / (tot_hands / 100.0)

    advice = []
    if bb_per_100 >= 10.0:
        advice.append(md_to_clean_html(
            f"**Strong Win Rate ({bb_per_100:+.1f} BB/100 across {tot_hands} hands):** You are beating the AI pool solidly. Challenge yourself in **Shark Tank** or **League Clones** mode to stress-test 3-bet defense and river bluff-catching."
        ))
    elif bb_per_100 >= 0.0:
        advice.append(md_to_clean_html(
            f"**Slightly Profitable ({bb_per_100:+.1f} BB/100 across {tot_hands} hands):** You are grinding out small edges through disciplined hand selection. Focus on extracting thinner river value against Calling Stations."
        ))
    else:
        advice.append(md_to_clean_html(
            f"**Negative Win Rate ({bb_per_100:+.1f} BB/100 across {tot_hands} hands):** Tightening up out of position (`SB`, `BB`, `UTG`) and avoiding cold-calls with dominated hands will immediately stabilize your stack."
        ))

    gap = w_vpip - w_pfr
    if w_vpip > 33.0:
        advice.append(md_to_clean_html(
            f"**Too Loose Preflop (VPIP {w_vpip:.1f}% vs. 22–27% target):** You are entering too many pots with dominated offsuit broadways (`KTo`, `QJo`, `A8o`) and weak suited connectors from early seats. Fold the bottom 15% of your opening range."
        ))
    elif w_vpip < 17.0:
        advice.append(md_to_clean_html(
            f"**Overly Tight / Nitty (VPIP {w_vpip:.1f}% vs. 22–27% target):** You're missing profitable steal spots on the **Button (`BTN`)** and **Cutoff (`CO`)**. Open wider (`A2s+`, `K9s+`, `76s+`, any pocket pair) in late position."
        ))

    if gap > 9.0:
        advice.append(md_to_clean_html(
            f"**Passive Cold-Calling Leak (VPIP {w_vpip:.1f}% / PFR {w_pfr:.1f}% — {gap:.1f}% gap):** Calling raises instead of 3-betting or folding leaves you playing multi-way pots without initiative. Re-raise (`3-bet`) your strong hands (`JJ+`, `AQs+`, `AKo`) preflop."
        ))
    else:
        advice.append(md_to_clean_html(
            f"**Healthy Aggression Ratio (VPIP {w_vpip:.1f}% / PFR {w_pfr:.1f}%):** Your VPIP-to-PFR gap ({gap:.1f}%) is tight and disciplined—you enter pots primarily by raising for initiative."
        ))

    if w_cbet < 45.0:
        advice.append(md_to_clean_html(
            f"**Under-C-Betting Flops ({w_cbet:.1f}% vs. 55–70% target):** When you raise preflop, fire a small continuation bet (`35%–50% pot`) more often on dry Ace-high or King-high boards (`A♠ 8♦ 3♣`) to take down pots uncontested."
        ))
    elif w_cbet > 80.0:
        advice.append(md_to_clean_html(
            f"**Over-C-Betting Wet Boards ({w_cbet:.1f}%):** Firing every single flop gets punished on low connected boards (`8♠ 7♠ 6♦`) that hit callers' ranges. Check back medium-strength hands for pot control."
        ))

    if w_wtsd > 34.0 and w_wsd < 48.0:
        advice.append(md_to_clean_html(
            f"**Calling Station Tendency at Showdown (WTSD {w_wtsd:.1f}%, Won at SD {w_wsd:.1f}%):** You are going to showdown too often and losing more than half the time. Respect big river raises from Tight Nits and TAG Regulars."
        ))
    elif w_wtsd < 22.0:
        advice.append(md_to_clean_html(
            f"**Over-Folding Before Showdown (WTSD {w_wtsd:.1f}%):** You may be getting bluffed off top pair or strong draws by LAG Maniacs. Call down more frequently when the board misses obvious draws."
        ))

    return advice


def build_league_clone_bots(hero_name: str, stats_df: pd.DataFrame) -> list:
    """Builds 5 AI bots modeled after the other 5 real league members' actual Ledger tendencies."""
    opponents = [p for p in ROSTER if p != hero_name]
    defaults = [
        ("TAG Regular", 0.24, 0.20, 0.65),
        ("LAG Maniac", 0.42, 0.34, 0.85),
        ("Tight Nit", 0.17, 0.13, 0.32),
        ("Calling Station", 0.54, 0.11, 0.26),
        ("GTO Shark", 0.26, 0.23, 0.78),
    ]
    clones = []
    for idx, opp in enumerate(opponents):
        row_match = stats_df[stats_df["Player"] == opp] if not stats_df.empty else pd.DataFrame()
        if not row_match.empty and int(row_match.iloc[0]["_games_num"]) > 0:
            r = row_match.iloc[0]
            reb = int(r["Rebuys"])
            vol = float(r["Volatility (σ)"])
            bount = int(r["7-2 Bounties"])
            if reb >= 2 or bount >= 1 or vol >= 18.0:
                style, vpip, pfr, agg = "LAG Maniac", 0.43, 0.35, 0.86
            elif vol <= 8.0 and reb == 0:
                style, vpip, pfr, agg = "Tight Nit", 0.17, 0.13, 0.34
            elif float(r["Bankroll ($)"]) >= 105.0:
                style, vpip, pfr, agg = "GTO Shark", 0.26, 0.22, 0.76
            else:
                style, vpip, pfr, agg = "TAG Regular", 0.25, 0.20, 0.64
        else:
            style, vpip, pfr, agg = defaults[idx % len(defaults)]

        clones.append({
            "name": f"{opp} (Clone)",
            "style": style,
            "vpip": vpip,
            "pfr": pfr,
            "agg": agg,
        })
    return clones


def init_ai_trainer_state(preset: str = "Mixed League Table", hero_name: str = "Lukas", stats_df: pd.DataFrame = None, scenario_mode: str = "Standard 6-Max Cash"):
    bot_configs = {
        "Casual Home Game": [
            {"name": "Station Stan", "style": "Calling Station", "vpip": 0.62, "pfr": 0.10, "agg": 0.25},
            {"name": "Nit Ned", "style": "Tight Nit", "vpip": 0.16, "pfr": 0.12, "agg": 0.30},
            {"name": "Limper Lou", "style": "Calling Station", "vpip": 0.55, "pfr": 0.08, "agg": 0.20},
            {"name": "Tight Tim", "style": "Tight Nit", "vpip": 0.18, "pfr": 0.14, "agg": 0.35},
            {"name": "Passive Pat", "style": "Calling Station", "vpip": 0.50, "pfr": 0.12, "agg": 0.25},
        ],
        "Balanced 6-Max": [
            {"name": "TAG Tyler", "style": "TAG Regular", "vpip": 0.24, "pfr": 0.20, "agg": 0.65},
            {"name": "Grinder Gus", "style": "TAG Regular", "vpip": 0.22, "pfr": 0.18, "agg": 0.60},
            {"name": "Nit Ned", "style": "Tight Nit", "vpip": 0.16, "pfr": 0.12, "agg": 0.30},
            {"name": "Action Ace", "style": "LAG Maniac", "vpip": 0.42, "pfr": 0.34, "agg": 0.85},
            {"name": "Solid Sam", "style": "TAG Regular", "vpip": 0.25, "pfr": 0.21, "agg": 0.68},
        ],
        "Shark Tank": [
            {"name": "Solver Sarah", "style": "GTO Shark", "vpip": 0.26, "pfr": 0.23, "agg": 0.78},
            {"name": "Exploit Eli", "style": "GTO Shark", "vpip": 0.28, "pfr": 0.24, "agg": 0.80},
            {"name": "Hammer Hank", "style": "LAG Maniac", "vpip": 0.44, "pfr": 0.36, "agg": 0.88},
            {"name": "Crusher Cole", "style": "GTO Shark", "vpip": 0.25, "pfr": 0.22, "agg": 0.75},
            {"name": "TAG Tyler", "style": "TAG Regular", "vpip": 0.24, "pfr": 0.20, "agg": 0.65},
        ],
        "Mixed League Table": [
            {"name": "Station Stan", "style": "Calling Station", "vpip": 0.58, "pfr": 0.10, "agg": 0.25},
            {"name": "Nit Ned", "style": "Tight Nit", "vpip": 0.16, "pfr": 0.12, "agg": 0.30},
            {"name": "TAG Tyler", "style": "TAG Regular", "vpip": 0.24, "pfr": 0.20, "agg": 0.65},
            {"name": "Hammer Hank (7-2)", "style": "LAG Maniac", "vpip": 0.44, "pfr": 0.35, "agg": 0.88},
            {"name": "Solver Sarah", "style": "GTO Shark", "vpip": 0.26, "pfr": 0.23, "agg": 0.78},
        ],
    }

    if preset == "League Clones (Real Roster)":
        chosen_bots = build_league_clone_bots(hero_name, stats_df if stats_df is not None else pd.DataFrame())
    else:
        chosen_bots = bot_configs[preset]

    start_stack = 2.00 if scenario_mode == "⚡ 20 BB Short-Stack Drill" else 10.00
    seats = [{"name": f"{hero_name} (You)", "style": "Human", "stack": start_stack, "is_hero": True}]
    for cfg in chosen_bots:
        seats.append({
            "name": cfg["name"],
            "style": cfg["style"],
            "stack": start_stack,
            "is_hero": False,
            "vpip": cfg["vpip"],
            "pfr": cfg["pfr"],
            "agg": cfg["agg"],
        })

    st.session_state.sim_preset = preset
    st.session_state.sim_scenario = scenario_mode
    st.session_state.sim_start_stack = start_stack
    st.session_state.sim_seats = seats
    st.session_state.sim_dealer_idx = 0
    st.session_state.sim_hand_num = 0
    st.session_state.sim_hero_stats = {
        "hands": 0,
        "vpip": 0,
        "pfr": 0,
        "won": 0,
        "cbet_opp": 0,
        "cbet_made": 0,
        "saw_flop": 0,
        "wtsd": 0,
        "wsd_won": 0,
        "pos_net": {"BTN": 0.0, "CO": 0.0, "HJ": 0.0, "UTG": 0.0, "SB": 0.0, "BB": 0.0},
    }
    st.session_state.sim_hand = None
    st.session_state.sim_game_over = ""
    st.session_state.sim_session_saved = False


def start_new_sim_hand():
    seats = st.session_state.sim_seats
    scenario_mode = st.session_state.get("sim_scenario", "Standard 6-Max Cash")
    active_seat_indices = [i for i, s in enumerate(seats) if s["stack"] >= 0.05]

    if seats[0]["stack"] < 0.05:
        st.session_state.sim_game_over = f"💀 YOU BUSTED OUT! All ${st.session_state.get('sim_start_stack', 10.0):.2f} lost. Save your session log below or start a new session."
        return
    if len(active_seat_indices) <= 1:
        total_sweep = round(st.session_state.get("sim_start_stack", 10.0) * 6, 2)
        st.session_state.sim_game_over = f"🏆 TABLE CLEARED! You busted all 5 AI bots and swept the ${total_sweep:.2f} table bank in {st.session_state.sim_hand_num} hands!"
        return

    st.session_state.sim_game_over = ""
    st.session_state.sim_hand_num += 1

    # In 7-2 Bounty Bluff Challenge, put Hero on BTN or CO
    if scenario_mode == "🎯 7-2 Bounty Bluff Challenge":
        d_idx = 0
    else:
        d_idx = (st.session_state.sim_dealer_idx + 1) % 6
        while seats[d_idx]["stack"] < 0.05:
            d_idx = (d_idx + 1) % 6
    st.session_state.sim_dealer_idx = d_idx

    ordered_survivors = []
    for step in range(6):
        cand = (d_idx + step) % 6
        if seats[cand]["stack"] >= 0.05:
            ordered_survivors.append(cand)

    n_surv = len(ordered_survivors)
    pos_labels_map = {
        6: ["BTN", "SB", "BB", "UTG", "HJ", "CO"],
        5: ["BTN", "SB", "BB", "UTG", "CO"],
        4: ["BTN", "SB", "BB", "CO"],
        3: ["BTN", "SB", "BB"],
        2: ["BTN", "BB"],
    }
    pos_names = pos_labels_map.get(n_surv, [f"Seat {i+1}" for i in range(n_surv)])

    deck = build_deck()
    random.shuffle(deck)

    # Force 7-2 offsuit for Hero in 7-2 Bounty Challenge
    forced_72 = []
    if scenario_mode == "🎯 7-2 Bounty Bluff Challenge":
        c7 = next(c for c in deck if c[0] == 7 and c[1] == "d")
        deck.remove(c7)
        c2 = next(c for c in deck if c[0] == 2 and c[1] == "c")
        deck.remove(c2)
        forced_72 = [c7, c2]

    players = []
    for idx_in_hand, s_idx in enumerate(ordered_survivors):
        s = seats[s_idx]
        if s["is_hero"] and forced_72:
            hole = forced_72
        else:
            hole = [deck.pop(), deck.pop()]
        players.append({
            "seat_idx": s_idx,
            "name": s["name"],
            "style": s["style"],
            "is_hero": s["is_hero"],
            "pos": pos_names[idx_in_hand],
            "hole": hole,
            "bet": 0.0,
            "total_in": 0.0,
            "folded": False,
            "all_in": False,
            "last_action": "Waiting",
            "vpip": s.get("vpip", 0.25),
            "pfr": s.get("pfr", 0.20),
            "agg": s.get("agg", 0.60),
        })

    hero_start_stack = round(seats[0]["stack"], 2)

    # Hourly Bomb Pot Drill: everyone antes $0.25 and goes straight to Flop
    if scenario_mode == "💣 Hourly Bomb Pot Drill":
        pot_tot = 0.0
        for p in players:
            ante = round(min(0.25, seats[p["seat_idx"]]["stack"]), 2)
            seats[p["seat_idx"]]["stack"] = round(seats[p["seat_idx"]]["stack"] - ante, 2)
            p["total_in"] = ante
            p["last_action"] = f"Bomb Ante ${ante:.2f}"
            pot_tot = round(pot_tot + ante, 2)
            if seats[p["seat_idx"]]["stack"] == 0:
                p["all_in"] = True

        board = [deck.pop(), deck.pop(), deck.pop()]
        hand = {
            "deck": deck,
            "board": board,
            "street": "Flop",
            "pot": pot_tot,
            "current_bet": 0.0,
            "players": players,
            "turn_pos": 1 % n_surv,
            "acted_this_street": set(),
            "log": [f"💣 BOMB POT #{st.session_state.sim_hand_num} ({n_surv}-way, Pot ${pot_tot:.2f}) — Everyone anted $0.25!"],
            "finished": False,
            "result_banner": "",
            "hero_vpip_logged": True,
            "hero_pfr_logged": False,
            "hero_was_pfr": False,
            "hero_cbet_logged": False,
            "hero_saw_flop_logged": True,
            "hero_start_stack": hero_start_stack,
            "hero_grades": [],
        }
        st.session_state.sim_hero_stats["saw_flop"] += 1
    else:
        if n_surv == 2:
            sb_pos, bb_pos, first_act = 0, 1, 0
        else:
            sb_pos, bb_pos, first_act = 1, 2, 3 % n_surv

        sb_p = players[sb_pos]
        bb_p = players[bb_pos]
        sb_amt = round(min(0.05, seats[sb_p["seat_idx"]]["stack"]), 2)
        bb_amt = round(min(0.10, seats[bb_p["seat_idx"]]["stack"]), 2)
        seats[sb_p["seat_idx"]]["stack"] = round(seats[sb_p["seat_idx"]]["stack"] - sb_amt, 2)
        seats[bb_p["seat_idx"]]["stack"] = round(seats[bb_p["seat_idx"]]["stack"] - bb_amt, 2)
        if seats[sb_p["seat_idx"]]["stack"] == 0:
            sb_p["all_in"] = True
        if seats[bb_p["seat_idx"]]["stack"] == 0:
            bb_p["all_in"] = True

        sb_p["bet"], sb_p["total_in"], sb_p["last_action"] = sb_amt, sb_amt, f"Post SB ${sb_amt:.2f}"
        bb_p["bet"], bb_p["total_in"], bb_p["last_action"] = bb_amt, bb_amt, f"Post BB ${bb_amt:.2f}"

        hand = {
            "deck": deck,
            "board": [],
            "street": "Preflop",
            "pot": round(sb_amt + bb_amt, 2),
            "current_bet": bb_amt,
            "players": players,
            "turn_pos": first_act,
            "acted_this_street": set(),
            "log": [f"Hand #{st.session_state.sim_hand_num} ({n_surv}-handed) • {sb_p['name']} posts ${sb_amt:.2f}, {bb_p['name']} posts ${bb_amt:.2f}."],
            "finished": False,
            "result_banner": "",
            "hero_vpip_logged": False,
            "hero_pfr_logged": False,
            "hero_was_pfr": False,
            "hero_cbet_logged": False,
            "hero_saw_flop_logged": False,
            "hero_start_stack": hero_start_stack,
            "hero_grades": [],
        }

    st.session_state.sim_hand = hand
    st.session_state.sim_hero_stats["hands"] += 1
    advance_sim_until_hero_or_end()


def resolve_sim_hand(hand: dict):
    if hand["finished"]:
        return
    hand["finished"] = True
    seats = st.session_state.sim_seats
    active = [p for p in hand["players"] if not p["folded"]]
    hero_p = next((p for p in hand["players"] if p["is_hero"]), None)

    if len(active) > 1:
        while len(hand["board"]) < 5:
            hand["board"].append(hand["deck"].pop())
        hand["street"] = "Showdown"
        if hero_p and not hero_p["folded"]:
            st.session_state.sim_hero_stats["wtsd"] += 1

    # Check what Hero would have made if Hero folded early!
    folded_note = ""
    if hero_p and hero_p["folded"] and len(hand["board"]) == 5:
        hero_hyp = eval_best_hand(hero_p["hole"] + hand["board"])
        hyp_name = HAND_RANK_NAMES[hero_hyp[0]]
        folded_note = f" (Your folded hand would have made: {hyp_name})"

    if len(active) == 1:
        winner = active[0]
        win_amt = hand["pot"]
        seats[winner["seat_idx"]]["stack"] = round(seats[winner["seat_idx"]]["stack"] + win_amt, 2)
        bounty_note = ""
        if is_72_offsuit(winner["hole"]):
            bounty_tot = 0.0
            for p in hand["players"]:
                if p["seat_idx"] != winner["seat_idx"]:
                    pay = round(min(0.25, seats[p["seat_idx"]]["stack"]), 2)
                    seats[p["seat_idx"]]["stack"] = round(seats[p["seat_idx"]]["stack"] - pay, 2)
                    bounty_tot = round(bounty_tot + pay, 2)
            seats[winner["seat_idx"]]["stack"] = round(seats[winner["seat_idx"]]["stack"] + bounty_tot, 2)
            bounty_note = f" 🎯 +${bounty_tot:.2f} 7-2 BOUNTY!"
        if winner["is_hero"]:
            st.session_state.sim_hero_stats["won"] += 1
        msg = f"🏆 {winner['name']} wins ${win_amt:.2f} uncontested!{bounty_note}{folded_note}"
        hand["result_banner"] = msg
        hand["log"].append(msg)
    else:
        scored = []
        for p in active:
            sc = eval_best_hand(p["hole"] + hand["board"])
            scored.append((sc, p))
        scored.sort(key=lambda x: x[0], reverse=True)
        best_sc = scored[0][0]
        winners = [p for sc, p in scored if sc == best_sc]
        split_amt = round(hand["pot"] / len(winners), 2)
        hand_desc = HAND_RANK_NAMES[best_sc[0]]

        bounty_note = ""
        for w in winners:
            seats[w["seat_idx"]]["stack"] = round(seats[w["seat_idx"]]["stack"] + split_amt, 2)
            if w["is_hero"]:
                st.session_state.sim_hero_stats["won"] += 1
                st.session_state.sim_hero_stats["wsd_won"] += 1
            if len(winners) == 1 and is_72_offsuit(w["hole"]):
                bounty_tot = 0.0
                for p in hand["players"]:
                    if p["seat_idx"] != w["seat_idx"]:
                        pay = round(min(0.25, seats[p["seat_idx"]]["stack"]), 2)
                        seats[p["seat_idx"]]["stack"] = round(seats[p["seat_idx"]]["stack"] - pay, 2)
                        bounty_tot = round(bounty_tot + pay, 2)
                seats[w["seat_idx"]]["stack"] = round(seats[w["seat_idx"]]["stack"] + bounty_tot, 2)
                bounty_note = f" 🎯 +${bounty_tot:.2f} 7-2 BOUNTY!"

        w_names = " & ".join(w["name"] for w in winners)
        msg = f"🏆 Showdown: {w_names} wins ${hand['pot']:.2f} with {hand_desc}!{bounty_note}{folded_note}"
        hand["result_banner"] = msg
        hand["log"].append(msg)

    if hero_p:
        hero_delta = round(seats[0]["stack"] - hand["hero_start_stack"], 2)
        pos_key = hero_p["pos"]
        if pos_key in st.session_state.sim_hero_stats["pos_net"]:
            st.session_state.sim_hero_stats["pos_net"][pos_key] = round(
                st.session_state.sim_hero_stats["pos_net"][pos_key] + hero_delta, 2
            )

    surviving = [s for s in seats if s["stack"] >= 0.05]
    if seats[0]["stack"] < 0.05:
        st.session_state.sim_game_over = f"💀 YOU BUSTED OUT! All ${st.session_state.get('sim_start_stack', 10.0):.2f} lost. Save your session log below or start a new session."
    elif len(surviving) <= 1:
        total_sweep = round(st.session_state.get("sim_start_stack", 10.0) * 6, 2)
        st.session_state.sim_game_over = f"🏆 TABLE CLEARED! You busted all 5 AI bots and swept the ${total_sweep:.2f} table bank in {st.session_state.sim_hand_num} hands!"


def advance_street(hand: dict):
    for p in hand["players"]:
        p["bet"] = 0.0
    hand["current_bet"] = 0.0
    hand["acted_this_street"] = set()

    hero_p = next((p for p in hand["players"] if p["is_hero"]), None)

    if hand["street"] == "Preflop":
        hand["street"] = "Flop"
        hand["board"].extend([hand["deck"].pop(), hand["deck"].pop(), hand["deck"].pop()])
        hand["log"].append("--- FLOP DEALT ---")
        if hero_p and not hero_p["folded"] and not hand["hero_saw_flop_logged"]:
            st.session_state.sim_hero_stats["saw_flop"] += 1
            hand["hero_saw_flop_logged"] = True
            if hand["hero_was_pfr"]:
                st.session_state.sim_hero_stats["cbet_opp"] += 1
    elif hand["street"] == "Flop":
        hand["street"] = "Turn"
        hand["board"].append(hand["deck"].pop())
        hand["log"].append("--- TURN DEALT ---")
    elif hand["street"] == "Turn":
        hand["street"] = "River"
        hand["board"].append(hand["deck"].pop())
        hand["log"].append("--- RIVER DEALT ---")
    elif hand["street"] == "River":
        resolve_sim_hand(hand)
        return

    n_p = len(hand["players"])
    hand["turn_pos"] = 1 % n_p


def decide_bot_action(bot: dict, hand: dict) -> tuple:
    seats = st.session_state.sim_seats
    stack = seats[bot["seat_idx"]]["stack"]
    to_call = round(max(0.0, hand["current_bet"] - bot["bet"]), 2)
    pot = hand["pot"]
    active_opps = sum(1 for p in hand["players"] if not p["folded"] and p["seat_idx"] != bot["seat_idx"])
    rng = random.Random()

    if hand["street"] == "Preflop":
        strength = preflop_hand_strength(bot["hole"])
        if bot["style"] == "LAG Maniac" and is_72_offsuit(bot["hole"]) and rng.random() < 0.45:
            strength = 0.72
        if "CO" in bot["pos"] or "BTN" in bot["pos"]:
            strength = min(1.0, strength + 0.08)

        if to_call == 0.0:
            if strength >= (1.0 - bot["pfr"]) and stack > 0.20:
                raise_to = round(min(stack + bot["bet"], 0.30), 2)
                return ("raise", raise_to)
            return ("check", 0.0)
        else:
            if to_call <= 0.10 and strength >= (1.0 - bot["vpip"]):
                if strength >= (1.0 - bot["pfr"]) and stack > 0.30:
                    return ("raise", round(min(stack + bot["bet"], 0.30), 2))
                return ("call", to_call)
            elif to_call > 0.10:
                if strength >= 0.76 and stack > to_call + 0.25 and rng.random() < bot["agg"]:
                    return ("raise", round(min(stack + bot["bet"], hand["current_bet"] * 2.5), 2))
                elif strength >= (1.0 - bot["vpip"] * 0.65):
                    return ("call", to_call)
                return ("fold", 0.0)
            return ("fold", 0.0)

    eq = estimate_equity_mc(bot["hole"], hand["board"], num_opponents=active_opps, trials=120)
    if bot["style"] == "Calling Station":
        eq = min(1.0, eq + 0.14)
    elif bot["style"] == "Tight Nit":
        eq = max(0.0, eq - 0.06)

    if to_call == 0.0:
        if eq >= 0.58 and stack > 0.05:
            bet_sz = round(min(stack, max(0.10, pot * 0.60)), 2)
            return ("raise", bet_sz)
        elif eq >= 0.28 and rng.random() < (bot["agg"] * 0.42) and stack > 0.05:
            bet_sz = round(min(stack, max(0.10, pot * 0.50)), 2)
            return ("raise", bet_sz)
        return ("check", 0.0)
    else:
        req_eq = to_call / (pot + to_call)
        if bot["style"] == "GTO Shark":
            h_stats = st.session_state.sim_hero_stats
            hero_vpip = (h_stats["vpip"] / h_stats["hands"]) if h_stats["hands"] > 2 else 0.28
            if hero_vpip > 0.42:
                eq = min(1.0, eq + 0.08)

        if eq >= 0.75 and stack > to_call + 0.20 and rng.random() < bot["agg"]:
            raise_to = round(min(stack + bot["bet"], hand["current_bet"] * 2.4), 2)
            return ("raise", raise_to)
        elif eq >= req_eq - 0.03:
            return ("call", to_call)
        return ("fold", 0.0)


def record_hero_decision_grade(hand: dict, hero_p: dict, action: str, to_call: float):
    """Grades Hero's action on the street against pot odds and Monte Carlo equity."""
    opp_in = sum(1 for p in hand["players"] if not p["folded"] and not p["is_hero"])
    if opp_in == 0:
        return
    if hand["street"] == "Preflop":
        eq = preflop_hand_strength(hero_p["hole"])
    else:
        eq = estimate_equity_mc(hero_p["hole"], hand["board"], num_opponents=opp_in, trials=120)

    req_eq = (to_call / (hand["pot"] + to_call)) if to_call > 0 else 0.0
    if action == "fold":
        if to_call > 0 and eq < req_eq:
            grade = f"✅ {hand['street']}: Disciplined Fold (Equity {eq*100:.0f}% < {req_eq*100:.0f}% odds)"
        else:
            grade = f"⚠️ {hand['street']}: Tight Fold (Had {eq*100:.0f}% equity)"
    elif action == "call":
        if eq >= req_eq - 0.03:
            grade = f"✅ {hand['street']}: +EV Call (Equity {eq*100:.0f}% vs {req_eq*100:.0f}% required)"
        else:
            grade = f"❌ {hand['street']}: -EV Call Leak (Equity {eq*100:.0f}% < {req_eq*100:.0f}% required)"
    elif action == "raise":
        if eq >= 0.52 or is_72_offsuit(hero_p["hole"]):
            grade = f"✅ {hand['street']}: Strong Value/Bounty Raise (Equity {eq*100:.0f}%)"
        else:
            grade = f"🎲 {hand['street']}: Semi-Bluff / Aggression ({eq*100:.0f}% equity)"
    else:
        grade = f"➖ {hand['street']}: Check ({eq*100:.0f}% equity)"

    hand["hero_grades"].append(grade)


def apply_player_action(hand: dict, p_idx: int, action: str, amount: float = 0.0):
    seats = st.session_state.sim_seats
    p = hand["players"][p_idx]
    s_idx = p["seat_idx"]
    stack = seats[s_idx]["stack"]
    to_call = round(max(0.0, hand["current_bet"] - p["bet"]), 2)

    if p["is_hero"]:
        record_hero_decision_grade(hand, p, action, to_call)

    if action == "fold":
        p["folded"] = True
        p["last_action"] = "Fold"
        hand["acted_this_street"].add(p_idx)
        hand["log"].append(f"{p['name']} ({p['pos']}) folds.")
    elif action == "check":
        p["last_action"] = "Check"
        hand["acted_this_street"].add(p_idx)
        hand["log"].append(f"{p['name']} ({p['pos']}) checks.")
    elif action == "call":
        pay = round(min(stack, to_call), 2)
        seats[s_idx]["stack"] = round(stack - pay, 2)
        p["bet"] = round(p["bet"] + pay, 2)
        p["total_in"] = round(p["total_in"] + pay, 2)
        hand["pot"] = round(hand["pot"] + pay, 2)
        if seats[s_idx]["stack"] == 0:
            p["all_in"] = True
        p["last_action"] = f"Call ${pay:.2f}"
        hand["acted_this_street"].add(p_idx)
        hand["log"].append(f"{p['name']} ({p['pos']}) calls ${pay:.2f}.")
    elif action == "raise":
        max_possible = round(stack + p["bet"], 2)
        target_bet = round(min(max_possible, max(amount, min(max_possible, hand["current_bet"] + 0.05))), 2)
        add_amt = round(max(0.0, target_bet - p["bet"]), 2)
        seats[s_idx]["stack"] = round(stack - add_amt, 2)
        p["bet"] = target_bet
        p["total_in"] = round(p["total_in"] + add_amt, 2)
        hand["pot"] = round(hand["pot"] + add_amt, 2)
        hand["current_bet"] = target_bet
        if seats[s_idx]["stack"] == 0:
            p["all_in"] = True
        hand["acted_this_street"] = {p_idx}
        verb = "All-In" if seats[s_idx]["stack"] == 0 else ("Bets" if to_call == 0 else "Raises to")
        p["last_action"] = f"{verb} ${target_bet:.2f}"
        hand["log"].append(f"{p['name']} ({p['pos']}) {verb.lower()} ${target_bet:.2f}.")

        if p["is_hero"] and hand["street"] == "Flop" and hand["hero_was_pfr"] and not hand["hero_cbet_logged"]:
            st.session_state.sim_hero_stats["cbet_made"] += 1
            hand["hero_cbet_logged"] = True


def advance_sim_until_hero_or_end():
    """Runs bot turns until Hero needs to act—or runs the entire rest of the hand out if Hero folded!"""
    hand = st.session_state.sim_hand
    if not hand or hand["finished"]:
        return

    n_p = len(hand["players"])
    safety_counter = 0
    while not hand["finished"] and safety_counter < 120:
        safety_counter += 1
        active = [i for i, p in enumerate(hand["players"]) if not p["folded"]]
        if len(active) <= 1:
            resolve_sim_hand(hand)
            return

        can_act = [i for i in active if not hand["players"][i]["all_in"]]
        all_matched = all(abs(hand["players"][i]["bet"] - hand["current_bet"]) < 0.005 for i in can_act)
        all_acted = all(i in hand["acted_this_street"] for i in can_act)

        if len(can_act) == 0 or (all_matched and all_acted):
            if len(can_act) <= 1:
                resolve_sim_hand(hand)
                return
            advance_street(hand)
            continue

        cur_i = hand["turn_pos"] % n_p
        cur_p = hand["players"][cur_i]

        if cur_p["folded"] or cur_p["all_in"]:
            hand["turn_pos"] = (cur_i + 1) % n_p
            continue

        if cur_p["is_hero"]:
            # Only pause if Hero is still active in the hand; otherwise bots play out the rest!
            return

        act, amt = decide_bot_action(cur_p, hand)
        apply_player_action(hand, cur_i, act, amt)
        hand["turn_pos"] = (cur_i + 1) % n_p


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
    bounties = {p: 0 for p in ROSTER}
    rsvps = {p: "Pending" for p in ROSTER}
    bailouts = {p: False for p in ROSTER}
    live_rebuys = {p: 0 for p in ROSTER}
    props = {}
    hof_entries = []
    ai_sessions = []
    latest_menu = "No menu posted yet for the upcoming session."

    if chat_df.empty:
        return bounties, rsvps, bailouts, [], [], live_rebuys, latest_menu, pd.DataFrame()

    for idx, row in chat_df.iterrows():
        msg = str(row.get("Message", ""))
        sender = str(row.get("Player", ""))
        ts = str(row.get("Timestamp", ""))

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
                "Category": "🏆 League Legend",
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
        elif msg.startswith("[PROP_OPEN]"):
            try:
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
            except Exception:
                pass
        elif msg.startswith("[PROP_SETTLED]"):
            try:
                parts = dict(item.split("=", 1) for item in msg.replace("[PROP_SETTLED]", "").strip().split(" | ") if "=" in item)
                pid = parts.get("ID", "")
                if pid in props:
                    props[pid]["Status"] = "✅ Settled"
                    props[pid]["Winner"] = parts.get("Winner", "—")
            except Exception:
                pass
        elif msg.startswith("[AI_SESSION]"):
            try:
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
                pass

    ai_df = pd.DataFrame(ai_sessions) if ai_sessions else pd.DataFrame(
        columns=["Timestamp", "Player", "Table Lineup", "Hands", "Won", "Net ($)", "VPIP %", "PFR %", "Flop C-Bet %", "WTSD %", "Won at SD %", "Outcome"]
    )
    return bounties, rsvps, bailouts, list(props.values()), hof_entries, live_rebuys, latest_menu, ai_df


def compute_elo_ratings(ledger: pd.DataFrame) -> dict:
    elos = {p: STARTING_ELO for p in ROSTER}
    if ledger.empty:
        return elos

    sessions = list(dict.fromkeys(ledger["Session"].tolist()))
    k_factor = 24.0
    for s in sessions:
        s_df = ledger[ledger["Session"] == s]
        participants = s_df["Player"].tolist()
        nets = dict(zip(s_df["Player"], s_df["Net"]))
        n = len(participants)
        if n < 2:
            continue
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
    return {p: round(v, 0) for p, v in elos.items()}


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


def compute_deep_player_stats(ledger: pd.DataFrame, bounties: dict, bailouts: dict, season_filter: str = "Season 1") -> pd.DataFrame:
    df_filtered = ledger.copy()
    if not df_filtered.empty and season_filter != "All-Time Career":
        df_filtered = df_filtered[~df_filtered["Session"].astype(str).str.startswith("S2")]

    sessions_ordered = list(dict.fromkeys(df_filtered["Session"].tolist())) if not df_filtered.empty else []
    total_logged_sessions = len(sessions_ordered)
    remaining_season_games = max(0, TOTAL_SEASON_GAMES - total_logged_sessions)
    elo_map = compute_elo_ratings(df_filtered)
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
        win_pct = (win_sessions / games_played * 100.0) if games_played > 0 else 0.0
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


# ==========================================
# 4. PIN AUTHENTICATION GATE
# ==========================================
if "authenticated_user" not in st.session_state:
    st.session_state.authenticated_user = None
    st.session_state.is_admin = False

if not st.session_state.authenticated_user:
    st.markdown('<div class="neon-title">♠️ SEASON 1 POKER LEAGUE HUD</div>', unsafe_allow_html=True)
    st.markdown('<div class="neon-sub">Virtual Bankroll Ledger • Live Blind Clock • Econometric & AI Training Engine</div>', unsafe_allow_html=True)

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

        st.markdown("""
        <div class="install-tip">
            📱 <b>Install as Full-Screen Phone App:</b><br>
            iPhone Safari: Tap <b>Share (□↑) → Add to Home Screen</b><br>
            Android Chrome: Tap <b>Menu (⋮) → Add to Home Screen</b>
        </div>
        """, unsafe_allow_html=True)
    st.stop()

# ==========================================
# 5. MAIN HUD HEADER & DATA LOAD
# ==========================================
user = st.session_state.authenticated_user
is_admin = st.session_state.is_admin

ledger_df = load_ledger()
chat_df = load_chat()
bounty_map, rsvp_map, bailout_map, prop_list, hof_list, live_rebuys_map, latest_menu, ai_sessions_df = parse_chat_metadata(chat_df)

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
    card_cls = "hud-card" if net_val >= 0 else "hud-card-pink"
    val_cls = "hud-val" if net_val >= 0 else "hud-val-pink"
    st.markdown(f'<div class="{card_cls}"><div class="hud-label">Season Net P/L • Elo {user_row["Elo"]}</div><div class="{val_cls}">{fmt_signed_usd(net_val)} ({user_row["BB Net"]:+.0f} BB)</div></div>', unsafe_allow_html=True)
with k3:
    st.markdown(f'<div class="hud-card"><div class="hud-label">Current Rank ({user_row["Move"]})</div><div class="hud-val-white">#{user_rank} of 6</div></div>', unsafe_allow_html=True)
with k4:
    st.markdown(f'<div class="hud-card"><div class="hud-label">Trophy Eligibility</div><div class="hud-val-white">{user_row["Games"]} ({user_row["Eligibility"]})</div></div>', unsafe_allow_html=True)

# Next Game RSVP Quorum & Host Menu Board
with st.expander("📅 Next Game RSVP Quorum & Host Hospitality Menu", expanded=False):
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

    st.markdown(f'<div class="menu-banner">🍽️ <b>Upcoming Host Menu & Drinks:</b> {latest_menu}</div>', unsafe_allow_html=True)
    m_c1, m_c2 = st.columns([4, 1])
    menu_input = m_c1.text_input("Update Menu / Food Notes", placeholder="e.g., Hosting Friday 7 PM — Burgers & wings provided, BYOB!", label_visibility="collapsed")
    if m_c2.button("Post Menu", use_container_width=True) and menu_input.strip():
        new_m = pd.DataFrame([{"Timestamp": datetime.now().strftime("%Y-%m-%d %I:%M %p"), "Player": user, "Message": f"[MENU] {menu_input.strip()}"}])
        conn.update(worksheet="Chat", data=pd.concat([chat_df, new_m], ignore_index=True))
        st.rerun()

# ==========================================
# 6. NAVIGATION TABS
# ==========================================
tab_names = [
    "📊 Leaderboard & Deep Analytics",
    "⏱️ Live Table Tools",
    "🤖 AI Practice Table",
    "🔍 Scouting, Props & What-If",
    "🧮 Hold'em Odds & Ranges",
    "🏆 Hall of Fame & Lore",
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
    st.subheader(f"{season_view} Standings, Elo & Econometric Analytics")
    display_cols = [
        "Move", "Player", "Badges", "Bankroll ($)", "Last Night", "Net P/L ($)",
        "BB Net", "Elo", "King Sessions", "Games", "ROI (%)", "$/Hr", "Win %",
        "Profit Factor", "Sharpe", "Max DD ($)", "Survival %", "Clutch Avg ($)",
        "Best Night ($)", "Volatility (σ)", "Rebuys", "7-2 Bounties", "Eligibility"
    ]
    st.dataframe(stats_df[display_cols], use_container_width=True)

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

    rem_games = max(0, TOTAL_SEASON_GAMES - int(ledger_df["Session"].nunique())) if not ledger_df.empty else TOTAL_SEASON_GAMES
    st.markdown(f"#### 🎲 5,000-Trial Monte Carlo Championship Odds ({rem_games} Games Remaining)")
    mc_df = run_monte_carlo_title_sim(stats_df, rem_games, trials=5000)
    st.dataframe(mc_df, use_container_width=True, hide_index=True)

    st.markdown("#### Bankroll Progression & Statistical Projections")
    if ledger_df.empty:
        st.info("No sessions logged yet. All 6 players start at $100.00 virtual bankroll and 1500 Elo prior to Game 1.")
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
                height=370,
                margin=dict(l=20, r=20, t=20, b=20),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig, use_container_width=True)

            v_col1, v_col2 = st.columns(2)
            with v_col1:
                st.markdown("##### 📦 Session Swing Distribution (Box & Whisker)")
                fig_box = go.Figure()
                for idx, p in enumerate(ROSTER):
                    p_nets = ledger_df[ledger_df["Player"] == p]["Net"].tolist()
                    if p_nets:
                        fig_box.add_trace(go.Box(
                            y=p_nets,
                            name=p,
                            marker_color=neon_palette[idx % len(neon_palette)],
                            boxmean=True,
                        ))
                fig_box.add_hline(y=0.0, line_dash="dash", line_color="#64748B")
                fig_box.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(17,24,39,0.65)",
                    font=dict(color="#E2E8F0"),
                    yaxis_title="Session Net ($)",
                    height=330,
                    margin=dict(l=15, r=15, t=15, b=15),
                    showlegend=False,
                )
                st.plotly_chart(fig_box, use_container_width=True)

            with v_col2:
                st.markdown("##### 🔥 Rivalry Correlation Matrix (Net Swing Co-Movement)")
                piv_net = ledger_df.pivot_table(index="Session", columns="Player", values="Net", aggfunc="sum").reindex(columns=ROSTER)
                if len(piv_net) >= 2:
                    corr_mat = piv_net.corr().fillna(0.0).round(2)
                    fig_hm = go.Figure(data=go.Heatmap(
                        z=corr_mat.values,
                        x=ROSTER,
                        y=ROSTER,
                        colorscale=[[0.0, "#F472B6"], [0.5, "#1E293B"], [1.0, "#00F5D4"]],
                        zmin=-1.0,
                        zmax=1.0,
                        text=corr_mat.values,
                        texttemplate="%{text}",
                    ))
                    fig_hm.update_layout(
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="rgba(17,24,39,0.65)",
                        font=dict(color="#E2E8F0"),
                        height=330,
                        margin=dict(l=15, r=15, t=15, b=15),
                    )
                    st.plotly_chart(fig_hm, use_container_width=True)
                else:
                    st.info("Log at least 2 sessions to unlock the 6×6 Rivalry Correlation Heatmap.")

            st.markdown("##### 📈 End-of-Season Projection Cone & Risk-of-Ruin Model")
            proj_rows = []
            for _, r in stats_df.iterrows():
                cur_br = r["_bankroll_num"]
                mu = r["Avg Net ($)"]
                sigma = max(r["_std_num"], 5.0)
                exp_final = round(cur_br + mu * rem_games, 2)
                cone_sd = sigma * math.sqrt(rem_games) if rem_games > 0 else 0.0
                low_1sd = round(exp_final - cone_sd, 2)
                high_1sd = round(exp_final + cone_sd, 2)
                if rem_games == 0:
                    ror_pct = 100.0 if cur_br < BUYIN_AMOUNT else 0.0
                else:
                    z_score = (BUYIN_AMOUNT - exp_final) / cone_sd if cone_sd > 0 else -10.0
                    ror_pct = round(normal_cdf(z_score) * 100.0, 1)
                proj_rows.append({
                    "Player": r["Player"],
                    "Current BR": f"${cur_br:.2f}",
                    "Avg Net/Game": fmt_signed_usd(mu),
                    "Projected Final BR": f"${exp_final:.2f}",
                    "1σ Range (Games Left)": f"${low_1sd:.2f} to ${high_1sd:.2f}",
                    "Insolvency Risk (<$10)": f"{ror_pct:.1f}%",
                })
            st.dataframe(pd.DataFrame(proj_rows), use_container_width=True, hide_index=True)
        else:
            st.line_chart(prog_df.pivot(index="Stage", columns="Player", values="Bankroll"))

        with st.expander("View Full Session Ledger History"):
            st.dataframe(ledger_df, use_container_width=True, hide_index=True)

# ------------------------------------------
# TAB 2: LIVE TABLE TOOLS
# ------------------------------------------
with tabs[1]:
    t_col1, t_col2 = st.columns([1.25, 1])

    with t_col1:
        st.subheader("⏱️ 3-Hour Blind Clock & Table Soundboard")
        components.html(
            """
            <style>
                @keyframes pulseFlash {
                    0% { box-shadow: 0 0 10px #00F5D4; border-color: #00F5D4; }
                    50% { box-shadow: 0 0 42px #F472B6; border-color: #F472B6; }
                    100% { box-shadow: 0 0 10px #00F5D4; border-color: #00F5D4; }
                }
                .flash-active { animation: pulseFlash 0.85s infinite; }
                .sb-btn {
                    background: #0F172A;
                    color: #E2E8F0;
                    border: 1px solid #38BDF8;
                    border-radius: 8px;
                    padding: 6px 10px;
                    font-size: 0.76rem;
                    font-weight: 700;
                    cursor: pointer;
                }
                .sb-btn:hover { background: #1E293B; border-color: #00F5D4; color: #00F5D4; }
            </style>
            <div id="clock-shell" style="background:linear-gradient(135deg,#0F172A,#1E293B);border:2px solid #00F5D4;border-radius:16px;padding:18px;text-align:center;font-family:sans-serif;box-shadow:0 0 24px rgba(0,245,212,0.16);color:#E2E8F0;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
                    <span id="lvl-banner" style="font-size:0.80rem;font-weight:700;color:#38BDF8;letter-spacing:0.07em;text-transform:uppercase;">LEVEL 1 • HOUR 1 (100 BB DEEP)</span>
                    <button id="mute-btn" onclick="toggleMute()" style="background:#0F172A;color:#00F5D4;border:1px solid #38BDF8;border-radius:6px;padding:3px 8px;font-size:0.75rem;cursor:pointer;">🔊 Sound On</button>
                </div>
                <div id="clock-display" style="font-size:3.1rem;font-weight:900;font-family:monospace;color:#00F5D4;letter-spacing:0.06em;margin:6px 0;">03:00:00</div>
                <div id="blinds-txt" style="font-size:1.12rem;font-weight:800;color:#F8FAFC;">Blinds: $0.05 / $0.10 (1 Red / 2 Red)</div>
                <div id="rebuy-txt" style="font-size:0.86rem;color:#F472B6;margin-top:6px;">🟢 Rebuy Window Open (90m left)</div>
                <div style="margin-top:12px;display:flex;gap:8px;justify-content:center;">
                    <button onclick="startClock()" style="background:#00F5D4;color:#05080F;border:none;border-radius:8px;padding:8px 16px;font-weight:800;cursor:pointer;">▶️ Start</button>
                    <button onclick="pauseClock()" style="background:#1E293B;color:#E2E8F0;border:1px solid #475569;border-radius:8px;padding:8px 16px;font-weight:700;cursor:pointer;">⏸️ Pause</button>
                    <button onclick="resetClock()" style="background:#1E293B;color:#F472B6;border:1px solid #F472B6;border-radius:8px;padding:8px 16px;font-weight:700;cursor:pointer;">⏹️ Reset</button>
                </div>
                <div style="margin-top:14px;padding-top:10px;border-top:1px solid rgba(148,163,184,0.2);">
                    <div style="font-size:0.70rem;color:#94A3B8;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:6px;">Table Alert Soundboard</div>
                    <div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:center;">
                        <button class="sb-btn" onclick="playFx('bomb')">💣 Bomb Pot ($0.25)</button>
                        <button class="sb-btn" onclick="playFx('rebuy')">🔒 Rebuys Closed</button>
                        <button class="sb-btn" onclick="playFx('bounty')">🎯 7-2 Bounty!</button>
                        <button class="sb-btn" onclick="playFx('orbit')">🚨 Final Orbit</button>
                    </div>
                </div>
            </div>
            <script>
                const TOTAL_SEC = 10800;
                let timerId = null;
                let announced = {};
                let isMuted = localStorage.getItem("poker_clock_muted") === "true";

                function updateMuteBtn() {
                    document.getElementById("mute-btn").innerText = isMuted ? "🔇 Muted" : "🔊 Sound On";
                }
                function toggleMute() {
                    isMuted = !isMuted;
                    localStorage.setItem("poker_clock_muted", String(isMuted));
                    updateMuteBtn();
                }

                function playTone(freqs, dur = 0.25) {
                    const shell = document.getElementById("clock-shell");
                    shell.classList.add("flash-active");
                    setTimeout(() => shell.classList.remove("flash-active"), 3500);
                    if (isMuted) return;
                    try {
                        const ctx = new (window.AudioContext || window.webkitAudioContext)();
                        freqs.forEach((f, i) => {
                            const osc = ctx.createOscillator();
                            const gain = ctx.createGain();
                            osc.type = "triangle";
                            osc.frequency.value = f;
                            osc.connect(gain);
                            gain.connect(ctx.destination);
                            const start = ctx.currentTime + i * 0.16;
                            osc.start(start);
                            gain.gain.exponentialRampToValueAtTime(0.0001, start + dur);
                            osc.stop(start + dur);
                        });
                    } catch (e) {}
                }

                function playFx(type) {
                    if (type === "bomb") playTone([440, 660, 880], 0.35);
                    if (type === "rebuy") playTone([520, 390], 0.4);
                    if (type === "bounty") playTone([587, 784, 1046], 0.3);
                    if (type === "orbit") playTone([880, 880, 660], 0.45);
                }

                function triggerAlert(key, freqs) {
                    if (announced[key]) return;
                    announced[key] = true;
                    playTone(freqs, 0.45);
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
                        triggerAlert("end", [880, 880, 660]);
                    } else if (elapsedMins < 60) {
                        banner.innerText = "LEVEL 1 • HOUR 1 (100 BB DEEP)";
                        banner.style.color = "#38BDF8";
                        blinds.innerText = "Blinds: $0.05 / $0.10 (1 Red / 2 Red)";
                        rebuy.innerText = `🟢 Rebuy Window Open (${Math.ceil(90 - elapsedMins)}m left)`;
                    } else if (elapsedMins < 120) {
                        banner.innerText = "LEVEL 2 • HOUR 2 (💣 $0.25 BOMB POT AT START)";
                        banner.style.color = "#00F5D4";
                        blinds.innerText = "Blinds: $0.10 / $0.20 (2 Red / 4 Red)";
                        triggerAlert("h2", [440, 660, 880]);
                        if (elapsedMins < 90) {
                            rebuy.innerText = `🟢 Rebuy Window Open (${Math.ceil(90 - elapsedMins)}m left)`;
                        } else {
                            rebuy.innerText = "🔒 Rebuy Window Closed (90m Passed)";
                            triggerAlert("rebuy", [520, 390]);
                        }
                    } else {
                        banner.innerText = "LEVEL 3 • HOUR 3 (💣 $0.25 BOMB POT + COLOR UP REDS)";
                        banner.style.color = "#C084FC";
                        blinds.innerText = "Blinds: $0.25 / $0.50 (1 Blue / 2 Blue)";
                        rebuy.innerText = "🔒 Rebuy Window Closed";
                        triggerAlert("h3", [440, 660, 880]);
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
            height=305,
        )

        st.markdown("---")
        st.subheader("🏧 Live In-Game Rebuy & Chip Case Banker")
        st.caption("Log a $10.00 rebuy during the first 90 minutes (issue 1 Black + 5 Green or 2 Black from case). Auto-syncs to the end-of-night audit.")
        active_rsvps = sum(1 for p in ROSTER if rsvp_map.get(p) != "🔴 Out")
        live_reb_total = sum(live_rebuys_map.values())
        expected_table_bank = (active_rsvps + live_reb_total) * BUYIN_AMOUNT
        st.info(f"**Live Table Bank:** ${expected_table_bank:.2f} ({active_rsvps} players + {live_reb_total} live rebuys)")

        rb_cols = st.columns(3)
        for idx, p in enumerate(ROSTER):
            with rb_cols[idx % 3]:
                has_reb = live_rebuys_map.get(p, 0) >= 1
                lbl = f"✅ {p} (1/1 Used)" if has_reb else f"+1 Rebuy: {p}"
                if st.button(lbl, key=f"live_rb_{p}", disabled=has_reb, use_container_width=True):
                    new_rb = pd.DataFrame([{
                        "Timestamp": datetime.now().strftime("%Y-%m-%d %I:%M %p"),
                        "Player": user,
                        "Message": f"[REBUY_LIVE] Player={p} took $10.00 rebuy (Issue 1 Black + 5 Green)",
                    }])
                    conn.update(worksheet="Chat", data=pd.concat([chat_df, new_rb], ignore_index=True))
                    st.rerun()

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
        st.subheader("🎯 Live 7-2 Bounty & Hall of Fame Logger")
        hl_type = st.selectbox("Event Type", [
            "7-2 Offsuit Bounty Win ($0.25/player)",
            "Hall of Fame Pot / Bad Beat Legend",
            "General Table Highlight"
        ])
        hl_note = st.text_input("Quick Details", placeholder="e.g., Shoved 7♠2♦ on the river and got folds!")
        if st.button("Post Highlight to League Feed", use_container_width=True):
            if hl_type.startswith("7-2"):
                prefix = "[7-2 BOUNTY] 🎯"
            elif hl_type.startswith("Hall"):
                prefix = "[HALL_OF_FAME] 🏆"
            else:
                prefix = "[HIGHLIGHT] 🔥"
            detail = hl_note.strip() if hl_note.strip() else "Took down a legendary pot!"
            existing_chat = load_chat()
            new_row = pd.DataFrame([{
                "Timestamp": datetime.now().strftime("%Y-%m-%d %I:%M %p"),
                "Player": user,
                "Message": f"{prefix} {detail}",
            }])
            conn.update(worksheet="Chat", data=pd.concat([existing_chat, new_row], ignore_index=True))
            st.success("Logged to Leaderboard, Hall of Fame & League Chat!")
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
# TAB 3: RDR2-STYLE CONTINUOUS 6-MAX AI TABLE + USER LOGS & COACH
# ------------------------------------------
with tabs[2]:
    st.subheader("🤖 Solo 6-Max AI Practice Studio ($0.05 / $0.10 • Play Until Busted)")
    st.caption("Continuous RDR2-style 6-max table with League Clones, Scenario Drills, full hand runouts even when you fold, street-by-street grading, and career leak coaching.")

    cfg_c1, cfg_c2, cfg_c3, cfg_c4, cfg_c5 = st.columns([1.45, 1.45, 0.9, 0.95, 0.95])
    preset_choice = cfg_c1.selectbox(
        "AI Lineup",
        ["League Clones (Real Roster)", "Mixed League Table", "Casual Home Game", "Balanced 6-Max", "Shark Tank"],
        key="ai_preset_select",
    )
    scenario_choice = cfg_c2.selectbox(
        "Practice Mode / Drill",
        ["Standard 6-Max Cash", "💣 Hourly Bomb Pot Drill", "🎯 7-2 Bounty Bluff Challenge", "⚡ 20 BB Short-Stack Drill"],
        key="ai_scenario_select",
    )

    if (
        "sim_seats" not in st.session_state
        or st.session_state.get("sim_preset") != preset_choice
        or st.session_state.get("sim_scenario") != scenario_choice
        or "cbet_opp" not in st.session_state.get("sim_hero_stats", {})
    ):
        init_ai_trainer_state(preset_choice, user, stats_df, scenario_choice)

    if cfg_c3.button("New Session", use_container_width=True):
        init_ai_trainer_state(preset_choice, user, stats_df, scenario_choice)
        start_new_sim_hand()
        st.rerun()

    hand = st.session_state.sim_hand
    deal_lbl = "Start & Deal 🃏" if not hand else ("Next Hand ▶️" if hand["finished"] else "Re-Deal")
    if cfg_c4.button(deal_lbl, type="primary", use_container_width=True, disabled=bool(st.session_state.get("sim_game_over"))):
        start_new_sim_hand()
        st.rerun()

    hs = st.session_state.sim_hero_stats
    hero_seat = st.session_state.sim_seats[0]
    start_stk = st.session_state.get("sim_start_stack", 10.00)
    surviving_bots = sum(1 for s in st.session_state.sim_seats[1:] if s["stack"] >= 0.05)
    vpip_pct = round(hs["vpip"] / hs["hands"] * 100.0, 1) if hs["hands"] else 0.0
    pfr_pct = round(hs["pfr"] / hs["hands"] * 100.0, 1) if hs["hands"] else 0.0
    cbet_pct = round(hs["cbet_made"] / hs["cbet_opp"] * 100.0, 1) if hs["cbet_opp"] else 0.0
    wtsd_pct = round(hs["wtsd"] / hs["saw_flop"] * 100.0, 1) if hs["saw_flop"] else 0.0
    wsd_pct = round(hs["wsd_won"] / hs["wtsd"] * 100.0, 1) if hs["wtsd"] else 0.0
    session_net = round(hero_seat["stack"] - start_stk, 2)

    can_save_session = hs["hands"] >= 1 and not st.session_state.get("sim_session_saved", False)
    if cfg_c5.button("💾 Save Log", use_container_width=True, disabled=not can_save_session, help="Saves this practice session's stats to your personal training log"):
        outcome_lbl = "Cleared Table" if surviving_bots == 0 else ("Busted Out" if hero_seat["stack"] < 0.05 else "Active Exit")
        log_msg = (
            f"[AI_SESSION] Player={user} | Preset={preset_choice} ({scenario_choice}) | Hands={hs['hands']} | Won={hs['won']} | "
            f"Net={session_net:+.2f} | VPIP={vpip_pct} | PFR={pfr_pct} | CBet={cbet_pct} | "
            f"WTSD={wtsd_pct} | WonSD={wsd_pct} | Outcome={outcome_lbl}"
        )
        new_ai_row = pd.DataFrame([{"Timestamp": datetime.now().strftime("%Y-%m-%d %I:%M %p"), "Player": user, "Message": log_msg}])
        conn.update(worksheet="Chat", data=pd.concat([chat_df, new_ai_row], ignore_index=True))
        st.session_state.sim_session_saved = True
        st.success(f"Saved {user}'s {hs['hands']}-hand practice session ({fmt_signed_usd(session_net)}) to your permanent Training Log!")
        st.rerun()

    m_s1, m_s2, m_s3, m_s4 = st.columns(4)
    m_s1.markdown(f'<div class="hud-card"><div class="hud-label">Practice Stack ({surviving_bots} Bots Left)</div><div class="hud-val">${hero_seat["stack"]:.2f} ({fmt_signed_usd(session_net)})</div></div>', unsafe_allow_html=True)
    m_s2.markdown(f'<div class="hud-card"><div class="hud-label">Hands Played / Won</div><div class="hud-val-white">{hs["hands"]} / {hs["won"]}</div></div>', unsafe_allow_html=True)
    m_s3.markdown(f'<div class="hud-card"><div class="hud-label">VPIP / PFR (Target 24% / 19%)</div><div class="hud-val">{vpip_pct}% / {pfr_pct}%</div></div>', unsafe_allow_html=True)
    m_s4.markdown(f'<div class="hud-card"><div class="hud-label">C-Bet / WTSD / Won SD</div><div class="hud-val-white">{cbet_pct}% / {wtsd_pct}% / {wsd_pct}%</div></div>', unsafe_allow_html=True)

    if st.session_state.get("sim_game_over"):
        st.warning(st.session_state.sim_game_over)

    if not hand:
        st.info("Click **Start & Deal 🃏** above to sit at the 6-max table and play continuously until busted.")
    else:
        in_hand_map = {p["seat_idx"]: p for p in hand["players"]}
        b_cols = st.columns(5)
        for idx, seat_idx in enumerate(range(1, 6)):
            seat_obj = st.session_state.sim_seats[seat_idx]
            bp = in_hand_map.get(seat_idx)
            with b_cols[idx]:
                if not bp and seat_obj["stack"] < 0.05:
                    st.markdown(f'<div class="bot-card-folded"><div style="font-size:0.72rem;color:#F472B6;font-weight:700;">ELIMINATED</div><div style="font-size:0.95rem;font-weight:800;color:#94A3B8;">{seat_obj["name"]}</div><div style="font-size:0.85rem;color:#F472B6;font-weight:700;">$0.00 (BUSTED)</div></div>', unsafe_allow_html=True)
                elif bp:
                    cls_name = "bot-card-folded" if bp["folded"] else "bot-card"
                    show_cards = hand["finished"] and not bp["folded"]
                    cards_mini = render_playing_cards_html(bp["hole"], hidden=not show_cards)
                    st.markdown(f'<div class="{cls_name}"><div style="font-size:0.72rem;color:#38BDF8;font-weight:700;">{bp["pos"]} • {bp["style"]}</div><div style="font-size:0.95rem;font-weight:800;color:#F8FAFC;">{bp["name"]}</div><div style="font-size:0.85rem;color:#00F5D4;font-weight:700;margin-bottom:6px;">${seat_obj["stack"]:.2f}</div>{cards_mini}<div style="font-size:0.78rem;color:#FBBF24;margin-top:6px;font-weight:700;">{bp["last_action"]}</div></div>', unsafe_allow_html=True)

        board_html = render_playing_cards_html(hand["board"], hidden=False)
        st.markdown(f'<div class="felt-box"><div style="font-size:0.78rem;color:#A7F3D0;letter-spacing:0.1em;font-weight:700;text-transform:uppercase;">{hand["street"]} • CURRENT BET: ${hand["current_bet"]:.2f}</div><div style="font-size:1.85rem;font-weight:900;color:#F8FAFC;margin:4px 0 10px 0;">POT: ${hand["pot"]:.2f}</div>{board_html}</div>', unsafe_allow_html=True)

        if hand["finished"]:
            st.success(hand["result_banner"])
            if hand.get("hero_grades"):
                grades_html = "<br>".join(hand["hero_grades"])
                st.markdown(f'<div class="grade-card"><div class="hud-label">📋 HAND DECISION REPORT CARD</div><div style="font-size:0.9rem;color:#E2E8F0;margin-top:4px;">{grades_html}</div></div>', unsafe_allow_html=True)
            if not st.session_state.get("sim_game_over"):
                if st.button("Deal Next Hand ▶️", type="primary", use_container_width=True, key="next_hand_bottom"):
                    start_new_sim_hand()
                    st.rerun()

        hero_p = next((p for p in hand["players"] if p["is_hero"]), None)
        if hero_p:
            h_left, h_right = st.columns([1, 1.55])
            with h_left:
                bounty_tag = " 🎯 (7-2 BOUNTY HAND!)" if is_72_offsuit(hero_p["hole"]) else ""
                fold_tag = " [FOLDED — WATCHING RUNOUT]" if hero_p["folded"] else ""
                st.markdown(f"**Your Hand ({hero_p['pos']}){bounty_tag}{fold_tag}**")
                st.markdown(render_playing_cards_html(hero_p["hole"], hidden=False), unsafe_allow_html=True)

            with h_right:
                if not hand["finished"] and not hero_p["folded"] and not hero_p["all_in"]:
                    to_call = round(max(0.0, hand["current_bet"] - hero_p["bet"]), 2)
                    hero_stack = st.session_state.sim_seats[0]["stack"]
                    max_total_bet = round(hero_stack + hero_p["bet"], 2)
                    min_total_bet = round(min(max_total_bet, max(0.10, hand["current_bet"] + 0.10)), 2)

                    st.markdown(f"**Your Turn** — Stack: `${hero_stack:.2f}` • To Call: `${to_call:.2f}`")

                    # Quick-Bet Preset Buttons (1/2 Pot, 3/4 Pot, Pot) + Exact $0.05 Slider
                    slider_key = f"bet_slider_{st.session_state.sim_hand_num}_{hand['street']}_{len(hand['log'])}"
                    if hero_stack > to_call and max_total_bet > min_total_bet:
                        qb1, qb2, qb3 = st.columns(3)
                        half_pot_val = round(min(max_total_bet, max(min_total_bet, hand["current_bet"] + hand["pot"] * 0.50)), 2)
                        three_q_val = round(min(max_total_bet, max(min_total_bet, hand["current_bet"] + hand["pot"] * 0.75)), 2)
                        full_pot_val = round(min(max_total_bet, max(min_total_bet, hand["current_bet"] + hand["pot"])), 2)

                        if qb1.button(f"½ Pot (${half_pot_val:.2f})", use_container_width=True):
                            st.session_state[slider_key] = float(half_pot_val)
                        if qb2.button(f"¾ Pot (${three_q_val:.2f})", use_container_width=True):
                            st.session_state[slider_key] = float(three_q_val)
                        if qb3.button(f"Pot (${full_pot_val:.2f})", use_container_width=True):
                            st.session_state[slider_key] = float(full_pot_val)

                        default_slider_val = float(round(min(max_total_bet, max(min_total_bet, hand["pot"] * 0.65)), 2))
                        custom_bet = st.slider(
                            "Exact Total Bet / Raise Amount ($)",
                            min_value=float(min_total_bet),
                            max_value=float(max_total_bet),
                            value=default_slider_val,
                            step=0.05,
                            format="$%.2f",
                            key=slider_key,
                        )
                    else:
                        custom_bet = min_total_bet

                    act_c1, act_c2, act_c3, act_c4 = st.columns(4)
                    if act_c1.button("Fold", use_container_width=True):
                        apply_player_action(hand, hand["turn_pos"] % len(hand["players"]), "fold")
                        hand["turn_pos"] = (hand["turn_pos"] + 1) % len(hand["players"])
                        advance_sim_until_hero_or_end()
                        st.rerun()

                    call_lbl = "Check" if to_call == 0 else f"Call ${min(hero_stack, to_call):.2f}"
                    if act_c2.button(call_lbl, type="primary", use_container_width=True):
                        if to_call > 0 and hand["street"] == "Preflop" and not hand["hero_vpip_logged"]:
                            st.session_state.sim_hero_stats["vpip"] += 1
                            hand["hero_vpip_logged"] = True
                        act_type = "check" if to_call == 0 else "call"
                        apply_player_action(hand, hand["turn_pos"] % len(hand["players"]), act_type)
                        hand["turn_pos"] = (hand["turn_pos"] + 1) % len(hand["players"])
                        advance_sim_until_hero_or_end()
                        st.rerun()

                    bet_verb = "Bet" if to_call == 0 else "Raise to"
                    if act_c3.button(f"{bet_verb} ${custom_bet:.2f}", use_container_width=True, disabled=hero_stack <= to_call):
                        if hand["street"] == "Preflop":
                            if not hand["hero_vpip_logged"]:
                                st.session_state.sim_hero_stats["vpip"] += 1
                                hand["hero_vpip_logged"] = True
                            if not hand["hero_pfr_logged"]:
                                st.session_state.sim_hero_stats["pfr"] += 1
                                hand["hero_pfr_logged"] = True
                            hand["hero_was_pfr"] = True
                        apply_player_action(hand, hand["turn_pos"] % len(hand["players"]), "raise", custom_bet)
                        hand["turn_pos"] = (hand["turn_pos"] + 1) % len(hand["players"])
                        advance_sim_until_hero_or_end()
                        st.rerun()

                    if act_c4.button(f"All-In ${max_total_bet:.2f}", use_container_width=True, disabled=hero_stack <= 0):
                        if hand["street"] == "Preflop":
                            if not hand["hero_vpip_logged"]:
                                st.session_state.sim_hero_stats["vpip"] += 1
                                hand["hero_vpip_logged"] = True
                            if not hand["hero_pfr_logged"]:
                                st.session_state.sim_hero_stats["pfr"] += 1
                                hand["hero_pfr_logged"] = True
                            hand["hero_was_pfr"] = True
                        apply_player_action(hand, hand["turn_pos"] % len(hand["players"]), "raise", max_total_bet)
                        hand["turn_pos"] = (hand["turn_pos"] + 1) % len(hand["players"])
                        advance_sim_until_hero_or_end()
                        st.rerun()

                with st.expander("🎓 Live Hand Equity & Pot-Odds Advisor", expanded=False):
                    opp_in = sum(1 for p in hand["players"] if not p["folded"] and not p["is_hero"])
                    hero_eq = estimate_equity_mc(hero_p["hole"], hand["board"], num_opponents=opp_in, trials=200) * 100.0
                    to_call_c = round(max(0.0, hand["current_bet"] - hero_p["bet"]), 2)
                    req_eq_c = (to_call_c / (hand["pot"] + to_call_c) * 100.0) if to_call_c > 0 else 0.0
                    cur_rank_name = HAND_RANK_NAMES[eval_best_hand(hero_p["hole"] + hand["board"])[0]] if len(hand["board"]) >= 3 else "Preflop Hole Cards"
                    st.markdown(f"""
                    * **Current Made Hand:** {cur_rank_name}
                    * **Estimated Win Equity (vs. {opp_in} active):** `{hero_eq:.1f}%`
                    * **Required Pot Odds to Call:** `{req_eq_c:.1f}%`
                    * **Advisor Verdict:** {"+EV Continue / Value Bet" if hero_eq >= req_eq_c else "Caution: Equity trails pot odds unless semi-bluffing."}
                    """)

        with st.expander("📜 Live Hand Action Log (Includes Post-Fold Bot Runouts)", expanded=False):
            for entry in hand["log"][-14:]:
                st.caption(entry)

    # ==========================================
    # PER-USER PRACTICE LOGS, POSITIONAL SPLITS & AI COACH
    # ==========================================
    st.markdown("---")
    st.subheader(f"📈 {user}'s Career AI Practice Logs, Positional Stats & Leak Coach")
    log_scope = st.radio("View Logs For", [f"My Profile ({user})", "All League Players"], horizontal=True)

    user_ai_df = ai_sessions_df[ai_sessions_df["Player"] == user].copy() if not ai_sessions_df.empty else pd.DataFrame()
    view_ai_df = user_ai_df if log_scope.startswith("My Profile") else ai_sessions_df.copy()

    pos_dict = hs.get("pos_net", {})
    if any(abs(v) > 0.001 for v in pos_dict.values()):
        st.markdown("##### Current Session Net P/L by Table Position")
        p_cols = st.columns(6)
        for idx, pos_lbl in enumerate(["BTN", "CO", "HJ", "UTG", "SB", "BB"]):
            val = pos_dict.get(pos_lbl, 0.0)
            p_cols[idx].metric(pos_lbl, fmt_signed_usd(val))

    st.markdown("##### 🧠 Personalized AI Leak Finder & Strategy Advice")
    coaching_tips = generate_ai_coaching_report(user_ai_df)
    for tip in coaching_tips:
        st.markdown(f'<div class="coach-card">{tip}</div>', unsafe_allow_html=True)

    if view_ai_df.empty:
        st.info("No saved AI practice sessions yet. Play a few hands above and click **💾 Save Log** to build your personal training history!")
    else:
        tot_s = len(view_ai_df)
        tot_h = int(view_ai_df["Hands"].sum())
        tot_n = float(view_ai_df["Net ($)"].sum())
        avg_vpip = round((view_ai_df["VPIP %"] * view_ai_df["Hands"]).sum() / max(1, tot_h), 1)
        avg_pfr = round((view_ai_df["PFR %"] * view_ai_df["Hands"]).sum() / max(1, tot_h), 1)
        avg_cbet = round((view_ai_df["Flop C-Bet %"] * view_ai_df["Hands"]).sum() / max(1, tot_h), 1)

        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Saved Sessions / Hands", f"{tot_s} / {tot_h}")
        s2.metric("Practice Net P/L", fmt_signed_usd(tot_n), delta=f"{(tot_n / 0.10) / max(1, tot_h / 100.0):+.1f} BB/100")
        s3.metric("Career VPIP / PFR", f"{avg_vpip}% / {avg_pfr}%")
        s4.metric("Career Flop C-Bet %", f"{avg_cbet}%")

        if HAS_PLOTLY and len(view_ai_df) >= 2:
            trend_df = view_ai_df.reset_index(drop=True)
            trend_df["Run #"] = [f"Run {i+1}" for i in range(len(trend_df))]
            trend_df["Cum Net ($)"] = trend_df["Net ($)"].cumsum().round(2)

            fig_ai = make_subplots(specs=[[{"secondary_y": True}]])
            fig_ai.add_trace(
                go.Scatter(x=trend_df["Run #"], y=trend_df["Cum Net ($)"], name="Cumulative Net ($)", mode="lines+markers", line=dict(color="#00F5D4", width=3)),
                secondary_y=False,
            )
            fig_ai.add_trace(
                go.Scatter(x=trend_df["Run #"], y=trend_df["VPIP %"], name="VPIP %", mode="lines+markers", line=dict(color="#F472B6", width=2, dash="dot")),
                secondary_y=True,
            )
            fig_ai.add_trace(
                go.Scatter(x=trend_df["Run #"], y=trend_df["PFR %"], name="PFR %", mode="lines+markers", line=dict(color="#38BDF8", width=2, dash="dash")),
                secondary_y=True,
            )
            fig_ai.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(17,24,39,0.65)",
                font=dict(color="#E2E8F0"),
                height=310,
                margin=dict(l=15, r=15, t=20, b=15),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            fig_ai.update_yaxes(title_text="Cumulative Net ($)", secondary_y=False)
            fig_ai.update_yaxes(title_text="VPIP / PFR (%)", secondary_y=True)
            st.plotly_chart(fig_ai, use_container_width=True)

        st.dataframe(view_ai_df.iloc[::-1], use_container_width=True, hide_index=True)

# ------------------------------------------
# TAB 4: SCOUTING, PROP BETS & WHAT-IF
# ------------------------------------------
with tabs[3]:
    st.subheader("🪪 Player Scouting Profile Card")
    scout_player = st.selectbox("Select Player to Scout", ROSTER, index=ROSTER.index(user))
    s_row = stats_df[stats_df["Player"] == scout_player].iloc[0]
    s_rank = int(stats_df[stats_df["Player"] == scout_player].index[0])

    sc_c1, sc_c2, sc_c3, sc_c4 = st.columns(4)
    sc_c1.markdown(f'<div class="hud-card"><div class="hud-label">Rank & Bankroll</div><div class="hud-val">#{s_rank} • ${s_row["Bankroll ($)"]:.2f}</div></div>', unsafe_allow_html=True)
    sc_c2.markdown(f'<div class="hud-card"><div class="hud-label">Elo & Hourly</div><div class="hud-val">{s_row["Elo"]} • ${s_row["$/Hr"]:.2f}/hr</div></div>', unsafe_allow_html=True)
    sc_c3.markdown(f'<div class="hud-card"><div class="hud-label">Profit Factor & Sharpe</div><div class="hud-val-white">{s_row["Profit Factor"]}x • {s_row["Sharpe"]}</div></div>', unsafe_allow_html=True)
    sc_c4.markdown(f'<div class="hud-card-pink"><div class="hud-label">Max Drawdown & Survival</div><div class="hud-val-pink">-${s_row["Max DD ($)"]:.2f} • {s_row["Survival %"]:.0f}%</div></div>', unsafe_allow_html=True)

    st.markdown("---")
    st.subheader("🤝 Side-Bet & Prop Escrow Ledger")
    st.caption("Lock in head-to-head season side wagers or table props. Settled props are tracked here for end-of-season reconciliation.")
    pr_c1, pr_c2 = st.columns([1, 1.3])
    with pr_c1:
        pa_sel = st.selectbox("Side A", ROSTER, index=0, key="prop_a")
        pb_sel = st.selectbox("Side B", ROSTER, index=1, key="prop_b")
        p_stake = st.number_input("Virtual Stake ($)", min_value=1.0, max_value=50.0, value=5.0, step=1.0)
        p_terms = st.text_input("Prop Terms", placeholder="e.g., Higher Season 1 final bankroll")
        if st.button("Lock In Side Bet", use_container_width=True, type="primary"):
            if pa_sel != pb_sel and p_terms.strip():
                pid = f"P{len(prop_list) + 1}"
                msg = f"[PROP_OPEN] ID={pid} | A={pa_sel} | B={pb_sel} | Stake={p_stake:.2f} | Terms={p_terms.strip()}"
                new_p = pd.DataFrame([{"Timestamp": datetime.now().strftime("%Y-%m-%d %I:%M %p"), "Player": user, "Message": msg}])
                conn.update(worksheet="Chat", data=pd.concat([chat_df, new_p], ignore_index=True))
                st.success(f"Prop {pid} locked in!")
                st.rerun()
            else:
                st.warning("Pick two distinct players and enter prop terms.")

    with pr_c2:
        if not prop_list:
            st.info("No active side bets logged yet.")
        else:
            st.dataframe(pd.DataFrame(prop_list), use_container_width=True, hide_index=True)
            open_props = [p for p in prop_list if p["Status"] == "🟡 Open"]
            if open_props:
                set_c1, set_c2, set_c3 = st.columns([1, 1, 1])
                sel_pid = set_c1.selectbox("Settle ID", [p["ID"] for p in open_props])
                target_p = next(p for p in open_props if p["ID"] == sel_pid)
                win_choice = set_c2.selectbox("Winner", [target_p["Player A"], target_p["Player B"], "Push/Void"])
                if set_c3.button("Mark Settled", use_container_width=True):
                    msg = f"[PROP_SETTLED] ID={sel_pid} | Winner={win_choice}"
                    new_s = pd.DataFrame([{"Timestamp": datetime.now().strftime("%Y-%m-%d %I:%M %p"), "Player": user, "Message": msg}])
                    conn.update(worksheet="Chat", data=pd.concat([chat_df, new_s], ignore_index=True))
                    st.rerun()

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
        st.warning(f"Note: Simulated session sum is {fmt_signed_usd(sim_sum)} (real sessions are zero-sum $0.00).")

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
                    <div style="font-size:0.92rem;color:#00F5D4;margin-top:4px;">Cumulative Net Edge ({p_a} vs {p_b}): {fmt_signed_usd(net_diff)}</div>
                </div>
                """, unsafe_allow_html=True)

# ------------------------------------------
# TAB 5: 7-CARD HOLD'EM ODDS & 13x13 RANGES
# ------------------------------------------
with tabs[4]:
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
# TAB 6: HALL OF FAME & LEAGUE LORE
# ------------------------------------------
with tabs[5]:
    st.subheader("🏆 Hall of Fame, Record Book & 7-2 Bounty Wall")
    st.caption("Permanent league archive of single-night records, historic 7-2 offsuit bluffs, and legendary coolers.")

    if not ledger_df.empty:
        best_single = ledger_df.sort_values(by="Net", ascending=False).iloc[0]
        worst_single = ledger_df.sort_values(by="Net", ascending=True).iloc[0]
        highest_stack = ledger_df.sort_values(by="CashOut", ascending=False).iloc[0]
        r1, r2, r3 = st.columns(3)
        r1.markdown(f'<div class="hof-card"><div class="hud-label">🚀 All-Time Single-Night Profit</div><div class="hud-val">{best_single["Player"]} (+${best_single["Net"]:.2f})</div><div style="font-size:0.8rem;color:#CBD5E1;">{best_single["Session"]}</div></div>', unsafe_allow_html=True)
        r2.markdown(f'<div class="hof-card"><div class="hud-label">💰 Largest Ending Chip Stack</div><div class="hud-val">{highest_stack["Player"]} (${highest_stack["CashOut"]:.2f})</div><div style="font-size:0.8rem;color:#CBD5E1;">{highest_stack["Session"]}</div></div>', unsafe_allow_html=True)
        r3.markdown(f'<div class="hof-card"><div class="hud-label">🥶 Biggest Single-Night Cooler</div><div class="hud-val-pink">{worst_single["Player"]} ({fmt_signed_usd(worst_single["Net"])})</div><div style="font-size:0.8rem;color:#CBD5E1;">{worst_single["Session"]}</div></div>', unsafe_allow_html=True)

    st.markdown("#### 📜 Logged 7-2 Bounties & Legendary Hands")
    if not hof_list:
        st.info("No Hall of Fame pots or 7-2 bounties logged yet. Use the logger in 'Live Table Tools' whenever someone takes down a pot with 7-2 offsuit!")
    else:
        for item in reversed(hof_list):
            st.markdown(f"""
            <div class="hof-card">
                <div style="font-size:0.78rem;color:#FBBF24;font-weight:700;">{item["Category"]} • {item["Player"]} • {item["Timestamp"]}</div>
                <div style="font-size:0.96rem;color:#F8FAFC;margin-top:4px;">{item["Details"]}</div>
            </div>
            """, unsafe_allow_html=True)

# ------------------------------------------
# TAB 7: CHIPS, DECKS & HOUSE RULES
# ------------------------------------------
with tabs[6]:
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
# TAB 8: LEAGUE CHAT
# ------------------------------------------
with tabs[7]:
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
            is_special = any(tag in msg_body for tag in ["[7-2 BOUNTY]", "[HIGHLIGHT]", "[HALL_OF_FAME]", "[PROP_", "[BAILOUT_", "[REBUY_", "[MENU]", "[AI_SESSION]"])
            css_cls = "chat-bounty" if is_special else "chat-msg"
            st.markdown(f"""
            <div class="{css_cls}">
                <div class="chat-meta">{sender}{badge} • {row.get("Timestamp", "")}</div>
                <div style="color:#F1F5F9;font-size:0.95rem;">{msg_body}</div>
            </div>
            """, unsafe_allow_html=True)

# ------------------------------------------
# TAB 9: COMMISSIONER ADMIN, ROLLBACK & RECAP
# ------------------------------------------
if is_admin:
    with tabs[8]:
        st.subheader("🛡️ End-of-Night Chip Audit & Session Logger")
        st.caption("Rebuys logged live during the night auto-fill below. Enter each player's physical chip counts at cash-out.")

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
            default_reb = int(live_rebuys_map.get(p, 0)) if default_in else 0
            cols = st.columns([1.3, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9, 1.1])
            cols[0].markdown(f"**{p}**")
            played = cols[1].checkbox("In", value=default_in, key=f"played_{p}", label_visibility="collapsed")
            rebuys = cols[2].number_input("Reb", min_value=0, max_value=1, value=default_reb, key=f"reb_{p}", label_visibility="collapsed", disabled=not played)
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

                cols[7].markdown(f"**${p_cashout:.2f}** ({fmt_signed_usd(p_net)})")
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
        a2.metric("Total Counted Cash-Outs", f"${total_cashouts:.2f}", delta=f"{fmt_signed_usd(variance)} variance")
        a3.metric("Physical Chips Counted", f"{tot_red + tot_blue + tot_green + tot_black} chips", help=f"R:{tot_red} | B:{tot_blue} | G:{tot_green} | K:{tot_black}")

        if abs(variance) < 0.001 and active_count > 0 and white_ok:
            st.success(f"Zero-Sum Audit Passed (${total_buyins:.2f} == ${total_cashouts:.2f}). Ready to commit to Google Sheets.")
            if st.button("Commit Session to Google Sheets", type="primary", use_container_width=True):
                new_entries_df = pd.DataFrame(audit_rows)
                combined_df = pd.concat([ledger_df, new_entries_df], ignore_index=True)
                conn.update(worksheet="Ledger", data=combined_df)
                if sum(live_rebuys_map.values()) > 0:
                    reset_r = pd.DataFrame([{"Timestamp": datetime.now().strftime("%Y-%m-%d %I:%M %p"), "Player": user, "Message": "[REBUY_RESET] Live rebuy counters cleared after session commit"}])
                    conn.update(worksheet="Chat", data=pd.concat([chat_df, reset_r], ignore_index=True))
                st.success(f"Session {sess_num} saved! Refreshing standings...")
                st.rerun()
        else:
            st.warning("Zero-sum check requires $0.00 variance (Total Buy-Ins == Total Cash-Outs) and all 6 White chips verified before committing.")

        st.markdown("---")
        st.subheader("⏪ Session Rollback & Delete Controls")
        if ledger_df.empty:
            st.caption("No recorded sessions in the ledger yet.")
        else:
            rb_c1, rb_c2 = st.columns(2)
            with rb_c1:
                last_sess_label = str(ledger_df["Session"].iloc[-1])
                st.markdown(f"**Last Committed Session:** `{last_sess_label}`")
                confirm_undo = st.checkbox(f"Confirm undo of '{last_sess_label}'", key="confirm_undo_last")
                if st.button("Undo Last Committed Session", use_container_width=True, disabled=not confirm_undo):
                    trimmed_df = ledger_df[ledger_df["Session"] != last_sess_label].reset_index(drop=True)
                    conn.update(worksheet="Ledger", data=trimmed_df)
                    st.success(f"Rolled back '{last_sess_label}'.")
                    st.rerun()

            with rb_c2:
                unique_sessions = list(dict.fromkeys(ledger_df["Session"].astype(str).tolist()))
                del_target = st.selectbox("Select Any Recorded Session to Delete", unique_sessions, key="del_sess_pick")
                confirm_del = st.checkbox(f"Confirm permanent deletion of '{del_target}'", key="confirm_del_any")
                if st.button("Delete Selected Session", use_container_width=True, disabled=not confirm_del):
                    cleaned_df = ledger_df[ledger_df["Session"].astype(str) != del_target].reset_index(drop=True)
                    conn.update(worksheet="Ledger", data=cleaned_df)
                    st.success(f"Deleted '{del_target}' from Ledger.")
                    st.rerun()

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
        st.subheader("📲 Automated Power Rankings & iMessage Recap")
        if ledger_df.empty:
            st.caption("Once Session 1 is committed above, a ready-to-copy iMessage recap with automated power rankings will appear here.")
        else:
            last_session = ledger_df["Session"].iloc[-1]
            last_df = ledger_df[ledger_df["Session"] == last_session].sort_values(by="Net", ascending=False)
            top_winner = last_df.iloc[0]
            biggest_cooler = last_df.iloc[-1]

            pr_lines = []
            for rank_i, r in stats_df.iterrows():
                mv = r["Move"]
                pr_lines.append(
                    f"{rank_i}. {r['Player']} ({mv}) — ${r['Bankroll ($)']:.2f} | Elo {r['Elo']} | {r['Games']}"
                )
            pr_block = "\n".join(pr_lines)

            recap_text = (
                f"♠️ {last_session} RECAP ♠️\n"
                f"Host: {last_df['Host'].iloc[0]} | Date: {last_df['Date'].iloc[0]}\n\n"
                f"🏆 Top Earner: {top_winner['Player']} ({fmt_signed_usd(top_winner['Net'])})\n"
                f"🥶 Biggest Cooler: {biggest_cooler['Player']} ({fmt_signed_usd(biggest_cooler['Net'])})\n\n"
                f"📊 POWER RANKINGS & STANDINGS:\n"
                f"{pr_block}\n\n"
                f"Live HUD & Odds: https://pokerleaguetracker.streamlit.app"
            )
            st.code(recap_text, language="text")
