// Loan rollup by customer
// Params: $customer_id
MATCH (c:Customer {id: $customer_id})
OPTIONAL MATCH (c)-[:HAS_LOAN]->(l:Loan)
RETURN c,
       collect(l) AS loans,
       sum(CASE WHEN l.status = 'ACTIVE' THEN l.principal ELSE 0 END) AS active_principal;
