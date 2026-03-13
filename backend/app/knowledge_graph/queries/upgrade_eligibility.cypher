// Product upgrade eligibility (toy example)
// Params: $customer_id
MATCH (c:Customer {id: $customer_id})-[:HOLDS_PRODUCT]->(p:Product)
WITH c, collect(p.category) AS cats
RETURN c.id AS customer_id,
       cats AS current_categories,
       CASE
         WHEN 'DEPOSIT' IN cats AND 'CARD' IN cats THEN 'INVESTMENT'
         WHEN 'DEPOSIT' IN cats THEN 'CARD'
         ELSE 'DEPOSIT'
       END AS suggested_next_category;
