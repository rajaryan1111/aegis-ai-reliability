from uuid import UUID

from aegis.retrieval import lexical
from research.experiments.scifact.study import bm25, measures


def test_sparse_index_matches_native_and_tied_id_order():
    docs = [(7, "worker pool"), (1, "worker pool"), (5, "worker retry retry")]
    native = [{"passage_id": UUID(int=k), "body": s} for k, s in docs]
    for q in ("pool", "worker retry", "unseen"):
        assert bm25(docs)(q) == [k.int for k in lexical(native, q)]
    assert measures([2, 1, 3], {1, 3})["mrr5"] == 0.5
    assert measures([2, 1, 3], {1, 3})["recall5"] == 1
    assert measures([2, 1, 3], {1, 3})["recall1"] == 0
