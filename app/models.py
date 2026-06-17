from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


class Employee(db.Model):
    __tablename__ = "employees"

    id = db.Column(db.Integer, primary_key=True)
    nip = db.Column(db.String(32), unique=True)
    name = db.Column(db.String(120), nullable=False)
    jabatan = db.Column(db.String(120))          # position
    department = db.Column(db.String(120))       # division / departemen
    email = db.Column(db.String(120))
    phone = db.Column(db.String(40))
    join_date = db.Column(db.Date)
    # Soft delete: deactivated employees are hidden from current lists but
    # their historical evaluations/scores are preserved.
    is_active = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.true()
    )

    user = db.relationship("User", back_populates="employee", uselist=False)

    @classmethod
    def active(cls):
        """Query scoped to employees that have not been soft-deleted."""
        return cls.query.filter_by(is_active=True)

    @property
    def initials(self):
        parts = [p for p in (self.name or "").split() if p]
        return "".join(p[0] for p in parts[:2]).upper() or "?"


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # hr | karyawan | ceo
    employee_id = db.Column(db.Integer, db.ForeignKey("employees.id"))

    employee = db.relationship("Employee", back_populates="user")

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)

    @property
    def display_name(self):
        return self.employee.name if self.employee else self.username


class Period(db.Model):
    __tablename__ = "periods"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)   # e.g. "Q1 2026"
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    # active | incoming | completed
    status = db.Column(db.String(20), default="incoming")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    evaluations = db.relationship("Evaluation", back_populates="period")


class Evaluation(db.Model):
    """One submitted assessment of a target employee by an evaluator."""

    __tablename__ = "evaluations"
    __table_args__ = (
        db.UniqueConstraint(
            "period_id", "evaluator_id", "target_id", name="uq_eval"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    period_id = db.Column(db.Integer, db.ForeignKey("periods.id"), nullable=False)
    evaluator_id = db.Column(
        db.Integer, db.ForeignKey("employees.id"), nullable=False
    )
    target_id = db.Column(
        db.Integer, db.ForeignKey("employees.id"), nullable=False
    )
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)

    period = db.relationship("Period", back_populates="evaluations")
    evaluator = db.relationship("Employee", foreign_keys=[evaluator_id])
    target = db.relationship("Employee", foreign_keys=[target_id])
    scores = db.relationship(
        "Score", back_populates="evaluation", cascade="all, delete-orphan"
    )

    @property
    def is_self(self):
        return self.evaluator_id == self.target_id


class Score(db.Model):
    __tablename__ = "scores"

    id = db.Column(db.Integer, primary_key=True)
    evaluation_id = db.Column(
        db.Integer, db.ForeignKey("evaluations.id"), nullable=False
    )
    value_key = db.Column(db.String(20), nullable=False)  # amanah, kompeten...
    score = db.Column(db.Integer, nullable=False)         # 1-5

    evaluation = db.relationship("Evaluation", back_populates="scores")
