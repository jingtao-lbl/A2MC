# PFLOTRAN knowledge graph, as HTML

A self-contained interactive view of the PFLOTRAN knowledge graph that A2MC's reasoning layer queries. The page embeds its data and loads d3 7.9.0 from jsdelivr, so it opens in any browser; on a cluster, copy it down and open it locally.

| page | what it shows |
|---|---|
| `pflotran-157a26f7_knowledge_graph.html` | every node of the profile `pflotran-157a26f7` that has at least one edge: 27 parameters, 10 mechanisms, 21 outputs and 8 categories (categories hidden by default, since they are hubs), with all 216 edges. Search a name, toggle node types, or double-click a node to focus on its two-hop neighbourhood. |

The other 312 nodes of the graph have no edge and are not drawn: registered names no curated relation reaches. They are counted on the page.

A case can render a second page, `<profile>_tested_parameters.html`, showing the parameters it tests and the mechanisms and outputs reachable from them. That page belongs to the case, so it is written into the case's own folder, not here.

## It is generated

```bash
python tools/render_kg_html.py --profile pflotran-157a26f7
```

No calibration outputs are named for the page's focus buttons; add `--targets <output names>` to give it some. Regenerate the page after any rebuild of the graph (`scripts/build_pflotran_rag.py`): `tools/check_kg_html_current.py` compares the page's embedded nodes and edges with the graph, and pre-commit 35 refuses a commit that stages a graph and a page that disagree.
