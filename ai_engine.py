import copy
import itertools
import random
import re
import pandas as pd
import streamlit as st
from league_data import ROSTER, get_gsheets_conn, load_clones, flush_clone_buffer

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

STAKES_TIERS = {
    "Micro ($10 • $0.05/$0.10)": {"stack": 10.00, "sb": 0.05, "bb": 0.10, "step": 0.05, "ante": 0.25},
    "Home Cash ($100 • $0.50/$1)": {"stack": 100.00, "sb": 0.50, "bb": 1.00, "step": 1.00, "ante": 2.00},
    "High Stakes ($10K • $50/$100)": {"stack": 10000.00, "sb": 50.00, "bb": 100.00, "step": 1.00, "ante": 250.00},
    "Nosebleed ($100K • $500/$1K)": {"stack": 100000.00, "sb": 500.00, "bb": 1000.00, "step": 1.00, "ante": 2500.00},
    "High Roller ($1M • $5K/$10K)": {"stack": 1000000.00, "sb": 5000.00, "bb": 10000.00, "step": 1.00, "ante": 25000.00},
    "Whale ($10M • $50K/$100K)": {"stack": 10000000.00, "sb": 50000.00, "bb": 100000.00, "step": 1.00, "ante": 250000.00},
}

STAKES_ORDER = list(STAKES_TIERS.keys())


def get_next_stakes_tier(current_label: str):
    if current_label in STAKES_ORDER:
        idx = STAKES_ORDER.index(current_label)
        if idx < len(STAKES_ORDER) - 1:
            return STAKES_ORDER[idx + 1]
    return None


def get_hero_table_rank(seats: list) -> int:
    """Returns hero's 1-indexed stack rank at the 6-max table (1 = chip leader)."""
    if not seats:
        return 6
    hero_stack = float(seats[0]["stack"])
    higher = sum(1 for s in seats[1:] if float(s["stack"]) > hero_stack + 0.001)
    return 1 + higher


def compute_spr(hand: dict, seats: list) -> float | None:
    """Returns effective stack-to-pot ratio once flop/turn/river cards are out."""
    if not hand or len(hand.get("board", [])) < 3:
        return None
    pot = float(hand.get("pot", 0.0))
    if pot <= 0:
        return None
    hero_stack = float(seats[0]["stack"]) if seats else 0.0
    opp_stacks = [
        float(seats[p["seat_idx"]]["stack"])
        for p in hand.get("players", [])
        if not p["is_hero"] and not p["folded"]
    ]
    if not opp_stacks:
        return None
    eff_stack = min(hero_stack, max(opp_stacks))
    return round(eff_stack / pot, 1)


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


def compute_all_in_equities(hand: dict, trials: int = 120) -> dict[int, float]:
    """Returns seat_idx -> win % when multiple players are all-in before showdown."""
    active = [p for p in hand.get("players", []) if not p["folded"]]
    if len(active) < 2:
        return {}
    board = hand.get("board", [])
    known = set(board)
    for p in active:
        known.update(p["hole"])
    rem_deck = [c for c in build_deck() if c not in known]
    cards_needed = max(0, 5 - len(board))
    if cards_needed == 0:
        return {}

    wins = {p["seat_idx"]: 0.0 for p in active}
    rng = random.Random()
    for _ in range(trials):
        runout = rng.sample(rem_deck, cards_needed)
        full_board = board + runout
        scored = [(eval_best_hand(p["hole"] + full_board), p["seat_idx"]) for p in active]
        best_sc = max(sc for sc, _ in scored)
        winners = [s_idx for sc, s_idx in scored if sc == best_sc]
        share = 1.0 / len(winners)
        for s_idx in winners:
            wins[s_idx] += share

    return {s_idx: round(wins[s_idx] / trials * 100.0, 1) for s_idx in wins}


def is_72_offsuit(hole: list) -> bool:
    ranks = sorted([c[0] for c in hole])
    return ranks == [2, 7] and hole[0][1] != hole[1][1]


def md_to_clean_html(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong style='color:#F8FAFC;'>\1</strong>", text)
    text = re.sub(r"`(.+?)`", r"<code style='color:#00F5D4;background:rgba(0,245,212,0.10);padding:1px 5px;border-radius:4px;'>\1</code>", text)
    return text


def generate_ai_coaching_report(sessions_df: pd.DataFrame) -> list:
    if sessions_df.empty:
        return ["Play a practice session and click <strong>💵 Cash Out Now</strong> or <strong>💾 Save Log</strong> to unlock personalized 6-max leak diagnostics."]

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
            f"**Strong Win Rate ({bb_per_100:+.1f} BB/100 across {tot_hands} hands):** You are beating the AI pool solidly. Test yourself in **Shark Tank** or **Leak-Targeted Pool** mode to stress-test 3-bet defense."
        ))
    elif bb_per_100 >= 0.0:
        advice.append(md_to_clean_html(
            f"**Slightly Profitable ({bb_per_100:+.1f} BB/100 across {tot_hands} hands):** You are grinding out small edges through disciplined hand selection. Focus on thinner river value bets against Calling Stations."
        ))
    else:
        advice.append(md_to_clean_html(
            f"**Negative Win Rate ({bb_per_100:+.1f} BB/100 across {tot_hands} hands):** Tightening up out of position (`SB`, `BB`, `UTG`) and avoiding cold-calls with dominated hands will stabilize your stack."
        ))

    gap = w_vpip - w_pfr
    if w_vpip > 33.0:
        advice.append(md_to_clean_html(
            f"**Too Loose Preflop (VPIP {w_vpip:.1f}% vs. 22–27% target):** You are entering too many pots with dominated offsuit broadways (`KTo`, `QJo`, `A8o`) from early seats. Fold the bottom 15% of your opening range."
        ))
    elif w_vpip < 17.0:
        advice.append(md_to_clean_html(
            f"**Overly Tight (VPIP {w_vpip:.1f}% vs. 22–27% target):** You are missing profitable steal spots on the **Button (`BTN`)** and **Cutoff (`CO`)**. Open wider (`A2s+`, `K9s+`, `76s+`, any pocket pair) in late position."
        ))

    if gap > 9.0:
        advice.append(md_to_clean_html(
            f"**Passive Cold-Calling Leak (VPIP {w_vpip:.1f}% / PFR {w_pfr:.1f}% — {gap:.1f}% gap):** Calling raises instead of 3-betting or folding leaves you playing multi-way pots without initiative. Re-raise (`3-bet`) your strong hands (`JJ+`, `AQs+`, `AKo`) preflop."
        ))
    else:
        advice.append(md_to_clean_html(
            f"**Healthy Aggression Ratio (VPIP {w_vpip:.1f}% / PFR {w_pfr:.1f}%):** Your VPIP-to-PFR gap ({gap:.1f}%) is disciplined—you enter pots primarily by raising for initiative."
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
            f"**Showdown Call-Down Leak (WTSD {w_wtsd:.1f}%, Won at SD {w_wsd:.1f}%):** You are going to showdown too often and losing more than half the time. Respect big river raises from Tight Nits and TAG Regulars."
        ))
    elif w_wtsd < 22.0:
        advice.append(md_to_clean_html(
            f"**Over-Folding Before Showdown (WTSD {w_wtsd:.1f}%):** You may be getting bluffed off top pair or strong draws by LAG Maniacs. Call down more frequently when the board misses obvious draws."
        ))

    return advice


def build_league_clone_bots(hero_name: str, clones_df: pd.DataFrame = None) -> list:
    opponents = [p for p in ROSTER if p != hero_name]
    defaults = [
        ("TAG Regular", 0.24, 0.20, 0.65),
        ("LAG Maniac", 0.42, 0.34, 0.85),
        ("Tight Nit", 0.17, 0.13, 0.32),
        ("Calling Station", 0.54, 0.11, 0.26),
        ("GTO Shark", 0.26, 0.22, 0.76),
    ]
    prior_weight = 20.0
    clones = []
    for idx, opp in enumerate(opponents):
        d_style, d_vpip, d_pfr, d_agg = defaults[idx % len(defaults)]
        row_match = (
            clones_df[clones_df["Player"].astype(str) == opp]
            if clones_df is not None and not clones_df.empty
            else pd.DataFrame()
        )
        if not row_match.empty and int(row_match.iloc[0]["Hands"]) > 0:
            r = row_match.iloc[0]
            h = float(r["Hands"])
            vpip = round((float(r["VPIP"]) + prior_weight * d_vpip) / (h + prior_weight), 2)
            pfr = round((float(r["PFR"]) + prior_weight * d_pfr) / (h + prior_weight), 2)
            pfr = min(pfr, vpip)

            cbet_opp = float(r["CBet_Opp"])
            cbet_rate = (float(r["CBet_Made"]) + 5.0 * 0.58) / (cbet_opp + 5.0)
            pfr_ratio = (pfr / vpip) if vpip > 0 else 0.5
            agg = round(max(0.20, min(0.95, 0.45 * cbet_rate + 0.55 * pfr_ratio)), 2)

            if vpip >= 0.38 and (vpip - pfr) >= 0.15:
                style = "Calling Station"
            elif vpip >= 0.35 and pfr >= 0.24:
                style = "LAG Maniac"
            elif vpip <= 0.20:
                style = "Tight Nit"
            elif 0.21 <= vpip <= 0.30 and pfr >= 0.18 and agg >= 0.72:
                style = "GTO Shark"
            else:
                style = "TAG Regular"

            bot_name = f"{opp} (Clone • {int(h)}h)"
        else:
            style, vpip, pfr, agg = d_style, d_vpip, d_pfr, d_agg
            bot_name = f"{opp} (Default • 0h)"

        clones.append({
            "name": bot_name,
            "style": style,
            "vpip": vpip,
            "pfr": pfr,
            "agg": agg,
        })
    return clones


def build_leak_targeted_bots(user_ai_df: pd.DataFrame) -> list:
    if user_ai_df is None or user_ai_df.empty or int(user_ai_df["Hands"].sum()) == 0:
        return [
            {"name": "3-Bet Punisher", "style": "GTO Shark", "vpip": 0.27, "pfr": 0.24, "agg": 0.82},
            {"name": "Sticky Caller", "style": "Calling Station", "vpip": 0.56, "pfr": 0.10, "agg": 0.24},
            {"name": "Float Shark", "style": "GTO Shark", "vpip": 0.28, "pfr": 0.23, "agg": 0.79},
            {"name": "Pressure Pete", "style": "LAG Maniac", "vpip": 0.41, "pfr": 0.33, "agg": 0.86},
            {"name": "Disciplined Dan", "style": "TAG Regular", "vpip": 0.23, "pfr": 0.19, "agg": 0.66},
        ]

    tot_h = int(user_ai_df["Hands"].sum())
    w_vpip = (user_ai_df["VPIP %"] * user_ai_df["Hands"]).sum() / tot_h
    w_pfr = (user_ai_df["PFR %"] * user_ai_df["Hands"]).sum() / tot_h
    w_cbet = (user_ai_df["Flop C-Bet %"] * user_ai_df["Hands"]).sum() / tot_h

    if (w_vpip - w_pfr) > 9.0 or w_vpip > 32.0:
        return [
            {"name": "Iso-Raise Ian", "style": "GTO Shark", "vpip": 0.27, "pfr": 0.24, "agg": 0.84},
            {"name": "3-Bet Zack", "style": "LAG Maniac", "vpip": 0.38, "pfr": 0.32, "agg": 0.88},
            {"name": "Squeeze Sam", "style": "GTO Shark", "vpip": 0.26, "pfr": 0.23, "agg": 0.80},
            {"name": "Value Vic", "style": "TAG Regular", "vpip": 0.23, "pfr": 0.20, "agg": 0.68},
            {"name": "Nit Ned", "style": "Tight Nit", "vpip": 0.16, "pfr": 0.13, "agg": 0.35},
        ]
    elif w_cbet > 75.0:
        return [
            {"name": "Floater Finn", "style": "Calling Station", "vpip": 0.52, "pfr": 0.14, "agg": 0.35},
            {"name": "Check-Raise Ray", "style": "GTO Shark", "vpip": 0.28, "pfr": 0.23, "agg": 0.82},
            {"name": "Station Stan", "style": "Calling Station", "vpip": 0.60, "pfr": 0.10, "agg": 0.25},
            {"name": "Trap Trey", "style": "TAG Regular", "vpip": 0.24, "pfr": 0.20, "agg": 0.66},
            {"name": "Hammer Hank", "style": "LAG Maniac", "vpip": 0.42, "pfr": 0.34, "agg": 0.86},
        ]
    else:
        return [
            {"name": "Solver Sarah", "style": "GTO Shark", "vpip": 0.26, "pfr": 0.23, "agg": 0.78},
            {"name": "Exploit Eli", "style": "GTO Shark", "vpip": 0.28, "pfr": 0.24, "agg": 0.80},
            {"name": "Hammer Hank", "style": "LAG Maniac", "vpip": 0.43, "pfr": 0.35, "agg": 0.87},
            {"name": "Station Stan", "style": "Calling Station", "vpip": 0.55, "pfr": 0.11, "agg": 0.26},
            {"name": "TAG Tyler", "style": "TAG Regular", "vpip": 0.24, "pfr": 0.20, "agg": 0.65},
        ]


def init_ai_trainer_state(
    preset: str = "League Clones (Real Roster)",
    hero_name: str = "Lukas",
    stats_df: pd.DataFrame = None,
    scenario_mode: str = "Standard 6-Max Cash",
    user_ai_df: pd.DataFrame = None,
    stakes_label: str = "Micro ($10 • $0.05/$0.10)",
):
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
        clones_df, _ = load_clones(get_gsheets_conn())
        chosen_bots = build_league_clone_bots(hero_name, clones_df=clones_df)
    elif preset == "🎯 Leak-Targeted Pool":
        chosen_bots = build_leak_targeted_bots(user_ai_df)
    else:
        chosen_bots = bot_configs[preset]

    tier = STAKES_TIERS.get(stakes_label, STAKES_TIERS["Micro ($10 • $0.05/$0.10)"])
    sb_amt = float(tier["sb"])
    bb_amt = float(tier["bb"])
    step_amt = float(tier["step"])
    ante_amt = float(tier["ante"])
    start_stack = round(bb_amt * 20.0, 2) if scenario_mode == "⚡ 20 BB Short-Stack Drill" else float(tier["stack"])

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
    st.session_state.sim_stakes_label = stakes_label
    st.session_state.sim_sb = sb_amt
    st.session_state.sim_bb = bb_amt
    st.session_state.sim_step = step_amt
    st.session_state.sim_ante = ante_amt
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
        "cbet_fold_wins": 0,
        "bluff_wins": 0,
        "saw_flop": 0,
        "wtsd": 0,
        "wsd_won": 0,
        "pos_net": {"BTN": 0.0, "CO": 0.0, "HJ": 0.0, "UTG": 0.0, "SB": 0.0, "BB": 0.0},
    }
    st.session_state.sim_hand = None
    st.session_state.sim_game_over = ""
    st.session_state.sim_session_saved = False
    st.session_state.sim_replay_history = []
    st.session_state.sim_replay_idx = -1


def build_ai_cashout_payload(user: str, preset: str, scenario: str, outcome_lbl: str) -> tuple:
    hs = st.session_state.sim_hero_stats
    hero_seat = st.session_state.sim_seats[0]
    start_stk = st.session_state.get("sim_start_stack", 10.00)
    session_net = round(hero_seat["stack"] - start_stk, 2)
    vpip_pct = round(hs["vpip"] / hs["hands"] * 100.0, 1) if hs["hands"] else 0.0
    pfr_pct = round(hs["pfr"] / hs["hands"] * 100.0, 1) if hs["hands"] else 0.0
    cbet_pct = round(hs["cbet_made"] / hs["cbet_opp"] * 100.0, 1) if hs["cbet_opp"] else 0.0
    wtsd_pct = round(hs["wtsd"] / hs["saw_flop"] * 100.0, 1) if hs["saw_flop"] else 0.0
    wsd_pct = round(hs["wsd_won"] / hs["wtsd"] * 100.0, 1) if hs["wtsd"] else 0.0

    log_msg = (
        f"[AI_SESSION] Player={user} | Preset={preset} ({scenario}) | Hands={hs['hands']} | Won={hs['won']} | "
        f"Net={session_net:+.2f} | VPIP={vpip_pct} | PFR={pfr_pct} | CBet={cbet_pct} | "
        f"WTSD={wtsd_pct} | WonSD={wsd_pct} | Outcome={outcome_lbl}"
    )
    return session_net, log_msg


def start_new_sim_hand():
    seats = st.session_state.sim_seats
    scenario_mode = st.session_state.get("sim_scenario", "Standard 6-Max Cash")
    pos_lock = st.session_state.get("sim_pos_lock", "Any / Rotate")
    sb_val = float(st.session_state.get("sim_sb", 0.05))
    bb_val = float(st.session_state.get("sim_bb", 0.10))
    ante_val = float(st.session_state.get("sim_ante", 0.25))
    active_seat_indices = [i for i, s in enumerate(seats) if s["stack"] >= sb_val]

    if seats[0]["stack"] < sb_val:
        st.session_state.sim_game_over = f"💀 BUSTED OUT! All ${st.session_state.get('sim_start_stack', 10.0):,.2f} lost. Save your session log or start a new session."
        return
    if len(active_seat_indices) <= 1:
        total_sweep = round(st.session_state.get("sim_start_stack", 10.0) * 6, 2)
        st.session_state.sim_game_over = f"🏆 TABLE CLEARED! You busted all 5 AI opponents and swept ${total_sweep:,.2f} in {st.session_state.sim_hand_num} hands!"
        return

    st.session_state.sim_game_over = ""
    st.session_state.sim_hand_num += 1

    pos_offsets = {"BTN": 0, "CO": 1, "HJ": 2, "UTG": 3, "BB": 4, "SB": 5}
    if scenario_mode == "🎯 7-2 Bounty Bluff Challenge":
        d_idx = 0
    elif pos_lock in pos_offsets:
        d_idx = pos_offsets[pos_lock]
        if seats[d_idx]["stack"] < sb_val:
            d_idx = (st.session_state.sim_dealer_idx + 1) % 6
    else:
        d_idx = (st.session_state.sim_dealer_idx + 1) % 6
        while seats[d_idx]["stack"] < sb_val:
            d_idx = (d_idx + 1) % 6
    st.session_state.sim_dealer_idx = d_idx

    ordered_survivors = []
    for step in range(6):
        cand = (d_idx + step) % 6
        if seats[cand]["stack"] >= sb_val:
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
        hole = forced_72 if (s["is_hero"] and forced_72) else [deck.pop(), deck.pop()]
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
    sb_seat_idx = -1
    bb_seat_idx = -1

    if scenario_mode == "💣 Hourly Bomb Pot Drill":
        pot_tot = 0.0
        movers = []
        for p in players:
            ante = round(min(ante_val, seats[p["seat_idx"]]["stack"]), 2)
            seats[p["seat_idx"]]["stack"] = round(seats[p["seat_idx"]]["stack"] - ante, 2)
            p["total_in"] = ante
            p["last_action"] = f"Bomb Ante ${ante:,.2f}"
            pot_tot = round(pot_tot + ante, 2)
            movers.append((p["seat_idx"], ante))
            if seats[p["seat_idx"]]["stack"] == 0:
                p["all_in"] = True

        board = [deck.pop(), deck.pop(), deck.pop()]
        hand = {
            "hand_num": st.session_state.sim_hand_num,
            "deck": deck,
            "board": board,
            "street": "Flop",
            "pot": pot_tot,
            "current_bet": 0.0,
            "players": players,
            "turn_pos": 1 % n_surv,
            "acted_this_street": set(),
            "log": [f"💣 BOMB POT #{st.session_state.sim_hand_num} ({n_surv}-way, Pot ${pot_tot:,.2f}) — Everyone anted ${ante_val:,.2f}!"],
            "finished": False,
            "result_banner": "",
            "winning_hand_label": "",
            "dealer_seat_idx": d_idx,
            "sb_seat_idx": sb_seat_idx,
            "bb_seat_idx": bb_seat_idx,
            "all_in_equities": {},
            "hero_vpip_logged": True,
            "hero_pfr_logged": False,
            "hero_was_pfr": False,
            "hero_cbet_logged": False,
            "hero_saw_flop_logged": True,
            "hero_start_stack": hero_start_stack,
            "hero_grades": [],
            "hero_key_spot": "",
            "recent_movers": movers,
            "winner_seats": [],
            "winner_payout": 0.0,
        }
        st.session_state.sim_hero_stats["saw_flop"] += 1
    else:
        if n_surv == 2:
            sb_pos, bb_pos, first_act = 0, 1, 0
        else:
            sb_pos, bb_pos, first_act = 1, 2, 3 % n_surv

        sb_p = players[sb_pos]
        bb_p = players[bb_pos]
        sb_seat_idx = sb_p["seat_idx"]
        bb_seat_idx = bb_p["seat_idx"]
        sb_amt = round(min(sb_val, seats[sb_seat_idx]["stack"]), 2)
        bb_amt = round(min(bb_val, seats[bb_seat_idx]["stack"]), 2)
        seats[sb_seat_idx]["stack"] = round(seats[sb_seat_idx]["stack"] - sb_amt, 2)
        seats[bb_seat_idx]["stack"] = round(seats[bb_seat_idx]["stack"] - bb_amt, 2)
        if seats[sb_seat_idx]["stack"] == 0:
            sb_p["all_in"] = True
        if seats[bb_seat_idx]["stack"] == 0:
            bb_p["all_in"] = True

        sb_p["bet"], sb_p["total_in"], sb_p["last_action"] = sb_amt, sb_amt, f"Post SB ${sb_amt:,.2f}"
        bb_p["bet"], bb_p["total_in"], bb_p["last_action"] = bb_amt, bb_amt, f"Post BB ${bb_amt:,.2f}"

        hand = {
            "hand_num": st.session_state.sim_hand_num,
            "deck": deck,
            "board": [],
            "street": "Preflop",
            "pot": round(sb_amt + bb_amt, 2),
            "current_bet": bb_amt,
            "players": players,
            "turn_pos": first_act,
            "acted_this_street": set(),
            "log": [f"Hand #{st.session_state.sim_hand_num} ({n_surv}-handed) • {sb_p['name']} posts ${sb_amt:,.2f}, {bb_p['name']} posts ${bb_amt:,.2f}."],
            "finished": False,
            "result_banner": "",
            "winning_hand_label": "",
            "dealer_seat_idx": d_idx,
            "sb_seat_idx": sb_seat_idx,
            "bb_seat_idx": bb_seat_idx,
            "all_in_equities": {},
            "hero_vpip_logged": False,
            "hero_pfr_logged": False,
            "hero_was_pfr": False,
            "hero_cbet_logged": False,
            "hero_saw_flop_logged": False,
            "hero_start_stack": hero_start_stack,
            "hero_grades": [],
            "hero_key_spot": "",
            "recent_movers": [(sb_seat_idx, sb_amt), (bb_seat_idx, bb_amt)],
            "winner_seats": [],
            "winner_payout": 0.0,
        }

    st.session_state.sim_hand = hand
    st.session_state.sim_hero_stats["hands"] += 1
    advance_sim_until_hero_or_end()


def _record_replay_snapshot(hand: dict, seats: list) -> None:
    players_snap = []
    for p in hand["players"]:
        p_copy = dict(p)
        p_copy["hole"] = list(p["hole"])
        players_snap.append(p_copy)
    snap = {
        "hand_num": hand.get("hand_num", st.session_state.sim_hand_num),
        "street": hand["street"],
        "pot": hand["pot"],
        "current_bet": hand["current_bet"],
        "board": list(hand["board"]),
        "players": players_snap,
        "log": list(hand["log"]),
        "result_banner": hand.get("result_banner", ""),
        "winning_hand_label": hand.get("winning_hand_label", ""),
        "dealer_seat_idx": hand.get("dealer_seat_idx", 0),
        "sb_seat_idx": hand.get("sb_seat_idx", -1),
        "bb_seat_idx": hand.get("bb_seat_idx", -1),
        "winner_seats": list(hand.get("winner_seats", [])),
        "winner_payout": float(hand.get("winner_payout", 0.0)),
        "recent_movers": list(hand.get("recent_movers", [])),
        "all_in_equities": dict(hand.get("all_in_equities", {})),
        "hero_grades": list(hand.get("hero_grades", [])),
        "hero_key_spot": hand.get("hero_key_spot", ""),
        "stacks": [float(s["stack"]) for s in seats],
        "finished": True,
        "turn_pos": 0,
    }
    history = list(st.session_state.get("sim_replay_history", []))
    history.append(snap)
    st.session_state.sim_replay_history = history[-15:]
    st.session_state.sim_replay_idx = len(st.session_state.sim_replay_history) - 1


def _build_key_spot_note(hand: dict, hero_p: dict, hero_delta: float) -> str:
    grades = hand.get("hero_grades", [])
    if not grades:
        return "Folded preflop/early without facing a major decision."
    leak_or_warn = [g for g in grades if g.startswith(("❌", "⚠️"))]
    focus = leak_or_warn[-1] if leak_or_warn else grades[-1]
    pos = hero_p["pos"] if hero_p else "BTN"
    if focus.startswith("❌"):
        tip = f"TAG/GTO note: In {pos}, trim loose call-downs on high-pressure runouts and favor 3-bet/fold splits."
    elif focus.startswith("⚠️"):
        tip = f"TAG/GTO note: Double-check pot odds and backdoor equity before folding {pos} in multi-way pots."
    else:
        tip = f"TAG/GTO note: Solid {pos} line — keep sizing polarized on turns/rivers and protect checking ranges."
    return f"{focus} — {tip} (Hand Net: {hero_delta:+.2f})"


def resolve_sim_hand(hand: dict):
    if hand["finished"]:
        return
    hand["finished"] = True
    seats = st.session_state.sim_seats
    active = [p for p in hand["players"] if not p["folded"]]
    hero_p = next((p for p in hand["players"] if p["is_hero"]), None)
    winners = []
    sb_val = float(st.session_state.get("sim_sb", 0.05))
    ante_val = float(st.session_state.get("sim_ante", 0.25))

    if len(active) > 1:
        while len(hand["board"]) < 5:
            hand["board"].append(hand["deck"].pop())
        hand["street"] = "Showdown"
        if hero_p and not hero_p["folded"]:
            st.session_state.sim_hero_stats["wtsd"] += 1

    folded_note = ""
    if hero_p and hero_p["folded"] and len(hand["board"]) == 5:
        hero_hyp = eval_best_hand(hero_p["hole"] + hand["board"])
        hyp_name = HAND_RANK_NAMES[hero_hyp[0]]
        folded_note = f" (Your folded hand would have made: {hyp_name})"

    if len(active) == 1:
        winner = active[0]
        winners = [winner]
        win_amt = hand["pot"]
        seats[winner["seat_idx"]]["stack"] = round(seats[winner["seat_idx"]]["stack"] + win_amt, 2)
        bounty_note = ""
        bounty_tot = 0.0
        if is_72_offsuit(winner["hole"]):
            for p in hand["players"]:
                if p["seat_idx"] != winner["seat_idx"]:
                    pay = round(min(ante_val, seats[p["seat_idx"]]["stack"]), 2)
                    seats[p["seat_idx"]]["stack"] = round(seats[p["seat_idx"]]["stack"] - pay, 2)
                    bounty_tot = round(bounty_tot + pay, 2)
            seats[winner["seat_idx"]]["stack"] = round(seats[winner["seat_idx"]]["stack"] + bounty_tot, 2)
            bounty_note = f" 🎯 +${bounty_tot:,.2f} 7-2 BOUNTY!"
        if winner["is_hero"]:
            st.session_state.sim_hero_stats["won"] += 1
            if hand.get("hero_cbet_logged"):
                st.session_state.sim_hero_stats["cbet_fold_wins"] += 1
            elif hand.get("hero_vpip_logged"):
                st.session_state.sim_hero_stats["bluff_wins"] += 1
        hand["winner_seats"] = [winner["seat_idx"]]
        hand["winner_payout"] = round(win_amt + bounty_tot, 2)
        hand["winning_hand_label"] = "Uncontested Fold"
        msg = f"🏆 {winner['name']} wins ${win_amt:,.2f} uncontested!{bounty_note}{folded_note}"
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
        hand["winning_hand_label"] = hand_desc

        bounty_note = ""
        bounty_tot = 0.0
        for w in winners:
            seats[w["seat_idx"]]["stack"] = round(seats[w["seat_idx"]]["stack"] + split_amt, 2)
            if w["is_hero"]:
                st.session_state.sim_hero_stats["won"] += 1
                st.session_state.sim_hero_stats["wsd_won"] += 1
            if len(winners) == 1 and is_72_offsuit(w["hole"]):
                for p in hand["players"]:
                    if p["seat_idx"] != w["seat_idx"]:
                        pay = round(min(ante_val, seats[p["seat_idx"]]["stack"]), 2)
                        seats[p["seat_idx"]]["stack"] = round(seats[p["seat_idx"]]["stack"] - pay, 2)
                        bounty_tot = round(bounty_tot + pay, 2)
                seats[w["seat_idx"]]["stack"] = round(seats[w["seat_idx"]]["stack"] + bounty_tot, 2)
                bounty_note = f" 🎯 +${bounty_tot:,.2f} 7-2 BOUNTY!"

        hand["winner_seats"] = [w["seat_idx"] for w in winners]
        hand["winner_payout"] = round(split_amt + bounty_tot, 2)
        w_names = " & ".join(w["name"] for w in winners)
        msg = f"🏆 Showdown: {w_names} wins ${hand['pot']:,.2f} with {hand_desc}!{bounty_note}{folded_note}"
        hand["result_banner"] = msg
        hand["log"].append(msg)

    hero_delta = 0.0
    if hero_p:
        hero_delta = round(seats[0]["stack"] - hand["hero_start_stack"], 2)
        pos_key = hero_p["pos"]
        if pos_key in st.session_state.sim_hero_stats["pos_net"]:
            st.session_state.sim_hero_stats["pos_net"][pos_key] = round(
                st.session_state.sim_hero_stats["pos_net"][pos_key] + hero_delta, 2
            )
    hand["hero_key_spot"] = _build_key_spot_note(hand, hero_p, hero_delta)
    _record_replay_snapshot(hand, seats)

    # Buffer hero's clone stats locally and batch-flush to Google Sheets every 5 hands
    scenario_mode = st.session_state.get("sim_scenario", "Standard 6-Max Cash")
    hero_user = st.session_state.get("authenticated_user")
    if (
        hero_p
        and hero_user
        and scenario_mode not in ("💣 Hourly Bomb Pot Drill", "🎯 7-2 Bounty Bluff Challenge")
    ):
        buf = st.session_state.setdefault("clone_buffer", {
            "hands": 0, "vpip": 0, "pfr": 0, "cbet_opp": 0,
            "cbet_made": 0, "saw_flop": 0, "wtsd": 0, "wsd_won": 0,
        })
        buf["hands"] += 1
        buf["vpip"] += 1 if hand.get("hero_vpip_logged") else 0
        buf["pfr"] += 1 if hand.get("hero_pfr_logged") else 0
        buf["cbet_opp"] += 1 if (hand.get("hero_saw_flop_logged") and hand.get("hero_was_pfr")) else 0
        buf["cbet_made"] += 1 if hand.get("hero_cbet_logged") else 0
        buf["saw_flop"] += 1 if hand.get("hero_saw_flop_logged") else 0
        buf["wtsd"] += 1 if (not hero_p["folded"] and len(active) > 1) else 0
        buf["wsd_won"] += 1 if (not hero_p["folded"] and len(active) > 1 and hero_p in winners) else 0

        if buf["hands"] >= 5:
            flush_clone_buffer(get_gsheets_conn(), hero_user, buf)
            st.session_state.clone_buffer = {
                "hands": 0, "vpip": 0, "pfr": 0, "cbet_opp": 0,
                "cbet_made": 0, "saw_flop": 0, "wtsd": 0, "wsd_won": 0,
            }

    surviving = [s for s in seats if s["stack"] >= sb_val]
    if seats[0]["stack"] < sb_val:
        st.session_state.sim_game_over = f"💀 BUSTED OUT! All ${st.session_state.get('sim_start_stack', 10.0):,.2f} lost. Save your session log or start a new session."
    elif len(surviving) <= 1:
        total_sweep = round(st.session_state.get("sim_start_stack", 10.0) * 6, 2)
        st.session_state.sim_game_over = f"🏆 TABLE CLEARED! You busted all 5 AI opponents and swept ${total_sweep:,.2f} in {st.session_state.sim_hand_num} hands!"


def run_it_out_to_showdown() -> None:
    """Fast-forwards remaining streets after hero folds or all-ins."""
    hand = st.session_state.sim_hand
    if not hand or hand["finished"]:
        return
    active = [p for p in hand["players"] if not p["folded"]]
    if len(active) >= 2 and len(hand["board"]) < 5:
        hand["all_in_equities"] = compute_all_in_equities(hand, trials=100)
    resolve_sim_hand(hand)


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

    active_non_folded = [p for p in hand["players"] if not p["folded"]]
    all_in_count = sum(1 for p in active_non_folded if p["all_in"])
    if len(active_non_folded) >= 2 and all_in_count >= len(active_non_folded) - 1 and len(hand["board"]) < 5:
        hand["all_in_equities"] = compute_all_in_equities(hand, trials=100)

    n_p = len(hand["players"])
    hand["turn_pos"] = 1 % n_p


def decide_bot_action(bot: dict, hand: dict) -> tuple:
    seats = st.session_state.sim_seats
    stack = seats[bot["seat_idx"]]["stack"]
    bb_val = float(st.session_state.get("sim_bb", 0.10))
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
            if strength >= (1.0 - bot["pfr"]) and stack > bb_val * 2.0:
                raise_to = round(min(stack + bot["bet"], bb_val * 3.0), 2)
                return ("raise", raise_to)
            return ("check", 0.0)
        else:
            if to_call <= bb_val and strength >= (1.0 - bot["vpip"]):
                if strength >= (1.0 - bot["pfr"]) and stack > bb_val * 3.0:
                    return ("raise", round(min(stack + bot["bet"], bb_val * 3.0), 2))
                return ("call", to_call)
            elif to_call > bb_val:
                if strength >= 0.76 and stack > to_call + bb_val * 2.5 and rng.random() < bot["agg"]:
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
        if eq >= 0.58 and stack > bb_val * 0.5:
            bet_sz = round(min(stack, max(bb_val, pot * 0.60)), 2)
            return ("raise", bet_sz)
        elif eq >= 0.28 and rng.random() < (bot["agg"] * 0.42) and stack > bb_val * 0.5:
            bet_sz = round(min(stack, max(bb_val, pot * 0.50)), 2)
            return ("raise", bet_sz)
        return ("check", 0.0)
    else:
        req_eq = to_call / (pot + to_call)
        if bot["style"] == "GTO Shark":
            h_stats = st.session_state.sim_hero_stats
            hero_vpip = (h_stats["vpip"] / h_stats["hands"]) if h_stats["hands"] > 2 else 0.28
            if hero_vpip > 0.42:
                eq = min(1.0, eq + 0.08)

        if eq >= 0.75 and stack > to_call + bb_val * 2.0 and rng.random() < bot["agg"]:
            raise_to = round(min(stack + bot["bet"], hand["current_bet"] * 2.4), 2)
            return ("raise", raise_to)
        elif eq >= req_eq - 0.03:
            return ("call", to_call)
        return ("fold", 0.0)


def record_hero_decision_grade(hand: dict, hero_p: dict, action: str, to_call: float):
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
    step_val = float(st.session_state.get("sim_step", 0.05))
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
        p["last_action"] = f"Call ${pay:,.2f}"
        hand["acted_this_street"].add(p_idx)
        hand.setdefault("recent_movers", []).append((s_idx, pay))
        hand["log"].append(f"{p['name']} ({p['pos']}) calls ${pay:,.2f}.")
    elif action == "raise":
        max_possible = round(stack + p["bet"], 2)
        target_bet = round(min(max_possible, max(amount, min(max_possible, hand["current_bet"] + step_val))), 2)
        add_amt = round(max(0.0, target_bet - p["bet"]), 2)
        seats[s_idx]["stack"] = round(stack - add_amt, 2)
        p["bet"] = target_bet
        p["total_in"] = round(p["total_in"] + add_amt, 2)
        hand["pot"] = round(hand["pot"] + add_amt, 2)
        hand["current_bet"] = target_bet
        if seats[s_idx]["stack"] == 0:
            p["all_in"] = True
        hand["acted_this_street"] = {p_idx}
        hand.setdefault("recent_movers", []).append((s_idx, add_amt))
        verb = "All-In" if seats[s_idx]["stack"] == 0 else ("Bets" if to_call == 0 else "Raises to")
        p["last_action"] = f"{verb} ${target_bet:,.2f}"
        hand["log"].append(f"{p['name']} ({p['pos']}) {verb.lower()} ${target_bet:,.2f}.")

        if p["is_hero"] and hand["street"] == "Flop" and hand["hero_was_pfr"] and not hand["hero_cbet_logged"]:
            st.session_state.sim_hero_stats["cbet_made"] += 1
            hand["hero_cbet_logged"] = True


def advance_sim_until_hero_or_end():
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
            return

        act, amt = decide_bot_action(cur_p, hand)
        apply_player_action(hand, cur_i, act, amt)
        hand["turn_pos"] = (cur_i + 1) % n_p
