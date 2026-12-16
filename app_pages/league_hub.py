import pandas as pd
import streamlit as st
from league_data import (
    ROSTER,
    STARTING_BANKROLL,
    TOTAL_SEASON_GAMES,
    BUYIN_AMOUNT,
    fmt_signed_usd,
    normal_cdf,
    append_chat_row,
    load_chat,
    run_monte_carlo_title_sim,
    compute_host_venue_stats,
    compute_seat_telemetry,
    compute_elo_ratings,
)
from ui_visuals import (
    HAS_PLOTLY,
    build_bankroll_chart,
    build_swing_boxplot,
    build_rivalry_heatmap,
)


def render_league_hub() -> None:
    ctx = st.session_state["_ctx"]
    conn = ctx["conn"]
    user = ctx["user"]
    season_view = ctx["season_view"]
    ledger_df = ctx["ledger_df"]
    chat_df = ctx["chat_df"]
    stats_df = ctx["stats_df"]
    hof_list = ctx["hof_list"]
    chip_leader = ctx["chip_leader"]

    hub_tabs = st.tabs([
        "📊 Standings & Econometrics",
        "🏠 Host Venues, Seat Telemetry & Upsets",
        "🏆 Hall of Fame & 7-2 Wall",
        "💬 League Chat",
    ])

    # ------------------------------------------
    # SUB-TAB 1: STANDINGS, AWARDS, MONTE CARLO & CHARTS
    # ------------------------------------------
    with hub_tabs[0]:
        st.subheader(f"{season_view} Standings, Elo & Econometric Analytics")
        display_cols = [
            "Move", "Player", "Badges", "Bankroll ($)", "Last Night", "Net P/L ($)",
            "BB Net", "Elo", "Peak Elo", "King Sessions", "Games", "ROI (%)", "$/Hr",
            "Win %", "Profit Factor", "Sharpe", "Max DD ($)", "Survival %",
            "Clutch Avg ($)", "Best Night ($)", "Volatility (σ)", "Rebuys",
            "7-2 Bounties", "Eligibility",
        ]
        st.dataframe(stats_df[display_cols], use_container_width=True)

        st.markdown("#### 🏆 Live Season Awards & Superlatives Race")
        aw1, aw2, aw3, aw4 = st.columns(4)
        golden_72 = stats_df.sort_values(by=["7-2 Bounties", "_bankroll_num"], ascending=[False, False]).iloc[0]
        eligible_std = stats_df[stats_df["_games_num"] > 1]
        brick_wall = (
            eligible_std.sort_values(by=["_std_num", "_bankroll_num"], ascending=[True, False]).iloc[0]
            if not eligible_std.empty
            else stats_df.iloc[0]
        )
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
            fig_br, prog_df = build_bankroll_chart(ledger_df)
            if HAS_PLOTLY and fig_br is not None:
                st.plotly_chart(fig_br, use_container_width=True)

                v_col1, v_col2 = st.columns(2)
                with v_col1:
                    st.markdown("##### 📦 Session Swing Distribution (Box & Whisker)")
                    fig_box = build_swing_boxplot(ledger_df)
                    if fig_box is not None:
                        st.plotly_chart(fig_box, use_container_width=True)

                with v_col2:
                    st.markdown("##### 🔥 Rivalry Correlation Matrix (Net Swing Co-Movement)")
                    fig_hm = build_rivalry_heatmap(ledger_df)
                    if fig_hm is not None:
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
                    cone_sd = sigma * (rem_games ** 0.5) if rem_games > 0 else 0.0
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
    # SUB-TAB 2: HOST VENUES, SEAT TELEMETRY, GIANT-SLAYERS & H2H
    # ------------------------------------------
    with hub_tabs[1]:
        st.subheader("🔥 Hot Seat & 💀 Cursed Seat Telemetry")
        seat_info = compute_seat_telemetry(ledger_df, st.session_state.seat_order)
        s_c1, s_c2 = st.columns(2)
        with s_c1:
            st.markdown(
                f'<div class="hud-card"><div class="hud-label">🔥 CURRENT HOT SEAT</div>'
                f'<div class="hud-val">{seat_info["hot_seat"]}</div>'
                f'<div style="font-size:0.84rem;color:#CBD5E1;margin-top:4px;">{seat_info["hot_detail"]}</div></div>',
                unsafe_allow_html=True,
            )
        with s_c2:
            st.markdown(
                f'<div class="hud-card-pink"><div class="hud-label">💀 CURRENT CURSED SEAT</div>'
                f'<div class="hud-val-pink">{seat_info["cursed_seat"]}</div>'
                f'<div style="font-size:0.84rem;color:#CBD5E1;margin-top:4px;">{seat_info["cursed_detail"]}</div></div>',
                unsafe_allow_html=True,
            )

        st.markdown("---")
        st.subheader("🏠 Host Venue Personas & Table Tendencies")
        st.caption("Dynamic venue titles and table stats computed automatically from each host's logged nights.")
        venue_df, split_df = compute_host_venue_stats(ledger_df)
        st.dataframe(venue_df, use_container_width=True, hide_index=True)

        st.markdown("#### 📊 Host vs. Away Performance Matrix")
        st.dataframe(split_df, use_container_width=True, hide_index=True)

        st.markdown("---")
        g_col, h_col = st.columns(2)
        with g_col:
            st.markdown("#### ⚡ Elo Peak & Giant-Slayer Upsets")
            _, _, giant_slayers = compute_elo_ratings(ledger_df)
            if not giant_slayers:
                st.info("No Giant-Slayer upsets logged yet (requires a lower-Elo player posting +$10.00+ and +8 Elo in a session).")
            else:
                st.dataframe(pd.DataFrame(giant_slayers), use_container_width=True, hide_index=True)

        with h_col:
            st.markdown("#### ⚔️ Head-to-Head Matchup Comparator")
            h1, h2 = st.columns(2)
            p_a = h1.selectbox("Player A", ROSTER, index=0, key="h2h_a")
            p_b = h2.selectbox("Player B", ROSTER, index=1, key="h2h_b")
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
    # SUB-TAB 3: HALL OF FAME & 7-2 BOUNTY WALL
    # ------------------------------------------
    with hub_tabs[2]:
        st.subheader("🏆 Hall of Fame, Record Book & 7-2 Bounty Wall")
        st.caption("Permanent league archive of single-night records, historic 7-2 offsuit bluffs, and biggest coolers.")

        if not ledger_df.empty:
            best_single = ledger_df.sort_values(by="Net", ascending=False).iloc[0]
            worst_single = ledger_df.sort_values(by="Net", ascending=True).iloc[0]
            highest_stack = ledger_df.sort_values(by="CashOut", ascending=False).iloc[0]
            r1, r2, r3 = st.columns(3)
            r1.markdown(f'<div class="hof-card"><div class="hud-label">🚀 All-Time Single-Night Profit</div><div class="hud-val">{best_single["Player"]} (+${best_single["Net"]:.2f})</div><div style="font-size:0.8rem;color:#CBD5E1;">{best_single["Session"]}</div></div>', unsafe_allow_html=True)
            r2.markdown(f'<div class="hof-card"><div class="hud-label">💰 Largest Ending Chip Stack</div><div class="hud-val">{highest_stack["Player"]} (${highest_stack["CashOut"]:.2f})</div><div style="font-size:0.8rem;color:#CBD5E1;">{highest_stack["Session"]}</div></div>', unsafe_allow_html=True)
            r3.markdown(f'<div class="hof-card"><div class="hud-label">🥶 Biggest Single-Night Cooler</div><div class="hud-val-pink">{worst_single["Player"]} ({fmt_signed_usd(worst_single["Net"])})</div><div style="font-size:0.8rem;color:#CBD5E1;">{worst_single["Session"]}</div></div>', unsafe_allow_html=True)

        st.markdown("#### 📜 Logged 7-2 Bounties & Record Hands")
        if not hof_list:
            st.info("No Hall of Fame pots or 7-2 bounties logged yet. Use the Night Control Deck whenever someone takes down a pot with 7-2 offsuit!")
        else:
            for item in reversed(hof_list):
                st.markdown(f"""
                <div class="hof-card">
                    <div style="font-size:0.78rem;color:#FBBF24;font-weight:700;">{item["Category"]} • {item["Player"]} • {item["Timestamp"]}</div>
                    <div style="font-size:0.96rem;color:#F8FAFC;margin-top:4px;">{item["Details"]}</div>
                </div>
                """, unsafe_allow_html=True)

    # ------------------------------------------
    # SUB-TAB 4: LEAGUE CHAT
    # ------------------------------------------
    with hub_tabs[3]:
        st.subheader("League Comms & Trash Talk")
        chat_col1, chat_col2 = st.columns([4, 1])
        with chat_col1:
            new_msg = st.text_input("Post a message to the table", placeholder="Drop a table callout or schedule vote...", label_visibility="collapsed")
        with chat_col2:
            send_clicked = st.button("Send", use_container_width=True, type="primary")

        if send_clicked and new_msg.strip():
            existing_chat = load_chat(conn)
            append_chat_row(conn, existing_chat, user, new_msg.strip())
            st.rerun()

        if chat_df.empty:
            st.caption("No messages yet. Kick off the Season 1 banter above.")
        else:
            special_tags = [
                "[7-2 BOUNTY]", "[HIGHLIGHT]", "[HALL_OF_FAME]", "[PROP_",
                "[BAILOUT_", "[REBUY_", "[MENU]", "[AI_SESSION]", "[EARLY_CASHOUT]", "[DECK_NOTE]",
            ]
            for _, row in chat_df.iloc[::-1].head(35).iterrows():
                sender = str(row.get("Player", ""))
                msg_body = str(row.get("Message", ""))
                badge = " 👑" if sender == chip_leader and not ledger_df.empty else ""
                is_special = any(tag in msg_body for tag in special_tags)
                css_cls = "chat-bounty" if is_special else "chat-msg"
                st.markdown(f"""
                <div class="{css_cls}">
                    <div class="chat-meta">{sender}{badge} • {row.get("Timestamp", "")}</div>
                    <div style="color:#F1F5F9;font-size:0.95rem;">{msg_body}</div>
                </div>
                """, unsafe_allow_html=True)
