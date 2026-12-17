-- Insert missing key-zero rows only. Never replace existing members.
START TRANSACTION;
INSERT INTO projectgroup14_dw.Dim_Year (year_key)
    SELECT 0 WHERE NOT EXISTS (SELECT 1 FROM projectgroup14_dw.Dim_Year WHERE year_key = 0);
INSERT INTO projectgroup14_dw.Dim_Driver (driver_key)
    SELECT 0 WHERE NOT EXISTS (SELECT 1 FROM projectgroup14_dw.Dim_Driver WHERE driver_key = 0);
INSERT INTO projectgroup14_dw.Dim_Vehicle (vehicle_key)
    SELECT 0 WHERE NOT EXISTS (SELECT 1 FROM projectgroup14_dw.Dim_Vehicle WHERE vehicle_key = 0);
INSERT INTO projectgroup14_dw.Dim_Journey (journey_key)
    SELECT 0 WHERE NOT EXISTS (SELECT 1 FROM projectgroup14_dw.Dim_Journey WHERE journey_key = 0);
INSERT INTO projectgroup14_dw.Dim_Collision (collision_key)
    SELECT 0 WHERE NOT EXISTS (SELECT 1 FROM projectgroup14_dw.Dim_Collision WHERE collision_key = 0);
INSERT INTO projectgroup14_dw.Dim_Manoeuvre (manoeuvre_key)
    SELECT 0 WHERE NOT EXISTS (SELECT 1 FROM projectgroup14_dw.Dim_Manoeuvre WHERE manoeuvre_key = 0);
INSERT INTO projectgroup14_dw.Dim_Junction (junction_key)
    SELECT 0 WHERE NOT EXISTS (SELECT 1 FROM projectgroup14_dw.Dim_Junction WHERE junction_key = 0);
COMMIT;
