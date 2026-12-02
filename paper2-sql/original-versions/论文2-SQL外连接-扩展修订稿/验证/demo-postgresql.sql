CREATE TABLE t1 (x1 BOOLEAN);
CREATE TABLE t2 (x2 BOOLEAN);
CREATE TABLE t3 (x3 BOOLEAN);
CREATE TABLE t4 (x4 BOOLEAN);

-- Normalized spelling of the query from the PostgreSQL report.
SELECT t1.x1
FROM t1 INNER JOIN (
    (t2 LEFT JOIN t3 ON t3.x3 = TRUE)
        LEFT JOIN t4 ON t3.x3 = TRUE
) ON TRUE
WHERE t4.x4 IS NULL;

-- SQL representation of the faulty right-associated plan.
SELECT x1 AS out0 FROM (SELECT * FROM (SELECT x1 FROM t1) l INNER JOIN (SELECT * FROM (SELECT x2 FROM t2) l LEFT JOIN (SELECT * FROM (SELECT * FROM (SELECT x3 FROM t3) l LEFT JOIN (SELECT x4 FROM t4) r ON (x3 = TRUE)) f WHERE (x4 IS NULL)) r ON (x3 = TRUE)) r ON TRUE) src;
