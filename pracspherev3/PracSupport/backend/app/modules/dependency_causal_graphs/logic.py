from __future__ import annotations

def build_dependency_causal_graph(*, nodes: list[dict], edges: list[dict]) -> dict:
    candidates = []
    for edge in edges:
        confidence = max(0.0, min(100.0, float(edge.get("confidence", 0.0))))
        if confidence >= 60.0:
            candidates.append({
                "source": edge.get("source"),
                "target": edge.get("target"),
                "confidence": confidence,
            })
    return {
        "nodes": nodes,
        "candidate_edges": candidates,
        "automatic_cause_assignment": False,
        "graph_is_evidence_only": True,
    }
