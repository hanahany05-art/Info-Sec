
import json
from datetime import date

import pandas as pd
import streamlit as st

from logic import (
    RISK_SCORE,
    URGENCY_SCORE,
    label,
    load_data,
    report_csv,
    report_markdown,
    score,
    t,
    unresolved_report
)

st.set_page_config(
    page_title="Cybersecurity Audit",
    layout="wide"
)

RISK_COLOR = {
    "High": "red",
    "Medium": "orange",
    "Low": "green"
}

data = load_data()
ITEMS = data["items"]
DOMAINS = data["domains"]

# ---------- Session State ----------

for store in ("done", "adone", "notes"):
    st.session_state.setdefault(store, {})


def sync(store, key, widget_key):
    st.session_state[store][key] = st.session_state[widget_key]


def reset_widgets():
    for k in [k for k in st.session_state if str(k).startswith("w_")]:
        del st.session_state[k]


# ---------- Sidebar ----------

with st.sidebar:

    lang_choice = st.radio(
        "Language / اللغة",
        ["English", "العربية"],
        horizontal=True
    )

    lang = "ar" if lang_choice == "العربية" else "en"

    client = st.text_input(
        t("client", lang),
        key="client"
    )

    done_count = sum(
        1 for it in ITEMS
        if st.session_state.done.get(it["id"])
    )

    st.metric(
        t("progress", lang),
        f"{done_count} / {len(ITEMS)}"
    )

    st.progress(
        done_count / len(ITEMS) if ITEMS else 0.0
    )

    st.subheader(t("filters", lang))

    dom_names = [d[lang] for d in DOMAINS.values()]

    sel_domains = st.multiselect(
        t("domain", lang),
        dom_names,
        default=dom_names,
        key=f"f_dom_{lang}"
    )

    risk_opts = list(RISK_SCORE)

    sel_risks = st.multiselect(
        t("risk", lang),
        risk_opts,
        default=risk_opts,
        format_func=lambda r: label("risk", r, lang),
        key=f"f_risk_{lang}"
    )

    hide_done = st.toggle(
        t("hide_done", lang),
        value=True
    )

    st.divider()

    state_blob = json.dumps(
        {
            "client": client,
            "done": st.session_state.done,
            "adone": st.session_state.adone,
            "notes": st.session_state.notes
        },
        ensure_ascii=False,
        indent=2
    )

    st.download_button(
        t("save", lang),
        state_blob,
        file_name=f"audit_session_{date.today()}.json",
        mime="application/json"
    )

    up = st.file_uploader(
        t("load", lang),
        type="json"
    )

    if up is not None and st.session_state.get("loaded_upload") != (
        up.name,
        up.size
    ):

        saved = json.load(up)

        for store in ("done", "adone", "notes"):
            st.session_state[store] = saved.get(store, {})

        st.session_state["loaded_upload"] = (
            up.name,
            up.size
        )

        reset_widgets()
        st.rerun()

    team_mode = st.toggle(
        "Team prep mode",
        value=False,
        help="Shows how many standard references are still unverified. Turn off before grading."
    )

    if team_mode:

        unverified = sum(
            1
            for it in ITEMS
            for s in it["standards"]
            if not s.get("verified")
        )

        st.warning(
            f"{unverified} {t('unverified', lang)}"
        )


# ---------- Arabic Layout ----------

if lang == "ar":

    st.markdown(
        """
        <style>
        [data-testid="stAppViewContainer"],
        [data-testid="stSidebar"] {
            direction: rtl;
            text-align: right;
        }

        [data-testid="stExpander"] summary {
            direction: rtl;
        }
        </style>
        """,
        unsafe_allow_html=True
    )


# ---------- Main Page ----------

st.title(t("title", lang))

if client:
    st.caption(
        f"{t('client', lang)}: **{client}** · {date.today():%Y-%m-%d}"
    )


tab_check, tab_report, tab_method = st.tabs(
    [
        t("tab_check", lang),
        t("tab_report", lang),
        t("tab_method", lang)
    ]
)


# ---------- Audit Items ----------

with tab_check:

    shown = 0

    for code, dom in DOMAINS.items():

        if dom[lang] not in sel_domains:
            continue

        dom_items = [
            it for it in ITEMS
            if it["domain"]["en"] == dom["en"]
            and it["risk"] in sel_risks
        ]

        dom_items.sort(
            key=lambda it: -score(it)
        )

        visible = [
            it for it in dom_items
            if not (
                hide_done
                and st.session_state.done.get(it["id"])
            )
        ]

        n_done = sum(
            1 for it in dom_items
            if st.session_state.done.get(it["id"])
        )

        if not dom_items:
            continue

        st.subheader(
            f"{dom[lang]} · {n_done}/{len(dom_items)} completed"
        )

        for it in visible:

            shown += 1

            iid = it["id"]

            is_done = st.session_state.done.get(
                iid,
                False
            )

            head = (
                f'{"Completed · " if is_done else ""}'
                f'**{iid}** — {it["tldr"][lang]}'
            )

            with st.expander(head):

                c1, c2, c3 = st.columns(3)

                c1.markdown(
                    f"**{t('risk', lang)}:** "
                    f":{RISK_COLOR[it['risk']]}["
                    f"{label('risk', it['risk'], lang)}]"
                )

                c2.markdown(
                    f"**{t('urgency', lang)}:** "
                    f"{label('urgency', it['urgency'], lang)}"
                )

                c3.markdown(
                    f"**{t('owner', lang)}:** "
                    f"{it['owner'][lang]}"
                )

                st.markdown(
                    f"#### {t('question', lang)}"
                )

                st.info(
                    it["question"][lang]
                )

                st.markdown(
                    f"**{t('actions', lang)}**"
                )

                for i, action in enumerate(
                    it["actions"][lang]
                ):

                    akey = f"{iid}|{i}"

                    st.checkbox(
                        action,
                        value=st.session_state.adone.get(
                            akey,
                            False
                        ),
                        key=f"w_a_{akey}",
                        on_change=sync,
                        args=(
                            "adone",
                            akey,
                            f"w_a_{akey}"
                        )
                    )

                st.markdown(
                    f"**{t('justification', lang)}:** "
                    f"{it['justification'][lang]}"
                )

                st.markdown(
                    f"**{t('standards', lang)}**"
                )

                cols = st.columns(3)

                for n, s in enumerate(it["standards"]):

                    with cols[n % 3].popover(
                        f"{s['framework']} — {s['control']}",
                        use_container_width=True
                    ):

                        st.markdown(
                            f"**{s['framework']} · {s['control']}**"
                        )

                        if s.get("text"):
                            st.markdown(
                                f"> {s['text']}"
                            )
                        else:
                            st.warning(
                                t("no_text", lang)
                            )

                        st.link_button(
                            t("open_source", lang),
                            s["url"]
                        )

                st.text_area(
                    t("notes", lang),
                    value=st.session_state.notes.get(
                        iid,
                        ""
                    ),
                    key=f"w_n_{iid}",
                    on_change=sync,
                    args=(
                        "notes",
                        iid,
                        f"w_n_{iid}"
                    ),
                    height=80
                )

                st.checkbox(
                    t("satisfied", lang),
                    value=is_done,
                    key=f"w_d_{iid}",
                    on_change=sync,
                    args=(
                        "done",
                        iid,
                        f"w_d_{iid}"
                    )
                )

    if shown == 0:

        st.info(
            t("nothing", lang)
            if done_count < len(ITEMS)
            else t("all_done", lang)
        )


# ---------- Prioritized Report ----------

with tab_report:

    rows = unresolved_report(
        ITEMS,
        st.session_state.done,
        st.session_state.adone,
        st.session_state.notes,
        lang
    )

    st.caption(
        t("report_intro", lang)
    )

    if not rows:

        st.success(
            t("all_done", lang)
        )

    else:

        df = pd.DataFrame([
            {
                "#": n,
                "ID": r["id"],
                t("domain", lang): r["domain"],
                t("risk", lang): label(
                    "risk",
                    r["risk"],
                    lang
                ),
                t("urgency", lang): label(
                    "urgency",
                    r["urgency"],
                    lang
                ),
                t("score", lang): r["score"],
                t("owner", lang): r["owner"],
                t("open_actions", lang): len(
                    r["open_actions"]
                )
            }
            for n, r in enumerate(rows, 1)
        ])

        st.dataframe(
            df,
            hide_index=True,
            use_container_width=True
        )

        d1, d2 = st.columns(2)

        d1.download_button(
            t("dl_csv", lang),
            report_csv(rows, lang),
            file_name="prioritized_action_items.csv",
            mime="text/csv"
        )

        d2.download_button(
            t("dl_md", lang),
            report_markdown(rows, lang, client),
            file_name="prioritized_action_items.md",
            mime="text/markdown"
        )

        for n, r in enumerate(rows, 1):

            st.markdown(
                f"**{n}. {r['id']} — {r['summary']}**  \n"
                f"{label('urgency', r['urgency'], lang)} · "
                f"{r['owner']} · _{r['standards']}_"
            )

            for a in r["open_actions"]:
                st.markdown(
                    f"- {a}"
                )

            if r["notes"]:
                st.caption(
                    f"{t('notes', lang)}: {r['notes']}"
                )


# ---------- Methodology ----------

with tab_method:

    if lang == "en":

        st.markdown(
            """
            **Scope.** Card-payment and core-banking environment of the client bank.

            **Standards used**

            - **PCI DSS v4.0.1** — mandatory security standard for any organization that stores, processes or transmits payment card data. [PCI SSC Document Library](https://www.pcisecuritystandards.org/document_library/)

            - **NIST Cybersecurity Framework (CSF) 2.0** — outcome-based framework used to map controls to Govern/Identify/Protect/Detect/Respond/Recover. [NIST CSWP 29](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf)

            - **ISO/IEC 27001:2022 Annex A** — international ISMS control set. [ISO](https://www.iso.org/standard/27001)

            **Prioritization.** Score = Risk (High 3, Medium 2, Low 1) × Urgency (Immediate 3, 1–2 weeks 2, 1–3 months 1). Ties are broken by risk.

            **How the session works.** For each item we ask the audit question, request evidence, and agree with the client whether the item is satisfied. Unchecked action items on unsatisfied items form the remediation roadmap in the *Prioritized report* tab.
            """
        )

    else:

        st.markdown(
            """
            **النطاق.** بيئة بطاقات الدفع والنظام المصرفي الأساسي لدى البنك العميل.

            **المعايير المستخدمة**

            - **PCI DSS v4.0.1** — معيار أمان إلزامي لأي جهة تخزّن أو تعالج أو تنقل بيانات بطاقات الدفع. [مكتبة وثائق PCI SSC](https://www.pcisecuritystandards.org/document_library/)

            - **إطار NIST للأمن السيبراني (CSF) 2.0** — إطار قائم على النتائج لربط الضوابط بوظائف الحوكمة والتحديد والحماية والاكتشاف والاستجابة والتعافي. [NIST CSWP 29](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf)

            - **ISO/IEC 27001:2022 الملحق أ** — مجموعة الضوابط الدولية لنظام إدارة أمن المعلومات. [ISO](https://www.iso.org/standard/27001)

            **تحديد الأولويات.** الدرجة = الخطورة (مرتفع 3، متوسط 2، منخفض 1) × الأولوية الزمنية (فوري 3، 1–2 أسبوع 2، 1–3 أشهر 1).

            **سير الجلسة.** لكل بند نطرح سؤال التدقيق ونطلب الدليل ونتفق مع العميل على استيفاء البند. الإجراءات غير المنجزة في البنود غير المستوفاة تشكّل خارطة المعالجة في تبويب *التقرير حسب الأولوية*.
            """
        )

    counts = pd.DataFrame([
        {
            t("domain", lang): d[lang],
            "#": sum(
                1 for it in ITEMS
                if it["domain"]["en"] == d["en"]
            )
        }
        for d in DOMAINS.values()
    ])

    st.dataframe(
        counts,
        hide_index=True
    )
