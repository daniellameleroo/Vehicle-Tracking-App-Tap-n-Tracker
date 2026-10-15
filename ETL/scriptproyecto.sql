-- Car Tracking Project
-- Phase I: Database Schema
-- PostgreSQL 17 + PostGIS

CREATE EXTENSION IF NOT EXISTS postgis;

create table vehicle_kind
(
    vehicle_kind_id bigint not null
        primary key,
    name            text
);

create table fuel_type
(
    fuel_type_id bigint not null
        primary key,
    name         text
);

create table vehicle_status
(
    vehicle_status_id bigint not null
        primary key,
    name              text
);

create table vehicle_type
(
    vehicle_type_id  bigint not null
        primary key,
    vehicle_kind_id  bigint
        references vehicle_kind,
    fuel_type_id     bigint
        references fuel_type,
    emissions_rating double precision,
    created_at       timestamp
);

create table driver
(
    driver_id      bigint not null
        primary key,
    first_name     text,
    last_name      text,
    license_number text,
    hired_at       timestamp
);

create table vehicle
(
    vehicle_id        bigint not null
        primary key,
    vehicle_type_id   bigint
        references vehicle_type,
    vehicle_status_id bigint
        references vehicle_status,
    plate_number      text,
    make              text,
    model             text,
    year              bigint,
    created_at        timestamp
);

create table vehicle_assignment
(
    assignment_id bigint not null
        primary key,
    vehicle_id    bigint
        references vehicle,
    driver_id     bigint
        references driver,
    assigned_from timestamp,
    assigned_to   timestamp
);

create table location_ping
(
    ping_id     bigint not null
        primary key,
    vehicle_id  bigint
        references vehicle,
    ts          timestamp,
    geom        geometry(Point, 4326),
    speed_kph   double precision,
    heading_deg double precision
);

create table road_segment
(
    road_id         bigint not null
        primary key,
    name            text,
    speed_limit_kph bigint,
    geom            geometry(LineString, 4326),
    created_at      timestamp,
    is_oneway       boolean,
    direction       text
);

create table parking_area
(
    parking_area_id bigint not null
        primary key,
    name            text,
    capacity        bigint,
    geom            geometry(Polygon, 4326),
    created_at      timestamp
);

create table trip
(
    trip_id     bigint not null
        primary key,
    vehicle_id  bigint
        references vehicle,
    start_ts    timestamp,
    end_ts      timestamp,
    start_geom  geometry(Point, 4326),
    end_geom    geometry(Point, 4326),
    distance_km double precision
);


