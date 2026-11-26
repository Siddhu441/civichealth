-- CivicHealth: one-time MySQL 8 setup (database + least-privilege application user).
-- Tables are NOT created here: they are created and versioned by Alembic (`alembic upgrade head`).
--
-- Usage (as a MySQL admin):   mysql -u root -p < database/init.sql
-- Replace the password below before running, and put the same value in backend/.env (DB_PASSWORD).
-- Docker Compose runs an equivalent setup automatically from environment variables.

CREATE DATABASE IF NOT EXISTS civichealth CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE USER IF NOT EXISTS 'civichealth'@'localhost' IDENTIFIED BY 'CHANGE_ME_strong_password';
CREATE USER IF NOT EXISTS 'civichealth'@'%' IDENTIFIED BY 'CHANGE_ME_strong_password';

-- Application + migration privileges on the application schema only
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, DROP, REFERENCES
    ON civichealth.* TO 'civichealth'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, DROP, REFERENCES
    ON civichealth.* TO 'civichealth'@'%';

FLUSH PRIVILEGES;
