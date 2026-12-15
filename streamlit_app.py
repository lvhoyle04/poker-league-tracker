import streamlit as st
import pandas as pd
from datetime import date, datetime
from streamlit_gsheets import GSheetsConnection

st.set_page_config(page_title="Poker League Tracker", page_icon="♠️", layout="wide")

# --- CONFIGURATION ---
STARTING_BANKROLL = 100.00
STANDARD_BUYIN = 10.00
MIN_SESSIONS_ELIGIBLE = 4
TOTAL_SEASON_SESSIONS = 6

LEDGER_COLS = ["Session", "Date", "Host", "Player", "BuyIn_Total", "Rebuys", "CashOut", "Net"]
CHAT_COLS = ["Timestamp", "Player", "Message"]

# Pull player PINs from st.secrets["players"] if configured, otherwise fallback defaults
if "players" in st.secrets:
    PLAYERS = {
        name: {"pin": str(info["pin"]), "is_admin": bool(info.get("is_admin", False))}
        for name, info in st.secrets["players"].items()
    }
else:
    PLAYERS = {
        "Lukas": {"pin": "1111", "is_admin": True},
        "Brenden": {"pin": "2222", "is_admin": False},
        "Player 3": {"pin": "3333", "is_admin": False},
        "Player 4": {"pin": "4444", "is_admin": False},
        "Player 5": {"pin": "5555", "is_admin": False},
        "Player 6": {"pin": "6666", "is_admin": False},
    }

# --- GOOGLE SHEETS CONNECTION ---
conn = st.connection("gsheets", type=GSheetsConnection)

def load_ledger() -> pd.DataFrame:
    df = conn.read(worksheet="Ledger", ttl=5)
    if df is None or df.empty:
        return pd.DataFrame(columns=LEDGER_COLS)
    df = df.dropna(how="all")
    if df.empty:
        return pd.DataFrame(columns=LEDGER_COLS)
    for col in ["BuyIn_Total", "CashOut", "Net"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
    for col in ["Session", "Rebuys"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
    return df[LEDGER_COLS]

def load_chat() -> pd.DataFrame:
    df = conn.read(worksheet="Chat", ttl=5)
    if df is None or df.empty:
        return pd.DataFrame(columns=CHAT_COLS)
    df = df.dropna(how="all")
    if df.empty:
        return pd.DataFrame(columns=CHAT_COLS)
    return df[CHAT_COLS].astype(str)

if "user" not in st.session_state:
    st.session_state.user = None

# --- LOGIN SCREEN ---
if st.session_state.user is None:
    st.title("♠️ Season 1 Poker League")
    st.subheader("Sign in to check your bankroll & stats")

    with st.form("login_form"):
        selected_player = st.selectbox("Player", list(PLAYERS.keys()))
        entered_pin = st.text_input("4-Digit PIN", type="password", max_chars=4)
        submitted = st.form_submit_button("Enter League")

        if submitted:
            if PLAYERS[selected_player]["pin"] == entered_pin:
                st.session_state.user = selected_player
                st.rerun()
            else:
                st.error("Incorrect PIN.")
    st.stop()

# --- MAIN APP ---
current_user = st.session_state.user
is_admin = PLAYERS[current_user]["is_admin"]

col_head, col_logout = st.columns([5, 1])
with col_head:
    st.title("♠️ Season 1 Poker League")
    st.caption(
        f"Logged in as **{current_user}** | Starting Bankroll: **${STARTING_BANKROLL:.2f}** | "
        f"Trophy Eligibility: **{MIN_SESSIONS_ELIGIBLE}/{TOTAL_SEASON_SESSIONS} games**"
    )
with col_logout:
    if st.button("Log Out"):
        st.session_state.user = None
        st.rerun()

df = load_ledger()

# --- COMPUTE STANDINGS ---
standings_rows = []
for player in PLAYERS.keys():
    p_df = df[df["Player"] == player]
    sessions_played = len(p_df)
    net_profit = float(p_df["Net"].sum()) if not p_df.empty else 0.0
    bankroll = STARTING_BANKROLL + net_profit
    rebuys = int(p_df["Rebuys"].sum()) if not p_df.empty else 0
    best_night = float(p_df["Net"].max()) if not p_df.empty else 0.0
    eligible = "✅ Yes" if sessions_played >= MIN_SESSIONS_ELIGIBLE else f"{sessions_played}/{MIN_SESSIONS_ELIGIBLE}"

    standings_rows.append({
        "Player": player,
        "Bankroll": bankroll,
        "Net (+/-)": net_profit,
        "Games": sessions_played,
        "Trophy Eligible": eligible,
        "Best Night": best_night,
        "Rebuys": rebuys,
    })

standings_df = (
    pd.DataFrame(standings_rows)
    .sort_values(by=["Bankroll", "Best Night", "Rebuys"], ascending=[False, False, True])
    .reset_index(drop=True)
)
standings_df.index += 1

# --- PERSONAL KPI BANNER ---
my_stats = standings_df[standings_df["Player"] == current_user].iloc[0]
my_rank = standings_df[standings_df["Player"] == current_user].index[0]

m1, m2, m3, m4 = st.columns(4)
m1.metric("Your Rank", f"#{my_rank} of {len(PLAYERS)}")
m2.metric("Current Bankroll", f"${my_stats['Bankroll']:.2f}", f"{my_stats['Net (+/-)']:+.2f}")
m3.metric("Games Played", f"{my_stats['Games']} / {TOTAL_SEASON_SESSIONS}", f"Eligible: {my_stats['Trophy Eligible']}")
m4.metric("Season Rebuys", my_stats["Rebuys"])

st.divider()

# --- TABS ---
tabs = ["🏆 Leaderboard & Charts", "💬 League Chat", "📜 Session History", "📖 House Rules"]
if is_admin:
    tabs.append("🔐 Commissioner: Log Game")

active_tabs = st.tabs(tabs)

# TAB 1: LEADERBOARD & CHARTS
with active_tabs[0]:
    st.subheader("Season Standings")
    formatted_standings = standings_df.copy()
    formatted_standings["Bankroll"] = formatted_standings["Bankroll"].map("${:,.2f}".format)
    formatted_standings["Net (+/-)"] = formatted_standings["Net (+/-)"].map("{:+,.2f}".format)
    formatted_standings["Best Night"] = formatted_standings["Best Night"].map("{:+,.2f}".format)
    st.dataframe(formatted_standings, use_container_width=True)

    st.subheader("Bankroll Progression")
    if df.empty:
        st.info("No games logged yet. Once Session 1 is recorded, everyone's bankroll trajectory will appear here.")
    else:
        sessions = sorted(df["Session"].unique())
        chart_data = {p: [STARTING_BANKROLL] for p in PLAYERS.keys()}

        for s in sessions:
            for p in PLAYERS.keys():
                prev_bal = chart_data[p][-1]
                s_row = df[(df["Session"] == s) & (df["Player"] == p)]
                net_change = float(s_row["Net"].values[0]) if not s_row.empty else 0.0
                chart_data[p].append(prev_bal + net_change)

        chart_df = pd.DataFrame(chart_data, index=["Start"] + [f"Game {s}" for s in sessions])
        st.line_chart(chart_df)

# TAB 2: LEAGUE CHAT (Auto-refreshes every 15 seconds)
with active_tabs[1]:
    st.subheader("League Trash Talk & Scheduling")

    @st.fragment(run_every="15s")
    def render_chat_feed():
        chat_df = load_chat()
        chat_box = st.container(height=380)
        with chat_box:
            if chat_df.empty:
                st.info("No messages yet. Start the trash talk below!")
            else:
                leader_name = standings_df.iloc[0]["Player"] if not df.empty else None
                for _, row in chat_df.tail(50).iterrows():
                    avatar = "👑" if row["Player"] == leader_name else "♠️"
                    with st.chat_message(row["Player"], avatar=avatar):
                        st.markdown(f"**{row['Player']}** · *{row['Timestamp']}*")
                        st.write(row["Message"])

    render_chat_feed()

    new_msg = st.chat_input("Drop a message, schedule the next host, or talk trash...")
    if new_msg:
        current_chat = load_chat()
        timestamp = datetime.now().strftime("%b %d, %I:%M %p")
        new_row = pd.DataFrame([{"Timestamp": timestamp, "Player": current_user, "Message": new_msg}])
        updated_chat = pd.concat([current_chat, new_row], ignore_index=True)
        conn.update(worksheet="Chat", data=updated_chat)
        st.rerun()

# TAB 3: SESSION HISTORY
with active_tabs[2]:
    st.subheader("Game-by-Game Results")
    if df.empty:
        st.info("No sessions logged yet.")
    else:
        st.dataframe(
            df.sort_values(by=["Session", "Net"], ascending=[False, False]),
            use_container_width=True,
            hide_index=True,
        )

# TAB 4: HOUSE RULES
with active_tabs[3]:
    st.markdown(f"""
    ### Season 1 Official Rules
    * **Starting Virtual Bankroll:** `${STARTING_BANKROLL:.2f}` per player.
    * **Monthly Buy-In:** `${STANDARD_BUYIN:.2f}` (1,000 units / 55 chips: 30 Red @ $0.05, 22 Blue @ $0.25, 3 Green @ $1.00).
    * **Rebuy Limit:** Max **1 rebuy** (`$10.00`) per night, allowed only during the first 90 minutes (issued as 1 Black + 5 Green or 2 Black).
    * **Blinds (3-Hour Session):** Hour 1: `$0.05/$0.10` $\\rightarrow$ Hour 2: `$0.10/$0.20` $\\rightarrow$ Hour 3: `$0.25/$0.50` (color up Reds at Hour 3).
    * **Side Games:**
      * **7-2 Bounty:** Win a pot with 7-2 offsuit (show both cards) and every opponent pays you `$0.25` (1 Blue).
      * **Hourly Bomb Pots:** At Hour 2 & Hour 3 blind increases, everyone antes `$0.25` (1 Blue) and deals straight to the flop.
      * **Run It Twice:** Optional on pre-river all-ins if both players agree.
    * **Hard Stop:** 3 hours after the first deal; finish the active hand + one full orbit, count chips, and verify zero-sum totals.
    * **Championship Eligibility:** Must play at least **{MIN_SESSIONS_ELIGIBLE} of {TOTAL_SEASON_SESSIONS}** sessions to win the trophy.
    * **Hosting:** Rotates neutrally among all 6 players; host provides venue, food, and drinks with no chip perks.
    """)

# TAB 5: COMMISSIONER ADMIN PANEL
if is_admin:
    with active_tabs[4]:
        st.subheader("Log Completed Session")
        st.caption("Enter who played, whether they used their 1 rebuy, and their final chip count at cash-out.")

        with st.form("log_game_form"):
            c1, c2, c3 = st.columns(3)
            session_num = c1.number_input(
                "Session #", min_value=1, max_value=12, value=int(df["Session"].max() + 1) if not df.empty else 1
            )
            session_date = c2.date_input("Date", value=date.today())
            host_name = c3.selectbox("Host", list(PLAYERS.keys()))

            st.markdown("---")
            player_inputs = {}
            for p in PLAYERS.keys():
                pc1, pc2, pc3 = st.columns([2, 1, 2])
                played = pc1.checkbox(f"{p} Played", value=True, key=f"play_{p}")
                rebuy = pc2.checkbox("1 Rebuy (+$10)", value=False, key=f"rebuy_{p}")
                cashout = pc3.number_input(f"{p} Cash-Out ($)", min_value=0.0, step=0.05, value=10.00, key=f"out_{p}")
                player_inputs[p] = (played, rebuy, cashout)

            save_btn = st.form_submit_button("Save Session Results")

            if save_btn:
                new_rows = []
                total_in = 0.0
                total_out = 0.0
                for p, (played, rebuy, cashout) in player_inputs.items():
                    if played:
                        buyin_total = STANDARD_BUYIN + (STANDARD_BUYIN if rebuy else 0.0)
                        net = round(cashout - buyin_total, 2)
                        total_in += buyin_total
                        total_out += cashout
                        new_rows.append({
                            "Session": int(session_num),
                            "Date": str(session_date),
                            "Host": host_name,
                            "Player": p,
                            "BuyIn_Total": buyin_total,
                            "Rebuys": 1 if rebuy else 0,
                            "CashOut": round(cashout, 2),
                            "Net": net,
                        })

                if round(total_in, 2) != round(total_out, 2):
                    st.warning(
                        f"⚠️ Chip count mismatch: Total Buy-Ins = ${total_in:.2f}, Total Cash-Outs = ${total_out:.2f}. "
                        "Double-check the chip counts before saving!"
                    )
                else:
                    updated_ledger = pd.concat([df, pd.DataFrame(new_rows)], ignore_index=True)
                    conn.update(worksheet="Ledger", data=updated_ledger)
                    st.success(f"Session #{session_num} saved to Google Sheets! Standings updated.")
                    st.rerun()
