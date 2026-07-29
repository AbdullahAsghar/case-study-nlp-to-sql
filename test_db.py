from db_utils import check_sql_safety, run_query

# Should be safe
print(check_sql_safety("SELECT SUM(net_revenue) FROM clean_orders"))
# Should be blocked
print(check_sql_safety("DELETE FROM clean_orders"))
print(check_sql_safety("SELECT * FROM clean_orders; DROP TABLE clean_orders;"))

# Real query against your actual data
result = run_query("SELECT SUM(net_revenue) as total FROM clean_orders")
print(result.ok, result.df)