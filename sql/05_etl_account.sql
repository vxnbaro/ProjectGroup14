-- Run once as the local DBA, with stop-on-error. Save the generated password
-- directly in mysql_config_editor, never in the repository or a query file.
CREATE USER 'pg14_etl'@'127.0.0.1' IDENTIFIED BY RANDOM PASSWORD;
GRANT SELECT, INSERT ON projectgroup14_staging.vehicle_raw TO 'pg14_etl'@'127.0.0.1';
GRANT SELECT, INSERT ON projectgroup14_dw.Dim_Year TO 'pg14_etl'@'127.0.0.1';
GRANT SELECT, INSERT ON projectgroup14_dw.Dim_Driver TO 'pg14_etl'@'127.0.0.1';
GRANT SELECT, INSERT ON projectgroup14_dw.Dim_Vehicle TO 'pg14_etl'@'127.0.0.1';
GRANT SELECT, INSERT ON projectgroup14_dw.Dim_Journey TO 'pg14_etl'@'127.0.0.1';
GRANT SELECT, INSERT ON projectgroup14_dw.Dim_Collision TO 'pg14_etl'@'127.0.0.1';
GRANT SELECT, INSERT ON projectgroup14_dw.Dim_Manoeuvre TO 'pg14_etl'@'127.0.0.1';
GRANT SELECT, INSERT ON projectgroup14_dw.Dim_Junction TO 'pg14_etl'@'127.0.0.1';
GRANT SELECT, INSERT ON projectgroup14_dw.Fact_Vehicle_Involvement TO 'pg14_etl'@'127.0.0.1';
