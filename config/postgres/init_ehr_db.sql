-- Initialize the EHR database with logical replication support
-- This runs on the main postgres container (for Airflow metadata)
-- The operational EHR database is on postgres-ehr

-- Create publication for Debezium (if we also want to CDC the airflow DB)
-- Not needed for now, but here for reference
-- CREATE PUBLICATION airflow_pub FOR ALL TABLES;

-- Grant replication permissions
-- GRANT REPLICATION TO airflow;