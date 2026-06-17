import os
from functools import wraps

from flask import Flask, g, redirect, session, url_for, flash

from config import Config
from .extensions import db

_STATIC = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "public",
    "static",
)


def create_app(config_class=Config):
    app = Flask(__name__, static_folder=_STATIC)
    app.config.from_object(config_class)

    db.init_app(app)

    from . import models  # noqa: F401  (register models)

    # ---- request-scoped current user -------------------------------------
    @app.before_request
    def load_current_user():
        from .models import User

        g.user = None
        uid = session.get("user_id")
        if uid:
            g.user = db.session.get(User, uid)

    @app.context_processor
    def inject_user():
        user = g.get("user")
        notifications = []
        if user:
            from .services import build_notifications

            try:
                notifications = build_notifications(user)
            except Exception:
                notifications = []
        return {"current_user": user, "notifications": notifications}

    # ---- blueprints ------------------------------------------------------
    from .auth import bp as auth_bp
    from .employee import bp as employee_bp
    from .hr import bp as hr_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(employee_bp)
    app.register_blueprint(hr_bp)

    @app.route("/")
    def index():
        if not g.get("user"):
            return redirect(url_for("auth.login"))
        if g.user.role == "hr":
            return redirect(url_for("hr.dashboard"))
        return redirect(url_for("employee.dashboard"))

    return app


# --------------------------------------------------------------------------
# Auth decorators
# --------------------------------------------------------------------------
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.get("user"):
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not g.get("user"):
                return redirect(url_for("auth.login"))
            if g.user.role not in roles:
                flash("Anda tidak memiliki akses ke halaman tersebut.", "error")
                home = "hr.dashboard" if g.user.role == "hr" else "employee.dashboard"
                return redirect(url_for(home))
            return view(*args, **kwargs)

        return wrapped

    return decorator
