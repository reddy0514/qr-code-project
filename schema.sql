-- MySQL Setup (schema.sql)

CREATE DATABASE qr_project;
USE qr_project;

CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) NOT NULL,
    password VARCHAR(255) NOT NULL,
    role VARCHAR(20) DEFAULT 'user'
);

CREATE TABLE qr_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50),
    action VARCHAR(20),
    data TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create admin user manually after first run
-- Replace HASHED_PASSWORD with generated hash from Python
INSERT INTO users(username,email,password,role)
VALUES('admin','admin@example.com','HASHED_PASSWORD','admin');