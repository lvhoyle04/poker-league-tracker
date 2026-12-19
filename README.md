# ♠️ Season 1 Poker League HUD

A multi-page Streamlit web application and Google Sheets telemetry system built for a closed 6-player home poker league (`Lukas`, `Brenden`, `Wes`, `Caleb`, `Jackson`, and `Daniel`). The app tracks virtual bankrolls, econometric player metrics, Elo ratings, live blind levels with voice/chime announcements, mid-session cash-outs, solo 6-max AI practice sessions, and end-of-night zero-sum chip audits.

- **Live App:** https://pokerleaguetracker.streamlit.app
- **Backend:** Google Sheets via `st-gsheets-connection`

---

## ✨ Key Features & Multi-Page Architecture

The app uses PIN-authenticated routing (`st.navigation`) with a persistent top KPI strip (Effective Bankroll, Season Net P/L in `$` and Big Blinds, Elo Rating, Rank Movement, Badges, and 4-of-6 Trophy Eligibility), a **Season 1 / All-Time Career** view toggle, and a collapsible **Next Game RSVP Quorum & Host Hospitality Menu** bar.

### 1. 📊 League Hub & Standings (`app_pages/league_hub.py`)
- **Official Power Rankings:** Automatically sorted by Effective Bankroll, Single-Night Peak Profit, and Rebuy Efficiency, with rank-change indicators (`▲` / `▼`) and dynamic status badges (`👑 Leader`, `🔥 Heater`, `🎯 7-2 Menace`, `🛡️ Iron Man`, `🎢 Action`, `🧱 Steady`, `🏦 Bailout`).
- **Season Award Race Cards:** Live tracking for **Golden 7-2** (most 7-2 offsuit bounties), **Brick Wall** (lowest session volatility), **Action Man** (highest table swings), and **Wooden Spoon** (6th-place Season 2 kickoff snack duty).
- **Visual Analytics Suite:** Interactive multi-player Bankroll Progression Curve, Session Swing Boxplot, and Rivalry Correlation Heatmap.
- **Host Venue Personas & Splits:** Classifies each host's table tendencies (*The Rebuy Factory*, *The House Tollbooth*, *The Charity Casino*, *The Cooler Den*, *The Quiet Room*) and calculates Host vs. Away averages and Home-Court Edge.
- **Table Telemetry, Side Bets & Chat:** Hot/Cursed Seat tracker, Player Prop & Side-Bet ledger, Hall of Fame & 7-2 Bounty Wall, and live League Chat (automatically awarding a `👑` icon to the current #1 bankroll leader).

### 2. 🎛️ Night Control Deck (`app_pages/night_control.py`)
- **3-Hour Blind Clock & Voice Announcer:** Countdown timer with flashing neon border alerts, in-memory WAV audio chimes (compatible with macOS Safari and mobile browsers), and browser Text-to-Speech (`speechSynthesis`) announcements at Start, Hour 2 (`60m`), Rebuy Close / Cash-Out Open (`90m`), Hour 3 (`120m`), and Hard Stop (`180m`), plus manual soundboard buttons and independent **Voice** and **Sound** toggles.
- **Live Rebuy & Table Bank Monitor:** Real-time table bank accounting and one-tap `+1 Rebuy` logging during the first 90 minutes.
- **Mid-Session Early Cash-Out Lock:** Enforces the 90-minute lockout and requires confirmation of 1 full orbit (6 hands) advance notice before locking a departing player's physical chip count into the evening's audit.
- **Multi-Way All-In Side-Pot Calculator:** Splits multi-way all-in wagers into exact **Main Pot** and **Side Pot** payouts with eligible winners.
- **Bounty Logger & Randomizers:** Instant 7-2 offsuit bounty and Hall of Fame hand logger, plus randomized draws for Starting Seats 1–6 (`Dealer`, `SB`, `BB`) and Season 1 Hosting Order (`Games 1–6`).
- **Commissioner End-of-Night Chip Audit (Admin-Only):** Per-player physical chip counter (`Red $0.05`, `Blue $0.25`, `Green $1.00`, `Black $5.00`), 6 White All-In chip verification, automatic merge of mid-session early cash-outs, strict `$0.00` zero-sum variance validation, session rollback/delete controls, bailout loan management, CSV export, and an instant iMessage/group text recap generator.

### 3. 🤖 AI Practice & Odds Lab (`app_pages/ai_practice.py`)
- **Solo 6-Max Neon Felt Table (`$0.05 / $0.10`):** Full 6-max Texas Hold'em simulator with quick bet-sizing buttons (`½ Pot`, `¾ Pot`, `Pot`, `All-In`), post-fold board runouts, and positional P/L tracking (`BTN`, `CO`, `HJ`, `UTG`, `SB`, `BB`).
- **6 AI Opponent Lineups:** Includes **League Clones (Real Roster)** modeled on `Lukas`, `Brenden`, `Wes`, `Caleb`, `Jackson`, and `Daniel`, plus **Leak-Targeted Pool**, **Mixed League Table**, **Casual Home Game**, **Balanced 6-Max**, and **Shark Tank**.
- **4 Scenario Drills:** **Standard 6-Max Cash**, **Hourly Bomb Pot Drill** (`$0.25` ante straight to flop), **7-2 Bounty Bluff Challenge** (dealt `7♦2♣` every hand), and **20 BB Short-Stack Drill**.
- **Table Customization:** Choose from four matched card decks—**Neon Royale**, **Classic Casino**, **Royal Gold**, and **Midnight Galaxy**—with coordinated card backs, suit colors, and stylized Jack/Queen/King artwork; pick from four felt colors and optionally enable chip/action sounds.
- **Equity Advisor & Leak Diagnostics:** Live Monte Carlo equity vs. pot-odds advisor, automated post-hand decision report cards (`+EV Call` vs. `-EV Call Leak`), and session-end coaching on `VPIP %`, `PFR %`, `Flop C-Bet %`, `WTSD %`, and `Won at SD %`.
- **Odds Calculator & Range Matrix:** Interactive Flop/Turn outs calculator (with Rule of 4 & 2 shortcuts), color-coded 13×13 6-max starting hand matrix, draw probability tables, and 7-card river hand rankings.

### 4. 🪪 My Player Locker (`app_pages/player_locker.py`)
- Individual scouting cards displaying high/low bankroll marks, active win streaks, peak Elo, Profit Factor, Sharpe Ratio, Max Drawdown, Rebuy Survival %, game-by-game bankroll curves, and saved AI practice history with cleanup controls.

### 5. 🏁 Season Finale & Rules (`app_pages/season_and_rules.py`)
- **5,000-Trial Monte Carlo Simulator:** Projects **Title Win %**, **Top 2 Finish %**, and **Wooden Spoon (6th Place) %** across the remaining schedule.
- **Game 6 Finale Scenarios:** Dollar gaps to 1st place, tiebreaker standings, and remaining games needed for the 4-of-6 championship eligibility requirement.
- **Chip Breakdown & Deck Wear Log:** Reference table for starting chip stacks and a shared Card Deck Rotation & Wear Log.
- **Multi-Season Vault:** Side-by-side Season 1 vs. Season 2+ career comparison.

### 6. 🔒 Admin Vault (`app_pages/admin_vault.py` — Commissioner Eyes-Only)
- Registered in `st.navigation` **only** when `is_admin = true` (completely hidden from non-commissioner players).
- Reads from the dedicated `Logins` worksheet tab to display total logins, active roster coverage, per-player login frequency, traffic share, first/last seen timestamps, log maintenance controls, and CSV export.

---

## 📁 Repository Structure

```text
poker-league-tracker/
├── streamlit_app.py              # Main entrypoint, PIN auth gate, top HUD strip & page router
├── league_data.py                # Google Sheets I/O, stats engine, Elo/Monte Carlo math & recap builder
├── state_manager.py              # Session state initialization and post-commit live state reset
├── ui_visuals.py                 # Custom dark-neon CSS, PWA styling, themed card decks & felt renderer
├── ai_engine.py                  # 6-max Hold'em hand evaluator, bot logic, leak tracking & equity math
├── requirements.txt              # Python dependencies
├── .streamlit/
│   └── secrets.toml              # Local secrets (gitignored; configured in Streamlit Cloud)
└── app_pages/
    ├── league_hub.py             # Standings, charts, host personas, prop bets, Hall of Fame & chat
    ├── night_control.py          # 3-hour voice/chime clock, live rebuys, early exits, side pots & chip audit
    ├── ai_practice.py            # AI simulator, deck/felt customization, sounds, drills & odds tools
    ├── player_locker.py          # Player scouting profiles, bankroll arcs & saved AI practice logs
    ├── season_and_rules.py       # 5,000-trial Monte Carlo simulator, finale tiebreakers, chips & deck log
    └── admin_vault.py            # Commissioner-only login audit dashboard & CSV export
```

---

## 🃏 League Format & Rules Summary

| Parameter | Rule / Value |
| :--- | :--- |
| **Season Cadence** | 6 monthly sessions (1 game per calendar month over a 6-month season) |
| **Championship Eligibility** | Must buy into at least **4 of 6** scheduled sessions |
| **Starting Bankroll / Buy-In** | `$100.00` virtual opening balance; `$10.00` session buy-in (`1,000` units @ `100 units = $1.00`) |
| **Starting Stack (55 Chips)** | 30 Red (`$0.05`) + 22 Blue (`$0.25`) + 3 Green (`$1.00`) + 1 White All-In marker (`$0.00`) |
| **Blind Levels (3 Hours)** | **Hr 1:** `$0.05/$0.10` • **Hr 2:** `$0.10/$0.20` (`$0.25` Bomb Pot) • **Hr 3:** `$0.25/$0.50` (Color up Reds + `$0.25` Bomb Pot) |
| **Rebuy Cutoff** | Max 1 rebuy (`$10.00`) during the **first 90 minutes** only (issued as 1 Black + 5 Green or 2 Black) |
| **Early Cash-Out Policy** | Locked for first **90 minutes**; opens at Minute 90 with **1 full orbit (6 hands) advance notice** and permanent session exit |
| **Hard Stop** | At `180 minutes`, finish current hand + **1 full concluding orbit** |
| **7-2 Offsuit Bounty** | `$0.25` (1 Blue chip) from every active opponent when winning any pot with `7-2` offsuit |
| **Insolvency Bailout** | One-time `$50.00` virtual loan if bankroll drops below `$10.00` (`-25%` season-end penalty or `$5.00` cash buyout) |

---

## 🗄️ Google Sheets Database Schema

Create a Google Sheet with **four worksheet tabs**, using these exact tab names and Row 1 headers (paste each header row starting in cell A1):

1. **`Ledger`**
   ```text
   Session | Date | Host | Player | BuyIn_Total | Rebuys | CashOut | Net
   ```
2. **`Chat`**
   ```text
   Timestamp | Player | Message
   ```
   *(Stores league chat messages alongside structured metadata tags such as `[RSVP]`, `[MENU]`, `[REBUY_LIVE]`, `[EARLY_CASHOUT]`, `[7-2 BOUNTY]`, `[HALL_OF_FAME]`, `[PROP_OPEN]`, `[PROP_SETTLED]`, `[BAILOUT_GRANTED]`, `[DECK_NOTE]`, and `[AI_SESSION]`.)*
3. **`Logins`**
   ```text
   Timestamp | Player | Event
   ```
   *(Dedicated audit worksheet populated on PIN unlock and displayed exclusively in the Commissioner's `Admin Vault`.)*
4. **`Clones`**
   ```text
   Player | Hands | VPIP | PFR | CBet_Opp | CBet_Made | Saw_Flop | WTSD | WSD_Won | Last_Updated
   ```
   *(Stores accumulated AI practice statistics used to tune the League Clone opponents.)*

---

## ⚙️ Local Setup & Streamlit Cloud Configuration

### 1. Install Dependencies
```bash
git clone [https://github.com/lvhoyle04/poker-league-tracker.git](https://github.com/lvhoyle04/poker-league-tracker.git)
cd poker-league-tracker
pip install -r requirements.txt
```

### 2. Configure Secrets (`.streamlit/secrets.toml`)
Create `.streamlit/secrets.toml` in the project root locally (or paste the TOML into **App Settings → Secrets** on Streamlit Community Cloud). A downloaded Google service-account JSON key is **not** itself a TOML file: copy the values for `project_id`, `private_key_id`, `private_key`, `client_email`, `client_id`, and the URL fields into the matching entries below. Keep the `\n` escapes in the JSON `private_key` value. Set `spreadsheet` to your Google Sheet URL, and choose a distinct 4-digit PIN for each player. Share the Sheet with the service account's `client_email` as an Editor. If the local file is missing, the app will show a setup message instead of opening the login screen. Keep credentials private; `.streamlit/secrets.toml` is excluded by `.gitignore`. Restart Streamlit after saving the file.

```toml
[connections.gsheets]
spreadsheet = "https://docs.google.com/spreadsheets/d/YOUR_SHEET_ID/edit"
type = "service_account"
project_id = "your-gcp-project-id"
private_key_id = "your-private-key-id"
private_key = "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"
client_email = "your-service-account@your-project.iam.gserviceaccount.com"
client_id = "your-client-id"
auth_uri = "https://accounts.google.com/o/oauth2/auth"
token_uri = "https://oauth2.googleapis.com/token"
auth_provider_x509_cert_url = "https://www.googleapis.com/oauth2/v1/certs"
client_x509_cert_url = "https://www.googleapis.com/robot/v1/metadata/x509/YOUR_SERVICE_ACCOUNT_EMAIL"

[players.Lukas]
pin = "REPLACE_WITH_4_DIGIT_PIN"
is_admin = true

[players.Brenden]
pin = "REPLACE_WITH_4_DIGIT_PIN"
is_admin = false

[players.Wes]
pin = "REPLACE_WITH_4_DIGIT_PIN"
is_admin = false

[players.Caleb]
pin = "REPLACE_WITH_4_DIGIT_PIN"
is_admin = false

[players.Jackson]
pin = "REPLACE_WITH_4_DIGIT_PIN"
is_admin = false

[players.Daniel]
pin = "REPLACE_WITH_4_DIGIT_PIN"
is_admin = false
```

### 3. Run Locally
```bash
streamlit run streamlit_app.py
```

### 4. Mobile Home-Screen Installation (PWA Tip)
- **iPhone (Safari):** Open `https://pokerleaguetracker.streamlit.app`, tap **Share (`□↑`)**, and select **Add to Home Screen**.
- **Android (Chrome):** Open the URL, tap **Menu (`⋮`)**, and select **Add to Home Screen**.
