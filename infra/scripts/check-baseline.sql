-- Read-only, pre-simulation only. Each day is one cumulative, released snapshot.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
WITH days AS (SELECT id,data_date FROM report_run WHERE status='PUBLISHED')
SELECT count(*),count(*) FILTER (WHERE EXISTS (SELECT 1 FROM snap_stock_daily WHERE snap_date=days.data_date)) captured,min(data_date),max(data_date),
  array_agg(data_date ORDER BY data_date) FILTER (WHERE NOT EXISTS
   (SELECT 1 FROM snap_stock_daily WHERE snap_date=days.data_date)) AS missing FROM days;
SELECT c.status, count(*) FROM check_result c JOIN report_run r ON c.run_id=r.id
WHERE r.status='PUBLISHED' AND c.level='BLOCK' GROUP BY 1;
SELECT (SELECT count(*) FROM branch) branches,(SELECT count(*) FROM kiot) kiots,
 (SELECT count(*) FROM document) docs,(SELECT count(*) FROM document_version) versions,
 (SELECT count(*) FROM document_delivery) deliveries,(SELECT count(*) FROM document_read) confirmations;
WITH chosen AS (SELECT id,data_date FROM report_run WHERE status='PUBLISHED'
  AND data_date IN ('2026-12-08','2026-12-10')),
sales AS (SELECT run_id,sum(amount) FILTER (WHERE status='COMPLETED') completed,
 sum(amount) FILTER(WHERE status='PENDING') pending, sum(amount) total
 FROM v1_sale JOIN chosen ON id=run_id WHERE NOT is_internal
 AND (data_date='2026-12-10' OR doc_date=data_date) GROUP BY 1),
purchases AS (SELECT run_id,sum(net_value) purchases FROM v1_purchase JOIN chosen ON id=run_id
 WHERE NOT is_internal AND (data_date='2026-12-10' OR doc_date=data_date) GROUP BY 1),
stock AS (SELECT run_id,sum(close_value) stock FROM v1_stock JOIN chosen ON id=run_id GROUP BY 1)
SELECT data_date,completed,pending,total,purchases,stock FROM chosen
JOIN sales ON sales.run_id=id JOIN purchases ON purchases.run_id=id JOIN stock ON stock.run_id=id ORDER BY 1;
WITH chosen AS (SELECT id FROM report_run WHERE status='PUBLISHED' AND data_date='2026-12-10'),
catalog AS (SELECT DISTINCT kiot_code, upper(trim(code)) code FROM src_product JOIN chosen ON run_id=id),
stock AS (SELECT DISTINCT kiot_code,upper(trim(product_code)) code FROM src_stock_line JOIN chosen ON run_id=id)
SELECT count(c.code) catalog,count(*) union_count,array_agg(s.kiot_code||'/'||s.code) FILTER (WHERE c.code IS NULL) extra
FROM catalog c FULL JOIN stock s USING(kiot_code,code);
ROLLBACK;
