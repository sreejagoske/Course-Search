# Search quality reflection: top-5 results per mode

## E1 (exact terms): two-phase locking

| Rank | Keyword (ts_rank_cd) | Exact cosine (distance) | HNSW cosine (distance) |
|---|---|---|---|
| 1 | Concurrency Control and Locking #2 (0.1) | Concurrency Control and Locking #2 (0.3694) | Concurrency Control and Locking #2 (0.3694) |
| 2 | – | Concurrency Control and Locking #3 (0.5963) | Concurrency Control and Locking #3 (0.5963) |
| 3 | – | Concurrency Control and Locking #1 (0.6465) | Concurrency Control and Locking #1 (0.6465) |
| 4 | – | Concurrency Control and Locking #4 (0.6948) | Concurrency Control and Locking #4 (0.6948) |
| 5 | – | Transactions and ACID #3 (0.7494) | Transactions and ACID #3 (0.7494) |

HNSW vs exact overlap: 5/5 at k=5, 10/10 at k=10. Sensitivity (k=10): {'ef=10': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=40 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=10 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}}

## E2 (exact terms): Boyce-Codd normal form

| Rank | Keyword (ts_rank_cd) | Exact cosine (distance) | HNSW cosine (distance) |
|---|---|---|---|
| 1 | – | Reducing E-R Diagrams to Relational Schemas #5 (0.7387) | Reducing E-R Diagrams to Relational Schemas #5 (0.7387) |
| 2 | – | The Relational Model and Keys #3 (0.7485) | The Relational Model and Keys #3 (0.7485) |
| 3 | – | BCNF and Third Normal Form #3 (0.7703) | BCNF and Third Normal Form #3 (0.7703) |
| 4 | – | Depth-First Search #5 (0.7737) | Depth-First Search #5 (0.7737) |
| 5 | – | SQL Basics: SELECT, WHERE and ORDER BY #5 (0.7905) | SQL Basics: SELECT, WHERE and ORDER BY #5 (0.7905) |

HNSW vs exact overlap: 5/5 at k=5, 10/10 at k=10. Sensitivity (k=10): {'ef=10': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=40 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=10 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}}

## E3 (exact terms): Dijkstra's algorithm with a binary heap

| Rank | Keyword (ts_rank_cd) | Exact cosine (distance) | HNSW cosine (distance) |
|---|---|---|---|
| 1 | Shortest Paths: Dijkstra and Bellman-Ford #3 (0.0027) | Shortest Paths: Dijkstra and Bellman-Ford #3 (0.3155) | Shortest Paths: Dijkstra and Bellman-Ford #3 (0.3155) |
| 2 | – | Heaps and Heapsort #5 (0.3664) | Heaps and Heapsort #5 (0.3664) |
| 3 | – | Heaps and Heapsort #1 (0.4886) | Heaps and Heapsort #1 (0.4886) |
| 4 | – | Minimum Spanning Trees #4 (0.5079) | Minimum Spanning Trees #4 (0.5079) |
| 5 | – | Heaps and Heapsort #4 (0.5213) | Heaps and Heapsort #4 (0.5213) |

HNSW vs exact overlap: 5/5 at k=5, 10/10 at k=10. Sensitivity (k=10): {'ef=10': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=40 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=10 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}}

## P1 (paraphrase): How can several users update data without interfering with one another?

| Rank | Keyword (ts_rank_cd) | Exact cosine (distance) | HNSW cosine (distance) |
|---|---|---|---|
| 1 | – | Concurrency Control and Locking #3 (0.5866) | Concurrency Control and Locking #3 (0.5866) |
| 2 | – | Views and Integrity Constraints #2 (0.6304) | Views and Integrity Constraints #2 (0.6304) |
| 3 | – | Recovery and Write-Ahead Logging #2 (0.6414) | Recovery and Write-Ahead Logging #2 (0.6414) |
| 4 | – | Functional Dependencies #2 (0.6747) | Functional Dependencies #2 (0.6747) |
| 5 | – | Concurrency Control and Locking #1 (0.69) | Concurrency Control and Locking #1 (0.69) |

HNSW vs exact overlap: 5/5 at k=5, 10/10 at k=10. Sensitivity (k=10): {'ef=10': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=40 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=10 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}}

## P2 (paraphrase): How do I avoid storing the same fact in two places in my tables?

| Rank | Keyword (ts_rank_cd) | Exact cosine (distance) | HNSW cosine (distance) |
|---|---|---|---|
| 1 | – | Functional Dependencies #2 (0.4761) | Functional Dependencies #2 (0.4761) |
| 2 | – | SQL Joins #4 (0.624) | SQL Joins #4 (0.624) |
| 3 | – | SQL Joins #2 (0.628) | SQL Joins #2 (0.628) |
| 4 | – | SQL Joins #3 (0.7094) | SQL Joins #3 (0.7094) |
| 5 | – | Reducing E-R Diagrams to Relational Schemas #1 (0.7193) | Reducing E-R Diagrams to Relational Schemas #1 (0.7193) |

HNSW vs exact overlap: 5/5 at k=5, 10/10 at k=10. Sensitivity (k=10): {'ef=10': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=40 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=10 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}}

## P3 (paraphrase): What makes a lookup by key fast without reading the whole table?

| Rank | Keyword (ts_rank_cd) | Exact cosine (distance) | HNSW cosine (distance) |
|---|---|---|---|
| 1 | – | B+-Tree Indexes #1 (0.3466) | B+-Tree Indexes #1 (0.3466) |
| 2 | – | Vector Search with pgvector #4 (0.4212) | Vector Search with pgvector #4 (0.4212) |
| 3 | – | Query Processing and Join Algorithms #3 (0.4634) | Query Processing and Join Algorithms #3 (0.4634) |
| 4 | – | Hash Indexes and Choosing Indexes #3 (0.4975) | Hash Indexes and Choosing Indexes #3 (0.4975) |
| 5 | – | Hash Indexes and Choosing Indexes #1 (0.5227) | Hash Indexes and Choosing Indexes #1 (0.5227) |

HNSW vs exact overlap: 5/5 at k=5, 10/10 at k=10. Sensitivity (k=10): {'ef=10': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=40 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=10 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}}

## P4 (paraphrase): How do you break a big problem into overlapping smaller ones and reuse the answers?

| Rank | Keyword (ts_rank_cd) | Exact cosine (distance) | HNSW cosine (distance) |
|---|---|---|---|
| 1 | – | Dynamic Programming: Rod Cutting #1 (0.593) | Dynamic Programming: Rod Cutting #1 (0.593) |
| 2 | – | Recurrences and the Master Theorem #1 (0.6616) | Recurrences and the Master Theorem #1 (0.6616) |
| 3 | – | Greedy Algorithms and Activity Selection #2 (0.6928) | Greedy Algorithms and Activity Selection #2 (0.6928) |
| 4 | – | Merge Sort #2 (0.7149) | Merge Sort #2 (0.7149) |
| 5 | – | Dynamic Programming: Rod Cutting #4 (0.7544) | Dynamic Programming: Rod Cutting #4 (0.7544) |

HNSW vs exact overlap: 5/5 at k=5, 10/10 at k=10. Sensitivity (k=10): {'ef=10': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=40 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=10 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}}

## P5 (paraphrase): What happens to committed work if the server crashes?

| Rank | Keyword (ts_rank_cd) | Exact cosine (distance) | HNSW cosine (distance) |
|---|---|---|---|
| 1 | – | Recovery and Write-Ahead Logging #1 (0.4941) | Recovery and Write-Ahead Logging #1 (0.4941) |
| 2 | – | Recovery and Write-Ahead Logging #2 (0.4976) | Recovery and Write-Ahead Logging #2 (0.4976) |
| 3 | – | Recovery and Write-Ahead Logging #3 (0.5074) | Recovery and Write-Ahead Logging #3 (0.5074) |
| 4 | – | Transactions and ACID #1 (0.5592) | Transactions and ACID #1 (0.5592) |
| 5 | – | Concurrency Control and Locking #4 (0.5911) | Concurrency Control and Locking #4 (0.5911) |

HNSW vs exact overlap: 5/5 at k=5, 10/10 at k=10. Sensitivity (k=10): {'ef=10': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=40 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=10 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}}

## F1 (filtered): order of tasks that depend on each other · course CS-GY 6033 · topic graphs

| Rank | Keyword (ts_rank_cd) | Exact cosine (distance) | HNSW cosine (distance) |
|---|---|---|---|
| 1 | – | Topological Sort and Strongly Connected Components #1 (0.7299) | Topological Sort and Strongly Connected Components #1 (0.7299) |
| 2 | – | Topological Sort and Strongly Connected Components #2 (0.7337) | Topological Sort and Strongly Connected Components #2 (0.7337) |
| 3 | – | Minimum Spanning Trees #3 (0.7634) | Minimum Spanning Trees #3 (0.7634) |
| 4 | – | Topological Sort and Strongly Connected Components #4 (0.7727) | Topological Sort and Strongly Connected Components #4 (0.7727) |
| 5 | – | Shortest Paths: Dijkstra and Bellman-Ford #5 (0.7927) | Shortest Paths: Dijkstra and Bellman-Ford #5 (0.7927) |

HNSW vs exact overlap: 5/5 at k=5, 10/10 at k=10. Sensitivity (k=10): {'ef=10': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=40 no-iter': {'returned': 8, 'overlap': 8, 'exact': 10}, 'ef=10 no-iter': {'returned': 2, 'overlap': 2, 'exact': 10}}

## F2 (filtered): choosing the best way to run a query · course CS-GY 6083 · topic query-processing

| Rank | Keyword (ts_rank_cd) | Exact cosine (distance) | HNSW cosine (distance) |
|---|---|---|---|
| 1 | – | Query Processing and Join Algorithms #1 (0.5428) | Query Processing and Join Algorithms #1 (0.5428) |
| 2 | – | Query Processing and Join Algorithms #2 (0.7059) | Query Processing and Join Algorithms #2 (0.7059) |
| 3 | – | Vector Search with pgvector #4 (0.7474) | Vector Search with pgvector #4 (0.7474) |
| 4 | – | Query Processing and Join Algorithms #3 (0.761) | Query Processing and Join Algorithms #3 (0.761) |
| 5 | – | Query Processing and Join Algorithms #4 (0.7973) | Query Processing and Join Algorithms #4 (0.7973) |

HNSW vs exact overlap: 5/5 at k=5, 10/10 at k=10. Sensitivity (k=10): {'ef=10': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=40 no-iter': {'returned': 10, 'overlap': 10, 'exact': 10}, 'ef=10 no-iter': {'returned': 2, 'overlap': 2, 'exact': 10}}
