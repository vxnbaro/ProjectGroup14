-- Expected immediately after P05: 9 tables, 7 FKs, 7 unique keys, 7 unknown rows, 0 raw/facts.
SELECT VERSION() AS ver, @@port AS port, CURRENT_USER() AS account,
    (SELECT COUNT(*) FROM information_schema.tables
     WHERE table_schema IN ('projectgroup14_staging','projectgroup14_dw')
       AND engine = 'InnoDB' AND table_collation = 'utf8mb4_0900_bin') AS tables_ok,
    (SELECT COUNT(*) FROM information_schema.referential_constraints
     WHERE constraint_schema = 'projectgroup14_dw') AS fks,
    (SELECT COUNT(*) FROM information_schema.table_constraints
     WHERE constraint_schema = 'projectgroup14_dw' AND constraint_type = 'UNIQUE') AS unique_keys,
    (SELECT COUNT(*) FROM information_schema.table_constraints
     WHERE constraint_schema IN ('projectgroup14_staging','projectgroup14_dw')
       AND constraint_type = 'CHECK' AND enforced = 'YES') AS checks_on,
    (SELECT COUNT(*) FROM projectgroup14_dw.Dim_Year WHERE year_key = 0) +
    (SELECT COUNT(*) FROM projectgroup14_dw.Dim_Driver WHERE driver_key = 0) +
    (SELECT COUNT(*) FROM projectgroup14_dw.Dim_Vehicle WHERE vehicle_key = 0) +
    (SELECT COUNT(*) FROM projectgroup14_dw.Dim_Journey WHERE journey_key = 0) +
    (SELECT COUNT(*) FROM projectgroup14_dw.Dim_Collision WHERE collision_key = 0) +
    (SELECT COUNT(*) FROM projectgroup14_dw.Dim_Manoeuvre WHERE manoeuvre_key = 0) +
    (SELECT COUNT(*) FROM projectgroup14_dw.Dim_Junction WHERE junction_key = 0) AS unknowns,
    (SELECT COUNT(*) FROM projectgroup14_staging.vehicle_raw) AS raw_rows,
    (SELECT COUNT(*) FROM projectgroup14_dw.Fact_Vehicle_Involvement) AS facts;
