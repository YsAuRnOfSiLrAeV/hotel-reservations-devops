# Product definition: hotel reservation intake

## What it does and who uses it

A small service that receives hotel reservations for a hotel group and keeps an audit trail of every reservation event.

Users:
- Booking channels (the hotel website, a channel manager) that send new reservations through the API.
- Reception staff who look up a booking by its id.

## Core entities

- Reservation - a booking for a guest, a room and a date range.
- Guest - the person who booked (name, email).
- Room - the room or room type that is booked.
- AuditEntry - an immutable record of each reservation event, written asynchronously.

## What breaks if it is down for one hour

- New bookings from the website and channel manager are lost or have to be retried. Channels retry and fail, and some
  guests book with a competitor.
- Without a single source of truth, the same room can be sold twice (double booking).
- Reception cannot look up bookings and works by hand, so check-in is slow.
- There is no audit trail for that hour, so disputes about bookings and prices cannot be settled.

This is why the service runs with several replicas, health checks and an automated pipeline.

## Operations implemented

1. Create a reservation - `POST /reservations` (saved in PostgreSQL, event published to Kafka).
2. Get a reservation - `GET /reservations/{id}` (planned in this project).
3. Asynchronous audit - the audit service consumes every reservation event from Kafka and writes an AuditEntry.

Health endpoint: `GET /health`.

## Origin

The application comes from my own earlier project (reservation-middleware, January 2026), built outside this course.
All DevOps work is new.
