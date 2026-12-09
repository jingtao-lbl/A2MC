# DVM-DOS-TEM knowledge graph, as HTML

A self-contained interactive view of the DVM-DOS-TEM knowledge graph that A2MC's reasoning layer queries. The page embeds its data and loads d3 7.9.0 from jsdelivr, so it opens in any browser; on a cluster, copy it down and open it locally.

| page | what it shows |
|---|---|
| `dvmdostem-a0d37bcb_knowledge_graph.html` | every node of the profile `dvmdostem-a0d37bcb` that has at least one edge: all 198 parameter labels of the model's eight parameter files, 33 mechanisms, 114 outputs and 8 categories (categories hidden by default, since they are hubs), with all 2,339 edges. Search a name, toggle node types, double-click a node to focus on its two-hop neighbourhood, or use the buttons that focus on the calibration outputs. |

The other 17 nodes of the graph have no edge and are not drawn: output variables no parameter can reach, namely the driving inputs and identifiers the model writes back out, and eight variables the model writes without ever computing. Each has a seed entry that says which and why. They are counted on the page.

A case can render a second page, `<profile>_tested_parameters.html`, showing the parameters it tests, the mechanisms they control and the outputs reachable from them, with a coverage table. That page belongs to the case, so it is written into the case's own folder, not here.

## It is generated

```bash
# the model-level page, here
python tools/render_kg_html.py --profile dvmdostem-a0d37bcb \
    --targets INGPP INNPP NPP VEGC VEGNSTR SHLWC DEEPC MINEC ORGN AVLN

# a case's tested-parameter page, into that case's folder
python tools/render_kg_html.py --profile dvmdostem-a0d37bcb \
    --param-list use_cases/<Model>_<Case>/parameters/<param_list>.csv \
    --case <Model>_<Case> --targets <its scored outputs> \
    --out-dir use_cases/<Model>_<Case>/reports/<stem>
```

The targets named above are the output variables the developers' calibration targets use. Regenerate the page after any rebuild of the graph (`scripts/build_dvmdostem_rag.py`): `tools/check_kg_html_current.py` compares the page's embedded nodes and edges with the graph, and pre-commit 35 refuses a commit that stages a graph and a page that disagree.

## What the graph does and does not hold

The curated layer behind the mechanisms and their edges is `models/dvmdostem/curated_seed.yaml`, version 0.3: an AI draft with an entry for every label of the eight parameter files and every variable of the output table, not reviewed by the model's developers. A parameter the model reads and never uses is marked inert and has no edge to a mechanism or an output. An edge states a relation read from the source, not a measured sensitivity.
