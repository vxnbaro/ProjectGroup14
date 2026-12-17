-- P05 / MySQL 8.4. Run once for a new project. Keep the 24 CSV values as text.
CREATE DATABASE projectgroup14_staging CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin;

CREATE TABLE projectgroup14_staging.vehicle_raw (
    source_sha256 VARBINARY(32) NOT NULL,
    source_row INT UNSIGNED NOT NULL,
    ID VARCHAR(32) NOT NULL,
    Age_Band_of_Driver VARCHAR(64) NOT NULL,
    Age_of_Vehicle VARCHAR(32) NOT NULL,
    Driver_Home_Area_Type VARCHAR(64) NOT NULL,
    Driver_IMD_Decile VARCHAR(32) NOT NULL,
    `Engine_Capacity_.CC.` VARCHAR(32) NOT NULL,
    Hit_Object_in_Carriageway VARCHAR(128) NOT NULL,
    Hit_Object_off_Carriageway VARCHAR(128) NOT NULL,
    Journey_Purpose_of_Driver VARCHAR(128) NOT NULL,
    Junction_Location VARCHAR(128) NOT NULL,
    make VARCHAR(128) NOT NULL,
    model VARCHAR(128) NOT NULL,
    Propulsion_Code VARCHAR(64) NOT NULL,
    Sex_of_Driver VARCHAR(64) NOT NULL,
    Skidding_and_Overturning VARCHAR(128) NOT NULL,
    Towing_and_Articulation VARCHAR(128) NOT NULL,
    Vehicle_Leaving_Carriageway VARCHAR(128) NOT NULL,
    `Vehicle_Location.Restricted_Lane` VARCHAR(32) NOT NULL,
    Vehicle_Manoeuvre VARCHAR(128) NOT NULL,
    Vehicle_Reference VARCHAR(32) NOT NULL,
    Vehicle_Type VARCHAR(128) NOT NULL,
    Was_Vehicle_Left_Hand_Drive VARCHAR(64) NOT NULL,
    X1st_Point_of_Impact VARCHAR(64) NOT NULL,
    `Year` VARCHAR(32) NOT NULL,
    PRIMARY KEY (source_sha256, source_row),
    CONSTRAINT ck_raw_hash CHECK (OCTET_LENGTH(source_sha256) = 32),
    CONSTRAINT ck_raw_row CHECK (source_row > 0)
) ENGINE=InnoDB;
