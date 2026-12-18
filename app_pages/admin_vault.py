from datetime import datetime
import pandas as pd
import streamlit as st
from league_data import (
    ROSTER,
    load_logins,
    clear_login_logs,
    compute_login_summary,
    load_clones,
)


def _compute_clone_progress_df(clones_df: pd.DataFrame, prior_weight: float = 20.0) -> pd.DataFrame:
    """Summarizes training progress toward mirrored play without exposing exploitable leaks."""
    rows = []
    for p in ROSTER:
        match = (
            clones_df[clones_df["Player"].astype(str) == p]
            if clones_df is not None and not clones_df.empty
            else pd.DataFrame()
        )
        if not match.empty:
            r = match.iloc[0]
            h = int(r["Hands"])
            last_upd = str(r["Last_Updated"]) if str(r["Last_Updated"]).strip() else "—"
        else:
            h = 0
            last_upd = "Never"

        blend_pct = round((h / (h + prior_weight)) * 100.0, 1) if h > 0 else 0.0

        if h == 0:
            stage = "⚪ Default (0h)"
        elif h < 20:
            stage = "🟡 Early Learning"
        elif h < 50:
            stage = "🔵 Blending (50%+)"
        elif h < 100:
            stage = "🟢 Strong Mirror"
        else:
            stage = "🟣 Full Mirror (100+h)"

        rows.append({
            "Player": p,
            "Hands Logged": h,
            "Mirror Weight (%)": blend_pct,
            "Training Stage": stage,
            "Last Updated": last_upd,
        })

    return (
        pd.DataFrame(rows)
        .sort_values(by=["Hands Logged", "Player"], ascending=[False, True])
        .reset_index(drop=True)
    )


def render_admin_vault() -> None:
    if not st.session_state.get("is_admin", False):
        st.error("Access denied.")
        st.stop()

    ctx = st.session_state["_ctx"]
    conn = ctx["conn"]
    user = ctx["user"]
    ledger_df = ctx["ledger_df"]
    chat_df = ctx["chat_df"]

    st.subheader("🔒 Commissioner-Only Login & Clone Training Audit")
    st.caption(
        "Private eyes-only dashboard stored in the dedicated 'Logins' and 'Clones' Google Sheet tabs. "
        "Hidden from all non-commissioner accounts."
    )

    login_df, logins_ready = load_logins(conn)
    clones_df, clones_ready = load_clones(conn)

    # ==========================================
    # 1. AI CLONE TRAINING PROGRESS (ANTI-CHEAT)
    # ==========================================
    st.markdown("### 🤖 AI Clone Training Progress (Toward Mirrored Play)")
    st.caption(
        "Tracks how much real practice data powers each friend's AI clone using the same "
        "20-hand Bayesian blend curve (`Hands / (Hands + 20)`). Does not expose strategic play tendencies."
    )

    if not clones_ready:
        st.warning(
            "The dedicated **`Clones`** tab was not found in your Google Sheet yet. "
            "Add a 4th tab named **`Clones`** with Row 1 headers "
            "**`Player`**, **`Hands`**, **`VPIP`**, **`PFR`**, **`CBet_Opp`**, **`CBet_Made`**, "
            "**`Saw_Flop`**, **`WTSD`**, **`WSD_Won`**, **`Last_Updated`** to start tracking clone progress."
        )
    else:
        progress_df = _compute_clone_progress_df(clones_df, prior_weight=20.0)
        tot_clone_hands = int(progress_df["Hands Logged"].sum())
        players_with_data = int((progress_df["Hands Logged"] > 0).sum())
        players_mirrored = int((progress_df["Hands Logged"] >= 50).sum())
        avg_blend = round(float(progress_df["Mirror Weight (%)"].mean()), 1)

        cm1, cm2, cm3, cm4 = st.columns(4)
        cm1.markdown(
            f'<div class="hud-card"><div class="hud-label">Total Clone Training Hands</div>'
            f'<div class="hud-val">{tot_clone_hands}</div></div>',
            unsafe_allow_html=True,
        )
        cm2.markdown(
            f'<div class="hud-card"><div class="hud-label">Roster Coverage</div>'
            f'<div class="hud-val-white">{players_with_data} / {len(ROSTER)} Active</div></div>',
            unsafe_allow_html=True,
        )
        cm3.markdown(
            f'<div class="hud-card-purple"><div class="hud-label">Avg Mirror Weight</div>'
            f'<div class="hud-val-white">{avg_blend}%</div></div>',
            unsafe_allow_html=True,
        )
        cm4.markdown(
            f'<div class="hud-card"><div class="hud-label">Strong Mirrors (50+h)</div>'
            f'<div class="hud-val">{players_mirrored} / {len(ROSTER)}</div></div>',
            unsafe_allow_html=True,
        )

        st.dataframe(
            progress_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Mirror Weight (%)": st.column_config.ProgressColumn(
                    "Mirror Weight (%)",
                    help="Percentage of the clone's behavior driven by real practice hands vs. baseline archetype",
                    format="%.1f%%",
                    min_value=0.0,
                    max_value=100.0,
                )
            },
        )

        # Milestone legend
        st.caption(
            "**Milestones:** `0h` = Default Archetype • `1–19h` = Early Learning (<50% real) • "
            "`20–49h` = Blending (50–71% real) • `50–99h` = Strong Mirror (71–83% real) • `100+h` = Full Mirror (83%+ real)"
        )

    st.markdown("---")

    # ==========================================
    # 2. LOGIN AUDIT
    # ==========================================
    st.markdown("### 🔑 Login & Activity Audit")
    if not logins_ready:
        st.warning(
            "The dedicated **`Logins`** tab was not found in your Google Sheet yet. "
            "Add a 3rd tab named **`Logins`** with Row 1 headers **`Timestamp`**, **`Player`**, **`Event`** to start recording PIN unlocks cleanly."
        )
        return

    summary_df = compute_login_summary(login_df)
    total_logins = len(login_df)
    active_players = int((summary_df["Total Logins"] > 0).sum())
    top_user = summary_df.iloc[0]["Player"] if total_logins > 0 else "—"
    top_count = int(summary_df.iloc[0]["Total Logins"]) if total_logins > 0 else 0
    last_login_str = (
        f"{login_df['Player'].iloc[-1]} ({login_df['Timestamp'].iloc[-1]})"
        if total_logins > 0
        else "No logins yet"
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.markdown(
        f'<div class="hud-card"><div class="hud-label">Total Recorded Logins</div>'
        f'<div class="hud-val">{total_logins}</div></div>',
        unsafe_allow_html=True,
    )
    m2.markdown(
        f'<div class="hud-card"><div class="hud-label">Active Roster Coverage</div>'
        f'<div class="hud-val-white">{active_players} / {len(ROSTER)} Players</div></div>',
        unsafe_allow_html=True,
    )
    m3.markdown(
        f'<div class="hud-card-purple"><div class="hud-label">Most Frequent Visitor</div>'
        f'<div class="hud-val-white">{top_user} ({top_count}x)</div></div>',
        unsafe_allow_html=True,
    )
    m4.markdown(
        f'<div class="hud-card"><div class="hud-label">Most Recent Login</div>'
        f'<div style="font-size:1.02rem;font-weight:700;color:#00F5D4;margin-top:4px;">{last_login_str}</div></div>',
        unsafe_allow_html=True,
    )

    st.markdown("#### 📊 Per-Player Login Frequency & Last Seen")
    st.dataframe(summary_df, use_container_width=True, hide_index=True)

    st.markdown("---")
    st.markdown("#### 🕒 Chronological Login History (Newest First)")
    if login_df.empty:
        st.info("No logins recorded yet. Each PIN unlock will automatically append a timestamped row here.")
    else:
        filter_player = st.selectbox("Filter by Player", ["All Players"] + ROSTER, key="admin_login_filter")
        view_logins = login_df.iloc[::-1].reset_index(drop=True)
        if filter_player != "All Players":
            view_logins = view_logins[view_logins["Player"].astype(str) == filter_player].reset_index(drop=True)
        st.dataframe(view_logins, use_container_width=True, hide_index=True)

    st.markdown("---")
    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown("#### 🧹 Log Maintenance & Test Cleanup")
        b1, b2 = st.columns(2)
        if b1.button(f"Clear My Test Logins ({user})", use_container_width=True, disabled=login_df.empty):
            removed = clear_login_logs(conn, login_df, target_player=user)
            st.success(f"Removed {removed} login row(s) for {user}.")
            st.rerun()

        confirm_wipe = b2.checkbox("Confirm full log reset", key="confirm_wipe_logins")
        if b2.button("Reset Entire Login Log", use_container_width=True, disabled=(login_df.empty or not confirm_wipe)):
            removed = clear_login_logs(conn, login_df, target_player=None)
            st.success(f"Cleared all {removed} login rows.")
            st.rerun()

    with c_right:
        st.markdown("#### 🗄️ Google Sheet Tab Health & Export")
        clones_count = len(clones_df) if clones_ready else 0
        st.caption(
            f"**Tab Row Counts:** `Ledger` = {len(ledger_df)} rows • "
            f"`Chat` = {len(chat_df)} rows • `Logins` = {len(login_df)} rows • "
            f"`Clones` = {clones_count} rows"
        )
        e1, e2 = st.columns(2)
        csv_bytes = login_df.to_csv(index=False).encode("utf-8")
        e1.download_button(
            label="Login Audit (.csv)",
            data=csv_bytes,
            file_name=f"poker_hud_logins_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True,
        )
        if clones_ready:
            prog_csv = _compute_clone_progress_df(clones_df).to_csv(index=False).encode("utf-8")
            e2.download_button(
                label="Clone Progress (.csv)",
                data=prog_csv,
                file_name=f"poker_hud_clone_progress_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True,
            )
