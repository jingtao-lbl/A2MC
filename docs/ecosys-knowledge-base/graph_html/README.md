# ecosys knowledge graph, as HTML

A self-contained interactive view of the ecosys knowledge graph that A2MC's reasoning layer queries. The page embeds its data and loads d3 7.9.0 from jsdelivr, so it opens in any browser; on a cluster, copy it down and open it locally.

| page | what it shows |
|---|---|
| `ecosys-8e15619_knowledge_graph.html` | every node of the profile `ecosys-8e15619` that has at least one edge: all 215 fields of the plant-type, soil, site and topography files, 73 mechanisms, 519 output columns and 4 categories (categories hidden by default, since they are hubs), with all 18,853 edges. Search a name, toggle node types, double-click a node to focus on its two-hop neighbourhood, or use the buttons that focus on the outputs the Kougarok reproduction compares: shoot, leaf and root carbon, leaf area, gross and net primary production, the active layer and the water table. |

The other 21 nodes of the graph have no edge and are not drawn: output columns of the registry that the curated seed v0.1 does not describe. They are the ecosystem sums of plant quantities on the soil carbon tape (`ECO_GPP`, `ECO_NPP`, `ECO_LAI`, `ECO_RA` and the three harvest sums), the weather written back out (`PREC`, `PRECN`, `RADN`, `TMAX_AIR`, `TMIN_AIR`, `WIND`), the fertilizer and amendment records (`FERTZR_N`, `FERTZR_P`, `AMENDED_C`), the net nutrient exchange with plants (`NET_PL_EXCH_N`, `NET_PL_EXCH_P`), `H2_FLUX`, `STG_DEAD` and the erosion code's `SEDIMENT`. They are counted on the page; a target on an ecosystem sum needs the seed's next version.

The page is larger than the other models' (about 2.5 MB) because the seed draws an output's indirect drivers as edges, and many soil columns are reached by most soil and site fields.

A case can render a second page, `<profile>_tested_parameters.html`, showing the parameters it tests, the mechanisms they control and the outputs reachable from them, with a coverage table. That page belongs to the case, so it is written into the case's own folder, not here.

## It is generated

```bash
# the model-level page, here
python tools/render_kg_html.py --profile ecosys-8e15619 \
    --targets SHOOT_C LEAF_C ROOT_C LAI GPP NPP ACTV_LYR WTR_TBL \
    --out-dir docs/ecosys-knowledge-base/graph_html

# a case's tested-parameter page, into that case's folder
python tools/render_kg_html.py --profile ecosys-8e15619 \
    --param-list use_cases/<Model>_<Case>/parameters/<param_list>.csv \
    --case <Model>_<Case> --targets <its scored outputs> \
    --out-dir use_cases/<Model>_<Case>/reports/<stem>
```

Regenerate the page after any rebuild of the graph (`scripts/build_ecosys_rag.py`): `tools/check_kg_html_current.py` compares the page's embedded nodes and edges with the graph, and pre-commit 35 refuses a commit that stages a graph and a page that disagree.

## What the graph does and does not hold

It holds what `models/ecosys/curated_seed.yaml` (v0.1, an AI draft not reviewed by the PI or the model's developers) says about each field, mechanism and output, each claim pointing at a line of the source at commit `8e15619`. It does not hold values: a field's value is in the case's input files, and the field map (`docs/ecosys-knowledge-base/ecosys_input_fields_8e15619.yaml`) says where each one is read. An ecosys output column can be written on several tapes (a daily stock and its hourly rate, a soil and a plant quantity under one name); its node is one, and records every tape.
