import pandas as pd
import streamlit as st

try:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

from league_data import ROSTER, STARTING_BANKROLL

CARD_THEMES = {
    "Neon Royale": {
        "back": "#10152B",
        "back_primary": "#00F5D4",
        "back_secondary": "#F472B6",
        "pattern": '<path d="M0 10L10 0L20 10L10 20Z" fill="none" stroke="{primary}" stroke-width="1.2"/><circle cx="10" cy="10" r="2" fill="{secondary}"/>',
        "face": "#F8FAFC",
        "panel": "#E0F2FE",
        "border": "#00F5D4",
        "accent": "#7C3AED",
        "suits": {"s": "#0F172A", "h": "#DC2626", "d": "#2563EB", "c": "#059669"},
    },
    "Classic Casino": {
        "back": "#163B2D",
        "back_primary": "#F5E6C8",
        "back_secondary": "#C2413B",
        "pattern": '<path d="M0 0L20 20M20 0L0 20" fill="none" stroke="{primary}" stroke-width="1"/><circle cx="10" cy="10" r="3" fill="none" stroke="{secondary}" stroke-width="1"/>',
        "face": "#FFF8E7",
        "panel": "#F3E9D3",
        "border": "#C9B994",
        "accent": "#A83232",
        "suits": {"s": "#1F2937", "h": "#B42332", "d": "#B42332", "c": "#1F2937"},
    },
    "Royal Gold": {
        "back": "#111827",
        "back_primary": "#D4AF37",
        "back_secondary": "#F5E6A6",
        "pattern": '<path d="M3 15L5 6L10 11L15 6L17 15Z" fill="none" stroke="{primary}" stroke-width="1.2"/><circle cx="10" cy="17" r="1.5" fill="{secondary}"/>',
        "face": "#FFF8E8",
        "panel": "#F2E6C8",
        "border": "#D4AF37",
        "accent": "#8B1E3F",
        "suits": {"s": "#172033", "h": "#9F263A", "d": "#9F263A", "c": "#176B58"},
    },
    "Midnight Galaxy": {
        "back": "#1A1033",
        "back_primary": "#A78BFA",
        "back_secondary": "#22D3EE",
        "pattern": '<circle cx="5" cy="5" r="1.5" fill="{primary}"/><circle cx="15" cy="15" r="2" fill="none" stroke="{secondary}" stroke-width="1"/><path d="M15 2V8M12 5H18" stroke="{primary}" stroke-width="1"/>',
        "face": "#F1F5F9",
        "panel": "#EDE9FE",
        "border": "#A78BFA",
        "accent": "#6D28D9",
        "suits": {"s": "#172033", "h": "#DB2777", "d": "#7C3AED", "c": "#0891B2"},
    },
    "Obsidian Shadow": {
        "back": "#090B10",
        "back_primary": "#334155",
        "back_secondary": "#94A3B8",
        "pattern": '<path d="M0 20L20 0M-5 5L5 -5M15 25L25 15" stroke="{primary}" stroke-width="1.1"/><circle cx="10" cy="10" r="2.2" fill="none" stroke="{secondary}" stroke-width="0.9"/>',
        "face": "#F8FAFC",
        "panel": "#E2E8F0",
        "border": "#334155",
        "accent": "#0F172A",
        "suits": {"s": "#090B10", "h": "#B91C1C", "d": "#B91C1C", "c": "#0F172A"},
    },
    "Mystery Noir": {
        "back": "#140A24",
        "back_primary": "#C084FC",
        "back_secondary": "#38BDF8",
        "pattern": '<path d="M10 1L19 10L10 19L1 10Z" fill="none" stroke="{primary}" stroke-width="1.1"/><circle cx="10" cy="10" r="4" fill="none" stroke="{secondary}" stroke-width="0.8" stroke-dasharray="2 2"/>',
        "face": "#F5F3FF",
        "panel": "#EDE9FE",
        "border": "#9333EA",
        "accent": "#581C87",
        "suits": {"s": "#1E1B4B", "h": "#BE185D", "d": "#7E22CE", "c": "#0F766E"},
    },
    "Ivory Platinum": {
        "back": "#F1F5F9",
        "back_primary": "#64748B",
        "back_secondary": "#0F172A",
        "pattern": '<rect x="3" y="3" width="14" height="14" fill="none" stroke="{primary}" stroke-width="1"/><path d="M10 2V18M2 10H18" stroke="{secondary}" stroke-width="0.7" opacity="0.55"/>',
        "face": "#FFFFFF",
        "panel": "#F8FAFC",
        "border": "#475569",
        "accent": "#1E293B",
        "suits": {"s": "#0F172A", "h": "#C81E1E", "d": "#C81E1E", "c": "#0F172A"},
    },
    "Crimson Bicycle": {
        "back": "#450A0A",
        "back_primary": "#FCA5A5",
        "back_secondary": "#FEF2F2",
        "pattern": '<path d="M0 10H20M10 0V20" stroke="{primary}" stroke-width="0.8" opacity="0.65"/><circle cx="10" cy="10" r="5" fill="none" stroke="{secondary}" stroke-width="1"/>',
        "face": "#FFFDF9",
        "panel": "#FEE2E2",
        "border": "#991B1B",
        "accent": "#7F1D1D",
        "suits": {"s": "#111827", "h": "#DC2626", "d": "#DC2626", "c": "#111827"},
    },
    "Sapphire Filigree": {
        "back": "#0C192E",
        "back_primary": "#60A5FA",
        "back_secondary": "#FDE68A",
        "pattern": '<circle cx="10" cy="10" r="7" fill="none" stroke="{primary}" stroke-width="1"/><path d="M3 10C7 3 13 17 17 10" fill="none" stroke="{secondary}" stroke-width="1"/>',
        "face": "#F8FAFC",
        "panel": "#DBEAFE",
        "border": "#2563EB",
        "accent": "#1E3A8A",
        "suits": {"s": "#0F172A", "h": "#DC2626", "d": "#1D4ED8", "c": "#0F172A"},
    },
    "Emerald Tartan": {
        "back": "#052E16",
        "back_primary": "#34D399",
        "back_secondary": "#FBBF24",
        "pattern": '<path d="M0 6H20M0 14H20M6 0V20M14 0V20" stroke="{primary}" stroke-width="0.9" opacity="0.7"/><rect x="8" y="8" width="4" height="4" fill="{secondary}"/>',
        "face": "#F7FEE7",
        "panel": "#DCFCE7",
        "border": "#059669",
        "accent": "#065F46",
        "suits": {"s": "#064E3B", "h": "#B91C1C", "d": "#B91C1C", "c": "#064E3B"},
    },
    "Copper Steampunk": {
        "back": "#24130C",
        "back_primary": "#FB923C",
        "back_secondary": "#FDE68A",
        "pattern": '<circle cx="10" cy="10" r="6" fill="none" stroke="{primary}" stroke-width="1.3" stroke-dasharray="3 2"/><circle cx="10" cy="10" r="2" fill="{secondary}"/>',
        "face": "#FFFBEB",
        "panel": "#FFEDD5",
        "border": "#C2410C",
        "accent": "#7C2D12",
        "suits": {"s": "#292524", "h": "#B91C1C", "d": "#9A3412", "c": "#1C1917"},
    },
    "Cyber Grid": {
        "back": "#06111D",
        "back_primary": "#22D3EE",
        "back_secondary": "#E879F9",
        "pattern": '<path d="M0 5H20M0 15H20M5 0V20M15 0V20" stroke="{primary}" stroke-width="0.7" opacity="0.65"/><circle cx="5" cy="5" r="1.4" fill="{secondary}"/>',
        "face": "#F0F9FF",
        "panel": "#CFFAFE",
        "border": "#06B6D4",
        "accent": "#0E7490",
        "suits": {"s": "#0F172A", "h": "#E11D48", "d": "#0284C7", "c": "#0D9488"},
    },
    "Burgundy Reserve": {
        "back": "#2B0D18",
        "back_primary": "#F3C677",
        "back_secondary": "#FDA4AF",
        "pattern": '<path d="M10 0L20 10L10 20L0 10Z" fill="none" stroke="{primary}" stroke-width="1"/><circle cx="10" cy="10" r="2.5" fill="{secondary}" opacity="0.75"/>',
        "face": "#FFFBF5",
        "panel": "#FFE4E6",
        "border": "#881337",
        "accent": "#4C0519",
        "suits": {"s": "#1F161A", "h": "#9F1239", "d": "#9F1239", "c": "#1F161A"},
    },
    "Arctic Mirage": {
        "back": "#0B253A",
        "back_primary": "#7DD3FC",
        "back_secondary": "#E0F2FE",
        "pattern": '<path d="M0 10L10 3L20 10L10 17Z" fill="none" stroke="{primary}" stroke-width="1"/><path d="M5 10H15" stroke="{secondary}" stroke-width="0.9"/>',
        "face": "#FFFFFF",
        "panel": "#E0F2FE",
        "border": "#38BDF8",
        "accent": "#0369A1",
        "suits": {"s": "#0F172A", "h": "#DC2626", "d": "#0284C7", "c": "#0F172A"},
    },
    "Sunburst Tarot": {
        "back": "#1C1407",
        "back_primary": "#FACC15",
        "back_secondary": "#F97316",
        "pattern": '<circle cx="10" cy="10" r="4" fill="none" stroke="{primary}" stroke-width="1"/><path d="M10 0V4M10 16V20M0 10H4M16 10H20M3 3L6 6M14 14L17 17M17 3L14 6M6 14L3 17" stroke="{secondary}" stroke-width="0.8"/>',
        "face": "#FEFCE8",
        "panel": "#FEF08A",
        "border": "#CA8A04",
        "accent": "#713F12",
        "suits": {"s": "#1C1917", "h": "#B91C1C", "d": "#B45309", "c": "#14532D"},
    },
}

FELT_THEMES = {
    "Emerald Room": {
        "center": "#065F46", "mid": "#064E3B", "edge": "#022C22",
        "rim": "#1E293B", "glow": "#00F5D4", "pattern": "none",
    },
    "Blue Lounge": {
        "center": "#1D4ED8", "mid": "#1E3A8A", "edge": "#172554",
        "rim": "#172033", "glow": "#60A5FA", "pattern": "none",
    },
    "Crimson Club": {
        "center": "#991B1B", "mid": "#7F1D1D", "edge": "#450A0A",
        "rim": "#29202A", "glow": "#FB7185", "pattern": "none",
    },
    "Violet Night": {
        "center": "#6D28D9", "mid": "#4C1D95", "edge": "#2E1065",
        "rim": "#241B37", "glow": "#C084FC", "pattern": "none",
    },
    "Obsidian Shadow": {
        "center": "#1E2430", "mid": "#11151E", "edge": "#06080D",
        "rim": "#0F172A", "glow": "#94A3B8", "pattern": "none",
    },
    "Shadow Carbon": {
        "center": "#262B36", "mid": "#141820", "edge": "#07090D",
        "rim": "#334155", "glow": "#E2E8F0",
        "pattern": "repeating-linear-gradient(45deg, rgba(255,255,255,0.03) 0px, rgba(255,255,255,0.03) 2px, transparent 2px, transparent 8px), ",
    },
    "Mystery Veil": {
        "center": "#3B0764", "mid": "#1E1038", "edge": "#090414",
        "rim": "#2E1065", "glow": "#C084FC",
        "pattern": "radial-gradient(circle at 75% 25%, rgba(56,189,248,0.16), transparent 45%), ",
    },
    "Phantom Smoke": {
        "center": "#2D2340", "mid": "#171324", "edge": "#090710",
        "rim": "#3F3A52", "glow": "#A78BFA", "pattern": "none",
    },
    "Ivory Pure": {
        "center": "#FFFFFF", "mid": "#F1F5F9", "edge": "#CBD5E1",
        "rim": "#475569", "glow": "#0F172A", "pattern": "none",
    },
    "Alabaster Felt": {
        "center": "#FFFDF7", "mid": "#F5EFE2", "edge": "#DFD5C0",
        "rim": "#78716C", "glow": "#D4AF37", "pattern": "none",
    },
    "Teal Lagoon": {
        "center": "#0F766E", "mid": "#115E59", "edge": "#042F2E",
        "rim": "#134E4A", "glow": "#2DD4BF", "pattern": "none",
    },
    "Burgundy Lounge": {
        "center": "#7F1D36", "mid": "#500724", "edge": "#260311",
        "rim": "#3B0A1E", "glow": "#FDA4AF", "pattern": "none",
    },
    "Forest Baize": {
        "center": "#2D5A43", "mid": "#1B3B2B", "edge": "#0B1D14",
        "rim": "#292524", "glow": "#86EFAC", "pattern": "none",
    },
    "Royal Gold Felt": {
        "center": "#855E14", "mid": "#573C0A", "edge": "#261803",
        "rim": "#292524", "glow": "#FDE047", "pattern": "none",
    },
    "Midnight Check": {
        "center": "#172554", "mid": "#0F172A", "edge": "#050811",
        "rim": "#1E3A8A", "glow": "#38BDF8",
        "pattern": "repeating-linear-gradient(90deg, rgba(148,163,184,0.05) 0px, rgba(148,163,184,0.05) 1px, transparent 1px, transparent 22px), ",
    },
}

PWA_AND_NEON_CSS = """
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Poker HUD">
<meta name="theme-color" content="#070B14">
<style>
    .stApp {
        background: radial-gradient(circle at top right, #0F172A 0%, #070B14 55%, #05080F 100%);
        color: #E2E8F0;
    }
    h1, h2, h3 {
        letter-spacing: 0.03em;
    }
    .neon-title {
        font-size: 1.85rem;
        font-weight: 800;
        background: linear-gradient(90deg, #00F5D4 0%, #38BDF8 50%, #F472B6 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.15rem;
    }
    .neon-sub {
        color: #94A3B8;
        font-size: 0.88rem;
        margin-bottom: 0.9rem;
    }
    .hud-card {
        position: relative;
        overflow: hidden;
        background: rgba(17, 24, 39, 0.88);
        border: 1px solid rgba(0, 245, 212, 0.30);
        border-radius: 12px;
        padding: 13px 15px;
        box-shadow: 0 0 18px rgba(0, 245, 212, 0.08);
        margin-bottom: 10px;
    }
    .hud-card::after {
        content: "♠";
        position: absolute;
        right: 12px;
        bottom: -8px;
        font-size: 2.6rem;
        color: rgba(0, 245, 212, 0.07);
        pointer-events: none;
    }
    .hud-card-pink {
        position: relative;
        overflow: hidden;
        background: rgba(17, 24, 39, 0.88);
        border: 1px solid rgba(244, 114, 182, 0.36);
        border-radius: 12px;
        padding: 13px 15px;
        box-shadow: 0 0 18px rgba(244, 114, 182, 0.08);
        margin-bottom: 10px;
    }
    .hud-card-pink::after {
        content: "♥";
        position: absolute;
        right: 12px;
        bottom: -8px;
        font-size: 2.6rem;
        color: rgba(244, 114, 182, 0.08);
        pointer-events: none;
    }
    .hud-card-purple {
        position: relative;
        overflow: hidden;
        background: rgba(24, 20, 48, 0.90);
        border: 1px solid rgba(192, 132, 252, 0.38);
        border-radius: 12px;
        padding: 13px 15px;
        box-shadow: 0 0 18px rgba(192, 132, 252, 0.10);
        margin-bottom: 10px;
    }
    .hud-card-purple::after {
        content: "♦";
        position: absolute;
        right: 12px;
        bottom: -8px;
        font-size: 2.6rem;
        color: rgba(192, 132, 252, 0.08);
        pointer-events: none;
    }
    .hud-label {
        font-size: 0.71rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #94A3B8;
        margin-bottom: 4px;
    }
    .hud-val {
        font-size: 1.38rem;
        font-weight: 700;
        color: #00F5D4;
    }
    .hud-val-pink {
        font-size: 1.38rem;
        font-weight: 700;
        color: #F472B6;
    }
    .hud-val-white {
        font-size: 1.38rem;
        font-weight: 700;
        color: #F8FAFC;
    }
    .chip-box {
        background: rgba(15, 23, 42, 0.92);
        border: 1px solid rgba(56, 189, 248, 0.28);
        border-radius: 12px;
        padding: 12px;
        text-align: center;
    }
    .seat-card {
        background: rgba(15, 23, 42, 0.92);
        border: 1px solid rgba(0, 245, 212, 0.35);
        border-radius: 10px;
        padding: 10px 12px;
        text-align: center;
        margin-bottom: 8px;
    }
    /* Neon Poker Felt Table & Directional Chip Animations */
    @keyframes potPulse {
        0% { box-shadow: 0 0 12px rgba(0, 245, 212, 0.35); transform: scale(1); }
        50% { box-shadow: 0 0 26px rgba(244, 114, 182, 0.65); transform: scale(1.03); }
        100% { box-shadow: 0 0 12px rgba(0, 245, 212, 0.35); transform: scale(1); }
    }
    @keyframes chipSlideToPot {
        0% { opacity: 0; transform: translateY(-10px) scale(0.85); }
        60% { opacity: 1; transform: translateY(4px) scale(1.06); }
        100% { opacity: 1; transform: translateY(0px) scale(1); }
    }
    @keyframes winnerScoop {
        0% { box-shadow: 0 0 8px rgba(251, 191, 36, 0.4); transform: translateY(6px); }
        50% { box-shadow: 0 0 28px rgba(251, 191, 36, 0.95); transform: translateY(-3px); }
        100% { box-shadow: 0 0 16px rgba(251, 191, 36, 0.7); transform: translateY(0px); }
    }
    .poker-room-wrap {
        background: linear-gradient(180deg, rgba(11, 17, 32, 0.96) 0%, rgba(7, 11, 20, 0.98) 100%);
        border: 1px solid rgba(56, 189, 248, 0.28);
        border-radius: 20px;
        padding: 16px;
        margin-bottom: 14px;
    }
    .felt-oval {
        background: radial-gradient(ellipse at center, #065F46 0%, #064E3B 52%, #022C22 100%);
        border: 5px solid #1E293B;
        outline: 2px solid #00F5D4;
        border-radius: 42px;
        padding: 18px 14px;
        box-shadow: inset 0 0 40px rgba(0, 0, 0, 0.65), 0 0 28px rgba(0, 245, 212, 0.18);
        text-align: center;
        margin: 10px 0;
    }
    .pot-pill {
        display: inline-flex;
        align-items: center;
        gap: 10px;
        background: rgba(5, 8, 15, 0.86);
        border: 1.5px solid #00F5D4;
        border-radius: 999px;
        padding: 7px 18px;
        margin: 6px 0 12px 0;
        animation: potPulse 2.4s infinite ease-in-out;
    }
    .seat-pod {
        background: rgba(15, 23, 42, 0.94);
        border: 1.5px solid rgba(56, 189, 248, 0.35);
        border-radius: 12px;
        padding: 9px 10px;
        text-align: center;
    }
    .seat-pod-active {
        background: rgba(15, 23, 42, 0.98);
        border: 2px solid #00F5D4;
        box-shadow: 0 0 18px rgba(0, 245, 212, 0.45);
        border-radius: 12px;
        padding: 9px 10px;
        text-align: center;
    }
    .seat-pod-winner {
        background: linear-gradient(180deg, rgba(30, 27, 75, 0.96), rgba(15, 23, 42, 0.98));
        border: 2px solid #FBBF24;
        border-radius: 12px;
        padding: 9px 10px;
        text-align: center;
        animation: winnerScoop 1.4s ease-out forwards;
    }
    .seat-pod-folded {
        background: rgba(15, 23, 42, 0.45);
        border: 1px solid rgba(100, 116, 139, 0.22);
        border-radius: 12px;
        padding: 9px 10px;
        text-align: center;
        opacity: 0.55;
    }
    .pos-puck {
        display: inline-block;
        background: #00F5D4;
        color: #05080F;
        font-size: 0.68rem;
        font-weight: 900;
        padding: 1px 6px;
        border-radius: 999px;
        margin-right: 4px;
    }
    .bet-chip-tag {
        display: inline-block;
        background: rgba(244, 114, 182, 0.16);
        border: 1px solid rgba(244, 114, 182, 0.45);
        color: #F472B6;
        font-size: 0.72rem;
        font-weight: 700;
        border-radius: 999px;
        padding: 1px 8px;
        margin-top: 4px;
    }
    .chip-flight-tag {
        display: inline-block;
        background: rgba(0, 245, 212, 0.18);
        border: 1px solid #00F5D4;
        color: #00F5D4;
        font-size: 0.71rem;
        font-weight: 800;
        border-radius: 999px;
        padding: 2px 8px;
        margin-top: 4px;
        animation: chipSlideToPot 0.45s cubic-bezier(0.22, 1, 0.36, 1) forwards;
    }
    .winner-chip-tag {
        display: inline-block;
        background: rgba(251, 191, 36, 0.22);
        border: 1px solid #FBBF24;
        color: #FBBF24;
        font-size: 0.74rem;
        font-weight: 900;
        border-radius: 999px;
        padding: 2px 9px;
        margin-top: 4px;
        animation: winnerScoop 0.8s ease-out forwards;
    }
    .coach-card {
        background: rgba(15, 23, 42, 0.92);
        border-left: 4px solid #C084FC;
        border-radius: 10px;
        padding: 12px 15px;
        margin-bottom: 10px;
        line-height: 1.48;
    }
    .grade-card {
        background: rgba(17, 24, 39, 0.95);
        border: 1px solid rgba(56, 189, 248, 0.42);
        border-radius: 12px;
        padding: 12px 16px;
        margin-bottom: 10px;
    }
    .rsvp-pill {
        background: rgba(15, 23, 42, 0.9);
        border: 1px solid rgba(148, 163, 184, 0.25);
        border-radius: 10px;
        padding: 8px 10px;
        text-align: center;
        font-size: 0.85rem;
    }
    .menu-banner {
        background: rgba(15, 23, 42, 0.92);
        border-left: 4px solid #38BDF8;
        border-radius: 8px;
        padding: 10px 14px;
        margin: 8px 0;
        font-size: 0.9rem;
    }
    .hof-card {
        background: linear-gradient(135deg, rgba(17, 24, 39, 0.94), rgba(30, 27, 75, 0.88));
        border: 1px solid rgba(251, 191, 36, 0.45);
        border-radius: 12px;
        padding: 14px 16px;
        margin-bottom: 10px;
        box-shadow: 0 0 18px rgba(251, 191, 36, 0.10);
    }
    .chat-msg {
        background: rgba(17, 24, 39, 0.9);
        border-left: 3px solid #00F5D4;
        border-radius: 8px;
        padding: 10px 14px;
        margin-bottom: 8px;
    }
    .chat-bounty {
        background: rgba(30, 27, 75, 0.92);
        border-left: 4px solid #F472B6;
        border-radius: 8px;
        padding: 10px 14px;
        margin-bottom: 8px;
    }
    .chat-meta {
        font-size: 0.78rem;
        color: #38BDF8;
        font-weight: 600;
        margin-bottom: 3px;
    }
    .install-tip {
        background: rgba(15, 23, 42, 0.9);
        border: 1px dashed rgba(56, 189, 248, 0.45);
        border-radius: 10px;
        padding: 10px 14px;
        font-size: 0.82rem;
        color: #CBD5E1;
        margin-top: 12px;
        text-align: center;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 6px;
        flex-wrap: wrap;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: #111827;
        border-radius: 8px 8px 0 0;
        border: 1px solid rgba(148, 163, 184, 0.2);
        padding: 8px 12px;
        color: #CBD5E1;
    }
    .stTabs [aria-selected="true"] {
        border-color: #00F5D4 !important;
        color: #00F5D4 !important;
        box-shadow: 0 -2px 12px rgba(0, 245, 212, 0.2);
    }
</style>
"""


def render_chip_svg(fill: str, ring: str, text_color: str, label: str, sublabel: str = "") -> str:
    return (
        f'<div class="chip-box"><svg width="74" height="74" viewBox="0 0 80 80" xmlns="http://www.w3.org/2000/svg">'
        f'<circle cx="40" cy="40" r="36" fill="{fill}" stroke="{ring}" stroke-width="4" stroke-dasharray="10 6"/>'
        f'<circle cx="40" cy="40" r="25" fill="none" stroke="{ring}" stroke-width="1.5" opacity="0.85"/>'
        f'<text x="40" y="44" text-anchor="middle" fill="{text_color}" font-size="13" font-weight="bold" font-family="sans-serif">{label}</text>'
        f'</svg><div style="font-size:0.82rem; font-weight:700; color:#F8FAFC; margin-top:4px;">{sublabel}</div></div>'
    )


def render_pot_chip_stack_svg(pot_amount: float) -> str:
    rem = round(max(0.0, pot_amount), 2)
    chips = []
    for val, fill, ring in [(5.00, "#1E293B", "#00F5D4"), (1.00, "#10B981", "#6EE7B7"), (0.25, "#2563EB", "#93C5FD"), (0.05, "#EF4444", "#FCA5A5")]:
        cnt = int(rem // val)
        rem = round(rem - cnt * val, 2)
        for _ in range(min(cnt, 3)):
            chips.append((fill, ring))
    if not chips:
        chips = [("#EF4444", "#FCA5A5")]
    chips = chips[:8]
    width = 24 + len(chips) * 14
    circles = []
    for i, (fill, ring) in enumerate(chips):
        cx = 16 + i * 14
        circles.append(
            f'<circle cx="{cx}" cy="16" r="13" fill="{fill}" stroke="{ring}" stroke-width="2.2" stroke-dasharray="5 3"/>'
            f'<circle cx="{cx}" cy="16" r="8" fill="none" stroke="{ring}" stroke-width="1"/>'
        )
    return f'<svg width="{width}" height="32" viewBox="0 0 {width} 32" xmlns="http://www.w3.org/2000/svg">{"".join(circles)}</svg>'


def render_playing_cards_html(
    cards: list,
    hidden: bool = False,
    empty_slots: int = 0,
    deck_theme: str = "Neon Royale",
) -> str:
    theme = CARD_THEMES.get(deck_theme, CARD_THEMES["Neon Royale"])
    suit_symbols = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}
    rank_labels = {14: "A", 13: "K", 12: "Q", 11: "J", 10: "10"}
    theme_slug = "".join(ch for ch in deck_theme.lower() if ch.isalnum()) or "deck"

    svgs = []
    for idx, c in enumerate(cards):
        if hidden:
            pat_id = f"backPattern_{theme_slug}_{idx}"
            svgs.append(
                '<svg width="48" height="68" viewBox="0 0 60 84" style="margin:0 2px;">'
                f'<rect x="2" y="2" width="56" height="80" rx="7" fill="{theme["back"]}" stroke="{theme["back_primary"]}" stroke-width="2"/>'
                f'<defs><pattern id="{pat_id}" width="20" height="20" patternUnits="userSpaceOnUse">'
                f'{theme["pattern"].format(primary=theme["back_primary"], secondary=theme["back_secondary"])}'
                '</pattern></defs>'
                f'<rect x="7" y="7" width="46" height="70" rx="4" fill="url(#{pat_id})" '
                f'stroke="{theme["back_secondary"]}" stroke-width="1.2"/>'
                f'<text x="30" y="48" text-anchor="middle" fill="{theme["back_primary"]}" '
                'font-size="16" font-family="sans-serif">♠</text></svg>'
            )
        else:
            r_val, s_char = c
            r_txt = rank_labels.get(r_val, str(r_val))
            s_sym = suit_symbols[s_char]
            s_col = theme["suits"][s_char]
            court_art = ""
            if r_val in (11, 12, 13):
                court_mark = {
                    11: '<path d="M23 39L27 32L30 39L33 32L37 39L35 44H25Z" fill="none" stroke="{accent}" stroke-width="1.6"/><path d="M30 46V54" stroke="{accent}" stroke-width="1.5"/>',
                    12: '<path d="M23 39L25 32L30 37L35 32L37 39Z" fill="none" stroke="{accent}" stroke-width="1.6"/><path d="M30 36L31.5 39L35 39.5L32.5 42L33 45.5L30 44L27 45.5L27.5 42L25 39.5L28.5 39Z" fill="{accent}"/>',
                    13: '<path d="M22 39L24 31L28 37L30 29L32 37L36 31L38 39Z" fill="none" stroke="{accent}" stroke-width="1.6"/><path d="M30 29V25M27 27H33" stroke="{accent}" stroke-width="1.5"/>',
                }[r_val].format(accent=theme["accent"])
                court_art = (
                    f'<path d="M20 25L30 20L40 25V59L30 64L20 59Z" fill="{theme["panel"]}" '
                    f'stroke="{theme["accent"]}" stroke-width="1.2"/>'
                    f'<text x="30" y="31" text-anchor="middle" fill="{theme["accent"]}" '
                    f'font-size="9" font-weight="bold" font-family="serif">{r_txt}</text>'
                    f'{court_mark}'
                    f'<text x="30" y="58" text-anchor="middle" fill="{s_col}" '
                    f'font-size="8" font-family="serif">{s_sym}</text>'
                )
            center_art = court_art or (
                f'<text x="32" y="58" text-anchor="middle" fill="{s_col}" '
                f'font-size="26" font-family="sans-serif">{s_sym}</text>'
            )
            svgs.append(
                f'<svg width="54" height="76" viewBox="0 0 60 84" style="margin:0 3px;">'
                f'<rect x="2" y="2" width="56" height="80" rx="7" fill="{theme["face"]}" stroke="{theme["border"]}" stroke-width="2"/>'
                f'<text x="10" y="21" fill="{s_col}" font-size="14" font-weight="bold" font-family="sans-serif">{r_txt}</text>'
                f'<text x="10" y="35" fill="{s_col}" font-size="13" font-family="sans-serif">{s_sym}</text>'
                f'{center_art}'
                f'<text x="49" y="76" text-anchor="end" fill="{s_col}" font-size="9" font-family="sans-serif">{s_sym}</text></svg>'
            )

    for _ in range(max(0, empty_slots - len(cards))):
        svgs.append(
            '<svg width="54" height="76" viewBox="0 0 60 84" style="margin:0 3px;">'
            f'<rect x="2" y="2" width="56" height="80" rx="7" fill="rgba(2,44,34,0.55)" stroke="{theme["back_primary"]}" stroke-opacity="0.5" stroke-width="1.5" stroke-dasharray="5 4"/>'
            '</svg>'
        )

    if not svgs:
        return '<div style="color:#A7F3D0;font-size:0.85rem;padding:10px;">Preflop — Waiting for Flop</div>'
    return f'<div style="display:flex;justify-content:center;align-items:center;flex-wrap:wrap;">{"".join(svgs)}</div>'


def render_neon_poker_table_html(
    hand: dict,
    seats: list,
    deck_theme: str = "Neon Royale",
    felt_theme: str = "Emerald Room",
) -> str:
    """Renders the 6-max Neon Felt Table with directional chip-flight badges and winner pot scoop highlights."""
    felt_style = FELT_THEMES.get(felt_theme, FELT_THEMES["Emerald Room"])
    is_light_felt = felt_theme in ("Ivory Pure", "Alabaster Felt")
    street_color = "#1E293B" if is_light_felt else "#A7F3D0"
    felt_css = (
        f'background:{felt_style["pattern"]}radial-gradient(ellipse at center, {felt_style["center"]} 0%, '
        f'{felt_style["mid"]} 52%, {felt_style["edge"]} 100%);'
        f'border-color:{felt_style["rim"]};outline-color:{felt_style["glow"]};'
        f'box-shadow:inset 0 0 40px rgba(0,0,0,0.65), 0 0 28px {felt_style["glow"]}33;'
    )
    in_hand_map = {p["seat_idx"]: p for p in hand["players"]}
    turn_seat_idx = -1
    if not hand["finished"] and hand["players"]:
        cur_p = hand["players"][hand["turn_pos"] % len(hand["players"])]
        if not cur_p["folded"] and not cur_p["all_in"]:
            turn_seat_idx = cur_p["seat_idx"]

    mover_totals = {}
    for s_i, amt in hand.get("recent_movers", []):
        mover_totals[s_i] = round(mover_totals.get(s_i, 0.0) + float(amt), 2)

    winner_seats = set(hand.get("winner_seats", []))
    winner_payout = float(hand.get("winner_payout", hand["pot"]))

    bot_pods = []
    for seat_idx in range(1, 6):
        seat_obj = seats[seat_idx]
        bp = in_hand_map.get(seat_idx)
        if not bp and seat_obj["stack"] < 0.05:
            bot_pods.append(
                f'<div class="seat-pod-folded">'
                f'<div style="font-size:0.68rem;color:#F472B6;font-weight:700;">ELIMINATED</div>'
                f'<div style="font-size:0.9rem;font-weight:800;color:#94A3B8;">{seat_obj["name"]}</div>'
                f'<div style="font-size:0.8rem;color:#F472B6;">$0.00</div></div>'
            )
        elif bp:
            is_winner = hand["finished"] and (seat_idx in winner_seats)
            is_turn = (seat_idx == turn_seat_idx)
            if is_winner:
                pod_cls = "seat-pod-winner"
            elif bp["folded"]:
                pod_cls = "seat-pod-folded"
            elif is_turn:
                pod_cls = "seat-pod-active"
            else:
                pod_cls = "seat-pod"

            show_cards = hand["finished"] and not bp["folded"]
            cards_mini = render_playing_cards_html(
                bp["hole"], hidden=not show_cards, deck_theme=deck_theme
            )

            if is_winner:
                motion_tag = f'<div class="winner-chip-tag">🏆 +${winner_payout:.2f} SCOOPED</div>'
            elif not hand["finished"] and mover_totals.get(seat_idx, 0.0) > 0:
                motion_tag = f'<div class="chip-flight-tag">🪙 +${mover_totals[seat_idx]:.2f} ➔ POT</div>'
            elif bp["bet"] > 0:
                motion_tag = f'<div class="bet-chip-tag">In Street: ${bp["bet"]:.2f}</div>'
            else:
                motion_tag = ""

            bot_pods.append(
                f'<div class="{pod_cls}">'
                f'<div style="font-size:0.68rem;color:#38BDF8;font-weight:700;"><span class="pos-puck">{bp["pos"]}</span>{bp["style"]}</div>'
                f'<div style="font-size:0.92rem;font-weight:800;color:#F8FAFC;margin-top:2px;">{bp["name"]}</div>'
                f'<div style="font-size:0.84rem;color:#00F5D4;font-weight:700;margin-bottom:5px;">${seat_obj["stack"]:.2f} ({int(round(seat_obj["stack"]/0.10))} BB)</div>'
                f'{cards_mini}{motion_tag}'
                f'<div style="font-size:0.75rem;color:#FBBF24;margin-top:5px;font-weight:700;">{bp["last_action"]}</div>'
                f'</div>'
            )

    hero_motion_banner = ""
    if hand["finished"] and (0 in winner_seats):
        hero_motion_banner = f'<div class="winner-chip-tag" style="margin-bottom:8px;">🏆 POT SCOOPED TO YOUR STACK: +${winner_payout:.2f}</div><br>'
    elif not hand["finished"] and mover_totals.get(0, 0.0) > 0:
        hero_motion_banner = f'<div class="chip-flight-tag" style="margin-bottom:8px;">🪙 YOUR CHIPS TO POT: +${mover_totals[0]:.2f}</div><br>'

    pot_chips_svg = render_pot_chip_stack_svg(hand["pot"])
    board_slots_html = render_playing_cards_html(
        hand["board"], hidden=False, empty_slots=5, deck_theme=deck_theme
    )
    last_log = hand["log"][-1] if hand["log"] else ""

    return (
        f'<div class="poker-room-wrap">'
        f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:8px;margin-bottom:10px;">'
        f'{"".join(bot_pods)}</div>'
        f'<div class="felt-oval" style="{felt_css}">'
        f'<div style="font-size:0.74rem;color:{street_color};letter-spacing:0.12em;font-weight:800;text-transform:uppercase;">'
        f'{hand["street"]} • CURRENT BET: ${hand["current_bet"]:.2f}</div>'
        f'<div class="pot-pill">{pot_chips_svg}'
        f'<div style="text-align:left;"><div style="font-size:0.66rem;color:#94A3B8;text-transform:uppercase;">CENTER POT</div>'
        f'<div style="font-size:1.35rem;font-weight:900;color:#F8FAFC;">${hand["pot"]:.2f} <span style="font-size:0.85rem;color:#00F5D4;">({hand["pot"]/0.10:.1f} BB)</span></div></div></div><br>'
        f'{hero_motion_banner}'
        f'{board_slots_html}'
        f'<div style="font-size:0.78rem;color:#CBD5E1;margin-top:10px;background:rgba(5,8,15,0.68);display:inline-block;padding:4px 12px;border-radius:999px;">{last_log}</div>'
        f'</div></div>'
    )


def build_starting_hand_matrix_html() -> str:
    ranks = ["A", "K", "Q", "J", "T", "9", "8", "7", "6", "5", "4", "3", "2"]
    premium = {"AA", "KK", "QQ", "JJ", "TT", "AKs", "AQs", "AJs", "KQs", "AKo", "AQo"}
    strong = {"99", "88", "77", "ATs", "KJs", "KTs", "QJs", "QTs", "JTs", "AJo", "KQo"}
    playable = {
        "66", "55", "44", "33", "22", "A9s", "A8s", "A7s", "A6s", "A5s", "A4s", "A3s", "A2s",
        "K9s", "Q9s", "J9s", "T9s", "98s", "87s", "76s", "65s", "54s", "ATo", "KJo", "QJo", "JTo",
    }

    html = '<div style="overflow-x:auto;"><table style="border-collapse:collapse;width:100%;font-family:monospace;font-size:0.78rem;text-align:center;">'
    for r_i, r1 in enumerate(ranks):
        html += "<tr>"
        for c_i, r2 in enumerate(ranks):
            if r_i == c_i:
                hand = f"{r1}{r2}"
            elif r_i < c_i:
                hand = f"{r1}{r2}s"
            else:
                hand = f"{r2}{r1}o"

            if hand == "72o":
                bg, fg, border = "#F472B6", "#05080F", "2px solid #FFFFFF"
            elif hand in premium:
                bg, fg, border = "#00F5D4", "#05080F", "1px solid #0F172A"
            elif hand in strong:
                bg, fg, border = "#0284C7", "#F8FAFC", "1px solid #0F172A"
            elif hand in playable:
                bg, fg, border = "#1E293B", "#38BDF8", "1px solid #0F172A"
            else:
                bg, fg, border = "#0B1120", "#64748B", "1px solid #0F172A"

            html += f'<td style="background:{bg};color:{fg};border:{border};padding:6px 4px;font-weight:700;">{hand}</td>'
        html += "</tr>"
    html += "</table></div>"
    return html


def build_bankroll_chart(ledger_df: pd.DataFrame):
    sessions_ordered = list(dict.fromkeys(ledger_df["Session"].tolist()))
    prog_records = []
    for p in ROSTER:
        running = STARTING_BANKROLL
        prog_records.append({"Player": p, "Stage": "Start ($100)", "Bankroll": running})
        p_rows = ledger_df[ledger_df["Player"] == p]
        for s in sessions_ordered:
            s_net = p_rows[p_rows["Session"] == s]["Net"].sum()
            running += float(s_net)
            short_label = s.split("•")[0].strip()
            prog_records.append({"Player": p, "Stage": short_label, "Bankroll": round(running, 2)})

    prog_df = pd.DataFrame(prog_records)
    if not HAS_PLOTLY:
        return None, prog_df

    neon_palette = ["#00F5D4", "#F472B6", "#38BDF8", "#A78BFA", "#FBBF24", "#34D399"]
    fig = go.Figure()
    for idx, p in enumerate(ROSTER):
        sub = prog_df[prog_df["Player"] == p]
        fig.add_trace(go.Scatter(
            x=sub["Stage"],
            y=sub["Bankroll"],
            mode="lines+markers",
            name=p,
            line=dict(color=neon_palette[idx % len(neon_palette)], width=3),
            marker=dict(size=8),
        ))
    fig.add_hline(y=100.0, line_dash="dash", line_color="#64748B", annotation_text="Starting $100")
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(17,24,39,0.65)",
        font=dict(color="#E2E8F0"),
        yaxis_title="Virtual Bankroll ($)",
        xaxis_title="Session",
        height=360,
        margin=dict(l=20, r=20, t=20, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig, prog_df


def build_swing_boxplot(ledger_df: pd.DataFrame):
    if not HAS_PLOTLY:
        return None
    neon_palette = ["#00F5D4", "#F472B6", "#38BDF8", "#A78BFA", "#FBBF24", "#34D399"]
    fig_box = go.Figure()
    for idx, p in enumerate(ROSTER):
        p_nets = ledger_df[ledger_df["Player"] == p]["Net"].tolist()
        if p_nets:
            fig_box.add_trace(go.Box(
                y=p_nets,
                name=p,
                marker_color=neon_palette[idx % len(neon_palette)],
                boxmean=True,
            ))
    fig_box.add_hline(y=0.0, line_dash="dash", line_color="#64748B")
    fig_box.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(17,24,39,0.65)",
        font=dict(color="#E2E8F0"),
        yaxis_title="Session Net ($)",
        height=320,
        margin=dict(l=15, r=15, t=15, b=15),
        showlegend=False,
    )
    return fig_box


def build_rivalry_heatmap(ledger_df: pd.DataFrame):
    if not HAS_PLOTLY:
        return None
    piv_net = ledger_df.pivot_table(index="Session", columns="Player", values="Net", aggfunc="sum").reindex(columns=ROSTER)
    if len(piv_net) < 2:
        return None
    corr_mat = piv_net.corr().fillna(0.0).round(2)
    fig_hm = go.Figure(data=go.Heatmap(
        z=corr_mat.values,
        x=ROSTER,
        y=ROSTER,
        colorscale=[[0.0, "#F472B6"], [0.5, "#1E293B"], [1.0, "#00F5D4"]],
        zmin=-1.0,
        zmax=1.0,
        text=corr_mat.values,
        texttemplate="%{text}",
    ))
    fig_hm.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(17,24,39,0.65)",
        font=dict(color="#E2E8F0"),
        height=320,
        margin=dict(l=15, r=15, t=15, b=15),
    )
    return fig_hm


def build_ai_career_chart(view_ai_df: pd.DataFrame):
    if not HAS_PLOTLY or len(view_ai_df) < 2:
        return None
    trend_df = view_ai_df.reset_index(drop=True)
    trend_df["Run #"] = [f"Run {i+1}" for i in range(len(trend_df))]
    trend_df["Cum Net ($)"] = trend_df["Net ($)"].cumsum().round(2)

    fig_ai = make_subplots(specs=[[{"secondary_y": True}]])
    fig_ai.add_trace(
        go.Scatter(x=trend_df["Run #"], y=trend_df["Cum Net ($)"], name="Cumulative Net ($)", mode="lines+markers", line=dict(color="#00F5D4", width=3)),
        secondary_y=False,
    )
    fig_ai.add_trace(
        go.Scatter(x=trend_df["Run #"], y=trend_df["VPIP %"], name="VPIP %", mode="lines+markers", line=dict(color="#F472B6", width=2, dash="dot")),
        secondary_y=True,
    )
    fig_ai.add_trace(
        go.Scatter(x=trend_df["Run #"], y=trend_df["PFR %"], name="PFR %", mode="lines+markers", line=dict(color="#38BDF8", width=2, dash="dash")),
        secondary_y=True,
    )
    fig_ai.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(17,24,39,0.65)",
        font=dict(color="#E2E8F0"),
        height=300,
        margin=dict(l=15, r=15, t=20, b=15),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig_ai.update_yaxes(title_text="Cumulative Net ($)", secondary_y=False)
    fig_ai.update_yaxes(title_text="VPIP / PFR (%)", secondary_y=True)
    return fig_ai
