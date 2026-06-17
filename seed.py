"""Create schema + demo data. Usage: python seed.py [--reset]"""

import random
import sys
from datetime import date

from app import create_app
from app.akhlak import AKHLAK_KEYS
from app.extensions import db
from app.models import Employee, Evaluation, Period, Score, User

app = create_app()

EMPLOYEES = [
    # name, jabatan, department, base quality (1-5) for self / others realism
    ("Budi Santoso", "Staff Operasional", "Operasional", 4.2),
    ("Siti Aminah", "Supervisor Operasional", "Operasional", 4.6),
    ("Andi Wijaya", "Staff Keuangan", "Keuangan", 3.9),
    ("Dewi Lestari", "Manager Keuangan", "Keuangan", 4.7),
    ("Rudi Hartono", "Staff IT", "Teknologi Informasi", 4.0),
    ("Maya Putri", "Staff HRD", "Sumber Daya Manusia", 4.3),
    ("Eko Prasetyo", "Staff Teknik", "Teknik", 3.7),
    ("Rina Marlina", "Supervisor Teknik", "Teknik", 4.4),
]


def run(reset=False):
    with app.app_context():
        if reset:
            db.drop_all()
        db.create_all()

        if User.query.first():
            print("Data already present — skipping seed (use --reset to rebuild).")
            return

        # Employees ------------------------------------------------------
        emps = []
        for name, jab, dept, q in EMPLOYEES:
            e = Employee(
                nip=f"EN{random.randint(10000, 99999)}",
                name=name, jabatan=jab, department=dept,
                email=name.lower().split()[0] + "@energinusantara.co.id",
                phone="08" + "".join(random.choice("0123456789") for _ in range(10)),
                join_date=date(random.randint(2018, 2024), random.randint(1, 12), 1),
            )
            db.session.add(e)
            emps.append((e, q))

        # CEO employee record
        ceo_emp = Employee(
            nip="EN00001", name="Hendra Gunawan", jabatan="Chief Executive Officer",
            department="Direksi", email="ceo@energinusantara.co.id",
            phone="081200000001", join_date=date(2015, 1, 1),
        )
        db.session.add(ceo_emp)
        db.session.flush()

        # Users ----------------------------------------------------------
        hr_user = User(username="hr", role="hr")
        hr_user.set_password("password")
        db.session.add(hr_user)

        ceo_user = User(username="ceo", role="ceo", employee_id=ceo_emp.id)
        ceo_user.set_password("password")
        db.session.add(ceo_user)

        # first employee gets a login (budi)
        budi = emps[0][0]
        budi_user = User(username="budi", role="karyawan", employee_id=budi.id)
        budi_user.set_password("password")
        db.session.add(budi_user)
        # give everyone else a login too (username = first name)
        for e, _ in emps[1:]:
            u = User(username=e.name.lower().split()[0], role="karyawan",
                     employee_id=e.id)
            u.set_password("password")
            db.session.add(u)
        db.session.flush()

        # Periods --------------------------------------------------------
        p_done = Period(name="Q4 2025", start_date=date(2025, 10, 1),
                        end_date=date(2025, 12, 31), status="completed")
        p_active = Period(name="Q1 2026", start_date=date(2026, 1, 1),
                          end_date=date(2026, 3, 31), status="active")
        p_next = Period(name="Q2 2026", start_date=date(2026, 4, 1),
                        end_date=date(2026, 6, 30), status="incoming")
        db.session.add_all([p_done, p_active, p_next])
        db.session.flush()

        all_people = emps + [(ceo_emp, 4.8)]

        def make_eval(period, evaluator, target, base, self_eval):
            ev = Evaluation(period_id=period.id, evaluator_id=evaluator.id,
                            target_id=target.id)
            db.session.add(ev)
            db.session.flush()
            for key in AKHLAK_KEYS:
                # others rate higher than self (creates the gap on the chart)
                center = base + (-0.5 if self_eval else 0.3)
                val = round(center + random.uniform(-0.6, 0.6))
                db.session.add(Score(evaluation_id=ev.id, value_key=key,
                                     score=max(1, min(5, val))))

        # Completed period: full matrix (everyone rates everyone incl. self)
        for period in (p_done, p_active):
            # active period: leave some pending so monitoring shows progress
            participation = 1.0 if period is p_done else 0.7
            for evaluator, _ in all_people:
                if random.random() > participation:
                    continue
                for target, tq in all_people:
                    self_eval = evaluator.id == target.id
                    make_eval(period, evaluator, target, tq, self_eval)

        db.session.commit()
        print("Seed complete.")
        print("  HR    -> hr / password")
        print("  Karyawan -> budi / password")
        print("  CEO   -> ceo / password")


if __name__ == "__main__":
    run(reset="--reset" in sys.argv)
