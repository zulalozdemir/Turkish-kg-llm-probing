# COMP 491 · Turkish KG Probing Demo — User Guide

This guide explains what each page of the demo application does and how to use it, for example during a presentation. For installation and the project background, see [README.md](README.md).

---

## 1. Starting the app and the sidebar

### Starting the app
- Double-click `run_app.bat` (Windows), **or** run this in a terminal inside the project folder:
  ```bash
  python -m streamlit run app.py
  ```
- The app opens in the browser at **http://localhost:8501**. The current page is stored in the URL (`?page=...`), so a browser refresh stays on the same page.

### Sidebar
| Item | What it does |
|---|---|
| **Explore** | Switches between the five pages: `Replay Lab`, `Results Dashboard`, `Live Probing Studio`, `Dataset & Graph Explorer` and `Saved Runs`. |
| **API Key** | Your OpenRouter API key, needed only for *Run live* in the Live Probing Studio. It is kept in server memory only, so it survives a page refresh until the app is stopped. It is never written to a file or to the URL. Leave it empty to use everything else, including *Quick demo*. |

---

## 2. Replay Lab

Shows the **real recorded answers** of the six models. No API key or internet connection is needed.

- Choose a condition (baseline, Wikidata subject type, DBpedia subject type), then pick one of the featured example triples or any of the 222 triples, and a prompting method (cloze, direct question, triple completion).
- The page shows the exact prompt that was sent, and two tabs: **Model Top-5 Answers** (the five ranked answers of every model, marked correct or wrong) and **Common Answers (Model Comparison)** (answers that several models gave).

## 3. Results Dashboard

Charts of the saved experiment (no API key needed).

- Top-1 and Top-5 (and MRR) per model, for the baseline and for the prompt styles tested on the 34 triples that carry a detail.
- The effect of adding the subject's Wikidata or DBpedia type, with the repeated baseline run as a noise reference.
- A table of the recorded results that can be filtered by model, condition and method. You can also upload a result file (`.xlsx`) to inspect it.

---

## 4. Live Probing Studio

An interactive page for running your own probes. When you change the model, source or method controls, the prompt preview updates immediately; after a run, charts, difference indicators (`▲ / ▼`) and the list of wrong answers appear.

### A. Data and model selection
| Control | What it does | How to use it |
|---|---|---|
| **Source** | Chooses where the triples come from. | • **Custom Triple:** type your own head, relation, expected answer and optional context.<br>• **Demo Examples:** selected examples from `data/demo_examples.json`.<br>• **Main Dataset:** the 222 triples of the current workbook.<br>• **WD/DBP Relations:** query with Wikidata or DBpedia relations.<br>• **WD/DBP Types:** query with Wikidata or DBpedia entity types.<br>• **Verified KG:** the earlier 116-triple data set. |
| **Complexity** | Active only for *Demo Examples*; filters the examples by difficulty. | `Low` (basic capitals and locations), `Medium`, `High` (ambiguous cases or cases that need specialist knowledge) or `All`. |
| **Model(s)** and **Custom model ID** | Select one or more LLMs to query. | Pick models from the list or type any OpenRouter model ID. With several models, the same question is compared side by side. |
| **Example triples** | Which triples of the chosen source are run. | Keep 3–5 selected for speed during a presentation. |

### B. Method and advisor switches
| Switch | What it does |
|---|---|
| **Prompt generator: Human Prompt** | Uses the hand-written Turkish templates: `Direct QA`, `Cloze ([MASK])` or `Triple completion`. |
| **Prompt generator: LLM Advisor** | The model first writes its own Turkish question from the triple (without leaking the answer); that question is then sent to the target model. |
| **Wikidata Advisor** | Adds information from Wikidata to the prompt: `+ Definition` (the relation's Wikidata description), `Type hint` (the subject's type) and `+ Context` (the `tail_features` information, written so that the answer is not revealed). |
| **Remove relation (ablation)** | Removes the relation name from the prompt completely, to show how much the relation information contributes to the model's success. |
| **Top-5 candidate mode** | Asks the model for its five most likely answers instead of one. A correct answer inside the first five still counts as a Top-K hit. |
| **Thinking off** | For reasoning models such as DeepSeek, turns off the thinking output so it does not use up the token limit. |
| **Active strategy tag** | Shows a short summary of all switches that are on, for example `Direct QA · WD+Def+Type+Ctx · Top-5`. The tag is used as the column name in the run-history chart. |

### C. Prompt preview and run buttons
- **Prompt preview:** shows the prompt generated for the first selected triple; it updates as you change the switches. **Edit prompt manually** lets you change the text before running.
- **Run live (OpenRouter):** makes real OpenRouter calls using the API key in the sidebar.
- **Quick demo (simulated, no API):** shows the whole flow with the sample answers in `data/demo_examples.json`, with no API key. Use it if the internet connection fails during a presentation.
- **Reset run history:** clears earlier runs and the run-comparison chart.

### D. Live results
1. **KPI strip with `▲ / ▼` indicators:** exact match, contains / Top-K, correct / total, wrong / unmatched and average time. From the second run on, the change compared with the previous run is shown automatically.
2. **Charts:** the score per model for a single run, a `#1 → #2 → #3` run comparison for two or more runs, and a donut chart of the answer distribution.
3. **Tabs (`Wrong`, `Correct`, `All`):**
   - Each row in `Wrong` has three action buttons: **reverse direction** (`Tail + Relation → Head`), **yes / no** (fact verification) and **LLM Advisor** (ask again with the advisor).
   - The `All` tab lets you download the results as **JSONL** or as an **Excel report**.

---

## 5. Dataset & Graph Explorer

- **Choose a data source:** the three sheets of the current workbook — Main Dataset (222), WD/DBP Relations (222, relation mapping and verification statistics) and Entity Types (222) — plus the corrected KG v3 (530 triples), the verified KG (116), the raw pool (3,582) or an uploaded `.xlsx` / `.csv` file.
- **Charts:** key figures and three Altair charts that depend on the chosen source (relation and type distributions, Wikidata/DBpedia comparisons).
- **Knowledge graph (vis.js):** filter by entity, relation or the 25 most connected nodes; drag nodes, zoom, fit to screen, switch the physics on or off, and click a node to see its Wikidata QID / WD-DBP detail card.
- **Source data table and Before → After table:** a searchable table of the selected sheet and the differences between the raw KG and the corrected KG v3.

## 6. Saved Runs

- **Upload a new model result or error analysis:** adds your teammates' `.xlsx` or `.jsonl` result files to the comparison immediately.
- **Charts:** `Model × Method` (`Exact %` / `Contains %`), the error distribution (codes `0 / A / B / C`), a relation heatmap and an `Errors & row filter` table filtered by error code or relation.

---

## 7. Suggested 4-minute live demo

1. **Replay Lab (60 s):** open a triple such as *iPod Shuffle · üreticisi* and show the prompt and the answers of all six models. Then show a triple where only some models are correct.
2. **Results Dashboard (60 s):** show the model differences and the small effect of the subject type compared with the repeated-baseline noise.
3. **Live Probing Studio (90 s):** run `Direct QA` on a few triples (or *Quick demo*), then switch on `Wikidata Advisor` and run again to see the `▲` indicator and the `#1 → #2` chart.
4. **Wrong answers (30 s):** in the `Wrong` tab, use *reverse direction* or *yes / no* to show the difference between a missing fact and a retrieval failure.

---

## 8. Adding your own demo examples

Open `data/demo_examples.json` and add new examples using the same JSON schema. The `complexity` value must be `"Low"`, `"Medium"` or `"High"`.
