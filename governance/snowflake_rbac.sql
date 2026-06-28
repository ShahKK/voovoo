-- =============================================================================
-- Voovoo — Snowflake RBAC setup (least privilege)
-- Creates two functional roles:
--   TRANSFORMER : dbt service role, writes the ANALYTICS database.
--   ANALYST     : read-only on the published MARTS schema (Power BI, ad hoc).
-- Run as a role with ACCOUNTADMIN/SECURITYADMIN privileges.
-- =============================================================================

USE ROLE SECURITYADMIN;

-- --- Roles -------------------------------------------------------------------
CREATE ROLE IF NOT EXISTS TRANSFORMER;
CREATE ROLE IF NOT EXISTS ANALYST;

-- Roll both up to SYSADMIN for object ownership management.
GRANT ROLE TRANSFORMER TO ROLE SYSADMIN;
GRANT ROLE ANALYST     TO ROLE SYSADMIN;

USE ROLE SYSADMIN;

-- --- Warehouse ---------------------------------------------------------------
CREATE WAREHOUSE IF NOT EXISTS TRANSFORM_WH
    WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE;
CREATE WAREHOUSE IF NOT EXISTS BI_WH
    WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE;

GRANT USAGE ON WAREHOUSE TRANSFORM_WH TO ROLE TRANSFORMER;
GRANT USAGE ON WAREHOUSE BI_WH        TO ROLE ANALYST;

-- --- Database & schemas ------------------------------------------------------
CREATE DATABASE IF NOT EXISTS VOOVOO;
GRANT OWNERSHIP ON DATABASE VOOVOO TO ROLE TRANSFORMER COPY CURRENT GRANTS;

USE ROLE TRANSFORMER;
USE DATABASE VOOVOO;
CREATE SCHEMA IF NOT EXISTS RAW;        -- landed source data (Fivetran target)
CREATE SCHEMA IF NOT EXISTS STAGING;    -- dbt staging views
CREATE SCHEMA IF NOT EXISTS ANALYTICS;  -- intermediate
CREATE SCHEMA IF NOT EXISTS MARTS;      -- published star schema

-- --- ANALYST: read-only on MARTS only (least privilege) ----------------------
GRANT USAGE ON DATABASE VOOVOO       TO ROLE ANALYST;
GRANT USAGE ON SCHEMA VOOVOO.MARTS   TO ROLE ANALYST;
GRANT SELECT ON ALL TABLES    IN SCHEMA VOOVOO.MARTS TO ROLE ANALYST;
GRANT SELECT ON ALL VIEWS     IN SCHEMA VOOVOO.MARTS TO ROLE ANALYST;
-- Future-proof: new marts are readable automatically.
GRANT SELECT ON FUTURE TABLES IN SCHEMA VOOVOO.MARTS TO ROLE ANALYST;
GRANT SELECT ON FUTURE VIEWS  IN SCHEMA VOOVOO.MARTS TO ROLE ANALYST;

-- ANALYST gets NO access to RAW / STAGING (PII / pre-modeled data stays internal).

-- --- Optional: a column-masking policy demo (mask account_name for ANALYST) ---
USE ROLE TRANSFORMER;
CREATE MASKING POLICY IF NOT EXISTS VOOVOO.MARTS.mask_account_name AS
    (val string) RETURNS string ->
        CASE WHEN CURRENT_ROLE() IN ('TRANSFORMER', 'SYSADMIN') THEN val
             ELSE '***masked***' END;
-- ALTER TABLE VOOVOO.MARTS.DIM_ACCOUNT
--   MODIFY COLUMN ACCOUNT_NAME SET MASKING POLICY VOOVOO.MARTS.mask_account_name;

-- --- Assign roles to users ----------------------------------------------------
-- GRANT ROLE TRANSFORMER TO USER <dbt_service_user>;
-- GRANT ROLE ANALYST     TO USER <bi_user>;
