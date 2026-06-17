"""Aggregation helpers for scores, gap analysis and monitoring."""

from sqlalchemy import func

from .akhlak import AKHLAK_KEYS, AKHLAK_LABELS, IDP_RECOMMENDATIONS
from .extensions import db
from .models import Employee, Evaluation, Period, Score


def active_period():
    return Period.query.filter_by(status="active").order_by(Period.id.desc()).first()


def _received_query(target_id, period_id=None, exclude_self=True):
    q = (
        db.session.query(Score.value_key, func.avg(Score.score), func.count(Score.id))
        .join(Evaluation, Score.evaluation_id == Evaluation.id)
        .filter(Evaluation.target_id == target_id)
    )
    if exclude_self:
        q = q.filter(Evaluation.evaluator_id != Evaluation.target_id)
    if period_id:
        q = q.filter(Evaluation.period_id == period_id)
    return q.group_by(Score.value_key)


def employee_value_averages(target_id, period_id=None, exclude_self=True):
    """Return {value_key: avg_score} for assessments received by an employee."""
    rows = _received_query(target_id, period_id, exclude_self).all()
    return {key: round(float(avg), 2) for key, avg, _ in rows}


def overall_score(target_id, period_id=None):
    """Average across all AKHLAK values, on a 0-100 scale."""
    averages = employee_value_averages(target_id, period_id)
    if not averages:
        return None
    mean = sum(averages.values()) / len(averages)
    return round(mean / 5 * 100, 1)


def evaluator_count(target_id, period_id=None):
    q = (
        db.session.query(func.count(func.distinct(Evaluation.evaluator_id)))
        .filter(Evaluation.target_id == target_id)
        .filter(Evaluation.evaluator_id != Evaluation.target_id)
    )
    if period_id:
        q = q.filter(Evaluation.period_id == period_id)
    return q.scalar() or 0


def employee_history(target_id):
    """Per-period overall score history for an employee (completed/active)."""
    periods = Period.query.order_by(Period.start_date).all()
    history = []
    for p in periods:
        score = overall_score(target_id, p.id)
        if score is not None:
            history.append({"period": p, "score": score})
    return history


def gap_analysis(department=None, period_id=None):
    """Compare self-assessment vs. assessment-by-others per AKHLAK value.

    Returns rows sorted by largest gap (others - self), plus IDP suggestions.
    """
    emp_ids = None
    if department:
        emp_ids = [
            e.id
            for e in Employee.active().filter_by(department=department).all()
        ]

    def avg_map(self_eval):
        q = (
            db.session.query(Score.value_key, func.avg(Score.score))
            .join(Evaluation, Score.evaluation_id == Evaluation.id)
        )
        if self_eval:
            q = q.filter(Evaluation.evaluator_id == Evaluation.target_id)
        else:
            q = q.filter(Evaluation.evaluator_id != Evaluation.target_id)
        if period_id:
            q = q.filter(Evaluation.period_id == period_id)
        if emp_ids is not None:
            q = q.filter(Evaluation.target_id.in_(emp_ids or [-1]))
        return {k: float(v) for k, v in q.group_by(Score.value_key).all()}

    self_avg = avg_map(True)
    others_avg = avg_map(False)

    rows = []
    for key in AKHLAK_KEYS:
        s = self_avg.get(key, 0.0)
        o = others_avg.get(key, 0.0)
        # Gap expressed as a percentage-point difference on the 0-100 scale.
        gap = round((o - s) / 5 * 100)
        rows.append(
            {
                "key": key,
                "label": AKHLAK_LABELS[key],
                "self": round(s, 2),
                "others": round(o, 2),
                "others_pct": round(o / 5 * 100),
                "self_pct": round(s / 5 * 100),
                "gap": gap,
            }
        )

    ranked = sorted(rows, key=lambda r: r["gap"], reverse=True)
    top = [r for r in ranked if r["others"] or r["self"]][:3]
    recommendations = [
        {
            "no": i + 1,
            "title": IDP_RECOMMENDATIONS[r["key"]],
            "detail": f"Meningkatkan skor {r['label']} dalam 6 bulan",
            "value": r["label"],
        }
        for i, r in enumerate(top)
    ]
    biggest = ", ".join(r["label"] for r in top[:2]) if top else "-"
    return {"rows": rows, "recommendations": recommendations, "biggest": biggest}


def monitoring_progress(department=None, period_id=None):
    """Per-department submission progress for a period.

    Expected submissions = each employee assesses every *other* employee.
    """
    period = db.session.get(Period, period_id) if period_id else active_period()
    employees = Employee.active()
    if department:
        employees = employees.filter_by(department=department)
    employees = employees.all()
    total_emp = Employee.active().count()

    groups = {}
    for emp in employees:
        dept = emp.department or "Tanpa Departemen"
        groups.setdefault(dept, {"employees": [], "submitted": 0, "expected": 0})
        # how many distinct targets this employee has assessed in the period
        done = 0
        if period:
            done = (
                db.session.query(func.count(func.distinct(Evaluation.target_id)))
                .filter(Evaluation.evaluator_id == emp.id)
                .filter(Evaluation.evaluator_id != Evaluation.target_id)
                .filter(Evaluation.period_id == period.id)
                .scalar()
                or 0
            )
        expected = max(total_emp - 1, 0)
        groups[dept]["employees"].append(
            {
                "employee": emp,
                "done": done,
                "expected": expected,
                "complete": expected > 0 and done >= expected,
            }
        )
        groups[dept]["submitted"] += done
        groups[dept]["expected"] += expected

    result = []
    for dept, data in sorted(groups.items()):
        pct = (
            round(data["submitted"] / data["expected"] * 100)
            if data["expected"]
            else 0
        )
        result.append({"department": dept, "pct": pct, **data})
    return {"period": period, "groups": result}


def pending_targets(evaluator_id, period_id):
    """Employees the evaluator has NOT yet assessed in the given period."""
    done = {
        r[0]
        for r in db.session.query(Evaluation.target_id)
        .filter_by(evaluator_id=evaluator_id, period_id=period_id)
        .all()
    }
    return [e for e in Employee.active().order_by(Employee.name).all() if e.id not in done]


def build_notifications(user):
    """Lightweight, role-aware notifications for the header bell."""
    from flask import url_for

    notes = []
    period = active_period()

    if not period:
        notes.append(
            {"icon": "📅", "title": "Belum ada periode aktif",
             "body": "Penilaian belum dapat dilakukan.", "url": None, "unread": False}
        )
        return notes

    if user.role in ("karyawan", "ceo") and user.employee:
        pending = pending_targets(user.employee_id, period.id)
        if pending:
            notes.append(
                {"icon": "📝",
                 "title": f"{len(pending)} penilaian belum diisi",
                 "body": f"Lengkapi penilaian untuk periode {period.name}.",
                 "url": url_for("employee.penilaian_list"), "unread": True}
            )
        else:
            notes.append(
                {"icon": "✅", "title": "Semua penilaian selesai",
                 "body": f"Terima kasih, periode {period.name} tuntas.",
                 "url": url_for("employee.hasil"), "unread": False}
            )

    if user.role == "hr":
        total = Employee.active().count()
        submitted = (
            db.session.query(func.count(func.distinct(Evaluation.evaluator_id)))
            .filter(Evaluation.period_id == period.id)
            .filter(Evaluation.evaluator_id != Evaluation.target_id)
            .scalar()
            or 0
        )
        not_started = max(total - submitted, 0)
        if not_started:
            notes.append(
                {"icon": "🔔",
                 "title": f"{not_started} karyawan belum mulai menilai",
                 "body": f"Periode {period.name}. Kirim pengingat di menu Monitoring.",
                 "url": url_for("hr.monitoring"), "unread": True}
            )

    notes.append(
        {"icon": "📅", "title": f"Periode aktif: {period.name}",
         "body": (f"{period.start_date:%d %b %Y} – {period.end_date:%d %b %Y}"
                  if period.start_date and period.end_date else "Sedang berjalan"),
         "url": None, "unread": False}
    )
    return notes


def departments():
    rows = (
        db.session.query(Employee.department)
        .filter(Employee.department.isnot(None))
        .distinct()
        .order_by(Employee.department)
        .all()
    )
    return [r[0] for r in rows]


def jabatans():
    rows = (
        db.session.query(Employee.jabatan)
        .filter(Employee.jabatan.isnot(None))
        .distinct()
        .order_by(Employee.jabatan)
        .all()
    )
    return [r[0] for r in rows]
