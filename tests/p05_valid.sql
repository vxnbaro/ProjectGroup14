-- Synthetic records. The verifier runs each case in its own uncommitted transaction.
START TRANSACTION;
SET @batch = UNHEX(SHA2('P05 fixture', 256));
SET @marker = 'Data missing or out of range';
INSERT INTO projectgroup14_staging.vehicle_raw VALUES
    (@batch, 1, 'A-1', '36 - 45', '1.0', 'Rural', '', '96000.0', 'None', 'None',
     @marker, 'Entering roundabout', 'Hãng A', 'Model, "X"', 'Petrol', 'Female',
     'None', 'No tow/articulation', 'Did not leave carriageway', '0.0', 'Going ahead other',
     '1', 'Car', 'No', 'Front', '2005');

USE projectgroup14_dw;
INSERT INTO Dim_Year VALUES (1, 2005);
INSERT INTO Dim_Driver VALUES (1, '36 - 45', 'Female', 'Rural', NULL);
INSERT INTO Dim_Vehicle VALUES
    (1, 'Car', 'Hãng A', 'Model, "X"', 'Petrol', 96000, 'No', 'No tow/articulation'),
    (2, '109', 'Hãng A', NULL, NULL, NULL, NULL, NULL),
    (3, '109', 'hãng A', NULL, NULL, NULL, NULL, NULL),
    (4, 'Car', 'Hãng B', 'Model, "X"', 'Petrol', 96000, 'No', 'No tow/articulation'),
    (5, '109', 'Hãng A', 'None', NULL, NULL, NULL, NULL);
INSERT INTO Dim_Journey VALUES (1, 'Not known'), (2, 'Other'), (3, 'Other/Not known (2005-10)');
INSERT INTO Dim_Collision VALUES
    (1, 'Front', 'None', 'None', 'None', 'Did not leave carriageway'),
    (2, NULL, 'None', NULL, NULL, NULL);
INSERT INTO Dim_Manoeuvre VALUES (1, 'Going ahead other');
INSERT INTO Dim_Junction VALUES (1, 'Entering roundabout', 0), (2, 'Entering roundabout', NULL);

INSERT INTO Fact_Vehicle_Involvement
    (source_sha256, id, year_key, driver_key, vehicle_key, journey_key, collision_key,
     manoeuvre_key, junction_key, vehicle_reference, age_of_vehicle, blank_fields, marker_fields,
     duplicate_23, duplicate_22, type_unmapped, age_iqr, cc_iqr, age_over_50, cc_over_10000,
     purpose_mixed, purpose_unknown)
VALUES
    (@batch, 'A-1', 1,1,1,0,1,1,1, 1,1, 'driver_imd_decile', 'journey_purpose_of_driver',
     0,0,0,0,1,0,1,0,0),
    (@batch, 'A-2', 1,1,1,1,1,1,1, 1,1, 'driver_imd_decile', '',
     0,0,0,0,1,0,1,0,1),
    (UNHEX(SHA2('another batch', 256)), 'A-1', 1,1,1,0,0,0,1, 1,1, 'driver_imd_decile',
     'hit_object_in_carriageway|hit_object_off_carriageway|journey_purpose_of_driver|skidding_and_overturning|vehicle_leaving_carriageway|vehicle_manoeuvre|first_point_of_impact',
     0,0,0,0,1,0,1,0,0);
