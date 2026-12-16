import pandas as pd
import streamlit as st

try:
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

from league_data import (
    ROSTER,
    STARTING_BANKROLL,
    TOTAL_SEASON_GAMES,
    MIN_ELIGIBLE_GAMES,
    fmt_signed_usd,
    load_chat,
    delete_ai_session_row,
    delete_early_cashout_row,
)
from ai_engine import generate_ai_coaching_report


def render_player_locker() -> None:
    ctx = st.session_state["_ctx"]
    conn = ctx["conn"]
    user = ctx["user"]
    is_admin = ctx["is_admin"]
    ledger_df = ctx["ledger_df"]
    stats_df = ctx["stats_df"]
    ai_sessions_df = ctx["ai_sessions_df"]
    early_cashouts_list = ctx["early_cashouts_list"]

    st.subheader("🪪 Personal Player Locker & Scouting Profile")
    selected_p = st.selectbox("Player Locker", ROSTER, index=ROSTER.index(user))
    can_manage_locker = (selected_p == user) or is_admin

    p_row = stats_df[stats_df["Player"] == selected_p].iloc[0]
    p_rank = int(stats_df[stats_df["Player"] == selected_p].index[0])

    # Top Scouting & KPI Cards
    sc1, sc2, sc3, sc4 = st.columns(4)
    sc1.markdown(f'<div class="hud-card"><div class="hud-label">Rank & Effective Bankroll</div><div class="hud-val">#{p_rank} • ${p_row["Bankroll ($)"]:.2f}</div></div>', unsafe_allow_html=True)
    sc2.markdown(f'<div class="hud-card"><div class="hud-label">Current / Peak Elo & Hourly</div><div class="hud-val">{p_row["Elo"]} (Pk {p_row["Peak Elo"]}) • ${p_row["$/Hr"]:.2f}/hr</div></div>', unsafe_allow_html=True)
    sc3.markdown(f'<div class="hud-card"><div class="hud-label">Profit Factor & Sharpe</div><div class="hud-val-white">{p_row["Profit Factor"]}x • {p_row["Sharpe"]}</div></div>', unsafe_allow_html=True)
    sc4.markdown(f'<div class="hud-card-pink"><div class="hud-label">Max Drawdown & Survival</div><div class="hud-val-pink">-${p_row["Max DD ($)"]:.2f} • {p_row["Survival %"]:.0f}%</div></div>', unsafe_allow_html=True)

    # Season Arc Snapshot
    p_ledger = ledger_df[ledger_df["Player"] == selected_p].copy() if not ledger_df.empty else pd.DataFrame()
    if p_ledger.empty:
        high_water = STARTING_BANKROLL
        low_water = STARTING_BANKROLL
    else:
        curve = [STARTING_BANKROLL]
        run_br = STARTING_BANKROLL
        for n in p_ledger["Net"].tolist():
            run_br += float(n)
            curve.append(round(run_br, 2))
        high_water = max(curve)
        low_water = min(curve)

    g_played = int(p_row["_games_num"])
    g_needed = max(0, MIN_ELIGIBLE_GAMES - g_played)
    elig_msg = "Clinched (4+ Games)" if g_needed == 0 else f"{g_needed} more game(s) needed for 4-of-{TOTAL_SEASON_GAMES}"

    st.markdown("#### 📈 Season Arc Snapshot")
    arc1, arc2, arc3, arc4 = st.columns(4)
    arc1.metric("High-Water Mark", f"${high_water:.2f}")
    arc2.metric("Low-Water Mark", f"${low_water:.2f}")
    arc3.metric("Active Win Streak", f"{int(p_row['_streak'])} game(s)")
    arc4.metric("Trophy Qualification", elig_msg)

    # Personal Game-by-Game History & Curve
    st.markdown("---")
    st.markdown(f"#### 📒 {selected_p}'s Session Ledger & Bankroll Curve")
    if p_ledger.empty:
        st.info(f"{selected_p} has no logged league sessions yet.")
    else:
        if HAS_PLOTLY:
            stages = ["Start ($100)"] + [s.split("•")[0].strip() for s in p_ledger["Session"].tolist()]
            vals = [STARTING_BANKROLL]
            r = STARTING_BANKROLL
            for n in p_ledger["Net"].tolist():
                r += float(n)
                vals.append(round(r, 2))
            fig_p = go.Figure()
            fig_p.add_trace(go.Scatter(
                x=stages,
                y=vals,
                mode="lines+markers",
                name=selected_p,
                line=dict(color="#00F5D4", width=3),
                marker=dict(size=9),
            ))
            fig_p.add_hline(y=100.0, line_dash="dash", line_color="#64748B")
            fig_p.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(17,24,39,0.65)",
                font=dict(color="#E2E8F0"),
                yaxis_title="Bankroll ($)",
                height=280,
                margin=dict(l=15, r=15, t=15, b=15),
            )
            st.plotly_chart(fig_p, use_container_width=True)

        st.dataframe(p_ledger, use_container_width=True, hide_index=True)

    p_early = [e for e in early_cashouts_list if e["Player"] == selected_p]
    if p_early:
        with st.expander(f"🚪 Logged Mid-Session Early Cash-Outs ({len(p_early)})", expanded=False):
            st.dataframe(pd.DataFrame(p_early), use_container_width=True, hide_index=True)
            if can_manage_locker:
                ec_opts = {
                    f"{e['Timestamp']} • Min {e['Minute']} • ${e['CashOut ($)']:.2f}": e
                    for e in reversed(p_early)
                }
                ec_c1, ec_c2, ec_c3 = st.columns([2.6, 1.1, 1.0])
                chosen_ec = ec_c1.selectbox("Select Early Cash-Out to Remove", list(ec_opts.keys()), key=f"del_ec_{selected_p}")
                conf_ec = ec_c2.checkbox("Confirm delete", key=f"conf_ec_{selected_p}")
                if ec_c3.button("Delete Entry", use_container_width=True, disabled=not conf_ec, key=f"btn_del_ec_{selected_p}"):
                    target_e = ec_opts[chosen_ec]
                    fresh_chat = load_chat(conn)
                    if delete_early_cashout_row(conn, fresh_chat, target_e["Timestamp"], selected_p):
                        st.success("Removed early cash-out entry.")
                        st.rerun()

    # Personal AI Practice Runs & Leak Coaching
    st.markdown("---")
    st.markdown(f"#### 🤖 {selected_p}'s AI Practice History & Leak Coaching")
    p_ai_df = ai_sessions_df[ai_sessions_df["Player"] == selected_p].copy() if not ai_sessions_df.empty else pd.DataFrame()
    for tip in generate_ai_coaching_report(p_ai_df):
        st.markdown(f'<div class="coach-card">{tip}</div>', unsafe_allow_html=True)

    if p_ai_df.empty:
        st.caption(f"No saved AI practice runs for {selected_p} yet.")
    else:
        st.dataframe(p_ai_df.iloc[::-1], use_container_width=True, hide_index=True)

        if can_manage_locker:
            rev_ai = p_ai_df.iloc[::-1].reset_index(drop=True)
            del_options = {
                f"{r['Timestamp']} • {r['Table Lineup']} • {r['Hands']}h ({fmt_signed_usd(r['Net ($)'])} • {r['Outcome']})": r
                for _, r in rev_ai.iterrows()
            }
            d_c1, d_c2, d_c3 = st.columns([2.6, 1.1, 1.0])
            chosen_run_lbl = d_c1.selectbox("Select Practice Run to Delete", list(del_options.keys()), key=f"del_ai_{selected_p}")
            confirm_ai_del = d_c2.checkbox("Confirm delete", key=f"conf_ai_{selected_p}")
            if d_c3.button("Delete Run", use_container_width=True, disabled=not confirm_ai_del, key=f"btn_del_ai_{selected_p}"):
                target_r = del_options[chosen_run_lbl]
                fresh_chat = load_chat(conn)
                if delete_ai_session_row(
                    conn,
                    fresh_chat,
                    target_r["Timestamp"],
                    selected_p,
                    int(target_r["Hands"]),
                    target_r["Outcome"],
                ):
                    st.success("Deleted practice run from Player Locker.")
                    st.rerun()
                else:
                    st.warning("Could not locate that entry in Google Sheets.")
