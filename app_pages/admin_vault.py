from datetime import datetime
import streamlit as st
from league_data import (
    ROSTER,
    load_logins,
    clear_login_logs,
    compute_login_summary,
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

    st.subheader("🔒 Commissioner-Only Login & Activity Audit")
    st.caption("Private eyes-only log stored in the dedicated 'Logins' Google Sheet tab. Hidden from all non-commissioner accounts.")

    login_df, logins_ready = load_logins(conn)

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
        st.caption(
            f"**Tab Row Counts:** `Ledger` = {len(ledger_df)} rows • "
            f"`Chat` = {len(chat_df)} rows • `Logins` = {len(login_df)} rows"
        )
        csv_bytes = login_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Download Login Audit (.csv)",
            data=csv_bytes,
            file_name=f"poker_hud_logins_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True,
        )
