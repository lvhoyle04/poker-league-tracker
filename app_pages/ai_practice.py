import json
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from state_manager import reset_ai_session_state
from league_data import fmt_signed_usd, append_chat_row, load_chat, flush_clone_buffer
from ui_visuals import (
    CARD_THEMES,
    FELT_THEMES,
    render_playing_cards_html,
    render_neon_poker_table_html,
    build_starting_hand_matrix_html,
    build_ai_career_chart,
)
from ai_engine import (
    HAND_RANK_NAMES,
    STAKES_TIERS,
    get_next_stakes_tier,
    get_hero_table_rank,
    eval_best_hand,
    estimate_equity_mc,
    is_72_offsuit,
    generate_ai_coaching_report,
    init_ai_trainer_state,
    build_ai_cashout_payload,
    start_new_sim_hand,
    apply_player_action,
    advance_sim_until_hero_or_end,
)


def _flush_pending_clone_buffer(conn, user: str) -> None:
    buf = st.session_state.get("clone_buffer")
    if buf and int(buf.get("hands", 0)) > 0:
        flush_clone_buffer(conn, user, buf)
        st.session_state.clone_buffer = {
            "hands": 0, "vpip": 0, "pfr": 0, "cbet_opp": 0,
            "cbet_made": 0, "saw_flop": 0, "wtsd": 0, "wsd_won": 0,
        }


@st.fragment
def _render_ai_table_fragment(conn, user: str, stats_df: pd.DataFrame, user_ai_df: pd.DataFrame) -> None:
    # Apply pending Ladder Mode promotion BEFORE the selectbox widget is instantiated
    pending_tier = st.session_state.pop("_pending_stakes_tier", None)
    if pending_tier and pending_tier in STAKES_TIERS:
        st.session_state["ai_stakes_select"] = pending_tier

    cfg_c1, cfg_c2, cfg_c3, cfg_c4, cfg_c5, cfg_c6, cfg_c7 = st.columns([1.2, 1.2, 1.25, 0.72, 0.78, 0.85, 0.88])
    preset_choice = cfg_c1.selectbox(
        "AI Lineup",
        ["League Clones (Real Roster)", "🎯 Leak-Targeted Pool", "Mixed League Table", "Casual Home Game", "Balanced 6-Max", "Shark Tank"],
        key="ai_preset_select",
    )
    scenario_choice = cfg_c2.selectbox(
        "Practice Mode / Drill",
        ["Standard 6-Max Cash", "💣 Hourly Bomb Pot Drill", "🎯 7-2 Bounty Bluff Challenge", "⚡ 20 BB Short-Stack Drill"],
        key="ai_scenario_select",
    )
    stakes_choice = cfg_c3.selectbox(
        "Stakes / Stack Size",
        list(STAKES_TIERS.keys()),
        key="ai_stakes_select",
    )

    with st.expander("🎨 Table look & sound", expanded=False):
        look_c1, look_c2, look_c3 = st.columns(3)
        deck_theme = look_c1.selectbox(
            "Matched card deck",
            list(CARD_THEMES),
            key="ai_deck_theme",
            help="Each deck pairs its card back with matching suit colors and court-card artwork.",
        )
        felt_theme = look_c2.selectbox(
            "Table felt",
            list(FELT_THEMES),
            key="ai_felt_theme",
        )
        sounds_on = look_c3.toggle(
            "Chip/action sounds",
            value=False,
            key="ai_action_sounds",
            help="Optional short sound effects for new deals and table actions.",
        )

    # Optional Play-Up / Ladder mode (never restricts direct stake selection)
    ladder_on = st.toggle(
        "🪜 Ladder Mode (Optional Play-Up: Finish in Final 3 left to unlock next bracket)",
        value=False,
        key="ai_ladder_toggle",
        help="Optional progression mode. You can still pick any stakes bracket directly above anytime.",
    )

    if (
        st.session_state.get("sim_seats") is None
        or st.session_state.get("sim_preset") != preset_choice
        or st.session_state.get("sim_scenario") != scenario_choice
        or st.session_state.get("sim_stakes_label") != stakes_choice
        or "cbet_opp" not in (st.session_state.get("sim_hero_stats") or {})
    ):
        init_ai_trainer_state(preset_choice, user, stats_df, scenario_choice, user_ai_df, stakes_choice)

    if cfg_c4.button("New", use_container_width=True, help="Reset stack and deal Hand #1 immediately"):
        _flush_pending_clone_buffer(conn, user)
        init_ai_trainer_state(preset_choice, user, stats_df, scenario_choice, user_ai_df, stakes_choice)
        start_new_sim_hand()
        st.rerun(scope="fragment")

    hand = st.session_state.sim_hand
    hs = st.session_state.sim_hero_stats

    if cfg_c5.button(
        "End / Discard",
        use_container_width=True,
        disabled=(hand is None and hs["hands"] == 0),
        help="Cancel and end the current practice session immediately without saving to your Player Locker",
    ):
        _flush_pending_clone_buffer(conn, user)
        reset_ai_session_state()
        st.rerun(scope="fragment")

    deal_lbl = "Start & Deal 🃏" if not hand else ("Next Hand ▶️" if hand["finished"] else "Re-Deal")
    if cfg_c6.button(deal_lbl, type="primary", use_container_width=True, disabled=bool(st.session_state.get("sim_game_over"))):
        start_new_sim_hand()
        st.rerun(scope="fragment")

    hero_seat = st.session_state.sim_seats[0]
    start_stk = st.session_state.get("sim_start_stack", 10.00)
    sb_val = float(st.session_state.get("sim_sb", 0.05))
    step_val = float(st.session_state.get("sim_step", 0.05))
    surviving_bots = sum(1 for s in st.session_state.sim_seats[1:] if s["stack"] >= sb_val)
    hero_rank = get_hero_table_rank(st.session_state.sim_seats)
    next_tier = get_next_stakes_tier(stakes_choice)

    vpip_pct = round(hs["vpip"] / hs["hands"] * 100.0, 1) if hs["hands"] else 0.0
    pfr_pct = round(hs["pfr"] / hs["hands"] * 100.0, 1) if hs["hands"] else 0.0
    cbet_pct = round(hs["cbet_made"] / hs["cbet_opp"] * 100.0, 1) if hs["cbet_opp"] else 0.0
    wtsd_pct = round(hs["wtsd"] / hs["saw_flop"] * 100.0, 1) if hs["saw_flop"] else 0.0
    wsd_pct = round(hs["wsd_won"] / hs["wtsd"] * 100.0, 1) if hs["wtsd"] else 0.0
    session_net = round(hero_seat["stack"] - start_stk, 2)

    can_cash_out = hs["hands"] >= 1 and not st.session_state.get("sim_session_saved", False)
    cashout_btn_lbl = "💾 Save Log" if st.session_state.get("sim_game_over") else "💵 Cash Out"
    if cfg_c7.button(
        cashout_btn_lbl,
        use_container_width=True,
        disabled=not can_cash_out,
        help="Leave the table early at any time, lock in your current stack & stats, and save to your Player Locker",
    ):
        _flush_pending_clone_buffer(conn, user)
        outcome_lbl = (
            "Cleared Table"
            if surviving_bots == 0
            else ("Busted Out" if hero_seat["stack"] < sb_val else "Early Cash-Out")
        )
        net_val, log_msg = build_ai_cashout_payload(user, preset_choice, scenario_choice, outcome_lbl)
        existing_chat = load_chat(conn)
        append_chat_row(conn, existing_chat, user, log_msg)
        st.session_state.sim_session_saved = True
        st.session_state.sim_game_over = (
            f"💵 CASHED OUT ({outcome_lbl} • #{hero_rank} of 6) with ${hero_seat['stack']:,.2f} ({fmt_signed_usd(net_val)}) "
            f"after {hs['hands']} hands! Logged to your Player Locker."
        )
        st.rerun()

    # Optional Play-Up / Ladder Promotion Banner (Must be in the final 3 players left standing)
    completed_hands = hs["hands"] if (hand and hand["finished"]) else max(0, hs["hands"] - 1)
    if ladder_on and next_tier and completed_hands >= 1:
        hero_alive = hero_seat["stack"] >= sb_val
        total_left = (1 if hero_alive else 0) + surviving_bots
        qualifies_play_up = hero_alive and total_left <= 3
        if qualifies_play_up:
            lp1, lp2 = st.columns([2.6, 1.4])
            place_lbl = "Champion (#1)" if surviving_bots == 0 else f"Final {total_left} Left"
            lp1.success(
                f"🪜 **Play-Up Qualified ({place_lbl})!** You outlasted the table with `${hero_seat['stack']:,.2f}`. "
                f"Ready to move up to **{next_tier}**?"
            )
            if lp2.button("⬆️ Move Up to Next Tier", type="primary", use_container_width=True, key="btn_ladder_up"):
                _flush_pending_clone_buffer(conn, user)
                st.session_state["_pending_stakes_tier"] = next_tier
                init_ai_trainer_state(preset_choice, user, stats_df, scenario_choice, user_ai_df, next_tier)
                start_new_sim_hand()
                st.rerun()

    m_s1, m_s2, m_s3, m_s4 = st.columns(4)
    m_s1.markdown(f'<div class="hud-card"><div class="hud-label">Practice Stack (Rank #{hero_rank}/6 • {surviving_bots} Bots Left)</div><div class="hud-val">${hero_seat["stack"]:,.2f} ({fmt_signed_usd(session_net)})</div></div>', unsafe_allow_html=True)
    m_s2.markdown(f'<div class="hud-card"><div class="hud-label">Hands Played / Won</div><div class="hud-val-white">{hs["hands"]} / {hs["won"]}</div></div>', unsafe_allow_html=True)
    m_s3.markdown(f'<div class="hud-card"><div class="hud-label">VPIP / PFR (Target 24% / 19%)</div><div class="hud-val">{vpip_pct}% / {pfr_pct}%</div></div>', unsafe_allow_html=True)
    m_s4.markdown(f'<div class="hud-card"><div class="hud-label">C-Bet / WTSD / Won SD</div><div class="hud-val-white">{cbet_pct}% / {wtsd_pct}% / {wsd_pct}%</div></div>', unsafe_allow_html=True)

    if st.session_state.get("sim_game_over"):
        st.warning(st.session_state.sim_game_over)

    if not hand:
        st.info("Pick your **Stakes / Stack Size** and click **Start & Deal 🃏** above to sit at the 6-max Neon Felt table. Clone stats batch-sync automatically every 5 hands.")
        sound_event = ""
    else:
        st.markdown(
            render_neon_poker_table_html(
                hand,
                st.session_state.sim_seats,
                deck_theme=deck_theme,
                felt_theme=felt_theme,
            ),
            unsafe_allow_html=True,
        )
        sound_event = (
            f'{st.session_state.sim_hand_num}:'
            f'{len(hand.get("log", []))}:'
            f'{hand.get("log", [""])[-1]}'
        )

        if hand["finished"]:
            st.success(hand["result_banner"])
            if hand.get("hero_grades"):
                grades_html = "<br>".join(hand["hero_grades"])
                st.markdown(f'<div class="grade-card"><div class="hud-label">📋 HAND DECISION REPORT CARD</div><div style="font-size:0.9rem;color:#E2E8F0;margin-top:4px;">{grades_html}</div></div>', unsafe_allow_html=True)
            if not st.session_state.get("sim_game_over"):
                if st.button("Deal Next Hand ▶️", type="primary", use_container_width=True, key="next_hand_bottom"):
                    start_new_sim_hand()
                    st.rerun(scope="fragment")

        hero_p = next((p for p in hand["players"] if p["is_hero"]), None)
        if hero_p:
            h_left, h_right = st.columns([1, 1.55])
            with h_left:
                bounty_tag = " 🎯 (7-2 BOUNTY HAND!)" if is_72_offsuit(hero_p["hole"]) else ""
                fold_tag = " [FOLDED — WATCHING RUNOUT]" if hero_p["folded"] else ""
                st.markdown(f"**Your Seat ({hero_p['pos']}){bounty_tag}{fold_tag}**")
                st.markdown(
                    render_playing_cards_html(
                        hero_p["hole"], hidden=False, deck_theme=deck_theme
                    ),
                    unsafe_allow_html=True,
                )

            with h_right:
                if not hand["finished"] and not hero_p["folded"] and not hero_p["all_in"]:
                    to_call = round(max(0.0, hand["current_bet"] - hero_p["bet"]), 2)
                    hero_stack = st.session_state.sim_seats[0]["stack"]
                    max_total_bet = round(hero_stack + hero_p["bet"], 2)
                    min_total_bet = round(min(max_total_bet, max(step_val, hand["current_bet"] + step_val)), 2)

                    st.markdown(f"**Your Action** — Stack: `${hero_stack:,.2f}` • To Call: `${to_call:,.2f}`")

                    bet_key = f"bet_input_{st.session_state.sim_hand_num}_{hand['street']}_{len(hand['log'])}"
                    if hero_stack > to_call and max_total_bet > min_total_bet:
                        qb1, qb2, qb3, qb4 = st.columns(4)
                        min_val = float(min_total_bet)
                        half_pot_val = round(min(max_total_bet, max(min_total_bet, hand["current_bet"] + hand["pot"] * 0.50)), 2)
                        three_q_val = round(min(max_total_bet, max(min_total_bet, hand["current_bet"] + hand["pot"] * 0.75)), 2)
                        full_pot_val = round(min(max_total_bet, max(min_total_bet, hand["current_bet"] + hand["pot"])), 2)

                        if qb1.button(f"Min (${min_val:,.2f})", use_container_width=True):
                            st.session_state[bet_key] = float(min_val)
                        if qb2.button(f"½ Pot (${half_pot_val:,.2f})", use_container_width=True):
                            st.session_state[bet_key] = float(half_pot_val)
                        if qb3.button(f"¾ Pot (${three_q_val:,.2f})", use_container_width=True):
                            st.session_state[bet_key] = float(three_q_val)
                        if qb4.button(f"Pot (${full_pot_val:,.2f})", use_container_width=True):
                            st.session_state[bet_key] = float(full_pot_val)

                        default_bet_val = float(round(min(max_total_bet, max(min_total_bet, hand["pot"] * 0.65)), 2))
                        custom_bet = st.number_input(
                            f"Exact Total Bet / Raise Amount (min step ${step_val:,.2f})",
                            min_value=float(min_total_bet),
                            max_value=float(max_total_bet),
                            value=default_bet_val,
                            step=float(step_val),
                            format="%.2f",
                            key=bet_key,
                        )
                    else:
                        custom_bet = min_total_bet

                    act_c1, act_c2, act_c3, act_c4 = st.columns(4)
                    if act_c1.button("Fold", use_container_width=True):
                        hand["recent_movers"] = []
                        apply_player_action(hand, hand["turn_pos"] % len(hand["players"]), "fold")
                        hand["turn_pos"] = (hand["turn_pos"] + 1) % len(hand["players"])
                        advance_sim_until_hero_or_end()
                        st.rerun(scope="fragment")

                    call_lbl = "Check" if to_call == 0 else f"Call ${min(hero_stack, to_call):,.2f}"
                    if act_c2.button(call_lbl, type="primary", use_container_width=True):
                        hand["recent_movers"] = []
                        if to_call > 0 and hand["street"] == "Preflop" and not hand["hero_vpip_logged"]:
                            st.session_state.sim_hero_stats["vpip"] += 1
                            hand["hero_vpip_logged"] = True
                        act_type = "check" if to_call == 0 else "call"
                        apply_player_action(hand, hand["turn_pos"] % len(hand["players"]), act_type)
                        hand["turn_pos"] = (hand["turn_pos"] + 1) % len(hand["players"])
                        advance_sim_until_hero_or_end()
                        st.rerun(scope="fragment")

                    bet_verb = "Bet" if to_call == 0 else "Raise to"
                    if act_c3.button(f"{bet_verb} ${custom_bet:,.2f}", use_container_width=True, disabled=hero_stack <= to_call):
                        hand["recent_movers"] = []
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
                        st.rerun(scope="fragment")

                    if act_c4.button(f"All-In ${max_total_bet:,.2f}", use_container_width=True, disabled=hero_stack <= 0):
                        hand["recent_movers"] = []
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
                        st.rerun(scope="fragment")

                with st.expander("🎓 Live Hand Equity & Pot-Odds Advisor", expanded=False):
                    opp_in = sum(1 for p in hand["players"] if not p["folded"] and not p["is_hero"])
                    hero_eq = estimate_equity_mc(hero_p["hole"], hand["board"], num_opponents=opp_in, trials=200) * 100.0
                    to_call_c = round(max(0.0, hand["current_bet"] - hero_p["bet"]), 2)
                    req_eq_c = (to_call_c / (hand["pot"] + to_call_c) * 100.0) if to_call_c > 0 else 0.0
                    cur_rank_name = HAND_RANK_NAMES[eval_best_hand(hero_p["hole"] + hand["board"])[0]] if len(hand["board"]) >= 3 else "Preflop Hole Cards"
                    st.markdown(f"""
- **Current Made Hand:** {cur_rank_name}
- **Estimated Win Equity (vs. {opp_in} active):** `{hero_eq:.1f}%`
- **Required Pot Odds to Call:** `{req_eq_c:.1f}%`
- **Advisor Verdict:** {"+EV Continue / Value Bet" if hero_eq >= req_eq_c else "Caution: Equity trails pot odds unless semi-bluffing."}
                    """)

        with st.expander("📜 Live Hand Action Log (Includes Post-Fold Runouts)", expanded=False):
            for entry in hand["log"][-14:]:
                st.caption(entry)

    pos_dict = hs.get("pos_net", {})
    if any(abs(v) > 0.001 for v in pos_dict.values()):
        st.markdown("##### Current Session Net P/L by Table Position")
        p_cols = st.columns(6)
        for idx, pos_lbl in enumerate(["BTN", "CO", "HJ", "UTG", "SB", "BB"]):
            val = pos_dict.get(pos_lbl, 0.0)
            p_cols[idx].metric(pos_lbl, fmt_signed_usd(val))

    components.html(
        f"""
        <div style="font:12px sans-serif;color:#94A3B8;text-align:right;">
            <button id="sound-test" style="background:#111827;color:#E2E8F0;border:1px solid #475569;border-radius:7px;padding:5px 9px;cursor:pointer;">
                🔔 Test sound
            </button>
            <span id="sound-status" style="margin-left:6px;"></span>
        </div>
        <script>
            const soundsEnabled = {json.dumps(sounds_on)};
            const eventId = {json.dumps(sound_event)};
            const button = document.getElementById("sound-test");
            const status = document.getElementById("sound-status");
            let audioContext;

            function playChipSound() {{
                audioContext = audioContext || new (window.AudioContext || window.webkitAudioContext)();
                return audioContext.resume().then(() => {{
                    const now = audioContext.currentTime;
                    const tone = audioContext.createOscillator();
                    const volume = audioContext.createGain();
                    tone.type = "triangle";
                    tone.frequency.setValueAtTime(1250, now);
                    tone.frequency.exponentialRampToValueAtTime(760, now + 0.045);
                    volume.gain.setValueAtTime(0.0001, now);
                    volume.gain.exponentialRampToValueAtTime(0.12, now + 0.006);
                    volume.gain.exponentialRampToValueAtTime(0.0001, now + 0.075);
                    tone.connect(volume);
                    volume.connect(audioContext.destination);
                    tone.start(now);
                    tone.stop(now + 0.08);
                }});
            }}

            button.addEventListener("click", () => {{
                if (!soundsEnabled) {{
                    status.textContent = "Turn on Chip/action sounds first.";
                    return;
                }}
                playChipSound().then(() => {{
                    status.textContent = "Sound is on.";
                }}).catch(() => {{
                    status.textContent = "Audio is unavailable in this browser.";
                }});
            }});

            try {{
                if (soundsEnabled && eventId && localStorage.getItem("poker_ai_last_sound_event") !== eventId) {{
                    localStorage.setItem("poker_ai_last_sound_event", eventId);
                    playChipSound().catch(() => {{
                        status.textContent = "Tap Test sound to enable audio in this browser.";
                    }});
                }}
            }} catch (error) {{
                status.textContent = "Tap Test sound to enable audio in this browser.";
            }}
        </script>
        """,
        height=42,
    )


def render_ai_practice() -> None:
    ctx = st.session_state["_ctx"]
    conn = ctx["conn"]
    user = ctx["user"]
    stats_df = ctx["stats_df"]
    ai_sessions_df = ctx["ai_sessions_df"]

    user_ai_df = ai_sessions_df[ai_sessions_df["Player"] == user].copy() if not ai_sessions_df.empty else pd.DataFrame()

    ai_tabs = st.tabs([
        "🃏 Neon Felt 6-Max AI Table & Coach",
        "🧮 Hold'em Odds & 13×13 Ranges",
    ])

    with ai_tabs[0]:
        st.subheader("🤖 Solo 6-Max AI Practice Studio")
        st.caption("Choose any stakes from $10 Micro up to $10M Whale tables—or toggle Ladder Mode to earn your way up. Clone stats batch-sync every 5 hands.")

        _render_ai_table_fragment(conn, user, stats_df, user_ai_df)

        st.markdown("---")
        st.subheader(f"📈 {user}'s Career AI Practice Logs & Leak Coach")
        log_scope = st.radio("View Logs For", [f"My Profile ({user})", "All League Players"], horizontal=True)
        view_ai_df = user_ai_df if log_scope.startswith("My Profile") else ai_sessions_df.copy()

        st.markdown("##### 🧠 Personalized AI Leak Finder & Strategy Advice")
        for tip in generate_ai_coaching_report(user_ai_df):
            st.markdown(f'<div class="coach-card">{tip}</div>', unsafe_allow_html=True)

        if view_ai_df.empty:
            st.info("No saved AI practice sessions yet. Play a few hands above and click **💵 Cash Out** to log your run!")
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

            fig_ai = build_ai_career_chart(view_ai_df)
            if fig_ai is not None:
                st.plotly_chart(fig_ai, use_container_width=True)

            st.dataframe(view_ai_df.iloc[::-1], use_container_width=True, hide_index=True)

    with ai_tabs[1]:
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
- <b>Your Hand Equity:</b> {hit_pct:.1f}%<br>
- <b>Required Equity to Call:</b> {req_equity:.1f}% ({pot_odds_ratio:.1f} : 1 pot odds)<br>
- <b>Quick Table Math:</b> {note}
                </div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("#### 6-Max Starting Hand Matrix (s = Suited, o = Offsuit)")
        st.caption("Cyan = Premium Open/3-Bet • Blue = Strong Open/Call • Slate = Playable/Position • Pink = 7-2 Offsuit (Bounty Hand)")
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
