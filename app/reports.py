"""PDF report generation using fpdf2 (pure-python, Vercel friendly)."""

from fpdf import FPDF

from .akhlak import AKHLAK_KEYS, AKHLAK_LABELS, IDP_RECOMMENDATIONS
from .models import Employee
from .services import (
    employee_value_averages,
    gap_analysis,
    overall_score,
)

NAVY = (58, 74, 140)
LIGHT = (230, 233, 240)


class ReportPDF(FPDF):
    title = "Laporan"
    subtitle = ""

    def header(self):
        self.set_fill_color(*NAVY)
        self.rect(0, 0, self.w, 22, "F")
        self.set_xy(12, 6)
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 16)
        self.cell(0, 10, "PT ENERGI NUSANTARA", ln=0)
        self.set_font("Helvetica", "", 10)
        self.set_xy(12, 14)
        self.cell(0, 5, "Sistem Penilaian AKHLAK", ln=0)
        self.set_y(30)
        self.set_text_color(40, 40, 40)
        self.set_font("Helvetica", "B", 15)
        self.cell(0, 8, self.title, ln=1)
        if self.subtitle:
            self.set_font("Helvetica", "", 10)
            self.set_text_color(110, 110, 110)
            self.cell(0, 6, self.subtitle, ln=1)
        self.ln(2)
        self.set_text_color(40, 40, 40)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, f"Halaman {self.page_no()}", align="C")

    def section(self, text):
        self.ln(2)
        self.set_font("Helvetica", "B", 12)
        self.set_text_color(*NAVY)
        self.cell(0, 8, text, ln=1)
        self.set_text_color(40, 40, 40)

    def table_header(self, cols):
        self.set_font("Helvetica", "B", 9)
        self.set_fill_color(*NAVY)
        self.set_text_color(255, 255, 255)
        for label, width in cols:
            self.cell(width, 8, label, border=0, fill=True, align="L")
        self.ln()
        self.set_text_color(40, 40, 40)

    def table_row(self, values, cols, fill=False):
        self.set_font("Helvetica", "", 9)
        if fill:
            self.set_fill_color(*LIGHT)
        for value, (_, width) in zip(values, cols):
            self.cell(width, 7, str(value), border="B", fill=fill, align="L")
        self.ln()


def _period_label(period):
    return period.name if period else "Semua Periode"


def _individu(pdf, period):
    pid = period.id if period else None
    cols = [("Karyawan", 50), ("Jabatan", 45), ("Departemen", 45), ("Skor", 25)]
    for emp in Employee.active().order_by(Employee.department, Employee.name).all():
        score = overall_score(emp.id, pid)
        if score is None:
            continue
        pdf.section(emp.name)
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(0, 6, f"{emp.jabatan or '-'} | {emp.department or '-'} | "
                       f"Skor AKHLAK: {score}", ln=1)
        values = employee_value_averages(emp.id, pid)
        vcols = [("Nilai AKHLAK", 60), ("Rata-rata (1-5)", 40)]
        pdf.table_header(vcols)
        for i, key in enumerate(AKHLAK_KEYS):
            pdf.table_row(
                [AKHLAK_LABELS[key], values.get(key, "-")], vcols, fill=i % 2 == 0
            )
        pdf.ln(3)


def _divisi(pdf, period):
    pid = period.id if period else None
    cols = [("Departemen", 60), ("Jumlah Karyawan", 45), ("Rata-rata Skor", 45)]
    pdf.table_header(cols)
    depts = {}
    for emp in Employee.active().all():
        d = emp.department or "Tanpa Departemen"
        depts.setdefault(d, [])
        s = overall_score(emp.id, pid)
        if s is not None:
            depts[d].append(s)
    for i, (dept, scores) in enumerate(sorted(depts.items())):
        avg = round(sum(scores) / len(scores), 1) if scores else "-"
        count = Employee.active().filter_by(
            department=None if dept == "Tanpa Departemen" else dept
        ).count()
        pdf.table_row([dept, count, avg], cols, fill=i % 2 == 0)


def _talent(pdf, period):
    pid = period.id if period else None
    pdf.set_font("Helvetica", "", 9)
    pdf.multi_cell(
        0, 5,
        "Pemetaan talenta berdasarkan skor AKHLAK keseluruhan: "
        "Bintang (>=85), Potensial (70-84), Berkembang (<70).",
    )
    pdf.ln(2)
    cols = [("Karyawan", 55), ("Departemen", 45), ("Skor", 25), ("Kategori", 40)]
    pdf.table_header(cols)
    rows = []
    for emp in Employee.active().all():
        s = overall_score(emp.id, pid)
        if s is None:
            continue
        cat = "Bintang" if s >= 85 else "Potensial" if s >= 70 else "Berkembang"
        rows.append((emp, s, cat))
    for i, (emp, s, cat) in enumerate(sorted(rows, key=lambda r: -r[1])):
        pdf.table_row([emp.name, emp.department or "-", s, cat], cols, fill=i % 2 == 0)


def _idp(pdf, period):
    pid = period.id if period else None
    analysis = gap_analysis(period_id=pid)
    pdf.section("Prioritas Pengembangan (Gap Terbesar)")
    pdf.set_font("Helvetica", "", 9)
    pdf.multi_cell(0, 5, f"Nilai dengan gap terbesar: {analysis['biggest']}")
    pdf.ln(2)
    for rec in analysis["recommendations"]:
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 6, f"{rec['no']}. {rec['title']}", ln=1)
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(0, 6, f"   {rec['detail']}", ln=1)
        pdf.ln(1)
    pdf.ln(2)
    pdf.section("Ringkasan Skor per Nilai AKHLAK")
    cols = [("Nilai", 45), ("Penilaian Diri", 40), ("Penilaian Rekan", 40), ("Gap", 25)]
    pdf.table_header(cols)
    for i, row in enumerate(analysis["rows"]):
        pdf.table_row(
            [row["label"], row["self"], row["others"], f"+{row['gap']}"],
            cols, fill=i % 2 == 0,
        )


BUILDERS = {
    "individu": ("Laporan Individu", "Detail penilaian per karyawan", _individu),
    "divisi": ("Laporan Divisi", "Rekap hasil penilaian per divisi", _divisi),
    "talent": ("Talent Mapping", "Pemetaan talenta berdasarkan potensi dan kinerja", _talent),
    "idp": ("Individual Development Plan", "Rekomendasi pengembangan karyawan", _idp),
}


def build_report(kind, period):
    title, subtitle, builder = BUILDERS[kind]
    pdf = ReportPDF()
    pdf.title = title
    pdf.subtitle = f"{subtitle}  -  Periode: {_period_label(period)}"
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    builder(pdf, period)
    out = pdf.output()
    return bytes(out)
