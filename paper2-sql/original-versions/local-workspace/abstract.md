**Finite Counterexamples for Local Predicate Rewrites in Nested SQL Outer Joins**

Yang Li
School of Computer Science, Xi'an University of Posts and Telecommunications, Xi'an, 710121, Shaanxi, China

**Abstract**

Moving a predicate within nested outer joins can eliminate a match and cause an enclosing join to emit a new null-extended row. We study whether a local rewrite preserves the output bag on every finite database for plans with a common join tree, distinct base relations, and the same projection. We give computable finite counterexample bounds by restricting both plans while preserving the ON witnesses needed to prevent new NULL extension. One additional copy of at most one tuple per table can expose a source difference after bag projection. On right spines of depth h with scan left children, possibly filtered, we reduce the deepest-table bound from 3^h to 2^h, which is tight for the source-restriction step. When left children may join two scans and Boolean key width can grow, a single ON edit can require exponentially many distinct tuples in one table of every counterexample. For Boolean and signed 64-bit integer columns, equivalence is coNP-complete with a fixed number of at least two tables and PSPACE-complete with unbounded table count and fixed base arity. We implement a decision procedure with a checked SQL entry point and replay reported optimizer faults. In six same-backend VeriEQL comparisons, using smaller sufficient per-table bounds enables two additional equivalence proofs under the same time limit. We also evaluate the QED prover on the same pairs.

**Keywords:** SQL equivalence, Outer joins, Query optimization, Bag semantics, Counterexamples
