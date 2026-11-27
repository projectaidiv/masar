"""مسار — شغّله بالأمر:  streamlit run app.py"""
import html

import pandas as pd
import streamlit as st

import logic as L
from i18n import T

st.set_page_config(page_title="Masar | مسار", page_icon="🩺", layout="wide")
L.init()

COLORS = {"critical": "#E5484D", "medium": "#F5A524", "normal": "#2E9E6B"}
LOGO = open(__import__("pathlib").Path(__file__).parent / "logo.svg", encoding="utf-8").read().replace('width="64" height="64"', 'width="52" height="52"')

# ---------------- اللغة ----------------
head_l, head_r = st.columns([5, 1.6])
with head_r:
    choice = st.radio("lang", ["العربية", "English"], horizontal=True, label_visibility="collapsed")
lang = "ar" if choice == "العربية" else "en"
t = T[lang]
rtl = "direction: rtl; text-align: right;" if lang == "ar" else ""

st.markdown(
    f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700;800&display=swap');
html, body, .stApp, button, label, p, h1, h2, h3, h4, input, textarea {{ font-family: 'Tajawal', sans-serif !important; }}
.block-container {{ {rtl} padding-top: 4.5rem; max-width: 1150px; }}
.brand {{ display:flex; align-items:center; gap:.9rem; padding:.4rem 0 .8rem; border-bottom:2px solid #D9E4EC; margin-bottom:1rem; }}
.brand .bn {{ font-size:1.9rem; font-weight:800; color:#12355B; line-height:1.1; }}
.brand .bt {{ font-size:.95rem; color:#0E7C86; font-weight:500; }}
.card {{ background:#fff; border-radius:14px; padding:1.1rem 1.2rem; box-shadow:0 2px 10px rgba(18,53,91,.08); text-align:center; }}
.card .cl {{ font-weight:700; font-size:1.05rem; }}
.card .cn {{ font-size:3rem; font-weight:800; line-height:1.1; }}
.card .cs {{ font-size:.85rem; opacity:.65; }}
.badge {{ display:inline-block; padding:.1rem .7rem; border-radius:999px; color:#fff; font-weight:700; font-size:.85rem; }}
.sugg {{ background:#fff; border-radius:12px; padding:.8rem 1rem; border-inline-start:6px solid; margin:.5rem 0 1rem; }}
.small {{ font-size:.85rem; opacity:.7; }}
</style>
""",
    unsafe_allow_html=True,
)


def badge(level):
    return f'<span class="badge" style="background:{COLORS[level]}">{t[level]}</span>'


with head_l:
    st.markdown(f'<div class="brand">{LOGO}<div><div class="bn">{t["brand"]}</div><div class="bt">{t["tagline"]}</div></div></div>', unsafe_allow_html=True)

# ---------------- البيانات + التنبيهات ----------------
docs = st.session_state.get("docs", 2)
rows = L.waiting(docs)
count = {k: sum(r["eff"] == k for r in rows) for k in L.LEVELS}
over = [r for r in rows if r["mins"] > L.ALERT_MIN[r["eff"]]]
if count["critical"]:
    st.error(t["alert_crit"].format(n=count["critical"]))
if over:
    st.warning(t["alert_over"].format(n=len(over)))

tab1, tab2, tab3 = st.tabs([t["tab_dash"], t["tab_reg"], t["tab_queue"]])

# ---------------- 1) لوحة المتابعة ----------------
with tab1:
    for col, k in zip(st.columns(3), L.LEVELS):
        col.markdown(
            f'<div class="card" style="border-top:6px solid {COLORS[k]}"><div class="cl">{t[k]}</div>'
            f'<div class="cn" style="color:{COLORS[k]}">{count[k]}</div><div class="cs">{t["waiting_now"]}</div></div>',
            unsafe_allow_html=True,
        )
    n_done, avg = L.done_today()
    st.write("")
    m1, m2, m3 = st.columns(3)
    m1.metric(t["waiting_total"], len(rows))
    m2.metric(t["done_today"], n_done)
    m3.metric(t["avg_wait"], f'{avg} {t["min"]}')
    st.subheader(t["next_pt"])
    if rows:
        r = rows[0]
        st.markdown(
            f'<div class="card" style="text-align:start">{badge(r["eff"])} &nbsp; <b>{html.escape(r["name"])}</b> '
            f'({r["age"]}) — {html.escape(r["complaint"])} <span class="small">· {r["mins"]} {t["min"]}</span></div>',
            unsafe_allow_html=True,
        )
    else:
        st.info(t["none_waiting"])
    st.caption(t["order_rule"].format(a=L.AGING_MIN))

# ---------------- 2) تسجيل مريض ----------------
with tab2:
    ver = st.session_state.setdefault("ver", 0)
    if st.session_state.get("flash"):
        st.success(st.session_state.pop("flash"))
    st.subheader(t["reg_title"])
    a, b, c = st.columns([2, 1, 2])
    name = a.text_input(t["name"], key=f"n{ver}")
    age = b.number_input(t["age"], 0, 120, 30, key=f"a{ver}")
    complaint = c.text_input(t["complaint"], key=f"c{ver}")
    st.markdown(f"**{t['vitals']}**")
    v1, v2, v3, v4 = st.columns(4)
    hr = v1.number_input(t["hr"], 20, 250, 80, key=f"hr{ver}")
    sbp = v2.number_input(t["sbp"], 40, 260, 120, key=f"sbp{ver}")
    spo2 = v3.number_input(t["spo2"], 50, 100, 98, key=f"sp{ver}")
    temp = v4.number_input(t["temp"], 30.0, 43.0, 37.0, 0.1, key=f"tp{ver}")
    w1, w2, w3 = st.columns([1, 1, 2])
    rr = w1.number_input(t["rr"], 4, 60, 16, key=f"rr{ver}")
    pain = w2.slider(t["pain"], 0, 10, 2, key=f"pn{ver}")
    avpu = w3.radio(t["avpu"], ["A", "V", "P", "U"], format_func=lambda k: t["avpu_" + k], horizontal=True, key=f"av{ver}")

    sug, reasons = L.suggest(dict(hr=hr, sbp=sbp, spo2=spo2, temp=temp, rr=rr, pain=pain), avpu)
    why = "<br>".join("• " + html.escape(x[0] if lang == "ar" else x[1]) for x in reasons) or t["no_why"]
    st.markdown(
        f'<div class="sugg" style="border-color:{COLORS[sug]}">{t["suggested"]}: {badge(sug)}'
        f'<div class="small" style="margin-top:.4rem"><b>{t["why"]}:</b><br>{why}</div></div>',
        unsafe_allow_html=True,
    )
    final = st.radio(t["final"], L.LEVELS, index=L.LEVELS.index(sug), format_func=lambda k: t[k], horizontal=True, key=f"lv{ver}_{sug}")
    if st.button(t["save"], type="primary"):
        if not name.strip():
            st.error(t["name_req"])
        else:
            L.add(name, age, complaint, final)
            st.session_state["flash"] = t["saved"].format(n=name.strip(), l=t[final])
            st.session_state["ver"] = ver + 1
            st.rerun()
    with st.expander(t["rules_title"]):
        st.markdown(t["rules"])

# ---------------- 3) قائمة الانتظار ----------------
with tab3:
    st.subheader(t["queue_title"])
    st.number_input(t["doctors"], 1, 8, 2, key="docs")
    if not rows:
        st.info(t["none_waiting"])
    else:
        w = [0.5, 2.6, 1.3, 1.2, 1.3, 1.3]
        for col, h in zip(st.columns(w), [t["c_no"], t["c_name"], t["c_level"], t["c_wait"], t["c_eta"], t["c_act"]]):
            col.markdown(f"**{h}**")
        for i, r in enumerate(rows, 1):
            c = st.columns(w)
            c[0].write(i)
            c[1].markdown(f'{html.escape(r["name"])} ({r["age"]})<br><span class="small">{html.escape(r["complaint"])}</span>', unsafe_allow_html=True)
            c[2].markdown(badge(r["eff"]) + ("<br><span class='small'>↑</span>" if r["aged"] else ""), unsafe_allow_html=True)
            c[3].write(f'{r["mins"]} {t["min"]}')
            c[4].write(f'{r["eta"]} {t["min"]}')
            c[5].button(t["done_btn"], key=f'd{r["id"]}', on_click=L.finish, args=(r["id"],))
        if any(r["aged"] for r in rows):
            st.caption(t["aged"])
    st.subheader(t["examined"])
    done = L.done_list()
    if done:
        st.dataframe(
            pd.DataFrame({t["c_name"]: [d["name"] for d in done], t["c_level"]: [t[d["level"]] for d in done],
                          t["c_waited"]: [f'{d["waited"]} {t["min"]}' for d in done]}),
            hide_index=True, use_container_width=True)
    else:
        st.caption(t["none_done"])
    with st.expander(t["demo"]):
        st.button(t["demo_btn"], on_click=L.seed)

st.caption(t["disc"])
