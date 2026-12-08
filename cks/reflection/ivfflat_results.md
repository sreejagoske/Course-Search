# IVFFlat vs HNSW vs exact (155 passages, k = 10, 10 queries)

HNSW (m = 16, ef_construction = 64): build 23.2 ms, size 320 kB.  
IVFFlat (lists = 12): build 13.1 ms, size 320 kB.

| Configuration | Plan used | Mean overlap@10 | Worst query | Fewest rows | Short queries | Median ms | p95 ms |
|---|---|---|---|---|---|---|---|
| exact (seq scan) | seq scan | 1.000 | 1.0 | 10 | 0 | 1.580 | 1.820 |
| HNSW ef_search=10, iterative=off | hnsw | 0.840 | 0.2 | 2 | 2 | 1.016 | 1.253 |
| HNSW ef_search=10, iterative=relaxed_order | hnsw | 1.000 | 1.0 | 10 | 0 | 1.106 | 1.386 |
| HNSW ef_search=40, iterative=off | hnsw | 0.980 | 0.8 | 8 | 1 | 1.597 | 2.208 |
| HNSW ef_search=40, iterative=relaxed_order | hnsw | 1.000 | 1.0 | 10 | 0 | 1.678 | 2.300 |
| HNSW ef_search=100, iterative=off | hnsw | 1.000 | 1.0 | 10 | 0 | 1.739 | 2.272 |
| HNSW ef_search=100, iterative=relaxed_order | hnsw | 1.000 | 1.0 | 10 | 0 | 1.317 | 2.046 |
| IVFFlat probes=1, iterative=off | ivfflat | 0.550 | 0.0 | 0 | 3 | 0.962 | 1.344 |
| IVFFlat probes=1, iterative=relaxed_order | ivfflat | 0.680 | 0.1 | 10 | 0 | 1.228 | 1.471 |
| IVFFlat probes=3, iterative=off | ivfflat | 0.800 | 0.0 | 1 | 1 | 1.009 | 1.289 |
| IVFFlat probes=3, iterative=relaxed_order | ivfflat | 0.890 | 0.6 | 10 | 0 | 1.132 | 1.330 |
| IVFFlat probes=12, iterative=off | ivfflat | 1.000 | 1.0 | 10 | 0 | 1.275 | 1.382 |
| IVFFlat probes=12, iterative=relaxed_order | ivfflat | 1.000 | 1.0 | 10 | 0 | 1.324 | 1.608 |
