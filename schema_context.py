"""
Builds the schema description fed to Claude alongside every question.
This is what makes SQL generation "schema-aware."
"""

SCHEMA_CONTEXT = """
You are querying a SQLite database for a retail/e-commerce analytics case
study. Only the tables/views below are available.

=== clean_orders ===
One row per order.
  order_id (TEXT, PK), order_date (TEXT 'YYYY-MM-DD'), customer_id (TEXT, FK -> clean_customers),
  sales_channel (TEXT), order_status (TEXT: 'Completed','Cancelled','Refunded','Partially Refunded'),
  is_cancelled (INTEGER 0/1), net_revenue (REAL), first_order_flag (INTEGER 0/1)

BUSINESS RULE: net_revenue is already 0 for cancelled orders, so SUM(net_revenue)
needs no extra filter. But COUNT(*) of orders DOES need is_cancelled = 0.

=== stg_order_items_all ===
One row per order line item, including cancelled orders (is_cancelled column).
  order_item_id, order_id (FK), product_id (FK), quantity, line_revenue, gross_margin,
  is_cancelled (INTEGER 0/1)

BUSINESS RULE: always filter is_cancelled = 0 for revenue/margin analysis here.

=== clean_customers ===
  customer_id (PK), signup_date, acquisition_source, customer_segment,
  loyalty_tier (TEXT: Bronze/Silver/Gold/Platinum), region,
  likely_duplicate (INTEGER 0/1), primary_customer_id (TEXT)

BUSINESS RULE: 244 customers share an email with another customer_id. Use
primary_customer_id for deduplicated counts if asked; otherwise customer_id as-is.

=== clean_products ===
  product_id (PK), category (TEXT), brand, list_price, unit_cost

=== clean_paid_media ===
  date, platform (TEXT: 'Google Ads','Meta Ads'), campaign_id, campaign_name,
  spend, impressions, clicks, attributed_conversions, attributed_revenue

BUSINESS RULE: attributed_conversions/attributed_revenue are NULL for Meta Ads
on 2025-08-14 and 2025-08-15 (known tracking outage) -- don't treat as zero.
ROAS = SUM(attributed_revenue)/SUM(spend). NOT reconciled to clean_orders.

=== clean_returns_refunds ===
  refund_id, order_id, order_item_id (FK -> stg_order_items_all), product_id,
  return_reason (TEXT), refunded_value (REAL)

=== Common joins ===
  clean_orders.customer_id = clean_customers.customer_id
  stg_order_items_all.order_id = clean_orders.order_id
  stg_order_items_all.product_id = clean_products.product_id
  clean_returns_refunds.order_item_id = stg_order_items_all.order_item_id
"""


def get_schema_context() -> str:
    return SCHEMA_CONTEXT