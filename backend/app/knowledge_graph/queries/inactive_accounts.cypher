// Inactive/dormant accounts by last transaction date
// Params: $days
MATCH (a:Account)
OPTIONAL MATCH (a)-[:HAS_TRANSACTION]->(t:Transaction)
WITH a, max(t.ts) AS last_txn
WHERE last_txn IS NULL OR last_txn < datetime() - duration({days: $days})
RETURN a, last_txn
ORDER BY last_txn ASC
LIMIT 100;
