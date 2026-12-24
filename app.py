# -*- coding: utf-8 -*-
"""COMP 491 — Turkish KG LLM Probing Interactive Demo."""

from __future__ import annotations

import os
import streamlit as st

st.set_page_config(
    page_title="COMP 491 · Turkish KG Probing Demo",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
  /*FONTS*/

  html, body, [class*="css"] {
      font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
  }

  h1, h2 {
      font-family: 'Newsreader', Georgia, serif !important;
      color: #123C69 !important;
      margin-bottom: 0.4rem !important;
  }

  section[data-testid="stSidebar"] {
      background-color: #EDEAE2;
      border-right: 1px solid #DDD6C7;
  }

  div[data-testid="stMetric"] {
      background: #FFFFFF;
      border: 1px solid #E2DDD2;
      border-radius: 10px;
      padding: 10px 14px;
      box-shadow: 0 1px 4px rgba(18, 60, 105, 0.04);
  }

  .live-preview {
      background: #FFFFFF;
      border: 1px solid #D8D0C0;
      border-left: 4px solid #123C69;
      border-radius: 9px;
      padding: 10px 14px;
      margin: 6px 0 10px 0;
      display: flex;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
  }
  .lp-tag {
      background: #123C69;
      color: #FFFFFF;
      font-size: 0.72rem;
      font-weight: 700;
      letter-spacing: 0.05em;
      padding: 3px 9px;
      border-radius: 6px;
      white-space: nowrap;
  }
  .lp-text {
      color: #0F172A;
      font-size: 0.92rem;
      font-weight: 500;
  }

  .strat-pill {
      display: inline-block;
      margin-top: 4px;
      background: #FEF3C7;
      color: #92400E;
      border: 1px solid #FDE68A;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 700;
  }
</style>
"""
from core.offline_assets import font_face_css

st.markdown(CUSTOM_CSS.replace("/*FONTS*/", font_face_css()), unsafe_allow_html=True)

from views.dataset_hub import render_dataset_hub
from views.experiment_replay import render_experiment_replay
from views.experiment_results import render_experiment_results
from views.live_studio import render_live_studio
from views.results_compact import render_results_compact

with st.sidebar:
    st.markdown(
        """
        <div style="padding: 2px 0 10px 0; border-bottom: 2px solid #123C69; margin-bottom: 12px;">
            <div style="font-size:0.72rem; font-weight:700; letter-spacing:0.08em; color:#D9822B;">MEF · COMP 491</div>
            <div style="font-family:'Newsreader',Georgia,serif; font-size:1.3rem; font-weight:600; color:#123C69; line-height:1.2;">
                Turkish KG Probing
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    PAGES = [
        "Replay Lab",
        "Results Dashboard",
        "Live Probing Studio",
        "Dataset & Graph Explorer",
        "Saved Runs",
    ]
    # Remember the current page in the URL (?page=...) so a browser refresh stays on the same page.
    _slug = lambda name: name.lower().replace(" & ", "-").replace(" ", "-")
    _from_url = {_slug(n): i for i, n in enumerate(PAGES)}.get(str(st.query_params.get("page", "")), 0)
    page = st.radio("Explore", PAGES, index=_from_url, key="nav_page")
    st.query_params["page"] = _slug(page)

    st.markdown("---")
    env_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not env_key:
        try:
            env_key = str(st.secrets.get("OPENROUTER_API_KEY", ""))
        except Exception:
            env_key = ""
    api_key = st.text_input(
        "API Key",
        value=st.session_state.get("or_api_key", env_key),
        type="password",
        placeholder="sk-or-v1-...",
    )
    st.session_state["or_api_key"] = api_key

if page == "Replay Lab":
    render_experiment_replay()
elif page == "Results Dashboard":
    render_experiment_results()
elif page == "Live Probing Studio":
    render_live_studio(api_key=api_key)
elif page == "Dataset & Graph Explorer":
    render_dataset_hub()
else:
    render_results_compact()
