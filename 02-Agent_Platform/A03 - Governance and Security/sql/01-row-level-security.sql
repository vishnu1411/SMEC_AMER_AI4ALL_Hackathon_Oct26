-- =============================================================================
-- A03 · Row-Level Security on fact_trip
-- =============================================================================
-- Run this in the SQL analytics endpoint of lh_gold.
--
-- WHAT THIS DOES
--   Filters fact_trip so each user sees only the boroughs they are mapped to.
--   The Fabric data agent inherits this automatically, because it executes SQL
--   AS THE CALLING USER. The agent does not implement, and cannot bypass, a
--   control it does not participate in. That is the whole point.
--
-- PREREQUISITES
--   • D04 complete: fact_trip exists with a pickup_borough column
--   • You are admin on the lh_gold SQL analytics endpoint
--   • Two test users (or two Entra groups)
-- =============================================================================


-- -----------------------------------------------------------------------------
-- 0. Inspect what USER_NAME() actually returns
-- -----------------------------------------------------------------------------
-- Do this FIRST. USER_NAME() returns the database principal name, which is not
-- always the UPN you expect. Map against what you actually get, not what you
-- assume, or your predicate will match nobody and you'll blame the policy.

SELECT
    USER_NAME()       AS db_user,
    SUSER_NAME()      AS login_name,
    ORIGINAL_LOGIN()  AS original_login;
GO


-- -----------------------------------------------------------------------------
-- 1. Security schema
-- -----------------------------------------------------------------------------
-- Keep security objects in their own schema. It makes them easy to find, easy
-- to audit, and hard to delete by accident during a cleanup.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'sec')
    EXEC('CREATE SCHEMA sec');
GO


-- -----------------------------------------------------------------------------
-- 2. The access mapping table
-- -----------------------------------------------------------------------------
-- A table, not hard-coded values in the function. You want to grant and revoke
-- access with an INSERT/DELETE, not a schema change — and you want the grants
-- themselves to be queryable evidence for an auditor.

IF OBJECT_ID('sec.borough_access', 'U') IS NOT NULL
    DROP TABLE sec.borough_access;
GO

CREATE TABLE sec.borough_access (
    user_principal  VARCHAR(200) NOT NULL,
    borough         VARCHAR(50)  NOT NULL,
    granted_by      VARCHAR(200) NULL,
    granted_on      DATETIME2    NULL
);
GO

-- ⚠️ Replace these with YOUR test users, using whatever USER_NAME() returned above.
INSERT INTO sec.borough_access (user_principal, borough, granted_by, granted_on) VALUES
    ('manhattan.analyst@contoso.com', 'Manhattan', 'hackathon-setup', SYSUTCDATETIME()),
    ('brooklyn.analyst@contoso.com',  'Brooklyn',  'hackathon-setup', SYSUTCDATETIME()),
    ('queens.analyst@contoso.com',    'Queens',    'hackathon-setup', SYSUTCDATETIME());
GO


-- -----------------------------------------------------------------------------
-- 3. The security predicate
-- -----------------------------------------------------------------------------
-- An inline table-valued function. Returns a row when access is allowed and no
-- rows when it isn't. SQL applies it to every query against fact_trip.
--
-- WITH SCHEMABINDING is not optional: it prevents anyone dropping or altering
-- sec.borough_access while this policy depends on it. Without it, a well-meaning
-- cleanup silently disables your security boundary and nothing warns you.

IF OBJECT_ID('sec.fn_borough_filter', 'IF') IS NOT NULL
    DROP FUNCTION sec.fn_borough_filter;
GO

CREATE FUNCTION sec.fn_borough_filter(@borough AS VARCHAR(50))
RETURNS TABLE
WITH SCHEMABINDING
AS
RETURN
    SELECT 1 AS access_granted
    WHERE
        -- the user is explicitly mapped to this borough
        EXISTS (
            SELECT 1
            FROM sec.borough_access AS a
            WHERE a.user_principal = USER_NAME()
              AND a.borough = @borough
        )
        -- ...or holds the city-wide role.
        --
        -- Every real RLS design needs a deliberate, auditable way to see
        -- everything. Note it is a NAMED ROLE, not a special-cased account —
        -- so membership is itself reviewable.
        OR IS_ROLEMEMBER('CityWideLeadership') = 1;
GO


-- -----------------------------------------------------------------------------
-- 4. Apply the policy
-- -----------------------------------------------------------------------------

IF EXISTS (SELECT 1 FROM sys.security_policies WHERE name = 'BoroughFilter')
    DROP SECURITY POLICY sec.BoroughFilter;
GO

CREATE SECURITY POLICY sec.BoroughFilter
ADD FILTER PREDICATE sec.fn_borough_filter(pickup_borough) ON dbo.fact_trip
WITH (STATE = ON);
GO


-- -----------------------------------------------------------------------------
-- 5. The city-wide role
-- -----------------------------------------------------------------------------

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'CityWideLeadership')
    CREATE ROLE CityWideLeadership;
GO

-- ALTER ROLE CityWideLeadership ADD MEMBER [cfo@contoso.com];
-- GO


-- =============================================================================
-- VERIFICATION — run this BEFORE testing through the agent
-- =============================================================================
-- Test the boundary directly. If RLS does not work here it cannot work through
-- the agent, and you will waste an hour blaming MCP, the token, or the model.

-- Unfiltered baseline (as yourself, assuming you are not restricted)
SELECT COUNT(*) AS total_trips, ROUND(SUM(total_amount), 2) AS total_revenue
FROM dbo.fact_trip;
GO

EXECUTE AS USER = 'manhattan.analyst@contoso.com';
    SELECT 'manhattan.analyst' AS acting_as,
           COUNT(*) AS trips,
           ROUND(SUM(total_amount), 2) AS revenue,
           COUNT(DISTINCT pickup_borough) AS boroughs_visible
    FROM dbo.fact_trip;
REVERT;
GO

EXECUTE AS USER = 'brooklyn.analyst@contoso.com';
    SELECT 'brooklyn.analyst' AS acting_as,
           COUNT(*) AS trips,
           ROUND(SUM(total_amount), 2) AS revenue,
           COUNT(DISTINCT pickup_borough) AS boroughs_visible
    FROM dbo.fact_trip;
REVERT;
GO

-- EXPECTED
--   manhattan.analyst  →  ~7.8M trips,  ~$118M,  1 borough
--   brooklyn.analyst   →  ~242K trips,  ~$5.4M,  1 borough
--
-- Different numbers from the identical query = RLS is working.
-- Identical numbers = the policy is off, or the mapping does not match USER_NAME().


-- =============================================================================
-- USEFUL QUERIES
-- =============================================================================

-- Is the policy on?
SELECT name, is_enabled, create_date
FROM sys.security_policies
WHERE name = 'BoroughFilter';
GO

-- What does the predicate apply to?
SELECT sp.name AS policy_name,
       OBJECT_NAME(spr.target_object_id) AS target_table,
       spr.predicate_definition
FROM sys.security_predicates AS spr
JOIN sys.security_policies  AS sp ON sp.object_id = spr.object_id;
GO

-- Who has access to what? (auditable evidence)
SELECT user_principal, borough, granted_by, granted_on
FROM sec.borough_access
ORDER BY user_principal;
GO


-- =============================================================================
-- TEARDOWN
-- =============================================================================
-- DROP SECURITY POLICY sec.BoroughFilter;
-- DROP FUNCTION sec.fn_borough_filter;
-- DROP TABLE sec.borough_access;
-- DROP ROLE CityWideLeadership;
-- GO
