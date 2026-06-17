from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from . import login_required
from .akhlak import AKHLAK_KEYS, AKHLAK_LABELS, AKHLAK_QUESTIONS, LIKERT_SCALE
from .extensions import db
from .models import Employee, Evaluation, Score
from .services import (
    active_period,
    employee_history,
    employee_value_averages,
    evaluator_count,
    overall_score,
    pending_targets,
)

bp = Blueprint("employee", __name__)

PAGE_SIZE = 3  # questions per survey page


def _me():
    if not g.user.employee:
        abort(403, "Akun ini tidak terhubung ke data karyawan.")
    return g.user.employee


@bp.route("/dashboard")
@login_required
def dashboard():
    me = _me()
    period = active_period()
    score = overall_score(me.id, period.id if period else None)
    values = employee_value_averages(me.id, period.id if period else None)
    pending = pending_targets(me.id, period.id) if period else []
    return render_template(
        "employee/dashboard.html",
        me=me,
        period=period,
        score=score,
        values=values,
        labels=AKHLAK_LABELS,
        keys=AKHLAK_KEYS,
        pending_count=len(pending),
        raters=evaluator_count(me.id, period.id if period else None),
    )


@bp.route("/penilaian")
@login_required
def penilaian_list():
    me = _me()
    period = active_period()
    if not period:
        return render_template("employee/penilaian_list.html", period=None, items=[])

    done_ids = {
        e.target_id
        for e in Evaluation.query.filter_by(evaluator_id=me.id, period_id=period.id)
    }
    employees = Employee.active().order_by(Employee.name).all()
    items = [
        {"employee": e, "done": e.id in done_ids, "is_self": e.id == me.id}
        for e in employees
    ]
    return render_template(
        "employee/penilaian_list.html", period=period, items=items
    )


@bp.route("/penilaian/<int:target_id>", methods=["GET", "POST"])
@login_required
def penilaian_form(target_id):
    me = _me()
    period = active_period()
    if not period:
        flash("Belum ada periode penilaian yang aktif.", "error")
        return redirect(url_for("employee.penilaian_list"))

    target = Employee.query.get_or_404(target_id)
    if not target.is_active:
        flash("Karyawan tersebut sudah tidak aktif.", "error")
        return redirect(url_for("employee.penilaian_list"))
    existing = Evaluation.query.filter_by(
        evaluator_id=me.id, target_id=target.id, period_id=period.id
    ).first()
    if existing:
        flash(f"Anda sudah menilai {target.name} pada periode ini.", "info")
        return redirect(url_for("employee.penilaian_list"))

    page = int(request.args.get("page", 1))
    total_pages = (len(AKHLAK_QUESTIONS) + PAGE_SIZE - 1) // PAGE_SIZE
    page = max(1, min(page, total_pages))
    draft_key = f"draft_{period.id}_{target.id}"

    if request.method == "POST":
        draft = session.get(draft_key, {})
        start = (page - 1) * PAGE_SIZE
        for q in AKHLAK_QUESTIONS[start : start + PAGE_SIZE]:
            val = request.form.get(q["key"])
            if not val:
                flash("Mohon jawab semua pertanyaan pada halaman ini.", "error")
                session[draft_key] = draft
                return redirect(
                    url_for("employee.penilaian_form", target_id=target.id, page=page)
                )
            draft[q["key"]] = int(val)
        session[draft_key] = draft

        if request.form.get("action") == "next" and page < total_pages:
            return redirect(
                url_for("employee.penilaian_form", target_id=target.id, page=page + 1)
            )
        if request.form.get("action") == "back" and page > 1:
            return redirect(
                url_for("employee.penilaian_form", target_id=target.id, page=page - 1)
            )

        # final submit
        if len(draft) < len(AKHLAK_KEYS):
            flash("Mohon lengkapi seluruh penilaian.", "error")
            return redirect(
                url_for("employee.penilaian_form", target_id=target.id, page=1)
            )
        evaluation = Evaluation(
            period_id=period.id, evaluator_id=me.id, target_id=target.id
        )
        db.session.add(evaluation)
        db.session.flush()
        for key, score in draft.items():
            db.session.add(
                Score(evaluation_id=evaluation.id, value_key=key, score=score)
            )
        db.session.commit()
        session.pop(draft_key, None)
        flash(f"Penilaian untuk {target.name} berhasil disimpan.", "success")
        return redirect(url_for("employee.penilaian_list"))

    start = (page - 1) * PAGE_SIZE
    questions = AKHLAK_QUESTIONS[start : start + PAGE_SIZE]
    draft = session.get(draft_key, {})
    return render_template(
        "employee/penilaian_form.html",
        target=target,
        period=period,
        questions=questions,
        scale=LIKERT_SCALE,
        page=page,
        total_pages=total_pages,
        draft=draft,
    )


@bp.route("/hasil")
@login_required
def hasil():
    me = _me()
    period = active_period()
    score = overall_score(me.id, period.id if period else None)
    values = employee_value_averages(me.id, period.id if period else None)
    history = employee_history(me.id)
    return render_template(
        "employee/hasil.html",
        me=me,
        period=period,
        score=score,
        values=values,
        keys=AKHLAK_KEYS,
        labels=AKHLAK_LABELS,
        history=history,
        raters=evaluator_count(me.id, period.id if period else None),
    )


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    # Available to every role. HR accounts may not be linked to an employee.
    me = g.user.employee
    if request.method == "POST" and me:
        me.name = request.form.get("name", me.name).strip()
        me.email = request.form.get("email", me.email)
        me.phone = request.form.get("phone", me.phone)
        me.jabatan = request.form.get("jabatan", me.jabatan)
        me.department = request.form.get("department", me.department)
        db.session.commit()
        flash("Profil berhasil diperbarui.", "success")
        return redirect(url_for("employee.profile"))
    return render_template("employee/profile.html", me=me, account=g.user)
