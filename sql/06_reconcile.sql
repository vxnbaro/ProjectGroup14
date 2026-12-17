-- Set @batch to UNHEX of the original CSV SHA-256 in the calling session.
-- Return all 35 P03 columns in source order plus the additive measure.
SELECT f.id, d.age_band_of_driver, f.age_of_vehicle, d.driver_home_area_type,
       IFNULL(CAST(d.driver_imd_decile AS CHAR), ''), IFNULL(CAST(v.engine_cc AS CHAR), ''),
       IFNULL(c.hit_object_in_carriageway, ''), IFNULL(c.hit_object_off_carriageway, ''),
       IFNULL(j.journey_purpose_of_driver, ''), l.junction_location, v.make, IFNULL(v.model, ''),
       IFNULL(v.propulsion_code, ''), d.sex_of_driver, IFNULL(c.skidding_and_overturning, ''),
       IFNULL(v.towing_and_articulation, ''), IFNULL(c.vehicle_leaving_carriageway, ''),
       IFNULL(CAST(l.restricted_lane_code AS CHAR), ''), IFNULL(m.vehicle_manoeuvre, ''),
       f.vehicle_reference, IFNULL(v.vehicle_type, ''), IFNULL(v.was_vehicle_left_hand_drive, ''),
       IFNULL(c.first_point_of_impact, ''), y.`year`, f.blank_fields, f.marker_fields,
       f.duplicate_23, f.duplicate_22, f.type_unmapped, f.age_iqr, f.cc_iqr,
       f.age_over_50, f.cc_over_10000, f.purpose_mixed, f.purpose_unknown,
       f.involvement_count
FROM projectgroup14_dw.Fact_Vehicle_Involvement AS f
JOIN projectgroup14_dw.Dim_Year AS y ON y.year_key = f.year_key
JOIN projectgroup14_dw.Dim_Driver AS d ON d.driver_key = f.driver_key
JOIN projectgroup14_dw.Dim_Vehicle AS v ON v.vehicle_key = f.vehicle_key
JOIN projectgroup14_dw.Dim_Journey AS j ON j.journey_key = f.journey_key
JOIN projectgroup14_dw.Dim_Collision AS c ON c.collision_key = f.collision_key
JOIN projectgroup14_dw.Dim_Manoeuvre AS m ON m.manoeuvre_key = f.manoeuvre_key
JOIN projectgroup14_dw.Dim_Junction AS l ON l.junction_key = f.junction_key
WHERE f.source_sha256 = @batch
ORDER BY f.id;
