-- Business data: one row per order. Access is decided by company and region.
CREATE SCHEMA sales;
GO
CREATE SCHEMA security;
GO
CREATE TABLE sales.orders (
    order_id      INT            NOT NULL,
    company_code  VARCHAR(10)    NOT NULL,
    region        VARCHAR(10)    NOT NULL,
    order_date    DATE           NOT NULL,
    amount_eur    DECIMAL(18, 2) NOT NULL
);
GO
-- Who belongs to which access group (synced from Entra ID; see scripts/sync_groups.py).
CREATE TABLE security.group_member (
    group_name      VARCHAR(100) NOT NULL,
    user_principal  VARCHAR(256) NOT NULL   -- Entra UPN, e.g. anna@contoso.com
);
GO
-- What each group may see. NULL means "all values" for that dimension.
CREATE TABLE security.group_scope (
    group_name    VARCHAR(100) NOT NULL,
    company_code  VARCHAR(10)  NULL,
    region        VARCHAR(10)  NULL
);
GO
