-- Inline table-valued function: the optimizer folds it into every query on sales.orders.
-- Deny by default: a user in no group, or in groups without a matching scope, sees nothing.
CREATE FUNCTION security.fn_order_access (@company_code VARCHAR(10), @region VARCHAR(10))
RETURNS TABLE
WITH SCHEMABINDING
AS
RETURN
    SELECT 1 AS allowed
    WHERE EXISTS (
        SELECT 1
        FROM security.group_member AS m
        JOIN security.group_scope  AS s ON s.group_name = m.group_name
        WHERE m.user_principal = USER_NAME()
          AND (s.company_code IS NULL OR s.company_code = @company_code)
          AND (s.region       IS NULL OR s.region       = @region)
    );
GO
CREATE SECURITY POLICY security.orders_access_policy
    ADD FILTER PREDICATE security.fn_order_access(company_code, region) ON sales.orders
    WITH (STATE = ON);
GO
