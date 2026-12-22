# -*- coding: utf-8 -*-
"""Interactive Knowledge Graph visualizer powered by vis-network (Vis.js)."""

from __future__ import annotations

import json
from typing import Dict, List

import pandas as pd


def _pick_color(kind: str, etype: str) -> str:
    k = (kind or "").upper()
    t = (etype or "").lower()
    if "LITERAL" in k or any(w in t for w in ("sayı", "nüfus", "alan", "yükseklik")):
        return "#B45309"
    if any(w in t for w in ("galaksi", "gök", "takımyıldız", "yıldız", "katalog", "bulutsu")):
        return "#2E7D6B"
    if any(
        w in t
        for w in (
            "kişi",
            "astronom",
            "siyaset",
            "mühendis",
            "doktor",
            "sanat",
            "müzisyen",
            "çizer",
            "milletvekili",
        )
    ):
        return "#7C3AED"
    if any(
        w in t
        for w in (
            "şehir",
            "kent",
            "bölge",
            "eyalet",
            "ülke",
            "il",
            "kontluk",
            "valilik",
            "rayon",
        )
    ):
        return "#123C69"
    if any(
        w in t
        for w in (
            "oyun",
            "yazılım",
            "sistem",
            "konsol",
            "yayıncı",
            "kurum",
            "üniversite",
            "fakülte",
            "parti",
        )
    ):
        return "#0369A1"
    return "#D9822B"


def build_kg_graph_html(
    df_triples: pd.DataFrame,
    height: int = 560,
    center_node: str = "",
) -> str:
    """Render an interactive Knowledge Graph using vis-network (Vis.js)."""
    nodes_map: Dict[str, dict] = {}
    edges_list: List[dict] = []

    for idx, r in df_triples.iterrows():
        h = str(r.get("head", "")).strip()
        rel = str(r.get("relation", "")).strip()
        t = str(r.get("tail", "")).strip()
        if not h or not t:
            continue

        h_type = str(r.get("head_type", "") or "").strip()
        h_qid = str(r.get("head_qid", "") or "").strip()
        h_kind = str(r.get("head_kind", "ENTITY") or "ENTITY").strip()

        t_type = str(r.get("tail_type", "") or "").strip()
        t_qid = str(r.get("tail_qid", "") or "").strip()
        t_kind = str(r.get("tail_kind", "ENTITY") or "ENTITY").strip()
        t_label = str(r.get("tail_label", "") or "").strip()
        t_feat = str(r.get("tail_features", r.get("tail_feature", "")) or "").strip()
        note = str(r.get("graph_note", r.get("degisiklik_notu", r.get("KG yapısı", ""))) or "").strip()
        h_extra = str(r.get("head_extra_type", "") or "").strip()
        t_extra = str(r.get("tail_extra_type", "") or "").strip()

        if h not in nodes_map:
            col = _pick_color(h_kind, h_type)
            nodes_map[h] = {
                "id": h,
                "label": h,
                "role": "Head",
                "entity_type": h_type or "Varlık",
                "extra_type": h_extra,
                "qid": h_qid,
                "kind": h_kind,
                "wikidata_label": "",
                "base_color": col,
                "degree": 0,
            }
        if t not in nodes_map:
            col = _pick_color(t_kind, t_type)
            nodes_map[t] = {
                "id": t,
                "label": t,
                "role": "Tail",
                "entity_type": t_type or "Hedef",
                "extra_type": t_extra,
                "qid": t_qid,
                "kind": t_kind,
                "wikidata_label": t_label,
                "base_color": col,
                "degree": 0,
            }

        nodes_map[h]["degree"] += 1
        nodes_map[t]["degree"] += 1

        # Longer Turkish relation labels automatically get slightly longer spring length
        edge_len = max(230, min(360, 175 + len(rel) * 6))
        edges_list.append(
            {
                "id": f"e_{idx}_{len(edges_list)}",
                "from": h,
                "to": t,
                "label": rel,
                "length": edge_len,
                "tail_feature": t_feat,
                "note": note,
            }
        )

    vis_nodes = []
    for n in nodes_map.values():
        is_center = bool(center_node and n["id"] == center_node)
        is_hub = n["degree"] >= 3 or is_center
        vis_nodes.append(
            {
                "id": n["id"],
                "label": n["label"],
                "shape": "box" if is_hub else "dot",
                "size": 16 if not is_hub else 22,
                "margin": {"top": 8, "bottom": 8, "left": 12, "right": 12} if is_hub else 6,
                "borderWidth": 2.5,
                "borderWidthSelected": 3.5,
                "color": {
                    "background": n["base_color"],
                    "border": "#FFFFFF",
                    "highlight": {"background": n["base_color"], "border": "#D9822B"},
                    "hover": {"background": n["base_color"], "border": "#D9822B"},
                },
                "font": {
                    "color": "#FFFFFF" if is_hub else "#0F172A",
                    "size": 14 if is_hub else 13,
                    "face": "Segoe UI, Inter, sans-serif",
                    "bold": is_hub,
                    "background": "none" if is_hub else "rgba(253,251,247,0.88)",
                },
                "shadow": {"enabled": True, "color": "rgba(18,60,105,0.14)", "size": 7, "x": 0, "y": 2},
                "meta": {
                    "entity_type": n["entity_type"],
                    "extra_type": n.get("extra_type", ""),
                    "qid": n["qid"],
                    "kind": n["kind"],
                    "wikidata_label": n["wikidata_label"],
                    "degree": n["degree"],
                },
            }
        )

    payload = json.dumps(
        {"nodes": vis_nodes, "edges": edges_list},
        ensure_ascii=False,
    )

    return f"""
<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8" />
<script src="https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js"
        onerror="this.onerror=null;this.src='https://cdn.jsdelivr.net/npm/vis-network@9.1.9/standalone/umd/vis-network.min.js';"></script>
<style>
  * {{ box-sizing: border-box; font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; }}
  body {{ margin: 0; background: #FDFBF7; overflow: hidden; }}
  .wrap {{
    position: relative;
    width: 100%;
    height: {height}px;
    border: 1px solid #DDD6C7;
    border-radius: 12px;
    background: radial-gradient(circle at 30% 25%, #FFFFFF 0%, #F7F4EC 100%);
    overflow: hidden;
  }}
  #kg-network {{
    width: 100%;
    height: 100%;
  }}
  .toolbar {{
    position: absolute; top: 10px; right: 12px; z-index: 20;
    display: flex; gap: 6px;
  }}
  .btn {{
    background: rgba(255,255,255,0.96); border: 1px solid #CBD5E1; color: #123C69;
    padding: 5px 10px; border-radius: 7px; font-size: 12px; font-weight: 600;
    cursor: pointer; box-shadow: 0 1px 3px rgba(0,0,0,0.06);
  }}
  .btn:hover {{ background: #EEF2F7; }}
  .info-card {{
    position: absolute; top: 10px; left: 12px; z-index: 20; max-width: 310px;
    background: rgba(255,255,255,0.96); border: 1px solid #CBD5E1;
    border-left: 4px solid #123C69; border-radius: 8px; padding: 9px 12px;
    font-size: 12px; color: #1E293B; box-shadow: 0 4px 12px rgba(18,60,105,0.08);
  }}
  .info-title {{ font-weight: 700; color: #123C69; font-size: 13px; margin-bottom: 4px; }}
  .badge {{
    display: inline-block; background: #EDEAE2; color: #123C69;
    padding: 2px 7px; border-radius: 999px; font-size: 11px; font-weight: 600; margin-right: 4px;
  }}
  .qid-link {{ color: #D9822B; font-weight: 600; text-decoration: none; }}
  .qid-link:hover {{ text-decoration: underline; }}
  .legend {{
    position: absolute; bottom: 10px; left: 12px; z-index: 20;
    background: rgba(255,255,255,0.94); border: 1px solid #E2DDD2;
    border-radius: 8px; padding: 6px 10px; font-size: 11px; color: #334155;
    display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
  }}
  .dot {{ width: 10px; height: 10px; border-radius: 50%; display: inline-block; margin-right: 4px; vertical-align: middle; }}
</style>
</head>
<body>
<div class="wrap">
  <div id="info" class="info-card">
    <div class="info-title">Bilgi Grafiği (Vis.js)</div>
    <div style="color:#475569;">Düğümleri sürükleyebilir, yakınlaştırabilir, detaylar için bir düğüme veya ilişki okuna tıklayabilirsiniz.</div>
  </div>
  <div class="toolbar">
    <button class="btn" onclick="fitGraph()">Ekrana Sığdır</button>
    <button class="btn" id="physBtn" onclick="togglePhysics()">Fiziği Aç</button>
  </div>
  <div class="legend">
    <span><span class="dot" style="background:#123C69"></span>Coğrafya</span>
    <span><span class="dot" style="background:#2E7D6B"></span>Astronomi</span>
    <span><span class="dot" style="background:#7C3AED"></span>Kişi / Siyaset</span>
    <span><span class="dot" style="background:#0369A1"></span>Kurum / Yazılım</span>
    <span><span class="dot" style="background:#B45309"></span>Sayısal / Literal</span>
  </div>
  <div id="kg-network"></div>
</div>

<script>
const RAW = {payload};
const info = document.getElementById("info");
const container = document.getElementById("kg-network");

function initGraph() {{
  if (typeof vis === "undefined") {{
    info.innerHTML = '<div class="info-title">Kütüphane yüklenemedi</div><div>İnternet bağlantısı gerekli (vis-network CDN).</div>';
    return;
  }}

  const nodes = new vis.DataSet(RAW.nodes);
  const edges = new vis.DataSet(RAW.edges.map(e => ({{
    ...e,
    arrows: {{ to: {{ enabled: true, scaleFactor: 0.8 }} }},
    color: {{ color: "#94A3B8", highlight: "#D9822B", hover: "#123C69" }},
    width: 1.8,
    hoverWidth: 2.4,
    selectionWidth: 2.8,
    smooth: {{ enabled: true, type: "dynamic", roundness: 0.45 }},
    font: {{
      size: 12,
      color: "#1E293B",
      face: "Segoe UI, Inter, sans-serif",
      align: "horizontal",
      background: "#FFFFFF",
      strokeWidth: 0,
      vadjust: 0
    }}
  }})));

  const options = {{
    autoResize: true,
    interaction: {{
      hover: true,
      tooltipDelay: 120,
      navigationButtons: false,
      zoomView: true,
      dragView: true,
      dragNodes: true
    }},
    physics: {{
      enabled: true,
      solver: "barnesHut",
      barnesHut: {{
        gravitationalConstant: -8500,
        centralGravity: 0.16,
        springLength: 260,
        springConstant: 0.032,
        damping: 0.25,
        avoidOverlap: 1.0
      }},
      stabilization: {{
        enabled: true,
        iterations: 220,
        updateInterval: 25,
        fit: true
      }}
    }},
    layout: {{
      improvedLayout: true,
      randomSeed: 42
    }}
  }};

  const network = new vis.Network(container, {{ nodes, edges }}, options);
  let physicsOn = false;

  network.once("stabilizationIterationsDone", () => {{
    network.setOptions({{ physics: {{ enabled: false }} }});
    physicsOn = false;
    document.getElementById("physBtn").textContent = "Fiziği Aç";
    network.fit({{ animation: {{ duration: 350, easingFunction: "easeInOutQuad" }} }});
  }});

  window.fitGraph = () => {{
    network.fit({{ animation: {{ duration: 350, easingFunction: "easeInOutQuad" }} }});
  }};

  window.togglePhysics = () => {{
    physicsOn = !physicsOn;
    network.setOptions({{ physics: {{ enabled: physicsOn }} }});
    document.getElementById("physBtn").textContent = physicsOn ? "Fiziği Durdur" : "Fiziği Aç";
  }};

  network.on("click", (params) => {{
    if (params.nodes.length > 0) {{
      const n = nodes.get(params.nodes[0]);
      const m = n.meta || {{}};
      const qidHtml = (m.qid && m.qid.startsWith("Q"))
        ? `<a class="qid-link" href="https://www.wikidata.org/wiki/${{m.qid}}" target="_blank">${{m.qid}} ↗</a>`
        : `<span style="color:#64748B;">QID yok</span>`;
      const wd = m.wikidata_label ? `<div style="margin-top:3px;"><b>Wikidata Etiketi:</b> ${{m.wikidata_label}}</div>` : "";
      const ext = m.extra_type ? `<div style="margin-top:3px;color:#334155;"><b>WD / DBP Tür:</b> ${{m.extra_type}}</div>` : "";
      info.innerHTML = `
        <div class="info-title">${{n.label}}</div>
        <div style="margin-bottom:4px;">
          <span class="badge">${{m.entity_type || "Varlık"}}</span>
          <span class="badge">${{m.kind || "ENTITY"}}</span>
          ${{qidHtml}}
        </div>
        <div><b>Bağlantı Sayısı:</b> ${{m.degree || 0}} triple</div>
        ${{wd}}${{ext}}
      `;
    }} else if (params.edges.length > 0) {{
      const e = edges.get(params.edges[0]);
      const tf = e.tail_feature ? `<div style="margin-top:4px;"><b>Bağlam (tail_feature):</b> ${{e.tail_feature}}</div>` : "";
      const nt = e.note ? `<div style="margin-top:4px;color:#475569;"><b>Not / Durum:</b> ${{e.note}}</div>` : "";
      info.innerHTML = `
        <div class="info-title">İlişki (Triple)</div>
        <div><b>${{e.from}}</b> → <span class="badge">${{e.label}}</span> → <b>${{e.to}}</b></div>
        ${{tf}}${{nt}}
      `;
    }}
  }});
}}

if (document.readyState === "complete") {{
  initGraph();
}} else {{
  window.addEventListener("load", initGraph);
}}
</script>
</body>
</html>
"""
