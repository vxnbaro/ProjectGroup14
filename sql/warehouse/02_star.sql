-- P05 / MySQL 8.4. Keys are assigned explicitly. Zero is reserved for unknown.
CREATE DATABASE projectgroup14_dw CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin;

CREATE TABLE projectgroup14_dw.Dim_Year (
    year_key INT UNSIGNED PRIMARY KEY,
    `year` SMALLINT UNSIGNED,
    UNIQUE KEY uq_year (`year`),
    CONSTRAINT ck_year_member CHECK (
        (year_key = 0) = (`year` IS NULL) AND (`year` IS NULL OR `year` BETWEEN 1000 AND 9999)
    )
) ENGINE=InnoDB;

-- Functional key parts map NULL to values excluded by the domain checks.
CREATE TABLE projectgroup14_dw.Dim_Driver (
    driver_key INT UNSIGNED PRIMARY KEY,
    age_band_of_driver VARCHAR(24),
    sex_of_driver VARCHAR(24),
    driver_home_area_type VARCHAR(32),
    driver_imd_decile TINYINT UNSIGNED,
    UNIQUE KEY uq_driver (age_band_of_driver, sex_of_driver, driver_home_area_type,
                          (COALESCE(driver_imd_decile, 0))),
    CONSTRAINT ck_driver_member CHECK (
        (driver_key = 0 AND age_band_of_driver IS NULL AND sex_of_driver IS NULL
         AND driver_home_area_type IS NULL AND driver_imd_decile IS NULL)
        OR (driver_key > 0 AND COALESCE(age_band_of_driver, '') <> ''
            AND COALESCE(sex_of_driver, '') <> '' AND COALESCE(driver_home_area_type, '') <> '')
    ),
    CONSTRAINT ck_driver_imd CHECK (driver_imd_decile BETWEEN 1 AND 10)
) ENGINE=InnoDB;

CREATE TABLE projectgroup14_dw.Dim_Vehicle (
    vehicle_key INT UNSIGNED PRIMARY KEY,
    vehicle_type VARCHAR(64),
    make VARCHAR(64),
    model VARCHAR(96),
    propulsion_code VARCHAR(48),
    engine_cc INT UNSIGNED,
    was_vehicle_left_hand_drive VARCHAR(8),
    towing_and_articulation VARCHAR(64),
    UNIQUE KEY uq_vehicle (
        make, (COALESCE(model, '')), (COALESCE(vehicle_type, '')),
        (COALESCE(propulsion_code, '')), (COALESCE(engine_cc, 0)),
        (COALESCE(was_vehicle_left_hand_drive, '')), (COALESCE(towing_and_articulation, ''))
    ),
    CONSTRAINT ck_vehicle_member CHECK (
        (vehicle_key = 0 AND make IS NULL AND model IS NULL AND vehicle_type IS NULL
         AND propulsion_code IS NULL AND engine_cc IS NULL AND was_vehicle_left_hand_drive IS NULL
         AND towing_and_articulation IS NULL)
        OR (vehicle_key > 0 AND COALESCE(make, '') <> '')
    ),
    CONSTRAINT ck_vehicle_labels CHECK (
        model <> '' AND vehicle_type <> '' AND propulsion_code <> '' AND towing_and_articulation <> ''
    ),
    CONSTRAINT ck_vehicle_cc CHECK (engine_cc > 0),
    CONSTRAINT ck_vehicle_drive CHECK (was_vehicle_left_hand_drive IN ('Yes', 'No'))
) ENGINE=InnoDB;

CREATE TABLE projectgroup14_dw.Dim_Journey (
    journey_key INT UNSIGNED PRIMARY KEY,
    journey_purpose_of_driver VARCHAR(64),
    UNIQUE KEY uq_journey (journey_purpose_of_driver),
    CONSTRAINT ck_journey_member CHECK (
        (journey_key = 0) = (journey_purpose_of_driver IS NULL) AND journey_purpose_of_driver <> ''
    )
) ENGINE=InnoDB;

CREATE TABLE projectgroup14_dw.Dim_Collision (
    collision_key INT UNSIGNED PRIMARY KEY,
    first_point_of_impact VARCHAR(32),
    skidding_and_overturning VARCHAR(64),
    hit_object_in_carriageway VARCHAR(64),
    hit_object_off_carriageway VARCHAR(64),
    vehicle_leaving_carriageway VARCHAR(64),
    UNIQUE KEY uq_collision (
        (COALESCE(first_point_of_impact, '')), (COALESCE(skidding_and_overturning, '')),
        (COALESCE(hit_object_in_carriageway, '')), (COALESCE(hit_object_off_carriageway, '')),
        (COALESCE(vehicle_leaving_carriageway, ''))
    ),
    CONSTRAINT ck_collision_member CHECK (
        (collision_key = 0) = (COALESCE(first_point_of_impact, skidding_and_overturning,
            hit_object_in_carriageway, hit_object_off_carriageway, vehicle_leaving_carriageway) IS NULL)
    ),
    CONSTRAINT ck_collision_labels CHECK (
        first_point_of_impact <> '' AND skidding_and_overturning <> '' AND hit_object_in_carriageway <> ''
        AND hit_object_off_carriageway <> '' AND vehicle_leaving_carriageway <> ''
    )
) ENGINE=InnoDB;

CREATE TABLE projectgroup14_dw.Dim_Manoeuvre (
    manoeuvre_key INT UNSIGNED PRIMARY KEY,
    vehicle_manoeuvre VARCHAR(64),
    UNIQUE KEY uq_manoeuvre (vehicle_manoeuvre),
    CONSTRAINT ck_manoeuvre_member CHECK (
        (manoeuvre_key = 0) = (vehicle_manoeuvre IS NULL) AND vehicle_manoeuvre <> ''
    )
) ENGINE=InnoDB;

CREATE TABLE projectgroup14_dw.Dim_Junction (
    junction_key INT UNSIGNED PRIMARY KEY,
    junction_location VARCHAR(96),
    restricted_lane_code TINYINT UNSIGNED,
    UNIQUE KEY uq_junction (junction_location, (COALESCE(restricted_lane_code, 255))),
    CONSTRAINT ck_junction_member CHECK (
        (junction_key = 0 AND junction_location IS NULL AND restricted_lane_code IS NULL)
        OR (junction_key > 0 AND COALESCE(junction_location, '') <> '')
    ),
    CONSTRAINT ck_junction_lane CHECK (restricted_lane_code BETWEEN 0 AND 9)
) ENGINE=InnoDB;

CREATE TABLE projectgroup14_dw.Fact_Vehicle_Involvement (
    source_sha256 VARBINARY(32) NOT NULL,
    id VARCHAR(32) NOT NULL,
    year_key INT UNSIGNED NOT NULL,
    driver_key INT UNSIGNED NOT NULL,
    vehicle_key INT UNSIGNED NOT NULL,
    journey_key INT UNSIGNED NOT NULL,
    collision_key INT UNSIGNED NOT NULL,
    manoeuvre_key INT UNSIGNED NOT NULL,
    junction_key INT UNSIGNED NOT NULL,
    vehicle_reference SMALLINT UNSIGNED NOT NULL,
    age_of_vehicle SMALLINT UNSIGNED NOT NULL,
    involvement_count TINYINT UNSIGNED NOT NULL DEFAULT 1,
    blank_fields VARCHAR(512) NOT NULL,
    marker_fields VARCHAR(512) NOT NULL,
    duplicate_23 TINYINT UNSIGNED NOT NULL,
    duplicate_22 TINYINT UNSIGNED NOT NULL,
    type_unmapped TINYINT UNSIGNED NOT NULL,
    age_iqr TINYINT UNSIGNED NOT NULL,
    cc_iqr TINYINT UNSIGNED NOT NULL,
    age_over_50 TINYINT UNSIGNED NOT NULL,
    cc_over_10000 TINYINT UNSIGNED NOT NULL,
    purpose_mixed TINYINT UNSIGNED NOT NULL,
    purpose_unknown TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (source_sha256, id),
    KEY ix_year (year_key),
    KEY ix_driver (driver_key),
    KEY ix_vehicle (vehicle_key),
    KEY ix_journey (journey_key),
    KEY ix_collision (collision_key),
    KEY ix_manoeuvre (manoeuvre_key),
    KEY ix_junction (junction_key),
    CONSTRAINT fk_year FOREIGN KEY (year_key) REFERENCES projectgroup14_dw.Dim_Year (year_key),
    CONSTRAINT fk_driver FOREIGN KEY (driver_key) REFERENCES projectgroup14_dw.Dim_Driver (driver_key),
    CONSTRAINT fk_vehicle FOREIGN KEY (vehicle_key) REFERENCES projectgroup14_dw.Dim_Vehicle (vehicle_key),
    CONSTRAINT fk_journey FOREIGN KEY (journey_key) REFERENCES projectgroup14_dw.Dim_Journey (journey_key),
    CONSTRAINT fk_collision FOREIGN KEY (collision_key) REFERENCES projectgroup14_dw.Dim_Collision (collision_key),
    CONSTRAINT fk_manoeuvre FOREIGN KEY (manoeuvre_key) REFERENCES projectgroup14_dw.Dim_Manoeuvre (manoeuvre_key),
    CONSTRAINT fk_junction FOREIGN KEY (junction_key) REFERENCES projectgroup14_dw.Dim_Junction (junction_key),
    CONSTRAINT ck_fact_hash CHECK (OCTET_LENGTH(source_sha256) = 32),
    CONSTRAINT ck_fact_id CHECK (REGEXP_LIKE(id, '^A-[1-9][0-9]*$', 'c')),
    CONSTRAINT ck_fact_required CHECK (year_key > 0 AND driver_key > 0 AND vehicle_key > 0 AND junction_key > 0),
    -- In P03 these attributes can be missing only through the out-of-range marker.
    CONSTRAINT ck_fact_journey CHECK (
        (journey_key = 0) = (LOCATE('|journey_purpose_of_driver|', CONCAT('|', marker_fields, '|')) > 0)
    ),
    CONSTRAINT ck_fact_manoeuvre CHECK (
        (manoeuvre_key = 0) = (LOCATE('|vehicle_manoeuvre|', CONCAT('|', marker_fields, '|')) > 0)
    ),
    CONSTRAINT ck_fact_collision CHECK (
        (collision_key = 0) = (
            LOCATE('|first_point_of_impact|', CONCAT('|', marker_fields, '|')) > 0
            AND LOCATE('|skidding_and_overturning|', CONCAT('|', marker_fields, '|')) > 0
            AND LOCATE('|hit_object_in_carriageway|', CONCAT('|', marker_fields, '|')) > 0
            AND LOCATE('|hit_object_off_carriageway|', CONCAT('|', marker_fields, '|')) > 0
            AND LOCATE('|vehicle_leaving_carriageway|', CONCAT('|', marker_fields, '|')) > 0
        )
    ),
    CONSTRAINT ck_fact_reference CHECK (vehicle_reference > 0),
    CONSTRAINT ck_fact_count CHECK (involvement_count = 1),
    CONSTRAINT ck_fact_flags CHECK (
        duplicate_23 IN (0,1) AND duplicate_22 IN (0,1) AND type_unmapped IN (0,1)
        AND age_iqr IN (0,1) AND cc_iqr IN (0,1) AND age_over_50 IN (0,1)
        AND cc_over_10000 IN (0,1) AND purpose_mixed IN (0,1) AND purpose_unknown IN (0,1)
    )
) ENGINE=InnoDB;
