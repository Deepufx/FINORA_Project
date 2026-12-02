import os
from datetime import datetime, date
from decimal import Decimal
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import (
    JWTManager, create_access_token, jwt_required, get_jwt_identity
)
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func

load_dotenv()
app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-change-me")
app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY", "dev-jwt-change-me")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://root:password@localhost/finora_db?charset=utf8mb4"
)
jwt = JWTManager(app)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
CORS(app, resources={r"/api/*": {"origins": os.getenv("FRONTEND_URL", "http://localhost:5173")}})
db = SQLAlchemy(app)

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Category(db.Model):
    __tablename__ = "categories"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), unique=True, nullable=False)
    kind = db.Column(db.Enum("income", "expense", name="category_kind"), nullable=False)


class Transaction(db.Model):
    __tablename__ = "transactions"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    kind = db.Column(db.Enum("income", "expense", name="transaction_kind"), nullable=False)
    transaction_date = db.Column(db.Date, nullable=False, default=date.today)
    payment_method = db.Column(db.String(40), default="UPI")
    note = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    category = db.relationship("Category")


class Budget(db.Model):
    __tablename__ = "budgets"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    month = db.Column(db.String(7), nullable=False)  # YYYY-MM
    limit_amount = db.Column(db.Numeric(12, 2), nullable=False)
    category = db.relationship("Category")
    __table_args__ = (db.UniqueConstraint("user_id", "category_id", "month", name="uq_user_category_month"),)


class SavingsGoal(db.Model):
    __tablename__ = "savings_goals"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    target_amount = db.Column(db.Numeric(12, 2), nullable=False)
    saved_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    target_date = db.Column(db.Date, nullable=True)


class Subscription(db.Model):
    __tablename__ = "subscriptions"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    billing_cycle = db.Column(db.String(20), default="Monthly")
    next_payment = db.Column(db.Date, nullable=True)


def money(value):
    return float(value or 0)


def transaction_json(t):
    return {
        "id": t.id, "title": t.title, "amount": money(t.amount),
        "kind": t.kind, "date": t.transaction_date.isoformat(),
        "category": t.category.name if t.category else "Other",
        "category_id": t.category_id, "payment_method": t.payment_method,
        "note": t.note or ""
    }


def seed_categories():
    if Category.query.count() == 0:
        rows = [
            ("Food", "expense"), ("Transport", "expense"), ("Shopping", "expense"),
            ("Education", "expense"), ("Bills", "expense"), ("Health", "expense"),
            ("Entertainment", "expense"), ("Other", "expense"),
            ("Salary", "income"), ("Freelance", "income"), ("Gift", "income"),
            ("Investment", "income")
        ]
        for name, kind in rows:
            db.session.add(Category(name=name, kind=kind))
        db.session.commit()


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "application": "FINORA"})


@app.post("/api/auth/register")
def register():
    data = request.get_json() or {}
    name, email, password = (data.get("name") or "").strip(), (data.get("email") or "").strip().lower(), data.get("password") or ""
    if not name or not email or len(password) < 8:
        return jsonify({"message": "Enter your name, email and a password of at least 8 characters."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"message": "An account with this email already exists."}), 409
    user = User(name=name, email=email, password_hash=generate_password_hash(password))
    db.session.add(user)
    db.session.commit()
    token = create_access_token(identity=str(user.id))
    return jsonify({"token": token, "user": {"id": user.id, "name": user.name, "email": user.email}}), 201


@app.post("/api/auth/login")
def login():
    try:
        data = request.get_json(silent=True) or {}

        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""

        if not email or not password:
            return jsonify({
                "message": "Email and password are required."
            }), 400

        user = User.query.filter_by(email=email).first()

        if not user:
            return jsonify({
                "message": "Invalid email or password."
            }), 401

        if not check_password_hash(user.password_hash, password):
            return jsonify({
                "message": "Invalid email or password."
            }), 401

        token = create_access_token(identity=str(user.id))

        return jsonify({
            "token": token,
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email
            }
        }), 200

    except Exception:
        app.logger.exception("Login API failed")
        return jsonify({
            "message": "An internal login error occurred."
        }), 500

@app.get("/api/me")
@jwt_required()
def me():
    user = db.session.get(User, int(get_jwt_identity()))
    return jsonify({"id": user.id, "name": user.name, "email": user.email})


@app.get("/api/categories")
@jwt_required()
def categories():
    kind = request.args.get("kind")
    query = Category.query
    if kind in ("income", "expense"):
        query = query.filter_by(kind=kind)
    return jsonify([{"id": c.id, "name": c.name, "kind": c.kind} for c in query.order_by(Category.name).all()])


@app.route("/api/transactions", methods=["GET", "POST"])
@jwt_required()
def transactions():
    uid = int(get_jwt_identity())
    if request.method == "GET":
        query = Transaction.query.filter_by(user_id=uid)
        kind = request.args.get("kind")
        if kind in ("income", "expense"):
            query = query.filter_by(kind=kind)
        return jsonify([transaction_json(t) for t in query.order_by(Transaction.transaction_date.desc(), Transaction.id.desc()).all()])

    data = request.get_json() or {}
    try:
        amount = Decimal(str(data.get("amount", "0")))
        category_id = int(data.get("category_id"))
        tx_date = date.fromisoformat(data.get("date") or date.today().isoformat())
        kind = data.get("kind")
        category = db.session.get(Category, category_id)
        if amount <= 0 or not category or kind not in ("income", "expense") or category.kind != kind or not (data.get("title") or "").strip():
            raise ValueError()
    except (ValueError, TypeError, ArithmeticError):
        return jsonify({"message": "Please provide a title, valid amount, date, type and matching category."}), 400

    tx = Transaction(
        user_id=uid, category_id=category_id, title=data["title"].strip(),
        amount=amount, kind=kind, transaction_date=tx_date,
        payment_method=data.get("payment_method", "UPI"), note=data.get("note", "")
    )
    db.session.add(tx)
    db.session.commit()
    return jsonify(transaction_json(tx)), 201


@app.route("/api/transactions/<int:tx_id>", methods=["PUT", "DELETE"])
@jwt_required()
def transaction_detail(tx_id):
    tx = Transaction.query.filter_by(id=tx_id, user_id=int(get_jwt_identity())).first_or_404()
    if request.method == "DELETE":
        db.session.delete(tx)
        db.session.commit()
        return jsonify({"message": "Transaction deleted."})
    data = request.get_json() or {}
    try:
        amount = Decimal(str(data.get("amount", tx.amount)))
        category_id = int(data.get("category_id", tx.category_id))
        kind = data.get("kind", tx.kind)
        category = db.session.get(Category, category_id)
        if amount <= 0 or not category or category.kind != kind or kind not in ("income", "expense"):
            raise ValueError()
        tx.title = (data.get("title") or tx.title).strip()
        tx.amount, tx.category_id, tx.kind = amount, category_id, kind
        tx.transaction_date = date.fromisoformat(data.get("date", tx.transaction_date.isoformat()))
        tx.payment_method = data.get("payment_method", tx.payment_method)
        tx.note = data.get("note", tx.note)
        db.session.commit()
        return jsonify(transaction_json(tx))
    except (ValueError, TypeError, ArithmeticError):
        return jsonify({"message": "Invalid transaction details."}), 400


@app.get("/api/dashboard")
@jwt_required()
def dashboard():
    uid = int(get_jwt_identity())
    month = request.args.get("month", date.today().strftime("%Y-%m"))
    start = date.fromisoformat(month + "-01")
    end = date(start.year + (start.month == 12), 1 if start.month == 12 else start.month + 1, 1)
    base = Transaction.query.filter(Transaction.user_id == uid, Transaction.transaction_date >= start, Transaction.transaction_date < end)
    income = money(db.session.query(func.sum(Transaction.amount)).filter(base.whereclause, Transaction.kind == "income").scalar())
    expenses = money(db.session.query(func.sum(Transaction.amount)).filter(base.whereclause, Transaction.kind == "expense").scalar())
    category_rows = db.session.query(Category.name, func.sum(Transaction.amount)).join(Transaction, Transaction.category_id == Category.id).filter(
        Transaction.user_id == uid, Transaction.kind == "expense",
        Transaction.transaction_date >= start, Transaction.transaction_date < end
    ).group_by(Category.name).all()
    recent = base.order_by(Transaction.transaction_date.desc(), Transaction.id.desc()).limit(6).all()
    return jsonify({
        "income": income, "expenses": expenses, "balance": income - expenses,
        "savings_rate": round(((income - expenses) / income) * 100, 1) if income else 0,
        "category_spending": [{"name": n, "value": money(v)} for n, v in category_rows],
        "recent_transactions": [transaction_json(t) for t in recent],
        "month": month
    })


@app.route("/api/budgets", methods=["GET", "POST"])
@jwt_required()
def budgets():
    uid = int(get_jwt_identity())
    if request.method == "GET":
        month = request.args.get("month", date.today().strftime("%Y-%m"))
        rows = Budget.query.filter_by(user_id=uid, month=month).all()
        result = []
        for b in rows:
            spent = db.session.query(func.sum(Transaction.amount)).filter(
                Transaction.user_id == uid, Transaction.category_id == b.category_id,
                Transaction.kind == "expense",
                Transaction.transaction_date >= date.fromisoformat(month + "-01"),
                Transaction.transaction_date < date.fromisoformat(
                    (date.fromisoformat(month + "-01").replace(day=28) + __import__("datetime").timedelta(days=4)).replace(day=1).isoformat()
                )
            ).scalar()
            result.append({"id": b.id, "category": b.category.name, "category_id": b.category_id,
                           "limit": money(b.limit_amount), "spent": money(spent), "month": b.month})
        return jsonify(result)
    data = request.get_json() or {}
    try:
        category_id, limit_amount = int(data["category_id"]), Decimal(str(data["limit"]))
        month = data.get("month", date.today().strftime("%Y-%m"))
        category = db.session.get(Category, category_id)
        if not category or category.kind != "expense" or limit_amount <= 0 or len(month) != 7:
            raise ValueError()
        existing = Budget.query.filter_by(user_id=uid, category_id=category_id, month=month).first()
        if existing:
            existing.limit_amount = limit_amount
            budget = existing
        else:
            budget = Budget(user_id=uid, category_id=category_id, month=month, limit_amount=limit_amount)
            db.session.add(budget)
        db.session.commit()
        return jsonify({"id": budget.id, "message": "Budget saved."}), 201
    except (KeyError, ValueError, TypeError, ArithmeticError):
        return jsonify({"message": "Enter a valid expense category, month and budget amount."}), 400


@app.route("/api/goals", methods=["GET", "POST"])
@jwt_required()
def goals():
    uid = int(get_jwt_identity())
    if request.method == "GET":
        rows = SavingsGoal.query.filter_by(user_id=uid).order_by(SavingsGoal.id.desc()).all()
        return jsonify([{"id": g.id, "title": g.title, "target": money(g.target_amount),
                         "saved": money(g.saved_amount), "target_date": g.target_date.isoformat() if g.target_date else None} for g in rows])
    data = request.get_json() or {}
    try:
        target, saved = Decimal(str(data.get("target", 0))), Decimal(str(data.get("saved", 0)))
        if not data.get("title") or target <= 0 or saved < 0:
            raise ValueError()
        goal = SavingsGoal(user_id=uid, title=data["title"].strip(), target_amount=target, saved_amount=saved,
                           target_date=date.fromisoformat(data["target_date"]) if data.get("target_date") else None)
        db.session.add(goal)
        db.session.commit()
        return jsonify({"id": goal.id, "message": "Savings goal created."}), 201
    except (ValueError, TypeError, ArithmeticError):
        return jsonify({"message": "Enter a valid goal name and amounts."}), 400


@app.delete("/api/goals/<int:goal_id>")
@jwt_required()
def delete_goal(goal_id):
    goal = SavingsGoal.query.filter_by(id=goal_id, user_id=int(get_jwt_identity())).first_or_404()
    db.session.delete(goal)
    db.session.commit()
    return jsonify({"message": "Goal deleted."})


@app.route("/api/subscriptions", methods=["GET", "POST"])
@jwt_required()
def subscriptions():
    uid = int(get_jwt_identity())
    if request.method == "GET":
        rows = Subscription.query.filter_by(user_id=uid).order_by(Subscription.id.desc()).all()
        return jsonify([{"id": s.id, "name": s.name, "amount": money(s.amount), "billing_cycle": s.billing_cycle,
                         "next_payment": s.next_payment.isoformat() if s.next_payment else None} for s in rows])
    data = request.get_json() or {}
    try:
        amount = Decimal(str(data.get("amount", 0)))
        if not data.get("name") or amount <= 0:
            raise ValueError()
        sub = Subscription(user_id=uid, name=data["name"].strip(), amount=amount,
                           billing_cycle=data.get("billing_cycle", "Monthly"),
                           next_payment=date.fromisoformat(data["next_payment"]) if data.get("next_payment") else None)
        db.session.add(sub)
        db.session.commit()
        return jsonify({"id": sub.id, "message": "Subscription saved."}), 201
    except (ValueError, TypeError, ArithmeticError):
        return jsonify({"message": "Enter a valid subscription and amount."}), 400


@app.delete("/api/subscriptions/<int:sub_id>")
@jwt_required()
def delete_subscription(sub_id):
    sub = Subscription.query.filter_by(id=sub_id, user_id=int(get_jwt_identity())).first_or_404()
    db.session.delete(sub)
    db.session.commit()
    return jsonify({"message": "Subscription deleted."})


with app.app_context():
    db.create_all()
    seed_categories()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
