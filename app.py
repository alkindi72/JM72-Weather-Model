"""71wm AI Weather Model — UAE command deck."""

import base64
import hmac
import json
import math
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import re
import hashlib

import requests
import streamlit as st

import bulletin
import dust as dustlib
import forecast_ai
import stations_ai
import climate_ai
import model_lab
import assistant
import learner
import culture
import dashboard_ai
import terrain_ai
import warnings_ai
import ncm_synop
import warn_archive
import forecast_feed
import obs_archive
import om_guard
import chart_touch
import lab_physics
import lab_views
import calibrate
import home_views
import here_weather
import streamlit.components.v1 as components
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="71WM AI Weather Model", page_icon="🌩️", layout="wide", initial_sidebar_state="collapsed")


# Charts are fixed on phones (no zoom box that empties the chart). Installed once per server process from its own
# module: a wrapper defined here would keep every rerun's whole page (forecast table included) in memory.
chart_touch.install(st)

st.markdown(
    """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700;800&display=swap');
  html, body, [data-testid="stAppViewContainer"], .stApp {
    background:
      radial-gradient(900px 420px at 8% -10%, rgba(43,179,199,.22), transparent 55%),
      radial-gradient(700px 380px at 100% 0%, rgba(212,175,55,.2), transparent 50%),
      #e7f2f4 !important;
    color: #102033;
  }
  [data-testid="stHeader"], [data-testid="stToolbar"] { display: none !important; }
  .block-container { padding: 1.1rem 1.4rem 2rem; max-width: 1380px; }
  h1, h2, h3, h4, p, span, label, li, div { color: #102033; }
  .hero {
    border: 1px solid rgba(212,175,55,.45);
    background: linear-gradient(120deg, rgba(16,42,67,.94), rgba(24,78,92,.82) 55%, rgba(92,68,28,.55));
    border-radius: 26px; padding: 22px 24px; margin-bottom: 14px;
    box-shadow: 0 18px 40px rgba(8,20,32,.28);
    animation: rise .7s ease;
  }
  .logo-wrap { animation: float 4.5s ease-in-out infinite; filter: drop-shadow(0 10px 24px rgba(56,189,248,.35)); }
  .pulse { width: 10px; height: 10px; border-radius: 50%; background: #34d399; display: inline-block; margin-left: 8px; animation: blink 1.4s infinite; }
  @keyframes float { 50% { transform: translateY(-6px); } }
  @keyframes blink { 50% { opacity: .25; } }
  @keyframes rise { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  html, body, [data-testid="stAppViewContainer"], .stApp, .stMarkdown, p, span, label {
    font-size: 18px !important;
  }
  h1 { font-size: 40px !important; }
  h2, h3, h4 { font-size: 26px !important; }
  .sub, .muted, .pill { font-size: 16px !important; }
  div[data-testid="stMetric"] label, div[data-testid="stMetric"] div { font-size: 18px !important; }
  .stApp, .stMarkdown p, label, [data-testid="stCaptionContainer"] { font-size: 18px !important; }
  div[data-testid="stTabs"] button p { font-size: 18px !important; }
  .kicker { letter-spacing: .22em; color: #d4af37 !important; font-size: 14px !important; font-weight: 800; }
  .hero h1 { margin: 4px 0 2px; font-size: 40px !important; font-weight: 900; color: #f8fafc !important; }
  .sub { color: #e7eef8 !important; font-size: 18px !important; }
  .pill {
    display: inline-block; margin: 8px 8px 0 0; padding: 8px 12px; border-radius: 999px;
    background: rgba(255,255,255,.06); border: 1px solid rgba(255,255,255,.1); font-size: 16px !important;
  }
  .card {
    background: linear-gradient(180deg, #ffffff, #f3efe4);
    border: 1px solid rgba(16,42,67,.16);
    border-radius: 16px; padding: 14px 16px; min-height: 108px;
  }
  .daychip {
    background: #ffffff;
    border: 1px solid rgba(16,42,67,.16); border-radius: 18px; padding: 12px; text-align: center;
  }
  .daychip b { font-size: 28px !important; }
  .muted { color: #475569 !important; font-size: 16px !important; }
  div[data-testid="stTabs"] [data-baseweb="tab-list"] {
    gap: 6px; overflow-x: auto; flex-wrap: nowrap;
  }
  div[data-testid="stTabs"] button { min-width: max-content; }
  @media (max-width: 800px) {
    .block-container { padding: .6rem .4rem 1.4rem !important; }
    .hero h1 { font-size: 28px !important; }
    .card b { font-size: 26px !important; }
  }
  div[data-testid="stMetric"] {
    background: #ffffff !important; border: 1px solid rgba(16,42,67,.16); border-radius: 16px; padding: 8px 12px;
    color: #102033 !important;
  }
  div[data-testid="stMetric"] label, div[data-testid="stMetric"] div, div[data-testid="stMetric"] [data-testid="stMetricValue"] {
    color: #102033 !important;
  }
  [data-baseweb="select"] > div, [data-baseweb="popover"] li {
    background: #ffffff !important; color: #102033 !important; font-size: 18px !important;
  }
  [data-baseweb="select"] span, [data-baseweb="popover"] { color: #102033 !important; }
  input, textarea { color: #102033 !important; background: #ffffff !important; }

  /* ---------- shared design system ---------- */
  html, body, .stApp, .stMarkdown, button, input, textarea, [data-baseweb] {
    font-family: 'Tajawal', 'Segoe UI', system-ui, sans-serif !important;
  }
  div[data-testid="stTabs"] [data-baseweb="tab-list"] {
    background: #ffffff; border: 1px solid rgba(16,42,67,.12); border-radius: 16px; padding: 6px;
    box-shadow: 0 6px 18px rgba(16,42,67,.06);
  }
  div[data-testid="stTabs"] button[role="tab"] { border-radius: 12px; padding: 6px 14px; }
  div[data-testid="stTabs"] button[aria-selected="true"] { background: #102a43; }
  div[data-testid="stTabs"] button[aria-selected="true"] p { color: #ffffff !important; }
  div[data-testid="stTabs"] [data-baseweb="tab-highlight"], div[data-testid="stTabs"] [data-baseweb="tab-border"] { display: none; }
  .sec-title { display: flex; align-items: center; gap: 10px; font-size: 28px !important; font-weight: 800; color: #102a43 !important; margin: 10px 0 2px; }
  .sec-title span { font-size: 28px !important; }
  .sec-sub { color: #475569 !important; font-size: 16px !important; margin-bottom: 14px; }
  .sec-mini { font-size: 20px !important; font-weight: 800; color: #102a43 !important; margin: 22px 0 8px; padding-inline-start: 10px; border-inline-start: 4px solid #d4af37; }
  .bl-day { background: #ffffff; border: 1px solid rgba(16,42,67,.14); border-radius: 18px; padding: 18px 20px; margin: 8px 0 14px; box-shadow: 0 10px 26px rgba(16,42,67,.07); }
  .bl-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; border-bottom: 2px solid #d4af37; padding-bottom: 10px; margin-bottom: 12px; }
  .bl-head b { font-size: 22px !important; color: #102a43 !important; }
  .bl-when { background: #102a43; color: #fff !important; border-radius: 999px; padding: 4px 12px; font-size: 14px !important; }
  .bl-box { background: #f6f9fb; border: 1px solid #e2e8f0; border-radius: 14px; padding: 10px 14px; }
  .bl-box p { margin: 4px 0 0; line-height: 1.85; }
  .bl-general { background: linear-gradient(135deg, #eef6fb, #fbf7ec); margin-bottom: 10px; }
  .bl-label { font-weight: 800; color: #0c4a6e !important; font-size: 16px !important; }
  .bl-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 10px; margin-bottom: 12px; }
  .table-wrap { overflow-x: auto; }
  .bl-table { width: 100%; border-collapse: separate; border-spacing: 0; border: 1px solid #e2e8f0; border-radius: 12px; overflow: hidden; }
  .bl-table th { background: #102a43; color: #fff !important; padding: 9px 10px; font-size: 15px !important; white-space: nowrap; }
  .bl-table td { padding: 9px 10px; border-top: 1px solid #edf2f7; font-size: 16px !important; text-align: center; }
  .bl-table tr:nth-child(even) td { background: #fafcfd; }
  .bl-table td.bl-reg { font-weight: 800; color: #102a43 !important; text-align: start; white-space: nowrap; }
  /* phones: every region becomes a small card instead of a six-column row */
  @media (max-width: 640px) {
    .bl-day { padding: 12px 12px; }
    .bl-grid { grid-template-columns: 1fr; }
    .bl-table, .bl-table tbody, .bl-table tr, .bl-table td { display: block; width: 100%; box-sizing: border-box; }
    .bl-table { overflow: visible; }
    .bl-table thead { display: none; }
    .bl-table { border: none; }
    .bl-table tr { border: 1px solid #e2e8f0; border-radius: 12px; padding: 8px 12px; margin-bottom: 8px; background: #fff; }
    .bl-table tr:nth-child(even) td { background: transparent; }
    .bl-table td { border: none; padding: 3px 0; text-align: start; display: flex; justify-content: space-between; gap: 12px; font-size: 15px !important; }
    .bl-table td::before { content: attr(data-l); font-weight: 700; color: #64748b; white-space: nowrap; flex: 0 0 auto; }
    .bl-table td.bl-reg { font-size: 16.5px !important; border-bottom: 1px dashed #e2e8f0; padding-bottom: 6px; margin-bottom: 3px; white-space: normal; }
    .bl-table td.bl-reg::before { content: none; }
  }
  /* phones: the 3D relief map's frame follows the screen instead of the desktop height */
  @media (max-width: 640px) {
    div[data-testid="stElementContainer"]:has(.topo-mark) + div[data-testid="stElementContainer"] iframe,
    div.element-container:has(.topo-mark) + div.element-container iframe { height: 470px !important; }
  }
  div[data-testid="stElementContainer"]:has(.topo-mark), div.element-container:has(.topo-mark) { display: none; }
  .t-hi { color: #b91c1c !important; font-weight: 800; }
  .t-lo { color: #1d4ed8 !important; font-weight: 800; }
  .bl-warn { margin-top: 12px; background: #fff7ed; border: 1px solid #fdba74; border-radius: 14px; padding: 10px 14px; }
  .bl-warn ul { margin: 6px 0 0; padding-inline-start: 1.2rem; }
  .bl-warn li { margin: 4px 0; line-height: 1.7; }
  .dust-head { background: #ffffff; border: 2px solid; border-radius: 18px; padding: 16px 18px; margin: 6px 0 14px; box-shadow: 0 10px 26px rgba(16,42,67,.07); }
  .dust-head p { margin: 8px 0 0; line-height: 1.85; font-size: 18px !important; }
  .dust-head .dust-adv { color: #475569 !important; font-size: 16px !important; }
  .lv-badge { display: inline-block; color: #fff !important; border-radius: 999px; padding: 3px 12px; font-weight: 800; font-size: 14px !important; white-space: nowrap; }
  .dust-matrix td { min-width: 92px; }
  /* ---------- AI lab ---------- */
  div[data-testid="InputInstructions"] { display: none !important; }
  .admin-link { position: absolute; top: 14px; left: 16px; z-index: 5; font-size: 13px !important; font-weight: 800; text-decoration: none !important;
    color: #cbd5e1 !important; background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.22); border-radius: 999px; padding: 5px 12px;
    transition: background .2s, color .2s; }
  .admin-link:hover { background: rgba(255,255,255,.18); color: #fff !important; }
  .ask-hero { background: linear-gradient(135deg, #0b1f33, #1e3a5f); border-radius: 20px; padding: 16px 18px; margin-bottom: 10px; display: flex; flex-direction: column; gap: 6px; position: relative; }
  .ask-hero * { color: #e2e8f0 !important; }
  .ask-hero b { font-size: 19px !important; }
  .ask-hero span { color: #93c5fd !important; font-size: 15px !important; }
  .ask-badge { position: absolute; top: 12px; inset-inline-end: 14px; background: rgba(212,175,55,.2); border: 1px solid rgba(212,175,55,.6); border-radius: 999px; padding: 2px 12px; font-size: 13px !important; color: #f5d97a !important; }
  .lb { display: flex; flex-direction: column; gap: 8px; margin: 6px 0; }
  .lb-row { display: grid; grid-template-columns: 44px minmax(150px, 220px) 1fr 120px; align-items: center; gap: 10px; background: #fff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 10px 14px; }
  .lb-row.lb-ai { background: linear-gradient(90deg, #f5f3ff, #ffffff); border-color: #ddd6fe; }
  .lb-row.lb-71 { background: linear-gradient(90deg, #fdf6e3, #ffffff); border: 2px solid #d4af37; box-shadow: 0 8px 22px rgba(212,175,55,.25); }
  .lb-rank { font-size: 24px !important; text-align: center; }
  .lb-name { display: flex; flex-direction: column; }
  .lb-name b { font-size: 16px !important; color: #102a43 !important; }
  .lb-name small, .lb-num small { font-size: 12.5px !important; color: #64748b !important; }
  .lb-bar { background: #f1f5f9; height: 12px; border-radius: 999px; overflow: hidden; }
  .lb-bar i { display: block; height: 100%; border-radius: 999px; }
  .lb-num { display: flex; flex-direction: column; text-align: end; }
  .lb-num b { font-size: 19px !important; color: #102a43 !important; }
  .win-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 8px; margin-top: 6px; }
  .win-card { background: #fff; border: 1px solid #e2e8f0; border-top: 5px solid; border-radius: 14px; padding: 10px; display: flex; flex-direction: column; gap: 2px; }
  .win-card b { font-size: 14.5px !important; }
  .win-card span { font-weight: 800; font-size: 15px !important; }
  .win-card small { color: #64748b !important; font-size: 12.5px !important; }
  .wt-card { background: #fff; border: 2px solid; border-radius: 16px; padding: 10px; text-align: center; display: flex; flex-direction: column; }
  .wt-card b { font-size: 30px !important; font-weight: 800; }
  .wt-card small, .wt-card span { font-size: 13px !important; color: #475569 !important; }
  .eng-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 10px; margin: 8px 0; }
  .eng-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 18px; padding: 14px; box-shadow: 0 8px 20px rgba(16,42,67,.06); }
  .eng-var { font-weight: 800; font-size: 18px !important; color: #102a43 !important; margin-bottom: 8px; }
  .eng-nums { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .eng-nums span { display: flex; flex-direction: column; align-items: center; }
  .eng-nums small, .eng-nums em { font-size: 12.5px !important; color: #64748b !important; font-style: normal; }
  .eng-nums b { font-size: 26px !important; font-weight: 800; }
  .eng-nums .arrow { font-size: 22px !important; color: #94a3b8 !important; }
  .eng-gain { margin-top: 10px; border-radius: 12px; padding: 6px; text-align: center; font-size: 15px !important; }
  /* ---------- ocean & climate observatory ---------- */
  .enso-hero { position: relative; overflow: hidden; border-radius: 26px; padding: 22px 24px 70px; margin: 6px 0 16px;
    background: radial-gradient(800px 300px at 15% 0%, rgba(56,189,248,.25), transparent 60%), linear-gradient(160deg, #020617 0%, #0b2545 45%, #13315c 100%);
    box-shadow: 0 22px 50px rgba(2,6,23,.45); border: 1px solid rgba(148,163,184,.25); }
  .enso-hero * { color: #e2e8f0; }
  .enso-hero .waves { position: absolute; left: 0; bottom: 0; width: 200%; height: 90px; animation: drift 14s linear infinite; }
  .enso-hero .w1 { fill: rgba(56,189,248,.18); }
  .enso-hero .w2 { fill: rgba(212,175,55,.12); animation: drift 9s linear infinite reverse; }
  @keyframes drift { from { transform: translateX(0); } to { transform: translateX(-50%); } }
  .hero-grid { position: relative; z-index: 1; display: grid; grid-template-columns: minmax(260px, 1fr) 2fr; gap: 18px; align-items: center; }
  @media (max-width: 900px) { .hero-grid { grid-template-columns: 1fr; } }
  .hero-left { text-align: center; }
  .hero-kicker { font-size: 15px !important; letter-spacing: .5px; color: #93c5fd !important; }
  .hero-phase { font-size: 52px !important; font-weight: 800; line-height: 1.15; animation: glow 3s ease-in-out infinite; }
  @keyframes glow { 50% { filter: brightness(1.25); } }
  .hero-strength { font-size: 20px !important; color: #fbbf24 !important; font-weight: 700; min-height: 26px; }
  .gauge { width: 100%; max-width: 320px; }
  .gauge .needle { transform-origin: 150px 150px; transform: rotate(var(--angle)); animation: swing 1.8s cubic-bezier(.2,1.4,.4,1) both; }
  @keyframes swing { from { transform: rotate(-90deg); } to { transform: rotate(var(--angle)); } }
  .hero-orbs { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; }
  .orb { background: rgba(15,23,42,.55); border: 1px solid rgba(148,163,184,.3); border-radius: 20px; padding: 14px; text-align: center;
    backdrop-filter: blur(6px); box-shadow: inset 0 0 30px rgba(56,189,248,.08); transition: transform .2s ease; }
  .orb:hover { transform: translateY(-4px); }
  .orb-t { font-size: 14px !important; color: #94a3b8 !important; }
  .orb-v { font-size: 34px !important; font-weight: 800; margin: 4px 0; }
  .orb-s { font-size: 14px !important; color: #cbd5e1 !important; }
  .prob-wrap { display: flex; gap: 10px; justify-content: center; margin: 4px 0; flex-wrap: wrap; }
  .prob-col { display: flex; flex-direction: column; align-items: center; gap: 3px; }
  .prob-bar { width: 38px; height: 110px; border-radius: 10px; overflow: hidden; display: flex; flex-direction: column; background: #f1f5f9; }
  .prob-bar i { display: block; width: 100%; }
  .prob-col b { font-size: 14px !important; color: #b91c1c !important; }
  .prob-col span { font-size: 12px !important; color: #64748b !important; }
  .prob-legend { text-align: center; font-size: 14px !important; margin-bottom: 6px; }
  .mx-grid { display: grid; grid-template-columns: 110px repeat(3, 1fr); gap: 6px; margin-top: 6px; }
  .mx-h { font-weight: 800; font-size: 14px !important; color: #102a43 !important; display: flex; align-items: center; justify-content: center; text-align: center; }
  .mx-c { border-radius: 14px; padding: 10px; text-align: center; border: 1px solid #e2e8f0; display: flex; flex-direction: column; gap: 2px; }
  .mx-c span { font-size: 22px !important; font-weight: 800; }
  .mx-c small { font-size: 12.5px !important; color: #64748b !important; }
  .mx-c em { font-style: normal; font-size: 12.5px !important; font-weight: 800; color: #b45309 !important; }
  .mx-now { outline: 3px solid #d4af37; box-shadow: 0 0 0 6px rgba(212,175,55,.18); }
  .cy-list { display: flex; flex-direction: column; gap: 8px; max-height: 430px; overflow-y: auto; padding-inline-end: 4px; }
  .cy-card { background: #ffffff; border: 1px solid #e2e8f0; border-inline-start: 5px solid #7c3aed; border-radius: 14px; padding: 10px 12px; }
  .cy-top { display: flex; justify-content: space-between; }
  .cy-top span { color: #64748b !important; font-size: 13px !important; }
  .cy-card p { margin: 4px 0; font-size: 14.5px !important; line-height: 1.6; }
  .cy-tags span { display: inline-block; color: #fff !important; border-radius: 999px; padding: 2px 10px; font-size: 12.5px !important; font-weight: 700; margin-inline-end: 6px; }
  /* ---------- smart observation centre ---------- */
  .src-row { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 12px; }
  .src-chip { display: inline-block; background: #ffffff; border: 1px solid #d5dee8; border-radius: 999px; padding: 4px 12px; font-size: 14px !important; font-weight: 700; color: #102a43 !important; }
  .src-chip.live { background: #ecfdf5; border-color: #a7f3d0; color: #065f46 !important; }
  .src-chip.model { background: #f8fafc; color: #64748b !important; }
  .st-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 10px; margin-bottom: 10px; }
  .st-card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 18px; padding: 14px; box-shadow: 0 8px 20px rgba(16,42,67,.06); }
  .st-name { font-weight: 800; font-size: 17px !important; color: #102a43 !important; }
  .st-meta { color: #64748b !important; font-size: 13px !important; margin: 2px 0 6px; }
  .st-temp { font-size: 38px !important; font-weight: 800; color: #b91c1c !important; margin: 6px 0; }
  .st-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 4px 10px; font-size: 14px !important; }
  .st-grid span { font-size: 14px !important; }
  .st-err { margin-top: 8px; background: #f1f5f9; border-radius: 10px; padding: 4px 10px; font-size: 13.5px !important; font-weight: 700; }
  /* ---------- smart forecast centre ---------- */
  .ai-card { background: linear-gradient(135deg, #0b1f33 0%, #123b52 55%, #3b2f12 120%); border: 1px solid rgba(212,175,55,.5); border-radius: 22px; padding: 18px 22px; margin: 6px 0 16px; box-shadow: 0 16px 36px rgba(8,20,32,.25); }
  .ai-card * { color: #eaf4fb !important; }
  .ai-top { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
  .ai-tag { background: rgba(212,175,55,.18); border: 1px solid rgba(212,175,55,.6); border-radius: 999px; padding: 4px 14px; font-weight: 800; font-size: 15px !important; color: #f5d97a !important; }
  .ai-conf { display: inline-block; border-radius: 999px; padding: 3px 12px; font-weight: 800; font-size: 13px !important; color: #fff !important; white-space: nowrap; }
  .ai-head { font-size: 20px !important; font-weight: 700; line-height: 1.8; margin: 12px 0 6px; }
  .ai-card ul { margin: 0; padding-inline-start: 1.3rem; }
  .ai-card li { margin: 5px 0; line-height: 1.75; font-size: 16.5px !important; color: #cfe3ef !important; }
  .fc-days { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 10px; margin-bottom: 8px; }
  .fc-day { background: #ffffff; border: 1px solid rgba(16,42,67,.12); border-radius: 18px; padding: 12px; text-align: center; box-shadow: 0 8px 20px rgba(16,42,67,.06); transition: transform .15s ease; }
  .fc-day:hover { transform: translateY(-3px); }
  .fc-name { font-weight: 800; font-size: 17px !important; color: #102a43 !important; }
  .fc-date { color: #64748b !important; font-size: 13px !important; }
  .fc-icon { font-size: 40px !important; line-height: 1.3; }
  .fc-temp b { font-size: 24px !important; color: #b91c1c !important; margin: 0 6px; }
  .fc-temp span { font-size: 18px !important; color: #1d4ed8 !important; margin: 0 6px; }
  .fc-chip { display: inline-block; margin-top: 8px; border: 1px solid; border-radius: 999px; padding: 3px 10px; font-weight: 800; font-size: 14px !important; }
  .fc-chip.calm { background: #ecfdf5; color: #047857 !important; border-color: #a7f3d0; }
  .fc-conf { font-size: 12.5px !important; color: #64748b !important; margin-top: 4px; }
  .fc-conf i { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-inline-end: 5px; }
  .fc-wind { font-size: 13.5px !important; color: #475569 !important; margin-top: 6px; }
  .ev-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 10px; }
  .ev-card { background: #ffffff; border: 1px solid #e2e8f0; border-inline-start: 6px solid; border-radius: 16px; padding: 12px 14px; box-shadow: 0 6px 16px rgba(16,42,67,.05); }
  .ev-top { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .ev-top b { font-size: 17px !important; color: #102a43 !important; }
  .ev-rank { background: #102a43; color: #fff !important; border-radius: 50%; width: 24px; height: 24px; display: inline-flex; align-items: center; justify-content: center; font-size: 13px !important; font-weight: 800; }
  .ev-peak { font-weight: 800; font-size: 18px !important; margin-inline-start: auto; }
  .ev-card p { margin: 6px 0 0; line-height: 1.75; font-size: 15.5px !important; }
  .ev-why { background: #f8fafc; border-radius: 10px; padding: 6px 10px; color: #334155 !important; }
  .ev-meta { color: #64748b !important; font-size: 13px !important; margin-top: 6px; }
  .side-panel { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 12px; box-shadow: 0 6px 16px rgba(16,42,67,.05); }
  .rk-row { display: grid; grid-template-columns: 1fr auto; gap: 2px 8px; margin: 8px 0; font-size: 14.5px !important; }
  .rk-row span { font-size: 14px !important; }
  .rk-bar { grid-column: 1 / -1; background: #eef2f7; border-radius: 999px; height: 7px; overflow: hidden; }
  .rk-bar i { display: block; height: 100%; background: linear-gradient(90deg, #0ea5e9, #102a43); border-radius: 999px; }
  .rg-row { display: flex; justify-content: space-between; border-bottom: 1px dashed #e2e8f0; padding: 5px 0; font-size: 14.5px !important; }
  div[role="radiogroup"][aria-orientation="horizontal"], div[data-testid="stRadio"] div[role="radiogroup"] { gap: 6px; flex-wrap: wrap; }
  div[data-testid="stRadio"] label[data-baseweb="radio"] { background: #ffffff; border: 1px solid #d5dee8; border-radius: 999px; padding: 4px 14px 4px 10px; margin: 0; }
  div[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) { background: #102a43; border-color: #102a43; }
  div[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) p { color: #ffffff !important; }
</style>
""",
    unsafe_allow_html=True,
)

DAYS_EN = {"Monday": "Mon", "Tuesday": "Tue", "Wednesday": "Wed", "Thursday": "Thu", "Friday": "Fri", "Saturday": "Sat", "Sunday": "Sun"}
DAYS_AR = {"Mon": "الإثنين", "Tue": "الثلاثاء", "Wed": "الأربعاء", "Thu": "الخميس", "Fri": "الجمعة", "Sat": "السبت", "Sun": "الأحد"}
SEA_EN = {
    "أبوظبي قرب الساحل": "Abu Dhabi nearshore",
    "عرض الخليج العربي": "Arabian Gulf offshore",
    "الفجيرة قرب الساحل": "Fujairah nearshore",
    "عمق بحر عُمان": "Gulf of Oman offshore",
}
ELEVATION = {
    "Jabal Jais": 1934, "Jabal Al Rahba": 1543, "Hatta": 330, "Al Tawiyen": 450,
    "Al Heben": 700, "AlQor": 520, "Fujairah Port": 5, "Khor Fakkan Port": 8,
    "Masafi": 500, "Jebel Hafeet": 1240, "Shaam": 700, "Dibba": 15,
}
STATIONS: Dict[str, Dict[str, Any]] = {
    "Abu Dhabi": {"lat": 24.4760, "lon": 54.3290, "type": "Coast"},
    "ADNOC HQ": {"lat": 24.4621, "lon": 54.3241, "type": "Coast"},
    "Burj Khalifah": {"lat": 25.2017, "lon": 55.2766, "type": "Coast"},
    "Sharjah University": {"lat": 25.2869, "lon": 55.4622, "type": "Coast"},
    "Ajman": {"lat": 25.4236, "lon": 55.4447, "type": "Coast"},
    "Umm Al Quwain": {"lat": 25.5301, "lon": 55.6548, "type": "Coast"},
    "Ras Al khaimah": {"lat": 25.7716, "lon": 55.9392, "type": "Coast"},
    "Fujairah Port": {"lat": 25.1699, "lon": 56.3595, "type": "Coast"},
    "Kalba": {"lat": 25.0430, "lon": 56.3640, "type": "Coast"},
    "Khor Fakkan Port": {"lat": 25.3578, "lon": 56.3618, "type": "Coast"},
    "AlRuwais": {"lat": 24.0915, "lon": 52.6242, "type": "Coast"},
    "Sir Bani Yas": {"lat": 24.3188, "lon": 52.5990, "type": "Coast"},
    "Dalma": {"lat": 24.4906, "lon": 52.2914, "type": "Coast"},
    "Sir Bu Nair": {"lat": 25.2201, "lon": 54.2341, "type": "Coast"},
    "Abu Al Abyad": {"lat": 24.1841, "lon": 53.8626, "type": "Coast"},
    "Jabal Jais": {"lat": 25.9508, "lon": 56.1674, "type": "Mountains"},
    "Jabal Al Rahba": {"lat": 25.9264, "lon": 56.1192, "type": "Mountains"},
    "Hatta": {"lat": 24.8121, "lon": 56.1396, "type": "Mountains"},
    "Al Tawiyen": {"lat": 25.5527, "lon": 56.0715, "type": "Mountains"},
    "Al Heben": {"lat": 25.1251, "lon": 56.1578, "type": "Mountains"},
    "AlQor": {"lat": 24.9065, "lon": 56.1529, "type": "Mountains"},
    "Wadi Wurayah": {"lat": 25.4000, "lon": 56.2700, "type": "Mountains"},
    "Al Bithnah": {"lat": 25.1900, "lon": 56.2300, "type": "Mountains"},
    "Al Siji": {"lat": 25.3000, "lon": 56.0700, "type": "Mountains"},
    "Wadi Al Bih": {"lat": 25.7800, "lon": 56.0500, "type": "Mountains"},
    "Masafi Valley": {"lat": 25.2800, "lon": 56.1200, "type": "Mountains"},
    "Al Malaiha": {"lat": 25.13, "lon": 55.89, "type": "Inland"},
    "Al Dhaid": {"lat": 25.24, "lon": 55.82, "type": "Inland"},
    "Al Faqa": {"lat": 24.72, "lon": 55.62, "type": "Inland"},
    "Swiehan": {"lat": 24.47, "lon": 55.33, "type": "Inland"},
    "Hamim": {"lat": 22.97, "lon": 54.30, "type": "Desert"},
    "Madinat Zayed": {"lat": 23.68, "lon": 53.70, "type": "Desert"},
    "Al Madam": {"lat": 24.88, "lon": 55.78, "type": "Inland"},
    "Shoukah": {"lat": 25.11, "lon": 56.04, "type": "Mountains"},
    "Masafi": {"lat": 25.36, "lon": 56.16, "type": "Mountains"},
    "Al Aamerah": {"lat": 24.24, "lon": 55.54, "type": "Inland"},
    "Al Ajban": {"lat": 24.56, "lon": 54.88, "type": "Inland"},
    "Al FarFar": {"lat": 25.17, "lon": 56.18, "type": "Mountains"},
    "Al Hayer": {"lat": 24.63, "lon": 55.77, "type": "Inland"},
    "Al Marjan": {"lat": 25.69, "lon": 55.73, "type": "Coast"},
    "Al Marmoom": {"lat": 25.00, "lon": 55.52, "type": "Inland"},
    "AL Mirfa": {"lat": 24.09, "lon": 53.54, "type": "Coast"},
    "Al Qatara": {"lat": 24.27, "lon": 55.76, "type": "Inland"},
    "Al Shiweb": {"lat": 24.78, "lon": 55.80, "type": "Inland"},
    "Alfoah": {"lat": 24.37, "lon": 55.81, "type": "Inland"},
    "Algheweifat": {"lat": 24.12, "lon": 51.63, "type": "Desert"},
    "Alkhazna": {"lat": 24.16, "lon": 55.10, "type": "Inland"},
    "Alwathbah": {"lat": 24.13, "lon": 54.81, "type": "Inland"},
    "Barakah": {"lat": 23.96, "lon": 52.25, "type": "Desert"},
    "DAS": {"lat": 25.13, "lon": 52.88, "type": "Desert"},
    "Falaj Al Moalla": {"lat": 25.34, "lon": 55.85, "type": "Inland"},
    "Ghayaithi": {"lat": 23.95, "lon": 52.79, "type": "Desert"},
    "Jabal Hafeet": {"lat": 24.06, "lon": 55.78, "type": "Mountains"},
    "Lahbab": {"lat": 25.03, "lon": 55.61, "type": "Inland"},
    "Manama": {"lat": 25.33, "lon": 56.01, "type": "Mountains"},
    "Mezyed": {"lat": 24.03, "lon": 55.85, "type": "Inland"},
    "Mukhariz": {"lat": 22.91, "lon": 52.89, "type": "Desert"},
    "Owtaid": {"lat": 23.40, "lon": 53.11, "type": "Desert"},
    "Raknah": {"lat": 24.35, "lon": 55.71, "type": "Inland"},
    "Rowdah": {"lat": 24.10, "lon": 55.54, "type": "Inland"},
    "Saih Al Salem": {"lat": 24.83, "lon": 55.31, "type": "Inland"},
    "Um Azimul": {"lat": 22.72, "lon": 55.14, "type": "Desert"},
    "Um Ghafa": {"lat": 24.07, "lon": 55.95, "type": "Inland"},
    "Wadi Al Tuwa": {"lat": 25.02, "lon": 56.13, "type": "Mountains"},


    "Al Ghail": {"lat": 25.4800, "lon": 56.0200, "type": "Mountains"},
    "Liwa Oasis": {"lat": 23.1400, "lon": 53.7800, "type": "Desert"},
    "Qasr Al Sarab": {"lat": 22.9500, "lon": 53.2500, "type": "Desert"},
    "Baynunah": {"lat": 23.6500, "lon": 53.1000, "type": "Desert"},
    "Al Mirfa": {"lat": 24.0900, "lon": 53.4800, "type": "Coast"},
    "Tarif": {"lat": 24.0500, "lon": 53.7500, "type": "Inland"},
    "Al Yahar": {"lat": 24.2200, "lon": 55.5500, "type": "Inland"},
    "Al Hayer": {"lat": 24.5800, "lon": 55.7500, "type": "Inland"},
    "Al Khaznah": {"lat": 24.1600, "lon": 55.1200, "type": "Inland"},
    "Al Shiweb": {"lat": 24.7800, "lon": 55.8000, "type": "Inland"},
    "Al Aamerah": {"lat": 24.2356, "lon": 55.5396, "type": "Inland"},
    "Al Wathbah": {"lat": 24.1789, "lon": 54.7033, "type": "Inland"},
    "Al Dhaid": {"lat": 25.2371, "lon": 55.8179, "type": "Inland"},
    "Al Malaiha": {"lat": 25.1322, "lon": 55.8891, "type": "Inland"},
    "Madinat Zayed": {"lat": 23.6836, "lon": 53.6995, "type": "Desert"},
    "Mukhariz": {"lat": 22.9095, "lon": 52.8882, "type": "Desert"},
    "Owtaid": {"lat": 23.3955, "lon": 53.1119, "type": "Desert"},
    "Zayed Int'l Airport": {"lat": 24.4330, "lon": 54.6511, "type": "Inland"},
    "Dubai Int'l Airport": {"lat": 25.2528, "lon": 55.3644, "type": "Inland"},
    "Sharjah Int'l Airport": {"lat": 25.3286, "lon": 55.5172, "type": "Inland"},
    "Ras Al Khaimah Int'l Airport": {"lat": 25.6135, "lon": 55.9388, "type": "Inland"},
    "Fujairah Int'l Airport": {"lat": 25.1122, "lon": 56.3240, "type": "Inland"},
    "Al Ain Int'l Airport": {"lat": 24.2617, "lon": 55.6092, "type": "Inland"},
    "Nahil": {"lat": 24.6160, "lon": 55.5750, "type": "Inland"},
    "Al Faqa": {"lat": 24.7160, "lon": 55.6200, "type": "Inland"},
    "Al Ajban": {"lat": 24.6000, "lon": 55.3000, "type": "Inland"},
    "Sweihan": {"lat": 24.4660, "lon": 55.3300, "type": "Inland"},
    "Shwaib": {"lat": 24.7800, "lon": 55.8000, "type": "Inland"},
    "Masafi": {"lat": 25.3100, "lon": 56.1600, "type": "Mountains"},
    "Dibba": {"lat": 25.6200, "lon": 56.2700, "type": "Coast"},
    "Jebel Hafeet": {"lat": 24.0600, "lon": 55.7800, "type": "Mountains"},
    "Al Quaa": {"lat": 23.4000, "lon": 55.4200, "type": "Desert"},
    "Al Wagan": {"lat": 23.5900, "lon": 55.5000, "type": "Desert"},
    "Remah": {"lat": 24.1700, "lon": 55.1300, "type": "Inland"},
    "Madam": {"lat": 24.9500, "lon": 55.7800, "type": "Inland"},
    "Falaj Al Mualla": {"lat": 25.3500, "lon": 55.8500, "type": "Inland"},
    "Shaam": {"lat": 26.0300, "lon": 56.0900, "type": "Mountains"},
    "Digdaga": {"lat": 25.6300, "lon": 55.9300, "type": "Inland"},
    "Liwa": {"lat": 23.1300, "lon": 53.7700, "type": "Desert"},
    "Ghayathi": {"lat": 23.8400, "lon": 52.8100, "type": "Desert"},
    "Sila": {"lat": 24.0800, "lon": 51.7600, "type": "Coast"},
    "Jebel Ali": {"lat": 25.0100, "lon": 55.0600, "type": "Coast"},
    "Yas Island": {"lat": 24.4900, "lon": 54.6100, "type": "Coast"},
    "Al Bateen Executive Airport": {"lat": 24.4283, "lon": 54.4581, "type": "Coast"},
    "Al Maktoum Int'l Airport": {"lat": 24.8961, "lon": 55.1614, "type": "Inland"},
}
SECTOR_MAP = {
    "الساحل الشرقي": ["Fujairah Port", "Fujairah Int'l Airport", "Kalba", "Khor Fakkan Port", "Dibba"],
    "الجبال الشرقية": ["Hatta", "Jabal Jais", "Jabal Al Rahba", "Masafi", "Jebel Hafeet", "Shaam", "AlQor", "Al Heben", "Al Tawiyen", "Wadi Wurayah", "Al Bithnah", "Al Siji", "Wadi Al Bih", "Masafi Valley", "Al Ghail"],
    "المنطقة الوسطى": ["Al Dhaid", "Al Malaiha", "Madam", "Falaj Al Mualla", "Digdaga", "Al Yahar", "Al Hayer", "Al Khaznah"],
    "العين": ["Al Ain Int'l Airport", "Al Aamerah", "Nahil", "Al Faqa", "Al Ajban", "Sweihan", "Shwaib", "Al Quaa", "Al Wagan", "Remah", "Al Shiweb"],
    "دبي": ["Burj Khalifah", "Dubai Int'l Airport", "Al Maktoum Int'l Airport", "Jebel Ali"],
    "الشارقة وعجمان وأم القيوين": ["Sharjah University", "Sharjah Int'l Airport", "Ajman", "Umm Al Quwain"],
    "رأس الخيمة": ["Ras Al khaimah", "Ras Al Khaimah Int'l Airport"],
    "أبوظبي": ["Abu Dhabi", "ADNOC HQ", "Al Wathbah", "Zayed Int'l Airport", "Al Bateen Executive Airport", "Sir Bu Nair", "Yas Island"],
    "الظفرة": ["Abu Al Abyad", "AlRuwais", "Sir Bani Yas", "Dalma", "Madinat Zayed", "Mukhariz", "Owtaid", "Liwa", "Ghayathi", "Sila", "Liwa Oasis", "Qasr Al Sarab", "Baynunah", "Al Mirfa", "Tarif"],
}
SEASON_ORDER = ["DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"]


def tr(ar: str, en: str) -> str:
    return ar if st.session_state.get("lang", "ar") == "ar" else en


SECTOR_EN = {
    "الساحل الشرقي": "East coast",
    "الجبال الشرقية": "Eastern mountains",
    "المنطقة الوسطى": "Central region",
    "العين": "Al Ain",
    "دبي": "Dubai",
    "الشارقة وعجمان وأم القيوين": "Sharjah, Ajman and Umm Al Quwain",
    "رأس الخيمة": "Ras Al Khaimah",
    "أبوظبي": "Abu Dhabi",
    "الظفرة": "Al Dhafra",
    "متفرقة": "Other",
}
# Arabic station names: from Meta_data34.csv, plus stations that file does not list
STATION_AR_EXTRA = {
    "Wadi Wurayah": "وادي الوريعة", "Al Bithnah": "البثنة", "Al Siji": "السيجي", "Wadi Al Bih": "وادي البيح",
    "Masafi Valley": "وادي مسافي", "Jabal Hafeet": "جبل حفيت", "Jebel Hafeet": "جبل حفيت", "Al Ghail": "الغيل",
    "Liwa Oasis": "واحة ليوا", "Qasr Al Sarab": "قصر السراب", "Baynunah": "بينونة", "Tarif": "طريف",
    "Al Yahar": "اليحر", "Al Khaznah": "الخزنة", "Nahil": "ناهل", "Sweihan": "سويحان", "Shwaib": "شويب",
    "Al Wagan": "الوقن", "Remah": "رماح", "Madam": "المدام", "Falaj Al Mualla": "فلج المعلا", "Shaam": "شعم",
    "Digdaga": "دقداقة", "Liwa": "ليوا", "Ghayathi": "غياثي", "Sila": "السلع", "Jebel Ali": "جبل علي",
    "Yas Island": "جزيرة ياس", "Al Bateen Executive Airport": "مطار البطين", "Al Maktoum Int'l Airport": "مطار آل مكتوم الدولي",
}


def _load_station_ar() -> Dict[str, str]:
    norm = lambda v: re.sub(r"[^a-z]", "", v.lower().replace("jebel", "jabal").replace("int'l", "international"))
    names: Dict[str, str] = {}
    try:
        meta = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "Meta_data34.csv"), encoding="utf-8-sig")
        by_norm = {norm(str(e)): str(a).strip() for e, a in zip(meta["Full_Name_eng"], meta["Full_Name_ar"])}
        names = {k: by_norm[norm(k)] for k in STATIONS if norm(k) in by_norm}
    except Exception:
        pass
    names.update(STATION_AR_EXTRA)
    return names


STATION_AR = _load_station_ar()


def station_label(name: str) -> str:
    return STATION_AR.get(name, name) if lang == "ar" else name


def sector_of(name: str) -> str:
    for sector, names in SECTOR_MAP.items():
        if name in names:
            return sector
    return "متفرقة"


def safe_num(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or (isinstance(value, float) and np.isnan(value)):
            return default
        v = float(value)
        return default if np.isnan(v) else v
    except (TypeError, ValueError):
        return default


def safe_max(series: pd.Series, default: float = 0.0) -> float:
    if series is None or len(series) == 0:
        return default
    val = series.max()
    return default if pd.isna(val) else float(val)


def heat_band(apparent: float) -> str:
    if apparent >= 45:
        return tr("إجهاد شديد", "Extreme stress")
    if apparent >= 40:
        return tr("إجهاد مرتفع", "High stress")
    if apparent >= 35:
        return tr("حار", "Hot")
    return tr("معتدل", "Moderate")


def ops_note(row: pd.Series) -> str:
    notes = []
    if row["Drizzle Prob"] >= 35:
        notes.append(tr("أمطار متفرقة", "Scattered rain"))
    if row["Storm Probability"] >= 45:
        notes.append(tr("طيران: راقب خلايا رعدية", "Aviation: watch storms"))
    if row["Fog Probability"] >= 50:
        notes.append(tr("طرق: تدني رؤية", "Roads: low visibility"))
    if row["Shamal Index"] >= 60:
        notes.append(tr("غبار محتمل", "Dust possible"))
    if row["Drizzle Prob"] >= 60:
        notes.append(tr("شرق: رذاذ جبلي", "East: orographic drizzle"))
    if row["Apparent Temp"] >= 42:
        notes.append(tr("عمل خارجي: حدّ من التعرض", "Outdoor work: limit exposure"))
    return " · ".join(notes) if notes else tr("لا قيد تشغيلي بارز", "No major operational limit")


def gfs_cycle(now_utc: datetime) -> str:
    """Latest GFS cycle whose fields are normally available (about 3.5 h after 00/06/12/18 UTC)."""
    ready = now_utc - timedelta(hours=3, minutes=30)
    hour = (ready.hour // 6) * 6
    return ready.strftime("%Y-%m-%d") + f" {hour:02d}Z"


OM_KEY = os.environ.get("OPEN_METEO_API_KEY", "").strip()
WINDY_KEY = os.environ.get("WINDY_API_KEY", "").strip()


@st.cache_data(ttl=3600, show_spinner=False)
def windy_key_points() -> dict:
    """Fetch Windy CAPE and precip for key UAE points, once per hour."""
    if not WINDY_KEY:
        return {}
    points = {
        "east": (25.30, 56.16),
        "central": (24.50, 55.70),
        "west": (23.80, 53.50),
        "north": (25.80, 55.95),
    }
    result = {}
    for name, (lat, lon) in points.items():
        data = fetch_windy_point(lat, lon)
        try:
            cape = data.get("cape") or [0]
            precip = data.get("precip") or [0]
            pressure = data.get("pressure") or [1013]
            rh = data.get("rh") or [50]
            result[name] = {
                "cape": float(cape[0] if isinstance(cape, list) else cape),
                "precip": float(precip[0] if isinstance(precip, list) else precip),
                "pressure": float(pressure[0] if isinstance(pressure, list) else pressure),
                "rh": float(rh[0] if isinstance(rh, list) else rh),
            }
        except Exception:
            result[name] = {"cape": 0.0, "precip": 0.0}
    return result

def fetch_windy_point(lat: float, lon: float) -> dict:
    """Fetch point forecast from Windy (ECMWF preferred)."""
    if not WINDY_KEY:
        return {}
    try:
        r = requests.get(
            "https://api.windy.com/api/point-forecast/v2",
            params={
                "lat": lat,
                "lon": lon,
                "model": "ecmwf",
                "parameters": ["wind", "precip", "cape", "rh", "temp", "pressure"],
                "levels": ["surface"],
                "key": WINDY_KEY,
            },
            timeout=12,
        )
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return {}



def om_url(kind: str = "forecast") -> str:
    paid = {
        "forecast": "https://customer-api.open-meteo.com/v1/forecast",
        "marine": "https://customer-marine-api.open-meteo.com/v1/marine",
        "air": "https://customer-air-quality-api.open-meteo.com/v1/air-quality",
        "archive": "https://customer-archive-api.open-meteo.com/v1/archive",
    }
    free = {
        "forecast": "https://api.open-meteo.com/v1/forecast",
        "marine": "https://marine-api.open-meteo.com/v1/marine",
        "air": "https://air-quality-api.open-meteo.com/v1/air-quality",
        "archive": "https://archive-api.open-meteo.com/v1/archive",
    }
    return paid[kind] if OM_KEY else free[kind]


def om_params(params: Dict[str, Any]) -> Dict[str, Any]:
    ready = dict(params)
    if OM_KEY:
        ready["apikey"] = OM_KEY
    return ready


def om_get(url: str, params: Dict[str, Any], timeout: int = 20):
    """Every Open-Meteo request goes through om_guard: counted against the daily limit, and answered with the
    last good data when Open-Meteo refuses (limit reached) or does not answer."""
    return om_guard.get(url, om_params(params), timeout=timeout)


def utc_now() -> datetime:
    """Naive UTC now (replaces deprecated datetime.utcnow)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# 3 h: the models behind it update every 3 to 6 h, and the cycle key below refreshes it when a new run is out.
# This request is the heaviest the site makes (about 1,000 Open-Meteo calls by weight), so it is not repeated
# every 30 minutes; the first hours are still corrected by the live METAR observations.
@st.cache_data(ttl=3 * 3600, show_spinner=False)
def fetch_live(stations: Dict[str, Dict], cycle: str) -> Tuple[bool, Any]:
    """Fetch ECMWF, GFS, ICON separately via commercial API and return per-station model data."""
    models = ("ecmwf_ifs", "gfs_seamless", "icon_seamless")
    extra_vars = ("lifted_index,convective_inhibition,boundary_layer_height,total_column_integrated_water_vapour,"
                  "windspeed_925hPa,winddirection_925hPa,windspeed_850hPa,winddirection_850hPa,windspeed_700hPa,"
                  "winddirection_700hPa,relative_humidity_925hPa,cloudcover_mid,soil_moisture_0_to_1cm,"
                  "temperature_925hPa,temperature_700hPa")   # with temperature_850hPa: the stability over the Hajar
    hourly_vars = "temperature_2m,apparent_temperature,relative_humidity_2m,cape,winddirection_10m,windspeed_10m,windgusts_10m,relative_humidity_850hPa,relative_humidity_700hPa,relative_humidity_500hPa,temperature_850hPa,temperature_500hPa,cloudcover_low,precipitation_probability,visibility,dew_point_2m,precipitation"
    try:
        lats = ",".join(str(s["lat"]) for s in stations.values())
        lons = ",".join(str(s["lon"]) for s in stations.values())
        names = list(stations.keys())
        per_station = {}
        for model in models:
            params = {
                "latitude": lats,
                "longitude": lons,
                "hourly": hourly_vars + "," + extra_vars,
                "models": model,
                "forecast_days": 5,
                "timezone": "Asia/Dubai",
            }
            r = om_get(om_url("forecast"), params, timeout=40)
            if r.status_code == 400:   # a model/plan that rejects an extra variable: fall back to the core set
                params["hourly"] = hourly_vars
                r = om_get(om_url("forecast"), params, timeout=40)
            if r.status_code != 200:
                continue
            data = r.json()
            if isinstance(data, dict) and "hourly" in data:
                data = [data]
            elif not isinstance(data, list):
                continue
            for i, name in enumerate(names):
                if i < len(data) and isinstance(data[i], dict) and "hourly" in data[i]:
                    per_station.setdefault(name, {})[model] = data[i]
        if not per_station:
            return False, "No model data received from commercial API"
        return True, per_station
    except Exception as e:
        return False, str(e)


@st.cache_data(ttl=300, show_spinner=False)
def observed_fog_stations() -> set:
    """Return set of ICAO stations currently reporting fog or very low visibility."""
    fogged = set()
    try:
        r = requests.get(
            "https://aviationweather.gov/api/data/metar",
            params={"ids": "OMAA,OMDB,OMAL,OMFJ,OMSJ,OMRK,OMDW", "format": "json"},
            timeout=15,
        )
        if r.status_code != 200:
            return fogged
        for item in r.json():
            raw = (item.get("rawOb") or "").upper()
            station = item.get("icaoId", "")
            if any(code in raw for code in ("FG", "BCFG", "MIFG", "PRFG", "VCFG", "BR")):
                fogged.add(station)
            elif any(x in raw for x in ("1/4SM", "1/2SM", "3/4SM", "1SM")):
                fogged.add(station)
    except Exception:
        pass
    return fogged


@st.cache_data(ttl=600, show_spinner=False)
def ncm_station_reports() -> List[Dict]:
    """Hourly reports of the NCM automatic stations from the WMO WIS2 global cache (ncm_synop.py)."""
    return ncm_synop.fetch(requests.get, datetime.now(timezone.utc))


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def fetch_oni() -> Tuple[bool, Any]:
    try:
        text = requests.get("https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt", timeout=25).text
        rows = []
        for line in text.splitlines():
            parts = line.split()
            if len(parts) < 4 or parts[0] not in SEASON_ORDER:
                continue
            rows.append({"season": parts[0], "year": int(parts[1]), "sst": float(parts[2]), "anom": float(parts[3])})
        df = pd.DataFrame(rows)
        df["label"] = df["season"] + " " + df["year"].astype(str)
        df["order"] = df["year"] * 12 + df["season"].map({s: i for i, s in enumerate(SEASON_ORDER)})
        return True, df.sort_values("order").reset_index(drop=True)
    except Exception as exc:
        return False, str(exc)


st_autorefresh(interval=15 * 60 * 1000, key="data_refresh")
uae_now = utc_now() + timedelta(hours=4)
cycle = gfs_cycle(utc_now())
bulletin_day = (uae_now - timedelta(hours=5)).strftime("%Y-%m-%d")
base = uae_now.replace(minute=0, second=0, microsecond=0)
timeline = [base + timedelta(hours=i) for i in range(24 * 5)]
timeline_str = [f"{DAYS_EN[dt.strftime('%A')]} {dt.strftime('%d')} - {dt.strftime('%H:%M')}" for dt in timeline]
dates = []
for dt in timeline:
    label = f"{DAYS_EN[dt.strftime('%A')]} {dt.strftime('%d')}"
    if label not in dates:
        dates.append(label)


@st.cache_resource(ttl=7 * 86400, show_spinner=False)
def terrain_dem():
    """UAE elevation grid (AWS Terrain Tiles), or None when it cannot be reached."""
    return terrain_ai.fetch_dem(lambda url, timeout=20: requests.get(url, timeout=timeout))


@st.cache_resource(ttl=7 * 86400, show_spinner=False)
def terrain_profiles() -> Tuple[Dict[str, Dict], bool]:
    """Terrain fingerprint for every forecast point, from real elevation (AWS Terrain Tiles) when reachable."""
    dem = terrain_dem()
    return terrain_ai.build_profiles(STATIONS, ELEVATION, dem), dem is not None


_TERRAIN_RUN = None


@st.cache_data(ttl=3600, show_spinner=False)
def load_calibration() -> Optional[Dict]:
    """Coefficients learned from airport observations (calibration.json, refreshed monthly by GitHub Actions)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "calibration.json")
    try:
        with open(path, encoding="utf-8") as fh:
            cal = json.load(fh)
        return cal if cal.get("results") else None
    except Exception:
        return None


_CAL_RUN = "unset"


def compute_probs(hourly, api_times, name, coords, dt, fp=None, cams_name=None):
    """Terrain-aware probabilities of thunderstorms, rain, fog, Al-Kous and wind-raised dust for one model/hour.

    fp, cams_name: for a place that is not one of the stations (the visitor's own position): its own terrain
    fingerprint, and the station whose CAMS dust it takes."""
    temp = app = 35.0
    rh = 50.0
    wind_dir = wind = gust = storm = fog = alkous = drizzle = shamal = 0.0
    fog_vis = None
    cape = moisture = lapse = 0.0
    t500 = -10.0
    precip = 0.0
    cams_ = None
    real: Dict[str, Any] = {}
    why = {}
    try:
        i = int(np.argmin([abs((t - dt).total_seconds()) for t in api_times]))

        def g(key, default=None):
            arr = hourly.get(key)
            if not arr or i >= len(arr):
                return default
            return safe_num(arr[i], default) if default is not None else (None if arr[i] is None else float(arr[i]))

        temp = g("temperature_2m", 35.0)
        app = g("apparent_temperature", temp)
        rh = g("relative_humidity_2m", 50.0)
        wind_dir = g("winddirection_10m", 0.0)
        wind = g("windspeed_10m", 0.0)
        gust = g("windgusts_10m", wind)
        cape = g("cape", 0.0)
        rh850, rh700, rh500 = g("relative_humidity_850hPa", 50.0), g("relative_humidity_700hPa", 50.0), g("relative_humidity_500hPa", 50.0)
        t850, t500 = g("temperature_850hPa", 20.0), g("temperature_500hPa", -10.0)
        moisture = rh850 * 0.45 + rh700 * 0.35 + rh500 * 0.20
        lapse = t850 - t500
        global _TERRAIN_RUN, _CAL_RUN
        if _TERRAIN_RUN is None:
            _TERRAIN_RUN = terrain_profiles()[0]
        if _CAL_RUN == "unset":
            _CAL_RUN = load_calibration()
        fp = fp or _TERRAIN_RUN.get(name) or terrain_ai.fingerprint(name, coords["lat"], coords["lon"], coords.get("type", ""), ELEVATION.get(name))
        cams_ = (_CAMS_RUN.get(cams_name or name) or {}).get(dt.strftime("%Y-%m-%dT%H:00"))
        precip = g("precipitation", 0.0)
        res = terrain_ai.forecast_point(g, fp, dt, coords["lat"], coords["lon"], _CAL_RUN, dust_ext=cams_, sst=_SST_RUN or None)
        # downslope wind off the Hajar (terrain_flow): the physics value replaces the model wind when stronger
        wind, gust = res.get("wind", wind), res.get("gust", gust)
        storm, fog, alkous, shamal, drizzle, why = res["storm"], res["fog"], res["kous"], res["dust"], res["rain"], res["why"]
        fog_vis = res.get("fog_vis")
        real = {k_: res.get(k_ + "_cal") for k_ in ("storm", "fog", "kous", "dust", "rain")}
    except Exception:
        pass
    return {
        "storm": storm, "fog": fog, "alkous": alkous, "drizzle": drizzle, "shamal": shamal, "fog_vis": fog_vis,
        "temp": temp, "app": app, "rh": rh, "wind": wind, "gust": gust, "wind_dir": wind_dir,
        "cape": cape, "moisture": moisture, "lapse": lapse, "why": why, "t500": t500,
        "precip": precip, "cams": cams_, "real": real,
    }

# ---------------------------------------------------------------------------
# 71wm learning engine: data feeds (see learner.py for the method)
# ---------------------------------------------------------------------------
LEARN_CODES = list(learner.AIRPORTS)


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def fetch_airport_obs(days: int = 46) -> Tuple[bool, Any]:
    """Routine METAR history for the 8 airports (Iowa Environmental Mesonet)."""
    end = utc_now() + timedelta(hours=1)
    start = end - timedelta(days=days)
    params = [("station", c) for c in LEARN_CODES] + [
        ("data", "tmpf"), ("data", "dwpf"), ("data", "sknt"),
        ("sts", start.strftime("%Y-%m-%dT%H:00Z")), ("ets", end.strftime("%Y-%m-%dT%H:00Z")),
        ("tz", "Etc/UTC"), ("format", "onlycomma"), ("latlon", "no"), ("missing", "M"),
        ("report_type", "3"), ("report_type", "4"),
    ]
    try:
        r = requests.get("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py", params=params, timeout=60)
        if r.status_code != 200:
            return False, f"HTTP {r.status_code}"
        df_ = model_lab.parse_iem(r.text)
        return (True, df_) if not df_.empty else (False, "empty")
    except Exception as exc:
        return False, str(exc)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def fetch_previous_runs(model: str, days: int = 46) -> Tuple[bool, Any]:
    """Forecasts issued 1, 2 and 3 days before each hour, at the 8 airports."""
    lats = ",".join(str(learner.AIRPORTS[c][0]) for c in LEARN_CODES)
    lons = ",".join(str(learner.AIRPORTS[c][1]) for c in LEARN_CODES)
    hourly = ",".join(f"{v}_previous_day{d}" for d in learner.LEADS for v in ("temperature_2m", "dew_point_2m", "wind_speed_10m"))
    for model_id in ([model, "ecmwf_ifs025"] if model == "ecmwf_ifs" else [model]):
        try:
            r = om_guard.get("https://previous-runs-api.open-meteo.com/v1/forecast", params={
                "latitude": lats, "longitude": lons, "hourly": hourly, "models": model_id,
                "past_days": days, "forecast_days": 1, "timezone": "GMT",
            }, timeout=90)
            if r.status_code != 200:
                continue
            blocks = r.json()
            blocks = blocks if isinstance(blocks, list) else [blocks]
            out = {}
            for lead in learner.LEADS:
                d = model_lab.parse_open_meteo(blocks, LEARN_CODES, f"_previous_day{lead}")
                if not d.empty and d["temp"].notna().any():
                    out[lead] = d
            if out:
                return True, out
        except Exception:
            continue
    return False, "unavailable"


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def trained_learner() -> Dict:
    """Train the post-processing on the latest observations (refreshed every 6 h)."""
    ok_o, obs_hist = fetch_airport_obs()
    if not ok_o:
        return {}
    prev = {}
    for m in learner.MODELS:
        ok_p, data = fetch_previous_runs(m)
        if ok_p:
            for lead, d in data.items():
                prev[(m, lead)] = d
    if len({m for m, _ in prev}) < 2:
        return {}
    try:
        return learner.learn(obs_hist, prev)
    except Exception:
        return {}


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_aifs_surface(cycle: str) -> Dict[str, Dict[str, Tuple[float, float, float]]]:
    """ECMWF's AI model at every station: temperature, dew point, wind."""
    names = list(STATIONS)
    try:
        r = om_get(om_url("forecast"), {
            "latitude": ",".join(str(STATIONS[n]["lat"]) for n in names),
            "longitude": ",".join(str(STATIONS[n]["lon"]) for n in names),
            "hourly": "temperature_2m,dew_point_2m,wind_speed_10m",
            "models": "ecmwf_aifs025_single", "forecast_days": 5, "timezone": "Asia/Dubai",
        }, timeout=40)
        if r.status_code != 200:
            return {}
        blocks = r.json()
        blocks = blocks if isinstance(blocks, list) else [blocks]
        out = {}
        for n, b in zip(names, blocks):
            h = (b or {}).get("hourly") or {}
            out[n] = {t: (tt, td, w) for t, tt, td, w in zip(h.get("time") or [], h.get("temperature_2m") or [],
                                                           h.get("dew_point_2m") or [], h.get("wind_speed_10m") or [])
                      if tt is not None}
        return out
    except Exception:
        return {}


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def fetch_ensemble_rain(cycle: str) -> Dict[str, pd.DataFrame]:
    """Rain probability from the 51-member ECMWF ensemble at 20 anchor points."""
    sites = dustlib.SITES
    for model_id in ("ecmwf_ifs025", "ecmwf_ifs025_ensemble"):
        try:
            r = om_guard.get("https://ensemble-api.open-meteo.com/v1/ensemble", params={
                "latitude": ",".join(str(v[0]) for v in sites.values()),
                "longitude": ",".join(str(v[1]) for v in sites.values()),
                "hourly": "precipitation", "models": model_id, "forecast_days": 5, "timezone": "Asia/Dubai",
            }, timeout=60)
            if r.status_code != 200:
                continue
            blocks = r.json()
            blocks = blocks if isinstance(blocks, list) else [blocks]
            out = {}
            for name, b in zip(sites, blocks):
                pr = learner.ensemble_rain_prob((b or {}).get("hourly") or {})
                if not pr.empty and pr["members"].iloc[0] >= 10:
                    out[name] = pr
            if out:
                return out
        except Exception:
            continue
    return {}


@st.cache_data(ttl=600, show_spinner=False)
def fetch_metar_latest() -> Dict[str, Tuple[float, pd.Timestamp, Optional[float]]]:
    """Latest temperature, time and dew point (None when not reported) per airport, for nudging the first hours."""
    try:
        r = requests.get("https://aviationweather.gov/api/data/metar",
                         params={"ids": ",".join(LEARN_CODES), "format": "json"}, timeout=20)
        r.raise_for_status()
        out = {}
        for item in r.json():
            t, ts, td = item.get("temp"), item.get("obsTime"), item.get("dewp")
            if item.get("icaoId") in learner.AIRPORTS and isinstance(t, (int, float)) and ts:
                prev = out.get(item["icaoId"])
                stamp = pd.Timestamp(int(ts), unit="s")
                if prev is None or stamp > prev[1]:
                    out[item["icaoId"]] = (float(t), stamp, float(td) if isinstance(td, (int, float)) else None)
        return out
    except Exception:
        return {}


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_station_cams() -> Dict[str, Dict[str, float]]:
    """CAMS surface dust (µg/m³) at every forecast point, five days hourly: dust carried in from outside the UAE."""
    names = list(STATIONS)
    try:
        r = om_get(om_url("air"), {"latitude": ",".join(str(STATIONS[n]["lat"]) for n in names),
                                   "longitude": ",".join(str(STATIONS[n]["lon"]) for n in names),
                                   "hourly": "dust", "forecast_days": 5, "past_days": 1, "timezone": "Asia/Dubai"}, timeout=40)
        if r.status_code != 200:
            return {}
        blocks = r.json()
        blocks = blocks if isinstance(blocks, list) else [blocks]
        out = {}
        for n, b in zip(names, blocks):
            h = (b or {}).get("hourly") or {}
            out[n] = {t: float(v) for t, v in zip(h.get("time") or [], h.get("dust") or []) if v is not None}
        return out
    except Exception:
        return {}


@st.cache_data(ttl=600, show_spinner=False)
def fetch_metar_now() -> Dict[str, Dict]:
    """Latest full report per airport (wind, humidity, visibility, weather) for the home card's "now"."""
    try:
        out: Dict[str, Dict] = {}
        for item in obs_archive.fetch(hours=2, timeout=20):
            rec = obs_archive.parse(item)
            if rec and (rec["icao"] not in out or rec["obs_utc"] > out[rec["icao"]]["obs_utc"]):
                out[rec["icao"]] = rec
        return out
    except Exception:
        return {}


_CAMS_RUN: Dict[str, Dict[str, float]] = {}
_SST_RUN: Dict[str, float] = {}


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def sea_temperatures() -> Dict[str, float]:
    """Sea-surface temperature (°C) of the Arabian Gulf and the Sea of Oman off the UAE, mean of the next 24 h of the
    Open-Meteo marine forecast, for the fog physics (fog_physics.py: the moisture of the sea air). Empty when the
    marine forecast is unavailable; the fog physics then uses its monthly climatology."""
    pts = {"gulf": warnings_ai.SEA_POINTS["gulf_ad"], "oman": warnings_ai.SEA_POINTS["oman_fuj"]}
    try:
        r = om_get(om_url("marine"), {"latitude": ",".join(str(v[2]) for v in pts.values()),
                                      "longitude": ",".join(str(v[3]) for v in pts.values()),
                                      "hourly": "sea_surface_temperature", "forecast_days": 1, "timezone": "Asia/Dubai"},
                   timeout=20)
        r.raise_for_status()
        rows = r.json()
        rows = rows if isinstance(rows, list) else [rows]
        out = {}
        for k, row in zip(pts, rows):
            vals = [float(x) for x in ((row.get("hourly") or {}).get("sea_surface_temperature") or []) if x is not None]
            if vals and 10.0 <= sum(vals) / len(vals) <= 38.0:
                out[k] = round(sum(vals) / len(vals), 1)
        return out
    except Exception:
        return {}
AGREE_FOG_MIN = 60      # a model "sees" fog at this index (the warning line is 70, see warnings_ai.HAZARDS)
AGREE_WIND_MIN = 40     # km/h; the wind warning line is 45 km/h on the mean of the models


@st.cache_data(ttl=1800, show_spinner=False)
def build_frame(cycle: str, base: datetime) -> Tuple[bool, Any, pd.DataFrame]:
    """Fetch the three models once and turn them into the station/time table.

    Cached per model cycle and per hour, so button clicks and reruns do not
    repeat ~13k probability calculations and three API calls.
    """
    timeline = [base + timedelta(hours=i) for i in range(24 * 5)]
    timeline_str = [f"{DAYS_EN[dt.strftime('%A')]} {dt.strftime('%d')} - {dt.strftime('%H:%M')}" for dt in timeline]
    ok, live = fetch_live(STATIONS, cycle)
    global _CAMS_RUN, _SST_RUN
    _CAMS_RUN = fetch_station_cams()
    _SST_RUN = sea_temperatures()
    LEARNED = trained_learner()
    AIFS = fetch_aifs_surface(cycle) if LEARNED else {}
    rows: List[Dict[str, Any]] = []
    if ok and isinstance(live, dict):
        for name, coords in STATIONS.items():
            zone = "Inland" if coords["type"] in ("Inland", "Desert") else coords["type"]
            station_models = live.get(name) or {}
            if not station_models:
                continue
            corr_cache: Dict[Tuple[str, int, int], Any] = {}

            def corr_for(var: str, t_local: datetime):
                lead = 1 if t_local <= base else min(3, 1 + int((t_local - base).total_seconds() // 86400))
                hu = (t_local.hour - 4) % 24
                key = (var, lead, hu)
                if key not in corr_cache:
                    corr_cache[key] = learner.correction(LEARNED, var, lead, coords["lat"], coords["lon"], hu) if LEARNED else None
                return corr_cache[key]

            def corrected(hourly: Dict, model_name: str) -> Dict:
                """Remove this model's learned bias before the weather rules run."""
                if not LEARNED:
                    return hourly
                times_ = hourly.get("time") or []
                n = len(times_)

                def arr(k, default=None):
                    vals = hourly.get(k) or [default] * n
                    return np.array([np.nan if v is None else float(v) for v in vals], dtype=float)

                T, APP, RH = arr("temperature_2m"), arr("apparent_temperature"), arr("relative_humidity_2m")
                W, G = arr("windspeed_10m"), arr("windgusts_10m")
                TD = arr("dew_point_2m")
                TD = np.where(np.isnan(TD), learner.dew_from(T, RH), TD)
                bT, bD, bW = np.zeros(n), np.zeros(n), np.zeros(n)
                for i, t in enumerate(times_):
                    tl = datetime.fromisoformat(t).replace(tzinfo=None)
                    for var, b in (("temp", bT), ("dew", bD), ("wind", bW)):
                        c = corr_for(var, tl)
                        b[i] = c["bias"].get(model_name, 0.0) if c else 0.0
                T2, TD2 = T - bT, TD - bD
                TD2 = np.minimum(TD2, T2)
                W2 = np.maximum(W - bW, 0.0)
                G2 = np.where(W > 0.5, G * W2 / np.maximum(W, 0.5), G)
                h = dict(hourly)
                for k, v in (("temperature_2m", T2), ("apparent_temperature", APP - bT), ("dew_point_2m", TD2),
                             ("relative_humidity_2m", learner.rh_from(T2, TD2)), ("windspeed_10m", W2), ("windgusts_10m", G2)):
                    h[k] = [None if np.isnan(x) else float(x) for x in v]
                return h
            # Collect probabilities from each available model
            time_probs: Dict[str, List] = {}
            for model_name, station_data in station_models.items():
                hourly = corrected(station_data.get("hourly") or {}, model_name)
                times = hourly.get("time") or []
                if not times:
                    continue
                api_times = [datetime.fromisoformat(t).replace(tzinfo=None) for t in times]
                for dt_str, dt in zip(timeline_str, timeline):
                    p = compute_probs(hourly, api_times, name, coords, dt)
                    p["model"] = model_name
                    time_probs.setdefault(dt_str, []).append((dt, p))
            for dt_str, items in time_probs.items():
                if not items:
                    continue
                dt = items[0][0]
                probs = [item[1] for item in items]
                # Separate by model preference
                ecmwf_storms = [p["storm"] for p in probs if "ecmwf" in p["model"]]
                icon_rains = [p["drizzle"] for p in probs if "icon" in p["model"]]
                all_storms = [p["storm"] for p in probs]
                all_drizzles = [p["drizzle"] for p in probs]
                # ECMWF primary for storms, ICON primary for rain
                storm_val = (sum(ecmwf_storms) / len(ecmwf_storms)) if ecmwf_storms else (sum(all_storms) / max(1, len(all_storms)))
                drizzle_val = (sum(icon_rains) / len(icon_rains)) if icon_rains else (sum(all_drizzles) / max(1, len(all_drizzles)))
                # physical reasons from the model that drives each value
                def _why(key, col):
                    best_p = max(probs, key=lambda p: p[col])
                    return ",".join((best_p.get("why") or {}).get(key, []))
                avg = lambda k: sum(p[k] for p in probs) / len(probs)
                t_mean, w_mean = avg("temp"), avg("wind")
                temp_out, app_out, rh_out, wind_out, gust_out = t_mean, avg("app"), avg("rh"), w_mean, avg("gust")
                method = ""
                if LEARNED:
                    vt = {p["model"]: p["temp"] for p in probs}
                    vd = {p["model"]: float(learner.dew_from(p["temp"], p["rh"])) for p in probs}
                    vw = {p["model"]: p["wind"] for p in probs}
                    a_val = (AIFS.get(name) or {}).get(dt.strftime("%Y-%m-%dT%H:%M"))
                    ct, cd, cw = corr_for("temp", dt), corr_for("dew", dt), corr_for("wind", dt)
                    if a_val:
                        aifs_id = "ecmwf_aifs025_single"
                        if ct and a_val[0] is not None:
                            vt[aifs_id] = a_val[0] - ct["bias"].get(aifs_id, 0.0)
                        if cd and a_val[1] is not None:
                            vd[aifs_id] = a_val[1] - cd["bias"].get(aifs_id, 0.0)
                        if cw and a_val[2] is not None:
                            vw[aifs_id] = max(0.0, a_val[2] - cw["bias"].get(aifs_id, 0.0))
                    # inputs are already bias-corrected, so blend with the learned weights only
                    tb = learner.blend_values(vt, {**ct, "bias": {}} if ct else None)
                    db = learner.blend_values(vd, {**cd, "bias": {}} if cd else None)
                    wb = learner.blend_values(vw, {**cw, "bias": {}} if cw else None)
                    if tb is not None:
                        temp_out = tb
                        app_out = avg("app") + (tb - t_mean)
                    if tb is not None and db is not None:
                        rh_out = float(learner.rh_from(temp_out, min(db, temp_out)))
                    if wb is not None:
                        wind_out = max(0.0, wb)
                        gust_out = avg("gust") * (wind_out / w_mean) if w_mean > 0.5 else avg("gust")
                    method = (ct or {}).get("method", "")
                agree_storm = sum(1 for p in probs if p["storm"] >= 70)
                agree_fog = sum(1 for p in probs if p["fog"] >= 75)
                agree_shamal = sum(1 for p in probs if p["shamal"] >= 60)
                agree_drizzle = sum(1 for p in probs if p["drizzle"] >= 50)
                agreement = max(agree_storm, agree_fog, agree_shamal, agree_drizzle)
                # agreement per hazard, for the warnings: a fog warning needs the models to agree on fog, not on
                # some other hazard (the single "Agreement" above let a calm fog morning fall out of the warnings)
                agree_by = {"Agree Storm": agree_storm, "Agree Rain": agree_drizzle, "Agree Dust": agree_shamal,
                            "Agree Fog": sum(1 for p in probs if p["fog"] >= AGREE_FOG_MIN),
                            "Agree Wind": sum(1 for p in probs if p["wind"] >= AGREE_WIND_MIN)}
                rows.append({
                    "Time": dt_str, "DateOnly": f"{DAYS_EN[dt.strftime('%A')]} {dt.strftime('%d')}",
                    "Station": name, "Sector": sector_of(name), "Zone": zone,
                    "Latitude": coords["lat"], "Longitude": coords["lon"],
                    "Storm Probability": round(storm_val), "Fog Probability": round(avg("fog")),
                    "AlKous Prob": round(avg("alkous")), "Drizzle Prob": round(drizzle_val),
                    "Shamal Index": round(avg("shamal")), "Temperature": round(temp_out, 1),
                    "Apparent Temp": round(app_out, 1), "Humidity": round(rh_out),
                    "Wind": round(wind_out, 1), "Gust": round(gust_out, 1), "Learned": method,
                    # circular mean: averaging 350° and 10° must give 0°, not 180°
                    "Wind Dir": round((math.degrees(math.atan2(
                        sum(math.sin(math.radians(p["wind_dir"])) for p in probs),
                        sum(math.cos(math.radians(p["wind_dir"])) for p in probs))) + 360) % 360),
                    "Agreement": agreement, "ModelsUsed": len(probs), **agree_by,
                    # expected visibility in fog (fog_physics.py), median of the models that see fog
                    "Fog Vis": (float(np.median(fv_)) if (fv_ := [p_["fog_vis"] for p_ in probs
                                                                    if p_["fog"] >= AGREE_FOG_MIN and p_.get("fog_vis") is not None]) else None),
                    # how far the three models disagree (0 = identical) — used for confidence
                    "Storm Spread": round(max(p["storm"] for p in probs) - min(p["storm"] for p in probs)),
                    "Rain Spread": round(max(p["drizzle"] for p in probs) - min(p["drizzle"] for p in probs)),
                    "Fog Spread": round(max(p["fog"] for p in probs) - min(p["fog"] for p in probs)),
                    "Dust Spread": round(max(p["shamal"] for p in probs) - min(p["shamal"] for p in probs)),
                    "Temp Spread": round(max(p["temp"] for p in probs) - min(p["temp"] for p in probs), 1),
                    "CAPE": round(avg("cape")), "Moisture": round(avg("moisture")), "Lapse": round(avg("lapse"), 1),
                    "T500": round(avg("t500"), 1),
                    "Rain mm": round(avg("precip"), 1),
                    **{f"{k_.title()} Real": (round(float(np.mean(v_))) if (v_ := [p_["real"][k_] for p_ in probs if p_.get("real", {}).get(k_) is not None]) else None)
                       for k_ in ("storm", "fog", "kous", "dust", "rain")},
                    "CAMS Dust": (round(probs[0]["cams"]) if probs[0].get("cams") is not None else None),
                    "Why Storm": _why("storm", "storm"), "Why Fog": _why("fog", "fog"),
                    "Why Kous": _why("kous", "alkous"), "Why Dust": _why("shamal", "shamal"),
                })

    # the raw model answers stay in fetch_live's cache; only the finished table is kept here
    return ok, (None if ok else live), pd.DataFrame(rows)


with st.spinner("يجمع 71WM القراءات حسب آخر دورة نموذج..."):
    ok, live, df = build_frame(cycle, base)
df = df.copy()
if not df.empty:
    _region_of = {
        name: bulletin.region_of(name, c["lat"], c["lon"], c["type"], ELEVATION.get(name, 0))
        for name, c in STATIONS.items()
    }
    df["Region"] = df["Station"].map(_region_of)
    df["Hour"] = df["Time"].str[-5:-3].astype(int)

    # ---- 71wm post-processing that changes every few minutes (kept out of the cache) ----
    _ts_of = dict(zip(timeline_str, timeline))
    df["TS"] = pd.to_datetime(df["Time"].map(_ts_of))
    # 1) rain probability from the 51-member ensemble
    ENS = fetch_ensemble_rain(cycle)
    df["Ens Rain"] = np.nan
    if ENS:
        anchors = {k: (v[0], v[1]) for k, v in dustlib.SITES.items() if k in ENS}
        st_anchor = {n: min(anchors, key=lambda a: learner.km((c["lat"], c["lon"]), anchors[a])) for n, c in STATIONS.items()}
        ens_long = pd.concat([d.assign(anchor=a) for a, d in ENS.items()], ignore_index=True).rename(columns={"time": "TS"})
        df["anchor"] = df["Station"].map(st_anchor)
        df = df.merge(ens_long[["anchor", "TS", "prob"]], on=["anchor", "TS"], how="left")
        df["Ens Rain"] = df["prob"].round()
        df = df.drop(columns=["anchor", "prob"])
        has = df["Ens Rain"].notna()
        rule_rain = df.loc[has, "Drizzle Prob"]
        df.loc[has, "Drizzle Prob"] = (0.5 * rule_rain + 0.5 * df.loc[has, "Ens Rain"]).round()
        # thunderstorms need rain: scale down storms that no ensemble member supports
        df.loc[has, "Storm Probability"] = (df.loc[has, "Storm Probability"]
                                            * (0.5 + 0.5 * (df.loc[has, "Ens Rain"] / 40).clip(upper=1))).round()
    # 2) nudge the next 6 hours toward the latest airport observations
    df["Nudge"] = 0.0
    _latest = fetch_metar_latest()
    _now_local = pd.Timestamp(base)
    residuals = {}
    for code, (t_obs, t_utc, _td_obs) in _latest.items():
        if (pd.Timestamp(utc_now()) - t_utc) > pd.Timedelta(hours=2):
            continue
        pos = learner.AIRPORTS[code]
        near = min(STATIONS, key=lambda n: learner.km(pos, (STATIONS[n]["lat"], STATIONS[n]["lon"])))
        if learner.km(pos, (STATIONS[near]["lat"], STATIONS[near]["lon"])) > 15:
            continue
        row = df[(df["Station"] == near) & (df["TS"] == _now_local)]
        if not row.empty:
            r_ = t_obs - float(row["Temperature"].iloc[0])
            if abs(r_) <= 6:  # larger gaps usually mean a bad report, not a real change
                residuals[code] = float(np.clip(r_, -4, 4))
    if residuals:
        first = df["TS"] <= _now_local + pd.Timedelta(hours=6)
        for name_, c in STATIONS.items():
            code = min(residuals, key=lambda k: learner.km(learner.AIRPORTS[k], (c["lat"], c["lon"])))
            dist = learner.km(learner.AIRPORTS[code], (c["lat"], c["lon"]))
            sel = first & (df["Station"] == name_)
            if not sel.any():
                continue
            ahead = (df.loc[sel, "TS"] - _now_local).dt.total_seconds() / 3600
            delta = np.array([learner.nudge(0.0, residuals[code], h, dist) for h in ahead])
            df.loc[sel, "Temperature"] = (df.loc[sel, "Temperature"] + delta).round(1)
            df.loc[sel, "Apparent Temp"] = (df.loc[sel, "Apparent Temp"] + delta).round(1)
            df.loc[sel, "Nudge"] = delta.round(2)
    # (fog is not nudged toward the airport reports: the fog warning comes from the forecast physics alone,
    #  fog_physics.py; the reports only score it afterwards, in calibrate.py)

@st.cache_data(ttl=3600, show_spinner=False)
def ai_sector_bias() -> dict:
    anchors = {
        "العين": (24.40, 55.60), "الساحل الشرقي": (25.12, 56.33), "الجبال الشرقية": (25.40, 56.10),
        "أبوظبي": (24.45, 54.38), "دبي": (25.20, 55.27), "الظفرة": (23.40, 53.50),
    }
    bias = {}
    for sector, (lat, lon) in anchors.items():
        votes = []
        for model in ("ecmwf_ifs", "ecmwf_aifs025_single"):
            try:
                response = om_get(
                    om_url("forecast"),
                    params={"latitude": lat, "longitude": lon, "hourly": "precipitation", "models": model, "forecast_days": 2, "timezone": "Asia/Dubai"},
                    timeout=20,
                )
                response.raise_for_status()
                rain = max(response.json().get("hourly", {}).get("precipitation") or [0])
                votes.append(rain >= 0.4)
            except Exception:
                continue
        if len(votes) == 2:
            bias[sector] = 1.2 if all(votes) else (0.6 if not any(votes) else 1.0)
    return bias

if not df.empty:
    for sector, factor in ai_sector_bias().items():
        mask = df["Sector"] == sector
        df.loc[mask, "Storm Probability"] = (df.loc[mask, "Storm Probability"] * factor).clip(0, 100).round()
# Advanced AI monitoring layer
def smart_monitor(df: pd.DataFrame) -> pd.DataFrame:
    """Today's thunderstorms and rain, scaled down where fewer than two models agree on any hazard.

    Forecast only: airport reports no longer raise or lower these chances (warnings come from the forecast; the
    reports only score it afterwards, in calibrate.py)."""
    if df.empty or "Storm Probability" not in df.columns:
        return df
    today = uae_now.strftime("%a %d")
    today_mask = df["DateOnly"] == today
    if not today_mask.any():
        return df
    agreement = df.loc[today_mask, "Agreement"].max() if "Agreement" in df.columns else 1
    if agreement < 2:
        df.loc[today_mask, "Storm Probability"] = (df.loc[today_mask, "Storm Probability"] * 0.68).clip(0, 100).round()
        df.loc[today_mask, "Drizzle Prob"] = (df.loc[today_mask, "Drizzle Prob"] * 0.75).clip(0, 100).round()
    # stronger decay of rain on the northern sectors (as before on every day without an observed storm)
    north_mask = today_mask & df["Sector"].isin(["الشمال", "رأس الخيمة", "الشارقة وعجمان وأم القيوين"])
    if north_mask.any():
        df.loc[north_mask, "Drizzle Prob"] = (df.loc[north_mask, "Drizzle Prob"] * 0.55).clip(0, 100).round()
    return df

df = smart_monitor(df)

# Western system detection (approaching lows)
def detect_western_system(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    w_data = windy_key_points()
    west = w_data.get("west", {})
    # Low pressure + rising humidity on the west signals an approaching system
    if west.get("pressure", 1015) < 1008 and west.get("rh", 40) > 55:
        west_mask = df["Sector"].isin(["الظفرة", "أبوظبي", "المنطقة الوسطى"])
        df.loc[west_mask, "Drizzle Prob"] = (df.loc[west_mask, "Drizzle Prob"] + 18).clip(0, 90).round()
        df.loc[west_mask, "Storm Probability"] = (df.loc[west_mask, "Storm Probability"] + 12).clip(0, 88).round()
    return df

df = detect_western_system(df)


# More accurate rain layer
def accurate_rain_layer(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or "Drizzle Prob" not in df.columns:
        return df
    # Require model agreement for higher confidence
    if "Agreement" in df.columns:
        low_agree = df["Agreement"] < 2
        df.loc[low_agree, "Drizzle Prob"] = (df.loc[low_agree, "Drizzle Prob"] * 0.7).clip(0, 90).round()
    # Regional adjustment: eastern mountains respond better to moisture
    east = df["Sector"] == "الجبال الشرقية"
    df.loc[east, "Drizzle Prob"] = (df.loc[east, "Drizzle Prob"] * 1.1).clip(0, 90).round()
    # Suppress very low values
    df.loc[df["Drizzle Prob"] < 8, "Drizzle Prob"] = 0
    return df

df = accurate_rain_layer(df)



now_df = df[df["Time"] == timeline_str[0]] if not df.empty else pd.DataFrame()
risk = 0 if now_df.empty else int(np.clip(max(safe_max(now_df["Storm Probability"]), safe_max(now_df["Fog Probability"]), safe_max(now_df["Shamal Index"]) * 0.7, safe_max(now_df["Drizzle Prob"]) * 0.8), 0, 100))
status_ar = "حرج" if risk >= 88 else ("مراقب" if risk >= 55 else "مستقر")
status_en = "Critical" if risk >= 88 else ("Watch" if risk >= 55 else "Stable")
choice = st.radio("Language", ["العربية", "English"], horizontal=True, key="lang_choice", label_visibility="collapsed")
st.session_state.lang = "ar" if choice == "العربية" else "en"
lang = st.session_state.lang
status = status_ar if lang == "ar" else status_en
risk_color = "#DC2626" if risk >= 88 else ("#D97706" if risk >= 55 else "#166534")
side = "rtl" if lang == "ar" else "ltr"
align = "right" if lang == "ar" else "left"
st.markdown(
    f"""
<style>
  html, body, [data-testid="stAppViewContainer"], .stApp, .block-container,
  [data-testid="stVerticalBlock"], .stMarkdown, section, [data-testid="stTabs"],
  [data-testid="stDataFrame"], label, p {{
    direction: {side} !important;
    text-align: {align} !important;
  }}
  /* charts draw their own labels: an inherited rtl direction pushes axis text under the plot.
     Plotly also measures labels in a hidden tester attached to <body>, so target every SVG text. */
  svg text, svg tspan, .js-plotly-tester, .js-plotly-tester *,
  .js-plotly-plot, .js-plotly-plot *, .plot-container, .plot-container *,
  [data-testid="stPlotlyChart"], [data-testid="stPlotlyChart"] * {{
    direction: ltr !important;
    unicode-bidi: normal !important;
    text-align: left !important;
  }}
</style>
""",
    unsafe_allow_html=True,
)

st.markdown(
    f"""
<div class="hero" style="text-align:center;position:relative;background:linear-gradient(135deg,#0f172a 0%,#1e293b 45%,#0c4a6e 100%);">
  <a class="admin-link" href="?p=lab" target="_self" title="{tr('دخول المسؤول', 'Admin sign-in')}">{'🔓 ' + tr('مختبر المسؤول', 'Admin lab') if st.session_state.get('lab_ok') else '🔐 ' + tr('دخول المسؤول', 'Admin sign-in')}</a>
  <div class="logo-wrap" style="display:flex;justify-content:center;">
    <img src="data:image/webp;base64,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" alt="71WM" style="width:300px;height:auto;display:block;margin:0 auto;filter:drop-shadow(0 8px 20px rgba(0,0,0,.45));">
  </div>
    <div class="kicker">71WM · WEATHER MODEL</div>
    <h1>{tr("لوحة القيادة الجوية", "Weather command deck")}</h1>
  <div class="sub">{tr(f"قراءة موحّدة للأمطار الرعدية، الضباب، الكوس، الشمال، والإجهاد الحراري على {len(STATIONS)} محطة.", f"Thunderstorm rain, fog, Al-Kous, shamal and heat stress across {len(STATIONS)} stations.")}</div>
  <span class="pill">{tr("مباشر", "Live")} <span class="pulse"></span> {uae_now.strftime('%H:%M')}</span>
  <span class="pill" style="background:{risk_color};color:#fff;">{tr("التحذيرات", "Warnings")} {risk}% · {status}</span>
  <span class="pill">{tr("النماذج", "Models")} ECMWF · AIFS · GFS · ICON</span>
  {f'<span class="pill" style="background:#d4af37;color:#102a43;">🧠 {tr("مُصحَّح بالتعلم الآلي", "ML-corrected")}</span>' if (not df.empty and "Learned" in df and (df["Learned"] != "").any()) else ""}
  <span class="pill">{tr("دورة", "Cycle")} {cycle}</span>
</div>
""",
    unsafe_allow_html=True,
)
if not ok:
    st.warning(tr(
        "تعذر الاتصال بمصدر البيانات الآن. إن وُجدت قراءة محفوظة ستُعرض، وإلا أعد فتح الصفحة بعد دقائق.",
        "The data source did not answer. A saved reading will be shown if one exists; otherwise reopen the page in a few minutes.",
    ))

c1, c2, c3, c4, c5 = st.columns(5)
cards = [
    (tr("أمطار رعدية", "Thunderstorm rain"), safe_max(now_df["Storm Probability"]) if not now_df.empty else 0, "%"),
    (tr("ضباب", "Fog"), safe_max(now_df["Fog Probability"]) if not now_df.empty else 0, "%"),
    (tr("كوس / رذاذ", "Al-Kous / drizzle"), max(safe_max(now_df["AlKous Prob"]) if not now_df.empty else 0, safe_max(now_df["Drizzle Prob"]) if not now_df.empty else 0), "%"),
    (tr("غبار الشمال", "Shamal dust"), safe_max(now_df["Shamal Index"]) if not now_df.empty else 0, "%"),
    (tr("أقصى إحساس", "Peak feels-like"), safe_max(now_df["Apparent Temp"]) if not now_df.empty else 0, "°C"),
]
for col, (title, value, unit) in zip((c1, c2, c3, c4, c5), cards):
    col.markdown(f"<div class='card'><div class='muted'>{title}</div><b>{value:.0f} {unit}</b></div>", unsafe_allow_html=True)

def hazard_window(frame: pd.DataFrame, column: str, threshold: float, sector: str, lead_slots: int):
    part = frame[frame["Sector"] == sector] if not frame.empty else frame
    if part.empty or column not in part:
        return None
    active_times = []
    for slot in timeline_str:
        slot_df = part[part["Time"] == slot]
        if not slot_df.empty and safe_max(slot_df[column]) >= threshold:
            active_times.append(slot)
    if not active_times:
        return None
    start_index = timeline_str.index(active_times[0])
    if start_index > lead_slots:
        return None
    run = [active_times[0]]
    previous = start_index
    for slot in active_times[1:]:
        current = timeline_str.index(slot)
        if current == previous + 1:
            run.append(slot)
            previous = current
        else:
            break
    # Ensure window has at least 2 hours if only one slot is active
    if len(run) == 1:
        idx = timeline_str.index(run[0])
        if idx + 1 < len(timeline_str):
            run.append(timeline_str[idx + 1])
    peak_slot = max(run, key=lambda slot: safe_max(part[part["Time"] == slot][column]))
    peak_df = part[part["Time"] == peak_slot].sort_values(column, ascending=False)
    stations = peak_df[peak_df[column] >= threshold]["Station"].head(4).tolist()
    if not stations:
        return None
    joiner = "، " if st.session_state.get("lang") != "en" else ", "
    window = part[part["Time"].isin(run)]
    direction = int(safe_max(peak_df["Wind Dir"])) if "Wind Dir" in peak_df else 0
    wind_min = float(window["Wind"].min()) if "Wind" in window else 0
    wind_max = float(window["Wind"].max()) if "Wind" in window else 0
    fog = safe_max(window["Fog Probability"]) if "Fog Probability" in window else 0
    dust = safe_max(window["Shamal Index"]) if "Shamal Index" in window else 0
    rain = safe_max(window["Drizzle Prob"]) if "Drizzle Prob" in window else 0
    storm = safe_max(window["Storm Probability"]) if "Storm Probability" in window else 0
    if fog >= 70:
        vis = 200
    elif fog >= 50:
        vis = 800
    elif storm >= 60:
        vis = 1500
    elif dust >= 60:
        vis = 2000
    elif rain >= 60:
        vis = 3000
    else:
        vis = 8000
    return run[0], run[-1], int(safe_max(peak_df[column])), joiner.join(stations), start_index == 0, direction, wind_min, wind_max, vis


def rain_words(level: int) -> str:
    if level >= 75:
        return tr("غزيرة", "heavy")
    if level >= 60:
        return tr("متوسطة", "moderate")
    return tr("خفيفة", "light")


@st.cache_data(ttl=3600, show_spinner=False)
def sea_points_data() -> Dict[str, Dict[str, list]]:
    """Waves (height, period) and wind over both seas for 48 hours. Language-free so it caches safely."""
    pts = warnings_ai.SEA_POINTS
    lats = ",".join(str(v[2]) for v in pts.values())
    lons = ",".join(str(v[3]) for v in pts.values())
    out: Dict[str, Dict[str, list]] = {}
    try:
        r = om_get(om_url("marine"), {"latitude": lats, "longitude": lons, "hourly": "wave_height,wave_period",
                                      "forecast_days": 2, "timezone": "Asia/Dubai"}, timeout=25)
        r.raise_for_status()
        rows = r.json()
        rows = rows if isinstance(rows, list) else [rows]
        for k, row in zip(pts, rows):
            h = row.get("hourly") or {}
            out[k] = {"time": h.get("time") or [], "wave": h.get("wave_height") or [], "period": h.get("wave_period") or []}
    except Exception:
        return {}
    try:
        r = om_get(om_url("forecast"), {"latitude": lats, "longitude": lons,
                                        "hourly": "wind_speed_10m,wind_gusts_10m,wind_direction_10m",
                                        "forecast_days": 2, "timezone": "Asia/Dubai"}, timeout=25)
        if r.status_code == 200:
            rows = r.json()
            rows = rows if isinstance(rows, list) else [rows]
            for k, row in zip(pts, rows):
                h = row.get("hourly") or {}
                if k in out and h.get("time") == out[k]["time"]:
                    out[k].update({"wind": h.get("wind_speed_10m") or [], "gust": h.get("wind_gusts_10m") or [],
                                   "wind_dir": h.get("wind_direction_10m") or []})
    except Exception:
        pass
    return out


_now_w = pd.Timestamp(uae_now).floor("h")
warn_cards: List[Dict[str, Any]] = []
_withdrawn_w: List[Dict[str, Any]] = []   # warnings left out because their chance is too low (for the register)
if not df.empty:
    try:
        _ts_w = dict(zip(timeline_str, timeline))
        _wdf = df.assign(TS=pd.to_datetime(df["Time"].map(_ts_w))).dropna(subset=["TS"])
        # warnings come from the forecast only (fog: fog_physics.py), never from an airport report; only those whose
        # chance is above warnings_ai.WARN_MIN_CHANCE are issued
        warn_cards = warnings_ai.land_warnings(_wdf, SECTOR_MAP, SECTOR_EN, _now_w, lang,
                                               vis_from_dust=dustlib.visibility_km, withdrawn=_withdrawn_w)
    except Exception as _exc:
        warn_cards, _withdrawn_w = [], []
        if os.getenv("DEBUG_WARN"):
            raise
try:
    warn_cards += warnings_ai.sea_warnings(sea_points_data(), _now_w, lang)
except Exception:
    pass
warn_cards.sort(key=lambda w: (-w["level"], w["start"]))


@st.cache_data(ttl=600, show_spinner=False)
def warn_register(sig: str, now_iso: str) -> Dict[str, Any]:
    """Monthly register: assigns the serial numbers and archives every warning (GitHub branch when a token is set).
    Warnings whose chance fell to the issue line or below come as "withdrawn" and are cancelled in the register."""
    sig_ = json.loads(sig)
    return warn_archive.sync(warn_archive.default_store(), sig_["cards"], pd.Timestamp(now_iso),
                             withdrawn=sig_.get("withdrawn") or [])


try:   # the register is kept in Arabic whatever the visitor's language; numbers match through language-free keys
    _withdrawn: List[Dict[str, Any]] = _withdrawn_w if lang == "ar" else []
    _cards_ar = warn_cards if lang == "ar" else ((warnings_ai.land_warnings(_wdf, SECTOR_MAP, SECTOR_EN, _now_w, "ar",
                                            vis_from_dust=dustlib.visibility_km, withdrawn=_withdrawn)
                  + warnings_ai.sea_warnings(sea_points_data(), _now_w, "ar"))
                 if not df.empty else warnings_ai.sea_warnings(sea_points_data(), _now_w, "ar"))
    _sig = json.dumps({"cards": [{"kind": c["kind"], "level": c["level"], "keys": c.get("keys", []), "areas": c["areas"],
                                  "start": pd.Timestamp(c["start"]).isoformat(), "end": pd.Timestamp(c["end"]).isoformat(),
                                  "details": c["details"]} for c in _cards_ar if c.get("keys")],
                       "withdrawn": [{"kind": x["kind"], "keys": x["keys"], "start": pd.Timestamp(x["start"]).isoformat(),
                                      "end": pd.Timestamp(x["end"]).isoformat(), "chance": x.get("chance"),
                                      "min_chance": x.get("min_chance"), "reason": x.get("reason"),
                                      "vis_km": x.get("vis_km")} for x in _withdrawn]},
                      ensure_ascii=False, sort_keys=True)
    _reg = warn_register(_sig, _now_w.isoformat())
    for c in warn_cards:
        if c.get("keys"):
            c["serial"] = warn_archive.serial_for(c, _reg)
except Exception:
    if os.getenv("DEBUG_WARN"):
        raise
alerts = [warnings_ai.to_text(w, lang) for w in warn_cards]

# Public forecast file (forecast/latest.json on the warnings-archive branch): once per 3-hour slot, written in the
# background from the table above, so it adds no Open-Meteo request and the page never waits for GitHub.
try:
    forecast_feed.maybe_publish(df, base, cycle, STATIONS, warn_archive.default_store,
                                names_ar=STATION_AR, visibility=dustlib.visibility_km)
except Exception:
    if os.getenv("DEBUG_WARN"):
        raise

@st.cache_data(ttl=600, show_spinner=False)
def fetch_nowcast() -> Tuple[bool, Any]:
    points = {"ناهل": (24.616, 55.575), "الفقع": (24.716, 55.620), "العجبان": (24.600, 55.300), "سويحان": (24.466, 55.330), "الشويب": (24.780, 55.800), "مسافي": (25.310, 56.160), "العين": (24.220, 55.760)}
    try:
        response = om_get(
            om_url("forecast"),
            params={
                "latitude": ",".join(str(v[0]) for v in points.values()),
                "longitude": ",".join(str(v[1]) for v in points.values()),
                "current": "precipitation,weather_code,cloud_cover",
                "timezone": "Asia/Dubai",
            },
            timeout=25,
        )
        response.raise_for_status()
        payload = response.json()
        return True, list(zip(points, payload if isinstance(payload, list) else [payload]))
    except Exception as exc:
        return False, str(exc)

now_ok, nowcast = fetch_nowcast()
if now_ok:
    wet = []
    for name, payload in nowcast:
        current = payload.get("current") or {}
        rain = safe_num(current.get("precipitation"), 0)
        code = int(safe_num(current.get("weather_code"), 0))
        if rain >= 0.2 or code in (80, 81, 82, 95, 96, 99, 61, 63, 65):
            wet.append(f"{name} ({rain:.1f} مم)")
    if wet:
        _now_card = {"kind": "now", "icon": "🛰️", "title": tr("تنبيه حدوث", "Occurrence alert"), "level": 1,
                     "areas": wet, "start": _now_w, "end": _now_w + pd.Timedelta(hours=1), "now": True, "observed": True,
                     "period": tr("رُصد في الساعة الأخيرة", "Observed in the last hour"),
                     "details": [tr("مطر أو سحب رعدية فعلية وفق الرصد الآني", "Actual rain or thunder cloud in the current analysis")],
                     "advice": tr("تابع التحديثات وتجنّب الأودية عند اشتداد الهطول.", "Follow updates and keep away from wadis if rain intensifies.")}
        warn_cards.insert(0, _now_card)
        alerts.insert(0, warnings_ai.to_text(_now_card, lang))
badge = len(alerts)
try:
    state_path = "/tmp/71wm_alert_state.txt"
    # Language-independent key: based only on alert count and numeric content
    stable_parts = []
    for a in alerts:
        # extract numbers and key weather words only
        nums = re.findall(r'\d+(?:\.\d+)?', a)
        words = re.findall(r'(ضباب|عواصف|غبار|رياح|أمطار|بحر|Fog|Storm|Dust|Wind|Rain|Sea)', a)
        stable_parts.append("|".join(nums + words))
    current_key = hashlib.md5("\n".join(sorted(stable_parts)).encode()).hexdigest() if stable_parts else "none"
    previous = open(state_path, encoding="utf-8").read() if os.path.exists(state_path) else ""
    if current_key != previous:
        message = "\n".join(alerts) or "انتهى التحذير. لا خطر قائم حالياً."
        headers = {"Title": "71WM warning", "Priority": "high", "Tags": "warning", "Content-Type": "text/plain; charset=utf-8"}
        token = os.getenv("NTFY_TOKEN", "")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        requests.post(
            f"https://ntfy.sh/{os.getenv('NTFY_TOPIC', '71wm-alkindi-uae')}",
            data=message.encode("utf-8"),
            headers=headers,
            timeout=8,
        )
        alexa_token = os.getenv("ALEXA_TOKEN", "")
        alexa_devices = [item.strip() for item in os.getenv("ALEXA_DEVICE", "").split(",") if item.strip()]
        extra = os.getenv("ALEXA_DEVICE_2", "").strip()
        if extra:
            alexa_devices.append(extra)
        for alexa_device in alexa_devices:
            if alexa_token and alexa_device:
                requests.post(
                    "https://api-v3.voicemonkey.io/announce",
                    json={"token": alexa_token, "device": alexa_device, "speech": message},
                    timeout=8,
                )
        open(state_path, "w", encoding="utf-8").write(current_key)
except Exception:
    pass

# each page's summary, used by «اسأل 71wm» and the tutor; kept for the whole visit
AI_CTX: Dict[str, str] = st.session_state.setdefault("ai_ctx_store", {})
try:   # the forecast summary is cheap and always useful, so it is built whatever page is open
    _ts_of = dict(zip(timeline_str, timeline))
    _fdf0 = df.assign(TS=pd.to_datetime(df["Time"].map(_ts_of))).dropna(subset=["TS"])
    _fdf0["Station"] = _fdf0["Station"].map(station_label)
    _ai0 = forecast_ai.brief(_fdf0, pd.Timestamp(uae_now).floor("h"), lang)
    AI_CTX["forecast"] = _ai0["headline"] + "\n" + "\n".join(_ai0["bullets"])
except Exception:
    pass


def lab_passwords() -> List[str]:
    raw = os.getenv("LAB_PASSWORDS", "") + "," + os.getenv("LAB_PASSWORD", "")
    return [x.strip() for x in raw.split(",") if x.strip()]


def lab_gate() -> bool:
    """The AI lab holds private statistics: only holders of a password set on the server may open it."""
    if st.session_state.get("lab_ok"):
        c1_, c2_ = st.columns([5, 1])
        if c2_.button(tr("🔒 خروج", "🔒 Sign out"), key="lab_logout", use_container_width=True):
            st.session_state["lab_ok"] = False
            st.query_params.clear()
            st.rerun()
        return True
    st.markdown(f"<div style='max-width:460px;margin:30px auto 10px;text-align:center;background:linear-gradient(135deg,#0f172a,#1e1b4b);color:#fff;border-radius:22px;padding:26px 22px;box-shadow:0 16px 40px rgba(2,6,23,.3)'>"
                f"<div style='font-size:40px'>🔒</div><div style='font-size:22px;font-weight:900;color:#fff'>{tr('مختبر الذكاء الاصطناعي', 'AI lab')}</div>"
                f"<div style='opacity:.8;margin-top:6px;color:#e2e8f0'>{tr('منطقة خاصة بإحصائيات المشرف ومن يصرّح له.', 'Private statistics for the site owner and authorised people.')}</div></div>",
                unsafe_allow_html=True)
    keys_ = lab_passwords()
    if not keys_:
        st.info(tr("لم تُضبط كلمة مرور بعد: أضف المتغير LAB_PASSWORD في إعدادات الخادم (Render ← Environment).",
                   "No password is set yet: add LAB_PASSWORD in the server settings (Render → Environment)."))
        return False
    wait_ = st.session_state.get("lab_wait_until", 0.0) - time.time()
    if wait_ > 0:
        st.warning(tr(f"محاولات كثيرة. حاول بعد {int(wait_) + 1} ثانية.", f"Too many attempts. Try again in {int(wait_) + 1} s."))
        return False
    _, mid_, _ = st.columns([1, 2, 1])
    with mid_:
        with st.form("lab_login"):
            pw_ = st.text_input(tr("كلمة المرور", "Password"), type="password")
            go_ = st.form_submit_button(tr("دخول", "Enter"), use_container_width=True)
    if go_:
        if any(hmac.compare_digest(pw_.encode(), k_.encode()) for k_ in keys_):
            st.session_state["lab_ok"] = True
            st.session_state["lab_tries"] = 0
            st.rerun()
        n_ = st.session_state.get("lab_tries", 0) + 1
        st.session_state["lab_tries"] = n_
        if n_ >= 5:
            st.session_state["lab_wait_until"] = time.time() + 300
            st.session_state["lab_tries"] = 0
        st.error(tr("كلمة المرور غير صحيحة.", "Wrong password."))
    return False


def nav_bar(key: str, items: List[Tuple[str, str]], default: str) -> str:
    """Tab-like page selector. Unlike st.tabs, only the chosen page is built and sent to the browser."""
    keys_ = [k for k, _ in items]
    labels_ = dict(items)
    if st.session_state.get(key) not in keys_:
        st.session_state[key] = default if default in keys_ else keys_[0]
    return st.radio("nav", keys_, format_func=lambda k: labels_[k], horizontal=True, key=key, label_visibility="collapsed")


st.markdown("""<style>
.st-key-nav_page div[role=radiogroup], .st-key-nav_culture div[role=radiogroup], .st-key-nav_lab div[role=radiogroup]{
 gap:6px;flex-wrap:wrap;background:rgba(255,255,255,.7);border:1px solid rgba(15,23,42,.08);border-radius:16px;padding:6px;margin-bottom:10px}
.st-key-nav_page label, .st-key-nav_culture label, .st-key-nav_lab label{
 border-radius:12px;padding:7px 14px !important;margin:0 !important;cursor:pointer;transition:background .2s}
.st-key-nav_page label:hover, .st-key-nav_culture label:hover, .st-key-nav_lab label:hover{background:rgba(14,165,233,.10)}
.st-key-nav_page label:has(input:checked), .st-key-nav_culture label:has(input:checked), .st-key-nav_lab label:has(input:checked){
 background:linear-gradient(135deg,#0f172a,#0c4a6e);box-shadow:0 6px 14px rgba(12,74,110,.25)}
.st-key-nav_page label:has(input:checked) p, .st-key-nav_culture label:has(input:checked) p, .st-key-nav_lab label:has(input:checked) p{color:#fff !important;font-weight:800}
.st-key-nav_page label > div:first-child, .st-key-nav_culture label > div:first-child, .st-key-nav_lab label > div:first-child{display:none}
</style>""", unsafe_allow_html=True)

_PAGES = [("control", tr("🎛️ لوحة التحكم", "🎛️ Control")), ("forecast", tr("🗺️ التنبؤ", "🗺️ Forecast")),
          ("stations", tr("📡 المحطات", "📡 Stations")), ("bulletin", tr("📰 النشرة الجوية", "📰 Bulletin")),
          ("dust", tr("🌪️ الغبار", "🌪️ Dust")), ("enso", tr("🌊 النينيو", "🌊 ENSO")),
          ("culture", tr("📚 بوابة الثقافة", "📚 Culture Portal"))]
_qp_page = st.query_params.get("p", "")
if st.session_state.get("lab_ok") or _qp_page == "lab":     # hidden from visitors; reachable at ?p=lab
    _PAGES.insert(6, ("lab", tr("🔒 مختبر الذكاء الاصطناعي", "🔒 AI lab")))
_PAGE = nav_bar("nav_page", _PAGES, _qp_page or "control")
if _qp_page != _PAGE:
    st.query_params["p"] = _PAGE


def density(frame: pd.DataFrame, z: str, lat=24.4, lon=54.6, zoom=5.5, title=""):
    if frame.empty:
        fig = go.Figure()
        fig.update_layout(title=title or "لا بيانات", height=420, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(size=16))
        return fig
    fig = px.density_mapbox(
        frame, lat="Latitude", lon="Longitude", z=z, radius=75,
        center=dict(lat=lat, lon=lon), zoom=zoom,
        mapbox_style="open-street-map", range_color=[0, 100], opacity=0.72, title=title,
    )
    fig.update_layout(
        margin=dict(l=0, r=0, t=46, b=0), height=480,
        paper_bgcolor="rgba(0,0,0,0)", font=dict(size=16, color="#e7eef8"),
        title_font_size=20,
    )
    return fig


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_wave_points() -> pd.DataFrame:
    points = {
        "أبوظبي قرب الساحل": (24.50, 54.35), "عرض الخليج العربي": (25.20, 53.40),
        "دبي البحرية": (25.20, 55.05), "رأس الخيمة": (25.90, 55.90),
        "الفجيرة قرب الساحل": (25.15, 56.45), "عمق بحر عُمان": (25.00, 57.20),
        "خورفكان": (25.35, 56.45), "كلباء": (25.00, 56.45),
    }
    try:
        response = om_get(
            om_url("marine"),
            params={
                "latitude": ",".join(str(v[0]) for v in points.values()),
                "longitude": ",".join(str(v[1]) for v in points.values()),
                "hourly": "wave_height",
                "forecast_days": 2,
                "timezone": "Asia/Dubai",
            },
            timeout=25,
        )
        response.raise_for_status()
        payload = response.json()
        rows = payload if isinstance(payload, list) else [payload]
    except Exception:
        return pd.DataFrame()
    out = []
    for (name, (lat, lon)), row in zip(points.items(), rows):
        heights = (row.get("hourly") or {}).get("wave_height") or []
        peak = max((safe_num(h, 0) for h in heights[:24]), default=0)
        out.append({"Station": name, "Latitude": lat, "Longitude": lon, "Wave": max(peak, 0.2), "الارتفاع": f"{max(1, round(peak * 3.28084))} ft", "الارتفاع_عربي": f"{max(1, round(peak * 3.28084))} قدم"})
    return pd.DataFrame(out)


@st.cache_data(ttl=3600, show_spinner=False)
def load_landmark_photos() -> Dict[str, Dict]:
    """Optional real photos for the Living Sky: landmarks/<city>.jpg (+ optional <city>_mask.png, credits.json)."""
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks")
    out: Dict[str, Dict] = {}
    if not os.path.isdir(folder):
        return out
    try:
        with open(os.path.join(folder, "credits.json"), encoding="utf-8") as fh:
            credits = json.load(fh)
    except Exception:
        credits = {}
    for key, *_ in dashboard_ai.CITIES:
        for ext, mime in ((".jpg", "jpeg"), (".jpeg", "jpeg"), (".png", "png"), (".webp", "webp")):
            path = os.path.join(folder, key + ext)
            if os.path.isfile(path) and os.path.getsize(path) <= 3_000_000:
                with open(path, "rb") as fh:
                    item = {"src": f"data:image/{mime};base64," + base64.b64encode(fh.read()).decode(), "credit": credits.get(key, "")}
                mpath = os.path.join(folder, key + "_mask.png")
                if os.path.isfile(mpath):
                    with open(mpath, "rb") as fh:
                        item["mask"] = "data:image/png;base64," + base64.b64encode(fh.read()).decode()
                out[key] = item
                break
    return out


# ---------------------------------------------------------------------------
# The visitor's own position (here_weather.py): the site's models computed at that exact point, and the sky
# "now" from the satellite. Nothing here is cached across visitors or kept in om_guard's memory (keep=False):
# the answer is held only in the visitor's own session, for HERE_TTL_S.
# ---------------------------------------------------------------------------
HERE_TTL_S = 1800
HERE_BUDGET_SHARE = 0.8      # on the free Open-Meteo plan, the point lookups stop once 80 % of the daily limit is used


def here_budget_ok() -> bool:
    if OM_KEY:
        return True
    u = om_guard.usage()
    return not u.get("paused") and float((u.get("today") or {}).get("weight", 0)) < HERE_BUDGET_SHARE * u["daily_limit"]


def here_point_forecast(lat: float, lon: float, kind: str, near: str, hours: int = 7) -> Optional[Dict[str, Any]]:
    """ECMWF, GFS and ICON at the exact point, through the same steps as every station: learned bias removed,
    terrain physics (own fingerprint from the elevation grid), learned blend. Lists for `hours` hours from now."""
    global _CAMS_RUN, _SST_RUN
    models = ("ecmwf_ifs", "gfs_seamless", "icon_seamless")
    hourly_vars = ("temperature_2m,apparent_temperature,relative_humidity_2m,cape,winddirection_10m,windspeed_10m,"
                   "windgusts_10m,relative_humidity_850hPa,relative_humidity_700hPa,relative_humidity_500hPa,"
                   "temperature_850hPa,temperature_500hPa,cloudcover_low,precipitation_probability,visibility,"
                   "dew_point_2m,precipitation,lifted_index,convective_inhibition,boundary_layer_height,"
                   "total_column_integrated_water_vapour,windspeed_925hPa,winddirection_925hPa,windspeed_850hPa,"
                   "winddirection_850hPa,windspeed_700hPa,winddirection_700hPa,relative_humidity_925hPa,cloudcover_mid,"
                   "soil_moisture_0_to_1cm,temperature_925hPa,temperature_700hPa")
    per_model: Dict[str, Dict] = {}
    for model in models:
        try:
            r = om_get_point(om_url("forecast"), {"latitude": lat, "longitude": lon, "hourly": hourly_vars,
                                                  "models": model, "forecast_days": 2, "timezone": "Asia/Dubai"})
            if r.status_code == 200 and "hourly" in (data := r.json()):
                per_model[model] = data["hourly"]
        except Exception:
            continue
    if not per_model:
        return None
    _CAMS_RUN = fetch_station_cams()
    _SST_RUN = sea_temperatures()
    LEARNED = trained_learner()
    fp = terrain_ai.fingerprint("here", lat, lon, kind, None, terrain_dem())
    coords = {"lat": lat, "lon": lon, "type": kind}
    times = [base + timedelta(hours=i) for i in range(hours)]

    def corr_for(var: str, t_local: datetime):
        lead = 1 if t_local <= base else min(3, 1 + int((t_local - base).total_seconds() // 86400))
        return learner.correction(LEARNED, var, lead, lat, lon, (t_local.hour - 4) % 24) if LEARNED else None

    def corrected(hourly: Dict, model_name: str) -> Dict:
        """This model's learned bias removed before the weather rules run (as build_frame does per station)."""
        if not LEARNED:
            return hourly
        n = len(hourly.get("time") or [])

        def arr(k):
            vals = hourly.get(k) or [None] * n
            return np.array([np.nan if v is None else float(v) for v in vals], dtype=float)

        T, APP, RH, W, G, TD = (arr(k) for k in ("temperature_2m", "apparent_temperature", "relative_humidity_2m",
                                                  "windspeed_10m", "windgusts_10m", "dew_point_2m"))
        TD = np.where(np.isnan(TD), learner.dew_from(T, RH), TD)
        bT, bD, bW = np.zeros(n), np.zeros(n), np.zeros(n)
        for i, t_ in enumerate(hourly.get("time") or []):
            tl = datetime.fromisoformat(t_).replace(tzinfo=None)
            if tl < base or tl > times[-1]:
                continue                                   # only the hours the card shows
            for var, b in (("temp", bT), ("dew", bD), ("wind", bW)):
                c_ = corr_for(var, tl)
                b[i] = c_["bias"].get(model_name, 0.0) if c_ else 0.0
        T2, TD2 = T - bT, np.minimum(TD - bD, T - bT)
        W2 = np.maximum(W - bW, 0.0)
        G2 = np.where(W > 0.5, G * W2 / np.maximum(W, 0.5), G)
        h = dict(hourly)
        for k, v in (("temperature_2m", T2), ("apparent_temperature", APP - bT), ("dew_point_2m", TD2),
                     ("relative_humidity_2m", learner.rh_from(T2, TD2)), ("windspeed_10m", W2), ("windgusts_10m", G2)):
            h[k] = [None if np.isnan(x) else float(x) for x in v]
        return h

    per_time: Dict[datetime, List[Dict]] = {t: [] for t in times}
    for model, raw in per_model.items():
        hourly = corrected(raw, model)
        api_times = [datetime.fromisoformat(t).replace(tzinfo=None) for t in hourly.get("time") or []]
        if not api_times:
            continue
        for t in times:
            p = compute_probs(hourly, api_times, "here", coords, t, fp=fp, cams_name=near)
            p["model"] = model
            per_time[t].append(p)
    out = {k: [] for k in ("t", "f", "w", "g", "d", "h", "storm", "rain", "fog", "dust", "kous")}
    for t in times:
        probs = per_time[t]
        if not probs:
            for k in out:
                out[k].append(None)
            continue
        avg = lambda k: sum(p_[k] for p_ in probs) / len(probs)
        ec = [p_["storm"] for p_ in probs if "ecmwf" in p_["model"]]
        ic = [p_["drizzle"] for p_ in probs if "icon" in p_["model"]]
        temp, wind = avg("temp"), avg("wind")
        if LEARNED:
            ct, cw = corr_for("temp", t), corr_for("wind", t)
            tb = learner.blend_values({p_["model"]: p_["temp"] for p_ in probs}, {**ct, "bias": {}} if ct else None)
            wb = learner.blend_values({p_["model"]: p_["wind"] for p_ in probs}, {**cw, "bias": {}} if cw else None)
            temp = tb if tb is not None else temp
            wind = max(0.0, wb) if wb is not None else wind
        out["t"].append(round(temp, 1))
        out["f"].append(round(avg("app") + (temp - avg("temp")), 1))
        out["w"].append(round(wind))
        out["g"].append(round(avg("gust") * (wind / avg("wind")) if avg("wind") > 0.5 else avg("gust")))
        out["d"].append(round((math.degrees(math.atan2(sum(math.sin(math.radians(p_["wind_dir"])) for p_ in probs),
                                                       sum(math.cos(math.radians(p_["wind_dir"])) for p_ in probs))) + 360) % 360))
        out["h"].append(round(avg("rh")))
        out["storm"].append(round(sum(ec) / len(ec) if ec else avg("storm")))
        out["rain"].append(round(sum(ic) / len(ic) if ic else avg("drizzle")))
        out["fog"].append(round(avg("fog")))
        out["dust"].append(round(avg("shamal")))
        out["kous"].append(round(avg("alkous")))
    out["times"] = [t.strftime("%H:00") for t in times]
    out["iso"] = [t.strftime("%Y-%m-%dT%H:00:00") for t in times]
    out["models"] = len(per_model)
    out["elev"] = round(float(fp.get("elev", 0) or 0)) if fp.get("source") == "dem" else None
    return out


def here_satellite(lat: float, lon: float) -> Optional[Dict[str, Any]]:
    """Sun reaching the ground at the point in the last hour, from geostationary satellites (Open-Meteo satellite
    radiation: Meteosat over the Indian Ocean / MTG). Only by day; None at night or when not available."""
    try:
        r = om_get_point("https://satellite-api.open-meteo.com/v1/archive",
                         {"latitude": lat, "longitude": lon, "hourly": "shortwave_radiation,diffuse_radiation",
                          "models": "satellite_radiation_seamless", "past_days": 1, "forecast_days": 1,
                          "timezone": "Asia/Dubai"}, free=True)
        if r.status_code != 200:
            return None
        return here_weather.satellite_now(r.json(), lat, lon, pd.Timestamp(uae_now))
    except Exception:
        return None


def om_get_point(url: str, params: Dict[str, Any], free: bool = False, timeout: int = 20):
    """Open-Meteo for the visitor's point: counted by om_guard, never kept in its memory."""
    return om_guard.get(url, params if free else om_params(params), timeout=timeout, keep=False)


def here_data(lat: float, lon: float, kind: str, near: str) -> Dict[str, Any]:
    """Point forecast + satellite, held in the visitor's session for HERE_TTL_S (same place, same hour)."""
    key = (round(lat, 2), round(lon, 2), base.strftime("%Y%m%d%H"))
    held = st.session_state.get("_here_data")
    if held and held.get("key") == key and time.time() - held.get("at", 0) < HERE_TTL_S:
        return held["data"]
    data = {"point": None, "sat": None}
    if here_budget_ok():
        data = {"point": here_point_forecast(lat, lon, kind, near), "sat": here_satellite(lat, lon)}
    st.session_state["_here_data"] = {"key": key, "at": time.time(), "data": data}
    return data


if _PAGE == "control":
    from html import escape as _e1
    _ar1 = lang == "ar"
    _dir1 = "rtl" if _ar1 else "ltr"
    _al1 = "right" if _ar1 else "left"
    _now1 = pd.Timestamp(uae_now).floor("h")
    _sea_df = fetch_wave_points()
    _wave_max = float(_sea_df["Wave"].max()) if not _sea_df.empty else None
    _dec = dashboard_ai.decisions(df, _now1, lang, station_label, _wave_max) if not df.empty else []
    _score, _score_col = dashboard_ai.overall_score(_dec)
    _nat = dashboard_ai.national_now(df, _now1, station_label) if not df.empty else {}
    try:
        _brief = forecast_ai.brief(df, _now1, lang) if not df.empty else None
    except Exception:
        _brief = None

    # ---------------- warnings + extended situation ----------------
    st.markdown(f"""<style>
.cc-alert{{direction:{_dir1};text-align:{_al1};border-radius:20px;padding:14px 18px;margin:6px 0 14px;position:relative;overflow:hidden}}
.cc-alert.red{{background:linear-gradient(120deg,#450a0a,#7f1d1d 60%,#991b1b);border:1px solid #fca5a5;box-shadow:0 14px 34px rgba(127,29,29,.35)}}
.cc-alert.ok{{background:linear-gradient(120deg,#ecfdf5,#f0fdf4);border:1px solid #86efac;padding:10px 16px}}
.cc-alert.amber{{background:linear-gradient(120deg,#422006,#713f12 60%,#854d0e);border:1px solid #fcd34d;box-shadow:0 14px 34px rgba(113,63,18,.3)}}
.cc-alert.amber *{{color:#fff !important}}
.wn-card{{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.16);border-inline-start:5px solid var(--lv);border-radius:14px;padding:10px 14px;margin-top:10px}}
.wn-card *{{color:#fff !important}}
.wn-hd{{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:16.5px}}
.wn-ic{{font-size:20px}}
.wn-lv{{background:var(--lv);border-radius:999px;padding:2px 10px;font-size:12.5px;font-weight:900}}
.wn-now{{background:rgba(255,255,255,.18);border-radius:999px;padding:2px 10px;font-size:12px;font-weight:800}}
.wn-row{{font-size:14.5px;margin-top:6px;line-height:1.7}}
.wn-row span{{display:inline-block;min-width:64px;opacity:.75;font-weight:800;margin-inline-end:6px}}
.wn-dt{{margin:6px 0 4px;padding-inline-start:20px;font-size:14.5px;line-height:1.8}}
.wn-adv{{font-size:13.5px;opacity:.9;border-top:1px dashed rgba(255,255,255,.25);padding-top:6px;margin-top:4px}}
.cc-alert.sit{{background:linear-gradient(120deg,#1e1b4b,#312e81 70%,#1e3a8a);border:1px solid #a5b4fc;box-shadow:0 14px 34px rgba(49,46,129,.3)}}
.cc-alert .hd{{display:flex;align-items:center;gap:10px;font-weight:900;font-size:18px}}
.cc-alert.red *, .cc-alert.sit *{{color:#fff !important}}
.cc-alert.ok *{{color:#14532d !important;font-weight:700}}
.cc-alert p{{margin:8px 0 0;font-size:16.5px;line-height:1.7}}
.cc-alert .nt{{font-size:13px;opacity:.75;margin-top:8px}}
.cc-ping{{width:12px;height:12px;border-radius:50%;background:#fecaca;animation:ccPing 1.4s infinite}}
.cc-alert.ok .cc-ping{{background:#22c55e;animation:ccPingG 1.8s infinite}}
@keyframes ccPing{{0%{{box-shadow:0 0 0 0 rgba(254,202,202,.9)}}100%{{box-shadow:0 0 0 14px rgba(254,202,202,0)}}}}
@keyframes ccPingG{{0%{{box-shadow:0 0 0 0 rgba(34,197,94,.7)}}100%{{box-shadow:0 0 0 12px rgba(34,197,94,0)}}}}
.cc-alert.red:after{{content:'';position:absolute;inset:0;background:linear-gradient(100deg,transparent 30%,rgba(255,255,255,.08) 50%,transparent 70%);animation:ccShine 3.5s infinite}}
@keyframes ccShine{{from{{transform:translateX(-100%)}}to{{transform:translateX(100%)}}}}
</style>""", unsafe_allow_html=True)
    if alerts:
        _box = "red" if max(w_["level"] for w_ in warn_cards) >= 2 else "amber"
        st.markdown(f"<div class='cc-alert {_box}'><div class='hd'><span class='cc-ping'></span>⚠️ {tr('التحذيرات النشطة', 'Active warnings')} "
                    f"<span style='margin-inline-start:auto;font-size:13px;background:rgba(255,255,255,.15);padding:3px 10px;border-radius:99px'>{len(alerts)}</span></div>"
                    + "".join(warnings_ai.card_html(w_, lang) for w_ in warn_cards) + "</div>", unsafe_allow_html=True)
    else:
        st.markdown(f"<div class='cc-alert ok'><div class='hd' style='font-size:15px'><span class='cc-ping'></span>"
                    f"{tr('لا تحذيرات ضمن مهلة النشر (12 ساعة للبحر، و6 ساعات للغبار والرياح والمطر، و3 ساعات للعواصف والضباب).', 'No warnings inside the lead window (12 h for sea; 6 h for dust, wind and rain; 3 h for storms and fog).')}</div></div>",
                    unsafe_allow_html=True)

    # ---------------- weather where the visitor is: now + next 6 hours (here_weather.py) ----------------
    # The browser asks for the phone's position only after a tap (or by itself when the visitor allowed it before);
    # it arrives rounded to about 1 km and stays in this session only: never logged, shared-cached, stored or put in
    # the URL. The models are computed at that exact point and the sky now comes from the satellite.
    if not df.empty:
        _geo = here_weather.locate(lang)
        _pos = here_weather.valid_position(_geo)
        if _pos is not None and not here_weather.in_uae(*_pos):
            st.info(tr("موقعك خارج نطاق تنبؤات 71WM (دولة الإمارات العربية المتحدة).",
                       "Your location is outside 71WM's forecast area (the UAE)."))
        elif _pos is not None:
            _near, _near_km = here_weather._nearest_station(df, *_pos)
            _kind = (STATIONS.get(_near) or {}).get("type", "Inland") if _near else "Inland"
            _hd = here_data(_pos[0], _pos[1], _kind, _near or "") if _near and _near_km <= here_weather.MAX_KM else {}
            _hp = here_weather.point_payload(df, _now1, _pos[0], _pos[1], lang, station_label, obs=fetch_metar_now(),
                                             stations=STATIONS, point=_hd.get("point"), sat=_hd.get("sat"))
            if _hp:
                _hsec = here_weather.warning_sector(_pos[0], _pos[1], SECTOR_MAP, STATIONS)
                st.markdown(here_weather.card_html(_hp, here_weather.matching_warnings(warn_cards, _hsec, _hp.get("type") == "Coast"),
                                                   _hsec, lang, SECTOR_EN), unsafe_allow_html=True)
            else:
                st.info(tr("لا توجد نقطة تنبؤ لـ 71WM قريبة من موقعك.", "No 71WM forecast point is near your location."))

    if not df.empty and "Storm Probability" in df.columns:
        long_window = df[df["Time"].isin(timeline_str[:48])]
        storm_max = safe_max(long_window["Storm Probability"])
        shamal_max = safe_max(long_window["Shamal Index"])
        rain_max = safe_max(long_window["Drizzle Prob"])
        fog_max = safe_max(long_window["Fog Probability"])
        strong = max(storm_max, shamal_max, rain_max, fog_max) >= 70
        persistent = long_window[["Storm Probability", "Shamal Index", "Drizzle Prob", "Fog Probability"]].max(axis=1).mean() >= 35
        if strong and persistent and "Region" in long_window:
            hazards = [
                ("Storm Probability", tr("أمطار رعدية", "thundery rain")),
                ("Drizzle Prob", tr("أمطار", "rain")),
                ("Fog Probability", tr("ضباب", "fog")),
                ("Shamal Index", tr("رياح نشطة مثيرة للغبار", "fresh winds raising dust")),
            ]
            parts = []
            for col, label in hazards:
                hits = long_window[long_window[col] >= 55]
                if hits.empty:
                    continue
                regions = sorted(set(hits["Region"]), key=bulletin.ORDER.index)
                first = hits["Time"].iloc[0] if lang == "en" else hits["Time"].iloc[0].replace(
                    hits["Time"].iloc[0].split()[0], DAYS_AR.get(hits["Time"].iloc[0].split()[0], ""), 1)
                parts.append(tr(
                    f"{label} على {bulletin.places(regions, 'ar')} (حتى {safe_max(hits[col]):.0f}٪، تبدأ نحو {first})",
                    f"{label} over {bulletin.places(regions, 'en')} (up to {safe_max(hits[col]):.0f}%, from about {first})",
                ))
            if parts:
                body = tr("تشير النماذج إلى حالة جوية لافتة خلال الساعات الثماني والأربعين القادمة: " + "؛ ".join(parts) + ".",
                          "Models point to a notable weather situation over the next 48 hours: " + "; ".join(parts) + ".")
                st.markdown(f"<div class='cc-alert sit'><div class='hd'>🛰️ {tr('تقرير حالة جوية', 'Weather situation report')}</div>"
                            f"<p>{body}</p><div class='nt'>{tr('تقدير آلي من 71WM. التحذيرات الرسمية يصدرها المركز الوطني للأرصاد.', 'Automated 71WM estimate. Official warnings are issued by the National Center of Meteorology.')}</div></div>",
                            unsafe_allow_html=True)

    # ---------------- living sky (cinematic, data-driven hero) ----------------
    _cities = dashboard_ai.city_payload(df, _now1, lang, station_label, obs=fetch_metar_now()) if not df.empty else {"cities": []}
    head = _brief["headline"] if _brief else ""
    if _cities["cities"]:
        components.html(home_views.living_sky(_cities, lang, _score, head, photos=load_landmark_photos()), height=660)
    else:
        st.warning(tr("بيانات التنبؤ غير متاحة الآن.", "Forecast data is unavailable right now."))

    # national pulse strip + AI five-day read
    if _nat:
        stats = [
            ("🔥", tr("أعلى حرارة الآن", "Highest now"), f"{_nat['tmax']:.0f}°", _nat["tmax_at"]),
            ("❄️", tr("أدنى حرارة الآن", "Lowest now"), f"{_nat['tmin']:.0f}°", _nat["tmin_at"]),
            ("💨", tr("أقوى هبة", "Strongest gust"), f"{_nat['gust']:.0f} {tr('كم/س', 'km/h')}", _nat["gust_at"]),
            ("💧", tr("متوسط الرطوبة", "Mean humidity"), f"{_nat['hum']:.0f}%" if not math.isnan(_nat["hum"]) else "—", ""),
            ("📡", tr("نقاط التنبؤ", "Forecast points"), str(_nat["stations"]), tr("على كامل الدولة", "nationwide")),
            ("🧠", tr("نماذج مدمجة", "Blended models"), str(_nat["models"]), tr(f"تعلم آلي {_nat['learned']:.0f}٪", f"ML {_nat['learned']:.0f}%")),
        ]
        bul = (_brief["bullets"][:3] if _brief else [])
        conf_lv = _brief["conf_level"] if _brief else 0
        st.markdown(f"""<style>
.np{{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;direction:{_dir1};text-align:{_al1};margin:14px 0 10px}}
@media(max-width:1000px){{.np{{grid-template-columns:repeat(3,1fr)}}}}@media(max-width:600px){{.np{{grid-template-columns:repeat(2,1fr)}}}}
.npc{{background:#fff;border:1px solid #e2e8f0;border-radius:18px;padding:10px 12px;box-shadow:0 8px 20px rgba(15,23,42,.05);animation:dcIn .6s ease both}}
.npc .i{{font-size:20px}}.npc .k{{font-size:12px;color:#64748b !important;font-weight:700}}.npc .v{{font-size:22px;font-weight:900;color:#0f172a !important}}
.npc .s{{font-size:11.5px;color:#0284c7 !important;font-weight:700}}
.ab{{direction:{_dir1};text-align:{_al1};background:linear-gradient(120deg,#0f172a,#1e1b4b);border-radius:22px;padding:16px 20px;margin-bottom:12px;
 box-shadow:0 16px 36px rgba(15,23,42,.25);position:relative;overflow:hidden}}
.ab:before{{content:'';position:absolute;width:300px;height:300px;border-radius:50%;top:-150px;{'left' if _ar1 else 'right'}:-80px;
 background:conic-gradient(#22d3ee,#a855f7,#22d3ee);filter:blur(70px);opacity:.35;animation:abR 10s linear infinite}}
@keyframes abR{{to{{transform:rotate(360deg)}}}}
.ab *{{color:#e2e8f0 !important;position:relative}}.ab .t{{font-size:13px;font-weight:800;color:#a5b4fc !important}}
.ab .h{{font-size:18px;font-weight:900;margin:4px 0 6px;color:#fff !important}}.ab li{{font-size:14.5px;line-height:1.75;margin:3px 0}}
.ab .cf{{font-size:12.5px;color:#94a3b8 !important;margin-top:6px}}
@keyframes dcIn{{from{{opacity:0;transform:translateY(14px)}}to{{opacity:1;transform:none}}}}
</style><div class='np'>""" + "".join(
            f"<div class='npc' style='animation-delay:{i * .06:.2f}s'><span class='i'>{ic}</span><div class='k'>{_e1(k_)}</div>"
            f"<div class='v'><bdi>{_e1(v_)}</bdi></div><div class='s'>{_e1(sub_)}</div></div>" for i, (ic, k_, v_, sub_) in enumerate(stats))
            + "</div>" + (f"<div class='ab'><div class='t'>🧠 {tr('قراءة الذكاء الاصطناعي للأيام الخمسة', 'AI read of the next five days')}</div>"
                          f"<div class='h'>{_e1(head)}</div><ul style='margin:0;padding-inline-start:1.2rem'>"
                          + "".join(f"<li>{_e1(b_)}</li>" for b_ in bul)
                          + f"</ul><div class='cf'>{tr('ثقة التنبؤ', 'Forecast confidence')}: {_e1(_brief['conf_label'])} "
                          + "●" * (conf_lv + 1) + "○" * (2 - conf_lv) + "</div></div>" if _brief else ""),
            unsafe_allow_html=True)

    # ---------------- decision cards ----------------
    if _dec:
        st.markdown(f"<div class='sec-title'>🎯 {tr('ماذا يعني الطقس لك خلال 12 ساعة؟', 'What does the weather mean for you in the next 12 hours?')}</div>"
                    f"<div class='sec-sub'>{tr('يحوّل الذكاء الاصطناعي أرقام النماذج إلى قرارات يومية مباشرة.', 'The AI turns model numbers into direct everyday decisions.')}</div>",
                    unsafe_allow_html=True)
        cards = []
        for i, d_ in enumerate(_dec):
            lv_ar, lv_en, col = dashboard_ai.LEVELS[d_["level"]]
            pct = max(6, min(100, d_["score"]))
            cards.append(
                f"<div class='dc' style='animation-delay:{i * .08:.2f}s;--c:{col}'>"
                f"<div class='dh'><span class='di'>{d_['icon']}</span><b>{_e1(d_['title'])}</b></div>"
                f"<div class='lv'><i></i>{lv_ar if _ar1 else lv_en}</div>"
                f"<div class='gb'><div style='width:{pct:.0f}%'></div></div>"
                f"<div class='dt'>{_e1(d_['text'])}</div></div>")
        st.markdown(f"""<style>
.dcg{{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;direction:{_dir1};text-align:{_al1};margin-bottom:10px}}
@media(max-width:1100px){{.dcg{{grid-template-columns:repeat(2,1fr)}}}}@media(max-width:640px){{.dcg{{grid-template-columns:1fr}}}}
.dc{{position:relative;background:#fff;border:1px solid #e2e8f0;border-radius:20px;padding:14px;overflow:hidden;
 box-shadow:0 10px 26px rgba(15,23,42,.07);animation:dcIn .6s ease both;transition:transform .25s,box-shadow .25s}}
.dc:before{{content:'';position:absolute;inset:0 0 auto 0;height:4px;background:var(--c)}}
.dc:hover{{transform:translateY(-5px);box-shadow:0 18px 34px rgba(15,23,42,.13)}}
@keyframes dcIn{{from{{opacity:0;transform:translateY(16px)}}to{{opacity:1;transform:none}}}}
.dh{{display:flex;align-items:center;gap:8px;font-size:15.5px;color:#0f172a}}.di{{font-size:26px}}
.lv{{display:inline-flex;align-items:center;gap:7px;margin:10px 0 6px;font-weight:900;font-size:14px;color:var(--c) !important;
 background:color-mix(in srgb,var(--c) 12%,#fff);border-radius:99px;padding:3px 12px}}
.lv i{{width:9px;height:9px;border-radius:50%;background:var(--c);animation:pl2 1.6s infinite}}
@keyframes pl2{{50%{{transform:scale(1.5);opacity:.5}}}}
.gb{{height:6px;background:#f1f5f9;border-radius:9px;overflow:hidden;margin-bottom:8px}}
.gb div{{height:100%;background:var(--c);border-radius:9px;animation:gw 1.4s cubic-bezier(.2,.8,.2,1) both;transform-origin:{'right' if _ar1 else 'left'}}}
@keyframes gw{{from{{transform:scaleX(0)}}}}
.dt{{font-size:13.5px;line-height:1.7;color:#475569 !important}}
</style><div class='dcg'>{''.join(cards)}</div>""", unsafe_allow_html=True)

    # ---------------- 3D data city ----------------
    twin = dashboard_ai.twin_payload(df, _now1, station_label) if not df.empty else {"times": [], "stations": []}
    if twin["stations"]:
        st.markdown(f"<div class='sec-title'>🏙️ {tr('خريطة الإمارات التضاريسية ثلاثية الأبعاد', 'UAE 3D relief map')}</div>"
                    f"<div class='sec-sub'>{tr('تضاريس الدولة الحقيقية من بيانات الارتفاع: جبال الحجر وجبل حفيت والكثبان والسهول والسواحل، وفوقها طبقات الطقس مع خطوط تساوي القيم. مرّر المؤشر على أي محطة، وانقر لتثبيتها.', 'The real terrain from elevation data, the Hajar, Jebel Hafeet, dunes, plains and coasts, with the weather layers draped on top. Hover any station; click to pin it.')}</div>",
                    unsafe_allow_html=True)
        places = [("أبوظبي" if _ar1 else "Abu Dhabi", 24.45, 54.38), ("دبي" if _ar1 else "Dubai", 25.20, 55.27),
                  ("رأس الخيمة" if _ar1 else "Ras Al Khaimah", 25.79, 55.94), ("الفجيرة" if _ar1 else "Fujairah", 25.12, 56.33),
                  ("العين" if _ar1 else "Al Ain", 24.21, 55.74), ("ليوا" if _ar1 else "Liwa", 23.13, 53.77),
                  ("الرويس" if _ar1 else "Ruwais", 24.11, 52.73)]
        st.markdown("<div class='topo-mark'></div>", unsafe_allow_html=True)
        components.html(home_views.topo3d(twin, dashboard_ai.UAE_OUTLINE, lang), height=780)
        st.caption(tr("حدود الدولة في المجسّم تقريبية لأغراض العرض فقط.", "The outline is approximate, for display only."))

    # ---------------- 48-hour hazard ribbon ----------------
    r_times, r_vals = dashboard_ai.ribbon(df, _now1, 48) if not df.empty else ([], {})
    if r_times:
        st.markdown(f"<div class='sec-title'>⏱️ {tr('الشريط الزمني للمخاطر: 48 ساعة', 'Hazard timeline: 48 hours')}</div>"
                    f"<div class='sec-sub'>{tr('كل خلية ساعة واحدة، وشدة اللون أعلى قيمة على مستوى الدولة.', 'Each cell is one hour; colour strength is the national maximum.')}</div>",
                    unsafe_allow_html=True)
        hdr = "".join(f"<div class='hc'>{t:%H}</div>" if t.hour % 3 == 0 else "<div class='hc'></div>" for t in r_times)
        days_row = "".join(
            (f"<div class='dd'>{(bulletin.WEEKDAYS_AR[t.weekday()] if _ar1 else t.strftime('%a'))}</div>" if (t.hour == 0 or i == 0) else "<div></div>")
            for i, t in enumerate(r_times))
        rows = []
        for c_, a_, e_, ic_, col_ in dashboard_ai.HAZ_COLS:
            if c_ not in r_vals:
                continue
            vals = r_vals[c_]
            peak = max(vals) if vals else 0
            cells = "".join(
                f"<div class='cl' title='{v:.0f}%' style='background:{col_};opacity:{0.08 + min(v, 100) / 100 * 0.92:.2f};animation-delay:{j * 0.012:.2f}s'></div>"
                for j, v in enumerate(vals))
            rows.append(f"<div class='rl'>{ic_} {a_ if _ar1 else e_}<span><bdi>{peak:.0f}%</bdi></span></div>{cells}")
        n = len(r_times)
        st.markdown(f"""<style>
.rbn{{direction:ltr;display:grid;grid-template-columns:170px repeat({n},1fr);gap:2px;align-items:center;background:#fff;border:1px solid #e2e8f0;
 border-radius:18px;padding:14px;box-shadow:0 10px 26px rgba(15,23,42,.06);overflow-x:auto}}
.rbn .rl{{direction:{_dir1};text-align:{_al1};font-size:13.5px;font-weight:800;color:#0f172a;display:flex;gap:6px;align-items:center;padding-inline-end:8px}}
.rbn .rl span{{margin-inline-start:auto;font-size:11.5px;color:#64748b}}
.rbn .cl{{height:24px;border-radius:4px;animation:clIn .5s ease both}}
@keyframes clIn{{from{{transform:scaleY(0)}}to{{transform:scaleY(1)}}}}
.rbn .hc{{font-size:10.5px;color:#64748b;text-align:center}}.rbn .dd{{font-size:11px;font-weight:800;color:#0284c7;white-space:nowrap}}
</style><div class='rbn'><div></div>{days_row}<div></div>{hdr}{''.join(rows)}</div>""", unsafe_allow_html=True)

    # ---------------- sector pulse ----------------
    pulse = dashboard_ai.sector_pulse(df, _now1, lang, SECTOR_EN) if not df.empty else []
    if pulse:
        st.markdown(f"<div class='sec-title'>🏙️ {tr('نبض المناطق: الآن وخلال 24 ساعة', 'Regional pulse: now and next 24 hours')}</div>",
                    unsafe_allow_html=True)
        cards = []
        for i, p_ in enumerate(pulse):
            sp = p_["spark"]
            lo_, hi_ = min(sp), max(sp)
            pts = " ".join(f"{j / max(len(sp) - 1, 1) * 200:.1f},{46 - (v - lo_) / max(hi_ - lo_, 0.5) * 40:.1f}" for j, v in enumerate(sp))
            area = f"0,50 {pts} 200,50"
            lead = (f"<span class='pz' style='background:{p_['lead_col']}1f;color:{p_['lead_col']}'>{p_['lead_icon']} {_e1(p_['lead'])} <bdi>{p_['lead_val']:.0f}%</bdi></span>"
                    if p_["lead"] else f"<span class='pz' style='background:#16a34a1f;color:#16a34a'>✅ {tr('هادئ', 'Calm')}</span>")
            cards.append(
                f"<div class='pc' style='animation-delay:{i * .06:.2f}s'><div class='pt'>{_e1(p_['sector'])}</div>"
                f"<div class='pn'><bdi>{p_['now']:.0f}°</bdi><small>{tr('الإحساس', 'feels')} <bdi>{p_['feels']:.0f}°</bdi></small></div>"
                f"<svg viewBox='0 0 200 50' preserveAspectRatio='none' class='sp'><defs><linearGradient id='sg{i}' x1='0' y1='0' x2='0' y2='1'>"
                f"<stop offset='0' stop-color='#f97316' stop-opacity='.35'/><stop offset='1' stop-color='#f97316' stop-opacity='0'/></linearGradient></defs>"
                f"<polygon points='{area}' fill='url(#sg{i})'/><polyline points='{pts}' fill='none' stroke='#f97316' stroke-width='2.2' class='ln'/></svg>"
                f"<div class='pr'><span>↓ <bdi>{p_['min']:.0f}°</bdi></span><span>↑ <bdi>{p_['max']:.0f}°</bdi></span>"
                f"<span>💨 <bdi>{p_['wind']:.0f}</bdi></span>" + (f"<span>💧 <bdi>{p_['hum']:.0f}%</bdi></span>" if p_["hum"] is not None else "")
                + f"</div>{lead}</div>")
        st.markdown(f"""<style>
.pcg{{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px;direction:{_dir1};text-align:{_al1}}}
.pc{{background:linear-gradient(160deg,#ffffff,#f8fafc);border:1px solid #e2e8f0;border-radius:20px;padding:14px;box-shadow:0 10px 24px rgba(15,23,42,.06);
 animation:dcIn .6s ease both;transition:transform .25s}}
.pc:hover{{transform:translateY(-4px) scale(1.01)}}
.pt{{font-weight:900;color:#0f172a;font-size:15px}}.pn{{font-size:34px;font-weight:900;color:#0f172a;line-height:1.2}}
.pn small{{font-size:12.5px;color:#64748b;font-weight:700;margin-inline-start:8px}}
.sp{{width:100%;height:50px;margin:4px 0}}.ln{{stroke-dasharray:400;stroke-dashoffset:400;animation:lnD 1.6s ease forwards}}
@keyframes lnD{{to{{stroke-dashoffset:0}}}}
.pr{{display:flex;gap:10px;flex-wrap:wrap;font-size:12.5px;color:#475569;font-weight:700;margin-bottom:8px}}
.pz{{display:inline-block;font-size:12.5px;font-weight:800;border-radius:99px;padding:3px 10px}}
@keyframes dcIn{{from{{opacity:0;transform:translateY(16px)}}to{{opacity:1;transform:none}}}}
</style><div class='pcg'>{''.join(cards)}</div>""", unsafe_allow_html=True)

    # ---------------- sea ----------------
    if not _sea_df.empty:
        st.markdown(f"<div class='sec-title'>🌊 {tr('البحر الآن', 'Sea now')}</div>", unsafe_allow_html=True)
        sea_cards = []
        for i, name in enumerate(("أبوظبي قرب الساحل", "عرض الخليج العربي", "دبي البحرية", "رأس الخيمة", "الفجيرة قرب الساحل", "عمق بحر عُمان")):
            hit = _sea_df[_sea_df["Station"] == name]
            if hit.empty:
                continue
            wv = float(hit.iloc[0]["Wave"])
            label = SEA_EN.get(name, name) if lang == "en" else name
            col = "#dc2626" if wv >= 2 else "#f59e0b" if wv >= 1.2 else "#0284c7"
            amp = 3 + min(wv, 3) * 4
            sea_cards.append(
                f"<div class='sc' style='animation-delay:{i * .06:.2f}s'><div class='sn'>{_e1(label)}</div>"
                f"<div class='sv' style='color:{col}'><bdi>{max(1, round(wv * 3.28084))} {tr('قدم', 'ft')}</bdi></div>"
                f"<svg viewBox='0 0 200 30' preserveAspectRatio='none'><path d='M0 15 Q25 {15 - amp} 50 15 T100 15 T150 15 T200 15 T250 15 T300 15 V30 H0Z' fill='{col}' opacity='.25' class='wv'/>"
                f"<path d='M0 18 Q25 {18 - amp * .7} 50 18 T100 18 T150 18 T200 18 T250 18 T300 18 V30 H0Z' fill='{col}' opacity='.45' class='wv w2'/></svg></div>")
        wind_note = ""
        if not now_df.empty and "Wind Dir" in now_df:
            dirs = ["شمالية", "شمالية شرقية", "شرقية", "جنوبية شرقية", "جنوبية", "جنوبية غربية", "غربية", "شمالية غربية"]
            dirs_en = ["northerly", "northeasterly", "easterly", "southeasterly", "southerly", "southwesterly", "westerly", "northwesterly"]

            def _cdir(part):
                ang = math.degrees(math.atan2(np.sin(np.radians(part["Wind Dir"])).mean(), np.cos(np.radians(part["Wind Dir"])).mean())) % 360
                idx = int((ang + 22.5) // 45) % 8
                return dirs[idx] if _ar1 else dirs_en[idx]
            coast = now_df[now_df["Longitude"] < 55.2]
            oman = now_df[now_df["Longitude"] >= 56.1]
            if not coast.empty:
                wind_note += tr(f"رياح الخليج العربي {_cdir(coast)} {coast['Wind'].mean():.0f} كم/س. ", f"Arabian Gulf wind {_cdir(coast)} {coast['Wind'].mean():.0f} km/h. ")
            if not oman.empty:
                wind_note += tr(f"رياح بحر عُمان {_cdir(oman)} {oman['Wind'].mean():.0f} كم/س.", f"Gulf of Oman wind {_cdir(oman)} {oman['Wind'].mean():.0f} km/h.")
        st.markdown(f"""<style>
.scg{{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:12px;direction:{_dir1};text-align:{_al1}}}
.sc{{background:linear-gradient(180deg,#f0f9ff,#fff);border:1px solid #bae6fd;border-radius:18px;padding:12px 14px 0;overflow:hidden;animation:dcIn .6s ease both}}
.sn{{font-size:13px;font-weight:800;color:#0c4a6e}}.sv{{font-size:26px;font-weight:900}}
.sc svg{{display:block;width:100%;height:30px;margin-top:4px}}
.wv{{animation:wave 3s linear infinite}}.w2{{animation-duration:4.5s;animation-direction:reverse}}
@keyframes wave{{from{{transform:translateX(0)}}to{{transform:translateX(-100px)}}}}
</style><div class='scg'>{''.join(sea_cards)}</div>""" + (f"<div style='direction:{_dir1};text-align:{_al1};color:#475569;font-size:14px;margin-top:8px'>🧭 {wind_note}</div>" if wind_note else ""),
                    unsafe_allow_html=True)
        st.caption(tr("أعلى ارتفاع موج متوقع خلال 24 ساعة.", "Highest expected wave height in the next 24 hours."))

    AI_CTX["home"] = (f"مؤشر الملاءمة {_score}/100. " + " ".join(f"{d_['title']}: {dashboard_ai.LEVELS[d_['level']][0]} — {d_['text']}" for d_ in _dec))



def enhance_satellite_image(image_url: str) -> str:
    """Enhance satellite image quality."""
    enhanced = st.session_state.get("ai_sat_enhanced", False)
    if "rainviewer.com" in image_url:
        # Use higher quality tile when AI enhance is requested
        if enhanced:
            return image_url.replace("/0/0_0.png", "/2/0_0.png")
        return image_url.replace("/0/0_0.png", "/1/0_0.png")
    return image_url

def layer_map(kind: str, radar_url: str = "") -> str:
    overlay = ""
    max_zoom = 18
    if kind == "Radar" and radar_url:
        overlay = f"L.tileLayer({json.dumps(radar_url)}, {{opacity: 0.9, maxZoom: 8, maxNativeZoom: 7}}).addTo(map);"
        max_zoom = 8
    if kind == "Satellite":
        # More reliable live satellite (NASA GIBS VIIRS)
        # Clean single satellite layer (similar to NCM style)
        sat_url = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/VIIRS_SNPP_CorrectedReflectance_TrueColor/default/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg"
        overlay = f"L.tileLayer('{sat_url}', {{opacity: 0.85, maxZoom: 9, maxNativeZoom: 9}}).addTo(map);"
        max_zoom = 8
    return f"""
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
    <div id="uaemap" style="height:640px;border-radius:16px;background:#e5e7eb"></div>
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script>
      var map = L.map('uaemap', {{maxZoom: {max_zoom}}}).setView([24.4, 54.6], 6);
      L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{maxZoom: 18, attribution: '© OpenStreetMap'}}).addTo(map);
      {overlay}
    </script>
    """


def windy_map(frame: pd.DataFrame, field: str, title: str, scale: str, zoom: float = 6.2):
    places = [
        ("أبوظبي", 24.45, 54.38, 5), ("دبي", 25.20, 55.27, 5), ("الشارقة", 25.35, 55.40, 5),
        ("عجمان", 25.40, 55.48, 6), ("أم القيوين", 25.56, 55.55, 6), ("رأس الخيمة", 25.79, 55.94, 5),
        ("الفجيرة", 25.12, 56.33, 5), ("العين", 24.21, 55.74, 5), ("الظفرة", 23.70, 53.70, 5),
        ("خورفكان", 25.33, 56.35, 6.5), ("حتا", 24.80, 56.12, 6.5), ("مدينة زايد", 23.65, 53.70, 6.5),
        ("ليوا", 23.13, 53.77, 6.5), ("دلما", 24.50, 52.30, 6.5), ("المدام", 24.95, 55.78, 6.5),
        ("كلباء", 25.05, 56.35, 7.2), ("مسافي", 25.30, 56.16, 7.2), ("سويحان", 24.46, 55.35, 7.2),
        ("الذيد", 25.24, 55.82, 7.2), ("غياثي", 23.84, 52.81, 7.2), ("الرويس", 24.11, 52.73, 7.2),
    ]
    if frame.empty or (field not in frame and field != "Sea"):
        fig = go.Figure()
        fig.update_layout(title=title, height=640, mapbox_style="open-street-map", mapbox_center=dict(lat=24.4, lon=54.6), mapbox_zoom=zoom)
        return fig
    work = frame.copy()
    names = ["شمالية", "شمالية شرقية", "شرقية", "جنوبية شرقية", "جنوبية", "جنوبية غربية", "غربية", "شمالية غربية"]
    if field == "Sea":
        sea = fetch_wave_points()
        if sea.empty:
            fig = go.Figure()
            fig.update_layout(title=title, height=640, mapbox_style="open-street-map", mapbox_center=dict(lat=24.4, lon=54.6), mapbox_zoom=zoom)
            return fig
        work = sea.copy()
        work["Wave"] = work["Wave"] * 3.28084      # shown in feet; the warning thresholds stay in metres
        field = "Wave"
    if field == "Wind":
        work["اتجاه"] = work["Wind Dir"].map(lambda d: names[int((float(d) + 22.5) // 45) % 8])
        work["الرياح"] = work.apply(lambda r: f"{r['Wind']:.0f} كم/س · {r['اتجاه']}", axis=1)
    colors = {"AlKous Prob": "Purples", "Rain": "Blues", "Storm Probability": "Hot", "Wind": "YlOrRd", "Shamal Index": "Oranges", "Fog Probability": "Blues", "Wave": "Teal", "Temperature": "Jet"}
    if field == "Temperature":
        work["الحرارة"] = work["Temperature"].map(lambda v: f"{v:.0f} °C")
    hover = {"Wave": ["الارتفاع"], "Wind": ["الرياح"], "Temperature": ["الحرارة"]}
    zmin, zmax = (None, None) if field == "Temperature" else ((0, 10) if field == "Wave" else (0, 100))
    fig = px.density_mapbox(
        work, lat="Latitude", lon="Longitude", z=field, radius=70,
        color_continuous_scale=colors.get(scale if field != "Wave" else "Wave", "Hot"),
        range_color=(zmin, zmax), zoom=zoom, center=dict(lat=24.3, lon=54.8),
        mapbox_style="carto-positron", title=title, hover_name="Station",
    )
    unit = {"Temperature": "°", "Wave": tr(" قدم", " ft"), "Wind": ""}.get(field, "%")
    fig.add_trace(go.Scattermapbox(
        lat=work["Latitude"], lon=work["Longitude"], mode="markers+text",
        marker=dict(size=11, color="white", opacity=0.85),
        text=work[field].map(lambda v: f"{v:.0f}{unit}"),
        textposition="top center", textfont=dict(size=12, color="#111827"),
        hoverinfo="skip", name="القيمة",
    ))
    if field == "Wind" and "Wind Dir" in work:
        tips_lat, tips_lon = [], []
        for _, row in work.iterrows():
            rad = math.radians(float(row["Wind Dir"]))
            tips_lat += [row["Latitude"], row["Latitude"] + 0.16 * math.cos(rad), None]
            tips_lon += [row["Longitude"], row["Longitude"] + 0.16 * math.sin(rad), None]
        fig.add_trace(go.Scattermapbox(lat=tips_lat, lon=tips_lon, mode="lines", line=dict(width=3, color="#1e3a8a"), hoverinfo="skip", name="اتجاه"))
        fig.add_trace(go.Scattermapbox(
            lat=work["Latitude"], lon=work["Longitude"], mode="text",
            text=work["الرياح"], textposition="top center", textfont=dict(size=11, color="#111827"),
            hoverinfo="skip", name="السرعة",
        ))
    shown = [p for p in places if zoom + 0.2 >= p[3]]
    if shown:
        fig.add_trace(go.Scattermapbox(
            lat=[p[1] for p in shown], lon=[p[2] for p in shown], mode="text",
            text=[p[0] for p in shown], textfont=dict(size=13, color="#111827"),
            hoverinfo="skip", name="المناطق",
        ))
    fig.update_layout(margin=dict(l=0, r=0, t=36, b=0), height=680, paper_bgcolor="#f8fafc", font=dict(color="#111827", size=14), mapbox=dict(style="carto-positron", center=dict(lat=24.3, lon=54.8), zoom=zoom), uirevision=str(zoom))
    return fig


FC_LAYERS = [
    # key, ar, en, column, windy scale, plotly colorscale, range, unit
    ("storm", "العواصف الرعدية", "Thunderstorms", "Storm Probability", "Storm Probability", "YlOrRd", (0, 100), "%"),
    ("rain", "الأمطار", "Rain", "Drizzle Prob", "Rain", "Blues", (0, 100), "%"),
    ("fog", "الضباب", "Fog", "Fog Probability", "Fog Probability", "Greys", (0, 100), "%"),
    ("dust", "الغبار", "Dust", "Shamal Index", "Shamal Index", "Oranges", (0, 100), "%"),
    ("kous", "سحب الكوس", "Al-Kous", "AlKous Prob", "AlKous Prob", "Purples", (0, 100), "%"),
    ("temp", "الحرارة", "Temperature", "Temperature", "Temperature", "RdYlBu_r", None, "°"),
    ("wind", "الرياح", "Wind", "Wind", "Wind", "Viridis", (0, 60), " km/h"),
    ("sea", "البحر", "Sea", "Sea", "Sea", "Teal", None, " ft"),
]


def rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha})"


def fc_time_label(ts: pd.Timestamp) -> str:
    if lang == "ar":
        return f"{bulletin.WEEKDAYS_AR[ts.weekday()]} {ts.day} · {ts:%H:00}"
    return f"{ts:%a %d · %H:00}"


def animated_map(frame: pd.DataFrame, col: str, colorscale: str, zrange, unit: str) -> go.Figure:
    """Client-side animation over five days (every 3 hours) — no page reloads."""
    steps = sorted(pd.Timestamp(t) for t in frame["TS"].unique() if pd.Timestamp(t).hour % 3 == 0)
    lo, hi = zrange if zrange else (float(frame[col].min()), float(frame[col].max()))

    def trace(t):
        part = frame[frame["TS"] == t]
        return go.Scattermapbox(
            lat=part["Latitude"], lon=part["Longitude"], mode="markers+text",
            marker=dict(size=(part[col].clip(lo, hi) - lo) / max(hi - lo, 1) * 22 + 12, color=part[col],
                        colorscale=colorscale, cmin=lo, cmax=hi, opacity=0.88,
                        colorbar=dict(title=unit.strip() or "%", thickness=12, len=0.6)),
            text=part[col].map(lambda v: f"{v:.0f}"), textposition="top center",
            textfont=dict(size=11, color="#0f172a"),
            customdata=part[["Station"]].values, hovertemplate="<b>%{customdata[0]}</b><br>%{text}" + unit + "<extra></extra>",
        )

    fig = go.Figure(data=[trace(steps[0])], frames=[go.Frame(data=[trace(t)], name=str(i)) for i, t in enumerate(steps)])
    fig.update_layout(
        mapbox_style="carto-positron", mapbox_center=dict(lat=24.4, lon=54.6), mapbox_zoom=6.0,
        height=600, margin=dict(l=0, r=0, t=0, b=0), showlegend=False,
        updatemenus=[dict(
            type="buttons", direction="left", x=0.01, y=0.06, xanchor="left", bgcolor="#102a43",
            font=dict(color="#ffffff"),
            buttons=[
                dict(label=tr("▶ تشغيل", "▶ Play"), method="animate",
                     args=[None, dict(frame=dict(duration=650, redraw=True), fromcurrent=True, transition=dict(duration=0))]),
                dict(label=tr("⏸ إيقاف", "⏸ Pause"), method="animate",
                     args=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate")]),
            ],
        )],
        sliders=[dict(
            active=0, x=0.2, len=0.78, y=0.07, pad=dict(t=0, b=0), bgcolor="#e2e8f0",
            currentvalue=dict(prefix="", font=dict(size=15, color="#102a43")),
            steps=[dict(label=fc_time_label(pd.Timestamp(t)), method="animate",
                        args=[[str(i)], dict(mode="immediate", frame=dict(duration=0, redraw=True))])
                   for i, t in enumerate(steps)],
        )],
    )
    return fig


if _PAGE == "forecast":
    st.markdown(
        f"<div class='sec-title'><span>🧠</span>{tr('مركز التنبؤ الذكي', 'Smart forecast centre')}</div>"
        f"<div class='sec-sub'>{tr('تحليل آلي لنماذج ECMWF وGFS وICON: الأحداث الجوية مرتبة حسب الأهمية، ودرجة الثقة من اتفاق النماذج، وسبب كل حدث.', 'Automated analysis of ECMWF, GFS and ICON: weather events ranked by importance, confidence from model agreement, and the reason behind each event.')}</div>",
        unsafe_allow_html=True,
    )
    if df.empty:
        st.warning(tr("لا تتوفر بيانات النماذج الآن.", "Model data is not available right now."))
    else:
        ts_of = dict(zip(timeline_str, timeline))
        fdf = df.assign(TS=pd.to_datetime(df["Time"].map(ts_of)))
        fdf = fdf.dropna(subset=["TS"])
        fdf["Station"] = fdf["Station"].map(station_label)
        now_ts = pd.Timestamp(uae_now).floor("h")
        ai = forecast_ai.brief(fdf, now_ts, lang)
        AI_CTX["forecast"] = ai["headline"] + "\n" + "\n".join(ai["bullets"])

        # ---------------- AI brief ----------------
        bullets = "".join(f"<li>{b}</li>" for b in ai["bullets"])
        conf_color = forecast_ai.CONF_COLOR[ai["conf_level"]]
        st.markdown(
            f"""<div class='ai-card' dir='{side}'>
  <div class='ai-top'><span class='ai-tag'>✨ {tr('قراءة 71WM الذكية', '71WM smart read')}</span>
  <span class='ai-conf' style='background:{conf_color}'>{tr('الثقة', 'Confidence')}: {ai['conf_label']}</span></div>
  <p class='ai-head'>{ai['headline']}</p>
  <ul>{bullets}</ul>
</div>""",
            unsafe_allow_html=True,
        )

        # ---------------- day cards ----------------
        cards_html = ""
        for c in forecast_ai.day_cards(fdf, ai["events"])[:5]:
            d = c["day"]
            name = (bulletin.WEEKDAYS_AR[d.weekday()] if lang == "ar" else d.strftime("%A"))
            if c["top"]:
                h, pk, spread = c["top"]
                lv, lbl = forecast_ai.confidence(spread, lang)
                icon = h.icon
                chip = (f"<div class='fc-chip' style='background:{h.color}1a;color:{h.color};border-color:{h.color}55'>"
                        f"{h.icon} {forecast_ai.hz_name(h, lang)} {pk:.0f}%</div>"
                        f"<div class='fc-conf'><i style='background:{forecast_ai.CONF_COLOR[lv]}'></i>{tr('ثقة', 'Confidence')} {lbl}</div>")
            else:
                icon = "☀️" if c["tmax"] >= 30 else "🌤️"
                chip = f"<div class='fc-chip calm'>{tr('مستقر', 'Settled')}</div>"
            wind_dir = ((bulletin.DIR_AR if lang == "ar" else bulletin.DIR_EN)[c["dir"]] if c["dir"] is not None
                        else tr("متغيرة", "variable"))
            cards_html += (
                f"<div class='fc-day'><div class='fc-name'>{name}</div><div class='fc-date'>{d.day}/{d.month}</div>"
                f"<div class='fc-icon'>{icon}</div>"
                f"<div class='fc-temp'><b>{c['tmax']:.0f}°</b><span>{c['tmin']:.0f}°</span></div>"
                f"{chip}<div class='fc-wind'>🧭 {wind_dir} · {c['gust']:.0f} {tr('كم/س', 'km/h')}</div></div>"
            )
        st.markdown(f"<div class='fc-days' dir='{side}'>{cards_html}</div>", unsafe_allow_html=True)

        # ---------------- events ----------------
        events = ai["events"][:6]
        if events:
            st.markdown(f"<div class='sec-mini'>{tr('الأحداث الجوية حسب الأهمية', 'Weather events by importance')}</div>", unsafe_allow_html=True)
            ev_html = ""
            for rank, e in enumerate(events, 1):
                lv, lbl = forecast_ai.confidence(e.spread, lang)
                ev_html += (
                    f"<div class='ev-card' style='border-inline-start-color:{e.hazard.color}'>"
                    f"<div class='ev-top'><span class='ev-rank'>{rank}</span><b>{e.hazard.icon} {forecast_ai.hz_name(e.hazard, lang)}</b>"
                    f"<span class='ev-peak' style='color:{e.hazard.color}'>{e.peak:.0f}%</span>"
                    f"<span class='ai-conf' style='background:{forecast_ai.CONF_COLOR[lv]}'>{lbl}</span></div>"
                    f"<p>{forecast_ai.event_sentence(e, now_ts, lang)}</p>"
                    f"<p class='ev-why'>🔎 <b>{tr('السبب', 'Why')}:</b> {forecast_ai.reason(e, lang)}</p>"
                    f"<div class='ev-meta'>{tr('المدة', 'Duration')} {e.hours} {tr('ساعة', 'h')} · "
                    f"{tr('الانتشار', 'Extent')} {e.extent * 100:.0f}% {tr('من المحطات', 'of stations')}"
                    + (f" · {tr('اختلاف النماذج', 'Model spread')} {e.spread:.0f}" if e.spread is not None else "")
                    + "</div></div>"
                )
            st.markdown(f"<div class='ev-grid' dir='{side}'>{ev_html}</div>", unsafe_allow_html=True)

            gantt = go.Figure()
            for e in reversed(events):
                gantt.add_trace(go.Bar(
                    y=[forecast_ai.hz_name(e.hazard, lang)], x=[(e.end - e.start + pd.Timedelta(hours=1)).total_seconds() * 1000],
                    base=[e.start], orientation="h", marker=dict(color=e.hazard.color, opacity=0.35 + e.peak / 200),
                    text=f"{e.peak:.0f}%", textposition="inside", insidetextanchor="middle", showlegend=False,
                    hovertemplate=f"{forecast_ai.event_sentence(e, now_ts, lang)}<extra></extra>",
                ))
            gantt.add_vline(x=now_ts, line_dash="dot", line_color="#334155")
            gantt.update_layout(
                barmode="overlay", height=90 + 46 * len({e.hazard.key for e in events}),
                margin=dict(l=8, r=8, t=8, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                xaxis=dict(type="date", gridcolor="#eef2f7", range=[fdf["TS"].min(), fdf["TS"].max()]),
                yaxis=dict(automargin=True), font=dict(size=14),
            )
            st.plotly_chart(gantt, use_container_width=True, config={"displayModeBar": False})

        # ---------------- interactive map ----------------
        st.markdown(f"<div class='sec-mini'>{tr('الخريطة التفاعلية', 'Interactive map')}</div>", unsafe_allow_html=True)
        layer_labels = [tr(ar_name, en_name) for _, ar_name, en_name, *_ in FC_LAYERS]
        c1, c2 = st.columns([4, 1])
        with c1:
            pick = st.radio(tr("الطبقة", "Layer"), layer_labels, horizontal=True, key="fc_layer", label_visibility="collapsed")
        layer = FC_LAYERS[layer_labels.index(pick)]
        key, ar_name, en_name, col, scale, cscale, zrange, unit = layer
        with c2:
            animate = st.toggle(tr("▶ عرض متحرك", "▶ Animate"), key="fc_anim", disabled=(key == "sea"))

        if animate and key != "sea":
            st.plotly_chart(animated_map(fdf, col, cscale, zrange, unit), use_container_width=True,
                            config={"displayModeBar": False, "scrollZoom": True})
        else:
            slot_ts = sorted(pd.Timestamp(t) for t in fdf["TS"].unique())
            slots = [t.strftime("%Y-%m-%dT%H:%M") for t in slot_ts]
            default = min(zip(slots, slot_ts), key=lambda x: abs(x[1] - now_ts))[0]
            if st.session_state.get("fc_time") not in slots:
                st.session_state["fc_time"] = default  # stored time has expired
            chosen_key = st.select_slider(tr("الوقت", "Time"), options=slots,
                                          format_func=lambda k: fc_time_label(pd.Timestamp(k)), key="fc_time")
            chosen = pd.Timestamp(chosen_key)
            frame = fdf[fdf["TS"] == chosen]
            mcol, pcol = st.columns([3, 1])
            with mcol:
                title = f"{tr(ar_name, en_name)} · {fc_time_label(pd.Timestamp(chosen))}"
                st.plotly_chart(windy_map(frame, col, title, scale, 6.2), use_container_width=True,
                                key=f"fc_map_{key}_{chosen}", config={"displayModeBar": False, "scrollZoom": True})
            with pcol:
                if key != "sea" and not frame.empty:
                    top = frame.nlargest(6, col)
                    hi = max(float(top[col].max()), 1.0)
                    bars = "".join(
                        f"<div class='rk-row'><span>{r['Station']}</span><b>{r[col]:.0f}{unit.strip() if unit != ' km/h' else ''}</b>"
                        f"<div class='rk-bar'><i style='width:{max(4, r[col] / hi * 100):.0f}%'></i></div></div>"
                        for _, r in top.iterrows()
                    )
                    by_region = frame.groupby("Region")[col].max().reindex([k for k in bulletin.ORDER if k in set(frame["Region"])])
                    regions = "".join(
                        f"<div class='rg-row'><span>{bulletin.REGION_AR[k] if lang == 'ar' else bulletin.REGION_EN[k]}</span><b>{v:.0f}</b></div>"
                        for k, v in by_region.items()
                    )
                    st.markdown(
                        f"<div class='side-panel' dir='{side}'><div class='bl-label'>{tr('الأعلى في هذا الوقت', 'Highest at this time')}</div>{bars}"
                        f"<div class='bl-label' style='margin-top:12px'>{tr('حسب المنطقة', 'By region')}</div>{regions}</div>",
                        unsafe_allow_html=True,
                    )

        # ---------------- region × time matrix ----------------
        if key != "sea":
            matrix = forecast_ai.region_time_matrix(fdf, col, 3)
            if not matrix.empty:
                st.markdown(f"<div class='sec-mini'>{tr('خريطة زمنية للمناطق', 'Region-by-time view')} · {tr(ar_name, en_name)}</div>", unsafe_allow_html=True)
                heat = go.Figure(go.Heatmap(
                    z=matrix.values, x=list(matrix.columns),
                    y=[bulletin.REGION_AR[k] if lang == "ar" else bulletin.REGION_EN[k] for k in matrix.index],
                    colorscale=cscale, zmin=zrange[0] if zrange else None, zmax=zrange[1] if zrange else None,
                    xgap=2, ygap=3, colorbar=dict(thickness=12, title=unit.strip() or "%"),
                    hovertemplate="%{y}<br>%{x|%a %H:00}<br>%{z:.0f}" + unit + "<extra></extra>",
                ))
                for d in pd.date_range(fdf["TS"].min().normalize() + pd.Timedelta(days=1), fdf["TS"].max(), freq="D"):
                    heat.add_vline(x=d, line_color="#102a43", line_width=1.5)
                heat.add_vline(x=now_ts, line_dash="dot", line_color="#dc2626")
                day_ticks = list(pd.date_range(fdf["TS"].min().normalize(), fdf["TS"].max(), freq="D"))
                day_ticks = [d for d in day_ticks if d >= fdf["TS"].min() - pd.Timedelta(hours=1)] or day_ticks
                heat.update_layout(
                    height=330, margin=dict(l=8, r=8, t=8, b=8), paper_bgcolor="rgba(0,0,0,0)",
                    xaxis=dict(type="date", tickvals=[d + pd.Timedelta(hours=12) for d in day_ticks],
                               ticktext=[(bulletin.WEEKDAYS_AR[d.weekday()] if lang == "ar" else d.strftime("%a")) + f" {d.day}" for d in day_ticks]),
                    yaxis=dict(autorange="reversed", automargin=True, ticksuffix="  "),
                    font=dict(size=14),
                )
                st.plotly_chart(heat, use_container_width=True, config={"displayModeBar": False})

        # ---------------- station meteogram ----------------
        st.markdown(f"<div class='sec-mini'>{tr('تنبؤ محطة بعينها', 'Single-station forecast')}</div>", unsafe_allow_html=True)
        station_names = sorted(fdf["Station"].unique())
        default_station = station_label("Dubai Int'l Airport")
        default_station = default_station if default_station in station_names else station_names[0]
        station = st.selectbox(tr("المحطة", "Station"), station_names, index=station_names.index(default_station), key="fc_station")
        srows = fdf[fdf["Station"] == station].sort_values("TS")
        st.markdown(f"<div class='bl-box' dir='{side}'><p>✨ {forecast_ai.station_brief(srows, station, now_ts, lang)}</p></div>", unsafe_allow_html=True)
        mg = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.38, 0.27, 0.35])
        mg.add_trace(go.Scatter(x=srows["TS"], y=srows["Temperature"], name=tr("الحرارة", "Temperature"),
                                line=dict(color="#dc2626", width=2.6)), row=1, col=1)
        mg.add_trace(go.Scatter(x=srows["TS"], y=srows["Apparent Temp"], name=tr("المحسوسة", "Feels like"),
                                line=dict(color="#f59e0b", width=1.6, dash="dot")), row=1, col=1)
        mg.add_trace(go.Bar(x=srows["TS"], y=srows["Wind"], name=tr("الرياح", "Wind"), marker_color="#38bdf8", opacity=0.75), row=2, col=1)
        mg.add_trace(go.Scatter(x=srows["TS"], y=srows["Gust"], name=tr("الهبات", "Gusts"), mode="lines",
                                line=dict(color="#0369a1", width=1.6)), row=2, col=1)
        for h in forecast_ai.HAZARDS:
            if h.col in srows and srows[h.col].max() > 0:
                mg.add_trace(go.Scatter(x=srows["TS"], y=srows[h.col], name=forecast_ai.hz_name(h, lang),
                                        line=dict(color=h.color, width=2), fill="tozeroy", fillcolor=rgba(h.color, 0.08)), row=3, col=1)
        for r in (1, 2, 3):
            mg.add_vline(x=now_ts, line_dash="dot", line_color="#334155", row=r, col=1)
        mg.update_yaxes(title_text="°C", row=1, col=1, gridcolor="#eef2f7")
        mg.update_yaxes(title_text=tr("كم/س", "km/h"), row=2, col=1, gridcolor="#eef2f7")
        mg.update_yaxes(title_text="%", range=[0, 100], row=3, col=1, gridcolor="#eef2f7")
        mg.update_layout(height=620, margin=dict(l=8, r=8, t=10, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                         hovermode="x unified", legend=dict(orientation="h", y=-0.08), font=dict(size=13))
        st.plotly_chart(mg, use_container_width=True, config={"displayModeBar": False})

        # ---------------- live radar / satellite ----------------
        with st.expander(tr("📡 الرادار والأقمار الصناعية الحية", "📡 Live radar and satellite")):
            live_pick = st.radio(tr("المصدر", "Source"), [tr("الرادار", "Radar"), tr("القمر الصناعي", "Satellite")],
                                 horizontal=True, key="fc_live")
            live_field = "Radar" if live_pick == tr("الرادار", "Radar") else "Satellite"
            radar_url = ""
            if live_field == "Radar":
                try:
                    info = requests.get("https://api.rainviewer.com/public/weather-maps.json", timeout=15).json()
                    past = info.get("radar", {}).get("past") or []
                    if past:
                        radar_url = f"{info['host']}{past[-1]['path']}/256/{{z}}/{{x}}/{{y}}/2/1_1.png"
                except Exception as exc:
                    st.caption(tr(f"الرادار غير متاح مؤقتاً: {exc}", f"Radar temporarily unavailable: {exc}"))
            components.html(layer_map(live_field, radar_url), height=560)

        with st.expander(tr("كيف يعمل التحليل الذكي؟", "How does the smart analysis work?")):
            st.markdown(tr(
                "- **الأحداث**: كل فترة تتجاوز فيها ظاهرة عتبتها في أي محطة تُعدّ حدثاً، وتُرتَّب الأحداث بدرجة تجمع شدة الذروة (55٪) والانتشار بين المحطات (25٪) والمدة (20٪).\n"
                "- **الثقة**: من متوسط الفرق بين أعلى وأدنى قيمة في النماذج الثلاثة وقت الحدث: حتى 15 نقطة عالية، وحتى 35 متوسطة، وأكثر من ذلك منخفضة.\n"
                "- **السبب**: يُستخرج من العوامل الفيزيائية في النماذج: طاقة عدم الاستقرار CAPE ورطوبة الطبقات للعواصف، والرطوبة السطحية وسرعة الرياح للضباب، واتجاه الرياح وهباتها للغبار.\n"
                "- **أفضل فترة للأنشطة**: ساعات النهار المتصلة (6 ساعات فأكثر) التي تبقى فيها كل الظواهر دون 25٪ والهبات دون 30 كم/س.\n\n"
                "هذا تحليل آلي للمخرجات العددية وليس توقعاً رسمياً.",
                "- **Events**: any period when a hazard passes its threshold at any station; ranked by peak (55%), spread across stations (25%) and duration (20%).\n"
                "- **Confidence**: from the mean gap between the highest and lowest of the three models during the event: up to 15 points high, up to 35 medium, above that low.\n"
                "- **Why**: taken from the physical drivers in the models — CAPE and mid-level humidity for storms, surface humidity and wind for fog, wind direction and gusts for dust.\n"
                "- **Best window**: continuous daytime hours (6+) with every hazard under 25% and gusts under 30 km/h.\n\n"
                "This is an automated analysis of model output, not an official forecast.",
            ))

OBS_ICAOS = [s.icao for s in stations_ai.STATIONS if s.icao]


@st.cache_data(ttl=600, show_spinner=False)
def fetch_metar() -> Tuple[bool, Any]:
    try:
        response = requests.get(
            "https://aviationweather.gov/api/data/metar",
            params={"ids": ",".join(OBS_ICAOS), "format": "json"},
            timeout=25,
        )
        response.raise_for_status()
        return True, response.json()
    except Exception as exc:
        return False, str(exc)


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_ogimet_synop() -> Tuple[bool, Any]:
    """Latest SYNOP reports (WMO block 41) from Ogimet, decoded for UAE stations."""
    end = utc_now()
    begin = end - timedelta(hours=7)
    try:
        response = requests.get(
            "https://www.ogimet.com/cgi-bin/getsynop",
            params={"block": "41", "begin": begin.strftime("%Y%m%d%H00"), "end": end.strftime("%Y%m%d%H59")},
            timeout=25, headers={"User-Agent": "71wm-weather/1.0"},
        )
        if response.status_code != 200 or "AAXX" not in response.text:
            return False, f"HTTP {response.status_code}"
        wanted = [s.wmo for s in stations_ai.STATIONS if s.wmo]
        return True, stations_ai.parse_ogimet(response.text, wanted)
    except Exception as exc:
        return False, str(exc)


def fetch_synop() -> Tuple[bool, Any]:
    """Latest SYNOP per station: the NCM's own hourly WIS2 reports first, then Ogimet for any other station."""
    wis2 = ncm_synop.latest_station_obs(ncm_station_reports())
    o_ok, ogi = fetch_ogimet_synop()
    merged: Dict[int, Dict] = dict(ogi) if o_ok and isinstance(ogi, dict) else {}
    merged.update(wis2)
    if not merged:
        return False, ogi if not o_ok else "no reports"
    return True, merged


@st.cache_data(ttl=900, show_spinner=False)
def fetch_station_model() -> Tuple[bool, Any]:
    """Model values now and for the next 48 h at every catalogue station."""
    cat = stations_ai.STATIONS
    try:
        r = om_get(om_url("forecast"), {
            "latitude": ",".join(str(s.lat) for s in cat),
            "longitude": ",".join(str(s.lon) for s in cat),
            "current": "temperature_2m,relative_humidity_2m,dew_point_2m,wind_speed_10m,wind_direction_10m,"
                       "wind_gusts_10m,pressure_msl,weather_code,visibility",
            "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m",
            "forecast_days": 3, "timezone": "Asia/Dubai",
        }, timeout=40)
        if r.status_code != 200:
            return False, f"HTTP {r.status_code}"
        blocks = r.json()
        blocks = blocks if isinstance(blocks, list) else [blocks]
        now_vals, hourly = [], []
        for b in blocks:
            c = b.get("current") or {}
            vis = c.get("visibility")
            now_vals.append({
                "temp": c.get("temperature_2m"), "rh": c.get("relative_humidity_2m"), "dew": c.get("dew_point_2m"),
                "wind": c.get("wind_speed_10m"), "wdir": c.get("wind_direction_10m"), "gust": c.get("wind_gusts_10m"),
                "pres": c.get("pressure_msl"), "vis": min(vis / 1000, 10.0) if isinstance(vis, (int, float)) else None,
                "wx": stations_ai.model_wx(c.get("weather_code")),
            })
            h = b.get("hourly") or {}
            hourly.append(pd.DataFrame({"time": pd.to_datetime(h.get("time") or []), "temp": h.get("temperature_2m"),
                                        "rh": h.get("relative_humidity_2m"), "wind": h.get("wind_speed_10m")}))
        return True, {"now": now_vals, "hourly": hourly}
    except Exception as exc:
        return False, str(exc)


OBS_VARS = [
    # key, ar, en, column, colorscale, range, unit
    ("temp", "الحرارة", "Temperature", "temp", "RdYlBu_r", None, "°"),
    ("rh", "الرطوبة", "Humidity", "rh", "YlGnBu", (0, 100), "%"),
    ("spread", "فارق الندى (خطر الضباب)", "Dew-point spread (fog risk)", "spread", "Greys", (0, 15), "°"),
    ("wind", "الرياح", "Wind", "wind", "Viridis", (0, 50), " km/h"),
    ("vis", "مدى الرؤية", "Visibility", "vis", "Cividis", (0, 10), " km"),
    ("pres", "الضغط", "Pressure", "pres", "Spectral_r", None, " hPa"),
    ("err", "خطأ النموذج", "Model error", "err_temp", "RdBu_r", (-5, 5), "°"),
]


if _PAGE == "stations":
    st.markdown(
        f"<div class='sec-title'><span>📡</span>{tr('مركز الرصد الذكي', 'Smart observation centre')}</div>"
        f"<div class='sec-sub'>{tr('شبكة محطات الدولة المسجلة بأرقام المنظمة العالمية للأرصاد الجوية، مع الرصد الحي حيث يتوفر، ومقارنته بالنموذج لتحسين التنبؤ.', 'UAE stations with WMO numbers, live observations where available, compared with the model to sharpen the forecast.')}</div>",
        unsafe_allow_html=True,
    )
    m_ok, metars = fetch_metar()
    s_ok, synops = fetch_synop()
    mod_ok, mod = fetch_station_model()
    now_utc = pd.Timestamp(utc_now())
    obs = stations_ai.build_table(
        metars if m_ok and isinstance(metars, list) else [],
        synops if s_ok and isinstance(synops, dict) else {},
        mod["now"] if mod_ok else [],
        now_utc,
    )
    obs["label"] = obs["name_ar"] if lang == "ar" else obs["name_en"]
    n_metar = int((obs["source"] == "METAR").sum())
    n_synop = int((obs["source"] == "SYNOP").sum())
    n_model = int((obs["source"] == "MODEL").sum())

    chips = (
        f"<span class='src-chip live'>🟢 METAR {n_metar}</span>"
        f"<span class='src-chip live'>🟢 SYNOP {n_synop}</span>"
        f"<span class='src-chip model'>⚪ {tr('تقدير النموذج', 'Model estimate')} {n_model}</span>"
        f"<span class='src-chip'>{tr('إجمالي المحطات', 'Total stations')} {len(obs)}</span>"
        f"<span class='src-chip'>{tr('منشورة في نظام WIS2', 'Published on WIS2')} {int(obs['wis2'].sum())}</span>"
    )
    st.markdown(f"<div class='src-row' dir='{side}'>{chips}</div>", unsafe_allow_html=True)
    if not s_ok:
        st.caption(tr("تقارير SYNOP غير متاحة الآن من Ogimet؛ تُعرض قيم النموذج لمحطات غير المطارات.",
                      "SYNOP reports are unavailable from Ogimet right now; non-airport stations show model values."))
    if obs["temp"].isna().all():
        st.warning(tr("تعذر جلب الرصد وقيم النموذج الآن.", "Observations and model values are unavailable right now."))
    else:
        local_hour = int(uae_now.hour)
        ins = stations_ai.insights(obs.dropna(subset=["temp"]), local_hour, lang)
        AI_CTX["observations"] = ins["headline"] + "\n" + "\n".join(ins["bullets"])
        ver = ins["verification"]

        # ---------------- smart read ----------------
        st.markdown(
            f"""<div class='ai-card' dir='{side}'>
  <div class='ai-top'><span class='ai-tag'>✨ {tr('قراءة الوضع الراهن', 'Current conditions read')}</span>
  <span class='ai-conf' style='background:#0e7490'>{tr('رصد حي', 'Live')} {n_metar + n_synop} / {len(obs)}</span></div>
  <p class='ai-head'>{ins['headline']}</p>
  <ul>{''.join(f'<li>{b}</li>' for b in ins['bullets'])}</ul>
</div>""",
            unsafe_allow_html=True,
        )

        # ---------------- key numbers ----------------
        k1, k2, k3, k4 = st.columns(4)
        live = obs[obs["live"]]
        base = live if len(live) >= 3 else obs
        k1.metric(tr("متوسط الحرارة", "Mean temperature"), f"{base['temp'].mean():.1f}°",
                  tr("من الرصد الحي", "from live obs") if len(live) >= 3 else tr("تقدير النموذج", "model estimate"), delta_color="off")
        k2.metric(tr("متوسط الرطوبة", "Mean humidity"), f"{base['rh'].mean():.0f}%", delta_color="off")
        if ver.get("n"):
            k3.metric(tr("خطأ النموذج في الحرارة", "Model temperature error"), f"{ver['mae_t']:.1f}°",
                      f"{tr('انحياز', 'bias')} {ver['bias_t']:+.1f}°", delta_color="off")
        else:
            k3.metric(tr("خطأ النموذج في الحرارة", "Model temperature error"), "—", tr("لا رصد حي", "no live obs"), delta_color="off")
        active = obs[obs["live"] & obs["wx"].notna()]
        k4.metric(tr("محطات تسجّل ظواهر", "Stations reporting weather"), f"{len(active)}",
                  stations_ai.wx_label(active["wx"].iloc[0], lang) if not active.empty else tr("لا ظواهر", "none"), delta_color="off")

        # ---------------- map ----------------
        st.markdown(f"<div class='sec-mini'>{tr('خريطة المحطات', 'Station map')}</div>", unsafe_allow_html=True)
        var_labels = [tr(a, e) for _, a, e, *_ in OBS_VARS]
        pick = st.radio(tr("المتغير", "Variable"), var_labels, horizontal=True, key="obs_var", label_visibility="collapsed")
        vkey, var_ar, var_en, vcol, vscale, vrange, vunit = OBS_VARS[var_labels.index(pick)]
        shown = obs.dropna(subset=[vcol])
        mcol, pcol = st.columns([3, 1])
        with mcol:
            if shown.empty:
                st.info(tr("لا توجد قيم لهذا المتغير الآن.", "No values for this variable right now."))
            else:
                lo, hi = vrange if vrange else (float(shown[vcol].min()), float(shown[vcol].max()) + 0.1)
                fig = go.Figure()
                for is_live, part in shown.groupby("live"):
                    fig.add_trace(go.Scattermapbox(
                        lat=part["lat"], lon=part["lon"], mode="markers+text",
                        marker=dict(size=19 if is_live else 12, color=part[vcol], colorscale=vscale, cmin=lo, cmax=hi,
                                    opacity=0.95 if is_live else 0.5,
                                    colorbar=dict(title=vunit.strip() or "", thickness=12, len=0.6) if is_live else None,
                                    showscale=bool(is_live)),
                        text=part[vcol].map(lambda v: f"{v:.0f}" if vkey not in ("vis", "err") else f"{v:.1f}"),
                        textposition="top center", textfont=dict(size=11, color="#0f172a"),
                        name=tr("رصد حي", "Live") if is_live else tr("تقدير النموذج", "Model estimate"),
                        customdata=part[["label", "source", "wmo"]].fillna("").values,
                        hovertemplate="<b>%{customdata[0]}</b><br>WMO %{customdata[2]} · %{customdata[1]}<br>%{text}" + vunit + "<extra></extra>",
                    ))
                fig.update_layout(mapbox_style="carto-positron", mapbox_center=dict(lat=24.3, lon=54.3), mapbox_zoom=6.0,
                                  height=560, margin=dict(l=0, r=0, t=0, b=0),
                                  legend=dict(orientation="h", y=0.02, x=0.01, bgcolor="rgba(255,255,255,.85)"))
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False, "scrollZoom": True})
        with pcol:
            if not shown.empty:
                asc = vkey in ("spread", "vis")
                top = shown.sort_values(vcol, ascending=asc).head(7)
                rng = max(float(shown[vcol].abs().max()), 0.1)
                bars = "".join(
                    f"<div class='rk-row'><span>{'🟢' if r['live'] else '⚪'} {r['label']}</span><b>{r[vcol]:.1f}{vunit.strip()}</b>"
                    f"<div class='rk-bar'><i style='width:{max(4, abs(r[vcol]) / rng * 100):.0f}%'></i></div></div>"
                    for _, r in top.iterrows()
                )
                title = tr("الأدنى", "Lowest") if asc else tr("الأعلى", "Highest")
                st.markdown(f"<div class='side-panel' dir='{side}'><div class='bl-label'>{title}: {tr(var_ar, var_en)}</div>{bars}</div>",
                            unsafe_allow_html=True)

        # ---------------- regional comparison ----------------
        st.markdown(f"<div class='sec-mini'>{tr('مقارنة المناطق', 'Regional comparison')}</div>", unsafe_allow_html=True)
        reg = obs.groupby("region").agg(temp=("temp", "mean"), tmax=("temp", "max"), tmin=("temp", "min"),
                                        rh=("rh", "mean"), wind=("wind", "mean"), n=("label", "count"),
                                        live=("live", "sum")).reindex([k for k in bulletin.ORDER if k in set(obs["region"])])
        reg_names = [stations_ai.region_label(k, lang) for k in reg.index]
        rc = make_subplots(rows=1, cols=3, subplot_titles=(tr("الحرارة °", "Temperature °"), tr("الرطوبة %", "Humidity %"), tr("الرياح كم/س", "Wind km/h")))
        rc.add_trace(go.Bar(x=reg_names, y=reg["temp"], marker_color="#ef4444",
                            error_y=dict(type="data", symmetric=False, array=reg["tmax"] - reg["temp"], arrayminus=reg["temp"] - reg["tmin"], color="#7f1d1d"),
                            text=reg["temp"].round(1), textposition="outside", showlegend=False), row=1, col=1)
        rc.add_trace(go.Bar(x=reg_names, y=reg["rh"], marker_color="#0ea5e9", text=reg["rh"].round(0), textposition="outside", showlegend=False), row=1, col=2)
        rc.add_trace(go.Bar(x=reg_names, y=reg["wind"], marker_color="#14b8a6", text=reg["wind"].round(0), textposition="outside", showlegend=False), row=1, col=3)
        rc.update_layout(height=360, margin=dict(l=8, r=8, t=40, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff", font=dict(size=13))
        rc.update_yaxes(gridcolor="#eef2f7")
        st.plotly_chart(rc, use_container_width=True, config={"displayModeBar": False})
        st.caption(tr("الخطوط الرأسية على أعمدة الحرارة تبيّن المدى بين أدنى وأعلى محطة في المنطقة.",
                      "Vertical lines on the temperature bars show the range between the coolest and warmest station in each region."))

        # ---------------- model verification ----------------
        st.markdown(f"<div class='sec-mini'>{tr('تحقق النموذج من الرصد', 'Model vs observations')}</div>", unsafe_allow_html=True)
        checked = obs[obs["live"] & obs["err_temp"].notna()].sort_values("err_temp")
        if checked.empty:
            st.info(tr("لا توجد محطات رصد حي الآن لمقارنة النموذج بها.", "No live stations right now to check the model against."))
        else:
            vc1, vc2 = st.columns([3, 2])
            with vc1:
                ef = go.Figure(go.Bar(
                    y=checked["label"], x=checked["err_temp"], orientation="h",
                    marker_color=["#dc2626" if v > 0 else "#2563eb" for v in checked["err_temp"]],
                    text=checked["err_temp"].map(lambda v: f"{v:+.1f}°"), textposition="outside",
                    hovertemplate="%{y}: %{x:+.1f}°<extra></extra>",
                ))
                ef.add_vline(x=0, line_color="#334155")
                ef.update_layout(height=max(260, 28 * len(checked) + 60), margin=dict(l=8, r=8, t=10, b=8),
                                 paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                                 xaxis=dict(title=tr("النموذج ناقص الرصد (°)", "Model minus observed (°)"), gridcolor="#eef2f7", zeroline=False),
                                 yaxis=dict(automargin=True), font=dict(size=13))
                st.plotly_chart(ef, use_container_width=True, config={"displayModeBar": False})
            with vc2:
                rows_v = ""
                by_reg = ver["by_region"].reindex([k for k in bulletin.ORDER if k in ver["by_region"].index])
                for k, r in by_reg.iterrows():
                    col = "#dc2626" if r["mean"] > 0.5 else ("#2563eb" if r["mean"] < -0.5 else "#16a34a")
                    word = tr("أدفأ", "warm") if r["mean"] > 0.5 else (tr("أبرد", "cold") if r["mean"] < -0.5 else tr("متوافق", "on target"))
                    rows_v += (f"<tr><td class='bl-reg'>{stations_ai.region_label(k, lang)}</td><td style='color:{col};font-weight:800'><span dir='ltr'>{r['mean']:+.1f}°</span></td>"
                               f"<td>{word}</td><td>{int(r['count'])}</td></tr>")
                st.markdown(
                    f"<table class='bl-table' dir='{side}'><thead><tr><th>{tr('المنطقة', 'Region')}</th><th>{tr('الانحياز', 'Bias')}</th>"
                    f"<th>{tr('النموذج', 'Model')}</th><th>{tr('محطات', 'Stations')}</th></tr></thead><tbody>{rows_v}</tbody></table>",
                    unsafe_allow_html=True,
                )
                extra = []
                if ver.get("mae_rh") is not None:
                    extra.append(f"{tr('خطأ الرطوبة', 'Humidity error')} {ver['mae_rh']:.0f}%")
                if ver.get("mae_w") is not None:
                    extra.append(f"{tr('خطأ الرياح', 'Wind error')} {ver['mae_w']:.0f} {tr('كم/س', 'km/h')}")
                st.caption(" · ".join(extra))

        # ---------------- station comparison with corrected outlook ----------------
        st.markdown(f"<div class='sec-mini'>{tr('مقارنة المحطات والتوقع المصحَّح', 'Compare stations and corrected outlook')}</div>", unsafe_allow_html=True)
        labels_all = obs["label"].tolist()
        default_cmp = obs[obs["live"]]["label"].head(3).tolist() or labels_all[:3]
        chosen = st.multiselect(tr("اختر حتى 4 محطات", "Pick up to 4 stations"), labels_all, default=default_cmp,
                                max_selections=4, key="obs_cmp")
        if chosen:
            cards = ""

            def fmt(v, spec: str) -> str:
                return format(v, spec) if pd.notna(v) else "—"

            for name in chosen:
                r = obs[obs["label"] == name].iloc[0]
                d = "" if pd.isna(r["wdir"]) else (bulletin.DIR_AR if lang == "ar" else bulletin.DIR_EN)[int(((r["wdir"] + 22.5) % 360) // 45)]
                age = ""
                if pd.notna(r["age_h"]):
                    mins = max(0, int(round(r["age_h"] * 60)))
                    age = (f" · {tr('قبل', '')} {mins} {tr('دقيقة', 'min ago')}" if mins < 60
                           else f" · {tr('قبل', '')} {r['age_h']:.1f} {tr('ساعة', 'h ago')}")
                badge = (f"<span class='src-chip live'>🟢 {r['source']}{age}</span>"
                         if r["live"] else f"<span class='src-chip model'>⚪ {tr('تقدير النموذج', 'Model estimate')}</span>")
                cards += (
                    f"<div class='st-card'><div class='st-name'>{name}</div>"
                    f"<div class='st-meta'>WMO {int(r['wmo']) if pd.notna(r['wmo']) else '—'} · {stations_ai.region_label(r['region'], lang)} · {r['elev']:.0f} {tr('م', 'm')}</div>{badge}"
                    f"<div class='st-temp'>{fmt(r['temp'], '.1f')}°</div>"
                    f"<div class='st-grid'><span>💧 {fmt(r['rh'], '.0f')}%</span><span>🌡️ {tr('الندى', 'Dew')} {fmt(r['dew'], '.0f')}°</span>"
                    f"<span>🧭 {d} {fmt(r['wind'], '.0f')} {tr('كم/س', 'km/h')}</span>"
                    f"<span>👁️ {fmt(r['vis'], '.1f')} {tr('كم', 'km')}</span>"
                    f"<span>⏱️ {fmt(r['pres'], '.0f')} hPa</span><span>{stations_ai.wx_label(r['wx'], lang)}</span></div>"
                    + (f"<div class='st-err'>{tr('خطأ النموذج', 'Model error')} <span dir='ltr'>{r['err_temp']:+.1f}°</span></div>" if pd.notna(r["err_temp"]) else "")
                    + "</div>"
                )
            st.markdown(f"<div class='st-cards' dir='{side}'>{cards}</div>", unsafe_allow_html=True)

            if mod_ok:
                palette = ["#dc2626", "#2563eb", "#059669", "#7c3aed"]
                cf = go.Figure()
                now_local = pd.Timestamp(uae_now).floor("h")
                for color, name in zip(palette, chosen):
                    i = obs.index[obs["label"] == name][0]
                    h = mod["hourly"][i] if i < len(mod["hourly"]) else pd.DataFrame()
                    if h.empty:
                        continue
                    h = h[(h["time"] >= now_local) & (h["time"] <= now_local + pd.Timedelta(hours=48))].reset_index(drop=True)
                    cf.add_trace(go.Scatter(x=h["time"], y=h["temp"], name=f"{name} · {tr('النموذج', 'model')}",
                                            line=dict(color=color, width=1.5, dash="dot")))
                    err = obs.loc[i, "err_temp"]
                    if pd.notna(err):
                        cf.add_trace(go.Scatter(x=h["time"], y=stations_ai.corrected_series(h["temp"], float(err)),
                                                name=f"{name} · {tr('مصحَّح بالرصد', 'corrected')}", line=dict(color=color, width=3)))
                        cf.add_trace(go.Scatter(x=[now_local], y=[obs.loc[i, "temp"]], mode="markers", showlegend=False,
                                                marker=dict(size=13, color=color, line=dict(color="#fff", width=2)),
                                                hovertemplate=f"{name}: %{{y:.1f}}° ({tr('رصد', 'observed')})<extra></extra>"))
                cf.update_layout(height=400, margin=dict(l=8, r=8, t=10, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                                 yaxis=dict(title="°C", gridcolor="#eef2f7"), xaxis=dict(gridcolor="#f1f5f9"),
                                 legend=dict(orientation="h", y=-0.2), hovermode="x unified", font=dict(size=13))
                st.plotly_chart(cf, use_container_width=True, config={"displayModeBar": False})
                st.caption(tr(
                    "الخط المتقطع توقع النموذج، والخط العريض التوقع بعد طرح خطأ النموذج الحالي عند المحطة، ويتلاشى التصحيح تدريجياً خلال 12 ساعة. النقطة هي الرصد الحالي.",
                    "Dotted: model forecast. Bold: forecast after removing the station's current model error, fading out over 12 hours. Dot: current observation.",
                ))

        # ---------------- full table ----------------
        st.markdown(f"<div class='sec-mini'>{tr('جدول جميع المحطات', 'All stations')}</div>", unsafe_allow_html=True)
        only_live = st.toggle(tr("الرصد الحي فقط", "Live only"), key="obs_live_only")
        tbl = obs[obs["live"]] if only_live else obs
        full = pd.DataFrame({
            tr("المحطة", "Station"): tbl["label"],
            "WMO": tbl["wmo"].map(lambda v: f"{int(v)}" if pd.notna(v) else "—"),
            "ICAO": tbl["icao"].replace("", "—"),
            tr("المنطقة", "Region"): tbl["region"].map(lambda k: stations_ai.region_label(k, lang)),
            tr("المصدر", "Source"): tbl["source"].map(lambda s: tr("نموذج", "Model") if s == "MODEL" else s),
            tr("الحرارة °", "Temp °"): tbl["temp"].round(1),
            tr("الندى °", "Dew °"): tbl["dew"].round(1),
            tr("الرطوبة %", "RH %"): tbl["rh"].round(0),
            tr("الرياح كم/س", "Wind km/h"): tbl["wind"].round(0),
            tr("الاتجاه °", "Dir °"): tbl["wdir"].round(0),
            tr("الرؤية كم", "Vis km"): tbl["vis"].round(1),
            tr("الضغط", "Pressure"): tbl["pres"].round(1),
            tr("الطقس", "Weather"): tbl["wx"].map(lambda c: stations_ai.wx_label(c, lang)),
            tr("خطأ النموذج °", "Model err °"): tbl["err_temp"].round(1),
            tr("منشورة في WIS2", "On WIS2"): tbl["wis2"].map(lambda b: "✓" if b else ""),
        })
        st.dataframe(full, use_container_width=True, hide_index=True, height=420)
        st.download_button(tr("⬇️ تنزيل الجدول CSV", "⬇️ Download table CSV"), full.to_csv(index=False).encode("utf-8-sig"),
                           f"71wm_stations_{uae_now:%Y%m%d_%H%M}.csv", "text/csv")

        with st.expander(tr("التقارير الخام (METAR / SYNOP)", "Raw reports (METAR / SYNOP)")):
            raws = obs[obs["live"] & (obs["raw"] != "")]
            if raws.empty:
                st.caption(tr("لا توجد تقارير حية الآن.", "No live reports right now."))
            for _, r in raws.iterrows():
                st.code(f"{r['label']} ({r['source']})\n{r['raw']}", language=None)

        with st.expander(tr("مصادر البيانات ومنهجية المقارنة", "Data sources and method")):
            st.markdown(tr(
                "- **قائمة المحطات**: محطات المطارات بأرقامها في سجلات المعايير المناخية للمنظمة العالمية للأرصاد الجوية (NOAA/NCEI)، "
                "والمحطات الآلية التي ينشر المركز الوطني للأرصاد تقاريرها كل ساعة على نظام WIS2 بأرقامها ومواقعها، وشبكة المركز الوطني المنشورة في دراسة Branch وآخرين (2021). "
                "أرقام تلك الدراسة ليست أرقام WMO (بعضها أرقام محطات عُمانية)، فلا يُطابق بها أي رصد.\n"
                "- **الرصد الحي**: تقارير METAR للمطارات من aviationweather.gov كل 10 دقائق، وتقارير SYNOP للمحطات الآلية من المخزن العام لنظام WIS2 كل ساعة، وتقارير SYNOP من Ogimet عند توفرها. "
                "تُعدّ القراءة حية إذا لم يمض عليها أكثر من 3.5 ساعات.\n"
                "- **تقدير النموذج**: للمحطات التي لا يتوفر لها رصد حي تُعرض قيم النموذج العددي عند موقع المحطة نفسه، وتظهر باهتة على الخريطة.\n"
                "- **خطأ النموذج**: قيمة النموذج الحالية ناقص الرصد في المحطة نفسها. الموجب يعني أن النموذج أدفأ من الواقع.\n"
                "- **التوقع المصحَّح**: يُطرح خطأ النموذج الحالي من توقع الساعات القادمة ويتلاشى التصحيح خطياً خلال 12 ساعة.\n"
                "- أسماء عربية لأربع محطات (العجيلي، دمسة، قصيورة، رأس مشعيرب) مكتوبة بالنقل الصوتي ويُستحسن التحقق منها.",
                "- **Station list**: airport stations with their WMO numbers from WMO climate-normals records (NOAA/NCEI), the automatic stations whose hourly reports NCM publishes on WMO WIS2, "
                "with their numbers and positions, and the NCM network listed in Branch et al. (2021). That study's numbers are not WMO numbers (some are Omani stations), so no report is matched by them.\n"
                "- **Live observations**: airport METAR from aviationweather.gov every 10 minutes, hourly SYNOP of the automatic stations from the WIS2 global cache, and SYNOP from Ogimet when available. A reading counts as live if under 3.5 hours old.\n"
                "- **Model estimate**: where no live report exists, model values at the station's own position are shown, faded on the map.\n"
                "- **Model error**: model value now minus the observation at the same station; positive means the model is warmer.\n"
                "- **Corrected outlook**: the current error is removed from the next hours' forecast, fading linearly over 12 hours.",
            ))


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_marine() -> Tuple[bool, Any]:
    points = {
        "gulf_coast": (24.55, 54.40),
        "gulf_offshore": (25.40, 53.00),
        "oman_coast": (25.15, 56.42),
        "oman_offshore": (25.30, 57.20),
    }
    try:
        params = {
            "latitude": ",".join(str(v[0]) for v in points.values()),
            "longitude": ",".join(str(v[1]) for v in points.values()),
            "hourly": "wave_height,wave_period,sea_surface_temperature",
            "timezone": "Asia/Dubai",
            "forecast_days": 5,
        }
        response = om_get(om_url("marine"), params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        if isinstance(data, dict):
            data = [data]
        return True, dict(zip(points.keys(), data))
    except Exception as exc:
        return False, str(exc)


def sea_words(height: float) -> str:
    feet = height * 3.28084
    if feet < 1.5:
        return tr("هادئ", "calm")
    if feet < 3:
        return tr("خفيف الموج", "slight")
    if feet <= 5:
        return tr("متوسط الموج", "moderate")
    return tr("مضطرب", "rough")


def feet_phrase(meters: float) -> str:
    feet = max(1, round(meters * 3.28084)) if meters >= 0.2 else 1
    if lang == "ar":
        if feet <= 1:
            return "قدم"
        if feet == 2:
            return "قدمين"
        return f"{feet} أقدام"
    return "1 foot" if feet == 1 else f"{feet} feet"

def wave_range_text(min_m: float, max_m: float) -> str:
    """Professional wave height range according to standard classification."""
    lo = max(1, round(min_m * 3.28084))
    hi = max(lo, round(max_m * 3.28084))
    if hi <= 1:
        hi = 2
    if lo == hi:
        hi = lo + 1
    if lang == "ar":
        lo_txt = "قدم" if lo == 1 else ("قدمين" if lo == 2 else f"{lo} أقدام")
        hi_txt = "قدمين" if hi == 2 else f"{hi} أقدام"
        return f"{lo_txt} إلى {hi_txt}"
    return f"{lo} to {hi} feet"


def wind_words(direction: float, speed: float) -> str:
    names_ar = ["شمالية", "شمالية شرقية", "شرقية", "جنوبية شرقية", "جنوبية", "جنوبية غربية", "غربية", "شمالية غربية"]
    names_en = ["northerly", "northeasterly", "easterly", "southeasterly", "southerly", "southwesterly", "westerly", "northwesterly"]
    idx = int(((direction + 22.5) % 360) / 45)
    name = names_ar[idx] if lang == "ar" else names_en[idx]
    if speed < 15:
        force = tr("خفيفة", "light")
    elif speed < 30:
        force = tr("خفيفة إلى معتدلة", "light to moderate")
    elif speed < 40:
        force = tr("نشطة", "fresh")
    else:
        force = tr("قوية", "strong")
    return name, force


if _PAGE == "bulletin":
    st.markdown(
        f"<div class='sec-title'><span>📰</span>{tr('النشرة الجوية لخمسة أيام', 'Five-day weather bulletin')}</div>"
        f"<div class='sec-sub'>{tr(f'صدرت {uae_now:%H:%M} بتوقيت الإمارات · مبنية على نماذج ECMWF وGFS وICON (دورة {cycle}) مع الرصد الفعلي.', f'Issued {uae_now:%H:%M} UAE time · built from ECMWF, GFS and ICON (cycle {cycle}) with live observations.')}</div>",
        unsafe_allow_html=True,
    )
    marine_ok, marine = fetch_marine()
    if not marine_ok:
        st.warning(tr("تعذر جلب حالة البحر الآن؛ تُعرض النشرة دون فقرة البحر.", "Sea state unavailable; the bulletin is shown without the sea section."))

    def sea_range(day_date, keys):
        if not marine_ok:
            return None
        vals = []
        for key in keys:
            hourly = (marine.get(key) or {}).get("hourly") or {}
            for t, h in zip(hourly.get("time") or [], hourly.get("wave_height") or []):
                if h is not None and t.startswith(day_date.strftime("%Y-%m-%d")):
                    vals.append(float(h))
        return (min(vals), max(vals)) if vals else None

    date_of = {}
    for dt in timeline:
        date_of.setdefault(f"{DAYS_EN[dt.strftime('%A')]} {dt.strftime('%d')}", dt)

    texts = []
    prev_tmax = None
    first_hour = timeline[0].hour
    for i, date in enumerate(dates[:5]):
        day_rows = df[df["DateOnly"] == date] if not df.empty else pd.DataFrame()
        if day_rows.empty:
            continue
        nxt = dates[i + 1] if i + 1 < len(dates) else None
        night_rows = pd.concat([
            day_rows[day_rows["Hour"] >= 19],
            df[(df["DateOnly"] == nxt) & (df["Hour"] <= 8)] if nxt else day_rows.iloc[0:0],
        ])
        day_dt = date_of[date]
        seas = {"gulf": sea_range(day_dt, ("gulf_coast", "gulf_offshore")),
                "oman": sea_range(day_dt, ("oman_coast", "oman_offshore"))}
        day = bulletin.build_day(day_rows, night_rows, seas, lang, prev_tmax)
        # a partial first day (issued after the morning) has no comparable maximum
        prev_tmax = day["tmax_national"] if (i > 0 or first_hour <= 9) else None

        title = bulletin.date_title(day_dt, lang)
        when = tr("اليوم", "Today") if i == 0 else (tr("غداً", "Tomorrow") if i == 1 else "")
        if i == 0 and first_hour > 9:
            when = tr(f"بقية اليوم من الساعة {first_hour:02d}:00", f"Rest of today from {first_hour:02d}:00")
        texts.append(bulletin.as_text(title, day, lang))

        sea_html = "".join(
            f"<div class='bl-box'><div class='bl-label'>🌊 {tr('البحر في', 'Sea —')} {name}</div><p>{line}</p></div>"
            for name, line in day["sea"]
        )
        rows_html = "".join(
            f"<tr><td class='bl-reg'>{r['region']}</td><td data-l='{tr('حالة الطقس', 'Sky')}'>{r['sky']}</td>"
            f"<td data-l='{tr('الظواهر', 'Phenomena')}'>{r['phenomena'] or '—'}</td>"
            f"<td class='t-hi' data-l='{tr('العظمى', 'Max')}'>{r['tmax']}°</td><td class='t-lo' data-l='{tr('الصغرى', 'Min')}'>{r['tmin']}°</td>"
            f"<td data-l='{tr('الرطوبة', 'Humidity')}'><span dir='ltr'>{r['rh']}</span></td></tr>"
            for r in day["table"]
        )
        warn_html = ""
        if day["warnings"]:
            warn_html = (
                f"<div class='bl-warn'><div class='bl-label'>⚠️ {tr('تنبيهات', 'Advisories')}</div><ul>"
                + "".join(f"<li>{w}</li>" for w in day["warnings"]) + "</ul></div>"
            )
        card = f"""
<div class='bl-day' dir='{side}'>
  <div class='bl-head'><b>{title}</b>{f"<span class='bl-when'>{when}</span>" if when else ""}</div>
  <div class='bl-box bl-general'><div class='bl-label'>🌤️ {tr('الحالة العامة', 'General situation')}</div>
    <p>{' '.join(p for p in (day['general'], day['humidity'], day['trend']) if p)}</p></div>
  <div class='bl-grid'>
    <div class='bl-box'><div class='bl-label'>🧭 {tr('الرياح', 'Wind')}</div><p>{day['wind']}</p></div>
    {sea_html}
  </div>
  <table class='bl-table'>
    <thead><tr><th>{tr('المنطقة', 'Region')}</th><th>{tr('حالة الطقس', 'Sky')}</th><th>{tr('الظواهر', 'Phenomena')}</th>
    <th>{tr('العظمى', 'Max')}</th><th>{tr('الصغرى', 'Min')}</th><th>{tr('الرطوبة', 'Humidity')}</th></tr></thead>
    <tbody>{rows_html}</tbody>
  </table>
  {warn_html}
</div>"""
        if i == 0:
            st.markdown(card, unsafe_allow_html=True)
        else:
            with st.expander(f"{title}{' · ' + when if when else ''}", expanded=(i == 1)):
                st.markdown(card, unsafe_allow_html=True)

    AI_CTX["bulletin"] = "\n\n".join(texts[:2])

    if texts:
        st.download_button(
            tr("⬇️ تنزيل نص النشرة", "⬇️ Download bulletin text"),
            ("\n\n" + "─" * 30 + "\n\n").join(texts).encode("utf-8"),
            f"71wm_bulletin_{uae_now:%Y%m%d_%H%M}.txt", "text/plain",
        )
    else:
        st.warning(tr("لا تتوفر بيانات النماذج لإعداد النشرة الآن.", "Model data is not available to prepare the bulletin."))
    st.caption(tr(
        "نشرة آلية استرشادية تُعدّها منصة 71WM من مخرجات النماذج العددية، وليست صادرة عن المركز الوطني للأرصاد. "
        "حالة البحر وفق مقياس المنظمة العالمية للأرصاد الجوية، وارتفاع الموج بالقدم. الصغرى هي أدنى حرارة ليلة اليوم وحتى صباح اليوم التالي.",
        "An automated guidance bulletin prepared by 71WM from numerical model output; it is not issued by the National Center of Meteorology. "
        "Sea state follows the WMO scale, wave heights in feet. Minimum is the lowest temperature from that night to the next morning.",
    ))


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_uae_drivers() -> pd.DataFrame:
    points = {
        "بحر عُمان": (25.00, 57.20),
        "جبال الحجر": (25.30, 56.16),
        "أبوظبي": (24.45, 54.38),
        "العين": (24.21, 55.74),
    }
    rows = []
    for model in ("ecmwf_ifs", "icon_seamless", "gfs_seamless"):
        try:
            params = {
                "latitude": ",".join(str(v[0]) for v in points.values()),
                "longitude": ",".join(str(v[1]) for v in points.values()),
                "hourly": "surface_pressure,relative_humidity_2m,cape,precipitation_probability",
                "forecast_days": 3,
                "models": model,
                "timezone": "Asia/Dubai",
            }
            response = om_get(om_url("forecast"), params, timeout=30)
            if response.status_code != 200:
                continue
            payload = response.json()
            blocks = payload if isinstance(payload, list) else [payload]
            for name, block in zip(points, blocks):
                hourly = block.get("hourly") or {}
                pressure = hourly.get("surface_pressure") or []
                humid = hourly.get("relative_humidity_2m") or []
                cape = hourly.get("cape") or []
                rain = hourly.get("precipitation_probability") or []
                rows.append({
                    "model": model,
                    "place": name,
                    "pressure": min(pressure[:48]) if pressure else None,
                    "drop": (pressure[0] - min(pressure[:48])) if len(pressure) > 6 else 0,
                    "humidity": max(humid[:48]) if humid else None,
                    "cape": max(cape[:48]) if cape else None,
                    "rain": max(rain[:48]) if rain else None,
                })
        except Exception:
            continue
    return pd.DataFrame(rows)


OISST = "ncdcOisst21NrtAgg_LonPM180"
SEA_BOXES = {
    # key: (lat range, lon range, stride)
    "gulf": ((24.5, 27.5), (51.0, 56.0), 4),
    "oman": ((23.5, 25.5), (56.75, 59.5), 4),
    "arabian": ((12.0, 22.0), (58.0, 70.0), 8),
    "iod_w": ((-10.0, 10.0), (50.0, 70.0), 16),
    "iod_e": ((-10.0, 0.0), (90.0, 110.0), 16),
}
ERA5_POINTS = {"Abu Dhabi": (24.45, 54.38), "Dubai": (25.20, 55.27), "Al Ain": (24.21, 55.74),
               "Masafi": (25.32, 56.16), "Fujairah": (25.12, 56.33), "Madinat Zayed": (23.68, 53.70)}


def _get_text(url: str, timeout: int = 30) -> Tuple[bool, str]:
    try:
        r = requests.get(url, timeout=timeout, headers={"User-Agent": "71wm-weather/1.0"})
        if r.status_code != 200:
            return False, f"HTTP {r.status_code}"
        return True, r.text
    except Exception as exc:
        return False, str(exc)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def fetch_enso_index(kind: str) -> Tuple[bool, Any]:
    url = {"roni": "https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt",
           "oni": "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"}[kind]
    ok, text = _get_text(url)
    if not ok:
        return False, text
    df = climate_ai.parse_seasonal_index(text)
    return (True, df) if not df.empty else (False, "empty")


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def fetch_weekly_nino() -> Tuple[bool, Any]:
    ok, text = _get_text("https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for")
    if not ok:
        return False, text
    df = climate_ai.parse_weekly(text)
    return (True, df) if not df.empty else (False, "empty")


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def fetch_dmi() -> Tuple[bool, Any]:
    ok, text = _get_text("https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data")
    if not ok:
        return False, text
    df = climate_ai.parse_psl_monthly(text)
    return (True, df) if not df.empty else (False, "empty")


@st.cache_data(ttl=12 * 3600, show_spinner=False)
def fetch_sea_box(key: str) -> Tuple[bool, Any]:
    lat, lon, stride = SEA_BOXES[key]
    start = (utc_now() - timedelta(days=150)).strftime("%Y-%m-%dT12:00:00Z")
    ok, text = _get_text(climate_ai.erddap_url(OISST, start, lat, lon, stride), timeout=60)
    if not ok:
        return False, text
    df = climate_ai.box_series(climate_ai.parse_erddap_csv(text))
    return (True, df) if not df.empty else (False, "empty")


@st.cache_data(ttl=12 * 3600, show_spinner=False)
def fetch_sst_map() -> Tuple[bool, Any]:
    start = (utc_now() - timedelta(days=6)).strftime("%Y-%m-%dT12:00:00Z")
    ok, text = _get_text(climate_ai.erddap_url(OISST, start, (-30.0, 30.0), (-179.875, 179.875), 10,
                                               variables=("anom",)), timeout=60)
    if not ok:
        return False, text
    df = climate_ai.parse_erddap_csv(text)
    if df.empty:
        return False, "empty"
    df = df[df["time"] == df["time"].max()].dropna(subset=["anom"])
    return True, df


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def fetch_cyclones() -> Tuple[bool, Any]:
    to = utc_now()
    try:
        r = requests.get("https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH",
                         params={"eventlist": "TC", "fromdate": (to - timedelta(days=75)).strftime("%Y-%m-%d"),
                                 "todate": to.strftime("%Y-%m-%d")}, timeout=30)
        if r.status_code != 200:
            return False, f"HTTP {r.status_code}"
        return True, climate_ai.gdacs_storms(r.json())
    except Exception as exc:
        return False, str(exc)


@st.cache_data(ttl=7 * 24 * 3600, show_spinner=False)
def fetch_chirps_winters() -> Tuple[bool, Any]:
    """Nov–Apr UAE rainfall per winter from CHIRPS v2 (gauges + satellite), monthly since 1981."""
    url = ("https://coastwatch.pfeg.noaa.gov/erddap/griddap/chirps20GlobalMonthlyP05.csv?"
           "precip[(1981-01-01):1:(last)][(22.8):20:(26.0)][(51.8):20:(56.3)]")
    ok_t, text = _get_text(url, timeout=90)
    if not ok_t:
        return False, text
    try:
        winters = climate_ai.winter_totals_monthly(climate_ai.parse_erddap_csv(text))
        return (True, winters) if len(winters) >= 10 else (False, "too few winters")
    except Exception as exc:
        return False, str(exc)


@st.cache_data(ttl=7 * 24 * 3600, show_spinner=False)
def fetch_era5_rain() -> Tuple[bool, Any]:
    """Fallback: ERA5 daily rain at three points since 1991 (kept small to stay within API limits)."""
    end = (utc_now() - timedelta(days=7)).strftime("%Y-%m-%d")
    pts = {k: ERA5_POINTS[k] for k in ("Abu Dhabi", "Al Ain", "Masafi")}
    try:
        r = om_get(om_url("archive"), {
            "latitude": ",".join(str(v[0]) for v in pts.values()),
            "longitude": ",".join(str(v[1]) for v in pts.values()),
            "start_date": "1990-11-01", "end_date": end, "daily": "precipitation_sum", "timezone": "Asia/Dubai",
        }, timeout=90)
        if r.status_code != 200:
            return False, f"HTTP {r.status_code}"
        blocks = r.json()
        blocks = blocks if isinstance(blocks, list) else [blocks]
        frames = []
        for name, b in zip(pts, blocks):
            d = b.get("daily") or {}
            frames.append(pd.DataFrame({"date": d.get("time") or [], "rain": d.get("precipitation_sum") or [], "point": name}))
        out = pd.concat(frames, ignore_index=True)
        out["rain"] = pd.to_numeric(out["rain"], errors="coerce").fillna(0)
        return True, out
    except Exception as exc:
        return False, str(exc)


def gauge_svg(value: Optional[float], color: str) -> str:
    """Animated half-circle gauge from -3 to +3 °C."""
    v = 0.0 if value is None or pd.isna(value) else max(-3.0, min(3.0, float(value)))
    angle = (v + 3) / 6 * 180 - 90  # -90 (left) .. +90 (right)
    ticks = ""
    for t in (-3, -2, -1, 0, 1, 2, 3):
        a = math.radians((t + 3) / 6 * 180 - 180)
        x1, y1 = 150 + 112 * math.cos(a), 150 + 112 * math.sin(a)
        x2, y2 = 150 + 128 * math.cos(a), 150 + 128 * math.sin(a)
        xt, yt = 150 + 142 * math.cos(a), 150 + 142 * math.sin(a)
        ticks += (f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' stroke='#cbd5e1' stroke-width='2'/>"
                  f"<text x='{xt:.1f}' y='{yt + 4:.1f}' fill='#cbd5e1' font-size='12' text-anchor='middle'>{t:+d}</text>")
    return f"""
<svg viewBox='0 0 300 175' class='gauge'>
  <defs><linearGradient id='gg' x1='0' x2='1'>
    <stop offset='0' stop-color='#1d4ed8'/><stop offset='0.42' stop-color='#93c5fd'/>
    <stop offset='0.5' stop-color='#e2e8f0'/><stop offset='0.58' stop-color='#fca5a5'/><stop offset='1' stop-color='#b91c1c'/>
  </linearGradient></defs>
  <path d='M 30 150 A 120 120 0 0 1 270 150' fill='none' stroke='url(#gg)' stroke-width='18' stroke-linecap='round'/>
  {ticks}
  <g class='needle' style='--angle:{angle:.1f}deg'>
    <line x1='150' y1='150' x2='150' y2='46' stroke='#fff' stroke-width='4' stroke-linecap='round'/>
    <circle cx='150' cy='150' r='9' fill='{color}' stroke='#fff' stroke-width='3'/>
  </g>
</svg>"""


if _PAGE == "enso":
    st.markdown(
        f"<div class='sec-title'><span>🌊</span>{tr('مرصد المحيطات والمناخ', 'Ocean & climate observatory')}</div>"
        f"<div class='sec-sub'>{tr('النينيو وثنائي القطب في المحيط الهندي وحرارة بحارنا والأعاصير، وما تعنيه للإمارات بالأرقام.', 'El Niño, the Indian Ocean Dipole, our seas and cyclones — and what they mean for the UAE, in numbers.')}</div>",
        unsafe_allow_html=True,
    )
    with st.spinner(tr("يجمع 71WM بيانات المحيطات...", "71WM is gathering ocean data...")):
        ok_r, roni = fetch_enso_index("roni")
        ok_o, oni_df = fetch_enso_index("oni")
        ok_w, weekly = fetch_weekly_nino()
        ok_d, dmi = fetch_dmi()
        seas = {k: fetch_sea_box(k) for k in SEA_BOXES}
        ok_c, storms = fetch_cyclones()
    enso = roni if ok_r else (oni_df if ok_o else pd.DataFrame())
    index_name = "RONI" if ok_r else ("ONI" if ok_o else "—")
    roni_now = float(enso["anom"].iloc[-1]) if not enso.empty else None
    roni_season = f"{enso['season'].iloc[-1]}" if not enso.empty else ""
    roni_year = int(enso["year"].iloc[-1]) if not enso.empty else None
    weekly_now = float(weekly["n34"].iloc[-1]) if ok_w and not weekly.empty else None
    weekly_date = weekly["date"].iloc[-1] if ok_w and not weekly.empty else None

    def sea_now(key):
        ok_s, d = seas[key]
        if not ok_s or d.empty:
            return None
        last = d.tail(7)
        return float(last["sst"].mean()), float(last["anom"].mean())

    gulf_now, oman_now, arab_now = sea_now("gulf"), sea_now("oman"), sea_now("arabian")
    dmi_live = None
    if seas["iod_w"][0] and seas["iod_e"][0]:
        w_, e_ = seas["iod_w"][1].tail(7), seas["iod_e"][1].tail(7)
        if not w_.empty and not e_.empty:
            dmi_live = float(w_["anom"].mean() - e_["anom"].mean())
    dmi_monthly = float(dmi["value"].iloc[-1]) if ok_d and not dmi.empty else None
    dmi_now = dmi_live if dmi_live is not None else dmi_monthly
    active_arab = 0
    if ok_c and not storms.empty:
        recent = storms[storms["to"] >= pd.Timestamp(utc_now()) - pd.Timedelta(days=2)]
        active_arab = int((recent["lon"] < 77).sum())

    label, strength, ecolor = climate_ai.enso_phase(roni_now, lang)
    iod_label, iod_color = climate_ai.iod_phase(dmi_now, lang)

    # ---------------- hero ----------------
    def orb(title, value, sub, color):
        return (f"<div class='orb'><div class='orb-t'>{title}</div><div class='orb-v' style='color:{color}' dir='ltr'>{value}</div>"
                f"<div class='orb-s'>{sub}</div></div>")

    season_txt = (climate_ai.SEASON_AR.get(roni_season, roni_season) if lang == "ar" else roni_season)
    orbs = orb(index_name, f"{roni_now:+.2f}°" if roni_now is not None else "—", f"{season_txt} {roni_year or ''}", ecolor)
    orbs += orb(tr("نينيو 3.4 أسبوعي", "Weekly Niño 3.4"), f"{weekly_now:+.1f}°" if weekly_now is not None else "—",
                f"{weekly_date:%d/%m}" if weekly_date is not None else "", ecolor)
    orbs += orb(tr("ثنائي القطب الهندي", "Indian Ocean Dipole"), f"{dmi_now:+.2f}°" if dmi_now is not None else "—", iod_label, iod_color)
    orbs += orb(tr("الخليج العربي", "Arabian Gulf"), f"{gulf_now[0]:.1f}°" if gulf_now else "—",
                (f"{gulf_now[1]:+.1f}° " + tr("عن المعدل", "vs normal")) if gulf_now else "", "#38bdf8")
    st.markdown(
        f"""<div class='enso-hero' dir='{side}'>
  <svg class='waves' viewBox='0 0 1200 120' preserveAspectRatio='none'>
    <path class='w1' d='M0,60 C150,100 350,20 600,60 C850,100 1050,20 1200,60 L1200,120 L0,120 Z'/>
    <path class='w2' d='M0,70 C200,30 400,110 600,70 C800,30 1000,110 1200,70 L1200,120 L0,120 Z'/>
  </svg>
  <div class='hero-grid'>
    <div class='hero-left'>
      <div class='hero-kicker'>{tr('حالة المحيط الهادئ الآن', 'Pacific state now')}</div>
      <div class='hero-phase' style='color:{ecolor};text-shadow:0 0 28px {ecolor}88'>{label}</div>
      <div class='hero-strength'>{strength}</div>
      {gauge_svg(roni_now, ecolor)}
    </div>
    <div class='hero-orbs'>{orbs}</div>
  </div>
</div>""",
        unsafe_allow_html=True,
    )

    # ---------------- link to UAE rainfall (computed first, used by the smart read) ----------------
    link, stats, rain_source = pd.DataFrame(), {}, ""
    if not enso.empty:
        ok_ch, winters = fetch_chirps_winters()
        if ok_ch:
            rain_source = "CHIRPS"
        else:
            ok_e, era5 = fetch_era5_rain()
            if ok_e:
                winters, rain_source = climate_ai.winter_totals(era5), "ERA5"
        if rain_source:
            link = climate_ai.link_table(winters, enso, dmi if ok_d else None)
            stats = climate_ai.link_stats(link)

    read = climate_ai.smart_read(lang, roni_now, roni_season, weekly_now, dmi_now, gulf_now, arab_now,
                                 stats, uae_now.month, active_arab, rain_source or "ERA5")
    AI_CTX["ocean"] = read["headline"] + "\n" + "\n".join(read["bullets"])
    st.markdown(
        f"""<div class='ai-card' dir='{side}'>
  <div class='ai-top'><span class='ai-tag'>✨ {tr('القراءة العلمية لـ 71WM', '71WM scientific read')}</span>
  <span class='ai-conf' style='background:{ecolor}'>{label} {strength}</span></div>
  <p class='ai-head'>{read['headline']}</p>
  <ul>{''.join(f'<li>{b}</li>' for b in read['bullets'])}</ul>
</div>""",
        unsafe_allow_html=True,
    )

    # ---------------- global ocean pulse ----------------
    st.markdown(f"<div class='sec-mini'>{tr('نبض المحيطات المدارية', 'Tropical ocean pulse')}</div>", unsafe_allow_html=True)
    ok_m, sstmap = fetch_sst_map()
    if ok_m:
        gm = go.Figure(go.Scattergeo(
            lat=sstmap["latitude"], lon=sstmap["longitude"], mode="markers",
            marker=dict(symbol="square", size=7.5, color=sstmap["anom"], colorscale="RdBu_r", cmin=-3, cmax=3,
                        colorbar=dict(title="°C", thickness=12, len=0.7)),
            hovertemplate="%{lat:.1f}, %{lon:.1f}<br>%{marker.color:+.1f}°C<extra></extra>", showlegend=False,
        ))
        boxes = [
            ("Niño 3.4", tr("نينيو 3.4", "Niño 3.4"), (-5, 5), (-170, -120), "#111827"),
            ("IOD W", tr("ثنائي القطب غرب", "Dipole west"), (-10, 10), (50, 70), "#7c2d12"),
            ("IOD E", tr("ثنائي القطب شرق", "Dipole east"), (-10, 0), (90, 110), "#164e63"),
            ("Arabian", tr("بحر العرب", "Arabian Sea"), (12, 22), (58, 70), "#7c3aed"),
        ]
        for _, name, la, lo, colr in boxes:
            gm.add_trace(go.Scattergeo(lat=[la[0], la[0], la[1], la[1], la[0]], lon=[lo[0], lo[1], lo[1], lo[0], lo[0]],
                                       mode="lines", line=dict(color=colr, width=2.5), name=name, hoverinfo="name"))
            gm.add_trace(go.Scattergeo(lat=[la[1] + 3], lon=[(lo[0] + lo[1]) / 2], mode="text", text=[name],
                                       textfont=dict(size=12, color=colr), showlegend=False, hoverinfo="skip"))
        gm.add_trace(go.Scattergeo(lat=[24.4], lon=[54.4], mode="markers+text", text=[tr("الإمارات", "UAE")],
                                   textposition="top center", marker=dict(size=11, color="#d4af37", symbol="star"),
                                   showlegend=False))
        gm.update_geos(projection_type="natural earth", showland=True, landcolor="#e5e7eb", showocean=True, oceancolor="#f8fafc",
                       lataxis_range=[-35, 40], lonaxis_range=[30, 290], showcountries=False, coastlinecolor="#94a3b8")
        gm.update_layout(height=430, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)",
                         legend=dict(orientation="h", y=-0.02))
        st.plotly_chart(gm, use_container_width=True, config={"displayModeBar": False})
        st.caption(tr(
            f"شذوذ حرارة سطح البحر ليوم {sstmap['time'].max():%d/%m/%Y} من بيانات OISST v2.1 (الأحمر أدفأ من المعتاد، الأزرق أبرد). المعدل المرجعي 1971–2000.",
            f"Sea-surface temperature anomaly for {sstmap['time'].max():%d/%m/%Y} from OISST v2.1 (red warmer, blue cooler than normal). Baseline 1971–2000.",
        ))
    else:
        st.caption(tr("خريطة حرارة المحيطات غير متاحة الآن.", "Ocean temperature map unavailable right now."))

    # ---------------- indices ----------------
    st.markdown(f"<div class='sec-mini'>{tr('المؤشرات والتوقع', 'Indices and outlook')}</div>", unsafe_allow_html=True)
    t_now, t_hist, t_week, t_iod = st.tabs([
        tr("التوقع للأشهر القادمة", "Months ahead"), tr("السجل منذ 1950", "Record since 1950"),
        tr("القراءات الأسبوعية", "Weekly readings"), tr("ثنائي القطب الهندي", "Indian Ocean Dipole"),
    ])
    with t_now:
        if enso.empty:
            st.info(tr("مؤشر النينيو غير متاح الآن.", "ENSO index unavailable right now."))
        else:
            fc = climate_ai.analog_forecast(enso)
            recent = enso[enso["date"] >= enso["date"].max() - pd.DateOffset(years=6)]
            fig = go.Figure()
            fig.add_hrect(y0=0.5, y1=4, fillcolor="#fee2e2", opacity=0.55, line_width=0)
            fig.add_hrect(y0=-4, y1=-0.5, fillcolor="#dbeafe", opacity=0.55, line_width=0)
            fig.add_trace(go.Bar(x=recent["date"], y=recent["anom"], name=index_name,
                                 marker_color=["#dc2626" if v >= 0.5 else "#2563eb" if v <= -0.5 else "#94a3b8" for v in recent["anom"]]))
            if fc:
                for path in fc["paths"]:
                    fig.add_trace(go.Scatter(x=fc["dates"], y=path, mode="lines", line=dict(color="rgba(100,116,139,.25)", width=1),
                                             showlegend=False, hoverinfo="skip"))
                fig.add_trace(go.Scatter(x=fc["dates"] + fc["dates"][::-1], y=list(fc["p90"]) + list(fc["p10"])[::-1],
                                         fill="toself", fillcolor="rgba(212,175,55,.18)", line=dict(width=0),
                                         name=tr("نطاق 10–90٪", "10–90% range"), hoverinfo="skip"))
                fig.add_trace(go.Scatter(x=fc["dates"], y=fc["mean"], mode="lines+markers", line=dict(color="#b45309", width=3.5),
                                         name=tr("توقع التماثل التاريخي", "Historical-analog outlook")))
            fig.update_layout(height=420, margin=dict(l=8, r=8, t=10, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                              yaxis=dict(title="°C", gridcolor="#eef2f7", zeroline=True, zerolinecolor="#64748b"),
                              legend=dict(orientation="h", y=-0.15), font=dict(size=13), bargap=0.15)
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            if fc:
                probs = fc["probs"]
                cells = ""
                for dte, p in list(zip(fc["dates"], probs))[:6]:
                    mlabel = f"{dte:%m/%Y}"
                    cells += (f"<div class='prob-col'><div class='prob-bar'>"
                              f"<i style='height:{p['nino'] * 100:.0f}%;background:#dc2626'></i>"
                              f"<i style='height:{p['neutral'] * 100:.0f}%;background:#cbd5e1'></i>"
                              f"<i style='height:{p['nina'] * 100:.0f}%;background:#2563eb'></i></div>"
                              f"<b>{p['nino'] * 100:.0f}%</b><span>{mlabel}</span></div>")
                st.markdown(
                    f"<div class='prob-wrap' dir='ltr'>{cells}</div>"
                    f"<div class='prob-legend' dir='{side}'><span style='color:#dc2626'>■ {tr('نينيو', 'El Niño')}</span> "
                    f"<span style='color:#94a3b8'>■ {tr('محايد', 'Neutral')}</span> <span style='color:#2563eb'>■ {tr('نينيا', 'La Niña')}</span></div>",
                    unsafe_allow_html=True,
                )
                yrs = ("، " if lang == "ar" else ", ").join(str(y) for y in fc["analog_years"])
                st.caption(tr(
                    f"توقع إحصائي من 71WM بطريقة التماثل التاريخي: أقرب {len(fc['analog_years'])} مسارات ماضية للمؤشر في الوقت نفسه من السنة (السنوات: {yrs})، وما تلاها. للتوقع الرسمي راجع مركز التنبؤ المناخي الأمريكي والمنظمة العالمية للأرصاد الجوية.",
                    f"71WM statistical outlook by historical analogs: the {len(fc['analog_years'])} past index paths most like today at the same time of year (years: {yrs}) and what followed. For the official outlook see NOAA CPC and the WMO.",
                ))
    with t_hist:
        if not enso.empty:
            fig = go.Figure(go.Bar(x=enso["date"], y=enso["anom"],
                                   marker_color=["#dc2626" if v >= 0.5 else "#2563eb" if v <= -0.5 else "#cbd5e1" for v in enso["anom"]],
                                   name=index_name, hovertemplate="%{x|%Y-%m}: %{y:+.2f}°<extra></extra>"))
            for c in climate_ai.CYCLONES:
                when = pd.Timestamp(c.year, c.month, 15)
                fig.add_trace(go.Scatter(x=[when], y=[3.1], mode="markers+text", text=[c.name_ar if lang == "ar" else c.name],
                                         textposition="top center", marker=dict(symbol="triangle-down", size=11, color="#7c3aed"),
                                         showlegend=False, hovertemplate=(c.note_ar if lang == "ar" else c.note_en) + "<extra></extra>"))
            for when, ar_t, en_t in climate_ai.UAE_EVENTS:
                fig.add_trace(go.Scatter(x=[when], y=[-3.1], mode="markers+text", text=[tr(ar_t, en_t)], textposition="bottom center",
                                         marker=dict(symbol="triangle-up", size=11, color="#0e7490"), showlegend=False))
            fig.update_layout(height=430, margin=dict(l=8, r=8, t=30, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                              yaxis=dict(title="°C", range=[-3.8, 3.8], gridcolor="#eef2f7"), font=dict(size=12), bargap=0)
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            st.caption(tr("المثلثات البنفسجية أعاصير أثّرت على عُمان والمنطقة، والزرقاء أحداث مطرية بارزة في الإمارات.",
                          "Purple triangles: cyclones that affected Oman and the region. Teal: notable UAE rain events."))
    with t_week:
        if ok_w:
            wk = weekly[weekly["date"] >= weekly["date"].max() - pd.DateOffset(weeks=78)]
            fig = go.Figure()
            for col, name, colr in (("n12", "Niño 1+2", "#f97316"), ("n3", "Niño 3", "#ef4444"), ("n34", "Niño 3.4", "#7f1d1d"), ("n4", "Niño 4", "#a855f7")):
                fig.add_trace(go.Scatter(x=wk["date"], y=wk[col], name=name, mode="lines",
                                         line=dict(color=colr, width=3.5 if col == "n34" else 1.8)))
            fig.add_hline(y=0.5, line_dash="dot", line_color="#dc2626")
            fig.add_hline(y=-0.5, line_dash="dot", line_color="#2563eb")
            fig.update_layout(height=380, margin=dict(l=8, r=8, t=10, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                              yaxis=dict(title="°C", gridcolor="#eef2f7"), legend=dict(orientation="h", y=-0.15), hovermode="x unified")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            st.caption(tr("مناطق نينيو الأربع من الشرق (1+2 قرب أمريكا الجنوبية) إلى الغرب (4 في وسط المحيط). المعدل المرجعي 1991–2020.",
                          "The four Niño regions from east (1+2 off South America) to west (4, central Pacific). Baseline 1991–2020."))
        else:
            st.info(tr("القراءات الأسبوعية غير متاحة الآن.", "Weekly readings unavailable right now."))
    with t_iod:
        fig = go.Figure()
        if ok_d:
            dd = dmi[dmi["date"] >= dmi["date"].max() - pd.DateOffset(years=12)]
            fig.add_trace(go.Bar(x=dd["date"], y=dd["value"], name=tr("شهري (HadISST)", "Monthly (HadISST)"),
                                 marker_color=["#ea580c" if v >= 0.4 else "#0891b2" if v <= -0.4 else "#cbd5e1" for v in dd["value"]]))
        if seas["iod_w"][0] and seas["iod_e"][0]:
            mw = seas["iod_w"][1].set_index("time")["anom"]
            me = seas["iod_e"][1].set_index("time")["anom"]
            live_series = (mw - me).dropna().rolling(7, min_periods=3).mean()
            fig.add_trace(go.Scatter(x=live_series.index, y=live_series.values, name=tr("يومي آني (OISST)", "Daily live (OISST)"),
                                     line=dict(color="#111827", width=2.5)))
        fig.add_hline(y=0.4, line_dash="dot", line_color="#ea580c")
        fig.add_hline(y=-0.4, line_dash="dot", line_color="#0891b2")
        fig.update_layout(height=380, margin=dict(l=8, r=8, t=10, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                          yaxis=dict(title="°C", gridcolor="#eef2f7"), legend=dict(orientation="h", y=-0.15))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.caption(tr(
            "ثنائي القطب = شذوذ حرارة غرب المحيط الهندي (50–70° شرقاً) ناقص شرقه (90–110° شرقاً). الموجب يدفئ بحر العرب ويرتبط بنشاط إعصاري أعلى.",
            "Dipole = western Indian Ocean anomaly (50–70°E) minus eastern (90–110°E). Positive warms the Arabian Sea and goes with more cyclone activity.",
        ))

    # ---------------- UAE link ----------------
    st.markdown(f"<div class='sec-mini'>{tr('الرابط مع أمطار الإمارات', 'Link to UAE rainfall')}</div>", unsafe_allow_html=True)
    if not stats:
        why = tr("مؤشر النينيو غير متاح", "ENSO index unavailable") if enso.empty else tr("أرشيف الأمطار غير متاح", "rain archive unavailable")
        st.info(tr(f"تعذر حساب الرابط الآن ({why}). أعد فتح التبويب بعد دقائق.", f"Could not compute the link now ({why}). Try again in a few minutes."))
    else:
        lc1, lc2 = st.columns([3, 2])
        with lc1:
            colors = link["phase"].map({"nino": "#dc2626", "nina": "#2563eb", "neutral": "#94a3b8"})
            sc = go.Figure(go.Scatter(
                x=link["enso"], y=link["rain"], mode="markers+text", text=link["winter"].astype(str), textposition="top center",
                textfont=dict(size=9, color="#475569"), marker=dict(size=11, color=colors, line=dict(color="#fff", width=1)),
                hovertemplate=tr("شتاء %{text}", "Winter %{text}") + "<br>%{x:+.2f}° · %{y:.0f} mm<extra></extra>", showlegend=False,
            ))
            m, b0 = np.polyfit(link["enso"], link["rain"], 1)
            xs = np.linspace(link["enso"].min(), link["enso"].max(), 20)
            sc.add_trace(go.Scatter(x=xs, y=m * xs + b0, mode="lines", line=dict(color="#b45309", dash="dash"), showlegend=False, hoverinfo="skip"))
            if roni_now is not None:
                sc.add_vline(x=roni_now, line_color=ecolor, line_width=3,
                             annotation_text=tr("الآن", "Now"), annotation_position="top")
            sc.add_hline(y=stats["median"], line_dash="dot", line_color="#64748b")
            sc.update_layout(height=430, margin=dict(l=8, r=8, t=24, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                             xaxis=dict(title=f"{index_name} {tr('(نوفمبر–يناير)', '(NDJ)')}", gridcolor="#eef2f7", zeroline=True),
                             yaxis=dict(title=tr("أمطار نوفمبر–أبريل (ملم)", "Nov–Apr rainfall (mm)"), gridcolor="#eef2f7"), font=dict(size=13))
            st.plotly_chart(sc, use_container_width=True, config={"displayModeBar": False})
        with lc2:
            comp = stats["comp"]
            names = {"nino": tr("نينيو", "El Niño"), "neutral": tr("محايد", "Neutral"), "nina": tr("نينيا", "La Niña")}
            colmap = {"nino": "#dc2626", "neutral": "#94a3b8", "nina": "#2563eb"}
            order_ = [k for k in ("nino", "neutral", "nina") if k in comp.index]
            cb = go.Figure(go.Bar(
                x=[names[k] for k in order_], y=[comp.loc[k, "anom"] for k in order_], marker_color=[colmap[k] for k in order_],
                text=[f"{comp.loc[k, 'anom']:+.0f}%<br>({int(comp.loc[k, 'n'])})" for k in order_], textposition="outside",
            ))
            cb.update_layout(height=300, margin=dict(l=8, r=8, t=30, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                             title=dict(text=tr("انحراف الأمطار عن المعدل", "Rainfall vs average"), font=dict(size=14)),
                             yaxis=dict(title="%", gridcolor="#eef2f7", zeroline=True, zerolinecolor="#334155"), font=dict(size=13))
            st.plotly_chart(cb, use_container_width=True, config={"displayModeBar": False})
            r_txt = f"r = {stats['r_enso']:+.2f}"
            if stats.get("r_iod") is not None:
                r_txt += f" · {tr('ثنائي القطب', 'dipole')} r = {stats['r_iod']:+.2f}"
            st.markdown(
                f"<div class='bl-box' dir='{side}'><p><b>{tr('قوة العلاقة', 'Strength of the link')}:</b> <span dir='ltr'>{r_txt}</span> "
                f"{tr('على', 'over')} {stats['n']} {tr('شتاءً', 'winters')}. "
                f"{tr('العلاقة', 'The link is')} {tr('دالة إحصائياً', 'statistically significant') if stats['sig_enso'] else tr('ضعيفة وغير دالة إحصائياً', 'weak and not significant')}.</p></div>",
                unsafe_allow_html=True,
            )

        # ENSO x IOD matrix from the same data
        if link["iod"].notna().sum() >= 10:
            lk = link.dropna(subset=["iod"]).copy()
            lk["iodp"] = np.where(lk["iod"] >= 0.4, "pos", np.where(lk["iod"] <= -0.4, "neg", "neu"))
            cur_e = None if roni_now is None else ("nino" if roni_now >= 0.5 else "nina" if roni_now <= -0.5 else "neutral")
            cur_i = None if dmi_now is None else ("pos" if dmi_now >= 0.4 else "neg" if dmi_now <= -0.4 else "neu")
            iod_names = {"pos": tr("ثنائي قطب موجب", "Positive dipole"), "neu": tr("ثنائي قطب محايد", "Neutral dipole"),
                         "neg": tr("ثنائي قطب سالب", "Negative dipole")}
            grid_html = "<div class='mx-grid'><div></div>" + "".join(f"<div class='mx-h'>{iod_names[i]}</div>" for i in ("neg", "neu", "pos"))
            for e_ in ("nino", "neutral", "nina"):
                grid_html += f"<div class='mx-h'>{names[e_]}</div>"
                for i_ in ("neg", "neu", "pos"):
                    cell = lk[(lk["phase"] == e_) & (lk["iodp"] == i_)]
                    here = " mx-now" if (e_ == cur_e and i_ == cur_i) else ""
                    if cell.empty:
                        grid_html += f"<div class='mx-c{here}'><span>—</span><small>{tr('لا حالات', 'no cases')}</small></div>"
                        continue
                    a = cell["anom_pct"].mean()
                    bg = "#fee2e2" if a <= -15 else "#dcfce7" if a >= 15 else "#f1f5f9"
                    grid_html += (f"<div class='mx-c{here}' style='background:{bg}'><span dir='ltr'>{a:+.0f}%</span>"
                                  f"<small>{len(cell)} {tr('شتاء', 'winters')}</small>"
                                  + (f"<em>{tr('أنت هنا', 'You are here')}</em>" if here else "") + "</div>")
            grid_html += "</div>"
            st.markdown(f"<div class='bl-label' style='margin-top:8px'>{tr('أمطار الشتاء حسب النينيو وثنائي القطب معاً', 'Winter rain by ENSO and dipole together')}</div>"
                        f"<div dir='{side}'>{grid_html}</div>", unsafe_allow_html=True)

        try:
            alm = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "climate_yearly_almanac_till_dec_20252.csv"), header=1)
            rec = climate_ai.records_by_phase(alm, enso)
            if not rec.empty:
                parts = []
                for k in ("nino", "neutral", "nina"):
                    if k in rec.index and rec.loc[k, "winters"] > 0:
                        parts.append(f"<b>{names[k]}</b>: " + tr(f"بمعدل {rec.loc[k, 'per_winter']:.1f} رقماً قياسياً لكل شتاء", f"{rec.loc[k, 'per_winter']:.1f} records per winter")
                                     + f" ({int(rec.loc[k, 'records'])} / {int(rec.loc[k, 'winters'])})")
                st.markdown(
                    f"<div class='bl-box' dir='{side}' style='margin-top:10px'><div class='bl-label'>📚 {tr('من سجلات الدولة', 'From national records')}</div>"
                    f"<p>{tr('الأرقام القياسية اليومية للأمطار (2003–2025) في أشهر نوفمبر–أبريل، موزعة حسب حالة المحيط في ذلك الشتاء:', 'Daily rainfall records (2003–2025) in Nov–Apr, by the ENSO state of that winter:')}<br>"
                    + " · ".join(parts) + "</p></div>",
                    unsafe_allow_html=True,
                )
        except Exception:
            pass
        if rain_source == "CHIRPS":
            st.caption(tr(
                f"الأمطار من CHIRPS v2 (مقاييس المطر مع رصد الأقمار الصناعية) لشبكة نقاط تغطي الدولة، لـ {stats['n']} شتاءً منذ 1981/82. الارتباط لا يعني السببية.",
                f"Rainfall from CHIRPS v2 (rain gauges blended with satellite estimates) over a grid of UAE points, {stats['n']} winters since 1981/82. Correlation is not causation.",
            ))
        else:
            st.caption(tr(
                "الأمطار من إعادة التحليل ERA5 (عبر Open-Meteo) لثلاث نقاط في الدولة منذ شتاء 1990/91 (مصدر احتياطي). ERA5 تقدير شبكي قد يختلف عن مقاييس المحطات، والارتباط لا يعني السببية.",
                "Rainfall from the ERA5 reanalysis (via Open-Meteo) at three UAE points since winter 1990/91 (fallback source). ERA5 is a gridded estimate; correlation is not causation.",
            ))

    # ---------------- our seas ----------------
    st.markdown(f"<div class='sec-mini'>{tr('حرارة بحارنا', 'Our seas')}</div>", unsafe_allow_html=True)
    sea_names = {"gulf": tr("الخليج العربي", "Arabian Gulf"), "oman": tr("بحر عُمان", "Sea of Oman"), "arabian": tr("بحر العرب", "Arabian Sea")}
    sea_colors = {"gulf": "#0ea5e9", "oman": "#14b8a6", "arabian": "#7c3aed"}
    mc = st.columns(3)
    for col_, key in zip(mc, ("gulf", "oman", "arabian")):
        ok_s, d = seas[key]
        if not ok_s or d.empty:
            col_.metric(sea_names[key], "—", tr("غير متاح", "n/a"), delta_color="off")
            continue
        last = d.tail(7)
        hw = climate_ai.heatwave_days(d["anom"], 1.0)
        col_.metric(sea_names[key], f"{last['sst'].mean():.1f}°C", f"{last['anom'].mean():+.1f}° " + tr("عن المعدل", "vs normal"),
                    delta_color="inverse")
        if hw >= 5:
            col_.markdown(f"<span class='src-chip' style='background:#fff1f2;border-color:#fecdd3;color:#9f1239'>🔥 {tr('موجة حر بحرية منذ', 'Marine heatwave for')} {hw} {tr('يوماً', 'days')}</span>",
                          unsafe_allow_html=True)
    sfig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08, row_heights=[0.55, 0.45])
    for key in ("gulf", "oman", "arabian"):
        ok_s, d = seas[key]
        if ok_s and not d.empty:
            sfig.add_trace(go.Scatter(x=d["time"], y=d["sst"], name=sea_names[key], line=dict(color=sea_colors[key], width=2.5)), row=1, col=1)
            sfig.add_trace(go.Scatter(x=d["time"], y=d["anom"], name=sea_names[key], line=dict(color=sea_colors[key], width=2), showlegend=False), row=2, col=1)
    sfig.add_hline(y=26.5, line_dash="dot", line_color="#7c3aed", row=1, col=1,
                   annotation_text=tr("عتبة الأعاصير 26.5°", "Cyclone threshold 26.5°"), annotation_position="top left")
    sfig.add_hline(y=0, line_color="#334155", row=2, col=1)
    sfig.update_yaxes(title_text="°C", row=1, col=1, gridcolor="#eef2f7")
    sfig.update_yaxes(title_text=tr("الشذوذ °", "Anomaly °"), row=2, col=1, gridcolor="#eef2f7")
    sfig.update_layout(height=480, margin=dict(l=8, r=8, t=10, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                       legend=dict(orientation="h", y=-0.1), hovermode="x unified", font=dict(size=13))
    st.plotly_chart(sfig, use_container_width=True, config={"displayModeBar": False})
    st.caption(tr("آخر 150 يوماً من OISST v2.1 (متوسط كل منطقة). موجة الحر البحرية هنا تبسيط: 5 أيام متتالية فأكثر بشذوذ لا يقل عن +1°.",
                  "Last 150 days of OISST v2.1 (area mean). Marine heatwave is simplified here: 5+ consecutive days at +1° or more."))

    # ---------------- cyclones ----------------
    st.markdown(f"<div class='sec-mini'>{tr('الأعاصير المدارية', 'Tropical cyclones')}</div>", unsafe_allow_html=True)
    cy1, cy2 = st.columns([3, 2])
    with cy1:
        cmap = go.Figure()
        if ok_c and not storms.empty:
            colors_a = storms["alert"].map({"Red": "#dc2626", "Orange": "#f97316", "Green": "#16a34a"}).fillna("#64748b")
            cmap.add_trace(go.Scattergeo(
                lat=storms["lat"], lon=storms["lon"], mode="markers+text", text=storms["name"], textposition="top center",
                marker=dict(size=(storms["wind"].fillna(60) / 9).clip(8, 26), color=colors_a, line=dict(color="#fff", width=1.5), symbol="circle"),
                customdata=storms[["wind", "country"]].fillna("").values,
                hovertemplate="<b>%{text}</b><br>%{customdata[0]:.0f} km/h · %{customdata[1]}<extra></extra>", showlegend=False,
            ))
        if arab_now:
            cmap.add_trace(go.Scattergeo(lat=[12, 12, 22, 22, 12], lon=[58, 70, 70, 58, 58], mode="lines",
                                         line=dict(color="#7c3aed", width=2), name=tr("منطقة رصد بحر العرب", "Arabian Sea box"), hoverinfo="name"))
        cmap.add_trace(go.Scattergeo(lat=[24.4], lon=[54.4], mode="markers", marker=dict(size=12, color="#d4af37", symbol="star"),
                                     name=tr("الإمارات", "UAE")))
        cmap.update_geos(projection_type="mercator", lataxis_range=[-2, 32], lonaxis_range=[42, 98], showland=True,
                         landcolor="#e5e7eb", showocean=True, oceancolor="#eff6ff", showcountries=True, countrycolor="#cbd5e1")
        cmap.update_layout(height=430, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h", y=-0.02))
        st.plotly_chart(cmap, use_container_width=True, config={"displayModeBar": False})
        if ok_c:
            n_recent = len(storms)
            st.caption(tr(f"الأنظمة المدارية في شمال المحيط الهندي خلال آخر 75 يوماً من نظام GDACS (آخر موقع مسجّل): {n_recent}.",
                          f"Tropical systems in the North Indian Ocean in the last 75 days from GDACS (last reported position): {n_recent}."))
        else:
            st.caption(tr("بيانات الأعاصير غير متاحة الآن.", "Cyclone data unavailable right now."))
    with cy2:
        cards = ""
        for c in reversed(climate_ai.CYCLONES):
            when = pd.Timestamp(c.year, c.month, 15)
            e_v = climate_ai.index_at(enso, when)
            d_v = climate_ai.index_at(dmi, when) if ok_d else None
            e_lab, _, e_col = climate_ai.enso_phase(e_v, lang)
            i_lab, i_col = climate_ai.iod_phase(d_v, lang)
            cards += (f"<div class='cy-card'><div class='cy-top'><b>🌀 {c.name_ar if lang == 'ar' else c.name}</b><span>{c.month:02d}/{c.year}</span></div>"
                      f"<p>{c.note_ar if lang == 'ar' else c.note_en}</p>"
                      f"<div class='cy-tags'><span style='background:{e_col}'>{e_lab}{f' <bdi>{e_v:+.1f}°</bdi>' if e_v is not None else ''}</span>"
                      f"<span style='background:{i_col}'>{tr('ثنائي القطب', 'Dipole')} {i_lab}{f' <bdi>{d_v:+.1f}°</bdi>' if d_v is not None else ''}</span></div></div>")
        st.markdown(f"<div class='cy-list' dir='{side}'>{cards}</div>", unsafe_allow_html=True)

    # ---------------- local drivers (kept from the previous version) ----------------
    with st.expander(tr("🔭 العوامل المحلية خلال 3 أيام", "🔭 Local drivers, next 3 days")):
        drivers = fetch_uae_drivers()
        if drivers.empty:
            st.info(tr("تعذر جلب مراقبة المنخفض والرطوبة الآن.", "Could not load the low and moisture monitor now."))
        else:
            def avg(place, col):
                hit = drivers[drivers["place"] == place][col].dropna()
                return float(hit.mean()) if not hit.empty else 0
            oman_h = avg("بحر عُمان", "humidity")
            hajar_cape = avg("جبال الحجر", "cape")
            hajar_rain = avg("جبال الحجر", "rain")
            low_score = max(avg("أبوظبي", "drop"), avg("العين", "drop"))
            d1, d2, d3 = st.columns(3)
            d1.metric(tr("اقتراب منخفض", "Approaching low"), tr("محتمل", "Possible") if low_score >= 2 else tr("غير واضح", "Not clear"), f"{low_score:.1f} hPa")
            d2.metric(tr("رطوبة بحر عُمان", "Sea of Oman humidity"), f"{oman_h:.0f}%", tr("مرتفعة", "High") if oman_h >= 70 else tr("معتدلة", "Moderate"))
            d3.metric(tr("رفع الحجر", "Hajar lift"), f"{hajar_cape:.0f}", f"{hajar_rain:.0f}%")

    with st.expander(tr("📖 المصادر والمنهجية", "📖 Sources and method")):
        st.markdown(tr(
            "- **مؤشر النينيو**: المؤشر النسبي RONI من مركز التنبؤ المناخي الأمريكي، وهو المعتمد رسمياً منذ فبراير 2026، مع المؤشر التقليدي ONI احتياطياً. القراءات الأسبوعية لمناطق نينيو الأربع من الملف wksst9120.\n"
            "- **ثنائي القطب الهندي**: السلسلة الشهرية من NOAA PSL (HadISST)، وقيمة يومية آنية يحسبها 71WM من OISST بالفرق بين غرب المحيط الهندي وشرقه.\n"
            "- **حرارة البحار والخريطة**: NOAA OISST v2.1 (النسخة الأولية) عبر ERDDAP، وتتأخر نحو 3 أيام. الشذوذ مقارنة بمعدل 1971–2000.\n"
            "- **الأعاصير**: نظام GDACS العالمي للإنذار من الكوارث (بيانات JTWC).\n"
            "- **رابط الإمارات**: أمطار CHIRPS v2 الشهرية (مقاييس مع أقمار صناعية) منذ 1981، واحتياطياً ERA5، والأرقام القياسية اليومية من ملف سجلات الدولة في المشروع.\n"
            "- **التوقع**: طريقة التماثل التاريخي من 71WM (إحصائية بسيطة)، وليست بديلاً عن التوقعات الديناميكية الرسمية.",
            "- **ENSO index**: NOAA CPC Relative ONI (RONI), official since February 2026, with the traditional ONI as fallback. Weekly readings for the four Niño regions from wksst9120.\n"
            "- **Indian Ocean Dipole**: monthly series from NOAA PSL (HadISST), plus a live daily value 71WM computes from OISST (west minus east Indian Ocean).\n"
            "- **Sea temperatures and map**: NOAA OISST v2.1 (preliminary) via ERDDAP, about 3 days behind. Anomalies vs 1971–2000.\n"
            "- **Cyclones**: GDACS global disaster alert system (JTWC data).\n"
            "- **UAE link**: ERA5 rainfall at six points since 1980 and the daily records file in this project.\n"
            "- **Outlook**: 71WM historical-analog method (simple statistics), not a substitute for official dynamical forecasts.",
        ))


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def fetch_on_this_day(month: int, day: int) -> Tuple[bool, Any]:
    spots = {
        "أبوظبي": (24.45, 54.38), "دبي": (25.25, 55.33), "الشارقة": (25.35, 55.39),
        "رأس الخيمة": (25.79, 55.94), "الفجيرة": (25.12, 56.33), "العين": (24.26, 55.61),
        "الظفرة": (23.68, 53.70), "جبل جيس": (25.95, 56.17), "الذيد": (25.29, 55.88),
    }
    names = list(spots)
    try:
        response = om_get(
            om_url("archive"),
            params={
                "latitude": ",".join(str(v[0]) for v in spots.values()),
                "longitude": ",".join(str(v[1]) for v in spots.values()),
                "start_date": "2010-01-01",
                "end_date": "2025-12-31",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max",
                "timezone": "Asia/Dubai",
            },
            timeout=50,
        )
        if response.status_code == 429:
            return False, "تجاوز حد الطلبات. أعد فتح التبويب بعد دقيقة."
        response.raise_for_status()
        payload = response.json()
        blocks = payload if isinstance(payload, list) else [payload]
        rows = []
        for name, block in zip(names, blocks):
            daily = block.get("daily") or {}
            for date, tmax, tmin, rain, wind in zip(daily.get("time", []), daily.get("temperature_2m_max", []), daily.get("temperature_2m_min", []), daily.get("precipitation_sum", []), daily.get("wind_speed_10m_max", [])):
                if date[5:10] == f"{month:02d}-{day:02d}" and tmax is not None:
                    rows.append({"place": name, "date": date, "tmax": tmax, "tmin": tmin, "rain": rain or 0, "wind": wind or 0})
        return True, pd.DataFrame(rows)
    except Exception as exc:
        return False, "تعذر الأرشيف مؤقتاً. أعد المحاولة بعد دقيقة."


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_dust_grid() -> Tuple[bool, Any]:
    """CAMS dust / PM / AOD plus wind for 20 UAE sites, five days, hourly."""
    sites = dustlib.SITES
    lats = ",".join(str(v[0]) for v in sites.values())
    lons = ",".join(str(v[1]) for v in sites.values())
    try:
        air = om_get(om_url("air"), {
            "latitude": lats, "longitude": lons,
            "hourly": "dust,pm10,pm2_5,aerosol_optical_depth",
            "forecast_days": 5, "timezone": "Asia/Dubai",
        }, timeout=40)
        if air.status_code != 200:
            return False, f"HTTP {air.status_code}"
        air_blocks = air.json()
        air_blocks = air_blocks if isinstance(air_blocks, list) else [air_blocks]
        wind_blocks: List[dict] = []
        try:
            wr = om_get(om_url("forecast"), {
                "latitude": lats, "longitude": lons,
                "hourly": "wind_speed_10m,wind_gusts_10m,wind_direction_10m",
                "forecast_days": 5, "timezone": "Asia/Dubai",
            }, timeout=40)
            if wr.status_code == 200:
                wind_blocks = wr.json()
                wind_blocks = wind_blocks if isinstance(wind_blocks, list) else [wind_blocks]
        except Exception:
            wind_blocks = []
        frames = []
        for i, (name, (lat, lon, region, name_en)) in enumerate(sites.items()):
            if i >= len(air_blocks):
                break
            ah = air_blocks[i].get("hourly") or {}
            part = pd.DataFrame({
                "time": pd.to_datetime(ah.get("time") or []),
                "dust": ah.get("dust"), "pm10": ah.get("pm10"),
                "pm25": ah.get("pm2_5"), "aod": ah.get("aerosol_optical_depth"),
            })
            wh = (wind_blocks[i].get("hourly") or {}) if i < len(wind_blocks) else {}
            if wh.get("time"):
                wind = pd.DataFrame({
                    "time": pd.to_datetime(wh["time"]), "wind": wh.get("wind_speed_10m"),
                    "gust": wh.get("wind_gusts_10m"), "wdir": wh.get("wind_direction_10m"),
                })
                part = part.merge(wind, on="time", how="left")
            else:
                part = part.assign(wind=float("nan"), gust=float("nan"), wdir=float("nan"))
            part = part.assign(site=name, site_en=name_en, region=region, lat=lat, lon=lon)
            frames.append(part)
        if not frames:
            return False, "no data"
        out = pd.concat(frames, ignore_index=True)
        for col in ("dust", "pm10", "pm25", "aod", "wind", "gust", "wdir"):
            out[col] = pd.to_numeric(out[col], errors="coerce")
        return True, out
    except Exception as exc:
        return False, str(exc)


if _PAGE == "dust":
    st.markdown(
        f"<div class='sec-title'><span>🌪️</span>{tr('الغبار والعواصف الرملية', 'Dust and sandstorms')}</div>"
        f"<div class='sec-sub'>{tr('تركيز الغبار السطحي من نموذج كوبرنيكوس CAMS لعشرين موقعاً في الدولة، مع رياح النموذج العددي، لخمسة أيام.', 'Surface dust from the Copernicus CAMS model at 20 UAE sites, with model winds, for five days.')}</div>",
        unsafe_allow_html=True,
    )
    g_ok, grid = fetch_dust_grid()
    if not g_ok or grid.empty:
        st.warning(tr(f"تعذر جلب بيانات الغبار الآن: {grid}", f"Dust data unavailable now: {grid}"))
    else:
        now_ts = pd.Timestamp(uae_now).floor("h")
        grid = grid[grid["time"] >= now_ts - pd.Timedelta(hours=1)]
        names_col = "site" if lang == "ar" else "site_en"

        # --- headline -------------------------------------------------------
        lv48, head = dustlib.headline(grid, now_ts, lang)
        AI_CTX["dust"] = head
        st.markdown(
            f"<div class='dust-head' style='border-color:{dustlib.level_color(lv48)}'>"
            f"<span class='lv-badge' style='background:{dustlib.level_color(lv48)}'>{dustlib.level_name(lv48, lang)}</span>"
            f"<p>{head}</p><p class='dust-adv'>💡 {dustlib.advice(lv48, lang)}</p></div>",
            unsafe_allow_html=True,
        )

        # --- key numbers ----------------------------------------------------
        current = grid[grid["time"] == grid["time"].min()]
        cur_peak = current.loc[current["dust"].idxmax()] if current["dust"].notna().any() else None
        five_peak = grid.loc[grid["dust"].idxmax()] if grid["dust"].notna().any() else None
        k1, k2, k3, k4 = st.columns(4)
        if cur_peak is not None:
            k1.metric(tr("أعلى غبار الآن", "Highest dust now"), f"{cur_peak['dust']:.0f} µg/m³",
                      f"{cur_peak[names_col]} · {dustlib.level_name(dustlib.level(cur_peak['dust']), lang)}", delta_color="off")
        if five_peak is not None:
            k2.metric(tr("ذروة الأيام الخمسة", "Five-day peak"), f"{five_peak['dust']:.0f} µg/m³",
                      dustlib.when_text(five_peak["time"], now_ts, lang), delta_color="off")
            k3.metric(tr("أدنى رؤية تقديرية", "Lowest estimated visibility"),
                      dustlib.visibility_text(dustlib.visibility_km(float(five_peak["dust"])), lang),
                      five_peak[names_col], delta_color="off")
        worst = grid.groupby("region")["dust"].max().sort_values(ascending=False)
        if not worst.empty:
            k4.metric(tr("أكثر المناطق تأثراً", "Most affected region"), dustlib.region_label(worst.index[0], lang),
                      f"{worst.iloc[0]:.0f} µg/m³", delta_color="off")

        # --- daily outlook matrix -------------------------------------------
        st.markdown(f"<div class='sec-mini'>{tr('توقعات الغبار اليومية حسب المنطقة', 'Daily dust outlook by region')}</div>", unsafe_allow_html=True)
        matrix = dustlib.daily_matrix(grid)
        matrix = matrix[list(matrix.columns[:5])] if not matrix.empty else matrix
        if not matrix.empty:
            head_cells = "".join(
                f"<th>{(bulletin.WEEKDAYS_AR[d.weekday()] + ' ' + str(d.day)) if lang == 'ar' else d.strftime('%a %d')}</th>"
                for d in matrix.columns
            )
            body = ""
            for region, row in matrix.iterrows():
                cells = ""
                for v in row:
                    if pd.isna(v):
                        cells += "<td>—</td>"
                        continue
                    lv = dustlib.level(float(v))
                    cells += (f"<td style='background:{dustlib.level_color(lv)}1f;border-bottom:3px solid {dustlib.level_color(lv)}'>"
                              f"<b style='color:{dustlib.level_color(lv)}'>{dustlib.level_name(lv, lang)}</b><br><small>{v:.0f}</small></td>")
                body += f"<tr><td class='bl-reg'>{dustlib.region_label(region, lang)}</td>{cells}</tr>"
            st.markdown(
                f"<div class='table-wrap'><table class='bl-table dust-matrix' dir='{side}'><thead><tr><th>{tr('المنطقة', 'Region')}</th>{head_cells}</tr></thead>"
                f"<tbody>{body}</tbody></table></div>",
                unsafe_allow_html=True,
            )

        # --- map at a chosen time --------------------------------------------
        st.markdown(f"<div class='sec-mini'>{tr('خريطة الغبار', 'Dust map')}</div>", unsafe_allow_html=True)
        stamps = sorted(pd.Timestamp(t) for t in grid["time"].unique() if pd.Timestamp(t).hour % 3 == 0)
        times = [t.strftime("%Y-%m-%dT%H:%M") for t in stamps]
        if times:
            labels = {
                k: (f"{bulletin.WEEKDAYS_AR[t.weekday()]} {t:%H:%M}" if lang == "ar" else f"{t:%a %H:%M}")
                for k, t in zip(times, stamps)
            }
            if st.session_state.get("dust_time") not in times:
                st.session_state.pop("dust_time", None)  # stored time has expired
            chosen = st.select_slider(tr("الوقت", "Time"), options=times, format_func=lambda k: labels.get(k, k), key="dust_time")
            snap = grid[grid["time"] == pd.Timestamp(chosen)].copy()
            snap["lv"] = snap["dust"].map(lambda v: dustlib.level(v))
            fig = go.Figure()
            for lv in sorted(snap["lv"].unique()):
                part = snap[snap["lv"] == lv]
                fig.add_trace(go.Scattermapbox(
                    lat=part["lat"], lon=part["lon"], mode="markers+text",
                    marker=dict(size=(part["dust"].fillna(0).clip(0, 1500) ** 0.5) + 14, color=dustlib.level_color(lv), opacity=0.85),
                    text=part["dust"].map(lambda v: f"{v:.0f}" if pd.notna(v) else ""), textposition="top center",
                    name=dustlib.level_name(lv, lang),
                    customdata=part[[names_col, "pm10", "gust"]].values,
                    hovertemplate="<b>%{customdata[0]}</b><br>" + tr("غبار", "Dust") + " %{text} µg/m³<br>PM10 %{customdata[1]:.0f}<br>"
                                  + tr("هبات", "Gusts") + " %{customdata[2]:.0f} km/h<extra></extra>",
                ))
            fig.update_layout(
                mapbox_style="carto-positron", mapbox_center=dict(lat=24.4, lon=54.4), mapbox_zoom=5.9,
                height=480, margin=dict(l=0, r=0, t=0, b=0), legend=dict(orientation="h", y=0.02, x=0.01, bgcolor="rgba(255,255,255,.85)"),
            )
            st.plotly_chart(fig, use_container_width=True)

        # --- time series by region ---------------------------------------------
        st.markdown(f"<div class='sec-mini'>{tr('تطور الغبار خلال خمسة أيام', 'Dust over five days')}</div>", unsafe_allow_html=True)
        series = dustlib.region_hourly(grid)
        if not series.empty:
            fig = go.Figure()
            band_lo = 0
            for upper, ar_name, en_name, color, _, _ in dustlib.LEVELS[:4]:
                fig.add_hrect(y0=band_lo, y1=upper, fillcolor=color, opacity=0.06, line_width=0)
                band_lo = upper
            palette = {"coast": "#0ea5e9", "inland": "#a16207", "west": "#dc2626", "mountains": "#7c3aed", "east": "#059669", "islands": "#64748b"}
            for region in series.columns:
                fig.add_trace(go.Scatter(x=series.index, y=series[region], mode="lines", name=dustlib.region_label(region, lang),
                                         line=dict(width=2.6, color=palette.get(region))))
            fig.add_vline(x=now_ts, line_dash="dot", line_color="#334155")
            fig.update_layout(
                height=400, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                margin=dict(l=8, r=8, t=10, b=10), legend=dict(orientation="h", y=-0.18),
                yaxis=dict(title="µg/m³", gridcolor="#e5e7eb", rangemode="tozero"),
                xaxis=dict(gridcolor="#f1f5f9"), hovermode="x unified",
            )
            st.plotly_chart(fig, use_container_width=True)

        # --- site table --------------------------------------------------------
        st.markdown(f"<div class='sec-mini'>{tr('تفاصيل المواقع', 'Site details')}</div>", unsafe_allow_html=True)
        summary = dustlib.site_summary(grid, lang)
        if not summary.empty:
            summary = summary.sort_values("peak", ascending=False)
            en_of = {k: v[3] for k, v in dustlib.SITES.items()}
            table = pd.DataFrame({
                tr("الموقع", "Site"): summary["site"] if lang == "ar" else summary["site"].map(en_of),
                tr("المنطقة", "Region"): summary["region"].map(lambda r: dustlib.region_label(r, lang)),
                tr("المستوى", "Level"): summary["level"].map(lambda v: dustlib.level_name(v, lang)),
                tr("ذروة الغبار µg/m³", "Peak dust µg/m³"): summary["peak"].round(0).astype(int),
                tr("وقت الذروة", "Peak time"): summary["peak_time"].map(lambda t: dustlib.when_text(t, now_ts, lang)),
                tr("الرؤية التقديرية", "Est. visibility"): summary["peak"].map(lambda c: dustlib.visibility_text(dustlib.visibility_km(c), lang)),
                "PM10": summary["pm10"].round(0).astype(int),
                "PM2.5": summary["pm25"].round(0).astype(int),
                "AOD": summary["aod"].round(2),
                tr("أعلى هبة كم/س", "Max gust km/h"): summary["gust"].round(0),
                tr("الرياح السائدة", "Prevailing wind"): summary["wdir"],
                tr("طبيعة الغبار", "Dust type"): summary["gust_at_peak"].map(lambda g: dustlib.mechanism(g, lang)),
            })
            st.dataframe(table, use_container_width=True, hide_index=True)
            st.download_button(tr("⬇️ تنزيل بيانات الغبار CSV", "⬇️ Download dust data CSV"),
                               grid.to_csv(index=False).encode("utf-8-sig"), "71wm_dust.csv", "text/csv")

        # --- level guide ------------------------------------------------------
        with st.expander(tr("دليل مستويات الغبار والإرشادات", "Dust level guide and advice")):
            prev = 0
            guide = ""
            for upper, ar_name, en_name, color, adv_ar, adv_en in dustlib.LEVELS:
                rng = f"{prev}–{upper:.0f}" if upper != float("inf") else f"> {prev}"
                vis = dustlib.visibility_text(dustlib.visibility_km(upper if upper != float("inf") else 1500), lang)
                guide += (f"<tr><td><span class='lv-badge' style='background:{color}'>{ar_name if lang == 'ar' else en_name}</span></td>"
                          f"<td>{rng} µg/m³</td><td>{tr('حتى', 'down to')} {vis}</td><td>{adv_ar if lang == 'ar' else adv_en}</td></tr>")
                prev = int(upper) if upper != float("inf") else prev
            st.markdown(
                f"<table class='bl-table' dir='{side}'><thead><tr><th>{tr('المستوى', 'Level')}</th><th>{tr('التركيز', 'Concentration')}</th>"
                f"<th>{tr('الرؤية', 'Visibility')}</th><th>{tr('الإرشاد', 'Advice')}</th></tr></thead><tbody>{guide}</tbody></table>",
                unsafe_allow_html=True,
            )
        st.caption(tr(
            "المصدر: نموذج كوبرنيكوس CAMS عبر Open-Meteo (تركيز الغبار السطحي وPM10 وPM2.5 والعمق البصري للهباء AOD)، والرياح من النموذج العددي. "
            "الرؤية تقدير تقريبي من تركيز الغبار وفق علاقة D'Almeida (1986)، وقد تختلف عن الرصد الفعلي. "
            "يُعد الغبار «مثاراً محلياً» إذا تجاوزت الهبات 35 كم/س وقت الذروة.",
            "Source: Copernicus CAMS via Open-Meteo (surface dust, PM10, PM2.5, aerosol optical depth); winds from the forecast model. "
            "Visibility is a rough estimate from dust concentration (D'Almeida 1986) and may differ from observations. "
            "Dust counts as 'raised locally' when gusts exceed 35 km/h at the peak.",
        ))


LAB_CODES = list(model_lab.AIRPORTS)


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def fetch_lab_obs() -> Tuple[bool, Any]:
    """Routine METAR for the 8 airports, last 32 days (Iowa Environmental Mesonet)."""
    end = utc_now() + timedelta(hours=1)
    start = end - timedelta(days=32)
    params = [("station", c) for c in LAB_CODES] + [
        ("data", "tmpf"), ("data", "dwpf"), ("data", "sknt"),
        ("sts", start.strftime("%Y-%m-%dT%H:00Z")), ("ets", end.strftime("%Y-%m-%dT%H:00Z")),
        ("tz", "Etc/UTC"), ("format", "onlycomma"), ("latlon", "no"), ("missing", "M"),
        ("report_type", "3"), ("report_type", "4"),
    ]
    try:
        r = requests.get("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py", params=params, timeout=60)
        if r.status_code != 200:
            return False, f"HTTP {r.status_code}"
        df = model_lab.parse_iem(r.text)
        return (True, df) if not df.empty else (False, "empty")
    except Exception as exc:
        return False, str(exc)


def _lab_points() -> Tuple[str, str]:
    return (",".join(str(model_lab.AIRPORTS[c][2]) for c in LAB_CODES),
            ",".join(str(model_lab.AIRPORTS[c][3]) for c in LAB_CODES))


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def fetch_lab_previous(model: str) -> Tuple[bool, Any]:
    """What each model predicted 24 h earlier, for the last 31 days."""
    lats, lons = _lab_points()
    hourly = ",".join(f"{v}_previous_day1" for v in model_lab.VARS.values())
    try:
        r = om_guard.get("https://previous-runs-api.open-meteo.com/v1/forecast", params={
            "latitude": lats, "longitude": lons, "hourly": hourly, "models": model,
            "past_days": 31, "forecast_days": 1, "timezone": "GMT",
        }, timeout=60)
        if r.status_code != 200:
            return False, f"HTTP {r.status_code}"
        blocks = r.json()
        blocks = blocks if isinstance(blocks, list) else [blocks]
        df = model_lab.parse_open_meteo(blocks, LAB_CODES, "_previous_day1")
        return (True, df) if not df.empty and df["temp"].notna().any() else (False, "empty")
    except Exception as exc:
        return False, str(exc)


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_lab_now(model: str) -> Tuple[bool, Any]:
    lats, lons = _lab_points()
    try:
        r = om_get(om_url("forecast"), {
            "latitude": lats, "longitude": lons, "hourly": ",".join(model_lab.VARS.values()),
            "models": model, "forecast_days": 3, "timezone": "GMT",
        }, timeout=40)
        if r.status_code != 200:
            return False, f"HTTP {r.status_code}"
        blocks = r.json()
        blocks = blocks if isinstance(blocks, list) else [blocks]
        return True, model_lab.parse_open_meteo(blocks, LAB_CODES)
    except Exception as exc:
        return False, str(exc)


@st.cache_data(ttl=1800, show_spinner=False, max_entries=300)
def ask_llm_cached(question: str, context: str, model: str) -> Tuple[bool, str]:
    return assistant.ask_claude(question, context, os.getenv("ANTHROPIC_API_KEY", ""), model,
                                workspace_id=os.getenv("ANTHROPIC_WORKSPACE_ID", ""))


@st.cache_data(ttl=6 * 3600, show_spinner=False, max_entries=300)
def ask_tutor_cached(question: str, context: str) -> Tuple[bool, str]:
    return assistant.ask_claude(question, context, os.getenv("ANTHROPIC_API_KEY", ""),
                                os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5"),
                                workspace_id=os.getenv("ANTHROPIC_WORKSPACE_ID", ""),
                                system=culture.EXPLAIN_SYSTEM, max_tokens=900)


if _PAGE == "lab" and lab_gate():
    st.markdown(
        f"<div class='sec-title'><span>🤖</span>{tr('مختبر الذكاء الاصطناعي للطقس', 'AI weather lab')}</div>"
        f"<div class='sec-sub'>{tr('نقيس كل يوم دقة نماذج الذكاء الاصطناعي والنماذج الفيزيائية على مطارات الدولة، ونبني منها توقعاً يتعلم ذاتياً، ونجيب عن أسئلتك من بيانات الموقع.', 'Every day we score AI and physics models against UAE airports, build a self-learning forecast from them, and answer your questions from the site data.')}</div>",
        unsafe_allow_html=True,
    )
    _LAB = nav_bar("nav_lab", [("race", tr("🏆 سباق النماذج", "🏆 Model race")),
                               ("learn", tr("🧠 التوقع ذاتي التعلم", "🧠 Self-learning forecast")),
                               ("engine", tr("⚙️ محرك التعلم", "⚙️ Learning engine")), ("terrain", tr("⛰️ محرك التضاريس", "⛰️ Terrain engine")),
                               ("register", tr("🗂️ سجل التحذيرات", "🗂️ Warnings register"))], "race")

    if _LAB == "terrain":
        _prof, _real = terrain_profiles()
        st.markdown(
            f"<div class='sec-title'><span>⛰️</span>{tr('محرك التضاريس المحلية', 'Local terrain engine')}</div>"
            f"<div class='sec-sub'>{tr('لا ترى النماذج العالمية جبال الحجر وجبهة نسيم البحر والأحواض الضبابية بدقة كافية، لذا يحسب 71WM بصمة تضاريسية لكل نقطة ويدمجها مع حالة الغلاف الجوي.', 'Global models do not resolve the Hajar, the sea-breeze front or fog basins well, so 71WM builds a terrain fingerprint for every point and combines it with the atmosphere.')}</div>",
            unsafe_allow_html=True)
        st.markdown(
            f"<div class='ai-card'>{'✅ ' + tr('الارتفاعات من بيانات حقيقية (Terrain Tiles on AWS / SRTM بإذن هيئة المسح الجيولوجي الأمريكية).', 'Elevations from real data (Terrain Tiles on AWS / SRTM courtesy of USGS).') if _real else '⚠️ ' + tr('تعذر تحميل بيانات الارتفاع الآن، فالبصمة محسوبة من الجغرافيا التقريبية وارتفاعات المحطات المعروفة.', 'Elevation data could not load now; fingerprints use approximate geography and known station heights.')}</div>",
            unsafe_allow_html=True)
        mech = [
            ("⛈️", tr("السحب الركامية والعواصف", "Cumulonimbus and storms"),
             tr("طاقة عدم الاستقرار ومؤشر الرفع والطبقة المثبّطة، مع ثلاثة محفّزات محلية: الرفع على سفوح الحجر وجبل حفيت وتسخينها، وتقارب جبهة نسيم البحر في الداخل بعد الظهر، وانجراف الخلايا من الجبال مع رياح 700 هيكتوباسكال نحو العين وحتا ومصفوت والذيد.",
                "Instability, lifted index and inhibition, with three local triggers: lift and heating on the Hajar and Jebel Hafeet slopes, afternoon sea-breeze convergence inland, and cells drifting off the mountains with the 700 hPa wind toward Al Ain, Hatta, Masfout and Al Dhaid.")),
            ("☁️", tr("سحب الكوس", "Al-Kous cloud"),
             tr("رياح جنوبية شرقية رطبة من بحر عُمان تُدفع على السفوح الشرقية، ويزيدها انخفاض الطبقة الحدية، فتنتج سحباً منخفضة ورذاذاً على الساحل الشرقي والجبال فجراً.",
                "Moist southeasterlies from the Gulf of Oman forced up the eastern slopes, enhanced by a shallow boundary layer, giving low cloud and dawn drizzle on the east coast and mountains.")),
            ("🌫️", tr("الضباب", "Fog"),
             tr("تقارب الحرارة ونقطة الندى، وهدوء الرياح عند السطح وعند 925 هيكتوباسكال، وصفاء السماء، مع أفضلية للأحواض المنخفضة والسبخات والمناطق التي أدخل إليها نسيم البحر رطوبة عصراً، واستبعاد القمم.",
                "Dew-point spread, calm winds at the surface and at 925 hPa, and clear skies, favouring low basins, sabkhas and areas moistened by the afternoon sea breeze, excluding peaks.")),
            ("🌪️", tr("الشمال والغبار", "Shamal and dust"),
             tr("رياح شمالية غربية يزيدها نزول تيار 925 هيكتوباسكال إلى السطح نهاراً، مع عتبة إثارة مختلفة لكل سطح (كثبان، حصى، سبخات، مدن)، وحماية المناطق الواقعة خلف الحجر إلا إذا نزلت الرياح على السفح الشرقي، وتقليل الغبار عند رطوبة التربة.",
                "Northwesterlies strengthened by the 925 hPa jet mixing down by day, with a different lifting threshold per surface (dunes, gravel, sabkha, urban), shelter behind the Hajar unless the wind comes down its eastern slopes, and less dust on moist soil.")),
        ]
        st.markdown("<div style='display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px'>" + "".join(
            f"<div class='ai-card'><b>{ic} {t}</b><div style='margin-top:6px;line-height:1.8'>{b}</div></div>" for ic, t, b in mech) + "</div>",
            unsafe_allow_html=True)
        if not df.empty and "Why Storm" in df:
            now_rows = df[df["TS"] == df["TS"].min()] if "TS" in df else df
            lines = []
            for col, why_col, label in (("Storm Probability", "Why Storm", tr("العواصف", "Storms")), ("Fog Probability", "Why Fog", tr("الضباب", "Fog")),
                                        ("AlKous Prob", "Why Kous", tr("الكوس", "Al-Kous")), ("Shamal Index", "Why Dust", tr("الغبار", "Dust"))):
                window = df[df["TS"] <= df["TS"].min() + pd.Timedelta(hours=24)] if "TS" in df else df
                top = window.loc[window[col].idxmax()]
                if top[col] >= 20:
                    lines.append(f"<li><b>{label}</b>: {station_label(top['Station'])} <bdi>{top[col]:.0f}%</bdi> — "
                                 f"{terrain_ai.explain(str(top[why_col]).split(','), lang) or tr('إشارة النماذج', 'model signal')}</li>")
            if lines:
                st.markdown(f"<div class='sec-mini'>{tr('أبرز ما يقرؤه المحرك خلال 24 ساعة', 'What the engine sees in the next 24 hours')}</div>"
                            f"<div class='ai-card'><ul style='margin:0;padding-inline-start:1.2rem;line-height:2'>{''.join(lines)}</ul></div>",
                            unsafe_allow_html=True)
        # ---------------- Phase 2: verification against observations ----------------
        _cal = load_calibration()
        st.markdown(f"<div class='sec-title' style='margin-top:18px'><span>📏</span>{tr('التحقق من الدقة والمعايرة بالرصد', 'Verified accuracy and calibration')}</div>"
                    f"<div class='sec-sub'>{tr('نطابق كل ساعة توقع مؤرشفة مع ما رصدته المطارات فعلاً، ثم نعاير كل مؤشر ليطابق الواقع، ونختبر النتيجة على أحدث فترة لم يرها التدريب.', 'Every archived forecast hour is matched with what the airports reported; each index is calibrated to reality and tested on the most recent period the fit never saw.')}</div>",
                    unsafe_allow_html=True)
        if not _cal:
            st.info(tr("لم تُدرَّب المعايرة بعد. شغّل سير العمل «71wm Calibration» من تبويب Actions في GitHub (Run workflow)، وسيكتب الملف calibration.json تلقائياً ويتحدث شهرياً. حتى ذلك الحين تُعرض المؤشرات الفيزيائية دون معايرة.",
                       "Calibration has not been trained yet. Run the “71wm Calibration” workflow from the GitHub Actions tab (Run workflow); it writes calibration.json and refreshes monthly. Until then the physical indices are shown uncalibrated."))
        else:
            ph_lbl = {"storm": tr("⛈️ العواصف الرعدية", "⛈️ Thunderstorms"), "rain": tr("🌧️ الأمطار", "🌧️ Rain"), "fog": tr("🌫️ الضباب", "🌫️ Fog"),
                      "dust": tr("🌪️ الغبار", "🌪️ Dust"), "kous": tr("☁️ الكوس", "☁️ Al-Kous")}
            _win = int(_cal.get("window_h", 1) or 1)
            st.caption(tr(f"نافذة التحقق: {'ساعة بساعة' if _win == 1 else f'فترات من {_win} ساعات'} · " , f"Verification window: {'hour by hour' if _win == 1 else f'{_win}-hour periods'} · "))
            _cvn = _cal.get("cv_folds")
            _test_ar = f"تحقق متقاطع: كل شهر يُختبر بنموذج لم يره ({_cvn} أجزاء)" if _cvn else f"التقسيم الزمني للاختبار عند {str(_cal.get('split_at', ''))[:10]}"
            _test_en = f"cross-validated: each month is tested by a model that never saw it ({_cvn} folds)" if _cvn else f"test split at {str(_cal.get('split_at', ''))[:10]}"
            st.caption(tr(f"آخر تدريب: {_cal.get('trained_at', '—')} · الفترة {' → '.join(_cal.get('period', []))} · {len(_cal.get('airports', {}))} مطارات · {_test_ar}",
                          f"Last trained: {_cal.get('trained_at', '—')} · period {' → '.join(_cal.get('period', []))} · {len(_cal.get('airports', {}))} airports · {_test_en}"))

            def _fmt(x, pct=False):
                if x is None or x != x:
                    return "—"
                return f"{x * 100:.0f}%" if pct else f"{x:+.2f}"
            cards = []
            for ph, r_ in _cal["results"].items():
                t_ = r_["test"]
                b_raw, b_cal = t_.get("bss_raw"), t_.get("bss_cal")
                better = b_cal is not None and b_raw is not None and b_cal > b_raw
                col = "#16a34a" if (b_cal or -1) > 0.05 else ("#f59e0b" if (b_cal or -1) > -0.02 else "#dc2626")
                auc_txt = f"{r_['auc']:.2f}" if r_.get("auc") is not None else "—"
                lag_b = (r_.get("lag") or {}).get("best")
                lag_txt = f" · {tr('أفضل إزاحة زمنية', 'best time shift')} <bdi>{lag_b:+d} {tr('س', 'h')}</bdi>" if lag_b is not None else ""
                parts_ = r_.get("auc_parts") or {}
                if parts_.get("wind") is not None and parts_.get("cams") is not None:
                    lag_txt += (f"<div style='font-size:12px;opacity:.85;margin-top:3px'>{tr('حسب المصدر', 'By source')}: "
                                f"{tr('رياح محلية', 'local wind')} <bdi>{parts_['wind']:.2f}</bdi> · CAMS <bdi>{parts_['cams']:.2f}</bdi> · "
                                f"{tr('مدمج', 'combined')} <bdi>{r_['auc']:.2f}</bdi></div>")
                cards.append(
                    f"<div class='ai-card' style='border-top:4px solid {col}'><b>{ph_lbl.get(ph, ph)}</b>"
                    f"<div style='font-size:12.5px;opacity:.8'>{tr('أحداث مرصودة', 'observed events')}: <bdi>{r_['events_total']}</bdi> · "
                    f"{tr('اختبار', 'test')}: <bdi>{r_['events_test']}</bdi></div>"
                    f"<div style='display:flex;gap:14px;margin-top:8px'><div><div style='font-size:11.5px;opacity:.75'>{tr('مهارة قبل', 'Skill before')}</div>"
                    f"<div style='font-size:22px;font-weight:900'><bdi>{_fmt(b_raw)}</bdi></div></div>"
                    f"<div><div style='font-size:11.5px;opacity:.75'>{tr('مهارة بعد المعايرة', 'Skill after')}</div>"
                    f"<div style='font-size:22px;font-weight:900;color:{col}'><bdi>{_fmt(b_cal)}</bdi></div></div></div>"
                    f"<div style='font-size:12.5px;margin-top:6px'>{tr('اكتشاف', 'Detected')} <bdi>{_fmt(t_['cal']['pod'], True)}</bdi> · "
                    f"{tr('إنذار كاذب', 'False alarms')} <bdi>{_fmt(t_['cal']['far'], True)}</bdi> · CSI <bdi>{_fmt(t_['cal']['csi'], True)}</bdi></div>"
                    f"<div style='font-size:12.5px;margin-top:4px'>{tr('قدرة التمييز', 'Discrimination')} AUC <bdi>{auc_txt}</bdi>{lag_txt}</div>"
                    f"<div style='font-size:12px;margin-top:6px;font-weight:800;color:{'#15803d' if calibrate.usable(_cal, ph) else '#92400e'}'>"
                    f"{('✅ ' + tr('مستخدمة: تحسب «الاحتمال الفعلي» في التحذيرات', 'in use: gives the “actual chance” in warnings')) if calibrate.usable(_cal, ph) else ('⏸ ' + tr('غير مستخدمة: لم تثبت تحسناً كافياً بعد', 'not used: no proven gain yet'))}</div></div>")
            st.markdown("<div style='display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px'>" + "".join(cards) + "</div>", unsafe_allow_html=True)
            st.caption(tr("المهارة (Brier Skill Score): 0 = مثل المعدل المناخي، وكل ما فوق الصفر أفضل منه، و1 = توقع مثالي. الاكتشاف والإنذار الكاذب محسوبان على فترة الاختبار فقط.",
                          "Skill (Brier Skill Score): 0 = as good as climatology, above 0 is better, 1 = perfect. Detection and false alarms are computed on the test period only."))
            st.caption(tr("قدرة التمييز (AUC): 0.5 = لا يميّز بين أيام الظاهرة وغيرها، 0.7 جيد، 0.8 فأكثر ممتاز. الخرائط والتحذيرات تعمل بالمؤشر الفيزيائي، أما المعايرة فتضيف «الاحتمال الفعلي» لحدوث الظاهرة خلال 6 ساعات، ولا تُستخدم إلا إذا حسّنت المهارة على أشهر لم يرها التدريب.",
                          "Discrimination (AUC): 0.5 = cannot tell event periods from others, 0.7 good, 0.8+ excellent. Maps and warnings run on the physical index; the calibration adds the “actual chance” of the event within 6 hours and is used only if it improved skill on months the training never saw."))
            ph_pick = st.selectbox(tr("منحنى الموثوقية", "Reliability diagram"), list(_cal["results"]), format_func=lambda k: ph_lbl.get(k, k), key="cal_rel")
            tst = _cal["results"][ph_pick]["test"]
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", line=dict(color="#94a3b8", dash="dash"), name=tr("مثالي", "Perfect")))
            for key_, nm, colr in (("reliability_raw", tr("قبل المعايرة", "Before"), "#f97316"), ("reliability_cal", tr("بعد المعايرة", "After"), "#0284c7")):
                pts = tst.get(key_) or []
                if pts:
                    fig.add_trace(go.Scatter(x=[p_["p"] for p_ in pts], y=[p_["obs"] for p_ in pts], mode="lines+markers", name=nm,
                                             line=dict(color=colr, width=3), marker=dict(size=[6 + min(14, p_["n"] ** 0.35) for p_ in pts]),
                                             hovertemplate="%{x:.0%} → %{y:.0%}<extra></extra>"))
            fig.update_layout(height=360, margin=dict(l=10, r=10, t=30, b=10), xaxis=dict(title=tr("الاحتمال المتوقع", "Forecast probability"), tickformat=".0%", range=[0, 1]),
                              yaxis=dict(title=tr("التكرار المرصود فعلاً", "Observed frequency"), tickformat=".0%", range=[0, 1]),
                              legend=dict(orientation="h", y=1.08), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True)
            st.caption(tr("كلما اقترب المنحنى من الخط المنقط كان الاحتمال صادقاً: إذا قال الموقع 30٪ حدثت الظاهرة فعلاً في نحو 30٪ من المرات.",
                          "The closer to the dashed line, the more honest the probability: when the site says 30 %, the event happened about 30 % of the time."))

        side_lbl = {"east": tr("شرق الحجر", "East of Hajar"), "west": tr("غرب الحجر", "West of Hajar")}
        surf_lbl = {"mountain": tr("جبلي", "Mountain"), "urban": tr("حضري", "Urban"), "sabkha": tr("سبخة", "Sabkha"),
                    "dunes": tr("كثبان", "Dunes"), "gravel": tr("سهل حصوي", "Gravel plain")}
        tbl = pd.DataFrame([{
            tr("المحطة", "Station"): station_label(n), tr("الارتفاع م", "Elev m"): p_["elev"], tr("الانحدار°", "Slope°"): p_["slope"],
            tr("الموقع النسبي م", "Relative height m"): p_["tpi"], tr("عن الخليج العربي كم", "To Arabian Gulf km"): p_["d_gulf"],
            tr("عن بحر عُمان كم", "To Gulf of Oman km"): p_["d_oman"], tr("عن قمة الحجر كم", "To Hajar crest km"): p_["d_hajar"],
            tr("الجهة", "Side"): side_lbl[p_["side"]], tr("السطح", "Surface"): surf_lbl.get(p_["surface"], p_["surface"]),
        } for n, p_ in _prof.items()])
        st.markdown(f"<div class='sec-mini'>{tr('البصمة التضاريسية لكل نقطة', 'Terrain fingerprint of every point')}</div>", unsafe_allow_html=True)
        st.dataframe(tbl, use_container_width=True, hide_index=True)
        st.caption(tr("الموقع النسبي: ارتفاع النقطة عن متوسط محيطها ضمن 8 كم؛ القيم السالبة أحواض يتجمع فيها الهواء البارد والضباب.",
                      "Relative height: elevation above the 8 km surroundings; negative values are basins where cold air and fog collect."))

    # ===================== lab data (shared by race and learning) =====================
    with st.spinner(tr("يحسب 71wm دقة النماذج...", "71wm is scoring the models...")):
        ok_obs, lab_obs = fetch_lab_obs()
        prev = {m: fetch_lab_previous(m) for m in model_lab.MODELS}
    prev_ok = {m: d for m, (ok_, d) in prev.items() if ok_}
    models_ok = list(prev_ok)
    lab_var_labels = {"temp": tr("الحرارة", "Temperature"), "dew": tr("نقطة الندى", "Dew point"), "wind": tr("سرعة الرياح", "Wind speed")}
    lab_units = {"temp": "°", "dew": "°", "wind": tr(" كم/س", " km/h")}

    def lab_tables(var: str):
        if not ok_obs or len(models_ok) < 2:
            return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), None
        p = model_lab.pair(lab_obs, prev_ok, var)
        if p.empty:
            return p, pd.DataFrame(), pd.DataFrame(), None
        sc = model_lab.scores(p, models_ok)
        wf = model_lab.walk_forward(p, models_ok)
        bmae = float((wf["blend"] - wf["obs"]).abs().mean()) if not wf.empty else None
        return p, sc, wf, bmae

    p_t, sc_t, wf_t, bmae_t = lab_tables("temp")
    if not sc_t.empty:
        lab_sum = model_lab.lab_summary(sc_t, bmae_t, lang)
        AI_CTX["models"] = lab_sum["headline"] + "\n" + "\n".join(lab_sum["bullets"])

    # ===================== Ask 71wm =====================
    if _LAB == "register":
        st.markdown(f"<div class='sec-title' style='margin-top:22px'><span>🗂️</span>{tr('سجل التحذيرات الشهري', 'Monthly warnings register')}</div>"
                    f"<div class='sec-sub'>{tr('كل تحذير يُرقَّم حسب نوعه ويبدأ الترقيم من جديد أول كل شهر، ويُحفظ هنا ببدايته ونهايته وخصائصه وكل تحديثاته. يمكنك تحميل سجل أي شهر.', 'Every warning is numbered by type, restarting each month, and kept here with its start, end, characteristics and updates. Download any month.')}</div>",
                    unsafe_allow_html=True)

        _omu = om_guard.usage()
        _om_today = _omu["today"]
        with st.expander(tr("📡 استهلاك Open-Meteo (للمسؤول)", "📡 Open-Meteo usage (admin)"), expanded=bool(_omu["paused"])):
            _w = float(_om_today.get("weight", 0))
            _k1, _k2, _k3 = st.columns(3)
            _k1.metric(tr("طلبات اليوم بالوزن", "Weighted calls today"), f"{_w:,.0f}",
                       help=tr("كما يحسبها Open-Meteo: كل نقطة طلب، وأكثر من 10 متغيرات يضاعف الوزن. يُعدّ من آخر تشغيل للخادم.",
                               "As Open-Meteo counts them: each point is a call, more than 10 variables multiplies it. Counted since the server last started."))
            _k2.metric(tr("هذه الساعة", "This hour"), f"{_omu['this_hour']:,.0f}")
            _k3.metric(tr("رفض أو تعذر", "Refused or failed"), f"{int(_om_today.get('refused', 0) + _om_today.get('errors', 0))}")
            if not OM_KEY:
                st.progress(min(1.0, _w / _omu["daily_limit"]),
                            text=tr(f"من حد الخطة المجانية ({_omu['daily_limit']:,} باليوم، و5,000 بالساعة)",
                                    f"of the free plan limit ({_omu['daily_limit']:,} a day, 5,000 an hour)"))
            else:
                st.caption(tr("المفتاح التجاري مضاف، فالحد اليومي للخطة المجانية لا ينطبق.",
                              "The commercial key is set, so the free plan's daily limit does not apply."))
            if _omu["paused"]:
                st.error(tr(f"Open-Meteo رفض الطلبات لبلوغ الحد ({_omu['last_refusal']}). الموقع يعرض آخر بيانات محفوظة حتى يُسمح من جديد.",
                            f"Open-Meteo refused requests (limit reached, {_omu['last_refusal']}). The site shows the last saved data until it is allowed again."))
            elif _om_today.get("served_saved"):
                st.warning(tr(f"اليوم عُرضت آخر بيانات محفوظة {int(_om_today['served_saved'])} مرة بدل بيانات جديدة لأن Open-Meteo رفض أو لم يرد.",
                              f"Today the last saved data was shown {int(_om_today['served_saved'])} times because Open-Meteo refused or did not answer."))

        @st.cache_data(ttl=300, show_spinner=False)
        def _reg_months() -> List[str]:
            try:
                return warn_archive.default_store().months()
            except Exception:
                return []

        @st.cache_data(ttl=300, show_spinner=False)
        def _reg_doc(ym: str) -> Dict[str, Any]:
            try:
                return warn_archive.default_store().read(ym)[0] or warn_archive.new_doc(ym)
            except Exception:
                return warn_archive.new_doc(ym)

        _cur_m = warn_archive.month_key(_now_w)
        _months = sorted(set(_reg_months()) | {_cur_m}, reverse=True)
        _m_lbl = lambda ym: (f"{warnings_ai.MONTHS_AR[int(ym[5:]) - 1]} {ym[:4]}" if lang == "ar" else pd.Timestamp(ym + "-01").strftime("%B %Y")) + \
            (tr(" (الشهر الجاري)", " (current)") if ym == _cur_m else "")
        _ym = st.selectbox(tr("الشهر", "Month"), _months, format_func=_m_lbl, key="reg_month")
        _doc = _reg_doc(_ym)
        _frame = warn_archive.to_frame(_doc, lang)
        if _frame.empty:
            st.info(tr("لا توجد تحذيرات مسجلة لهذا الشهر.", "No warnings recorded for this month."))
        else:
            _cnt = {}
            for r_ in _doc["warnings"]:      # marine warnings are counted per sea, like their numbers
                _k = warn_archive.title_ar(r_) if lang == "ar" else warn_archive.title_en(r_)
                _cnt[_k] = _cnt.get(_k, 0) + 1
            st.markdown("<div style='display:flex;gap:8px;flex-wrap:wrap;margin:6px 0 10px'>" + "".join(
                f"<span style='background:#eef2ff;color:#3730a3;border-radius:999px;padding:5px 12px;font-weight:800;font-size:14px'>"
                f"{k_}: <bdi>{v_}</bdi></span>" for k_, v_ in _cnt.items()) + "</div>",
                        unsafe_allow_html=True)
            st.dataframe(_frame, hide_index=True, use_container_width=True)
        _d1, _d2 = st.columns(2)
        _d1.download_button(tr("⬇️ تحميل السجل (Excel / CSV)", "⬇️ Download register (Excel / CSV)"), warn_archive.to_csv(_doc, lang),
                            file_name=f"71wm_warnings_{_ym}.csv", mime="text/csv", use_container_width=True, disabled=_frame.empty)
        _d2.download_button(tr("⬇️ تحميل البيانات الكاملة (JSON)", "⬇️ Download full data (JSON)"),
                            json.dumps(_doc, ensure_ascii=False, indent=1).encode("utf-8"),
                            file_name=f"71wm_warnings_{_ym}.json", mime="application/json", use_container_width=True, disabled=_frame.empty)
        if _ym == _cur_m:
            st.caption(tr("الشهر الجاري ما زال مفتوحاً؛ يكتمل سجله مع نهاية الشهر.", "The current month is still open; its register is complete at month end."))
        if not warn_archive.default_store().durable:
            st.warning(tr("ملاحظة للمسؤول: السجل محفوظ مؤقتاً على الخادم. أضف WARN_ARCHIVE_TOKEN في Render ليُحفظ دائماً في المستودع.",
                          "Admin note: the register is only kept on the server. Add WARN_ARCHIVE_TOKEN on Render to keep it permanently in the repository."))
        else:
            _tk = warn_archive.token_status()
            if _tk["error"]:
                st.error(tr(f"ملاحظة للمسؤول: GitHub رفض رمز WARN_ARCHIVE_TOKEN (منذ {_tk['error_at']}). السجل يُقرأ ولا تُحفظ فيه التحذيرات الجديدة. "
                            "جدّد الرمز في GitHub وضعه في Render.",
                            f"Admin note: GitHub refused WARN_ARCHIVE_TOKEN (since {_tk['error_at']}). The register is read but new warnings are not saved. "
                            "Renew the token on GitHub and put it on Render."))
            elif _tk["days_left"] is not None and _tk["days_left"] <= 14:
                st.warning(tr(f"ملاحظة للمسؤول: رمز WARN_ARCHIVE_TOKEN ينتهي بعد {_tk['days_left']} يوم ({_tk['expires']}). جدّده قبلها.",
                              f"Admin note: WARN_ARCHIVE_TOKEN expires in {_tk['days_left']} days ({_tk['expires']}). Renew it before then."))
            elif _tk["expires"]:
                st.caption(tr(f"رمز حفظ السجل صالح لين {_tk['expires']}.", f"Register token valid until {_tk['expires']}."))

    # ===================== Model race =====================
    if _LAB == "race":
        if sc_t.empty:
            st.info(tr(
                "بيانات السباق غير متاحة الآن (أرشيف الرصد أو التوقعات السابقة). " + (f"الرصد: {lab_obs}" if not ok_obs else ""),
                "Race data unavailable now (observation archive or past forecasts). " + (f"Obs: {lab_obs}" if not ok_obs else ""),
            ))
        else:
            var_pick = st.radio(tr("المتغير", "Variable"), list(lab_var_labels.values()), horizontal=True, key="lab_var",
                                label_visibility="collapsed")
            var = [k for k, v in lab_var_labels.items() if v == var_pick][0]
            p_v, sc_v, wf_v, bmae_v = (p_t, sc_t, wf_t, bmae_t) if var == "temp" else lab_tables(var)
            unit = lab_units[var]
            summary = model_lab.lab_summary(sc_v, bmae_v, lang) if var == "temp" else None
            if summary:
                st.markdown(
                    f"<div class='ai-card' dir='{side}'><div class='ai-top'><span class='ai-tag'>🏆 {tr('نتيجة السباق', 'Race result')}</span>"
                    f"<span class='ai-conf' style='background:#7c3aed'>{len(set(p_v['station']))} {tr('مطارات', 'airports')} · {p_v['time'].dt.normalize().nunique()} {tr('يوماً', 'days')}</span></div>"
                    f"<p class='ai-head'>{summary['headline']}</p><ul>{''.join(f'<li>{b}</li>' for b in summary['bullets'])}</ul></div>",
                    unsafe_allow_html=True,
                )
            rows = sc_v.to_dict("records")
            if bmae_v is not None and not wf_v.empty:
                e = wf_v["blend"] - wf_v["obs"]
                rows.append({"model": "71wm", "mae": bmae_v, "bias": float(e.mean()), "rmse": float(np.sqrt((e ** 2).mean())), "n": int(e.size)})
            rows = sorted(rows, key=lambda r: r["mae"])
            medals = ["🥇", "🥈", "🥉"]
            worst = max(r["mae"] for r in rows) or 1
            board = ""
            for i, r in enumerate(rows):
                if r["model"] == "71wm":
                    name, kind, colr, cls = tr("توقع 71WM ذاتي التعلم", "71WM self-learning"), tr("🧠 تعلّم آلي", "🧠 Machine learning"), "#d4af37", " lb-71"
                else:
                    name, k, colr = model_lab.MODELS[r["model"]]
                    kind, cls = (tr("🤖 ذكاء اصطناعي", "🤖 AI model"), " lb-ai") if k == "ai" else (tr("⚙️ فيزيائي", "⚙️ Physics"), "")
                board += (
                    f"<div class='lb-row{cls}'><span class='lb-rank'>{medals[i] if i < 3 else i + 1}</span>"
                    f"<div class='lb-name'><b>{name}</b><small>{kind}</small></div>"
                    f"<div class='lb-bar'><i style='width:{r['mae'] / worst * 100:.0f}%;background:{colr}'></i></div>"
                    f"<div class='lb-num'><b dir='ltr'>{r['mae']:.2f}{unit}</b><small>{tr('انحياز', 'bias')} <bdi>{r['bias']:+.2f}</bdi></small></div></div>"
                )
            st.markdown(f"<div class='lb' dir='{side}'>{board}</div>", unsafe_allow_html=True)
            st.caption(tr(
                f"متوسط الخطأ المطلق في توقع {var_pick} قبل 24 ساعة، مقارنةً بالرصد الفعلي في الساعات 00 و06 و12 و18 بالتوقيت العالمي. الأقصر أفضل. صف 71WM محسوب على أيام لم يتعلم منها.",
                f"Mean absolute error of the 24-hour {var_pick.lower()} forecast against observations at 00, 06, 12 and 18 UTC. Shorter is better. The 71WM row is scored on days it did not train on.",
            ))
            dm = model_lab.daily_mae(p_v, models_ok)
            if not wf_v.empty:
                dm["71wm"] = (wf_v["blend"] - wf_v["obs"]).abs().groupby(wf_v["time"].dt.normalize()).mean()
            fig = go.Figure()
            for col in dm.columns:
                label, _, colr = model_lab.MODELS.get(col, (tr("توقع 71WM", "71WM"), "", "#d4af37"))
                fig.add_trace(go.Scatter(x=dm.index, y=dm[col], name=label, mode="lines+markers",
                                         line=dict(color=colr, width=4 if col == "71wm" else 2, dash="solid" if col in ("71wm", "ecmwf_aifs025_single") else "dot")))
            fig.update_layout(height=380, margin=dict(l=8, r=8, t=10, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                              yaxis=dict(title=tr("الخطأ اليومي", "Daily error") + unit, gridcolor="#eef2f7"),
                              legend=dict(orientation="h", y=-0.18), hovermode="x unified", font=dict(size=13))
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            win = model_lab.station_winners(p_v, models_ok)
            if not win.empty:
                cells = ""
                for _, r in win.iterrows():
                    nm_ar, nm_en, _, _ = model_lab.AIRPORTS[r["station"]]
                    label, k, colr = model_lab.MODELS[r["best"]]
                    cells += (f"<div class='win-card' style='border-top-color:{colr}'><b>{nm_ar if lang == 'ar' else nm_en}</b>"
                              f"<span style='color:{colr}'>{'🤖 ' if k == 'ai' else ''}{label}</span>"
                              f"<small dir='ltr'>{r['mae_' + r['best']]:.2f}{unit}</small></div>")
                st.markdown(f"<div class='bl-label'>{tr('الأدق في كل مطار', 'Best model at each airport')}</div><div class='win-grid' dir='{side}'>{cells}</div>",
                            unsafe_allow_html=True)

    # ===================== Self-learning forecast =====================
    if _LAB == "learn":
        if p_t.empty:
            st.info(tr("يحتاج التوقع ذاتي التعلم إلى بيانات السباق، وهي غير متاحة الآن.", "The self-learning forecast needs the race data, which is unavailable now."))
        else:
            weights = model_lab.current_weights(p_t, models_ok)
            now_fc = {m: d for m, (ok_, d) in ((m, fetch_lab_now(m)) for m in models_ok) if ok_}
            blend = model_lab.blend_forecast(now_fc, weights, "temp")
            names_lab = {c: (v[0] if lang == "ar" else v[1]) for c, v in model_lab.AIRPORTS.items()}
            ap = st.selectbox(tr("المطار", "Airport"), LAB_CODES, format_func=lambda c: names_lab[c], key="lab_ap")
            w, b = weights.get(ap) or weights.get("_all") or ({}, {})
            wcols = st.columns(max(1, len(w)))
            for col_, (m, wv) in zip(wcols, sorted(w.items(), key=lambda x: -x[1])):
                label, k, colr = model_lab.MODELS[m]
                col_.markdown(
                    f"<div class='wt-card' style='border-color:{colr}'><small>{'🤖 ' if k == 'ai' else ''}{label}</small>"
                    f"<b style='color:{colr}'>{wv * 100:.0f}%</b><span>{tr('تصحيح', 'correction')} <bdi>{-b.get(m, 0):+.1f}°</bdi></span></div>",
                    unsafe_allow_html=True,
                )
            st.caption(tr("وزن كل نموذج في توقع 71WM لهذا المطار، تعلّمه من آخر 14 يوماً، مع التصحيح الذي يُطبّق على انحيازه.",
                          "Each model's weight in the 71WM forecast for this airport, learned from the last 14 days, and the bias correction applied."))
            fig = go.Figure()
            for m, d in now_fc.items():
                part = d[d["station"] == ap]
                label, k, colr = model_lab.MODELS[m]
                fig.add_trace(go.Scatter(x=part["time"] + pd.Timedelta(hours=4), y=part["temp"], name=label, mode="lines",
                                         line=dict(color=colr, width=1.6, dash="dot")))
            bp = blend[blend["station"] == ap] if not blend.empty else pd.DataFrame()
            if not bp.empty:
                fig.add_trace(go.Scatter(x=bp["time"] + pd.Timedelta(hours=4), y=bp["blend"], name=tr("توقع 71WM ذاتي التعلم", "71WM self-learning"),
                                         mode="lines", line=dict(color="#d4af37", width=5)))
            recent_obs = lab_obs[(lab_obs["station"] == ap) & (lab_obs["time"] >= lab_obs["time"].max() - pd.Timedelta(hours=36))] if ok_obs else pd.DataFrame()
            if not recent_obs.empty:
                fig.add_trace(go.Scatter(x=recent_obs["time"] + pd.Timedelta(hours=4), y=recent_obs["temp"], name=tr("الرصد الفعلي", "Observed"),
                                         mode="markers", marker=dict(color="#0f172a", size=6)))
            fig.add_vline(x=pd.Timestamp(uae_now), line_dash="dot", line_color="#334155")
            fig.update_layout(height=430, margin=dict(l=8, r=8, t=10, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                              yaxis=dict(title="°C", gridcolor="#eef2f7"), xaxis=dict(title=tr("بتوقيت الإمارات", "UAE time")),
                              legend=dict(orientation="h", y=-0.2), hovermode="x unified", font=dict(size=13))
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            if not bp.empty:
                nxt = bp[(bp["time"] + pd.Timedelta(hours=4)).dt.normalize() == pd.Timestamp(uae_now).normalize() + pd.Timedelta(days=1)]
                if not nxt.empty:
                    st.markdown(
                        f"<div class='bl-box' dir='{side}'><p>🧠 <b>{tr('توقع 71WM للغد في', '71WM forecast for tomorrow at')} {names_lab[ap]}:</b> "
                        f"{tr('العظمى', 'max')} <b>{nxt['blend'].max():.1f}°</b> · {tr('الصغرى', 'min')} <b>{nxt['blend'].min():.1f}°</b></p></div>",
                        unsafe_allow_html=True,
                    )
        with st.expander(tr("كيف يتعلم توقع 71WM؟", "How does the 71WM forecast learn?")):
            st.markdown(tr(
                "1. **الحَكَم**: تقارير METAR الفعلية لثمانية مطارات من أرشيف Iowa Environmental Mesonet.\n"
                "2. **المتسابقون**: ما توقعه كل نموذج قبل 24 ساعة من وقت الرصد (Open-Meteo Previous Runs API): نموذج الذكاء الاصطناعي AIFS من المركز الأوروبي، ونماذجه الفيزيائية IFS، وGFS الأمريكي، وICON الألماني.\n"
                "3. **المقارنة** في الساعات 00 و06 و12 و18 بالتوقيت العالمي، لأن AIFS يصدر كل 6 ساعات، فتكون المقارنة عادلة.\n"
                "4. **التعلم**: لكل مطار يُحسب انحياز كل نموذج خلال آخر 14 يوماً ويُصحَّح، ثم يُعطى وزناً يتناسب عكسياً مع مربع خطئه بعد التصحيح، مع تقريب الأوزان قليلاً نحو التساوي حتى لا يسيطر نموذج بسبب أسبوع محظوظ.\n"
                "5. **الاختبار العادل**: يُقيَّم توقع 71WM في كل يوم بأوزان تعلمها من الأيام السابقة فقط، فلا يرى اليوم الذي يُختبر عليه.",
                "1. **Referee**: actual METAR reports at eight airports from the Iowa Environmental Mesonet archive.\n"
                "2. **Contestants**: what each model predicted 24 h before the observation (Open-Meteo Previous Runs API): ECMWF's AI model AIFS, ECMWF IFS, NOAA GFS and DWD ICON.\n"
                "3. **Comparison** at 00, 06, 12 and 18 UTC, since AIFS is 6-hourly, to keep it fair.\n"
                "4. **Learning**: for each airport, each model's bias over the last 14 days is removed, then it is weighted by the inverse of its squared error, nudged slightly towards equal weights so one lucky week does not dominate.\n"
                "5. **Fair test**: each day's 71WM forecast uses weights learned only from earlier days, so it never sees the day it is scored on.",
            ))

    # ===================== Learning engine =====================
    if _LAB == "engine":
        LEARNED_NOW = trained_learner()
        if not LEARNED_NOW:
            st.info(tr("محرك التعلم لم يتدرّب بعد (أرشيف الرصد أو التوقعات السابقة غير متاح الآن). يعمل التنبؤ حالياً بالمتوسط التقليدي للنماذج.",
                       "The learning engine has not trained yet (observation archive or past forecasts unavailable). The forecast currently uses the plain model mean."))
        else:
            rep_rows = learner.summary(LEARNED_NOW, lang)["rows"]
            ens_now = globals().get("ENS") or {}
            res_now = globals().get("residuals") or {}
            chips = (f"<span class='src-chip live'>🧠 {tr('تصحيح انحياز لكل نموذج ومدة وساعة', 'Bias per model, lead and hour')}</span>"
                     f"<span class='src-chip live'>🤖 {tr('AIFS ضمن المزج', 'AIFS in the blend')}</span>"
                     f"<span class='src-chip {'live' if ens_now else 'model'}'>🎲 {tr('مجموعة 51 عضواً', '51-member ensemble')}: {len(ens_now)} {tr('نقطة', 'points')}</span>"
                     f"<span class='src-chip {'live' if res_now else 'model'}'>📡 {tr('تصحيح بالرصد الحي', 'Live nudging')}: {len(res_now)} {tr('مطارات', 'airports')}</span>")
            st.markdown(f"<div class='src-row' dir='{side}'>{chips}</div>", unsafe_allow_html=True)
            if rep_rows:
                cards = ""
                for r in rep_rows:
                    good = r["gain"] > 0
                    unit = tr(" كم/س", " km/h") if r["var"] == "wind" else "°"
                    cards += (
                        f"<div class='eng-card'><div class='eng-var'>{r['label']}</div>"
                        f"<div class='eng-nums'><span><small>{tr('أفضل نموذج منفرد', 'Best single model')}</small>"
                        f"<b><bdi>{r['best_raw']:.2f}</bdi>{unit}</b><em>{model_lab.MODELS.get(r['best_raw_model'], (r['best_raw_model'],))[0] if r['best_raw_model'] in model_lab.MODELS else r['best_raw_model']}</em></span>"
                        f"<span class='arrow'>←</span>"
                        f"<span><small>{tr('توقع 71WM المتعلّم', '71WM learned')}</small><b style='color:{'#15803d' if good else '#b45309'}'><bdi>{r['learned']:.2f}</bdi>{unit}</b>"
                        f"<em>{r['method']}</em></span></div>"
                        f"<div class='eng-gain' style='background:{'#dcfce7' if good else '#fef3c7'}'>"
                        f"{tr('تحسّن الدقة', 'Accuracy gain')} <b><bdi>{r['gain']:+.0f}%</bdi></b></div></div>"
                    )
                st.markdown(f"<div class='eng-grid' dir='{side}'>{cards}</div>", unsafe_allow_html=True)
                st.caption(tr(
                    f"متوسط الخطأ في توقع اليوم الأول على {rep_rows[0]['n']} قراءة من آخر 14 يوماً، وكل يوم يُتنبأ به بما تعلمه المحرك من الأيام السابقة فقط. أُضيف «ECMWF IFS 9 كم» إلى المقارنة لأنه النموذج المستخدم في التنبؤ الأساسي.",
                    f"Mean day-1 error over {rep_rows[0]['n']} readings from the last 14 days; each day is forecast only from what the engine learned on earlier days.",
                ))
                # method comparison
                mfig = go.Figure()
                mnames = {"mean": tr("متوسط مصحَّح", "Corrected mean"), "invmse": tr("أوزان الدقة", "Accuracy weights"), "ridge": tr("انحدار ريدج", "Ridge")}
                for r in rep_rows:
                    xs = [model_lab.MODELS[m][0] if m in model_lab.MODELS else ("ECMWF IFS 9km" if m == "ecmwf_ifs" else m) for m in r["raw"]] + [mnames[k] for k in r["methods"]]
                    ys = list(r["raw"].values()) + list(r["methods"].values())
                    mfig.add_trace(go.Bar(x=xs, y=ys, name=r["label"], text=[f"{v:.2f}" for v in ys], textposition="outside"))
                mfig.update_layout(barmode="group", height=380, margin=dict(l=8, r=8, t=10, b=8), paper_bgcolor="rgba(0,0,0,0)",
                                   plot_bgcolor="#ffffff", yaxis=dict(title=tr("متوسط الخطأ", "Mean error"), gridcolor="#eef2f7"),
                                   legend=dict(orientation="h", y=-0.2), font=dict(size=13))
                st.plotly_chart(mfig, use_container_width=True, config={"displayModeBar": False})
            # diurnal bias profiles
            st.markdown(f"<div class='sec-mini'>{tr('انحياز النماذج على مدار اليوم', 'Model bias through the day')}</div>", unsafe_allow_html=True)
            b1, b2 = st.columns(2)
            var_names = {"temp": tr("الحرارة", "Temperature"), "dew": tr("نقطة الندى", "Dew point"), "wind": tr("الرياح", "Wind")}
            vsel = b1.selectbox(tr("المتغير", "Variable"), list(var_names), format_func=var_names.get, key="eng_var")
            ap_names = {c: v[0] if lang == "ar" else v[1] for c, v in model_lab.AIRPORTS.items()}
            apsel = b2.selectbox(tr("المكان", "Place"), ["_all"] + LEARN_CODES,
                                 format_func=lambda c: tr("الدولة كلها", "Whole country") if c == "_all" else ap_names[c], key="eng_ap")
            node = (LEARNED_NOW.get(vsel) or {}).get(1)
            if node:
                fit = node["fits"].get(apsel) or node["fits"]["_all"]
                hours = list(range(24))
                bf = go.Figure()
                for m, prof in fit["bias"].items():
                    label = model_lab.MODELS[m][0] if m in model_lab.MODELS else "ECMWF IFS 9km"
                    colr = model_lab.MODELS[m][2] if m in model_lab.MODELS else "#dc2626"
                    bf.add_trace(go.Scatter(x=[(h + 4) % 24 for h in hours], y=[learner.interp_bucket(prof, h) for h in hours],
                                            mode="lines+markers", name=label, line=dict(color=colr, width=2.5)))
                bf.add_hline(y=0, line_color="#334155")
                bf.update_layout(height=340, margin=dict(l=8, r=8, t=10, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
                                 xaxis=dict(title=tr("الساعة بتوقيت الإمارات", "UAE hour"), dtick=3, categoryorder="array"),
                                 yaxis=dict(title=tr("الانحياز (النموذج ناقص الرصد)", "Bias (model minus obs)"), gridcolor="#eef2f7"),
                                 legend=dict(orientation="h", y=-0.25), font=dict(size=13))
                bf.update_xaxes(range=[-0.5, 23.5])
                st.plotly_chart(bf, use_container_width=True, config={"displayModeBar": False})
                st.caption(tr("فوق الصفر: النموذج أعلى من الواقع في تلك الساعة، ويطرح المحرك هذا الفرق تلقائياً قبل حساب التنبؤ.",
                              "Above zero: the model reads higher than reality at that hour; the engine removes this before forecasting."))
                # weights by lead time
                wl = go.Figure()
                for lead in learner.LEADS:
                    nd = (LEARNED_NOW.get(vsel) or {}).get(lead)
                    if not nd:
                        continue
                    f_ = nd["fits"].get(apsel) or nd["fits"]["_all"]
                    for m, w in f_["weights"].items():
                        label = model_lab.MODELS[m][0] if m in model_lab.MODELS else "ECMWF IFS 9km"
                        colr = model_lab.MODELS[m][2] if m in model_lab.MODELS else "#dc2626"
                        wl.add_trace(go.Bar(x=[tr(f"اليوم {lead}", f"Day {lead}")], y=[w], name=label, marker_color=colr,
                                            showlegend=(lead == 1), text=f"{w * 100:.0f}%", textposition="inside"))
                wl.update_layout(barmode="stack", height=300, margin=dict(l=8, r=8, t=10, b=8), paper_bgcolor="rgba(0,0,0,0)",
                                 plot_bgcolor="#ffffff", yaxis=dict(title=tr("الوزن", "Weight"), tickformat=".0%", gridcolor="#eef2f7"),
                                 legend=dict(orientation="h", y=-0.25), font=dict(size=13))
                st.markdown(f"<div class='bl-label'>{tr('ثقة المحرك بكل نموذج حسب مدة التوقع', 'Trust in each model by lead time')}</div>", unsafe_allow_html=True)
                st.plotly_chart(wl, use_container_width=True, config={"displayModeBar": False})
            if res_now:
                rr = " · ".join(f"{ap_names[k]} <b><bdi>{v:+.1f}°</bdi></b>" for k, v in res_now.items())
                st.markdown(f"<div class='bl-box' dir='{side}'><p>📡 {tr('فرق الرصد الحالي عن التنبؤ، ويُصحَّح تدريجياً خلال 6 ساعات', 'Current observation minus forecast, faded out over 6 hours')}: {rr}</p></div>",
                            unsafe_allow_html=True)
        with st.expander(tr("كيف يعمل محرك التعلم؟", "How does the learning engine work?")):
            st.markdown(tr(
                "1. **ما يتعلمه**: لكل نموذج (ECMWF IFS 9 كم، AIFS، GFS، ICON) ولكل متغير (الحرارة، نقطة الندى، الرياح) ولكل مدة توقع (اليوم 1 و2 و3) ولكل وقت من اليوم: كم يخطئ النموذج عادةً، من آخر 46 يوماً من الرصد الفعلي في 8 مطارات.\n"
                "2. **الأيام الأحدث أهم**: يقل وزن اليوم إلى النصف كل 10 أيام، فيتكيف المحرك مع تغيّر الموسم.\n"
                "3. **ثلاث طرق للمزج**: المتوسط بعد التصحيح، وأوزان حسب الدقة، وانحدار ريدج. يختار المحرك الأفضل تلقائياً لكل متغير، باختبار عادل على آخر 14 يوماً لم يتعلم منها.\n"
                "4. **من المطارات إلى كل المحطات**: كل محطة تأخذ تصحيح أقرب مطار، ويقل أثره مع المسافة لصالح التصحيح الوطني.\n"
                "5. **التصحيح يدخل قبل حساب الظواهر**: تُصحَّح الحرارة والرطوبة والرياح في كل نموذج قبل حساب احتمالات الضباب والكوس والغبار، فتتحسن هذه الاحتمالات أيضاً.\n"
                "6. **الرصد الحي**: آخر تقرير METAR يصحح الساعات الست الأولى تدريجياً، بحد أقصى 4°.\n"
                "7. **احتمال المطر من 51 توقعاً**: يُمزج احتمال المطر بنسبة الأعضاء الممطرة في مجموعة ECMWF، وتُخفَّض احتمالات العواصف التي لا يدعمها أي عضو ممطر.\n"
                "8. **يتجدد كل 6 ساعات** مع وصول رصد جديد، وإن تعذّرت البيانات يعود التنبؤ تلقائياً إلى المتوسط التقليدي.",
                "1. **What it learns**: for every model (ECMWF IFS 9 km, AIFS, GFS, ICON), variable (temperature, dew point, wind), lead day (1, 2, 3) and time of day — the usual error, from the last 46 days of observations at 8 airports.\n"
                "2. **Recent days matter more**: a day's weight halves every 10 days, so the engine adapts to the season.\n"
                "3. **Three blending methods**: corrected mean, accuracy weights and ridge regression. The best one per variable is chosen automatically by a fair test on the last 14 days it did not train on.\n"
                "4. **From airports to every station**: each station takes the nearest airport's correction, fading with distance toward the national one.\n"
                "5. **Corrections go in before the weather rules**: temperature, humidity and wind are corrected in each model before fog, Al-Kous and dust probabilities are computed, so those improve too.\n"
                "6. **Live observations**: the latest METAR adjusts the first six hours, capped at 4°.\n"
                "7. **Rain from 51 forecasts**: rain probability is blended with the share of rainy members in the ECMWF ensemble, and storms no member supports are scaled down.\n"
                "8. **Retrains every 6 hours**; if data is missing the forecast falls back to the plain mean automatically.",
            ))


if _PAGE == "culture":
    from html import escape as _esc

    _ar = lang == "ar"
    _dir = "rtl" if _ar else "ltr"
    _align = "right" if _ar else "left"
    _now_ts = pd.Timestamp(uae_now).floor("h")
    _today = uae_now.date()
    _ITEMS = culture.all_items()
    _BY_CODE = {it["code"]: it for it in _ITEMS}
    _MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
    _IMG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "imagine_images")

    @st.cache_data(show_spinner=False, max_entries=60)
    def culture_image_b64(fname: str) -> str:
        try:
            with open(os.path.join(_IMG_DIR, fname), "rb") as fh:
                return base64.b64encode(fh.read()).decode()
        except Exception:
            return ""

    def _name(it: Dict) -> str:
        return it["ar"] if _ar else it["en"]

    def _cat(it: Dict) -> Tuple[str, str, str]:
        ar_, en_, icon_, col_ = culture.CATEGORIES[it["cat"]]
        return (ar_ if _ar else en_), icon_, col_

    # ---------------- live links between every phenomenon and the forecast ----------------
    _live: Dict[str, Dict] = {}
    for it in _ITEMS:
        try:
            s_ = culture.live_status(it["code"], df, lang, _now_ts, station_label)
        except Exception:
            s_ = None
        if s_:
            _live[it["code"]] = s_
    _ranked = sorted(_live.items(), key=lambda kv: -kv[1]["level"])
    # one entry per forecast index (several phenomena share the same index)
    _families: Dict[str, Dict] = {}
    for c_, s_ in _ranked:
        _families.setdefault(culture.LIVE_COLUMN.get(c_, "cold"), s_)
    _likely_fams = [f_ for f_, s_ in _families.items() if s_["likely"]]
    if _likely_fams:
        _top_fam = max(_likely_fams, key=lambda f_: _families[f_]["level"])
        _pick = _BY_CODE[culture.PRIMARY.get(_top_fam, _ranked[0][0])]
        _pick_reason = tr("اختارها الذكاء الاصطناعي اليوم لأن النماذج تتوقع ظروفها خلال 48 ساعة.",
                          "Picked by the AI today because the models expect it within 48 hours.")
    else:
        _pick = culture.of_the_day(_today)
        _pick_reason = tr("الجو هادئ، فاخترنا لك ظاهرة اليوم من الموسوعة.",
                          "The weather is calm, so today's pick comes from the encyclopedia.")
    _dur = culture.dur_info(_today, lang)

    # almanac: records for this calendar day
    _rec = None
    try:
        _alm = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                        "climate_yearly_almanac_till_dec_20252.csv"), header=1)
        _r = _alm[(_alm["month"].astype(str).str.lower() == uae_now.strftime("%B").lower())
                  & (_alm["month_day"].astype(int) == uae_now.day)]
        if not _r.empty:
            _rec = _r.iloc[0]
    except Exception:
        _rec = None
    _day_df = df[df["TS"].dt.date == _today] if (not df.empty and "TS" in df) else pd.DataFrame()

    def _num(v) -> Optional[float]:
        try:
            v = float(v)
            return None if np.isnan(v) else v
        except Exception:
            return None

    # ======================= animated hero =======================
    _h = uae_now.hour
    if 5 <= _h < 7:
        _sky = "linear-gradient(180deg,#1e3a8a 0%,#f97316 70%,#fde68a 100%)"
    elif 7 <= _h < 16:
        _sky = "linear-gradient(180deg,#0369a1 0%,#38bdf8 60%,#bae6fd 100%)"
    elif 16 <= _h < 19:
        _sky = "linear-gradient(180deg,#312e81 0%,#db2777 55%,#fb923c 100%)"
    else:
        _sky = "linear-gradient(180deg,#020617 0%,#0f172a 55%,#1e293b 100%)"
    _sun_frac = min(1.0, max(0.0, (uae_now.hour + uae_now.minute / 60 - 6) / 12))
    _is_day = 6 <= _h < 18
    _particle = {"litho": "dust", "hydro": "rain", "electro": "rain"}.get(_pick["cat"], "stars" if not _is_day else "none")
    _rec_txt = (f"{_num(_rec['highest_temperature_value']):.1f}°" if _rec is not None and _num(_rec["highest_temperature_value"]) is not None else "—")
    _chips = [
        ("🌟", tr("الدر الحالي", "Current dur"), _dur["title"]),
        ("🔭", tr("ظاهرة اليوم", "Phenomenon of the day"), _name(_pick)),
        ("📅", tr("أعلى حرارة سُجلت في مثل اليوم", "Record high on this date"), _rec_txt),
        ("📡", tr("مؤشرات نشطة خلال 48 ساعة", "Active indices in 48 h"), f"{len(_likely_fams)} / {len(_families)}"),
    ]
    _chips_html = "".join(
        f"<div class='chip' style='animation-delay:{0.25 + i * 0.15:.2f}s'><span class='ic'>{ic}</span>"
        f"<div><div class='k'>{_esc(k)}</div><div class='v'><bdi>{_esc(v)}</bdi></div></div></div>"
        for i, (ic, k, v) in enumerate(_chips))
    components.html(f"""
<!doctype html><html><head><meta charset="utf-8">
<style>
@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;700;900&display=swap');
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:'Tajawal',system-ui,sans-serif;background:transparent}}
.hero{{position:relative;height:300px;border-radius:22px;overflow:hidden;background:{_sky};direction:{_dir};color:#fff;
  box-shadow:0 18px 40px rgba(15,23,42,.25)}}
.sun{{position:absolute;width:70px;height:70px;border-radius:50%;
  left:calc({_sun_frac * 100:.1f}% - 35px);top:{(1 - math.sin(math.pi * _sun_frac)) * 120 + 18:.0f}px;
  background:radial-gradient(circle,#fff7c2 0%,#fde047 45%,rgba(253,224,71,0) 72%);animation:glow 4s ease-in-out infinite}}
.moon{{position:absolute;width:46px;height:46px;border-radius:50%;right:12%;top:28px;box-shadow:-12px 6px 0 0 #f1f5f9;animation:glow 5s infinite}}
@keyframes glow{{50%{{filter:brightness(1.25);transform:scale(1.05)}}}}
.cloud{{position:absolute;z-index:1;height:34px;border-radius:40px;background:rgba(255,255,255,.55);filter:blur(1px);animation:drift linear infinite}}
.cloud:before,.cloud:after{{content:'';position:absolute;background:inherit;border-radius:50%}}
.cloud:before{{width:46%;height:150%;top:-60%;left:16%}}.cloud:after{{width:34%;height:120%;top:-40%;left:52%}}
@keyframes drift{{from{{transform:translateX(-260px)}}to{{transform:translateX(1400px)}}}}
.p{{position:absolute;top:-10px;animation:fall linear infinite;opacity:.8}}
.rain .p{{width:2px;height:16px;background:linear-gradient(transparent,#e0f2fe)}}
.dust .p{{width:5px;height:5px;border-radius:50%;background:#fcd34d;animation-name:blow}}
.stars .p{{width:2px;height:2px;border-radius:50%;background:#fff;animation-name:twinkle}}
@keyframes fall{{to{{transform:translate(-30px,330px)}}}}
@keyframes blow{{from{{transform:translate(0,40px)}}to{{transform:translate(-700px,200px);opacity:0}}}}
@keyframes twinkle{{0%,100%{{opacity:.2}}50%{{opacity:1}}}}
.dunes{{position:absolute;bottom:-2px;left:0;width:100%;height:90px}}
.title{{position:absolute;z-index:3;top:30px;{'right' if _ar else 'left'}:34px;max-width:70%}}
.title h1{{font-size:38px;font-weight:900;letter-spacing:.3px;text-shadow:0 4px 18px rgba(0,0,0,.35);animation:rise .9s ease both}}
.title p{{font-size:16px;opacity:.95;margin-top:6px;text-shadow:0 2px 8px rgba(0,0,0,.4);animation:rise .9s .15s ease both}}
.badge{{display:inline-block;margin-top:10px;font-size:12px;font-weight:700;padding:4px 12px;border-radius:999px;
  background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.35);backdrop-filter:blur(6px);animation:rise .9s .3s ease both}}
.badge i{{display:inline-block;width:8px;height:8px;border-radius:50%;background:#4ade80;margin-inline-end:6px;animation:pulse 1.6s infinite}}
@keyframes pulse{{0%{{box-shadow:0 0 0 0 rgba(74,222,128,.8)}}100%{{box-shadow:0 0 0 10px rgba(74,222,128,0)}}}}
@keyframes rise{{from{{opacity:0;transform:translateY(16px)}}to{{opacity:1;transform:none}}}}
.chips{{position:absolute;z-index:3;bottom:16px;left:16px;right:16px;display:grid;grid-template-columns:repeat(4,1fr);gap:10px}}
.chip{{display:flex;gap:10px;align-items:center;padding:10px 12px;border-radius:14px;background:rgba(15,23,42,.42);
  border:1px solid rgba(255,255,255,.18);backdrop-filter:blur(8px);animation:rise .8s ease both}}
.chip .ic{{font-size:24px}}.chip .k{{font-size:11.5px;opacity:.85}}.chip .v{{font-size:15px;font-weight:800}}
@media(max-width:760px){{.chips{{grid-template-columns:repeat(2,1fr)}}.title h1{{font-size:28px}}.hero{{height:340px}}}}
</style></head><body>
<div class="hero">
  {'<div class="sun"></div>' if _is_day else '<div class="moon"></div>'}
  <div class="cloud" style="width:150px;top:60px;animation-duration:48s"></div>
  <div class="cloud" style="width:100px;top:118px;animation-duration:66s;animation-delay:-30s;opacity:.6"></div>
  <div class="cloud" style="width:190px;top:24px;animation-duration:80s;animation-delay:-55s;opacity:.5"></div>
  <div id="fx" class="{_particle}"></div>
  <svg class="dunes" viewBox="0 0 1200 90" preserveAspectRatio="none">
    <path d="M0 60 Q150 20 300 55 T600 50 T900 58 T1200 45 V90 H0Z" fill="rgba(251,191,36,.55)"/>
    <path d="M0 75 Q200 45 420 72 T820 68 T1200 70 V90 H0Z" fill="rgba(217,119,6,.75)"/>
  </svg>
  <div class="title">
    <h1>{tr('بوابة الثقافة الجوية', 'Weather Knowledge Portal')}</h1>
    <p>{tr('تعلّم الطقس كما يحدث الآن فوق الإمارات: موسوعة تفاعلية، ومختبر متحرك، وتقويم الدرور، ومعلّم ذكي.',
           'Learn weather as it happens over the UAE: an interactive encyclopedia, an animated lab, the Durur calendar and an AI tutor.')}</p>
    <span class="badge"><i></i>{tr('مرتبطة بالتنبؤ الحي لـ 71WM', 'Linked to the live 71WM forecast')}</span>
  </div>
  <div class="chips">{_chips_html}</div>
</div>
<script>
const fx=document.getElementById('fx'), kind=fx.className;
const n = kind==='rain'?70: kind==='dust'?60: kind==='stars'?80:0;
for(let i=0;i<n;i++){{const d=document.createElement('div');d.className='p';
 d.style.left=(Math.random()*110)+'%';
 if(kind==='stars'){{d.style.top=(Math.random()*55)+'%';d.style.animationDuration=(1.5+Math.random()*3)+'s';}}
 else if(kind==='dust'){{d.style.top=(30+Math.random()*60)+'%';d.style.animationDuration=(3+Math.random()*4)+'s';}}
 else {{d.style.animationDuration=(0.6+Math.random()*0.7)+'s';}}
 d.style.animationDelay=(-Math.random()*5)+'s';fx.appendChild(d);}}
</script></body></html>""", height=350 if not _ar else 350)

    # ======================= AI phenomena radar =======================
    st.markdown(f"<div class='sec-title'>📡 {tr('رادار الظواهر: ما الذي قد تراه في سماء الإمارات خلال 48 ساعة؟', 'Phenomena radar: what might you see over the UAE in the next 48 hours?')}</div>"
                f"<div class='sec-sub'>{tr('يربط الذكاء الاصطناعي كل ظاهرة في الموسوعة بمؤشرها في التنبؤ الحي، ويرتّبها حسب فرصة حدوثها.', 'The AI links every encyclopedia phenomenon to its index in the live forecast and ranks them by chance.')}</div>",
                unsafe_allow_html=True)
    if _ranked:
        # one card per indicator family, strongest first
        _seen_ind, _cards = set(), []
        for c_, s_ in _ranked:
            fam = culture.LIVE_COLUMN.get(c_, "cold")
            if fam in _seen_ind:
                continue
            _seen_ind.add(fam)
            prim = culture.PRIMARY.get(fam, c_)
            _cards.append((prim if prim in _BY_CODE else c_, s_))
            if len(_cards) == 6:
                break
        _html = []
        for i, (c_, s_) in enumerate(_cards):
            it = _BY_CODE[c_]
            cname, cicon, ccol = _cat(it)
            lvl = max(3.0, min(100.0, float(s_["level"])))
            colr = "#dc2626" if lvl >= 60 else "#f59e0b" if lvl >= 30 else "#16a34a"
            tag = (tr("مرجّحة", "Likely") if s_["likely"] else tr("ممكنة", "Possible") if lvl >= 20 else tr("مستبعدة", "Unlikely"))
            _html.append(
                f"<div class='cr-card' style='animation-delay:{i * 0.08:.2f}s;border-top:4px solid {ccol}'>"
                f"<div class='cr-top'><span class='cr-ic'>{cicon}</span><b>{_esc(_name(it))}</b>"
                f"<span class='cr-tag' style='background:{colr}1a;color:{colr}'>{tag}</span></div>"
                f"<div class='cr-bar'><div style='width:{lvl:.0f}%;background:{colr}'></div></div>"
                f"<div class='cr-txt'>{_esc(s_['text'])}</div></div>")
        st.markdown(f"""<style>
.cr-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;direction:{_dir};text-align:{_align};margin-bottom:8px}}
@media(max-width:900px){{.cr-grid{{grid-template-columns:1fr}}}}
.cr-card{{background:#fff;border:1px solid #e2e8f0;border-radius:16px;padding:12px 14px;box-shadow:0 6px 18px rgba(15,23,42,.06);
  animation:crIn .6s ease both;transition:transform .25s, box-shadow .25s}}
.cr-card:hover{{transform:translateY(-4px);box-shadow:0 14px 28px rgba(15,23,42,.12)}}
@keyframes crIn{{from{{opacity:0;transform:translateY(14px) scale(.98)}}to{{opacity:1;transform:none}}}}
.cr-top{{display:flex;align-items:center;gap:8px;font-size:16px;color:#0f172a}}.cr-ic{{font-size:22px}}
.cr-tag{{margin-inline-start:auto;font-size:12px;font-weight:800;padding:2px 10px;border-radius:999px}}
.cr-bar{{height:8px;background:#f1f5f9;border-radius:99px;margin:10px 0 8px;overflow:hidden}}
.cr-bar div{{height:100%;border-radius:99px;animation:grow 1.4s cubic-bezier(.2,.8,.2,1) both;transform-origin:{'right' if _ar else 'left'}}}
@keyframes grow{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
.cr-txt{{font-size:13.5px;color:#475569;line-height:1.6}}
</style><div class='cr-grid'>{''.join(_html)}</div>""", unsafe_allow_html=True)
    else:
        st.info(tr("بيانات التنبؤ غير متاحة الآن، لذا يعمل الرادار بعد عودتها.", "Forecast data is unavailable right now; the radar resumes when it returns."))

    # ---------------- lesson display (light card / kids cartoon) ----------------
    def render_lesson(txt: str, level: str, it: Optional[Dict] = None) -> None:
        kids = level in ("أطفال", "Kids")
        if not kids:
            body = culture.md_to_html(txt)
            st.markdown(f"""<style>
.lesson{{direction:{_dir};text-align:{_align};background:linear-gradient(135deg,#ffffff,#f0f9ff);border:1px solid #bae6fd;
  border-{'right' if _ar else 'left'}:6px solid #0284c7;border-radius:20px;padding:18px 22px;margin:8px 0 16px;
  box-shadow:0 12px 28px rgba(2,132,199,.10)}}
.lesson .tg{{display:inline-block;background:#0284c7;color:#fff !important;font-size:13px;font-weight:800;border-radius:99px;padding:3px 12px;margin-bottom:8px}}
.lesson p,.lesson li{{color:#0f172a !important;font-size:17px !important;line-height:1.95;margin:0 0 10px;animation:lsIn .6s ease both}}
.lesson p.hd{{font-weight:900;font-size:19px !important;color:#075985 !important}}
.lesson b{{color:#0369a1 !important}}.lesson ul{{margin:0 0 10px;padding-inline-start:1.3rem}}
.lesson > *:nth-child(2){{animation-delay:.1s}}.lesson > *:nth-child(3){{animation-delay:.3s}}.lesson > *:nth-child(4){{animation-delay:.5s}}
.lesson > *:nth-child(5){{animation-delay:.7s}}.lesson > *:nth-child(6){{animation-delay:.9s}}
@keyframes lsIn{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:none}}}}
</style><div class='lesson'><span class='tg'>🎓 {_esc(level)}</span>{body}</div>""", unsafe_allow_html=True)
            return
        lines = culture.clean_lines(txt)[:7] or [txt]
        cat = (it or {}).get("cat", "cloud")
        title = _name(it) if it else tr("المعلّم الصغير", "Little tutor")
        scene = {
            "litho": "<g id='fx'></g><path d='M0 250 Q200 205 400 245 T800 238 V300 H0Z' fill='#fbbf24'/><path d='M0 270 Q250 240 520 268 T800 262 V300 H0Z' fill='#f59e0b'/>",
            "hydro": "<g id='fx'></g><path d='M0 255 Q400 235 800 255 V300 H0Z' fill='#38bdf8'/>",
            "electro": "<g id='fx'></g><polyline id='bolt' points='420,150 395,200 420,200 392,255' fill='none' stroke='#facc15' stroke-width='9' stroke-linejoin='round' opacity='0'/><path d='M0 260 Q400 240 800 260 V300 H0Z' fill='#86efac'/>",
            "photo": "<g fill='none' stroke-width='14' stroke-linecap='round'>" + "".join(
                f"<path class='rb' d='M140 280 A260 230 0 0 1 660 280' stroke='{c}' transform='translate(0,{i * 14})' style='animation-delay:{i * .15:.2f}s'/>"
                for i, c in enumerate(["#ef4444", "#f97316", "#facc15", "#22c55e", "#3b82f6", "#8b5cf6"])) + "</g><path d='M0 262 Q400 245 800 262 V300 H0Z' fill='#86efac'/>",
            "wind": "<g id='fx'></g><path d='M0 260 Q400 240 800 260 V300 H0Z' fill='#86efac'/>",
            "cloud": "<g id='fx'></g><path d='M0 260 Q400 240 800 260 V300 H0Z' fill='#86efac'/>",
        }.get(cat, "")
        lines_js = json.dumps(lines, ensure_ascii=False)
        components.html(f"""<!doctype html><html><head><meta charset='utf-8'><style>
@import url('https://fonts.googleapis.com/css2?family=Baloo+Bhaijaan+2:wght@500;700;800&display=swap');
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:'Baloo Bhaijaan 2','Tajawal',system-ui,sans-serif;direction:{_dir}}}
.k{{border-radius:28px;overflow:hidden;background:#fff;border:4px solid #fde68a;box-shadow:0 14px 34px rgba(234,179,8,.25)}}
svg{{display:block;width:100%;height:auto;direction:ltr;background:linear-gradient(180deg,#7dd3fc,#e0f2fe)}}
.mascot{{animation:bob 2.6s ease-in-out infinite;transform-origin:400px 120px}}@keyframes bob{{50%{{transform:translateY(-10px)}}}}
.eye{{animation:blink 4s infinite;transform-origin:center;transform-box:fill-box}}@keyframes blink{{0%,92%,100%{{transform:scaleY(1)}}95%{{transform:scaleY(.1)}}}}
.talk .mouth{{animation:talk .35s infinite alternate}}@keyframes talk{{to{{transform:scaleY(.4)}}}}
.mouth{{transform-origin:center;transform-box:fill-box}}
.sunr{{animation:spin 18s linear infinite;transform-origin:90px 70px}}@keyframes spin{{to{{transform:rotate(360deg)}}}}
.rb{{stroke-dasharray:900;stroke-dashoffset:900;animation:draw 2.2s ease forwards}}@keyframes draw{{to{{stroke-dashoffset:0}}}}
.bub{{position:relative;margin:-6px 18px 0;background:#fff7ed;border:3px solid #fdba74;border-radius:22px;padding:16px 20px;min-height:96px;
  font-size:24px;line-height:1.6;color:#7c2d12;font-weight:700;text-align:{_align}}}
.bub:before{{content:'';position:absolute;top:-16px;left:50%;border:14px solid transparent;border-bottom-color:#fdba74;transform:translateX(-50%)}}
.bar{{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:12px 18px 16px;flex-wrap:wrap}}
.dots{{display:flex;gap:8px;direction:ltr}}.dots i{{width:14px;height:14px;border-radius:50%;background:#fde68a;transition:.3s}}
.dots i.on{{background:#f97316;transform:scale(1.3)}}
button{{font-family:inherit;font-size:18px;font-weight:800;border:none;border-radius:999px;padding:8px 18px;cursor:pointer;color:#fff;
  background:linear-gradient(135deg,#fb923c,#f43f5e);box-shadow:0 6px 0 #be123c;transition:transform .1s}}
button:active{{transform:translateY(4px);box-shadow:0 2px 0 #be123c}}button.b{{background:linear-gradient(135deg,#38bdf8,#6366f1);box-shadow:0 6px 0 #4338ca}}
.star{{position:absolute;font-size:26px;animation:pop 1.6s ease-out forwards;pointer-events:none}}
@keyframes pop{{from{{transform:translateY(0) scale(.3);opacity:1}}to{{transform:translateY(-160px) scale(1.2) rotate(40deg);opacity:0}}}}
.wrap{{position:relative}}
</style></head><body><div class='k wrap' id='wrap'>
<svg viewBox='0 0 800 300'>
 <g class='sunr'><circle cx='90' cy='70' r='34' fill='#fde047'/>{''.join(f"<line x1='90' y1='70' x2='{90 + 56 * math.cos(a / 8 * 6.283):.0f}' y2='{70 + 56 * math.sin(a / 8 * 6.283):.0f}' stroke='#fde047' stroke-width='6' stroke-linecap='round'/>" for a in range(8))}</g>
 <circle cx='80' cy='64' r='4' fill='#78350f'/><circle cx='100' cy='64' r='4' fill='#78350f'/><path d='M78 78 Q90 90 102 78' stroke='#78350f' stroke-width='4' fill='none' stroke-linecap='round'/>
 {scene}
 <g class='mascot' id='m'>
  <ellipse cx='400' cy='125' rx='110' ry='58' fill='#fff'/><circle cx='340' cy='100' r='48' fill='#fff'/><circle cx='430' cy='82' r='60' fill='#fff'/><circle cx='480' cy='112' r='42' fill='#fff'/>
  <ellipse class='eye' cx='385' cy='112' rx='9' ry='12' fill='#1e293b'/><ellipse class='eye' cx='435' cy='112' rx='9' ry='12' fill='#1e293b'/>
  <circle cx='388' cy='107' r='3' fill='#fff'/><circle cx='438' cy='107' r='3' fill='#fff'/>
  <ellipse cx='365' cy='135' rx='12' ry='7' fill='#fda4af' opacity='.7'/><ellipse cx='455' cy='135' rx='12' ry='7' fill='#fda4af' opacity='.7'/>
  <path class='mouth' d='M392 136 Q410 160 428 136 Z' fill='#be123c'/>
 </g>
 <text x='785' y='32' text-anchor='end' font-size='22' font-weight='800' fill='#0c4a6e'>{_esc(title)}</text>
</svg>
<div class='bub' id='bub'></div>
<div class='bar'><button class='b' id='pv'>{'▶' if _ar else '◀'}</button><div class='dots' id='dots'></div>
<button id='rd'>🔊 {tr('اقرأ لي', 'Read to me')}</button><button class='b' id='nx'>{'◀' if _ar else '▶'}</button></div>
</div>
<script>
const L={lines_js},cat='{cat}',lang='{'ar-SA' if _ar else 'en-US'}';let i=0,tt=null;
const bub=document.getElementById('bub'),m=document.getElementById('m'),dots=document.getElementById('dots');
L.forEach(()=>dots.appendChild(document.createElement('i')));
function type(s){{clearInterval(tt);bub.textContent='';let k=0;m.classList.add('talk');
 tt=setInterval(()=>{{bub.textContent=s.slice(0,++k);if(k>=s.length){{clearInterval(tt);m.classList.remove('talk');}}}},38);}}
function stars(){{const w=document.getElementById('wrap');for(let j=0;j<14;j++){{const e=document.createElement('div');e.className='star';
 e.textContent=['⭐','🌟','✨','🎉'][j%4];e.style.left=(5+Math.random()*90)+'%';e.style.top=(40+Math.random()*40)+'%';
 e.style.animationDelay=(Math.random()*.5)+'s';w.appendChild(e);setTimeout(()=>e.remove(),2300);}}}}
function show(k){{i=Math.max(0,Math.min(L.length-1,k));[...dots.children].forEach((d,j)=>d.classList.toggle('on',j===i));type(L[i]);
 if(cat==='electro'){{const b=document.getElementById('bolt');b.setAttribute('opacity',1);setTimeout(()=>b.setAttribute('opacity',0),220);}}
 if(i===L.length-1)stars();}}
document.getElementById('nx').onclick=()=>show(i+1);document.getElementById('pv').onclick=()=>show(i-1);
document.getElementById('rd').onclick=()=>{{try{{speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(L[i]);u.lang=lang;u.rate=.9;u.pitch=1.2;
 m.classList.add('talk');u.onend=()=>{{m.classList.remove('talk');if(i<L.length-1)setTimeout(()=>{{show(i+1);document.getElementById('rd').click();}},500);}};
 speechSynthesis.speak(u);}}catch(e){{}}}};
// scene particles
const fx=document.getElementById('fx');const NS='http://www.w3.org/2000/svg';
function add(tag,attrs){{const e=document.createElementNS(NS,tag);for(const a in attrs)e.setAttribute(a,attrs[a]);fx.appendChild(e);return e;}}
if(fx){{const P=[];const n=cat==='hydro'?40:cat==='litho'?60:cat==='wind'?8:6;
 for(let j=0;j<n;j++){{let e;
  if(cat==='hydro')e=add('ellipse',{{rx:3,ry:7,fill:'#3b82f6'}});
  else if(cat==='litho')e=add('circle',{{r:2+Math.random()*3,fill:'#d97706'}});
  else if(cat==='wind')e=add('path',{{d:'M0 0 q30 -14 60 0 t60 0',stroke:'#fff',fill:'none','stroke-width':5,'stroke-linecap':'round'}});
  else e=add('ellipse',{{rx:40,ry:16,fill:'#fff',opacity:.8}});
  P.push({{e,x:Math.random()*800,y:cat==='hydro'?170+Math.random()*80:cat==='litho'?150+Math.random()*110:20+Math.random()*120,s:1+Math.random()*2}});}}
 (function f(){{for(const p of P){{
  if(cat==='hydro'){{p.y+=3*p.s;if(p.y>255){{p.y=175;p.x=330+Math.random()*190;}}}}
  else if(cat==='litho'){{p.x-=3*p.s;p.y+=Math.sin(p.x/40)*.8;if(p.x<-10){{p.x=810;p.y=150+Math.random()*110;}}}}
  else{{p.x+=(cat==='wind'?4:.4)*p.s;if(p.x>860)p.x=-140;}}
  p.e.setAttribute('transform',`translate(${{p.x}},${{p.y}})`);}}requestAnimationFrame(f);}})();}}
show(0);
</script></body></html>""", height=560)

    # ---------------- shared renderer for a phenomenon ----------------
    def render_phenomenon(it: Dict, key: str, reason: str = "") -> None:
        cname, cicon, ccol = _cat(it)
        F = lambda n: culture.field(it, n, lang)
        img = culture_image_b64(it["image"]) if it.get("image") else ""
        live = _live.get(it["code"])
        steps = [("🔬", tr("التعريف", "Definition"), F("def")), ("⚙️", tr("كيف تتكوّن؟", "How does it form?"), F("how")),
                 ("📍", tr("في الإمارات", "In the UAE"), F("uae")), ("👀", tr("نصيحة الراصد", "Observer's tip"), F("tip"))]
        steps = [x for x in steps if x[2]]
        steps_html = "".join(
            f"<div class='st' style='animation-delay:{0.35 + i * 0.25:.2f}s'><div class='n'>{ic}</div>"
            f"<div><div class='h'>{_esc(h)}</div><div class='b'>{_esc(b.rstrip('.'))}.</div></div></div>"
            for i, (ic, h, b) in enumerate(steps))
        fact_html = (f"<div class='fact'><span>💡</span><div><b>{tr('هل تعلم؟', 'Did you know?')}</b> {_esc(F('fact'))}</div></div>"
                     if F("fact") else "")
        if live:
            lvl = max(0.0, min(100.0, float(live["level"])))
            colr = "#dc2626" if lvl >= 60 else "#f59e0b" if lvl >= 30 else "#16a34a"
            gauge = (f"<div class='live'><svg viewBox='0 0 120 70'><path d='M10 60 A50 50 0 0 1 110 60' stroke='#e2e8f0' stroke-width='12' fill='none' stroke-linecap='round'/>"
                     f"<path class='arc' d='M10 60 A50 50 0 0 1 110 60' stroke='{colr}' stroke-width='12' fill='none' stroke-linecap='round' "
                     f"pathLength='100' stroke-dasharray='{lvl:.0f} 100'/>"
                     f"<text x='60' y='58' text-anchor='middle' font-size='20' font-weight='900' fill='#0f172a'>"
                     f"{live['value']:.0f}{_esc(live['unit'])}</text></svg>"
                     f"<div><div class='h'>{tr('الربط بالتنبؤ الحي', 'Live forecast link')}</div><div class='b'>{_esc(live['text'])}</div></div></div>")
        else:
            gauge = (f"<div class='live'><div class='n'>📘</div><div><div class='h'>{tr('ظاهرة معرفية', 'Knowledge item')}</div>"
                     f"<div class='b'>{tr('لا يحسب نموذجنا مؤشراً مباشراً لهذه الظاهرة؛ راقب السماء بنفسك وفق الإرشادات أعلاه.', 'Our model has no direct index for this one; watch the sky using the tips above.')}</div></div></div>")
        pic = (f"<div class='pic'><img src='data:image/jpeg;base64,{img}'/><div class='shade'></div>"
               f"<div class='cap'><span class='cat' style='background:{ccol}'>{cicon} {_esc(cname)}</span>"
               f"<div class='nm'>{_esc(_name(it))}</div><div class='en'>{_esc(it['en'] if _ar else it['ar'])} · WMO</div></div></div>"
               if img else
               f"<div class='pic noimg' style='background:linear-gradient(135deg,{ccol},#0f172a)'><div class='big'>{cicon}</div>"
               f"<div class='cap'><span class='cat' style='background:rgba(255,255,255,.2)'>{_esc(cname)}</span>"
               f"<div class='nm'>{_esc(_name(it))}</div></div></div>")
        reason_html = f"<div class='why'>✨ {_esc(reason)}</div>" if reason else ""
        components.html(f"""<!doctype html><html><head><meta charset='utf-8'><style>
@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;700;900&display=swap');
*{{box-sizing:border-box;margin:0;padding:0}}body{{font-family:'Tajawal',system-ui,sans-serif;direction:{_dir};text-align:{_align}}}
.wrap{{display:grid;grid-template-columns:1.05fr 1fr;gap:16px}}@media(max-width:820px){{.wrap{{grid-template-columns:1fr}}}}
.pic{{position:relative;height:470px;border-radius:20px;overflow:hidden;box-shadow:0 16px 36px rgba(15,23,42,.22)}}
.pic img{{width:100%;height:100%;object-fit:cover;animation:kb 18s ease-in-out infinite alternate}}
@keyframes kb{{from{{transform:scale(1.02)}}to{{transform:scale(1.16) translate(-2%,-2%)}}}}
.shade{{position:absolute;inset:0;background:linear-gradient(0deg,rgba(2,6,23,.85) 0%,rgba(2,6,23,0) 55%)}}
.noimg{{display:flex;align-items:center;justify-content:center}}.big{{font-size:120px;animation:float 4s ease-in-out infinite}}
@keyframes float{{50%{{transform:translateY(-12px)}}}}
.cap{{position:absolute;bottom:18px;left:18px;right:18px;color:#fff}}
.cat{{display:inline-block;font-size:12.5px;font-weight:800;padding:4px 12px;border-radius:999px}}
.nm{{font-size:34px;font-weight:900;margin-top:8px;animation:up .8s ease both}}.en{{opacity:.8;font-size:14px}}
.side{{display:flex;flex-direction:column;gap:10px}}
.why{{background:linear-gradient(90deg,#ede9fe,#e0f2fe);color:#3730a3;font-weight:700;font-size:14px;border-radius:12px;padding:9px 12px;animation:up .6s ease both}}
.st,.live{{display:flex;gap:12px;align-items:flex-start;background:#fff;border:1px solid #e2e8f0;border-radius:16px;padding:10px 14px;
  box-shadow:0 6px 16px rgba(15,23,42,.05);animation:up .7s ease both}}
.n{{flex:0 0 42px;height:42px;border-radius:12px;background:#f1f5f9;display:flex;align-items:center;justify-content:center;font-size:22px}}
.h{{font-weight:900;color:#0f172a;font-size:15.5px}}.b{{color:#334155;font-size:14.5px;line-height:1.7;margin-top:2px}}
.live svg{{flex:0 0 110px}}.arc{{animation:dash 1.6s ease both}}@keyframes dash{{from{{stroke-dasharray:0 100}}}}
.live{{animation-delay:1.3s}}
.low{{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:14px}}@media(max-width:820px){{.low{{grid-template-columns:1fr}}}}
.fact{{display:flex;gap:12px;align-items:flex-start;border-radius:16px;padding:14px 16px;color:#713f12;font-size:15px;line-height:1.8;
  background:linear-gradient(135deg,#fef9c3,#fde68a);box-shadow:0 8px 20px rgba(202,138,4,.18);animation:up .7s 1.5s ease both}}
.fact span{{font-size:28px;animation:float 3s ease-in-out infinite}}
@keyframes up{{from{{opacity:0;transform:translateY(14px)}}to{{opacity:1;transform:none}}}}
</style></head><body><div class='wrap'>{pic}<div class='side'>{reason_html}{steps_html}</div></div>
<div class='low'>{gauge}{fact_html}</div></body></html>""",
                        height=640, scrolling=True)

        # AI explanation at three levels
        api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
        lv_cols = st.columns([2, 1])
        with lv_cols[0]:
            level = st.radio(tr("مستوى الشرح بالذكاء الاصطناعي", "AI explanation level"),
                             [tr("أطفال", "Kids"), tr("طلاب", "Students"), tr("مختصون", "Experts")],
                             index=1, horizontal=True, key=f"lvl_{key}")
        with lv_cols[1]:
            go_ = st.button(tr("✨ اشرحها لي", "✨ Explain it"), key=f"exp_{key}", use_container_width=True)
        if go_:
            ctx = (f"الظاهرة: {it['ar']} ({it['en']})\nالتعريف: {it['def_ar']}\nالآلية: {it['how_ar']}\nفي الإمارات: {it['uae_ar']}\n"
                   + (f"الحالة الحية من تنبؤ 71WM: {live['text']}\n" if live else "")
                   + f"التاريخ: {uae_now:%Y-%m-%d}، {_dur['title']}")
            q = (f"اشرح ظاهرة «{it['ar']}» لمستوى «{level}»." if _ar
                 else f"Explain “{it['en']}” for the level “{level}”. Answer in English.")
            if api_key:
                with st.spinner(tr("يكتب المعلّم الذكي الشرح…", "The AI tutor is writing…")):
                    ok_, txt_ = ask_tutor_cached(q, ctx)
                if ok_:
                    render_lesson(txt_, level, it)
                else:
                    ask_tutor_cached.clear()  # do not cache failures
                    st.warning(tr("تعذر الحصول على شرح من Claude: ", "Could not get an explanation from Claude: ") + txt_)
            else:
                kid = {"أطفال": 0, "Kids": 0, "طلاب": 1, "Students": 1}.get(level, 2)
                if kid == 0:
                    render_lesson("\n".join(["👋 " + F("def"), "📍 " + F("uae"), "💡 " + F("fact"), "👀 " + F("tip")]), level, it)
                    txt_ = ""
                else:
                    simple = [F("def"), F("how"), F("uae")]
                    txt_ = ". ".join(x.rstrip(".") for x in simple[:1 + kid] if x) + "."
                st.info(txt_ + " " + tr("(لتفعيل الشرح الحواري المتدرّج أضف ANTHROPIC_API_KEY في الخادم.)",
                                        "(Add ANTHROPIC_API_KEY on the server for full tiered explanations.)"))

    # ======================= sub-tabs =======================
    _CPAGE = nav_bar("nav_culture", [("day", tr("🔭 ظاهرة اليوم", "🔭 Today's phenomenon")), ("story", tr("🎞️ العرض القصصي", "🎞️ Story mode")),
                                     ("enc", tr("📖 الموسوعة", "📖 Encyclopedia")), ("lab", tr("🧪 مختبر الطقس الذكي", "🧪 Smart weather lab")),
                                     ("dur", tr("🌟 تقويم الدرور", "🌟 Durur calendar")), ("rec", tr("📅 في مثل هذا اليوم", "📅 On this day")),
                                     ("quiz", tr("🧠 اختبر معلوماتك", "🧠 Daily quiz")), ("ask", tr("🎓 اسأل المعلّم", "🎓 Ask the tutor")),
                                     ("ask71", tr("💬 اسأل 71WM", "💬 Ask 71WM"))], "day")

    # ---------------- story mode: full-screen auto-playing slides ----------------
    if _CPAGE == "story":
        import random as _rnd
        order = [culture.PRIMARY[f_] for f_ in sorted(_families, key=lambda f_: -_families[f_]["level"])
                 if f_ in culture.PRIMARY and _families[f_]["level"] >= 20][:3]
        order = [_pick["code"]] + order + [culture.of_the_day(_today)["code"]]
        order += _rnd.Random(_today.toordinal()).sample([it["code"] for it in _ITEMS if it.get("image")], 6)
        seen_, codes_ = set(), []
        for c_ in order:
            if c_ not in seen_ and len(codes_) < 6:
                seen_.add(c_)
                codes_.append(c_)
        slides = []
        intro_lines = [f"🌟 {_dur['title']}", f"🔭 {tr('ظاهرة اليوم', 'Phenomenon of the day')}: {_name(_pick)}"]
        if _ranked:
            top_c, top_s = _ranked[0]
            intro_lines.append(f"📡 {_esc(top_s['text'])}")
        slides.append(
            "<div class='sl intro'><div class='glow'></div><div class='in'>"
            f"<div class='kick'>71WM · {tr('قصة الطقس اليوم', 'Today’s weather story')}</div>"
            f"<h1>{tr('ست ظواهر، دقيقة واحدة', 'Six phenomena, one minute')}</h1>"
            + "".join(f"<p style='animation-delay:{0.4 + i * 0.3:.1f}s'>{_esc(x) if i < 2 else x}</p>" for i, x in enumerate(intro_lines))
            + f"<div class='hint'>{tr('اضغط على الجانبين للتنقل، واضغط مطولاً للإيقاف', 'Tap the sides to navigate, hold to pause')}</div></div></div>")
        for c_ in codes_:
            it = _BY_CODE[c_]
            cname, cicon, ccol = _cat(it)
            img = culture_image_b64(it["image"]) if it.get("image") else ""
            lv = _live.get(c_)
            live_html = (f"<div class='lv'><span class='dot'></span>{_esc(lv['text'])}</div>" if lv and lv["level"] >= 15 else "")
            bg = (f"<img src='data:image/jpeg;base64,{img}'/>" if img
                  else f"<div class='ph' style='background:linear-gradient(135deg,{ccol},#020617)'>{cicon}</div>")
            slides.append(
                f"<div class='sl'>{bg}<div class='sh'></div><div class='in'>"
                f"<span class='cat' style='background:{ccol}'>{cicon} {_esc(cname)}</span>"
                f"<h1>{_esc(_name(it))}</h1><p>{_esc(culture.field(it, 'def', lang))}.</p>"
                f"<p class='u'>📍 {_esc(culture.field(it, 'uae', lang))}</p>"
                f"<div class='fc'>💡 {_esc(culture.field(it, 'fact', lang))}</div>{live_html}</div></div>")
        components.html(f"""<!doctype html><html><head><meta charset='utf-8'><style>
@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;700;900&display=swap');
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:'Tajawal',system-ui,sans-serif;direction:{_dir};text-align:{_align};background:transparent}}
.st{{position:relative;height:600px;border-radius:24px;overflow:hidden;background:#020617;user-select:none;box-shadow:0 20px 50px rgba(2,6,23,.35)}}
.bars{{position:absolute;z-index:9;top:12px;left:14px;right:14px;display:flex;gap:6px;direction:ltr}}
.bars div{{flex:1;height:4px;border-radius:9px;background:rgba(255,255,255,.3);overflow:hidden}}
.bars i{{display:block;height:100%;width:0;background:#fff}}
.sl{{position:absolute;inset:0;opacity:0;transform:scale(1.04);transition:opacity .8s ease,transform .8s ease;pointer-events:none}}
.sl.on{{opacity:1;transform:none}}
.sl img,.ph{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.ph{{display:flex;align-items:center;justify-content:center;font-size:160px}}
.sl.on img{{animation:kb 9s ease-out both}}@keyframes kb{{from{{transform:scale(1.18) translate(2%,1%)}}to{{transform:scale(1.02)}}}}
.sh{{position:absolute;inset:0;background:linear-gradient(0deg,rgba(2,6,23,.92) 0%,rgba(2,6,23,.55) 45%,rgba(2,6,23,.05) 75%)}}
.in{{position:absolute;bottom:34px;left:34px;right:34px;color:#fff;max-width:760px;{'margin-left:auto' if _ar else ''}}}
.sl.on .in>*{{animation:up .8s ease both}}.sl.on .in>*:nth-child(2){{animation-delay:.2s}}.sl.on .in>*:nth-child(3){{animation-delay:.45s}}
.sl.on .in>*:nth-child(4){{animation-delay:.7s}}.sl.on .in>*:nth-child(5){{animation-delay:1s}}.sl.on .in>*:nth-child(6){{animation-delay:1.3s}}
@keyframes up{{from{{opacity:0;transform:translateY(22px)}}to{{opacity:1;transform:none}}}}
.cat{{display:inline-block;font-size:13px;font-weight:800;padding:5px 14px;border-radius:99px}}
h1{{font-size:48px;font-weight:900;margin:10px 0 6px;text-shadow:0 6px 24px rgba(0,0,0,.5)}}
p{{font-size:18px;line-height:1.75;opacity:.95}}p.u{{font-size:16px;opacity:.85;margin-top:6px}}
.fc{{margin-top:12px;display:inline-block;background:rgba(253,224,71,.16);border:1px solid rgba(253,224,71,.45);color:#fef08a;
  padding:9px 14px;border-radius:14px;font-size:15px;line-height:1.7;backdrop-filter:blur(6px)}}
.lv{{margin-top:10px;font-size:14px;font-weight:700;color:#bbf7d0}}.dot{{display:inline-block;width:9px;height:9px;border-radius:50%;background:#4ade80;margin-inline-end:8px;animation:pl 1.4s infinite}}
@keyframes pl{{0%{{box-shadow:0 0 0 0 rgba(74,222,128,.8)}}100%{{box-shadow:0 0 0 12px rgba(74,222,128,0)}}}}
.intro{{background:radial-gradient(circle at 30% 20%,#312e81,#020617 70%)}}
.glow{{position:absolute;width:520px;height:520px;border-radius:50%;top:-120px;{'left' if _ar else 'right'}:-120px;
  background:conic-gradient(from 0deg,#22d3ee,#a855f7,#f97316,#22d3ee);filter:blur(80px);opacity:.45;animation:rot 12s linear infinite}}
@keyframes rot{{to{{transform:rotate(360deg)}}}}
.intro .in{{top:50%;bottom:auto;transform:translateY(-50%)}}
.kick{{font-size:14px;letter-spacing:1px;color:#a5b4fc;font-weight:800}}.intro p{{animation:up .8s ease both}}
.hint{{margin-top:18px;font-size:13px;opacity:.6}}
.nav{{position:absolute;top:0;bottom:0;width:35%;z-index:8;cursor:pointer}}.nl{{left:0}}.nr{{right:0}}
.pause{{position:absolute;z-index:9;top:26px;{'left' if _ar else 'right'}:16px;color:#fff;font-size:13px;opacity:0;transition:.3s}}
.paused .pause{{opacity:.9}}
@media(max-width:700px){{h1{{font-size:32px}}p{{font-size:15.5px}}.st{{height:560px}}.in{{left:18px;right:18px}}}}
</style></head><body><div class='st' id='st'>
<div class='bars' id='bars'></div><div class='pause'>⏸ {tr('متوقف', 'Paused')}</div>
{''.join(slides)}<div class='nav nl' id='nl'></div><div class='nav nr' id='nr'></div></div>
<script>
const S=[...document.querySelectorAll('.sl')],B=document.getElementById('bars'),st=document.getElementById('st');
const RTL={'true' if _ar else 'false'},DUR=8000;let i=0,t0=performance.now(),el=0,paused=false;
S.forEach(()=>{{const d=document.createElement('div');d.appendChild(document.createElement('i'));B.appendChild(d);}});
const bars=[...B.querySelectorAll('i')];
function show(k){{i=(k+S.length)%S.length;S.forEach((s,j)=>s.classList.toggle('on',j===i));
 bars.forEach((b,j)=>b.style.width=j<i?'100%':'0');el=0;t0=performance.now();}}
function tick(now){{if(!paused){{el+=now-t0;}}t0=now;const f=Math.min(1,el/DUR);bars[i].style.width=(f*100)+'%';
 if(f>=1)show(i+1);requestAnimationFrame(tick);}}
const next=()=>show(i+1),prev=()=>show(i-1);
document.getElementById('nr').onclick=()=>RTL?prev():next();document.getElementById('nl').onclick=()=>RTL?next():prev();
let hold;st.addEventListener('pointerdown',()=>{{hold=setTimeout(()=>{{paused=true;st.classList.add('paused');}},350);}});
st.addEventListener('pointerup',()=>{{clearTimeout(hold);if(paused){{paused=false;st.classList.remove('paused');}}}});
document.addEventListener('keydown',e=>{{if(e.key==='ArrowLeft')RTL?next():prev();if(e.key==='ArrowRight')RTL?prev():next();if(e.key===' '){{paused=!paused;st.classList.toggle('paused',paused);}}}});
show(0);requestAnimationFrame(tick);
</script></body></html>""", height=620)
        st.caption(tr("يختار الذكاء الاصطناعي ترتيب القصة: يبدأ بالظواهر التي يتوقعها التنبؤ الحي، ثم يكمل باكتشافات من الموسوعة تتجدد يومياً.",
                      "The AI orders the story: it opens with phenomena the live forecast expects, then adds encyclopedia discoveries that change daily."))

    if _CPAGE == "day":
        render_phenomenon(_pick, "day", _pick_reason)

    # ---------------- encyclopedia ----------------
    if _CPAGE == "enc":
        counts = {k: sum(1 for it in _ITEMS if it["cat"] == k) for k in culture.CATEGORIES}
        cat_keys = ["all"] + list(culture.CATEGORIES)
        cat_lbl = {"all": tr(f"🌐 الكل ({len(_ITEMS)})", f"🌐 All ({len(_ITEMS)})")}
        cat_lbl.update({k: f"{v[2]} {v[0] if _ar else v[1]} ({counts[k]})" for k, v in culture.CATEGORIES.items()})
        e1, e2 = st.columns([3, 2])
        with e1:
            cat = st.radio(tr("الفئة (تصنيف المنظمة العالمية للأرصاد الجوية)", "Class (WMO classification)"), cat_keys,
                           format_func=lambda k: cat_lbl[k], horizontal=True, key="enc_cat")
        with e2:
            qtxt = st.text_input(tr("ابحث عن ظاهرة", "Search phenomena"), key="enc_q",
                                 placeholder=tr("مثال: غبار، قوس، ضباب", "e.g. dust, halo, fog"))
        pool = [it for it in _ITEMS if cat == "all" or it["cat"] == cat]
        if qtxt.strip():
            ql = qtxt.strip().lower()
            pool = [it for it in pool if ql in (it["ar"] + it["en"] + it["body_ar"] + it["body_en"]).lower()]
        if not pool:
            st.info(tr("لا توجد ظاهرة مطابقة.", "No matching phenomenon."))
        else:
            tiles = []
            for i, it in enumerate(pool):
                cname, cicon, ccol = _cat(it)
                lv = _live.get(it["code"])
                dot = (f"<span class='dot' title='live' style='background:{'#dc2626' if lv['likely'] else '#f59e0b' if lv['level'] >= 20 else '#94a3b8'}'></span>"
                       if lv else "")
                tiles.append(f"<div class='tl' style='animation-delay:{min(i, 20) * 0.03:.2f}s;--c:{ccol}'>{dot}"
                             f"<div class='ti'>{cicon}</div><div class='tn'>{_esc(_name(it))}</div></div>")
            st.markdown(f"""<style>
.tl-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:10px;direction:{_dir};margin:6px 0 14px}}
.tl{{position:relative;background:#fff;border:1px solid #e2e8f0;border-bottom:3px solid var(--c);border-radius:14px;padding:10px;text-align:center;
  animation:crIn .45s ease both;transition:transform .2s}}
.tl:hover{{transform:translateY(-3px) rotate(-1deg)}}
.ti{{font-size:24px}}.tn{{font-size:13.5px;font-weight:800;color:#0f172a;margin-top:4px}}
.dot{{position:absolute;top:8px;{'left' if _ar else 'right'}:8px;width:9px;height:9px;border-radius:50%;animation:pulse2 1.6s infinite}}
@keyframes pulse2{{50%{{transform:scale(1.5);opacity:.6}}}}
@keyframes crIn{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:none}}}}
</style><div class='tl-grid'>{''.join(tiles)}</div>""", unsafe_allow_html=True)
            st.caption(tr("النقطة الملوّنة تعني أن للظاهرة مؤشراً في التنبؤ الحي (أحمر: مرجّحة، برتقالي: ممكنة).",
                          "A coloured dot means the phenomenon has a live forecast index (red: likely, orange: possible)."))
            codes = [it["code"] for it in pool]
            sel = st.selectbox(tr("اختر ظاهرة لعرضها", "Pick a phenomenon"), codes,
                               format_func=lambda c: _name(_BY_CODE[c]), key="enc_sel")
            render_phenomenon(_BY_CODE[sel], "enc")

    # ---------------- animated science lab ----------------
    if _CPAGE == "lab":
        _ar_l = lang == "ar"
        st.markdown(f"""<div dir='{_dir}' style='border-radius:26px;padding:22px 26px;margin-bottom:14px;color:#fff;
background:radial-gradient(circle at 15% 20%,rgba(56,189,248,.45),transparent 45%),radial-gradient(circle at 85% 80%,rgba(168,85,247,.45),transparent 45%),linear-gradient(135deg,#020617,#0f172a 60%,#1e1b4b);
box-shadow:0 18px 40px rgba(2,6,23,.35);text-align:{_align}'>
<div style='font-size:26px;font-weight:900'>🧪 {tr('مختبر الطقس الذكي', 'Smart weather lab')}</div>
<div style='opacity:.85;margin:4px 0 14px;font-size:15.5px'>{tr('كل تجربة هنا نموذج فيزيائي حقيقي، لا رسماً ثابتاً: اضبط الغلاف الجوي بنفسك أو حمّل أجواء اليوم الفعلية من أي مدينة، توقّع النتيجة، شغّل النموذج، ثم دع المعلّم الذكي يحلل تجربتك.', 'Every experiment here is a real physical model, not a canned drawing: set the atmosphere yourself or load today’s actual conditions for any city, predict the outcome, run the model, then let the AI tutor analyse your experiment.')}</div>
<div style='display:flex;gap:10px;flex-wrap:wrap'>{''.join(f"<span style='background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.22);border-radius:999px;padding:6px 14px;font-weight:800;font-size:13.5px'>{s_}</span>" for s_ in [tr('① اضبط أو حمّل أجواء اليوم', '① Set or load today'), tr('② سجّل توقعك', '② Predict'), tr('③ شغّل النموذج الفيزيائي', '③ Run the physics'), tr('④ حلّل مع المعلّم الذكي', '④ Analyse with the AI tutor')])}</div></div>""",
                    unsafe_allow_html=True)
        sims = {
            "fog": tr("🌫️ ضباب الليل", "🌫️ Night fog"),
            "storm": tr("⛈️ ولادة عاصفة رعدية", "⛈️ Birth of a thunderstorm"),
            "breeze": tr("🌊 جبهة نسيم البحر", "🌊 Sea-breeze front"),
            "dust": tr("🌪️ الرياح والغبار", "🌪️ Wind and dust"),
        }
        sim = st.radio(tr("اختر التجربة", "Choose an experiment"), list(sims), format_func=lambda k: sims[k],
                       horizontal=True, key="lab_sim", label_visibility="collapsed")
        K = lambda p_: f"lab_{sim}_{p_}"
        DEFAULTS = {
            "fog": {"t": 24.0, "td": 18.0, "wind": 5, "cloud": 10, "wet": False},
            "storm": {"t": 36.0, "td": 20.0, "t500": -9.0, "rh": 55, "mtn": True},
            "breeze": {"land": 42.0, "sea": 32.0, "syn": 5},
            "dust": {"wind": 40, "soil": 0.3, "surf": "dunes"},
        }[sim]
        for k_, v_ in DEFAULTS.items():
            st.session_state.setdefault(K(k_), v_)

        # ---- today's real atmosphere ----
        GULF_SST = [22, 21, 23, 26, 30, 32, 33, 34, 33, 31, 27, 24]
        fut = df[(df["TS"] >= _now_ts) & (df["TS"] <= _now_ts + pd.Timedelta(hours=36))] if not df.empty else df
        score_col = {"fog": "Fog Probability", "storm": "Storm Probability", "dust": "Shamal Index"}.get(sim)
        stations_l = sorted(df["Station"].unique()) if not df.empty else []
        default_stn = "Abu Dhabi" if "Abu Dhabi" in stations_l else (stations_l[0] if stations_l else None)
        if score_col and not fut.empty and score_col in fut:
            default_stn = str(fut.loc[fut[score_col].idxmax(), "Station"])
        if sim == "breeze" and "Abu Dhabi" in stations_l:
            default_stn = "Abu Dhabi"
        src1, src2 = st.columns([3, 2])
        with src1:
            stn = st.selectbox(tr("📍 المدينة أو المحطة", "📍 City or station"), stations_l or ["—"],
                               index=(stations_l.index(default_stn) if default_stn in stations_l else 0),
                               format_func=lambda s_: station_label(s_) if s_ != "—" else s_, key=K("stn"))
        with src2:
            st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
            load_now = st.button(tr("📡 حمّل أجواء اليوم الحقيقية", "📡 Load today's real atmosphere"), key=K("load"),
                                 use_container_width=True, disabled=fut.empty)
        if load_now and not fut.empty:
            d_ = fut[fut["Station"] == stn].sort_values("TS")
            if not d_.empty:
                td_of = lambda r_: float(lab_physics.dewpoint(float(r_["Temperature"]), float(r_["Humidity"])))
                if sim == "fog":
                    eve = d_[d_["TS"].dt.hour == 18]
                    r_ = (eve.iloc[0] if not eve.empty else d_.iloc[0])
                    night = d_[(d_["TS"] >= r_["TS"]) & (d_["TS"] <= r_["TS"] + pd.Timedelta(hours=12))]
                    st.session_state[K("t")] = round(float(r_["Temperature"]), 1)
                    st.session_state[K("td")] = round(min(td_of(r_), float(r_["Temperature"])), 1)
                    st.session_state[K("wind")] = int(round(float(night["Wind"].mean()))) if not night.empty else 5
                elif sim == "storm":
                    day_ = d_[d_["TS"].dt.hour.between(12, 16)]
                    r_ = day_.loc[day_["Temperature"].idxmax()] if not day_.empty else d_.iloc[0]
                    st.session_state[K("t")] = round(float(r_["Temperature"]), 1)
                    st.session_state[K("td")] = round(min(td_of(r_), float(r_["Temperature"])), 1)
                    t5_ = r_.get("T500")
                    t5_ = float(t5_) if t5_ is not None and t5_ == t5_ else float(r_["Temperature"]) - 14 - float(r_.get("Lapse", 30) or 30)
                    st.session_state[K("t500")] = t5_
                    st.session_state[K("rh")] = int(max(10, min(95, float(r_.get("Moisture", 50) or 50))))
                    st.session_state[K("mtn")] = STATIONS.get(stn, {}).get("type") == "Mountains"
                elif sim == "breeze":
                    st.session_state[K("land")] = round(float(d_["Temperature"].max()), 1)
                    st.session_state[K("sea")] = float(GULF_SST[_now_ts.month - 1])
                    mid = d_[d_["TS"].dt.hour == 12]
                    r_ = mid.iloc[0] if not mid.empty else d_.iloc[0]
                    off = float(r_["Wind"]) * math.cos(math.radians(float(r_["Wind Dir"]) - 135))
                    st.session_state[K("syn")] = int(max(-10, min(30, round(off))))
                else:
                    st.session_state[K("wind")] = int(max(0, min(80, round(float(d_["Wind"].max())))))
                    st.session_state[K("soil")] = 0.3 if _now_ts.month in (5, 6, 7, 8, 9, 10) else 1.0
                    typ = STATIONS.get(stn, {}).get("type", "")
                    st.session_state[K("surf")] = "dunes" if typ == "Desert" else ("gravel" if typ in ("Inland", "Mountains") else "sabkha")
                RANGES = {"fog": {"t": (8, 38), "td": (0, 30), "wind": (0, 40)},
                          "storm": {"t": (15, 48), "td": (-5, 30), "t500": (-25, 0), "rh": (5, 95)},
                          "breeze": {"land": (15, 50), "sea": (18, 36), "syn": (-10, 30)},
                          "dust": {"wind": (0, 90), "soil": (0, 8)}}[sim]
                for k_, (lo_, hi_) in RANGES.items():     # a slider refuses a value outside its range
                    v_ = st.session_state.get(K(k_))
                    if isinstance(v_, (int, float)) and not isinstance(v_, bool):
                        v_ = min(hi_, max(lo_, v_))
                        st.session_state[K(k_)] = int(round(v_)) if isinstance(DEFAULTS[k_], int) else round(v_ * 2) / 2 if k_ != "soil" else round(v_, 1)
                st.session_state[K("src")] = stn
                st.rerun()
        if st.session_state.get(K("src")):
            st.caption(tr(f"📡 القيم الحالية محمّلة من توقعات اليوم في {station_label(st.session_state[K('src')])}، ويمكنك تعديلها.",
                          f"📡 Values loaded from today's forecast for {station_label(st.session_state[K('src')])}; feel free to change them."))

        # ---- controls ----
        cc = st.columns(4)
        if sim == "fog":
            p_t = cc[0].slider(tr("🌡️ حرارة المساء °م", "🌡️ Evening temp °C"), 8.0, 38.0, step=0.5, key=K("t"))
            p_td = cc[1].slider(tr("💧 نقطة الندى °م", "💧 Dew point °C"), 0.0, 30.0, step=0.5, key=K("td"))
            p_w = cc[2].slider(tr("🍃 الرياح كم/س", "🍃 Wind km/h"), 0, 40, key=K("wind"))
            p_c = cc[3].slider(tr("☁️ الغيوم ٪", "☁️ Cloud %"), 0, 100, key=K("cloud"))
            p_wet = st.toggle(tr("🌧️ تربة رطبة بعد مطر", "🌧️ Wet ground after rain"), key=K("wet"))
            params = {"t_eve": p_t, "td": min(p_td, p_t), "wind": p_w, "cloud": p_c, "wet": p_wet}
            res = lab_physics.fog_night(p_t, min(p_td, p_t), p_w, p_c, p_wet)
            data = {**res, "cloud": p_c, "wind": p_w}
        elif sim == "storm":
            p_t = cc[0].slider(tr("🌡️ حرارة السطح °م", "🌡️ Surface temp °C"), 15.0, 48.0, step=0.5, key=K("t"))
            p_td = cc[1].slider(tr("💧 نقطة الندى °م", "💧 Dew point °C"), -5.0, 30.0, step=0.5, key=K("td"))
            p_500 = cc[2].slider(tr("🧊 حرارة 5.6 كم (500 هـ.ب) °م", "🧊 Temp at 5.6 km (500 hPa) °C"), -25.0, 0.0, step=0.5, key=K("t500"))
            p_rh = cc[3].slider(tr("🌫️ رطوبة الطبقات الوسطى ٪", "🌫️ Mid-level humidity %"), 5, 95, key=K("rh"))
            p_m = st.toggle(tr("⛰️ فوق جبال الحجر (رفع تضاريسي)", "⛰️ Over the Hajar mountains (orographic lift)"), key=K("mtn"))
            params = {"t_sfc": p_t, "td": min(p_td, p_t), "t500": p_500, "rh_mid": p_rh, "mountain": p_m}
            res = lab_physics.storm_parcel(p_t, min(p_td, p_t), p_500, p_rh, p_m)
            data = res
        elif sim == "breeze":
            p_l = cc[0].slider(tr("🏜️ حرارة اليابسة ظهراً °م", "🏜️ Midday land temp °C"), 15.0, 50.0, step=0.5, key=K("land"))
            p_s = cc[1].slider(tr("🌊 حرارة سطح البحر °م", "🌊 Sea surface temp °C"), 18.0, 36.0, step=0.5, key=K("sea"))
            p_y = cc[2].slider(tr("🧭 رياح عامة نحو البحر كم/س", "🧭 Offshore background wind km/h"), -10, 30, key=K("syn"),
                               help=tr("موجب: رياح من اليابسة نحو البحر تعاكس النسيم. سالب: رياح من البحر تساعده.",
                                       "Positive: land-to-sea wind opposing the breeze. Negative: sea-to-land wind helping it."))
            params = {"t_land": p_l, "t_sea": p_s, "synoptic": p_y}
            res = lab_physics.sea_breeze(p_l, p_s, p_y)
            data = {**res, "synoptic": p_y, "places": [[d_, a_ if _ar_l else e_] for d_, a_, e_ in lab_physics.BREEZE_PLACES]}
        else:
            p_w = cc[0].slider(tr("🍃 سرعة الرياح كم/س", "🍃 Wind speed km/h"), 0, 90, key=K("wind"))
            p_s = cc[1].slider(tr("💧 رطوبة التربة ٪", "💧 Soil moisture %"), 0.0, 8.0, step=0.1, key=K("soil"))
            surf_lbl = {"dunes": tr("🏜️ كثبان رملية", "🏜️ Sand dunes"), "gravel": tr("🪨 سهل حصوي", "🪨 Gravel plain"),
                        "sabkha": tr("🧂 سبخة", "🧂 Sabkha")}
            p_f = cc[2].selectbox(tr("السطح", "Surface"), list(surf_lbl), format_func=lambda k_: surf_lbl[k_], key=K("surf"))
            params = {"wind": p_w, "soil_moisture": p_s, "surface": p_f}
            res = lab_physics.dust_lift(p_w, p_s, p_f)
            data = {**res, "wind": p_w}

        # ---- predict, then run ----
        verdict_keys = list(lab_physics.VERDICTS[sim])
        q_lbl = {"fog": tr("🔮 توقّعك: ماذا سيحدث هذه الليلة؟", "🔮 Your prediction: what will tonight bring?"),
                 "storm": tr("🔮 توقّعك: ماذا سيبني الهواء الصاعد؟", "🔮 Your prediction: what will the rising air build?"),
                 "breeze": tr("🔮 توقّعك: إلى أين سيصل نسيم البحر؟", "🔮 Your prediction: how far will the sea breeze get?"),
                 "dust": tr("🔮 توقّعك: ماذا سيحدث للرمال؟", "🔮 Your prediction: what will the sand do?")}[sim]
        pred = st.radio(q_lbl, verdict_keys, index=None, horizontal=True, key=K("pred"),
                        format_func=lambda k_: lab_physics.verdict_label(sim, k_, lang))
        sig = json.dumps(params, sort_keys=True, default=str)
        if st.button(tr("▶ شغّل التجربة", "▶ Run experiment"), key=K("run"), type="primary", use_container_width=True):
            st.session_state[K("ran")] = sig
            if pred is not None:
                sc_ = st.session_state.setdefault("lab_score", {"ok": 0, "n": 0})
                sc_["n"] += 1
                sc_["ok"] += int(pred == res["verdict"])
                st.session_state[K("judged")] = (pred, res["verdict"])
            else:
                st.session_state.pop(K("judged"), None)
        ran = st.session_state.get(K("ran")) == sig
        components.html(lab_views.scene_html(sim, data, ran, lang), height=490)

        if ran:
            v_lbl = lab_physics.verdict_label(sim, res["verdict"], lang)
            judged = st.session_state.get(K("judged"))
            fb = ""
            if judged:
                good = judged[0] == judged[1]
                fb = (f"<div style='margin-top:6px;font-weight:800;color:{'#15803d' if good else '#b45309'}'>"
                      + (tr("✅ توقّعك صحيح!", "✅ You predicted it!") if good else
                         tr(f"🤔 توقّعت «{lab_physics.verdict_label(sim, judged[0], lang)}»، وهذه فرصة لفهم السبب.",
                            f"🤔 You predicted “{lab_physics.verdict_label(sim, judged[0], lang)}”: a chance to see why."))
                      + "</div>")
            sc_ = st.session_state.get("lab_score")
            badge = (f"<span style='float:{'left' if _ar_l else 'right'};background:#eef2ff;color:#3730a3;border-radius:999px;padding:4px 12px;font-size:13px;font-weight:800'>"
                     f"🏅 {tr('توقعاتك الصحيحة', 'Correct predictions')}: {sc_['ok']}/{sc_['n']}</span>") if sc_ and sc_["n"] else ""
            if sim == "fog":
                stats = [(tr("بداية الضباب", "Fog onset"), f"{res['onset']:02d}:00" if res["onset"] is not None else "—"),
                         (tr("أدنى رؤية", "Lowest visibility"), f"{res['min_vis']:.2f} {tr('كم', 'km')}"),
                         (tr("انقشاع", "Clears"), f"{res['clear']:02d}:00" if res["clear"] else "—"),
                         (tr("أدنى حرارة", "Lowest temp"), f"{min(res['t']):.1f}°")]
            elif sim == "storm":
                stats = [(tr("قاعدة السحابة", "Cloud base"), f"{res['lcl_m']:,} {tr('م', 'm')}"),
                         (tr("مؤشر الرفع LI", "Lifted index"), f"{res['li']}"),
                         (tr("طاقة CAPE", "CAPE"), f"{res['cape']:,} J/kg"),
                         (tr("قمة السحابة", "Cloud top"), f"{res['top_km']} {tr('كم', 'km')}")]
            elif sim == "breeze":
                stats = [(tr("الفرق الحراري", "Land–sea contrast"), f"{res['contrast']}°"),
                         (tr("مدى التوغل", "Reach inland"), f"{res['reach_km']:.0f} {tr('كم', 'km')}"),
                         (tr("أقصى سرعة للجبهة", "Peak front speed"), f"{max(res['speed']):.1f} {tr('كم/س', 'km/h')}"),
                         (tr("سحب التقاء", "Convergence cloud"), tr("نعم", "Yes") if res["convergence"] else tr("لا", "No"))]
            else:
                stats = [(tr("عتبة التحريك", "Lift threshold"), f"{res['threshold_kmh']} {tr('كم/س', 'km/h')}"),
                         (tr("سرعة الاحتكاك", "Friction velocity"), f"{res['ustar']:.2f} m/s"),
                         (tr("أثر رطوبة التربة", "Soil-moisture factor"), f"×{res['moist_factor']}"),
                         (tr("الرؤية", "Visibility"), f"{res['vis']:.2f} {tr('كم', 'km')}")]
            cards = "".join(f"<div style='background:#fff;border:1px solid #e2e8f0;border-radius:16px;padding:10px 12px;box-shadow:0 6px 16px rgba(15,23,42,.05)'>"
                            f"<div style='font-size:12.5px;color:#64748b;font-weight:700'>{a_}</div><div style='font-size:21px;font-weight:900;color:#0f172a'><bdi>{b_}</bdi></div></div>"
                            for a_, b_ in stats)
            st.markdown(f"<div dir='{_dir}' style='text-align:{_align};background:linear-gradient(135deg,#f0f9ff,#faf5ff);border:1px solid #c7d2fe;border-radius:20px;padding:16px 18px;margin-top:6px'>"
                        f"{badge}<div style='font-size:13px;color:#6366f1;font-weight:800'>{tr('نتيجة النموذج', 'Model result')}</div>"
                        f"<div style='font-size:24px;font-weight:900;color:#1e1b4b'>{v_lbl}</div>{fb}"
                        f"<div style='display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:12px 0'>{cards}</div>"
                        f"<div style='line-height:1.9;font-size:16px;color:#0f172a'>{lab_physics.explain(sim, {**params, 'cloud': params.get('cloud', 0), 'rh_mid': params.get('rh_mid', 50)}, res, lang)}</div></div>",
                        unsafe_allow_html=True)

            # ---- what the real 71wm engine says for the chosen place ----
            real_line = ""
            if not fut.empty and stn in set(fut["Station"]):
                d_ = fut[fut["Station"] == stn]
                if sim == "fog":
                    real_line = tr(f"أعلى احتمال ضباب يتوقعه محرك 71WM في {station_label(stn)} خلال 36 ساعة: <b>{d_['Fog Probability'].max():.0f}٪</b>.",
                                   f"The 71WM engine's highest fog chance for {station_label(stn)} in 36 h: <b>{d_['Fog Probability'].max():.0f}%</b>.")
                elif sim == "storm":
                    real_line = tr(f"أعلى احتمال عواصف رعدية يتوقعه محرك 71WM في {station_label(stn)}: <b>{d_['Storm Probability'].max():.0f}٪</b>، وأعلى CAPE في النماذج <b>{d_['CAPE'].max():,.0f}</b> جول/كغ.",
                                   f"The 71WM engine's highest thunderstorm chance for {station_label(stn)}: <b>{d_['Storm Probability'].max():.0f}%</b>; highest model CAPE <b>{d_['CAPE'].max():,.0f}</b> J/kg.")
                elif sim == "dust":
                    real_line = tr(f"أعلى مؤشر لإثارة الغبار في {station_label(stn)}: <b>{d_['Shamal Index'].max():.0f}</b> من 100، وأقوى رياح متوقعة <b>{d_['Wind'].max():.0f}</b> كم/س.",
                                   f"Highest dust-raising index for {station_label(stn)}: <b>{d_['Shamal Index'].max():.0f}</b>/100; strongest forecast wind <b>{d_['Wind'].max():.0f}</b> km/h.")
                else:
                    hum = d_.sort_values("TS")
                    real_line = tr(f"الرطوبة المتوقعة في {station_label(stn)} تتراوح اليوم بين <b>{hum['Humidity'].min():.0f}٪</b> و<b>{hum['Humidity'].max():.0f}٪</b>؛ ارتفاعها بعد الظهر علامة وصول نسيم البحر.",
                                   f"Forecast humidity for {station_label(stn)} ranges from <b>{hum['Humidity'].min():.0f}%</b> to <b>{hum['Humidity'].max():.0f}%</b>; an afternoon rise marks the sea breeze arriving.")
            if real_line:
                st.markdown(f"<div dir='{_dir}' style='text-align:{_align};margin-top:10px;background:#0f172a;color:#e2e8f0;border-radius:18px;padding:12px 16px;line-height:1.8'>"
                            f"🛰️ {real_line}<div style='font-size:13px;opacity:.75;margin-top:4px'>"
                            f"{tr('المختبر يعزل عملية فيزيائية واحدة لتفهمها؛ أما المحرك فيدمج ثلاثة نماذج عالمية مع التضاريس والمعايرة بالرصد، لذلك قد تختلف النتيجتان.', 'The lab isolates one physical process so you can understand it; the engine blends three global models with terrain and observation calibration, so the two may differ.')}</div></div>",
                            unsafe_allow_html=True)

            # ---- AI tutor analyses this exact experiment ----
            if st.button(tr("🤖 حلّل تجربتي بالذكاء الاصطناعي", "🤖 Analyse my experiment with AI"), key=K("ai"), use_container_width=True):
                if not os.getenv("ANTHROPIC_API_KEY", "").strip():
                    st.info(tr("لتفعيل التحليل الذكي أضف ANTHROPIC_API_KEY في الخادم. الشرح أعلاه مبني على قواعد النموذج الفيزيائي.",
                               "Add ANTHROPIC_API_KEY on the server to enable AI analysis. The explanation above comes from the physical model's rules."))
                else:
                    pred_txt = lab_physics.verdict_label(sim, pred, "ar") if pred else "لم يسجّل توقعاً"
                    ctx = (f"تجربة المختبر: {sims[sim]}\nالمدخلات: {json.dumps(params, ensure_ascii=False, default=str)}\n"
                           f"النتائج: {json.dumps({k_: v_ for k_, v_ in res.items() if not isinstance(v_, list)}, ensure_ascii=False, default=str)}\n"
                           f"توقّع المتعلم: {pred_txt}\nالنتيجة: {lab_physics.verdict_label(sim, res['verdict'], 'ar')}\n"
                           f"بيانات المحرك الحقيقية: {re.sub('<[^>]+>', '', real_line)}")
                    question = ("حلّل هذه التجربة للمتعلّم بلغة واضحة: لماذا جاءت النتيجة هكذا وأي مُدخل كان الحاسم، "
                                "وإن أخطأ في توقعه فاشرح ما فاته بلطف، ثم اقترح تجربة تالية واحدة محددة بالأرقام ليغيّر فيها مُدخلاً ويرى الفرق، "
                                "واربطها بحالة حقيقية في الإمارات. لا تتجاوز 180 كلمة."
                                if _ar_l else
                                "Analyse this experiment for the learner in plain language: why the result came out this way and which input was decisive; "
                                "if their prediction was wrong, gently explain what they missed; then suggest one specific next experiment with numbers "
                                "to change one input and see the difference, linked to a real UAE situation. Answer in English, at most 180 words.")
                    with st.spinner(tr("المعلّم الذكي يحلل تجربتك...", "The AI tutor is analysing your experiment...")):
                        ok_, txt_ = ask_tutor_cached(question, ctx)
                    if ok_ and txt_.strip():
                        st.markdown(f"<div dir='{_dir}' style='text-align:{_align};margin-top:8px;background:#fff;border:1px solid #ddd6fe;border-radius:18px;padding:14px 18px;line-height:1.9;font-size:16px;color:#0f172a;box-shadow:0 8px 20px rgba(124,58,237,.08)'>"
                                    f"<div style='font-weight:900;color:#7c3aed;margin-bottom:6px'>🤖 {tr('تحليل المعلّم الذكي', 'AI tutor analysis')}</div>{culture.md_to_html(txt_)}</div>",
                                    unsafe_allow_html=True)
                    else:
                        st.warning(tr("تعذّر الوصول إلى المعلّم الذكي الآن؛ الشرح أعلاه مبني على النموذج الفيزيائي.",
                                      "Could not reach the AI tutor right now; the explanation above comes from the physical model."))
        else:
            st.info(tr("اختر توقعك ثم اضغط «▶ شغّل التجربة» لتشاهد النموذج يعمل وتظهر النتائج والتحليل.",
                       "Pick your prediction, then press “▶ Run experiment” to watch the model run and see the results and analysis."))

    # ---------------- Durur wheel ----------------
    if _CPAGE == "dur":
        cur = _dur["dur_no"]
        segs = []
        for i in range(36):
            a0, a1 = (i / 36) * 2 * math.pi - math.pi / 2, ((i + 1) / 36) * 2 * math.pi - math.pi / 2
            r0, r1 = 92, 150
            p = [(200 + r1 * math.cos(a0), 200 + r1 * math.sin(a0)), (200 + r1 * math.cos(a1), 200 + r1 * math.sin(a1)),
                 (200 + r0 * math.cos(a1), 200 + r0 * math.sin(a1)), (200 + r0 * math.cos(a0), 200 + r0 * math.sin(a0))]
            col = culture.season_of(i + 1)[2]
            on = (i + 1) == cur
            d = (f"M{p[0][0]:.1f} {p[0][1]:.1f} A{r1} {r1} 0 0 1 {p[1][0]:.1f} {p[1][1]:.1f} "
                 f"L{p[2][0]:.1f} {p[2][1]:.1f} A{r0} {r0} 0 0 0 {p[3][0]:.1f} {p[3][1]:.1f}Z")
            segs.append(f"<path d='{d}' fill='{col}' opacity='{1 if on else 0.55}' stroke='#fff' stroke-width='2' "
                        f"class='{'cur' if on else 'sg'}' style='animation-delay:{i * 0.03:.2f}s'/>")
            am = (a0 + a1) / 2
            segs.append(f"<text x='{200 + 121 * math.cos(am):.1f}' y='{200 + 121 * math.sin(am) + 4:.1f}' text-anchor='middle' "
                        f"font-size='10' fill='#fff' font-weight='700'>{(i % 10 + 1) * 10}</text>")
        ang = ((cur - 0.5) / 36) * 360
        legend = "".join(f"<span class='lg'><i style='background:{c}'></i>{a if _ar else e}</span>"
                         for _, _, a, e, c in culture.SEASONS)
        days_to_suhail = (pd.Timestamp(_today.year + (1 if _today >= datetime(_today.year, 8, 14).date() else 0), 8, 14)
                          - pd.Timestamp(_today)).days
        nxt = culture.dur_info(_today + timedelta(days=11 - (_dur["day_in"] or 1)), lang) if not _dur["masareeq"] else None
        season_name = _dur["season"][0] if _ar else _dur["season"][1]
        components.html(f"""<!doctype html><html><head><meta charset='utf-8'><style>
@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;700;900&display=swap');
body{{margin:0;font-family:'Tajawal',system-ui,sans-serif;direction:{_dir};text-align:{_align}}}
.w{{display:grid;grid-template-columns:420px 1fr;gap:18px;align-items:center}}@media(max-width:820px){{.w{{grid-template-columns:1fr}}}}
.wheel{{background:radial-gradient(circle at 50% 40%,#1e293b,#020617);border-radius:24px;padding:10px}}
.ring{{animation:spin 1.8s cubic-bezier(.2,.8,.2,1) both;transform-origin:200px 200px}}
@keyframes spin{{from{{transform:rotate(-200deg);opacity:0}}to{{transform:none;opacity:1}}}}
.cur{{animation:pul 1.8s ease-in-out infinite;transform-origin:200px 200px}}@keyframes pul{{50%{{filter:brightness(1.35) drop-shadow(0 0 6px #fff)}}}}
.needle{{transform-origin:200px 200px;animation:nd 2.2s cubic-bezier(.2,.8,.2,1) both}}
@keyframes nd{{from{{transform:rotate(0deg)}}to{{transform:rotate({ang:.1f}deg)}}}}
.needle-end{{transform:rotate({ang:.1f}deg);transform-origin:200px 200px}}
.card{{background:#fff;border:1px solid #e2e8f0;border-radius:18px;padding:14px 16px;margin-bottom:10px;box-shadow:0 8px 20px rgba(15,23,42,.06);animation:up .7s ease both}}
.k{{color:#64748b;font-size:13px;font-weight:700}}.v{{color:#0f172a;font-size:22px;font-weight:900}}.b{{color:#334155;font-size:15px;line-height:1.8}}
@keyframes up{{from{{opacity:0;transform:translateY(12px)}}to{{opacity:1;transform:none}}}}
.lg{{display:inline-flex;align-items:center;gap:5px;margin:3px 8px;font-size:13px;color:#e2e8f0}}.lg i{{width:12px;height:12px;border-radius:3px;display:inline-block}}
.bar{{height:10px;background:#f1f5f9;border-radius:99px;overflow:hidden;margin-top:8px}}.bar div{{height:100%;background:linear-gradient(90deg,#f97316,#2563eb,#dc2626);animation:gr 1.5s ease both}}
@keyframes gr{{from{{width:0}}}}
</style></head><body><div class='w'>
<div class='wheel'><svg viewBox='0 -16 400 416'>
 <g class='ring'>{''.join(segs)}</g>
 <circle cx='200' cy='200' r='84' fill='#0f172a' stroke='#334155'/>
 <text x='200' y='-2' text-anchor='middle' fill='#fde68a' font-size='13' font-weight='700'>⭐ {tr('سهيل', 'Suhail')}</text>
 <g class='needle'><line x1='200' y1='116' x2='200' y2='40' stroke='#fde047' stroke-width='3'/><circle cx='200' cy='40' r='6' fill='#fde047'/><circle cx='200' cy='116' r='4' fill='#fde047'/></g>
 <text x='200' y='190' text-anchor='middle' fill='#fff' font-size='34' font-weight='900'>{cur}</text>
 <text x='200' y='212' text-anchor='middle' fill='#94a3b8' font-size='13'>{tr('من 36 دراً', 'of 36 durs')}</text>
 <text x='200' y='236' text-anchor='middle' fill='{_dur['season'][2]}' font-size='15' font-weight='800'>{_esc(season_name)}</text>
</svg><div style='text-align:center;padding-bottom:6px'>{legend}</div></div>
<div>
 <div class='card'><div class='k'>{tr('نحن الآن في', 'We are now in')}</div><div class='v'>{_esc(_dur['title'])}</div>
  <div class='b'>{_esc(_dur['body'])}</div>
  {f"<div class='bar'><div style='width:{((_dur['day_no'] or 360) / 365) * 100:.0f}%'></div></div><div class='k' style='margin-top:4px'>{tr('مرّ من سنة الدرور', 'Durur year elapsed')}: {((_dur['day_no'] or 360) / 365) * 100:.0f}٪</div>" if True else ''}
 </div>
 {f"<div class='card' style='animation-delay:.2s'><div class='k'>{tr('الدر القادم', 'Next dur')}</div><div class='v' style='font-size:18px'>{_esc(nxt['title'])}</div><div class='b'>{_esc(nxt.get('trait', ''))}</div></div>" if nxt else ''}
 <div class='card' style='animation-delay:.35s'><div class='k'>{tr('العدّ التنازلي لطلوع سهيل', 'Countdown to Suhail')}</div>
  <div class='v'>{days_to_suhail} {tr('يوماً', 'days')}</div>
  <div class='b'>{tr('يبدأ أهل الإمارات حساب الدرور من طلوع نجم سهيل فجر 14 أغسطس؛ كل در عشرة أيام، و36 دراً تكمل السنة، وتسبقها خمسة أيام تُعرف بالمساريق.', 'Emiratis count the durs from the dawn rising of Suhail (Canopus) on 14 August: each dur is ten days, 36 durs make the year, preceded by five days called Al-Masareeq.')}</div></div>
</div></div></body></html>""", height=470)

    # ---------------- On this day ----------------
    if _CPAGE == "rec":
        if _rec is None:
            st.warning(tr("تعذر قراءة أرشيف المناخ الوطني لهذا اليوم.", "The national climate almanac could not be read for today."))
        else:
            hi, lo, rn = (_num(_rec["highest_temperature_value"]), _num(_rec["lowest_temperature_value"]),
                          _num(_rec["highest_rainfall_value"]))
            f_hi = float(_day_df["Temperature"].max()) if not _day_df.empty else None
            f_lo = float(_day_df["Temperature"].min()) if not _day_df.empty else None
            cards = [
                ("🔥", tr("أعلى حرارة سُجّلت", "Record high"), hi, "°C", _rec["highest_temperature_location_ar" if _ar else "highest_temperature_location_en"], _rec["highest_temperature_year"], f_hi, tr("أعلى حرارة متوقعة اليوم", "Today's forecast high"), "#dc2626"),
                ("❄️", tr("أدنى حرارة سُجّلت", "Record low"), lo, "°C", _rec["lowest_temperature_location_ar" if _ar else "lowest_temperature_location_en"], _rec["lowest_temperature_year"], f_lo, tr("أدنى حرارة متوقعة اليوم", "Today's forecast low"), "#2563eb"),
                ("🌧️", tr("أعلى كمية أمطار", "Record rainfall"), rn, tr("مم", "mm"), _rec["highest_rainfall_location_ar" if _ar else "highest_rainfall_location_en"], _rec["highest_rainfall_year"], None, "", "#0891b2"),
            ]
            out = []
            for i, (ic, k, v, u, loc, yr, fv, fk, col) in enumerate(cards):
                if v is None:
                    continue
                cmp_ = ""
                if fv is not None:
                    gap = v - fv
                    pct = max(4, min(100, (fv / v) * 100)) if v > 0 else 50
                    cmp_ = (f"<div class='cmp'><div class='k'>{fk}: <b><bdi>{fv:.0f}°</bdi></b> "
                            f"({tr('الفارق عن السجل', 'gap to record')} <bdi dir='ltr'>{gap:+.0f}°</bdi>)</div>"
                            f"<div class='bar'><div style='width:{pct:.0f}%;background:{col}'></div></div></div>")
                out.append(f"<div class='rc' style='animation-delay:{i * 0.15:.2f}s;border-top:5px solid {col}'>"
                           f"<div class='ic'>{ic}</div><div class='k'>{k}</div>"
                           f"<div class='v' style='color:{col}'><span class='cnt' data-v='{v}'>0</span> {u}</div>"
                           f"<div class='m'>📍 {_esc(str(loc))} · {_esc(str(yr))}</div>{cmp_}</div>")
            components.html(f"""<!doctype html><html><head><meta charset='utf-8'><style>
@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;700;900&display=swap');
body{{margin:0;font-family:'Tajawal',system-ui,sans-serif;direction:{_dir};text-align:{_align}}}
h3{{margin:0 0 10px;color:#0f172a;font-size:20px}}
.g{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}@media(max-width:820px){{.g{{grid-template-columns:1fr}}}}
.rc{{background:#fff;border:1px solid #e2e8f0;border-radius:18px;padding:16px;box-shadow:0 10px 24px rgba(15,23,42,.07);animation:up .7s ease both}}
.ic{{font-size:30px}}.k{{color:#64748b;font-size:14px;font-weight:700}}.v{{font-size:40px;font-weight:900;margin:4px 0}}
.m{{color:#334155;font-size:14px}}.cmp{{margin-top:10px;padding-top:10px;border-top:1px dashed #e2e8f0}}
.bar{{height:9px;background:#f1f5f9;border-radius:99px;overflow:hidden;margin-top:6px}}.bar div{{height:100%;border-radius:99px;animation:gr 1.6s ease both}}
@keyframes gr{{from{{width:0}}}}@keyframes up{{from{{opacity:0;transform:translateY(14px)}}to{{opacity:1;transform:none}}}}
</style></head><body><div id='rw' style='padding-bottom:6px'><h3>📅 {tr('سجلات الإمارات في مثل هذا اليوم', 'UAE records on this date')} — <bdi>{uae_now.day} {(_MONTHS_AR[uae_now.month - 1] if _ar else uae_now.strftime('%B'))}</bdi></h3>
<div class='g'>{''.join(out)}</div></div>
<script>document.querySelectorAll('.cnt').forEach(e=>{{const t=+e.dataset.v;let s=null;
 function f(ts){{if(!s)s=ts;const p=Math.min(1,(ts-s)/1400);e.textContent=(t*(1-Math.pow(1-p,3))).toFixed(1);if(p<1)requestAnimationFrame(f);}}
 requestAnimationFrame(f);}});
// on phones the cards stack and outgrow the 330px frame: grow the frame (and Streamlit's box around it) to fit them
function fitFrame(){{const w=document.getElementById('rw');if(!w)return;
 try{{const fe=window.frameElement;if(!fe)return;const want=Math.max(330,Math.ceil(w.offsetHeight)+20);
  if(Math.abs((parseFloat(fe.style.height)||fe.offsetHeight)-want)>1)fe.style.height=want+'px';
  let a=fe.parentElement;for(let i=0;i<3&&a;i++,a=a.parentElement){{const box=a.getAttribute('data-testid')==='stElementContainer';
   if(box||a.style.height||a.getBoundingClientRect().height<want-1){{a.style.height=want+'px';a.style.minHeight=want+'px';}}if(box)break;}}}}catch(e){{}}}}
if(window.ResizeObserver)new ResizeObserver(()=>requestAnimationFrame(fitFrame)).observe(document.getElementById('rw'));
window.addEventListener('resize',fitFrame);fitFrame();</script></body></html>""", height=330)

    # ---------------- quiz ----------------
    if _CPAGE == "quiz":
        qs = culture.quiz(_today, lang)
        st.markdown(f"<div class='sec-sub'>{tr('خمسة أسئلة جديدة كل يوم، يولّدها النظام من الموسوعة. أجب ثم اضغط «تحقق».', 'Five new questions every day, generated from the encyclopedia. Answer, then press “Check”.')}</div>",
                    unsafe_allow_html=True)
        with st.form(f"quiz_{_today}"):
            answers = []
            for i, q in enumerate(qs):
                st.markdown(f"**{i + 1}.** " + q["q"].replace("\n\n", "  \n"))
                answers.append(st.radio(" ", q["options"], index=None, key=f"qz_{_today}_{i}", label_visibility="collapsed"))
            sub = st.form_submit_button(tr("✅ تحقق من إجاباتي", "✅ Check my answers"), use_container_width=True)
        if sub:
            score = sum(1 for a, q in zip(answers, qs) if a == q["answer"])
            medal = "🏆" if score == len(qs) else "🥈" if score >= 3 else "📘"
            msg = (tr("ممتاز! أنت راصد جوي حقيقي.", "Excellent! A true weather observer.") if score == len(qs)
                   else tr("أداء جيد، راجع الإجابات أدناه.", "Good work, review the answers below.") if score >= 3
                   else tr("لا بأس، الموسوعة بانتظارك.", "No worries, the encyclopedia awaits."))
            st.markdown(f"""<style>@keyframes pop{{0%{{transform:scale(.4);opacity:0}}70%{{transform:scale(1.12)}}100%{{transform:scale(1);opacity:1}}}}</style>
<div dir='{_dir}' style='text-align:center;background:linear-gradient(135deg,#eef2ff,#ecfeff);border:1px solid #c7d2fe;border-radius:18px;padding:16px;margin:8px 0'>
<div style='font-size:54px;animation:pop .8s ease both'>{medal}</div>
<div style='font-size:26px;font-weight:900;color:#1e1b4b'><bdi>{score} / {len(qs)}</bdi></div><div style='color:#334155'>{msg}</div></div>""",
                        unsafe_allow_html=True)
            for i, (a, q) in enumerate(zip(answers, qs)):
                ok_ = a == q["answer"]
                st.markdown(f"<div dir='{_dir}' style='text-align:{_align};border-{'right' if _ar else 'left'}:4px solid {'#16a34a' if ok_ else '#dc2626'};"
                            f"background:#fff;border-radius:10px;padding:8px 12px;margin:6px 0'>"
                            f"{'✅' if ok_ else '❌'} <b>{i + 1}.</b> {tr('الإجابة', 'Answer')}: <b>{_esc(q['answer'])}</b> — {_esc(q['explain'])}.</div>",
                            unsafe_allow_html=True)

    # ---------------- ask the tutor ----------------
    if _CPAGE == "ask71":
        api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
        llm_model = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
        st.markdown(
            f"<div class='ask-hero' dir='{side}'><div class='ask-badge'>{'✨ Claude' if api_key else tr('⚙️ محرك القواعد', '⚙️ Rules engine')}</div>"
            f"<b>{tr('اسأل عن أي مكان وأي وقت وأي نشاط في الأيام الخمسة القادمة', 'Ask about any place, time and activity in the next five days')}</b>"
            f"<span>{tr('مثل: هل البحر مناسب في دبا صباح السبت؟ · هل فيه ضباب على طريق العين بكرة الفجر؟', 'e.g. Can I take the boat out in Dibba on Saturday morning? · Any fog on the Al Ain road tomorrow at dawn?')}</span></div>",
            unsafe_allow_html=True,
        )
        examples = [
            tr("هل البحر مناسب في دبا صباح السبت؟", "Is the sea OK in Dibba on Saturday morning?"),
            tr("ابي اطلع بر في ليوا بكره", "Desert camping in Liwa tomorrow?"),
            tr("هل فيه ضباب على طريق العين بكرة الفجر؟", "Fog on the Al Ain road tomorrow at dawn?"),
            tr("كيف الجو في جبل جيس يوم الجمعة؟", "Weather on Jebel Jais on Friday?"),
            tr("ودي امشي في دبي باجر", "A walk in Dubai tomorrow?"),
            tr("هل الجو مناسب لحفل في الفجيرة مساء؟", "An outdoor event in Fujairah this evening?"),
        ]
        ex_cols = st.columns(3)
        for i, ex in enumerate(examples):
            if ex_cols[i % 3].button(ex, key=f"ask_ex_{i}", use_container_width=True):
                st.session_state["ask_pending"] = ex
        with st.form("ask_form", clear_on_submit=True):
            q_in = st.text_input(tr("سؤالك", "Your question"), placeholder=tr("اكتب سؤالك هنا...", "Type your question..."),
                                 label_visibility="collapsed")
            use_llm = st.toggle(tr("إجابة محادثة بالذكاء الاصطناعي (Claude)", "Conversational answer (Claude)"),
                                value=bool(api_key), disabled=not api_key)
            sent = st.form_submit_button(tr("اسأل 71WM", "Ask 71WM"), use_container_width=True)
        question = (q_in.strip() if sent and q_in else "") or st.session_state.pop("ask_pending", "")
        history = st.session_state.setdefault("ask_history", [])
        if question:
            if df.empty:
                history.append((question, tr("لا تتوفر بيانات التنبؤ الآن.", "Forecast data is unavailable right now."), "—"))
            else:
                ts_map = dict(zip(timeline_str, timeline))
                adf = df.assign(TS=pd.to_datetime(df["Time"].map(ts_map))).dropna(subset=["TS"])
                m_ok, m_data = fetch_marine()
                q_lang = "en" if re.fullmatch(r"[\x00-\x7F]+", question) else "ar"
                rule = assistant.answer_rules(question, adf, STATION_AR, m_data if m_ok else None,
                                              pd.Timestamp(uae_now).floor("h"), q_lang)
                mode = tr("محرك القواعد", "Rules engine")
                answer = rule["text"]
                count = st.session_state.get("ask_llm_count", 0)
                if use_llm and api_key and count < 15:
                    labels = {"bulletin": "النشرة الجوية", "forecast": "مركز التنبؤ الذكي", "observations": "الرصد الحالي",
                              "dust": "الغبار", "ocean": "المحيطات والمناخ", "models": "مختبر النماذج"}
                    ctx = assistant.build_context(rule, {labels[k]: v for k, v in AI_CTX.items() if k in labels})
                    ctx = f"وقت الإصدار: {uae_now:%Y-%m-%d %H:%M} بتوقيت الإمارات\n\n" + ctx
                    ok_l, txt = ask_llm_cached(question, ctx, llm_model)
                    if ok_l:
                        answer, mode = txt, "Claude"
                        st.session_state["ask_llm_count"] = count + 1
                    else:
                        ask_llm_cached.clear()  # do not cache failures
                        mode = tr(f"محرك القواعد — تعذر الاتصال بـ Claude: {txt}", f"Rules engine — Claude failed: {txt}")
                history.append((question, answer, mode))
        for q_, a_, m_ in reversed(history[-8:]):
            with st.chat_message("user"):
                st.markdown(q_)
            with st.chat_message("assistant", avatar="🌤️"):
                st.markdown(a_)
                st.caption(m_)
        if history and st.button(tr("مسح المحادثة", "Clear conversation"), key="ask_clear"):
            st.session_state["ask_history"] = []
            st.rerun()
        st.caption(tr(
            "الإجابات مبنية على توقعات الموقع للأيام الخمسة القادمة وليست تحذيرات رسمية. "
            + ("" if api_key else "لتفعيل الإجابات الحوارية أضف المتغير ANTHROPIC_API_KEY في إعدادات الخادم."),
            "Answers come from the site's five-day forecast and are not official warnings. "
            + ("" if api_key else "To enable conversational answers, set ANTHROPIC_API_KEY on the server."),
        ))

    if _CPAGE == "ask":
        api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
        st.markdown(f"<div class='sec-sub'>{tr('اسأل أي سؤال علمي عن الطقس والمناخ، وسيجيبك المعلّم الذكي بمستوى تختاره ويربط إجابته بحالة الطقس الحالية في الإمارات.', 'Ask any science question about weather and climate; the AI tutor answers at your chosen level and links it to current UAE weather.')}</div>",
                    unsafe_allow_html=True)
        sugg = [tr("لماذا السماء زرقاء والغروب برتقالي؟", "Why is the sky blue and sunset orange?"),
                tr("كيف يتكوّن البرد في صيف الإمارات الحار؟", "How does hail form in the hot UAE summer?"),
                tr("ما الفرق بين الغبار والعاصفة الرملية؟", "What is the difference between dust and a sandstorm?"),
                tr("لماذا تكثر الأمطار فوق جبال الحجر؟", "Why does it rain more over the Hajar mountains?")]
        sc = st.columns(len(sugg))
        for i, s_ in enumerate(sugg):
            if sc[i].button(s_, key=f"sg_{i}", use_container_width=True):
                st.session_state["tutor_q"] = s_
        with st.form("tutor_form"):
            q_ = st.text_area(tr("سؤالك", "Your question"), key="tutor_q", height=80)
            lv_ = st.radio(tr("المستوى", "Level"), [tr("أطفال", "Kids"), tr("طلاب", "Students"), tr("مختصون", "Experts")],
                           index=1, horizontal=True, key="tutor_lv")
            ask_ = st.form_submit_button(tr("🎓 اسأل المعلّم", "🎓 Ask the tutor"), use_container_width=True)
        if ask_ and q_.strip():
            live_ctx = "\n".join(f"- {_BY_CODE[c]['ar']}: {s_['text']}" for c, s_ in _ranked[:6])
            ctx = "\n".join(f"[{k}]\n{v}" for k, v in AI_CTX.items()) + f"\n[ظواهر 48 ساعة]\n{live_ctx}\n[الدرور]\n{_dur['title']}: {_dur['body']}"
            question = (f"المستوى: {lv_}\nالسؤال: {q_.strip()}" if _ar else f"Level: {lv_}\nQuestion: {q_.strip()}\nAnswer in English.")
            if api_key:
                with st.spinner(tr("يفكّر المعلّم…", "The tutor is thinking…")):
                    ok_, txt_ = ask_tutor_cached(question, ctx[:6000])
                if ok_:
                    render_lesson(txt_, lv_)
                else:
                    ask_tutor_cached.clear()  # do not cache failures
                    st.warning(tr("تعذر الحصول على شرح من Claude: ", "Could not get an explanation from Claude: ") + txt_)
            else:
                words = [w for w in re.split(r"\W+", q_.lower()) if len(w) > 2]
                best = max(_ITEMS, key=lambda it: sum(w in (it["ar"] + it["body_ar"] + it["en"] + it["body_en"]).lower() for w in words))
                st.info(tr("المعلّم الحواري يحتاج ANTHROPIC_API_KEY في الخادم. هذه أقرب ظاهرة في الموسوعة لسؤالك:",
                           "The conversational tutor needs ANTHROPIC_API_KEY on the server. Closest encyclopedia entry:"))
                render_phenomenon(best, "tut")

    AI_CTX["culture"] = (f"بوابة الثقافة: {_dur['title']}؛ ظاهرة اليوم {_pick['ar']}؛ "
                         + "؛ ".join(f"{_BY_CODE[c]['ar']} {s_['value']:.0f}{s_['unit']}" for c, s_ in _ranked[:5]))
