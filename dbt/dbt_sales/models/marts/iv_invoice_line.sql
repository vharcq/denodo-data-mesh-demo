{{ config(folder=var('denodo').folders.integration) }}
-- chinook_sales.iv_invoice_line: published invoice lines, read by the analytics product.
-- customer_id is published for the governance: it carries the scope_customer tag, so a
-- sales rep only gets the lines of their own customers. Without it, they could rebuild
-- the revenue of all the others from the quantities and the catalogue prices.
-- LEFT JOIN: a line whose invoice does not exist must stay visible to the tests.
select
    il.line_id,
    il.invoice_id,
    inv.customer_id,
    il.track_id,
    il.quantity
from {{ ref('stg_invoice_line') }} il
    left join {{ ref('stg_invoice') }} inv on il.invoice_id = inv.invoice_id
