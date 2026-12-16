import pandas as pd
import streamlit as st
from league_data import (
    ROSTER,
    CHIP_SPECS,
    DECK_OPTIONS,
    SESSION_HOURS,
    TOTAL_SEASON_GAMES,
    MIN_ELIGIBLE_GAMES,
    fmt_signed_usd,
    append_chat_row,
    load_chat,
    compute_finale_scenarios,
    compute_season_vault,
)
from ui_visuals import render_chip_svg


def render_season_and_rules() -> None:
    ctx = st.session_state["_ctx"]
    conn = ctx["conn"]
    user = ctx["user"]
    ledger_df = ctx["ledger_df"]
    stats_df = ctx["stats_df"]
    bounty_map = ctx["bounty_map"]
    bailout_map = ctx["bailout_map"]
    prop_list = ctx["prop_list"]
    deck_notes_list = ctx["deck_notes_list"]

    sr_tabs = st.tabs([
        "🏁 Season Finale & What-If Simulator",
        "🤝 Side-Bet & Prop Escrow",
        "🪙 Chips, Rules, Deck Wear & Legacy Vault",
    ])

    # ------------------------------------------
    # SUB-TAB 1: SEASON FINALE, TIEBREAKERS & WHAT-IF SIMULATOR
    # ------------------------------------------
    with sr_tabs[0]:
        rem_games = max(0, TOTAL_SEASON_GAMES - int(ledger_df["Session"].nunique())) if not ledger_df.empty else TOTAL_SEASON_GAMES
        st.subheader(f"🏁 Season Finale & Tiebreaker Board ({rem_games} Game(s) Remaining)")
        st.caption("Tracks 4-of-6 trophy qualification, tiebreakers (Effective Bankroll → Best Single-Night Net → Fewest Rebuys), and 6th-place snack duty.")

        finale_df = compute_finale_scenarios(stats_df, rem_games)
        st.dataframe(finale_df, use_container_width=True, hide_index=True)

        st.markdown("---")
        st.subheader("🔮 Next-Session 'What-If' Scenario Simulator")
        st.caption("Enter hypothetical net results for the next session to test standings, tiebreakers, and 4-of-6 eligibility shifts.")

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

    # ------------------------------------------
    # SUB-TAB 2: SIDE-BET & PROP ESCROW
    # ------------------------------------------
    with sr_tabs[1]:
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
                    existing_chat = load_chat(conn)
                    append_chat_row(conn, existing_chat, user, msg)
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
                        existing_chat = load_chat(conn)
                        append_chat_row(conn, existing_chat, user, msg)
                        st.rerun()

    # ------------------------------------------
    # SUB-TAB 3: CHIPS, RULES, DECK WEAR LOG & LEGACY VAULT
    # ------------------------------------------
    with sr_tabs[2]:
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
            st.markdown("#### ⏱️ 3-Hour Blind Escalation & House Rules")
            st.markdown("""
- **Hour 1:** `$0.05 / $0.10` *(1 Red / 2 Red — 100 BB deep)*
- **Hour 2:** `$0.10 / $0.20` *(2 Red / 4 Red — $0.25 Bomb Pot at start)*
- **Hour 3:** `$0.25 / $0.50` *(1 Blue / 2 Blue — Color up Reds + $0.25 Bomb Pot)*
- **Hard Stop:** At 3:00:00, finish the active hand + **1 full concluding orbit**.
- **Rebuy Window:** Max **1 rebuy ($10.00)** per player during the first **90 minutes** only.
- **7-2 Bounty ($0.25):** Win any pot with 7-2 offsuit (must show both cards) → each opponent pays **1 Blue chip ($0.25)**.
- **Bailout Rule:** `$50.00` virtual loan carries a `-25%` season bankroll penalty unless cleared (`$5` cash buyout).
- **Trophy Eligibility:** Play at least **4 of 6** regular-season sessions; 6th place hosts/provides Season 2 kickoff snacks.
- **White Chips (6 Total):** 1 per player strictly as a visual **All-In Marker** ($0.00 cash value).
            """)

        with r_col2:
            st.markdown("#### 🃏 Deck Rotation & Wear Log")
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

            dn_c1, dn_c2 = st.columns([3.2, 1])
            deck_note = dn_c1.text_input("Log Deck Condition / House Rule Note", placeholder="e.g., Rally & Roar Blue — bent Ace of Spades replaced", label_visibility="collapsed")
            if dn_c2.button("Save Note", use_container_width=True) and deck_note.strip():
                existing_chat = load_chat(conn)
                append_chat_row(conn, existing_chat, user, f"[DECK_NOTE] {deck_note.strip()}")
                st.rerun()

            if deck_notes_list:
                for item in reversed(deck_notes_list[-5:]):
                    st.caption(f"📝 **{item['Player']}** ({item['Timestamp']}): {item['Note']}")

        st.markdown("---")
        st.subheader("🏛️ Season-over-Season Legacy Vault (Season 1 vs. Season 2+)")
        vault_df = compute_season_vault(ledger_df, bounty_map, bailout_map)
        st.dataframe(vault_df, use_container_width=True, hide_index=True)
