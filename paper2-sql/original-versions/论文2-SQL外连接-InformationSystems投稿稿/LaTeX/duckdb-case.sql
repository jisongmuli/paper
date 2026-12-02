CREATE TABLE a (x INTEGER);
CREATE TABLE p (y INTEGER);
CREATE TABLE q (z INTEGER);
INSERT INTO a VALUES (0);
INSERT INTO p VALUES (1);
INSERT INTO q VALUES (0);

-- Original filter placement
SELECT a.x, r.y, r.z
FROM a LEFT JOIN (
  SELECT p.y, q.z FROM p LEFT JOIN q ON p.y <> q.z
) AS r ON a.x <> r.y
WHERE r.z IS NULL;

-- Filter moved to the null-supplying input
SELECT a.x, r.y, r.z
FROM a LEFT JOIN (
  SELECT p.y, q.z FROM p LEFT JOIN q ON p.y <> q.z
  WHERE q.z IS NULL
) AS r ON a.x <> r.y;
