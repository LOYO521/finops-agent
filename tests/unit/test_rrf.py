"""RRF 融合：多路召回按名次融合，chunk_id 去重累加。"""

from finops.rag.graph_retriever import RRF_K, _rrf, fuse_rrf


def _hit(chunk_id, graph=False, source="doc"):
    return {"chunk_id": chunk_id, "graph": graph, "source": source, "text": chunk_id}


class TestRrfScore:
    def test_rank_one_is_largest(self):
        assert _rrf(1) == 1.0 / (RRF_K + 1)

    def test_score_decreases_with_rank(self):
        assert _rrf(1) > _rrf(2) > _rrf(10)


class TestFuseRrf:
    def test_hit_in_both_routes_beats_single_route(self):
        vector = [_hit("a"), _hit("b")]
        graph = [_hit("b", graph=True), _hit("c", graph=True)]
        fused = fuse_rrf(vector, graph, top_k=3)

        # b 同时出现在两路（rank2 + rank1），分数应高于只在向量路 rank1 的 a
        assert fused[0]["chunk_id"] == "b"
        assert set(fused[0]["_routes"]) == {"vector", "graph"}

    def test_top_k_truncates(self):
        vector = [_hit(f"c{i}") for i in range(10)]
        assert len(fuse_rrf(vector, top_k=3)) == 3

    def test_scores_are_monotonic_and_ranked(self):
        vector = [_hit("a"), _hit("b"), _hit("c")]
        fused = fuse_rrf(vector, top_k=3)
        assert [h["rrf_rank"] for h in fused] == [1, 2, 3]
        scores = [h["rrf_score"] for h in fused]
        assert scores == sorted(scores, reverse=True)

    def test_empty_routes_return_empty(self):
        assert fuse_rrf(top_k=5) == []

    def test_missing_chunk_id_is_preserved_not_dropped(self):
        # 未带 chunk_id 的条目仍会被保留，只是 payload 里没有该键
        fused = fuse_rrf([{"source": "x"}], top_k=1)
        assert len(fused) == 1
        assert fused[0]["source"] == "x"
        assert "chunk_id" not in fused[0]

    def test_route_tagging_marks_source(self):
        fused = fuse_rrf([_hit("a", graph=True)], top_k=1)
        assert fused[0]["_routes"] == ["graph"]
