# ♠️ Season 1 Poker League Tracker

A mobile-friendly Streamlit web application built to track bankrolls, session history, championship eligibility, and league chat for a 6-player home poker league. Powered by **Streamlit** and backed by **Google Sheets** for persistent, zero-cost storage.

---

## Features

* **PIN-Based Player Login:** Lightweight 4-digit PIN authentication configured via Streamlit Secrets (`secrets.toml`).
* **Live Leaderboard & KPI Banner:** Tracks current virtual bankroll, net profit/loss, season rank, best single night, rebuy counts, and championship trophy eligibility (`4 of 6` games required).
* **Bankroll Progression Chart:** Interactive line chart plotting every player's bankroll trajectory across the season.
* **League Chat & Trash Talk:** Auto-refreshing (`15s`) group chat feed with crown badges for the current chip leader.
* **Session History & House Rules:** Full ledger of past sessions alongside a quick-reference sheet for blind structures, chip breakdowns, and side games.
* **Commissioner Admin Panel:** Restricted admin tab for logging completed sessions with automatic zero-sum chip count verification (`Total Buy-Ins == Total Cash-Outs`).

---

## Season 1 League Format

* **Roster:** 6 Players (Lukas, Brenden, Wes, Caleb, Jackson, Daniel)
* **Starting Virtual Bankroll:** `$100.00` per player
* **Session Buy-In:** `$10.00` (55 chips: `30 Red @ $0.05`, `22 Blue @ $0.25`, `3 Green @ $1.00`)
* **Rebuy Rule:** Max `1` rebuy (`$10.00`) per session within the first 90 minutes
* **Blind Structure (3-Hour Hard Stop):**
  * **Hour 1:** `$0.05 / $0.10`
  * **Hour 2:** `$0.10 / $0.20`
  * **Hour 3:** `$0.25 / $0.50`
* **Side Games:** `$0.25` 7-2 offsuit bounty, `$0.25` hourly bomb pots at blind increases, and optional Run It Twice on pre-river all-ins
* **Trophy Eligibility:** Must play at least **4 of 6** season sessions

---

## Tech Stack

* **Frontend / Hosting:** [Streamlit](https://streamlit.io/) & Streamlit Community Cloud
* **Database:** Google Sheets via `st-gsheets-connection`
* **Data Processing:** `pandas`

---

## Project Structure

```text
poker-league-tracker/
├── streamlit_app.py   # Main Streamlit application, UI tabs, and Google Sheets logic
├── requirements.txt   # Python dependencies
└── README.md          # Project documentation
```

---

## Setup & Deployment

### 1. Google Sheets Database
Create a Google Sheet with two tabs and exact Row 1 headers:
* **`Ledger`:** `Session`, `Date`, `Host`, `Player`, `BuyIn_Total`, `Rebuys`, `CashOut`, `Net`
* **`Chat`:** `Timestamp`, `Player`, `Message`

### 2. Google Cloud Service Account
1. Create a project in [Google Cloud Console](https://console.cloud.google.com/) and enable the **Google Sheets API** and **Google Drive API**.
2. Create a **Service Account**, generate a JSON key, and share your Google Sheet with the service account's `client_email` as an **Editor**.

### 3. Streamlit Cloud Secrets (`secrets.toml`)
Add your Google Sheet URL, service account credentials, and player PINs under **App Settings → Secrets**:

```toml
[connections.gsheets]
spreadsheet = "YOUR_GOOGLE_SHEET_URL"
type = "service_account"
project_id = "YOUR_PROJECT_ID"
private_key_id = "YOUR_PRIVATE_KEY_ID"
private_key = "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"
client_email = "YOUR_SERVICE_ACCOUNT_EMAIL"
client_id = "YOUR_CLIENT_ID"
auth_uri = "https://accounts.google.com/o/oauth2/auth"
token_uri = "https://oauth2.googleapis.com/token"
auth_provider_x509_cert_url = "https://www.googleapis.com/oauth2/v1/certs"
client_x509_cert_url = "YOUR_CERT_URL"

[players.Lukas]
pin = "1111"
is_admin = true

[players.Brenden]
pin = "2222"
is_admin = false
```

---

## Mobile Installation (iPhone / Android)

1. Open the live `.streamlit.app` link in **Safari** (iOS) or **Chrome** (Android).
2. Tap **Share** (`iOS`) or the **Menu (`⋮`)** (`Android`) and select **Add to Home Screen**.
