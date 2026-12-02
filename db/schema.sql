-- Fitness pre-alpha schema. Safe to run again: it never drops data.
CREATE DATABASE IF NOT EXISTS fitness CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE fitness;

CREATE TABLE IF NOT EXISTS users (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    name           VARCHAR(100) NOT NULL,
    email          VARCHAR(255) NOT NULL UNIQUE,
    password_hash  VARCHAR(255) NOT NULL,
    birth_date     DATE NOT NULL,
    start_weight   DECIMAL(5,2) NOT NULL,
    current_weight DECIMAL(5,2) NOT NULL
) AUTO_INCREMENT = 1;

CREATE OR REPLACE VIEW users_with_age AS
SELECT id, name, email, birth_date,
       TIMESTAMPDIFF(YEAR, birth_date, CURDATE()) AS age,
       start_weight, current_weight
FROM users;

CREATE TABLE IF NOT EXISTS weight_log (
    id        INT AUTO_INCREMENT PRIMARY KEY,
    user_id   INT NOT NULL,
    weight    DECIMAL(5,2) NOT NULL,
    logged_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_weight_user (user_id, logged_at)
);

CREATE TABLE IF NOT EXISTS entries (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    user_id       INT NOT NULL,
    text          TEXT NULL,
    image_paths   JSON NOT NULL,
    raw_ai_output MEDIUMTEXT NULL,
    status        ENUM('pending','approved','edited','rejected') NOT NULL DEFAULT 'pending',
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_entries_user (user_id, status, created_at)
);

CREATE TABLE IF NOT EXISTS daily_food_info (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    entry_id    INT NOT NULL,
    user_id     INT NOT NULL,
    food        VARCHAR(200) NOT NULL,
    food_key    VARCHAR(200) NOT NULL,
    grams       DECIMAL(8,1) NOT NULL DEFAULT 0,
    `count`     INT NOT NULL DEFAULT 0,
    kcal        INT NOT NULL DEFAULT 0,
    kcal_source VARCHAR(20) NOT NULL DEFAULT 'ai',
    route       ENUM('daily_food','product') NOT NULL DEFAULT 'daily_food',
    logged_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (entry_id) REFERENCES entries(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_food_user (user_id, logged_at),
    INDEX idx_food_entry (entry_id)
);

CREATE TABLE IF NOT EXISTS products (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT NOT NULL,
    name       VARCHAR(200) NOT NULL,
    name_key   VARCHAR(191) NOT NULL,
    kcal       INT NOT NULL DEFAULT 0,
    unit       ENUM('per item','per 100 g') NOT NULL DEFAULT 'per item',
    type       ENUM('product','meal') NOT NULL DEFAULT 'product',
    times_seen INT NOT NULL DEFAULT 1,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    UNIQUE KEY uq_product (user_id, type, name_key)
);

CREATE TABLE IF NOT EXISTS bot_log (
    id         BIGINT AUTO_INCREMENT PRIMARY KEY,
    bot        VARCHAR(20) NOT NULL,
    status     ENUM('ok','warn','error') NOT NULL,
    message    VARCHAR(500) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_bot_log (bot, id)
);
