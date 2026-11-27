"""منطق الفرز + قاعدة البيانات (SQLite) | Triage rules + SQLite storage."""
import random
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

DB = Path(__file__).parent / "data" / "masar.db"
LEVELS = ["critical", "medium", "normal"]
RANK = {"critical": 3, "medium": 2, "normal": 1}
EXAM_MIN = {"critical": 20, "medium": 12, "normal": 8}   # متوسط وقت الكشف (دقيقة)
ALERT_MIN = {"critical": 5, "medium": 30, "normal": 60}  # حد التنبيه (دقيقة انتظار)
AGING_MIN = 90                                            # العادية بعد كده تتعامل كمتوسطة


def now():
    return datetime.now(ZoneInfo("Africa/Cairo")).replace(tzinfo=None, microsecond=0)


def q(sql, args=()):
    with closing(sqlite3.connect(DB)) as c:
        c.row_factory = sqlite3.Row
        rows = c.execute(sql, args).fetchall()
        c.commit()
    return [dict(r) for r in rows]


def init():
    DB.parent.mkdir(exist_ok=True)
    q("""CREATE TABLE IF NOT EXISTS patients(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT,
         age INT, complaint TEXT, level TEXT, arrival TEXT, status TEXT DEFAULT 'waiting', done_at TEXT)""")
    if not q("SELECT 1 FROM patients LIMIT 1"):
        seed()


# ---------------- قواعد الفرز (نظام خبير بسيط) ----------------
RULES = [  # (المفتاح، شرط حرج، شرط متوسط، اسم عربي، اسم إنجليزي)
    ("spo2", lambda v: v < 90, lambda v: v < 94, "الأكسجين", "SpO2"),
    ("sbp", lambda v: v < 90 or v > 200, lambda v: v < 100 or v > 180, "الضغط الانقباضي", "Systolic BP"),
    ("hr", lambda v: v < 40 or v > 130, lambda v: v < 50 or v > 110, "النبض", "Heart rate"),
    ("rr", lambda v: v < 8 or v > 30, lambda v: v < 10 or v > 20, "التنفس", "Resp. rate"),
    ("temp", lambda v: v >= 40 or v <= 34, lambda v: v >= 38.5 or v < 36, "الحرارة", "Temperature"),
    ("pain", lambda v: v >= 9, lambda v: v >= 6, "شدة الألم", "Pain score"),
]


def suggest(vitals: dict, avpu: str):
    """يرجع (المستوى المقترح، قائمة الأسباب [(عربي، إنجليزي)])."""
    crit, med = [], []
    for key, is_crit, is_med, ar, en in RULES:
        v = vitals[key]
        if is_crit(v):
            crit.append((f"{ar}: {v}", f"{en}: {v}"))
        elif is_med(v):
            med.append((f"{ar}: {v}", f"{en}: {v}"))
    if avpu != "A":
        crit.append(("مستوى الوعي غير طبيعي", "Altered consciousness"))
    if crit:
        return "critical", crit
    return ("medium", med) if med else ("normal", [])


# ---------------- الطابور ----------------
def add(name, age, complaint, level):
    q("INSERT INTO patients(name,age,complaint,level,arrival) VALUES(?,?,?,?,?)",
      (name.strip(), int(age), complaint.strip(), level, now().isoformat()))


def finish(pid):
    q("UPDATE patients SET status='done', done_at=? WHERE id=?", (now().isoformat(), pid))


def waiting(doctors=2):
    """الطابور مرتب تلقائيًا: الأعلى أولوية ثم الأقدم، مع وقت الانتظار المتوقع."""
    t0, rows = now(), q("SELECT * FROM patients WHERE status='waiting'")
    for r in rows:
        r["mins"] = int((t0 - datetime.fromisoformat(r["arrival"])).total_seconds() // 60)
        r["eff"] = "medium" if r["level"] == "normal" and r["mins"] >= AGING_MIN else r["level"]
        r["aged"] = r["eff"] != r["level"]
    rows.sort(key=lambda r: (-RANK[r["eff"]], r["arrival"]))
    ahead = 0
    for r in rows:
        r["eta"] = round(ahead / max(doctors, 1))
        ahead += EXAM_MIN[r["eff"]]
    return rows


def done_list(n=15):
    rows = q("SELECT * FROM patients WHERE status='done' ORDER BY done_at DESC LIMIT ?", (n,))
    for r in rows:
        r["waited"] = int((datetime.fromisoformat(r["done_at"]) - datetime.fromisoformat(r["arrival"])).total_seconds() // 60)
    return rows


def done_today():
    today = now().date().isoformat()
    rows = q("SELECT arrival, done_at FROM patients WHERE status='done' AND done_at LIKE ?", (today + "%",))
    w = [(datetime.fromisoformat(r["done_at"]) - datetime.fromisoformat(r["arrival"])).total_seconds() / 60 for r in rows]
    return len(rows), (round(sum(w) / len(w)) if w else 0)


# ---------------- بيانات تجريبية ----------------
FIRST = ["أحمد", "محمد", "محمود", "مصطفى", "علي", "عمر", "يوسف", "خالد", "فاطمة", "منى", "سارة", "نور", "هدى", "مريم", "إيمان", "آية"]
LAST = ["حسن", "إبراهيم", "السيد", "عبدالله", "سالم", "فؤاد", "رمضان", "جمال", "عطية", "منصور"]
COMPLAINTS = {
    "critical": ["ضيق نفس شديد", "ألم صدر حاد", "فقدان وعي", "نزيف شديد"],
    "medium": ["ألم بطن", "حرارة مرتفعة", "كسر محتمل", "قيء متكرر"],
    "normal": ["صداع خفيف", "التهاب حلق", "جرح سطحي", "ألم ظهر", "كحة", "فحص دوري"],
}


def seed():
    q("DELETE FROM patients")
    rnd, t0 = random.Random(7), now()
    spec = [("critical", 4, (1, 12)), ("medium", 8, (5, 60)), ("normal", 20, (10, 105))]
    for lvl, n, (a, b) in spec:
        for _ in range(n):
            arr = t0 - timedelta(minutes=rnd.randint(a, b))
            q("INSERT INTO patients(name,age,complaint,level,arrival) VALUES(?,?,?,?,?)",
              (f"{rnd.choice(FIRST)} {rnd.choice(LAST)}", rnd.randint(4, 80), rnd.choice(COMPLAINTS[lvl]), lvl, arr.isoformat()))
    for _ in range(6):
        arr = t0 - timedelta(minutes=rnd.randint(60, 150))
        done = arr + timedelta(minutes=rnd.randint(8, 40))
        q("INSERT INTO patients(name,age,complaint,level,arrival,status,done_at) VALUES(?,?,?,?,?,'done',?)",
          (f"{rnd.choice(FIRST)} {rnd.choice(LAST)}", rnd.randint(4, 80), rnd.choice(COMPLAINTS["normal"]),
           rnd.choice(LEVELS), arr.isoformat(), done.isoformat()))
