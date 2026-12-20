import streamlit as st


def ensure_state(roster: list) -> None:
    """Initializes all namespaced session_state keys safely across page reruns."""
    defaults = {
        "authenticated_user": None,
        "is_admin": False,
        "seat_order": roster.copy(),
        "host_order": roster.copy(),
        "hud_early_cashouts": {},  # {player: {"cashout": float, "minute": int, "rebuys": int}}
        "hud_bomb_pots": 0,
        "sim_preset": "League Clones (Real Roster)",
        "sim_scenario": "Standard 6-Max Cash",
        "sim_start_stack": 10.00,
        "sim_seats": None,
        "sim_dealer_idx": 0,
        "sim_hand_num": 0,
        "sim_hero_stats": None,
        "sim_hand": None,
        "sim_game_over": "",
        "sim_session_saved": False,
        "sim_replay_history": [],
        "sim_replay_idx": -1,
        "sim_pos_lock": "Any / Rotate",
        "sim_goal_buyins": 0.0,
        "sim_stoploss_buyins": 0.0,
        "sim_auto_deal": False,
        "sim_compact_mode": False,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def reset_ai_session_state() -> None:
    """Cancels/ends the active AI practice session cleanly without logging to Sheets."""
    st.session_state.sim_seats = None
    st.session_state.sim_dealer_idx = 0
    st.session_state.sim_hand_num = 0
    st.session_state.sim_hero_stats = None
    st.session_state.sim_hand = None
    st.session_state.sim_game_over = ""
    st.session_state.sim_session_saved = False
    st.session_state.sim_replay_history = []
    st.session_state.sim_replay_idx = -1


def reset_live_night_state() -> None:
    """Clears transient live game-night tracking after a session is committed to Ledger."""
    st.session_state.hud_early_cashouts = {}
    st.session_state.hud_bomb_pots = 0
