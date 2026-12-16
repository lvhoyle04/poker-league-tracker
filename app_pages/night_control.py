import random
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from datetime import datetime
from league_data import (
    ROSTER,
    BUYIN_AMOUNT,
    DECK_OPTIONS,
    fmt_signed_usd,
    calculate_side_pots,
    append_chat_row,
    load_chat,
    compute_host_venue_stats,
    compute_seat_telemetry,
    build_imessage_recap,
)
from state_manager import reset_live_night_state


def render_night_control() -> None:
    ctx = st.session_state["_ctx"]
    conn = ctx["conn"]
    user = ctx["user"]
    is_admin = ctx["is_admin"]
    ledger_df = ctx["ledger_df"]
    stats_df = ctx["stats_df"]
    rsvp_map = ctx["rsvp_map"]
    live_rebuys_map = ctx["live_rebuys_map"]

    st.subheader("🎛️ Commissioner Night Control Deck & Live Table Operations")
    t_col1, t_col2 = st.columns([1.28, 1])

    with t_col1:
        st.markdown("#### ⏱️ 3-Hour Blind Clock & Voice Announcer")
        components.html(
            """
            <style>
                @keyframes pulseFlash {
                    0% { box-shadow: 0 0 10px #00F5D4; border-color: #00F5D4; }
                    50% { box-shadow: 0 0 42px #F472B6; border-color: #F472B6; }
                    100% { box-shadow: 0 0 10px #00F5D4; border-color: #00F5D4; }
                }
                .flash-active { animation: pulseFlash 0.85s infinite; }
                .sb-btn {
                    background: #0F172A;
                    color: #E2E8F0;
                    border: 1px solid #38BDF8;
                    border-radius: 8px;
                    padding: 6px 10px;
                    font-size: 0.76rem;
                    font-weight: 700;
                    cursor: pointer;
                }
                .sb-btn:hover { background: #1E293B; border-color: #00F5D4; color: #00F5D4; }
            </style>
            <div id="clock-shell" style="background:linear-gradient(135deg,#0F172A,#1E293B);border:2px solid #00F5D4;border-radius:16px;padding:18px;text-align:center;font-family:sans-serif;box-shadow:0 0 24px rgba(0,245,212,0.16);color:#E2E8F0;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
                    <span id="lvl-banner" style="font-size:0.80rem;font-weight:700;color:#38BDF8;letter-spacing:0.07em;text-transform:uppercase;">LEVEL 1 • HOUR 1 (100 BB DEEP)</span>
                    <div style="display:flex;gap:6px;">
                        <button id="voice-btn" onclick="toggleVoice()" style="background:#0F172A;color:#C084FC;border:1px solid #C084FC;border-radius:6px;padding:3px 8px;font-size:0.74rem;cursor:pointer;">🗣️ Voice On</button>
                        <button id="mute-btn" onclick="toggleMute()" style="background:#0F172A;color:#00F5D4;border:1px solid #38BDF8;border-radius:6px;padding:3px 8px;font-size:0.74rem;cursor:pointer;">🔊 Sound On</button>
                    </div>
                </div>
                <div id="clock-display" style="font-size:3.1rem;font-weight:900;font-family:monospace;color:#00F5D4;letter-spacing:0.06em;margin:6px 0;">03:00:00</div>
                <div id="blinds-txt" style="font-size:1.12rem;font-weight:800;color:#F8FAFC;">Blinds: $0.05 / $0.10 (1 Red / 2 Red)</div>
                <div id="rebuy-txt" style="font-size:0.86rem;color:#F472B6;margin-top:6px;">🟢 Rebuy Window Open • Cash-Outs Locked (90m left)</div>
                <div id="voice-status" style="font-size:0.74rem;color:#94A3B8;margin-top:4px;min-height:16px;">Auto-announces at 60m, 90m, 120m & 180m (keep tab open)</div>
                <div style="margin-top:10px;display:flex;gap:8px;justify-content:center;">
                    <button onclick="startClock()" style="background:#00F5D4;color:#05080F;border:none;border-radius:8px;padding:8px 16px;font-weight:800;cursor:pointer;">▶️ Start</button>
                    <button onclick="pauseClock()" style="background:#1E293B;color:#E2E8F0;border:1px solid #475569;border-radius:8px;padding:8px 16px;font-weight:700;cursor:pointer;">⏸️ Pause</button>
                    <button onclick="resetClock()" style="background:#1E293B;color:#F472B6;border:1px solid #F472B6;border-radius:8px;padding:8px 16px;font-weight:700;cursor:pointer;">⏹️ Reset</button>
                </div>
                <div style="margin-top:12px;padding-top:10px;border-top:1px solid rgba(148,163,184,0.2);">
                    <div style="font-size:0.70rem;color:#94A3B8;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:6px;">Manual Voice & Chime Callouts</div>
                    <div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:center;">
                        <button class="sb-btn" onclick="playFx('bomb')">💣 Bomb Pot ($0.25)</button>
                        <button class="sb-btn" onclick="playFx('rebuy')">🔒 Rebuys Closed / Cash-Outs Open</button>
                        <button class="sb-btn" onclick="playFx('bounty')">🎯 7-2 Bounty!</button>
                        <button class="sb-btn" onclick="playFx('orbit')">🚨 Final Orbit</button>
                    </div>
                </div>
            </div>
            <script>
                const TOTAL_SEC = 10800;
                let timerId = null;
                let announced = {};
                let isMuted = localStorage.getItem("poker_clock_muted") === "true";
                let isVoiceOn = localStorage.getItem("poker_clock_voice") !== "false";
                const sharedAudio = new Audio();
                let currentBlobUrl = null;

                function updateToggleBtns() {
                    document.getElementById("mute-btn").innerText = isMuted ? "🔇 Muted" : "🔊 Sound On";
                    document.getElementById("voice-btn").innerText = isVoiceOn ? "🗣️ Voice On" : "🙊 Voice Off";
                }

                function unlockMediaOnGesture() {
                    try {
                        if ("speechSynthesis" in window) {
                            const silentUtter = new SpeechSynthesisUtterance("");
                            silentUtter.volume = 0;
                            window.speechSynthesis.speak(silentUtter);
                        }
                    } catch (e) {}
                }

                function toggleMute() {
                    isMuted = !isMuted;
                    localStorage.setItem("poker_clock_muted", String(isMuted));
                    updateToggleBtns();
                    if (!isMuted) {
                        unlockMediaOnGesture();
                        announceEvent([660, 880], "Audio and voice announcer enabled.", 0.14);
                    } else if ("speechSynthesis" in window) {
                        window.speechSynthesis.cancel();
                    }
                }

                function toggleVoice() {
                    isVoiceOn = !isVoiceOn;
                    localStorage.setItem("poker_clock_voice", String(isVoiceOn));
                    updateToggleBtns();
                    if (isVoiceOn && !isMuted) {
                        unlockMediaOnGesture();
                        speakText("Voice announcements enabled.");
                    } else if (!isVoiceOn && "speechSynthesis" in window) {
                        window.speechSynthesis.cancel();
                    }
                }

                function speakText(text) {
                    const statusEl = document.getElementById("voice-status");
                    if (statusEl && text) {
                        statusEl.innerText = "📢 " + text;
                    }
                    if (isMuted || !isVoiceOn || !text) return;
                    try {
                        if ("speechSynthesis" in window) {
                            window.speechSynthesis.cancel();
                            const utter = new SpeechSynthesisUtterance(text);
                            utter.rate = 1.0;
                            utter.pitch = 1.0;
                            utter.volume = 1.0;
                            window.speechSynthesis.speak(utter);
                        }
                    } catch (e) {
                        console.warn("Speech synthesis error:", e);
                    }
                }

                function buildWavBlobUrl(freqs, noteDur) {
                    const sampleRate = 22050;
                    const step = 0.16;
                    const totalDur = (freqs.length - 1) * step + noteDur + 0.04;
                    const totalSamples = Math.floor(sampleRate * totalDur);
                    const dataSize = totalSamples * 2;
                    const buffer = new ArrayBuffer(44 + dataSize);
                    const view = new DataView(buffer);

                    function writeStr(offset, str) {
                        for (let i = 0; i < str.length; i++) {
                            view.setUint8(offset + i, str.charCodeAt(i));
                        }
                    }

                    writeStr(0, "RIFF");
                    view.setUint32(4, 36 + dataSize, true);
                    writeStr(8, "WAVE");
                    writeStr(12, "fmt ");
                    view.setUint32(16, 16, true);
                    view.setUint16(20, 1, true);
                    view.setUint16(22, 1, true);
                    view.setUint32(24, sampleRate, true);
                    view.setUint32(28, sampleRate * 2, true);
                    view.setUint16(32, 2, true);
                    view.setUint16(34, 16, true);
                    writeStr(36, "data");
                    view.setUint32(40, dataSize, true);

                    for (let s = 0; s < totalSamples; s++) {
                        const t = s / sampleRate;
                        let sampleVal = 0.0;
                        for (let n = 0; n < freqs.length; n++) {
                            const localT = t - n * step;
                            if (localT >= 0 && localT <= noteDur) {
                                const env = Math.pow(1.0 - localT / noteDur, 1.5);
                                const wave = Math.sin(2 * Math.PI * freqs[n] * localT) + 0.3 * Math.sin(4 * Math.PI * freqs[n] * localT);
                                sampleVal += wave * 0.42 * env;
                            }
                        }
                        const clamped = Math.max(-1, Math.min(1, sampleVal));
                        view.setInt16(44 + s * 2, Math.floor(clamped * 32767), true);
                    }

                    const blob = new Blob([buffer], { type: "audio/wav" });
                    return URL.createObjectURL(blob);
                }

                function announceEvent(freqs, spokenText, dur = 0.25) {
                    const shell = document.getElementById("clock-shell");
                    shell.classList.add("flash-active");
                    setTimeout(() => shell.classList.remove("flash-active"), 3500);

                    if (isMuted) return;

                    try {
                        if (currentBlobUrl) {
                            URL.revokeObjectURL(currentBlobUrl);
                        }
                        currentBlobUrl = buildWavBlobUrl(freqs, dur);
                        sharedAudio.src = currentBlobUrl;
                        sharedAudio.volume = 1.0;
                        sharedAudio.play().catch((err) => console.warn("HTML5 audio blocked:", err));
                    } catch (e) {
                        console.warn("Clock audio error:", e);
                    }

                    if (spokenText) {
                        const delayMs = Math.max(350, freqs.length * 160);
                        setTimeout(() => speakText(spokenText), delayMs);
                    }
                }

                function playFx(type) {
                    unlockMediaOnGesture();
                    if (type === "bomb") {
                        announceEvent([440, 660, 880], "Bomb pot! Everyone ante 25 cents.", 0.28);
                    } else if (type === "rebuy") {
                        announceEvent([520, 390], "Attention table: rebuys are closed, and early cash-outs are now open with one full orbit notice.", 0.32);
                    } else if (type === "bounty") {
                        announceEvent([587, 784, 1046], "Seven-two bounty! Everyone owes 25 cents to the winner.", 0.26);
                    } else if (type === "orbit") {
                        announceEvent([880, 880, 660], "Final orbit! Finish this hand, plus one last concluding orbit.", 0.32);
                    }
                }

                function triggerAlert(key, freqs, spokenText) {
                    if (announced[key]) return;
                    announced[key] = true;
                    announceEvent(freqs, spokenText, 0.34);
                }

                function getElapsed() {
                    const running = localStorage.getItem("poker_clock_running") === "true";
                    const pausedElapsed = parseFloat(localStorage.getItem("poker_clock_paused_elapsed") || "0");
                    const startTs = parseFloat(localStorage.getItem("poker_clock_start_ts") || "0");
                    if (running && startTs > 0) {
                        return pausedElapsed + (Date.now() - startTs) / 1000.0;
                    }
                    return pausedElapsed;
                }

                function render() {
                    const elapsed = getElapsed();
                    const rem = Math.max(0, TOTAL_SEC - Math.floor(elapsed));
                    const hrs = String(Math.floor(rem / 3600)).padStart(2, "0");
                    const mins = String(Math.floor((rem % 3600) / 60)).padStart(2, "0");
                    const secs = String(rem % 60).padStart(2, "0");
                    document.getElementById("clock-display").innerText = `${hrs}:${mins}:${secs}`;

                    const elapsedMins = elapsed / 60.0;
                    const banner = document.getElementById("lvl-banner");
                    const blinds = document.getElementById("blinds-txt");
                    const rebuy = document.getElementById("rebuy-txt");

                    if (rem === 0) {
                        banner.innerText = "🚨 HARD STOP — FINISH HAND + 1 FULL ORBIT";
                        banner.style.color = "#F472B6";
                        blinds.innerText = "Blinds: $0.25 / $0.50 (Final Orbit)";
                        rebuy.innerText = "🔒 Rebuys Closed • Final Orbit";
                        triggerAlert(
                            "end",
                            [880, 880, 660],
                            "Three hours complete! Finish the current hand, plus one final concluding orbit."
                        );
                    } else if (elapsedMins < 60) {
                        banner.innerText = "LEVEL 1 • HOUR 1 (100 BB DEEP)";
                        banner.style.color = "#38BDF8";
                        blinds.innerText = "Blinds: $0.05 / $0.10 (1 Red / 2 Red)";
                        rebuy.innerText = `🟢 Rebuy Window Open • Cash-Outs Locked (${Math.ceil(90 - elapsedMins)}m left)`;
                    } else if (elapsedMins < 120) {
                        banner.innerText = "LEVEL 2 • HOUR 2 (💣 $0.25 BOMB POT AT START)";
                        banner.style.color = "#00F5D4";
                        blinds.innerText = "Blinds: $0.10 / $0.20 (2 Red / 4 Red)";
                        triggerAlert(
                            "h2",
                            [440, 660, 880],
                            "Level 2! Blinds are now 10 cents and 20 cents. Time for a 25 cent bomb pot."
                        );
                        if (elapsedMins < 90) {
                            rebuy.innerText = `🟢 Rebuy Window Open • Cash-Outs Locked (${Math.ceil(90 - elapsedMins)}m left)`;
                        } else {
                            rebuy.innerText = "🔒 Rebuys Closed • 🚪 Early Cash-Outs Open (1-Orbit Notice)";
                            triggerAlert(
                                "rebuy",
                                [520, 390],
                                "90 minutes elapsed. The rebuy window is now closed, and early cash-outs are open with one full orbit notice."
                            );
                        }
                    } else {
                        banner.innerText = "LEVEL 3 • HOUR 3 (💣 $0.25 BOMB POT + COLOR UP REDS)";
                        banner.style.color = "#C084FC";
                        blinds.innerText = "Blinds: $0.25 / $0.50 (1 Blue / 2 Blue)";
                        rebuy.innerText = "🔒 Rebuys Closed • 🚪 Early Cash-Outs Open (1-Orbit Notice)";
                        triggerAlert(
                            "h3",
                            [440, 660, 880],
                            "Level 3! Blinds are now 25 cents and 50 cents. Color up the red chips, and deal a 25 cent bomb pot."
                        );
                    }
                }

                function startClock() {
                    unlockMediaOnGesture();
                    const prevElapsed = getElapsed();
                    if (localStorage.getItem("poker_clock_running") !== "true") {
                        localStorage.setItem("poker_clock_running", "true");
                        localStorage.setItem("poker_clock_start_ts", String(Date.now()));
                        if (prevElapsed < 1.0 && !announced["start"]) {
                            announced["start"] = true;
                            announceEvent(
                                [523, 659, 784],
                                "Clock started. Level 1, blinds are 5 cents and 10 cents. Rebuy window is open for 90 minutes, and cash-outs are locked until minute 90.",
                                0.22
                            );
                        }
                    }
                    if (!timerId) timerId = setInterval(render, 250);
                    render();
                }

                function pauseClock() {
                    if (localStorage.getItem("poker_clock_running") === "true") {
                        localStorage.setItem("poker_clock_paused_elapsed", String(getElapsed()));
                        localStorage.setItem("poker_clock_running", "false");
                        localStorage.removeItem("poker_clock_start_ts");
                    }
                    render();
                }

                function resetClock() {
                    localStorage.setItem("poker_clock_running", "false");
                    localStorage.setItem("poker_clock_paused_elapsed", "0");
                    localStorage.removeItem("poker_clock_start_ts");
                    announced = {};
                    if ("speechSynthesis" in window) {
                        window.speechSynthesis.cancel();
                    }
                    document.getElementById("voice-status").innerText = "Auto-announces at 60m, 90m, 120m & 180m (keep tab open)";
                    render();
                }

                updateToggleBtns();
                if (localStorage.getItem("poker_clock_running") === "true") {
                    timerId = setInterval(render, 250);
                }
                render();
            </script>
            """,
            height=325,
        )

        st.markdown("---")
        st.markdown("#### 🏧 Live In-Game Rebuy & Table Bank Monitor")
        st.caption("Log a $10.00 rebuy during the first 90 minutes (issue 1 Black + 5 Green or 2 Black from case). Auto-syncs to end-of-night audit.")
        early_map = st.session_state.hud_early_cashouts
        active_rsvps = sum(1 for p in ROSTER if rsvp_map.get(p) != "🔴 Out")
        live_reb_total = sum(live_rebuys_map.values())
        early_paid_out = round(sum(v["cashout"] for v in early_map.values()), 2)
        total_table_bank = round((active_rsvps + live_reb_total) * BUYIN_AMOUNT, 2)
        remaining_active_bank = round(total_table_bank - early_paid_out, 2)

        b_m1, b_m2, b_m3 = st.columns(3)
        b_m1.metric("Total Buy-Ins + Rebuys", f"${total_table_bank:.2f}")
        b_m2.metric("Early Cash-Outs Paid", f"${early_paid_out:.2f}", delta=f"{len(early_map)} early exit(s)")
        b_m3.metric("Chips Remaining on Felt", f"${remaining_active_bank:.2f}")

        rb_cols = st.columns(3)
        for idx, p in enumerate(ROSTER):
            with rb_cols[idx % 3]:
                has_reb = live_rebuys_map.get(p, 0) >= 1
                is_early_out = p in early_map
                lbl = f"🚪 {p} (Left Early)" if is_early_out else (f"✅ {p} (1/1 Used)" if has_reb else f"+1 Rebuy: {p}")
                if st.button(lbl, key=f"live_rb_{p}", disabled=(has_reb or is_early_out), use_container_width=True):
                    existing_chat = load_chat(conn)
                    append_chat_row(
                        conn,
                        existing_chat,
                        user,
                        f"[REBUY_LIVE] Player={p} took $10.00 rebuy (Issue 1 Black + 5 Green)",
                    )
                    st.rerun()

        st.markdown("---")
        st.markdown("#### 🚪 Mid-Session Early Cash-Out (Opens at Minute 90 + 1-Orbit Notice)")
        st.caption("Cash-outs are locked for the first 90 minutes while rebuys are open. After Minute 90, departing players must give 1 full orbit (6 hands) of notice and physically leave the game.")
        eligible_to_leave = [p for p in ROSTER if p not in early_map]
        if eligible_to_leave:
            ec_c1, ec_c2, ec_c3, ec_c4 = st.columns([1.2, 1.0, 0.9, 1.0])
            ec_player = ec_c1.selectbox("Departing Player", eligible_to_leave, key="ec_player_pick")
            ec_chips = ec_c2.number_input("Counted Chips ($)", min_value=0.0, max_value=200.0, value=10.00, step=0.05, format="%.2f", key="ec_chips_val")
            ec_min = ec_c3.number_input("Clock Min (90+)", min_value=90, max_value=180, value=105, step=5, key="ec_min_val")
            ec_reb = int(live_rebuys_map.get(ec_player, 0))
            orbit_ok = st.checkbox(
                "Confirmed departing player gave 1 full orbit (6 hands) notice and is leaving the game",
                key="ec_orbit_ok",
            )
            if ec_c4.button("Lock Early Exit", use_container_width=True, type="primary", disabled=not orbit_ok):
                st.session_state.hud_early_cashouts[ec_player] = {
                    "cashout": round(float(ec_chips), 2),
                    "minute": int(ec_min),
                    "rebuys": ec_reb,
                }
                existing_chat = load_chat(conn)
                append_chat_row(
                    conn,
                    existing_chat,
                    user,
                    f"[EARLY_CASHOUT] Player={ec_player} | CashOut={ec_chips:.2f} | Minute={ec_min} | Rebuys={ec_reb}",
                )
                st.success(f"Locked early cash-out for {ec_player}: ${ec_chips:.2f} at minute {ec_min} (1-orbit notice verified).")
                st.rerun()

        if early_map:
            for ep, info in list(early_map.items()):
                ep_c1, ep_c2 = st.columns([3.5, 1])
                ep_net = round(info["cashout"] - BUYIN_AMOUNT * (1 + info["rebuys"]), 2)
                ep_c1.info(f"**{ep}** cashed out early at minute `{info['minute']}` with **${info['cashout']:.2f}** (Net: `{fmt_signed_usd(ep_net)}`, Rebuys: `{info['rebuys']}/1`)")
                if ep_c2.button("Undo Exit", key=f"undo_ec_{ep}", use_container_width=True):
                    del st.session_state.hud_early_cashouts[ep]
                    st.rerun()

        st.markdown("---")
        st.markdown("#### ⚖️ Multi-Way All-In Side-Pot Calculator")
        sp_cols = st.columns(3)
        wagers = {}
        for idx, p in enumerate(ROSTER):
            with sp_cols[idx % 3]:
                wagers[p] = st.number_input(f"{p} ($)", min_value=0.0, max_value=100.0, value=0.0, step=0.25, format="%.2f", key=f"sp_{p}")
        pots_result = calculate_side_pots(wagers)
        if pots_result:
            st.dataframe(pd.DataFrame(pots_result), use_container_width=True, hide_index=True)

        st.markdown("---")
        st.markdown("#### 🎯 Live 7-2 Bounty & Record Hand Logger")
        hl_type = st.selectbox("Event Type", [
            "7-2 Offsuit Bounty Win ($0.25/player)",
            "Hall of Fame Pot / Bad Beat Record",
            "General Table Highlight",
        ])
        hl_note = st.text_input("Quick Details", placeholder="e.g., Shoved 7♠2♦ on the river and got folds!")
        if st.button("Post Highlight to League Feed", use_container_width=True):
            if hl_type.startswith("7-2"):
                prefix = "[7-2 BOUNTY] 🎯"
            elif hl_type.startswith("Hall"):
                prefix = "[HALL_OF_FAME] 🏆"
            else:
                prefix = "[HIGHLIGHT] 🔥"
            detail = hl_note.strip() if hl_note.strip() else "Took down a big pot!"
            existing_chat = load_chat(conn)
            append_chat_row(conn, existing_chat, user, f"{prefix} {detail}")
            st.success("Logged to Leaderboard, Hall of Fame & League Chat!")
            st.rerun()

    with t_col2:
        st.markdown("#### 🎲 Table Seat & Host Draw")
        if st.button("Shuffle Starting Table Seats (1–6)", use_container_width=True):
            shuffled = ROSTER.copy()
            random.shuffle(shuffled)
            st.session_state.seat_order = shuffled

        s_cols = st.columns(2)
        for idx, player_name in enumerate(st.session_state.seat_order):
            btn_tag = " (DEALER)" if idx == 0 else (" (SB)" if idx == 1 else (" (BB)" if idx == 2 else ""))
            with s_cols[idx % 2]:
                st.markdown(f"""
                <div class="seat-card">
                    <div style="font-size:0.72rem;color:#38BDF8;font-weight:700;">SEAT {idx + 1}{btn_tag}</div>
                    <div style="font-size:1.05rem;font-weight:800;color:#F8FAFC;">{player_name}</div>
                </div>
                """, unsafe_allow_html=True)

        st.markdown("---")
        if st.button("Draw Season 1 Hosting Order (Games 1–6)", use_container_width=True):
            h_shuffled = ROSTER.copy()
            random.shuffle(h_shuffled)
            st.session_state.host_order = h_shuffled

        host_df = pd.DataFrame([
            {"Session": f"Game {i+1}", "Designated Host": h_name}
            for i, h_name in enumerate(st.session_state.host_order)
        ])
        st.dataframe(host_df, use_container_width=True, hide_index=True)

    # ==========================================
    # COMMISSIONER END-OF-NIGHT CHIP AUDIT & RECAP
    # ==========================================
    st.markdown("---")
    if not is_admin:
        st.info("🛡️ End-of-Night Chip Audit, Session Commit & Rollback controls are restricted to Commissioner accounts.")
        return

    st.subheader("🛡️ End-of-Night Chip Audit, Sanity Check & Session Logger")
    st.caption("Live rebuys and mid-session early cash-outs auto-sync below. Enter remaining physical chip counts at cash-out.")

    m1, m2, m3, m4 = st.columns(4)
    next_sess_num = 1 if ledger_df.empty else int(ledger_df["Session"].nunique()) + 1
    with m1:
        sess_num = st.number_input("Session #", min_value=1, max_value=20, value=next_sess_num)
    with m2:
        sess_date = st.date_input("Session Date", value=datetime.now())
    with m3:
        sess_host = st.selectbox("Host", ROSTER)
    with m4:
        sess_deck = st.selectbox("Primary Deck Used", DECK_OPTIONS)

    st.markdown("#### Per-Player Physical Chip Count Matrix")
    audit_rows = []
    total_buyins = 0.0
    total_cashouts = 0.0
    tot_red, tot_blue, tot_green, tot_black = 0, 0, 0, 0
    active_count = 0

    h_cols = st.columns([1.45, 0.8, 0.85, 0.85, 0.85, 0.85, 0.85, 1.25])
    for col, text in zip(h_cols, ["Player", "Played?", "Rebuys", "Red ($0.05)", "Blue ($0.25)", "Green ($1)", "Black ($5)", "Cash-Out"]):
        col.markdown(f"**{text}**")

    for p in ROSTER:
        is_early = p in early_map
        default_in = True if is_early else (False if rsvp_map.get(p) == "🔴 Out" else True)
        default_reb = int(early_map[p]["rebuys"]) if is_early else (int(live_rebuys_map.get(p, 0)) if default_in else 0)

        cols = st.columns([1.45, 0.8, 0.85, 0.85, 0.85, 0.85, 0.85, 1.25])
        lbl_p = f"**{p}** 🚪" if is_early else f"**{p}**"
        cols[0].markdown(lbl_p)
        played = cols[1].checkbox("In", value=default_in, key=f"played_{p}", label_visibility="collapsed", disabled=is_early)
        rebuys = cols[2].number_input("Reb", min_value=0, max_value=1, value=default_reb, key=f"reb_{p}", label_visibility="collapsed", disabled=(not played or is_early))

        if is_early:
            cols[3].markdown("—")
            cols[4].markdown("—")
            cols[5].markdown("—")
            cols[6].markdown("—")
            p_buyin = BUYIN_AMOUNT * (1 + rebuys)
            p_cashout = round(float(early_map[p]["cashout"]), 2)
            p_net = round(p_cashout - p_buyin, 2)
            active_count += 1
            total_buyins += p_buyin
            total_cashouts += p_cashout
            cols[7].markdown(f"**${p_cashout:.2f}** ({fmt_signed_usd(p_net)}) `Min {early_map[p]['minute']}`")
            audit_rows.append({
                "Session": f"Session {sess_num} • {sess_deck}",
                "Date": sess_date.strftime("%Y-%m-%d"),
                "Host": sess_host,
                "Player": p,
                "BuyIn_Total": round(p_buyin, 2),
                "Rebuys": int(rebuys),
                "CashOut": p_cashout,
                "Net": p_net,
            })
            continue

        c_red = cols[3].number_input("R", min_value=0, max_value=200, value=30 if played else 0, key=f"r_{p}", label_visibility="collapsed", disabled=not played)
        c_blue = cols[4].number_input("B", min_value=0, max_value=150, value=22 if played else 0, key=f"b_{p}", label_visibility="collapsed", disabled=not played)
        c_green = cols[5].number_input("G", min_value=0, max_value=100, value=3 if played else 0, key=f"g_{p}", label_visibility="collapsed", disabled=not played)
        c_black = cols[6].number_input("K", min_value=0, max_value=50, value=0, key=f"k_{p}", label_visibility="collapsed", disabled=not played)

        if played:
            active_count += 1
            p_buyin = BUYIN_AMOUNT * (1 + rebuys)
            p_cashout = round(c_red * 0.05 + c_blue * 0.25 + c_green * 1.00 + c_black * 5.00, 2)
            p_net = round(p_cashout - p_buyin, 2)

            total_buyins += p_buyin
            total_cashouts += p_cashout
            tot_red += c_red
            tot_blue += c_blue
            tot_green += c_green
            tot_black += c_black

            cols[7].markdown(f"**${p_cashout:.2f}** ({fmt_signed_usd(p_net)})")
            audit_rows.append({
                "Session": f"Session {sess_num} • {sess_deck}",
                "Date": sess_date.strftime("%Y-%m-%d"),
                "Host": sess_host,
                "Player": p,
                "BuyIn_Total": round(p_buyin, 2),
                "Rebuys": int(rebuys),
                "CashOut": p_cashout,
                "Net": p_net,
            })
        else:
            cols[7].markdown("*Absent*")

    st.markdown("---")
    variance = round(total_cashouts - total_buyins, 2)
    white_ok = st.checkbox("Confirmed all 6 White All-In marker chips returned to case", value=True)

    a1, a2, a3 = st.columns(3)
    a1.metric("Total Table Buy-Ins", f"${total_buyins:.2f}")
    a2.metric("Total Cash-Outs (Active + Early)", f"${total_cashouts:.2f}", delta=f"{fmt_signed_usd(variance)} variance")
    a3.metric("End-of-Night Chips Counted", f"{tot_red + tot_blue + tot_green + tot_black} chips", help=f"R:{tot_red} | B:{tot_blue} | G:{tot_green} | K:{tot_black}")

    if abs(variance) < 0.001 and active_count > 0 and white_ok:
        st.success(f"Zero-Sum Sanity Check Passed (${total_buyins:.2f} == ${total_cashouts:.2f}). Ready to commit to Google Sheets.")
        if st.button("Commit Session to Google Sheets", type="primary", use_container_width=True):
            new_entries_df = pd.DataFrame(audit_rows)
            combined_df = pd.concat([ledger_df, new_entries_df], ignore_index=True)
            conn.update(worksheet="Ledger", data=combined_df)
            if sum(live_rebuys_map.values()) > 0:
                existing_chat = load_chat(conn)
                append_chat_row(conn, existing_chat, user, "[REBUY_RESET] Live rebuy counters cleared after session commit")
            reset_live_night_state()
            st.success(f"Session {sess_num} saved! Refreshing standings...")
            st.rerun()
    else:
        st.warning("Zero-sum sanity check requires $0.00 variance (Total Buy-Ins == Total Cash-Outs) and all 6 White chips verified before committing.")

    st.markdown("---")
    st.subheader("⏪ Session Rollback & Delete Controls")
    if ledger_df.empty:
        st.caption("No recorded sessions in the ledger yet.")
    else:
        rb_c1, rb_c2 = st.columns(2)
        with rb_c1:
            last_sess_label = str(ledger_df["Session"].iloc[-1])
            st.markdown(f"**Last Committed Session:** `{last_sess_label}`")
            confirm_undo = st.checkbox(f"Confirm undo of '{last_sess_label}'", key="confirm_undo_last")
            if st.button("Undo Last Committed Session", use_container_width=True, disabled=not confirm_undo):
                trimmed_df = ledger_df[ledger_df["Session"] != last_sess_label].reset_index(drop=True)
                conn.update(worksheet="Ledger", data=trimmed_df)
                st.success(f"Rolled back '{last_sess_label}'.")
                st.rerun()

        with rb_c2:
            unique_sessions = list(dict.fromkeys(ledger_df["Session"].astype(str).tolist()))
            del_target = st.selectbox("Select Any Recorded Session to Delete", unique_sessions, key="del_sess_pick")
            confirm_del = st.checkbox(f"Confirm permanent deletion of '{del_target}'", key="confirm_del_any")
            if st.button("Delete Selected Session", use_container_width=True, disabled=not confirm_del):
                cleaned_df = ledger_df[ledger_df["Session"].astype(str) != del_target].reset_index(drop=True)
                conn.update(worksheet="Ledger", data=cleaned_df)
                st.success(f"Deleted '{del_target}' from Ledger.")
                st.rerun()

    st.markdown("---")
    ad_left, ad_right = st.columns(2)
    with ad_left:
        st.subheader("🏦 Bailout & Loan Manager ($50 Loan)")
        b_player = st.selectbox("Select Player", ROSTER, key="bailout_p")
        b_act = st.radio("Action", ["Grant $50 Virtual Bailout (-25% Season Penalty)", "Clear Penalty ($5 Cash Buyout Paid)"], horizontal=True)
        if st.button("Update Bailout Status", use_container_width=True):
            tag = "[BAILOUT_GRANTED]" if b_act.startswith("Grant") else "[BAILOUT_CLEARED]"
            existing_chat = load_chat(conn)
            append_chat_row(conn, existing_chat, user, f"{tag} Player: {b_player} — {b_act}")
            st.success(f"Updated bailout status for {b_player}.")
            st.rerun()

    with ad_right:
        st.subheader("💾 Ledger Backup & Export")
        st.caption("Download a local CSV snapshot of the full Google Sheets Ledger at any point in the season.")
        csv_bytes = ledger_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Download Full Ledger Backup (.csv)",
            data=csv_bytes,
            file_name=f"poker_league_ledger_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True,
        )

    st.markdown("---")
    st.subheader("📲 Instant Group Text / iMessage Recap Generator")
    if ledger_df.empty:
        st.caption("Once Session 1 is committed above, a ready-to-copy recap with standings, host venue title, and Hot/Cursed Seat will appear here.")
    else:
        venue_df, _ = compute_host_venue_stats(ledger_df)
        seat_info = compute_seat_telemetry(ledger_df, st.session_state.seat_order)
        recap_text = build_imessage_recap(ledger_df, stats_df, venue_df, seat_info)
        st.code(recap_text, language="text")
