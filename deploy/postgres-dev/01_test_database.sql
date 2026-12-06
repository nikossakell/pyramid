-- Runs once, when the development volume is created (docker-compose.dev.yml).
-- An empty database for the PostgreSQL trigger tests (PG_TEST_URL); never the development or study database.
CREATE DATABASE pyramid_test;
