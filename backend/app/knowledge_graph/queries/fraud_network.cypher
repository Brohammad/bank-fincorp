// Fraud network: customers linked by shared payee
// Params: $payee_id
MATCH (t:Transaction {payee_id: $payee_id})<-[:HAS_TRANSACTION]-(a:Account)<-[:HAS_ACCOUNT]-(c:Customer)
WITH $payee_id AS pid, collect(DISTINCT c) AS cs
UNWIND cs AS c1
UNWIND cs AS c2
WITH pid, c1, c2 WHERE c1.id < c2.id
RETURN pid AS payee_id, c1.id AS customer1, c2.id AS customer2;
