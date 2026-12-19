import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

st.set_page_config(
    page_title="Season 1 Poker League HUD",
    page_icon="♠️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

from state_manager import ensure_state
from league_data import (
    ROSTER,
    CHARTER_URL,
    fmt_signed_usd,
    get_gsheets_conn,
    load_ledger,
    load_chat,
    append_chat_row,
    record_player_login,
    parse_chat_metadata,
    compute_deep_player_stats,
)
from ui_visuals import PWA_AND_NEON_CSS
from app_pages.league_hub import render_league_hub
from app_pages.night_control import render_night_control
from app_pages.ai_practice import render_ai_practice
from app_pages.player_locker import render_player_locker
from app_pages.season_and_rules import render_season_and_rules
from app_pages.admin_vault import render_admin_vault

st.markdown(PWA_AND_NEON_CSS, unsafe_allow_html=True)
ensure_state(ROSTER)

try:
    app_secrets = st.secrets
    players_cfg = app_secrets.get("players", {})
except StreamlitSecretNotFoundError:
    st.error(
        "Streamlit secrets are not configured. Create "
        "`.streamlit/secrets.toml` in the project root using the README setup "
        "instructions, or add the values under App Settings → Secrets on Streamlit Cloud."
    )
    st.stop()

# ==========================================
# 1. PIN AUTHENTICATION GATE
# ==========================================
if not st.session_state.authenticated_user:
    st.markdown('<div class="neon-title">♠️ SEASON 1 POKER LEAGUE HUD</div>', unsafe_allow_html=True)
    st.markdown('<div class="neon-sub">Virtual Bankroll Ledger • Live Blind Clock • Econometric & AI Training Studio</div>', unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1.3, 1])
    with col2:
        st.markdown(
            '<div class="hud-card"><div class="hud-label">PLAYER TERMINAL LOGIN</div>'
            '<div style="color:#E2E8F0;font-size:0.95rem;">Select your seat and enter your 4-digit PIN.</div></div>',
            unsafe_allow_html=True,
        )
        selected_player = st.selectbox("Player", ROSTER)
        pin_input = st.text_input("4-Digit PIN", type="password", max_chars=4)
        if st.button("Unlock Terminal", use_container_width=True, type="primary"):
            player_record = players_cfg.get(selected_player, {})
            if not player_record.get("pin"):
                st.error(f"PIN configuration is missing for {selected_player}. Check the `[players.{selected_player}]` section in your secrets.")
            elif str(pin_input) == str(player_record["pin"]):
                st.session_state.authenticated_user = selected_player
                st.session_state.is_admin = bool(player_record.get("is_admin", False))
                record_player_login(get_gsheets_conn(), selected_player)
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
# 2. DATA LOAD & SHARED CONTEXT
# ==========================================
user = st.session_state.authenticated_user
is_admin = st.session_state.is_admin

conn = get_gsheets_conn()
ledger_df = load_ledger(conn)
chat_df = load_chat(conn)
(
    bounty_map,
    rsvp_map,
    bailout_map,
    prop_list,
    hof_list,
    live_rebuys_map,
    latest_menu,
    ai_sessions_df,
    early_cashouts_list,
    deck_notes_list,
) = parse_chat_metadata(chat_df)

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
    st.markdown(
        f'<div class="neon-sub">Logged in as <b>{user}{crown}</b> • <span style="color:#00F5D4;">{role_tag}</span> • Badges: {user_row["Badges"]}</div>',
        unsafe_allow_html=True,
    )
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
        append_chat_row(conn, chat_df, user, "[RSVP] 🟢 IN for next session")
        st.rerun()
    if b_maybe.button("🟡 Check In: MAYBE", use_container_width=True):
        append_chat_row(conn, chat_df, user, "[RSVP] 🟡 MAYBE for next session")
        st.rerun()
    if b_out.button("🔴 Check In: OUT", use_container_width=True):
        append_chat_row(conn, chat_df, user, "[RSVP] 🔴 OUT for next session")
        st.rerun()

    st.markdown(f'<div class="menu-banner">🍽️ <b>Upcoming Host Menu & Drinks:</b> {latest_menu}</div>', unsafe_allow_html=True)
    m_c1, m_c2 = st.columns([4, 1])
    menu_input = m_c1.text_input("Update Menu / Food Notes", placeholder="e.g., Hosting Friday 7 PM — Burgers & wings provided, BYOB!", label_visibility="collapsed")
    if m_c2.button("Post Menu", use_container_width=True) and menu_input.strip():
        append_chat_row(conn, chat_df, user, f"[MENU] {menu_input.strip()}")
        st.rerun()

st.session_state["_ctx"] = {
    "conn": conn,
    "user": user,
    "is_admin": is_admin,
    "season_view": season_view,
    "ledger_df": ledger_df,
    "chat_df": chat_df,
    "stats_df": stats_df,
    "chip_leader": chip_leader,
    "bounty_map": bounty_map,
    "rsvp_map": rsvp_map,
    "bailout_map": bailout_map,
    "prop_list": prop_list,
    "hof_list": hof_list,
    "live_rebuys_map": live_rebuys_map,
    "ai_sessions_df": ai_sessions_df,
    "early_cashouts_list": early_cashouts_list,
    "deck_notes_list": deck_notes_list,
}

# ==========================================
# 3. MULTI-PAGE NAVIGATION ROUTER
# ==========================================
pages = [
    st.Page(render_league_hub, title="League Hub & Standings", icon="📊", url_path="league-hub", default=True),
    st.Page(render_night_control, title="Night Control Deck", icon="🎛️", url_path="night-control"),
    st.Page(render_ai_practice, title="AI Practice & Odds Lab", icon="🤖", url_path="ai-practice"),
    st.Page(render_player_locker, title="My Player Locker", icon="🪪", url_path="player-locker"),
    st.Page(render_season_and_rules, title="Season Finale & Rules", icon="🏁", url_path="season-rules"),
]

if is_admin:
    pages.append(
        st.Page(render_admin_vault, title="Admin Vault", icon="🔒", url_path="admin-vault")
    )

pg = st.navigation(pages, position="top")
pg.run()
