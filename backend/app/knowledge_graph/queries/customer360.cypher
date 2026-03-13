// Customer 360 snapshot
// Params: $customer_id
MATCH (c:Customer {id: $customer_id})
OPTIONAL MATCH (c)-[:HAS_ACCOUNT]->(a:Account)
OPTIONAL MATCH (a)-[:HAS_TRANSACTION]->(t:Transaction)
OPTIONAL MATCH (c)-[:HAS_LOAN]->(l:Loan)
OPTIONAL MATCH (c)-[:HOLDS_PRODUCT]->(p:Product)
OPTIONAL MATCH (c)-[:FLAGGED_BY]->(f:RiskFlag)
RETURN c,
       collect(DISTINCT a) AS accounts,
       collect(DISTINCT t)[0..50] AS recent_transactions,
       collect(DISTINCT l) AS loans,
       collect(DISTINCT p) AS products,
       collect(DISTINCT f) AS flags;
