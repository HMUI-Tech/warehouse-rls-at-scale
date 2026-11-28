-- Report users get one role. They can read orders (filtered by RLS) but not the security tables,
-- so they cannot see who else has access to what.
CREATE ROLE report_reader;
GO
GRANT SELECT ON SCHEMA::sales TO report_reader;
GO
DENY SELECT ON SCHEMA::security TO report_reader;
GO
