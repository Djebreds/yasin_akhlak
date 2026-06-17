from datetime import datetime

from flask import (
    Blueprint,
    Response,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from . import role_required
from .akhlak import AKHLAK_KEYS, AKHLAK_LABELS
from .extensions import db
from .models import Employee, Evaluation, Period, User
from .reports import build_report
from .services import (
    active_period,
    departments,
    gap_analysis,
    jabatans,
    monitoring_progress,
    overall_score,
)

bp = Blueprint("hr", __name__, url_prefix="/hr")


def _parse_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@bp.route("/dashboard")
@role_required("hr")
def dashboard():
    period = active_period()
    stats = {
        "employees": Employee.active().count(),
        "periods": Period.query.count(),
        "active": Period.query.filter_by(status="active").count(),
        "evaluations": Evaluation.query.count(),
    }
    mon = monitoring_progress(period_id=period.id if period else None)
    return render_template(
        "hr/dashboard.html", period=period, stats=stats, monitoring=mon
    )


# ---------------------------------------------------------------------------
# Employee management (CRUD + filter by jabatan)
# ---------------------------------------------------------------------------
@bp.route("/karyawan")
@role_required("hr")
def employees():
    jabatan = request.args.get("jabatan") or ""
    q = request.args.get("q") or ""
    show = request.args.get("show") or "active"  # active | inactive | all
    query = Employee.query
    if show == "active":
        query = query.filter_by(is_active=True)
    elif show == "inactive":
        query = query.filter_by(is_active=False)
    if jabatan:
        query = query.filter_by(jabatan=jabatan)
    if q:
        query = query.filter(Employee.name.ilike(f"%{q}%"))
    items = query.order_by(Employee.name).all()
    return render_template(
        "hr/employees.html",
        items=items,
        jabatans=jabatans(),
        departments=departments(),
        selected_jabatan=jabatan,
        q=q,
        show=show,
        inactive_count=Employee.query.filter_by(is_active=False).count(),
    )


@bp.route("/karyawan/new", methods=["POST"])
@role_required("hr")
def employee_create():
    emp = Employee(
        nip=request.form.get("nip"),
        name=request.form.get("name", "").strip(),
        jabatan=request.form.get("jabatan"),
        department=request.form.get("department"),
        email=request.form.get("email"),
        phone=request.form.get("phone"),
        join_date=_parse_date(request.form.get("join_date")),
    )
    if not emp.name:
        flash("Nama karyawan wajib diisi.", "error")
        return redirect(url_for("hr.employees"))
    db.session.add(emp)
    db.session.flush()

    # optionally create a login account
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""
    if username and password:
        user = User(username=username, role=request.form.get("role") or "karyawan",
                    employee_id=emp.id)
        user.set_password(password)
        db.session.add(user)
    db.session.commit()
    flash("Karyawan berhasil ditambahkan.", "success")
    return redirect(url_for("hr.employees"))


@bp.route("/karyawan/<int:emp_id>/edit", methods=["POST"])
@role_required("hr")
def employee_update(emp_id):
    emp = Employee.query.get_or_404(emp_id)
    emp.nip = request.form.get("nip")
    emp.name = request.form.get("name", emp.name).strip()
    emp.jabatan = request.form.get("jabatan")
    emp.department = request.form.get("department")
    emp.email = request.form.get("email")
    emp.phone = request.form.get("phone")
    emp.join_date = _parse_date(request.form.get("join_date")) or emp.join_date
    db.session.commit()
    flash("Data karyawan diperbarui.", "success")
    return redirect(url_for("hr.employees"))


@bp.route("/karyawan/<int:emp_id>/delete", methods=["POST"])
@role_required("hr")
def employee_delete(emp_id):
    # Soft delete: keep the row (and its historical evaluations/scores) but
    # hide the employee from current lists and block their login.
    emp = Employee.query.get_or_404(emp_id)
    emp.is_active = False
    db.session.commit()
    flash(f"Karyawan {emp.name} dinonaktifkan.", "success")
    return redirect(url_for("hr.employees", show=request.args.get("show", "")))


@bp.route("/karyawan/<int:emp_id>/restore", methods=["POST"])
@role_required("hr")
def employee_restore(emp_id):
    emp = Employee.query.get_or_404(emp_id)
    emp.is_active = True
    db.session.commit()
    flash(f"Karyawan {emp.name} diaktifkan kembali.", "success")
    return redirect(url_for("hr.employees", show=request.args.get("show", "")))


# ---------------------------------------------------------------------------
# Periode Penilaian
# ---------------------------------------------------------------------------
@bp.route("/periode")
@role_required("hr")
def periods():
    items = Period.query.order_by(Period.start_date.desc().nullslast()).all()
    stats = {
        "active": Period.query.filter_by(status="active").count(),
        "incoming": Period.query.filter_by(status="incoming").count(),
        "completed": Period.query.filter_by(status="completed").count(),
        "total": Period.query.count(),
    }
    return render_template("hr/periods.html", items=items, stats=stats)


@bp.route("/periode/new", methods=["POST"])
@role_required("hr")
def period_create():
    name = (request.form.get("name") or "").strip()
    if not name:
        flash("Nama periode wajib diisi.", "error")
        return redirect(url_for("hr.periods"))
    p = Period(
        name=name,
        start_date=_parse_date(request.form.get("start_date")),
        end_date=_parse_date(request.form.get("end_date")),
        status=request.form.get("status") or "incoming",
    )
    db.session.add(p)
    db.session.commit()
    flash("Periode penilaian dibuat.", "success")
    return redirect(url_for("hr.periods"))


@bp.route("/periode/<int:pid>/status", methods=["POST"])
@role_required("hr")
def period_status(pid):
    p = Period.query.get_or_404(pid)
    new_status = request.form.get("status")
    if new_status == "active":
        # only one active period at a time
        Period.query.filter_by(status="active").update({"status": "completed"})
        p.status = "active"
    elif new_status in ("incoming", "completed"):
        p.status = new_status
    db.session.commit()
    flash(f"Status periode '{p.name}' diperbarui menjadi {p.status}.", "success")
    return redirect(url_for("hr.periods"))


@bp.route("/periode/<int:pid>/delete", methods=["POST"])
@role_required("hr")
def period_delete(pid):
    p = Period.query.get_or_404(pid)
    if p.evaluations:
        flash("Periode memiliki data penilaian dan tidak dapat dihapus.", "error")
        return redirect(url_for("hr.periods"))
    db.session.delete(p)
    db.session.commit()
    flash("Periode dihapus.", "success")
    return redirect(url_for("hr.periods"))


# ---------------------------------------------------------------------------
# Monitoring
# ---------------------------------------------------------------------------
@bp.route("/monitoring")
@role_required("hr")
def monitoring():
    dept = request.args.get("department") or ""
    pid = request.args.get("period_id", type=int)
    period = db.session.get(Period, pid) if pid else active_period()
    mon = monitoring_progress(
        department=dept or None, period_id=period.id if period else None
    )
    return render_template(
        "hr/monitoring.html",
        monitoring=mon,
        departments=departments(),
        periods=Period.query.order_by(Period.start_date.desc().nullslast()).all(),
        selected_dept=dept,
        selected_period=period,
    )


@bp.route("/monitoring/remind", methods=["POST"])
@role_required("hr")
def monitoring_remind():
    dept = request.form.get("department") or ""
    pid = request.form.get("period_id", type=int)
    mon = monitoring_progress(department=dept or None, period_id=pid)
    pending = sum(
        1
        for g in mon["groups"]
        for row in g["employees"]
        if not row["complete"]
    )
    flash(
        f"Pengingat berhasil dikirim ke {pending} karyawan yang belum "
        "menyelesaikan penilaian.",
        "success",
    )
    return redirect(
        url_for("hr.monitoring", department=dept, period_id=pid)
    )


# ---------------------------------------------------------------------------
# Gap Analysis
# ---------------------------------------------------------------------------
@bp.route("/gap-analysis")
@role_required("hr")
def gap():
    dept = request.args.get("department") or ""
    pid = request.args.get("period_id", type=int)
    period = db.session.get(Period, pid) if pid else active_period()
    analysis = gap_analysis(
        department=dept or None, period_id=period.id if period else None
    )
    return render_template(
        "hr/gap.html",
        analysis=analysis,
        departments=departments(),
        periods=Period.query.order_by(Period.start_date.desc().nullslast()).all(),
        selected_dept=dept,
        selected_period=period,
    )


# ---------------------------------------------------------------------------
# Laporan (PDF)
# ---------------------------------------------------------------------------
@bp.route("/laporan")
@role_required("hr")
def reports():
    pid = request.args.get("period_id", type=int)
    period = db.session.get(Period, pid) if pid else active_period()
    return render_template(
        "hr/reports.html",
        periods=Period.query.order_by(Period.start_date.desc().nullslast()).all(),
        selected_period=period,
    )


@bp.route("/laporan/<kind>.pdf")
@role_required("hr")
def report_download(kind):
    pid = request.args.get("period_id", type=int)
    period = db.session.get(Period, pid) if pid else active_period()
    if kind not in ("individu", "divisi", "talent", "idp"):
        flash("Jenis laporan tidak dikenali.", "error")
        return redirect(url_for("hr.reports"))
    pdf_bytes = build_report(kind, period)
    filename = f"laporan_{kind}_{(period.name if period else 'all').replace(' ', '_')}.pdf"
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
