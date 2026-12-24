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

  /* ===== Global polish: one palette (navy #123C69, amber #D9822B, warm cream), clear hierarchy ===== */
  .block-container{padding-top:2.2rem;max-width:1280px}
  h1{position:relative;padding-bottom:.55rem !important;margin-bottom:1.1rem !important}
  h1::after{content:"";position:absolute;left:0;bottom:0;width:64px;height:4px;border-radius:4px;background:#D9822B}
  h2,h3{color:#123C69 !important}
  [data-testid="stCaptionContainer"]{color:#5B6475}

  /* Sidebar: deep navy with light text */
  section[data-testid="stSidebar"]{background:linear-gradient(180deg,#123C69 0%,#0D2D50 100%) !important;border-right:none}
  section[data-testid="stSidebar"] *{color:#EAF0F7}
  section[data-testid="stSidebar"] hr{border-color:rgba(255,255,255,.18)}
  section[data-testid="stSidebar"] [style*="123c69" i]{color:#FFFFFF !important}
  section[data-testid="stSidebar"] [style*="Newsreader"]{color:#FFFFFF !important}
  section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,section[data-testid="stSidebar"] label p{color:#EAF0F7 !important}
  section[data-testid="stSidebar"] [data-testid="stTooltipIcon"] svg{color:#EAF0F7 !important;fill:#EAF0F7}
  section[data-testid="stSidebar"] div[role="radiogroup"]{gap:4px}
  section[data-testid="stSidebar"] div[role="radiogroup"] label{padding:9px 12px;border-radius:9px;border-left:4px solid transparent;transition:background .15s}
  section[data-testid="stSidebar"] div[role="radiogroup"] label:hover{background:rgba(255,255,255,.08)}
  section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked){background:rgba(255,255,255,.14);border-left-color:#D9822B;font-weight:700}
  
  section[data-testid="stSidebar"] div[role="radiogroup"] label > div > div:first-child:not([data-testid]){display:none}
  section[data-testid="stSidebar"] input[type="password"],section[data-testid="stSidebar"] input[type="text"]{color:#0F172A !important;background:#FFFFFF}
  section[data-testid="stSidebar"] [data-baseweb="input"]{background:#FFFFFF;border-radius:9px}
  section[data-testid="stSidebar"] [data-baseweb="input"] *,section[data-testid="stSidebar"] [data-testid="stTextInputRootElement"] *{color:#0F172A !important}

  /* Inputs: white fields with a visible border (were beige on beige) */
  [data-testid="stTextInputRootElement"],[data-testid="stNumberInputContainer"],[data-testid="stTextArea"] textarea,
  [data-testid="stSelectbox"] > div > div,[data-testid="stMultiSelect"] > div > div,
  [data-baseweb="input"],[data-baseweb="select"] > div,[data-baseweb="textarea"]{background:#FFFFFF !important;border:1px solid #D3CCBB !important;border-radius:9px !important}
  [data-testid="stTextInputRootElement"]:focus-within,[data-testid="stSelectbox"] > div > div:focus-within,[data-testid="stMultiSelect"] > div > div:focus-within,
  [data-baseweb="input"]:focus-within,[data-baseweb="select"] > div:focus-within,[data-baseweb="textarea"]:focus-within{border-color:#123C69 !important;box-shadow:0 0 0 2px rgba(18,60,105,.15)}
  [data-testid="stWidgetLabel"] p{font-weight:600;color:#33415C}

  /* Buttons */
  .stButton > button,.stDownloadButton > button{border-radius:10px;border:1px solid #C9C1AE;background:#FFFFFF;color:#123C69;font-weight:600;padding:.55rem 1rem;transition:all .15s}
  .stButton > button:hover,.stDownloadButton > button:hover{border-color:#123C69;box-shadow:0 2px 8px rgba(18,60,105,.15);transform:translateY(-1px)}
  .stButton > button[kind="primary"]{background:#123C69;color:#FFFFFF;border-color:#123C69}
  .stButton > button[kind="primary"]:hover{background:#0D2D50}

  /* Segmented controls and tabs */
  [data-testid="stSegmentedControl"] button{border-radius:8px !important;font-weight:600}
  [data-testid="stSegmentedControl"] button[kind="segmented_controlActive"],[data-testid="stSegmentedControl"] [data-testid="stBaseButton-segmented_controlActive"]{background:#123C69 !important;color:#FFFFFF !important;border-color:#123C69 !important}
  button[data-baseweb="tab"]{font-weight:600;padding:10px 16px}
  button[data-baseweb="tab"][aria-selected="true"]{color:#123C69}
  [data-baseweb="tab-highlight"]{background-color:#D9822B !important;height:3px}

  /* Metric cards: accent edge + bolder numbers */
  div[data-testid="stMetric"]{border-top:4px solid #123C69;border-radius:12px;padding:12px 16px}
  div[data-testid="stMetricValue"]{color:#123C69;font-weight:700}
  div[data-testid="stMetricLabel"] p{color:#5B6475;font-weight:600}

  /* Expanders, tables, alerts */
  [data-testid="stExpander"]{border:1px solid #DDD6C7 !important;border-radius:12px !important;background:#FFFFFF}
  [data-testid="stDataFrame"]{border:1px solid #DDD6C7;border-radius:10px;overflow:hidden}
  [data-testid="stAlert"]{border-radius:12px}
  hr{border-color:#E2DDD2}
  section[data-testid="stSidebar"] [data-testid="InputInstructions"],section[data-testid="stSidebar"] [data-testid="InputInstructions"] *{color:#AFC0D6 !important;font-size:.7rem !important;line-height:1.2 !important}
  section[data-testid="stSidebar"] [data-testid="InputInstructions"]{position:relative !important;right:auto !important;left:0 !important;top:8px !important;text-align:left !important;white-space:nowrap;display:block !important;opacity:1 !important}
  section[data-testid="stSidebar"] [data-testid="stTextInputRootElement"] button,section[data-testid="stSidebar"] [data-testid="stTextInputRootElement"] > div{background:#FFFFFF !important;color:#0F172A !important}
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
    if "nav_page" not in st.session_state:  # read the URL only once, so the widget identity stays stable
        st.session_state["nav_page"] = PAGES[_from_url]
    page = st.radio("Explore", PAGES, key="nav_page")
    st.query_params["page"] = _slug(page)

    st.markdown("---")
    env_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not env_key:
        try:
            env_key = str(st.secrets.get("OPENROUTER_API_KEY", ""))
        except Exception:
            env_key = ""
    # Keep the API key across browser refreshes (until the app process stops).
    # The key itself lives only in server memory; the browser holds just a random session id in a cookie
    # (not in the URL, so shared links never carry it, and never in the repo).
    import secrets
    import streamlit.components.v1 as _components

    @st.cache_resource
    def _key_store() -> dict:
        return {}

    store = _key_store()
    sid = st.session_state.get("kgp_sid")
    if not sid:
        try:
            sid = st.context.cookies.get("kgp_sid")
        except Exception:
            sid = None
        if not sid:
            sid = secrets.token_urlsafe(24)
            _components.html(
                f"<script>try{{window.parent.document.cookie='kgp_sid={sid}; path=/; SameSite=Strict';}}catch(e){{}}</script>",
                height=0,
            )
        st.session_state["kgp_sid"] = sid

    api_key = st.text_input(
        "API Key",
        value=st.session_state.get("or_api_key", store.get(sid, env_key)),
        type="password",
        placeholder="sk-or-v1-...",
        help="Kept in server memory only, so it survives a page refresh until the app is stopped. Never written to disk or the URL.",
    )
    st.session_state["or_api_key"] = api_key
    if api_key and api_key != env_key:
        store[sid] = api_key
    else:
        store.pop(sid, None)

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
