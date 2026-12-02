-- FINORA database structure. The Flask application creates these tables on startup.
CREATE DATABASE IF NOT EXISTS finora_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE finora_db;

-- Tables: users, categories, transactions, budgets, savings_goals, subscriptions.
-- Primary keys identify records; foreign keys connect each user's financial data.
-- See backend/app.py for the complete SQLAlchemy model definitions and constraints.
