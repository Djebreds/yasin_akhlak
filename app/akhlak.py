"""Static AKHLAK survey definition shared across the app."""

# Ordered list of the six AKHLAK values and their survey questions.
AKHLAK_QUESTIONS = [
    {
        "key": "amanah",
        "label": "Amanah",
        "question": "Apakah karyawan melaksanakan tugas dan tanggung jawabnya "
        "dengan jujur, disiplin, dan sesuai aturan perusahaan?",
    },
    {
        "key": "kompeten",
        "label": "Kompeten",
        "question": "Apakah karyawan terus mengembangkan kemampuan dan "
        "menunjukkan kinerja yang profesional dalam pekerjaannya?",
    },
    {
        "key": "harmonis",
        "label": "Harmonis",
        "question": "Apakah karyawan menghargai perbedaan serta menjaga "
        "hubungan kerja yang baik dengan rekan kerja?",
    },
    {
        "key": "loyal",
        "label": "Loyal",
        "question": "Apakah karyawan menunjukkan komitmen dan dedikasi "
        "terhadap visi, misi, dan tujuan perusahaan?",
    },
    {
        "key": "adaptif",
        "label": "Adaptif",
        "question": "Apakah karyawan mampu menyesuaikan diri dengan perubahan "
        "dan terbuka terhadap inovasi baru?",
    },
    {
        "key": "kolaboratif",
        "label": "Kolaboratif",
        "question": "Apakah karyawan aktif bekerja sama dan berkontribusi "
        "dengan tim untuk mencapai target bersama?",
    },
]

AKHLAK_KEYS = [q["key"] for q in AKHLAK_QUESTIONS]
AKHLAK_LABELS = {q["key"]: q["label"] for q in AKHLAK_QUESTIONS}

LIKERT_SCALE = [
    (1, "Sangat Tidak Setuju"),
    (2, "Tidak Setuju"),
    (3, "Netral"),
    (4, "Setuju"),
    (5, "Sangat Setuju"),
]

# Recommended development actions keyed by the AKHLAK value with the
# largest gap (used on the Gap Analysis screen / IDP report).
IDP_RECOMMENDATIONS = {
    "amanah": "Pelatihan Integritas & Tata Kelola",
    "kompeten": "Program Sertifikasi & Upskilling Teknis",
    "harmonis": "Pelatihan Komunikasi Efektif",
    "loyal": "Coaching Engagement & Budaya Perusahaan",
    "adaptif": "Workshop Inovasi & Change Management",
    "kolaboratif": "Mentoring Cross Fungsional Team",
}
