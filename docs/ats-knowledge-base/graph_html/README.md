# ATS knowledge graph, as HTML

A self-contained interactive view of the ATS knowledge graph that A2MC's reasoning layer queries. The page embeds its data and loads d3 7.9.0 from jsdelivr, so it opens in any browser; on a cluster, copy it down and open it locally.

| page | what it shows |
|---|---|
| `ats-88356cde_knowledge_graph.html` | every node of the profile `ats-88356cde` that has at least one edge: all 93 parameters the example deck sets, 22 mechanisms, 34 outputs and 16 categories (categories hidden by default, since they are hubs), with all 771 edges. Each parameter node carries its `role` (calibratable, model constant, structural, numerical, initial or boundary condition, run control), so the solver and run settings can be told apart from the physics. Each parameter links to the fields it reaches directly (the edge's `driver_kind` is `direct`) and the storage and flow outputs it reaches through its process's state (`indirect`), and to the parameters it acts with in one formula (`depends_on`); the rule is in the curated seed's header. A parameter is one node however many regions set it: van Genuchten n is one node, and its four deck addresses, one per soil layer, are listed on it with their regions and default values (curated seed v0.3). Search a name, toggle node types, double-click a node to focus on its two-hop neighbourhood, or use the buttons to focus on a calibration target: outlet discharge (`surface-water_flux`), total evapotranspiration and snow water content. |

The other 209 nodes of the graph have no edge and are not drawn: the registry's output fields no curated relation reaches. They are counted on the page.

A case can render a second page, `<profile>_tested_parameters.html`, showing the parameters it tests and the mechanisms and outputs reachable from them. That page belongs to the case, so it is written into the case's own folder, not here.

## It is generated

```bash
python tools/render_kg_html.py --profile ats-88356cde \
    --targets surface-water_flux surface-total_evapotranspiration snow-water_content
```

Regenerate it after any rebuild of the graph (`scripts/build_ats_rag.py`): `tools/check_kg_html_current.py` compares the page's embedded nodes and edges with the graph, and pre-commit 35 refuses a commit that stages a graph and a page that disagree.
