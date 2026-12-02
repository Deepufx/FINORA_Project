# FINORA — Smart Money Intelligence

A personal finance and budget management DBMS project built with React, Flask REST API and MySQL.

## Features
- User registration and login (hashed passwords + JWT)
- Income and expense transaction management
- Monthly category budgets
- Savings goals
- Recurring subscriptions
- Dashboard totals, spending categories and recent activity
- Analytics view

## Requirements
- Python 3.11+
- Node.js 20+
- MySQL 8+

## 1. Create the MySQL database
Open MySQL Workbench or MySQL Command Line Client and run:

```sql
CREATE DATABASE finora_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

## 2. Configure the backend
Open PowerShell in the `FINORA` project folder:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` and replace `YOUR_MYSQL_PASSWORD` with your actual MySQL password. If your MySQL root account has no password, leave the password section empty, e.g. `mysql+pymysql://root:@localhost/finora_db?charset=utf8mb4`.

Start the backend:

```powershell
python app.py
```

The API runs at `http://127.0.0.1:5000`. It creates the application tables and default transaction categories automatically.

## 3. Start the React frontend
Open a second PowerShell terminal in the project root:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal, normally `http://localhost:5173`.

## 4. First use
Register a new account. Add income and expense transactions. Then create category budgets, savings goals and subscriptions. Dashboard data is calculated from the MySQL records.

## API overview
- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/me`
- `GET /api/categories?kind=expense`
- `GET|POST /api/transactions`
- `PUT|DELETE /api/transactions/<id>`
- `GET /api/dashboard?month=YYYY-MM`
- `GET|POST /api/budgets`
- `GET|POST /api/goals`
- `DELETE /api/goals/<id>`
- `GET|POST /api/subscriptions`
- `DELETE /api/subscriptions/<id>`

## Notes
- Never commit `.env`, passwords, or JWT secrets to GitHub.
- Change the development secrets before deploying.
- This is an educational project. Use a production WSGI server and HTTPS before public deployment.
