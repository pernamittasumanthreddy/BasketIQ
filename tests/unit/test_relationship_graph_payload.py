from basket_analysis.services import build_product_relationship_graph


def test_relationship_graph_handles_none_run():
    graph = build_product_relationship_graph(None)
    assert graph == {"nodes": [], "edges": [], "related_products": [], "category_pairs": []}
