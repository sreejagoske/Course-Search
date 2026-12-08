"""Seed data for the Course Knowledge Search System (Part 2).
Each document's source_text is Markdown: '## Section' headings followed by paragraphs.
The loader splits it into chunks with the recursive splitter in load_data.py.
"""

MANAGERS = [
    # email, name, address(building, street, city, state, zip)
    ("maya.chen@cks.edu", "Maya Chen", ("370", "Jay Street", "Brooklyn", "NY", "11201")),
    ("daniel.ortiz@cks.edu", "Daniel Ortiz", ("6", "MetroTech Center", "Brooklyn", "NY", "11201")),
]
STUDENTS = [
    ("priya.raman@cks.edu", "Priya Raman", ("101", "Johnson Street", "Brooklyn", "NY", "11201")),
    ("lucas.meyer@cks.edu", "Lucas Meyer", ("55", "Water Street", "New York", "NY", "10041")),
    ("aisha.bello@cks.edu", "Aisha Bello", ("12", "Clinton Avenue", "Brooklyn", "NY", "11205")),
    ("kenji.watanabe@cks.edu", "Kenji Watanabe", ("240", "Lafayette Street", "New York", "NY", "10012")),
]
PHONES = {  # at least two numbers for one user
    "priya.raman@cks.edu": ["+1 212-555-0143", "+1 917-555-0178"],
    "maya.chen@cks.edu": ["+1 646-555-0102"],
    "lucas.meyer@cks.edu": ["+1 347-555-0190"],
}
SETTINGS = {  # email -> (default_mode, default_k, email_notifications); others get defaults
    "priya.raman@cks.edu": ("exact", 10, True),
    "lucas.meyer@cks.edu": ("hnsw", 5, False),
    "aisha.bello@cks.edu": ("keyword", 5, False),
}

COURSES = [
    ("CS-GY 6083", "Principles of Database Systems",
     "Relational model, SQL, database design, indexing, query processing and transactions."),
    ("CS-GY 6033", "Design and Analysis of Algorithms",
     "Asymptotic analysis, sorting, graph algorithms, greedy algorithms and dynamic programming."),
    ("CS-GY 6923", "Machine Learning",
     "Supervised and unsupervised learning. (No documents uploaded yet.)"),
]
MANAGES = [  # manager email, course code
    ("maya.chen@cks.edu", "CS-GY 6083"),
    ("maya.chen@cks.edu", "CS-GY 6923"),
    ("daniel.ortiz@cks.edu", "CS-GY 6033"),
    ("daniel.ortiz@cks.edu", "CS-GY 6083"),
]
TOPICS = ["sql", "er-modeling", "normalization", "indexing", "transactions", "query-processing",
          "asymptotic-analysis", "sorting", "graphs", "greedy", "dynamic-programming"]

# (course, uploader, title, doc_type, source_ref, topics, markdown text)
DOCUMENTS = [
# ---------------------------------------------------------------- CS-GY 6083
("CS-GY 6083", "maya.chen@cks.edu", "The Relational Model and Keys", "lecture_notes",
 "Lecture 2 notes", ["er-modeling", "normalization"], """
## Relations and tuples
A relation is a table whose rows are tuples and whose columns are attributes. Every attribute has a domain of allowed values, and the order of rows and columns carries no meaning. A relation schema lists the attribute names, while a relation instance is the set of tuples stored at one moment.

## Superkeys and candidate keys
A superkey is any set of attributes whose values identify a tuple uniquely. A candidate key is a minimal superkey: removing any attribute from it breaks uniqueness. A table can have several candidate keys, such as a student ID and an email address.

## Primary keys
The primary key is the candidate key the designer chooses to identify rows. Its attributes may not be null, and it should rarely change, which is why surrogate keys such as generated integer IDs are common. Primary key attributes are underlined in a schema diagram.

## Foreign keys
A foreign key is a set of attributes in one relation that must match the primary key of another relation. It enforces referential integrity: an enrollment cannot reference a course that does not exist. Schema diagrams draw an arrow from the referencing relation to the referenced one.

## Deletion rules
When a referenced row is deleted, the database can reject the delete, cascade it to the referencing rows, or set the foreign key to null. The right choice depends on meaning: deleting a document should delete its chunks, but deleting a course that still has documents should be blocked.
"""),
("CS-GY 6083", "maya.chen@cks.edu", "Entity-Relationship Diagrams", "slides",
 "Lecture 3 slides", ["er-modeling"], """
## Entity sets and attributes
An entity set is a collection of similar things, drawn as a rectangle with its attributes listed inside. The primary key attributes are underlined. Composite attributes are indented under their parent, multivalued attributes appear in braces, and derived attributes end with parentheses.

## Relationship sets
A relationship set, drawn as a diamond, associates entities from two or more entity sets. Attributes that describe the association itself, such as the date a student saved a document, belong to the relationship and are drawn in a dashed box.

## Mapping cardinalities
An arrow from a relationship to an entity set means each entity on the other side relates to at most one entity there. Without arrows the relationship is many-to-many. A one-to-one relationship has arrows on both sides.

## Participation constraints
A double line between an entity set and a relationship means total participation: every entity must take part in at least one relationship. Combined with an arrow, a double line means exactly one, such as every document belonging to exactly one course.

## Weak entity sets
A weak entity set has no key of its own and is identified through an owner entity set. It is drawn with a double rectangle, its identifying relationship with a double diamond, and its discriminator with a dashed underline. A document chunk numbered within its document is a weak entity.
"""),
("CS-GY 6083", "maya.chen@cks.edu", "Reducing E-R Diagrams to Relational Schemas", "lecture_notes",
 "Lecture 4 notes", ["er-modeling"], """
## Strong entity sets
Each strong entity set becomes a table with the same attributes, and its primary key carries over unchanged. Composite attributes are flattened into one column per component, so an address becomes building number, street, city, state and zip code.

## Multivalued and derived attributes
A multivalued attribute becomes a separate table containing the owner's key and the value, with both columns forming the primary key. Derived attributes are not stored; they are computed by a view or a query so that they never become stale.

## Weak entity sets
A weak entity set becomes a table whose primary key is the owner's primary key plus the discriminator. The owner key is also a foreign key, usually with cascading deletes, because a weak entity cannot exist without its owner.

## Relationship sets
A many-to-many relationship becomes its own table whose primary key combines the keys of the participating entity sets, plus any relationship attributes. A many-to-one relationship needs no table: the key of the one side is added as a foreign key column on the many side.

## Specialization
A specialization can be reduced by creating a table for the general entity and one table per subclass that holds the subclass key as both primary key and foreign key. Disjointness can be enforced by repeating a type column and including it in the foreign key.
"""),
("CS-GY 6083", "maya.chen@cks.edu", "SQL Basics: SELECT, WHERE and ORDER BY", "lecture_notes",
 "Lecture 5 notes", ["sql"], """
## The SELECT statement
A basic SQL query has the form SELECT attributes FROM relations WHERE predicate. The FROM clause forms the Cartesian product of the listed tables, WHERE filters the rows, and SELECT projects the requested columns. Unlike relational algebra, SQL keeps duplicate rows unless DISTINCT is used.

## Filtering rows
The WHERE clause combines comparisons with AND, OR and NOT. Pattern matching uses LIKE, where a percent sign matches any string and an underscore matches one character. BETWEEN tests an inclusive range of values.

## Null values
A comparison involving null evaluates to unknown, and WHERE keeps only rows whose predicate is true. Testing for missing values therefore requires IS NULL rather than an equals sign. Arithmetic with null also produces null.

## Sorting results
ORDER BY sorts the output by one or more expressions, ascending by default or descending with DESC. LIMIT returns only the first rows of the sorted result, which is how top-k queries are written in PostgreSQL.

## Renaming and aliases
The AS keyword renames a column or gives a table an alias. Aliases are required when a table is joined with itself, for example to compare an employee's salary with the salary of the same employee's manager.
"""),
("CS-GY 6083", "maya.chen@cks.edu", "SQL Joins", "lecture_notes",
 "Lecture 6 notes", ["sql"], """
## Inner joins
An inner join returns the rows that have matching values in both tables. Writing JOIN ... ON with an explicit condition makes the matching columns clear and avoids accidental matches on columns that merely share a name.

## Natural joins and USING
A natural join matches on every pair of columns with the same name, which can silently add unwanted conditions. JOIN ... USING names the shared columns explicitly and keeps one copy of each in the output.

## Outer joins
A left outer join keeps every row of the left table, filling the columns of the right table with nulls when there is no match. Right and full outer joins keep unmatched rows from the right table or from both tables.

## Counting with joins
Joining a table to two different child tables multiplies rows: each document row is repeated once per chunk and once per topic. Counting after such a join inflates totals, so it is safer to aggregate each child table first or to use COUNT(DISTINCT key).

## Self joins
A self join compares rows of the same table by giving it two aliases. It is used for questions such as finding pairs of courses offered in the same semester or prerequisites of prerequisites.
"""),
("CS-GY 6083", "daniel.ortiz@cks.edu", "Aggregation and GROUP BY", "lecture_notes",
 "Lecture 7 notes", ["sql"], """
## Aggregate functions
SQL provides COUNT, SUM, AVG, MIN and MAX to summarize a set of values. All of them ignore null values except COUNT(*), which counts rows. On an empty input COUNT returns zero and the others return null.

## Grouping rows
GROUP BY splits the rows into groups that share the same values of the grouping columns, and the aggregate functions are computed once per group. Every column in the SELECT list that is not inside an aggregate must appear in GROUP BY.

## Filtering groups with HAVING
WHERE filters individual rows before grouping, while HAVING filters whole groups after the aggregates are computed. A query that lists departments whose average salary exceeds a threshold needs HAVING because the condition uses an aggregate.

## Groups with zero rows
A group appears only if at least one row belongs to it. To report a course with no documents, start from the course table and use a left outer join or a correlated subquery so that the empty course still produces a row with a count of zero.
"""),
("CS-GY 6083", "daniel.ortiz@cks.edu", "Nested Subqueries", "reading",
 "Reading: Database System Concepts ch. 3.8", ["sql"], """
## Subqueries in WHERE
A subquery is a query nested inside another query. With IN it tests set membership, and with comparison operators followed by SOME or ALL it compares a value against every value the subquery returns.

## EXISTS and correlated subqueries
EXISTS is true when the subquery returns at least one row. A correlated subquery refers to columns of the outer query and is conceptually evaluated once per outer row, which makes it natural for questions such as whether a student has taken any course in a department.

## Expressing for-all queries
SQL has no direct for-all operator. A query such as finding students who took every biology course is written with NOT EXISTS over a set difference: there must be no biology course that the student has not taken.

## Scalar subqueries and WITH
A scalar subquery returns a single value and can appear wherever an expression is allowed. The WITH clause names a temporary result that the main query can use, which makes long queries easier to read than deeply nested subqueries.
"""),
("CS-GY 6083", "daniel.ortiz@cks.edu", "Views and Integrity Constraints", "lecture_notes",
 "Lecture 8 notes", ["sql"], """
## Views
A view is a named query that behaves like a virtual table. It hides columns users should not see and gives complex expressions a simple name. Because the view is computed when it is used, its results always reflect the current data.

## Updatable views
A view can be updated only when each of its rows corresponds to exactly one row of a single base table. Views with joins, aggregates or DISTINCT are generally not updatable, because the database cannot tell which base rows a change should affect.

## Integrity constraints
NOT NULL forbids missing values, UNIQUE forbids duplicates, and CHECK enforces a predicate on every row, such as a rating between one and five. A violated constraint makes the whole statement fail, so invalid data never reaches the table.

## Referential integrity
A foreign key constraint guarantees that each referencing value exists in the referenced table. The database checks it on every insert and update of the referencing table and on every delete or key update of the referenced table.

## Triggers
A trigger is code that the database runs automatically when a specified event occurs on a table. Triggers can enforce rules that ordinary constraints cannot express, but hidden logic is harder to debug, so many rules are better kept in constraints or application code.
"""),
("CS-GY 6083", "maya.chen@cks.edu", "Functional Dependencies", "lecture_notes",
 "Lecture 10 notes", ["normalization"], """
## What a functional dependency says
A functional dependency X -> Y holds when any two rows that agree on the attributes X also agree on Y. Keys are a special case: a superkey functionally determines every attribute of the relation.

## Redundancy and anomalies
When a table stores a fact that depends on only part of its key, the fact is repeated in many rows. This redundancy causes update anomalies, where one copy is changed and another is not, as well as insertion and deletion anomalies.

## Armstrong's axioms
Reflexivity, augmentation and transitivity are sound and complete rules for deriving dependencies. From them follow union, decomposition and pseudotransitivity, which are convenient when computing the closure of a set of attributes.

## Attribute closure
The closure of a set of attributes X contains every attribute functionally determined by X. If the closure of X contains all attributes of the relation, X is a superkey, which gives a simple algorithm for testing candidate keys.

## Canonical cover
A canonical cover is a minimal set of dependencies equivalent to the original set, with no extraneous attributes and no redundant dependencies. It is the starting point for the third normal form synthesis algorithm.
"""),
("CS-GY 6083", "maya.chen@cks.edu", "BCNF and Third Normal Form", "lecture_notes",
 "Lecture 11 notes", ["normalization"], """
## Boyce-Codd normal form
A relation is in BCNF when, for every nontrivial functional dependency X -> Y, X is a superkey. BCNF removes all redundancy that can be detected with functional dependencies.

## Decomposing into BCNF
If X -> Y violates BCNF, the relation is split into one relation on X union Y and another on the remaining attributes plus X. Repeating this produces a lossless-join decomposition, but some dependencies may no longer be checkable within a single table.

## Third normal form
3NF relaxes BCNF by also allowing X -> A when A belongs to some candidate key. Every relation has a 3NF decomposition that is both lossless and dependency preserving, which BCNF cannot always guarantee.

## Lossless joins
A decomposition is lossless when joining the pieces gives back exactly the original relation. A binary decomposition is lossless if the common attributes form a superkey of at least one of the two pieces.

## Deliberate denormalization
Designers sometimes keep a controlled duplicate, such as copying a course code into a search history row, so that the history remains readable after the course is deleted. Such duplication should be documented and justified rather than accidental.
"""),
("CS-GY 6083", "daniel.ortiz@cks.edu", "B+-Tree Indexes", "lecture_notes",
 "Lecture 12 notes", ["indexing"], """
## Why indexes exist
Without an index, finding rows that match a condition requires reading the whole table. An index is an auxiliary structure that maps search key values to row locations, so a lookup touches only a few pages.

## Structure of a B+-tree
A B+-tree is a balanced tree whose leaves hold the search keys in sorted order with pointers to the rows, and whose internal nodes hold separator keys that guide the search. All leaves are at the same depth and are linked for range scans.

## Search cost
Because each node fits in a disk page and has a high fan-out, a B+-tree on millions of rows is only three or four levels deep. A point lookup reads one page per level, and a range query then follows the leaf links.

## Insertions and splits
An insertion goes to the correct leaf; if the leaf is full it splits into two and a separator moves to the parent. Splits can propagate up to the root, and a root split is the only way the tree grows taller.

## Clustering and covering indexes
In a clustered index the table rows are stored in the order of the index key, which makes range scans cheap. A covering index contains every column a query needs, so the database can answer the query from the index alone.
"""),
("CS-GY 6083", "daniel.ortiz@cks.edu", "Hash Indexes and Choosing Indexes", "slides",
 "Lecture 12 slides (part 2)", ["indexing"], """
## Hash indexes
A hash index applies a hash function to the search key to find a bucket of row pointers. It answers equality lookups in close to one page access, but it cannot support range queries or ordered scans.

## Which columns to index
Good candidates are foreign key columns used in joins and columns used in selective filters. A primary key or UNIQUE constraint already creates an index, so an extra index on the same leading column is redundant.

## Costs of indexes
Every index speeds up some reads but slows down inserts, updates and deletes, because each index must be maintained. Indexes also use disk space, so a table should not have indexes that no query uses.

## Composite index order
A multicolumn B-tree index on (course_id, status) can serve filters on course_id alone or on both columns, but not on status alone. The column used for equality filtering should usually come first.

## When the planner ignores an index
For a small table, or for a condition that matches most rows, a sequential scan is cheaper than many random index lookups. The query planner compares estimated costs, so an unused index is not necessarily a mistake.
"""),
("CS-GY 6083", "maya.chen@cks.edu", "Query Processing and Join Algorithms", "lecture_notes",
 "Lecture 13 notes", ["query-processing", "indexing"], """
## Steps of query processing
A query is parsed, translated into relational algebra, optimized into an execution plan, and then evaluated. The plan chooses an access path for every table and an algorithm for every join.

## Nested-loop joins
A nested-loop join compares every row of the outer input with every row of the inner input. It is simple and works for any join condition, and with an index on the inner join column it becomes an efficient indexed nested-loop join.

## Hash joins
A hash join builds a hash table on the smaller input and probes it with each row of the larger input. It is usually the fastest choice for large equality joins when enough memory is available.

## Merge joins
A merge join sorts both inputs on the join attribute and scans them in step. It is attractive when the inputs are already sorted, for example because they come from a B+-tree index.

## Reading EXPLAIN output
EXPLAIN shows the plan the optimizer chose, and EXPLAIN ANALYZE also runs the query and reports actual row counts and times. Adding BUFFERS shows how many pages were read from the cache or from disk, which helps explain why one plan is faster than another.
"""),
("CS-GY 6083", "maya.chen@cks.edu", "Transactions and ACID", "lecture_notes",
 "Lecture 14 notes", ["transactions"], """
## What a transaction is
A transaction is a unit of work that reads and writes data and must either complete entirely or have no effect. BEGIN starts it, COMMIT makes its changes permanent, and ROLLBACK undoes them.

## Atomicity and durability
Atomicity means a failure in the middle of a transaction leaves no partial changes behind. Durability means that once a commit succeeds, its changes survive crashes. Both are provided by the recovery system and its log.

## Consistency and isolation
Consistency means a transaction that starts from a valid state ends in a valid state, with all constraints satisfied. Isolation means concurrent transactions do not see each other's intermediate states, as if they ran one after another.

## Replacing data atomically
Replacing a document's chunks should happen inside one transaction: delete the old chunks, insert the new ones, update the document, and commit. If anything fails, the rollback restores the previous version, so readers never see a mixture of old and new chunks.

## Isolation levels
SQL defines read uncommitted, read committed, repeatable read and serializable. PostgreSQL uses multiversion concurrency control, so readers see a consistent snapshot and are never blocked by writers.
"""),
("CS-GY 6083", "daniel.ortiz@cks.edu", "Concurrency Control and Locking", "lecture_notes",
 "Lecture 15 notes", ["transactions"], """
## Conflicts between transactions
Two operations conflict when they come from different transactions, access the same item, and at least one of them is a write. A schedule is conflict serializable if swapping non-conflicting operations can turn it into a serial schedule.

## Two-phase locking
Under two-phase locking a transaction acquires all of its locks before releasing any. This growing-then-shrinking pattern guarantees conflict serializability when many transactions run at once.

## Shared and exclusive locks
A shared lock lets several transactions read an item together, while an exclusive lock gives one transaction the right to write it. SELECT ... FOR UPDATE takes a row lock so that two managers cannot replace the same document at the same time.

## Deadlocks
A deadlock happens when transactions wait for each other's locks in a cycle. Databases detect the cycle and abort one of the transactions, so applications should be ready to retry.

## Multiversion concurrency control
MVCC keeps several versions of a row, so a reader sees the version that was committed when its snapshot was taken. Writers create new versions instead of overwriting, which is why readers and writers do not block each other in PostgreSQL.
"""),
("CS-GY 6083", "daniel.ortiz@cks.edu", "Recovery and Write-Ahead Logging", "reading",
 "Reading: Database System Concepts ch. 19", ["transactions"], """
## Failures to recover from
A database must survive transaction failures, system crashes that lose main memory, and disk failures. The recovery system restores the database to a consistent state that reflects exactly the committed transactions.

## Write-ahead logging
Write-ahead logging records each update in the log before the data page is written to disk. Because the log record reaches stable storage first, committed work survives a crash and uncommitted work can be undone.

## Redo and undo
After a crash, the recovery manager redoes the logged changes of committed transactions and undoes the changes of transactions that never committed. Log records store both the old and the new value to make both directions possible.

## Checkpoints
A checkpoint flushes modified pages and writes a marker to the log, so recovery only needs to scan the log from the last checkpoint. Frequent checkpoints shorten recovery time but add work during normal operation.
"""),
("CS-GY 6083", "maya.chen@cks.edu", "Vector Search with pgvector", "guide",
 "Course project guide: retrieval", ["indexing", "query-processing"], """
## Embeddings
An embedding model turns a passage of text into a vector of numbers so that passages with similar meaning lie close together. The model all-MiniLM-L6-v2 produces 384-dimensional vectors and reads at most 256 word-piece tokens of input.

## Storing vectors in PostgreSQL
The pgvector extension adds a vector column type with a fixed dimension, such as vector(384). Storing the embedding next to the passage text keeps retrieval, filtering and joins inside one SQL query.

## Cosine distance
The operator <=> computes cosine distance, which equals one minus cosine similarity. Ordering by this distance and adding LIMIT k returns the k passages whose meaning is closest to the query.

## Exact search
Exact search computes the distance from the query to every eligible chunk and sorts the results. It is slower on large tables, but it is the correct baseline because it never misses a closer chunk.

## HNSW indexes
An HNSW index builds a layered proximity graph over the vectors and answers nearest-neighbor queries approximately. The ef_search setting trades speed for recall, and with selective filters the index may return fewer than k results unless iterative scans are enabled.

## Filtering before ranking
Course and topic filters belong in the WHERE clause of the same query, so the ranking happens only among eligible chunks. Taking the global top k first and filtering afterwards can return too few or irrelevant results.
"""),
# ---------------------------------------------------------------- CS-GY 6033
("CS-GY 6033", "daniel.ortiz@cks.edu", "Asymptotic Notation", "lecture_notes",
 "Lecture 1 notes", ["asymptotic-analysis"], """
## Why asymptotic analysis
Running time is measured as a function of the input size n, ignoring constant factors and lower-order terms that depend on the machine. This lets us compare algorithms by how their cost grows for large inputs.

## Big-O notation
f(n) is O(g(n)) when there are positive constants c and n0 such that f(n) <= c g(n) for all n >= n0. Big-O gives an asymptotic upper bound and is commonly used to state worst-case running times.

## Big-Omega and Theta
Big-Omega gives an asymptotic lower bound, and Theta means both bounds hold at once, so f grows exactly like g up to constants. For example 3n^2 + 10n is Theta(n^2).

## Common growth rates
From slowest to fastest growing: constant, logarithmic, linear, n log n, quadratic, cubic, and exponential. An algorithm with a smaller growth rate eventually wins, even if it has a larger constant factor.

## Worst, best and average case
Worst-case analysis bounds the running time over all inputs of size n. Average-case analysis assumes a distribution of inputs, as in the expected running time of randomized quicksort.
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Recurrences and the Master Theorem", "lecture_notes",
 "Lecture 2 notes", ["asymptotic-analysis"], """
## Recurrences from divide and conquer
A divide-and-conquer algorithm that splits a problem of size n into a subproblems of size n/b and does f(n) extra work has running time T(n) = a T(n/b) + f(n). Merge sort, for example, satisfies T(n) = 2T(n/2) + Theta(n).

## Recursion trees
A recursion tree draws one node per recursive call labelled with its extra work. Summing the work level by level, and counting the levels, often reveals the solution or suggests a guess.

## The substitution method
In the substitution method we guess the form of the solution and prove it by induction, choosing constants that make the inductive step work. It is the most general method but requires a good guess.

## The master theorem
The master theorem compares f(n) with n^(log_b a). If f grows polynomially slower the leaves dominate, if they grow at the same rate an extra log factor appears, and if f grows polynomially faster the root dominates. For merge sort this gives Theta(n log n).
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Merge Sort", "lecture_notes",
 "Lecture 3 notes", ["sorting"], """
## Divide and conquer
Merge sort splits the array into two halves, sorts each half recursively, and merges the two sorted halves. The recursion stops at subarrays of length one, which are already sorted.

## The merge procedure
Merging scans both sorted halves from left to right and repeatedly copies the smaller front element into the output. It takes linear time in the total number of elements and needs an auxiliary array.

## Running time
There are about log n levels of recursion and each level does linear work in total, so merge sort runs in Theta(n log n) time in the worst, best and average cases.

## Stability and memory
Merge sort is stable, meaning equal keys keep their original relative order. Its main drawback is the Theta(n) extra memory, which is why in-place algorithms are preferred when memory is tight.

## External sorting
Because it reads data sequentially, merge sort is the basis of external sorting: sorted runs that fit in memory are written to disk and then merged, which databases use for ORDER BY on large tables.
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Quicksort", "lecture_notes",
 "Lecture 4 notes", ["sorting"], """
## Partitioning
Quicksort picks a pivot and partitions the array so that smaller elements come before the pivot and larger ones after it. The pivot then sits in its final position, and the two sides are sorted recursively.

## Worst case
If the pivot is always the smallest or largest element, one side is empty and the running time becomes Theta(n^2). This happens with a fixed first-element pivot on an already sorted array.

## Randomized quicksort
Choosing the pivot uniformly at random makes the expected running time Theta(n log n) on every input. The analysis counts the expected number of comparisons between pairs of elements.

## Why quicksort is fast in practice
Quicksort sorts in place, has small constant factors and accesses memory sequentially during partitioning. These properties often make it faster than merge sort despite the same asymptotic bound.

## Handling duplicates
With many equal keys a two-way partition can degrade, so three-way partitioning separates elements less than, equal to and greater than the pivot and skips the equal block in the recursion.
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Heaps and Heapsort", "lecture_notes",
 "Lecture 5 notes", ["sorting"], """
## The heap property
A binary max-heap is a nearly complete binary tree stored in an array, where every node is at least as large as its children. The largest element is therefore always at the root.

## Max-heapify
Max-heapify fixes a single violation by swapping a node with its larger child and continuing down the tree. It runs in O(log n) time because the tree has logarithmic height.

## Building a heap
Build-max-heap calls max-heapify on every internal node from the bottom up. A careful sum over the heights shows that this takes only O(n) time, not O(n log n).

## Heapsort
Heapsort builds a max-heap, then repeatedly swaps the root with the last element, shrinks the heap, and restores the heap property. It sorts in place in O(n log n) time but is not stable.

## Priority queues
Heaps also implement priority queues with insert, maximum, extract-max and increase-key in O(log n) time. Dijkstra's and Prim's algorithms rely on a min-priority queue of this kind.
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Lower Bounds for Comparison Sorting", "reading",
 "Reading: CLRS ch. 8", ["sorting", "asymptotic-analysis"], """
## The decision-tree model
A comparison sort can be viewed as a binary decision tree in which each internal node compares two elements and each leaf is one possible output order. The running time on an input is the length of the path to its leaf.

## The Omega(n log n) bound
The tree must have at least n! leaves, and a binary tree of height h has at most 2^h leaves. Therefore h >= log(n!), which is Omega(n log n), so no comparison sort can be faster in the worst case.

## Counting sort
Counting sort avoids comparisons when the keys are integers in a small range. It counts how many times each key occurs and computes final positions in Theta(n + k) time, and it is stable.

## Radix sort
Radix sort sorts numbers digit by digit, from the least significant digit, using a stable sort such as counting sort at each step. With d digits it runs in Theta(d(n + k)) time.
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Breadth-First Search", "lecture_notes",
 "Lecture 8 notes", ["graphs"], """
## Graph representations
A graph can be stored as adjacency lists, using Theta(V + E) space, or as an adjacency matrix, using Theta(V^2) space. Lists suit sparse graphs, while a matrix gives constant-time edge lookups.

## How BFS works
Breadth-first search starts at a source vertex and explores the graph in waves, using a FIFO queue. Every vertex at distance k from the source is discovered before any vertex at distance k + 1.

## Distances and predecessors
BFS records for each vertex its distance d in edges from the source and its predecessor pi. Following the predecessors back from a vertex gives a shortest path in an unweighted graph.

## Running time
Each vertex is enqueued and dequeued at most once, and each adjacency list is scanned once, so BFS runs in O(V + E) time with adjacency lists. With an adjacency matrix the running time becomes O(V^2).

## Applications
BFS finds shortest paths by edge count, tests whether a graph is bipartite by two-coloring its levels, and finds connected components of an undirected graph.
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Depth-First Search", "lecture_notes",
 "Lecture 8 notes (part 2)", ["graphs"], """
## How DFS works
Depth-first search explores as far as possible along each branch before backtracking. Vertices are colored white when undiscovered, gray while on the recursion stack, and black when finished.

## Discovery and finishing times
DFS stamps each vertex with a discovery time d and a finishing time f. The parenthesis theorem says that the intervals of two vertices are either disjoint or nested, and nesting happens exactly when one is a descendant of the other.

## Classifying edges
In a directed graph DFS classifies edges as tree, back, forward or cross edges. An edge to a gray vertex is a back edge, and a graph has a cycle exactly when DFS finds a back edge.

## Running time
DFS visits each vertex once and scans each adjacency list once, so it runs in Theta(V + E) time. The predecessor subgraph it produces is a forest of depth-first trees.

## The white-path theorem
A vertex v becomes a descendant of u exactly when, at the time u is discovered, there is a path from u to v consisting entirely of white vertices.
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Topological Sort and Strongly Connected Components", "lecture_notes",
 "Lecture 9 notes", ["graphs"], """
## Directed acyclic graphs
A directed acyclic graph has no directed cycles and models dependencies, such as course prerequisites or build steps. A topological order lists the vertices so that every edge goes from an earlier vertex to a later one.

## Topological sort with DFS
Run DFS and insert each vertex at the front of a list when it finishes. In a DAG every edge (u, v) has v finishing before u, so decreasing finishing times give a valid topological order in Theta(V + E) time.

## Strongly connected components
A strongly connected component is a maximal set of vertices in which every vertex can reach every other. The components of any directed graph form a DAG when each component is contracted to a single vertex.

## Kosaraju's algorithm
Run DFS on G to get finishing times, then run DFS on the transpose graph, considering vertices in decreasing order of finishing time. Each tree of the second search is one strongly connected component.
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Minimum Spanning Trees", "lecture_notes",
 "Lecture 10 notes", ["graphs", "greedy"], """
## The problem
Given a connected undirected graph with edge weights, a minimum spanning tree connects all vertices using edges of minimum total weight. Such a tree has exactly V - 1 edges.

## The cut property
For any cut that respects the edges chosen so far, the lightest edge crossing the cut is safe to add. Both classic MST algorithms are greedy algorithms justified by this property.

## Kruskal's algorithm
Kruskal's algorithm sorts the edges by weight and adds an edge whenever it connects two different components. A disjoint-set structure tracks the components, giving O(E log V) time.

## Prim's algorithm
Prim's algorithm grows a single tree from a start vertex, always adding the lightest edge that leaves the tree. With a binary heap as the priority queue it runs in O(E log V) time.

## Uniqueness
If all edge weights are distinct the minimum spanning tree is unique. With equal weights several different trees can have the same minimum total weight.
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Shortest Paths: Dijkstra and Bellman-Ford", "lecture_notes",
 "Lecture 11 notes", ["graphs", "greedy"], """
## Single-source shortest paths
The single-source shortest-path problem asks for the minimum total weight path from a source to every vertex. Shortest paths have optimal substructure: every subpath of a shortest path is itself a shortest path.

## Relaxation
Relaxing an edge (u, v) checks whether going through u improves the current estimate for v and updates v's distance and predecessor if it does. All shortest-path algorithms are built from repeated relaxation.

## Dijkstra's algorithm
Dijkstra's algorithm repeatedly removes the vertex with the smallest distance estimate from a priority queue and relaxes its outgoing edges. It requires non-negative edge weights and runs in O((V + E) log V) with a binary heap.

## Bellman-Ford
Bellman-Ford relaxes every edge V - 1 times and works with negative edge weights. A further pass that still improves some distance reveals a negative-weight cycle reachable from the source. It runs in O(VE) time.

## Shortest paths in DAGs
In a directed acyclic graph, relaxing edges in topological order finds all shortest paths in Theta(V + E) time, even with negative weights.
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Dynamic Programming: Rod Cutting", "lecture_notes",
 "Lecture 12 notes", ["dynamic-programming"], """
## When dynamic programming applies
Dynamic programming solves problems with optimal substructure and overlapping subproblems. Instead of recomputing the same subproblem many times, it stores each answer in a table.

## The rod-cutting problem
Given a rod of length n and a price for each length, rod cutting asks how to cut the rod to maximize revenue. The best revenue r(n) is the maximum over the first cut length i of the price p(i) plus r(n - i).

## Top-down with memoization
The recursive solution becomes efficient when each computed r(n) is saved and reused. Without memoization the naive recursion takes exponential time because it solves the same lengths repeatedly.

## Bottom-up tabulation
The bottom-up version fills the table for lengths 1, 2, ..., n in order, so every subproblem it needs is already solved. Rod cutting then takes Theta(n^2) time.

## Reconstructing the solution
Storing the best first cut for each length lets the algorithm print the actual cuts, not just the maximum revenue, by repeatedly following the stored choices.
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Longest Common Subsequence", "lecture_notes",
 "Lecture 13 notes", ["dynamic-programming"], """
## The problem
A subsequence keeps the order of characters but may skip some. The longest common subsequence problem asks for the longest sequence that is a subsequence of both input strings, which is used in diff tools and DNA comparison.

## The recurrence
Let c[i, j] be the LCS length of the first i characters of X and the first j characters of Y. If the last characters match, c[i, j] = c[i-1, j-1] + 1; otherwise it is the larger of c[i-1, j] and c[i, j-1].

## Filling the table
The table has (m + 1)(n + 1) entries filled row by row, each in constant time, so the algorithm runs in Theta(mn) time and space.

## Printing the subsequence
Starting from the bottom-right cell, the algorithm moves diagonally when characters match and otherwise toward the larger neighbor, collecting matched characters in reverse order.

## Saving space
If only the length is needed, the table can be reduced to two rows, because each row depends only on the previous one. This brings the space down to Theta(min(m, n)).
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Greedy Algorithms and Activity Selection", "lecture_notes",
 "Lecture 14 notes", ["greedy"], """
## The greedy strategy
A greedy algorithm makes the choice that looks best at the moment and never reconsiders it. It works only when the problem has the greedy-choice property and optimal substructure.

## Activity selection
Given activities with start and finish times, the goal is to schedule the largest set of non-overlapping activities in one room. Repeatedly choosing the activity that finishes first leaves the most time for the rest.

## Proving a greedy choice is safe
The standard exchange argument takes an optimal solution and swaps its first activity for the earliest-finishing one. The result is still feasible and still optimal, so some optimal solution contains the greedy choice.

## Huffman codes
Huffman's algorithm builds an optimal prefix code by repeatedly merging the two least frequent symbols. With a priority queue it runs in O(n log n) time.

## When greedy fails
For the 0-1 knapsack problem taking items in order of value per weight can be far from optimal, while the fractional knapsack problem is solved exactly by that greedy rule.
"""),
("CS-GY 6033", "daniel.ortiz@cks.edu", "B-Trees on Disk", "reading",
 "Reading: CLRS ch. 18", ["indexing", "asymptotic-analysis"], """
## Designed for disks
B-trees are balanced search trees designed for secondary storage, where reading a page costs far more than computing on it. Each node is sized to fill a disk page and holds many keys.

## Minimum degree
A B-tree of minimum degree t keeps between t - 1 and 2t - 1 keys in every node except the root. The height is at most log base t of (n + 1)/2, so even huge trees are shallow.

## Searching
Searching visits one node per level and does a linear or binary search among the keys of each node. The number of disk accesses is O(h), which is O(log_t n).

## Insertion by splitting full nodes
Insertion descends from the root and splits any full node it meets on the way down, moving the median key up. This single downward pass guarantees there is room in the leaf for the new key.

## Relation to database indexes
Database B+-tree indexes are a variant in which all keys live in the leaves and the leaves are linked, which makes range scans efficient.
"""),
]

# Documents that never become ready (no chunks)
PENDING_DOCUMENTS = [
("CS-GY 6083", "maya.chen@cks.edu", "Triggers and Stored Procedures", "lecture_notes",
 "Lecture 9 notes (uploaded, awaiting ingestion)", ["sql"], """
## Stored procedures
A stored procedure is a named block of SQL and procedural code stored in the database and invoked with CALL.
""", "pending", None),
("CS-GY 6033", "daniel.ortiz@cks.edu", "Hashing (scanned slides)", "slides",
 "Lecture 6 slides, scanned PDF", [], """
[scanned image pages - no extractable text]
""", "failed", "Text extraction returned no usable text (scanned PDF without OCR)."),
]

SAVED = [  # student email, document title
    ("priya.raman@cks.edu", "B+-Tree Indexes"),
    ("priya.raman@cks.edu", "Transactions and ACID"),
    ("priya.raman@cks.edu", "Vector Search with pgvector"),
    ("lucas.meyer@cks.edu", "SQL Joins"),
    ("lucas.meyer@cks.edu", "Breadth-First Search"),
    ("aisha.bello@cks.edu", "BCNF and Third Normal Form"),
    ("kenji.watanabe@cks.edu", "Quicksort"),
    ("kenji.watanabe@cks.edu", "Depth-First Search"),
]
FEEDBACK = [  # student, title, rating, comment
    ("priya.raman@cks.edu", "B+-Tree Indexes", 5, "Clear explanation of splits."),
    ("lucas.meyer@cks.edu", "B+-Tree Indexes", 4, "Good, would like a worked example."),
    ("aisha.bello@cks.edu", "B+-Tree Indexes", 4, None),
    ("priya.raman@cks.edu", "Transactions and ACID", 5, "The replacement example helped."),
    ("kenji.watanabe@cks.edu", "Transactions and ACID", 3, "A bit short."),
    ("lucas.meyer@cks.edu", "SQL Joins", 5, "The counting pitfall is very useful."),
    ("aisha.bello@cks.edu", "BCNF and Third Normal Form", 2, "Needs more examples of decomposition."),
    ("kenji.watanabe@cks.edu", "Quicksort", 4, None),
    ("lucas.meyer@cks.edu", "Breadth-First Search", 5, "Exactly what I needed for HW8."),
    ("priya.raman@cks.edu", "Dynamic Programming: Rod Cutting", 3, None),
]
# Sample searches the loader actually runs (and logs) through the real pipeline.
SEARCHES = [  # user, query, mode, k, course filter, topic filter, minutes ago
    ("priya.raman@cks.edu", "how does a b+ tree stay balanced", "exact", 5, "CS-GY 6083", "indexing", 300),
    ("priya.raman@cks.edu", "what happens to committed work after a crash", "hnsw", 10, "CS-GY 6083", None, 240),
    ("priya.raman@cks.edu", "how can several users update data without interfering", "exact", 5, None, "transactions", 120),
    ("priya.raman@cks.edu", "two phase locking", "keyword", 5, None, None, 60),
    ("lucas.meyer@cks.edu", "how do I combine data from two tables", "exact", 5, "CS-GY 6083", "sql", 200),
    ("lucas.meyer@cks.edu", "find shortest path in unweighted graph", "hnsw", 5, "CS-GY 6033", "graphs", 90),
    ("aisha.bello@cks.edu", "remove redundancy from a table design", "exact", 10, None, "normalization", 30),
    ("kenji.watanabe@cks.edu", "why is quicksort fast in practice", "hnsw", 5, "CS-GY 6033", None, 15),
]
