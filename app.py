"""
Dual-Career Planner for College Athletes.
Run:  streamlit run app.py

Everyone signs in. Athletes use their USN; staff use their username. What
each person sees depends on their role (see auth.py). Feature modules under
features/ add their own tabs and public pages (see docs/ARCHITECTURE.md).

A new database starts empty: the first visit asks for the setup code and
creates the first admin (firstrun.py). Deployment settings come from the
environment or Streamlit secrets (config.py).
"""
import config

config.load_secrets_into_env()   # before settings.py reads PLANNER_BASE_URL

import base64
import html
import inspect
import logging
import os
import uuid
from pathlib import Path
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st
from streamlit.runtime.scriptrunner import RerunException, StopException

import auth
import core
import data
import features
import firstrun
import legal
import letterdoc
import nav
import roster
import settings

log = logging.getLogger("planner")
if not log.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    log.addHandler(_h)
    log.setLevel(logging.INFO)

FAVICON = str(Path(__file__).with_name("assets") / "favicon.png")
st.set_page_config(page_title="Dual-Career Planner", page_icon=FAVICON, layout="wide")

# Hide Streamlit's own chrome (main menu, deploy button, footer, coloured top bar), then the planner's own look.
# Phones: metric tiles two to a row instead of one giant tile per screen; other columns stack.
st.html("""<style>
#MainMenu, footer, [data-testid="stAppDeployButton"], [data-testid="stDecoration"],
[data-testid="stMainMenu"], [data-testid="stToolbar"] { display: none !important; }
[data-testid="stHeader"] { background: transparent; }
.st-key-cookie_js { display: none !important; }
@media (max-width: 640px) {
  [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; gap: 0.75rem !important; }
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
    flex: 1 1 calc(50% - 0.75rem) !important; min-width: calc(50% - 0.75rem) !important; width: auto !important; }
  /* Only metric tiles stay two to a row; forms and text columns take the full width. */
  [data-testid="stHorizontalBlock"]:not(:has([data-testid="stMetric"])):not(:has([data-testid="stBaseButton-tertiary"]))
    > [data-testid="stColumn"] { flex: 1 1 100% !important; min-width: 100% !important; }
}
</style>""")
st.html(nav.CSS)
_MARK = "data:image/png;base64," + base64.b64encode(Path(FAVICON).read_bytes()).decode()


def brand_block(cls="brand", title="Dual-Career Planner", sub=None):
    """The app mark with its name and, below it, the college (or another short line)."""
    sub = settings.get(con, "college_name") if sub is None else sub
    name_cls, sub_cls = ("auth-title", "auth-sub") if cls == "auth-brand" else ("brand-name", "brand-org")
    st.html(f'<div class="{cls}"><img src="{_MARK}" alt=""><div><div class="{name_cls}">{html.escape(title)}</div>'
            f'<div class="{sub_cls}">{html.escape(sub)}</div></div></div>')

con = data.connect()
today = date.today()
# The first slot on the page. Sign-in, setup and password screens draw into it; on every other page it stays
# empty. One fixed slot means those screens' widgets are cleanly replaced after signing in (Streamlit's test
# runner before 1.6x otherwise kept them around).
_top = st.empty()
# The verification feature builds QR links from PLANNER_BASE_URL; point it at the resolved address.
os.environ["PLANNER_BASE_URL"] = settings.base_url(con)

# ----------------------------------------------------------------- public pages (no login)
def close_doc():
    del st.query_params[legal.PARAM]


def open_doc(doc):
    st.query_params[legal.PARAM] = doc


if st.query_params.get(legal.PARAM) in legal.DOCS:
    st.button("Back", icon=":material/arrow_back:", on_click=close_doc)
    legal.render(con, st.query_params[legal.PARAM])
    st.stop()

def write_cookie():
    """Store or clear the sign-in cookie in this browser when one is due (see auth.py)."""
    script = auth.cookie_script()
    if script:
        with st.container(key="cookie_js"):
            if "unsafe_allow_javascript" in inspect.signature(st.html).parameters:
                st.html(script, unsafe_allow_javascript=True)
            else:   # Streamlit before 1.5x: scripts run in a hidden component frame instead
                import streamlit.components.v1 as components
                components.html(script, height=0)


def legacy_page():
    st.title("This database holds sample records")
    st.write("It was made by an earlier version of the planner, which filled new databases with made-up athletes "
             "and accounts whose passwords were public. It can't be used as it is.")
    st.write("If you never put real records in it, clear it below and set the planner up. If you did, stop here: "
             "download a copy first, then ask whoever looks after the server.")
    st.download_button("Download a copy of this database", data.backup_bytes(con), "planner-before-v7.db",
                       "application/vnd.sqlite3", on_click="ignore")
    with st.form("legacy"):
        confirm = st.text_input('Type "CLEAR" to delete everything in it')
        if st.form_submit_button("Clear the database", type="primary"):
            if confirm.strip() != "CLEAR":
                st.error('Type CLEAR in capitals to confirm.')
            else:
                data.wipe(con)
                log.info("Cleared a database with sample records from an earlier version")
                st.rerun()


def auth_card():
    """
    The sign-in, setup and password screens, drawn into the page's first slot. The CSS turns the page into a
    centred card when the brand mark is on it.
    """
    return _top.container()


def setup_page():
    firstrun.prepare(con)
    with auth_card():
        brand_block("auth-brand")
        st.title("Set up the planner", anchor=False)
        where = ("the PLANNER_SETUP_CODE secret" if firstrun.code_from_secret() else
                 "the server log, on the line that starts with Planner setup code")
        new, restore = st.tabs(["New planner", "Restore a backup"])
        with new:
            with st.form("setup"):
                code = st.text_input("Setup code", type="password", help=f"Find it in {where}.")
                college = st.text_input("College name", placeholder=settings.DEFAULTS["college_name"])
                c1, c2 = st.columns(2)
                uname = c1.text_input("Admin username", placeholder="sports.office")
                name = c2.text_input("Full name")
                p1 = c1.text_input(f"Password ({auth.ADMIN_MIN_LENGTH}+ characters)", type="password")
                p2 = c2.text_input("Repeat the password", type="password")
                if st.form_submit_button("Create admin account", type="primary", width="stretch"):
                    try:
                        uid = firstrun.create_first_admin(con, code, uname, name, p1, p2, college)
                    except ValueError as err:
                        st.error(str(err))
                    else:
                        auth.login_session(auth.get_user(con, uid), con)
                        st.rerun()
        with restore:
            with st.form("setup_restore"):
                code = st.text_input("Setup code", type="password", key="restore_code", help=f"Find it in {where}.")
                up = st.file_uploader("Backup file (.db)", type=["db", "sqlite", "sqlite3"])
                if st.form_submit_button("Restore", type="primary", width="stretch"):
                    if up is None:
                        st.error("Choose the backup file first.")
                    else:
                        try:
                            res = firstrun.restore_backup(con, code, up.getvalue())
                        except ValueError as err:
                            st.error(str(err))
                        else:
                            log.info("Restored a backup at setup: %s", res)
                            st.success(f"Restored {res['athletes']} athletes and {res['users']} accounts. Sign in.")
                            st.rerun()
        legal_links()


def legal_links():
    a, b = st.columns(2)
    a.button("Privacy policy", on_click=open_doc, args=("privacy",), type="tertiary")
    b.button("Terms of use", on_click=open_doc, args=("terms",), type="tertiary")


_retired = auth.retire_username_passwords(con)
if _retired:
    log.warning("%d accounts still used their USN or username as password and were given a random one; an admin "
                "can reset them on the Users page: %s", len(_retired), ", ".join(_retired))

if data.has_legacy_sample_data(con):
    legacy_page()
    st.stop()
if not data.has_admin(con):
    write_cookie()
    setup_page()
    st.stop()

route = features.public_route(st.query_params)
if route:
    fn, value = route
    fn(con, value)
    st.stop()


# ----------------------------------------------------------------- login
def login_page():
    with auth_card():
        brand_block("auth-brand")
        st.title("Sign in", anchor=False)
        auth.login_form()
        st.caption("Forgot your password? Ask the sports office.")
        legal_links()


def change_password_page(user):
    n = auth.ADMIN_MIN_LENGTH if user.role == "admin" else auth.MIN_LENGTH
    with auth_card():
        brand_block("auth-brand")
        st.title("Set a new password", anchor=False)
        st.caption(f"Signed in as {user.username} with a one-time password.")
        _change_password_form(user, n)


def _change_password_form(user, n):
    with st.form("pw"):
        p1 = st.text_input(f"New password ({n}+ characters)", type="password")
        p2 = st.text_input("Repeat it", type="password")
        if st.form_submit_button("Save password", type="primary", width="stretch"):
            if p1 != p2:
                st.error("The two passwords don't match.")
            else:
                try:
                    auth.set_password(con, user.id, p1)
                    auth.end_all_sessions(con, user.id, keep_token=st.session_state.get("session_token"))
                    st.session_state["user"] = auth.get_user(con, user.id)
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
    st.button("Sign out", on_click=auth.logout_session, args=(con,), type="tertiary")


user = auth.restore_session(con)
write_cookie()
if user is not None:
    user = auth.get_user(con, user.id)  # pick up role/scope changes; None if the account was deleted
    if user is None:
        auth.logout_session(con)
    else:
        st.session_state["user"] = user
if user is None:
    login_page()
    st.stop()
if user.must_change_password:
    change_password_page(user)
    st.stop()


# ===================================================================
#                           SHARED BUILDING BLOCKS
# ===================================================================
def run_feature_tab(label, render):
    """A bug in one feature tab shows an error in that tab instead of breaking the whole page."""
    try:
        render(con, user)
    except Exception as err:  # noqa: BLE001
        if isinstance(err, (StopException, RerunException)):
            raise
        ref = uuid.uuid4().hex[:8]
        log.exception("Page part %r failed for %s (ref %s)", label, user.username, ref)
        st.error(f"The {label} part of this page couldn't load. Try again in a moment; if it keeps happening, tell "
                 f"the sports office admin and quote reference {ref}.")


def feature_call(feature, module, fn, *args, **kwargs):
    """Call features.<feature>.<module>.<fn> if that feature is installed; otherwise do nothing."""
    import importlib
    try:
        mod = importlib.import_module(f"features.{feature}.{module}")
    except ImportError:
        return None
    f = getattr(mod, fn, None)
    return f(*args, **kwargs) if f else None


def athlete_summary(aid):
    """Clashes per tournament (keyed by tournament id), load series and zone for one athlete."""
    tt, ev = data.timetable(con, aid), data.events(con, aid)
    tours = data.tournaments_for(con, aid)
    clash_map = {int(t["id"]): core.find_clashes(t.to_dict(), tt, ev) for _, t in tours.iterrows()}
    loads = core.daily_loads(data.sessions(con, aid), today)
    acwr_df = core.acwr_series(loads)
    ratio = acwr_df["acwr"].iloc[-1] if not acwr_df.empty else None
    ratio = None if ratio is None or pd.isna(ratio) else float(ratio)
    zone, advice = core.acwr_zone(ratio)
    return {"tours": tours, "clash_map": clash_map, "loads": loads, "acwr_df": acwr_df,
            "ratio": ratio, "zone": zone, "advice": advice}


def upcoming_clashes(s):
    """Clashes for tournaments that are not over yet."""
    ids = set(core.upcoming(s["tours"], today)["id"].astype(int)) if not s["tours"].empty else set()
    return [c for tid, cl in s["clash_map"].items() if tid in ids for c in cl]

def card(title=None, key=None):
    """A white card with an optional small heading; use as a context manager."""
    box = st.container(key=f"card_{key or uuid.uuid4().hex[:6]}")
    if title:
        box.html(f'<div class="card-title">{html.escape(title)}</div>')
    return box


def inline_md(text):
    """Escape text for HTML, keeping **bold**."""
    import re
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(text))


def attention_list(items, empty="Nothing needs your attention."):
    """To-do rows: (tone, text, page key), each with a link to that page."""
    if not items:
        st.html(f'<p class="empty">{html.escape(empty)}</p>')
        return
    for i, (tone, text, key) in enumerate(items):
        with st.container(key=f"row_{i}"):
            c1, c2 = st.columns([4, 1.4], vertical_alignment="center")
            c1.html(f'<p class="row-text"><span class="dot dot-{tone}"></span>{inline_md(text)}</p>')
            target = next((p for p in pages if p.key == key), None)
            if target is not None:
                c2.button(target.title, key=f"att_go_{i}", icon=":material/arrow_forward:", on_click=nav.go,
                          args=(key,), type="tertiary", width="stretch")


def coming_up(rows, empty="Nothing in the next two weeks."):
    """Dated rows: (date, tone, title, detail)."""
    if not rows:
        st.html(f'<p class="empty">{html.escape(empty)}</p>')
        return
    out = []
    for d, tone, title, detail in rows:
        when = "Today" if d == today else "Tomorrow" if d == today + timedelta(days=1) else f"{d:%a} {d.day} {d:%b}"
        out.append(f'<div class="cu-row"><div class="cu-date">{when}</div><div><p class="row-text">'
                   f'<span class="dot dot-{tone}"></span>{html.escape(title)}</p>'
                   + (f'<p class="row-sub">{html.escape(detail)}</p>' if detail else "") + "</div></div>")
    st.html("".join(out))


def athlete_metrics(athlete, s, attendance=True):
    tours, loads, zone, ratio = s["tours"], s["loads"], s["zone"], s["ratio"]
    c1, c2, c3, c4 = st.columns(4)
    up = core.upcoming(tours, today)
    nxt = up.iloc[0] if not up.empty else None
    if nxt is None:
        c1.metric("Next tournament", "None")
    else:
        days = (nxt["start_date"] - today).days
        c1.metric("Next tournament", nxt["name"], "on now" if days <= 0 else f"in {days} days", delta_color="off",
                  **_NOARROW)
    ahead = upcoming_clashes(s)
    serious = sum(1 for c in ahead if c.kind in ("CIE", "SEE"))
    c2.metric("Clashes ahead", len(ahead), f"{serious} tests or exams" if serious else None, delta_color="inverse",
              **_NOARROW)
    attn = feature_call("plan", "logic", "attendance_status", con, int(athlete["id"]), today) if attendance else None
    if attn:
        c3.metric("Lowest attendance", f"{attn['pct']:.0f}%", attn["subject"],
                  delta_color={"high": "inverse", "moderate": "off"}.get(attn["risk"], "normal"), **_NOARROW)
    else:
        wk = loads.iloc[-7:].sum()
        c3.metric("Load this week", f"{int(wk)} AU", f"{int(wk - loads.iloc[-14:-7].sum()):+d} vs last week",
                  delta_color="off", **_NOARROW)
    c4.metric("Training load", zone, f"ACWR {ratio:.2f}" if ratio is not None else None,
              delta_color="inverse" if zone in ("High risk", "Caution") else "off", **_NOARROW)
    return serious


# st.metric(delta_arrow=...) arrived in Streamlit 1.5x; older versions show the arrow.
_ARROW = "delta_arrow" in inspect.signature(st.metric).parameters
_NOARROW = {"delta_arrow": "off"} if _ARROW else {}


def athlete_coming_up(aid, s, days=30):
    """Tests and tournament days in the next `days` days, soonest first."""
    rows = []
    ev = data.events(con, aid)
    for _, e in ev.iterrows():
        d = e["date"] if isinstance(e["date"], date) else date.fromisoformat(str(e["date"])[:10])
        if today <= d <= today + timedelta(days=days):
            rows.append((d, "amber" if e["kind"] in ("CIE", "SEE") else "blue", e["title"], e["kind"]))
    for _, t in core.upcoming(s["tours"], today).iterrows():
        leave, back = core.away_window(t.to_dict())
        if leave <= today + timedelta(days=days):
            n = len(s["clash_map"][int(t["id"])])
            rows.append((max(leave, today), "red" if n else "green", t["name"],
                         f"Away {leave:%d %b} to {back:%d %b}" + (f", {n} clashes" if n else ", no clashes")))
    return sorted(rows, key=lambda r: r[0])[:8]


def tournaments_entered(s):
    tours, clash_map = s["tours"], s["clash_map"]
    st.markdown("#### Tournaments")
    if tours.empty:
        st.html('<p class="empty">Not entered in any tournament yet.</p>')
        return
    show = tours[["name", "venue", "start_date", "end_date", "travel_before", "travel_after"]].copy()
    show["clashes"] = [len(clash_map[int(t)]) for t in tours["id"]]
    show["status"] = ["over" if e < today else "on now" if st_ <= today else "upcoming"
                      for st_, e in zip(tours["start_date"], tours["end_date"])]
    st.dataframe(show.rename(columns={"name": "Tournament", "venue": "Venue", "start_date": "Start", "end_date": "End",
                                      "travel_before": "Travel days before", "travel_after": "Travel days after",
                                      "clashes": "Clashes", "status": "Status"}),
                 hide_index=True, width="stretch")


def athlete_attention(athlete, s):
    """What an athlete should do next, most urgent first."""
    aid = int(athlete["id"])
    items = []
    up_ids = set(core.upcoming(s["tours"], today)["id"].astype(int)) if not s["tours"].empty else set()
    for r in feature_call("letters", "logic", "letters_for_athlete", con, aid) or []:
        if r["tournament_id"] not in up_ids:
            continue
        if r["rejected"] or r["needs_redo"]:
            items.append(("red", f"Your letter for **{r['tournament']}** needs a fresh copy.", "letters"))
        elif r["stage"] is None and any(c.kind in ("CIE", "SEE") for c in s["clash_map"].get(r["tournament_id"], [])):
            items.append(("red", f"Tests clash with **{r['tournament']}**. Download the exemption letter and start "
                                 "the sign-off.", "letters"))
    attn = feature_call("plan", "logic", "attendance_status", con, aid, today)
    if attn and attn["risk"] == "high":
        items.append(("red", f"Attendance in **{attn['subject']}** could drop to {attn['pct']:.0f}% "
                             f"(the college expects {attn['floor']}%"
                             + (f", or {attn['relaxed']}% with the Dean's permission)." if attn["relaxed"] < attn["floor"]
                                else ")."),
                      "attendance"))
    open_tests = [t for t in feature_call("squad", "logic", "missed_tests", con, aid) or []
                  if t["request"] is None and t["test_date"] >= today - timedelta(days=30)]
    if open_tests:
        items.append(("amber", f"{len(open_tests)} missed test{'s' if len(open_tests) > 1 else ''} without a make-up "
                               "request.", "makeups"))
    if s["zone"] == "High risk":
        items.append(("red", f"Training load is in the high-risk zone. {s['advice']}", "load"))
    elif s["zone"] == "Caution":
        items.append(("amber", f"Training load is climbing. {s['advice']}", "load"))
    unread = feature_call("letters", "logic", "unread_count", con, aid) or 0
    if unread:
        items.append(("blue", f"{unread} unread notification{'s' if unread > 1 else ''}.", "inbox"))
    pending = feature_call("plan", "logic", "to_answer", con, aid, today, 3) or []
    if pending:
        items.append(("blue", "Say whether you followed the last few days' plan.", "plan"))
    sess = data.sessions(con, aid)
    last = pd.to_datetime(sess["date"]).max().date() if not sess.empty else None
    if last is None or (today - last).days >= 3:
        items.append(("amber", "No training logged for 3 days or more."
                      if last else "Log your first training session.", "log"))
    w = data.wellness(con, aid)
    lastw = pd.to_datetime(w["date"]).max().date() if not w.empty else None
    if lastw is None or (today - lastw).days >= 7:
        items.append(("blue", "Weekly wellness check-in is due.", "log"))
    order = {"red": 0, "amber": 1, "blue": 2}
    return sorted(items, key=lambda i: order[i[0]])


def part_athlete_home(athlete):
    aid = int(athlete["id"])
    s = athlete_summary(aid)
    athlete_metrics(athlete, s)
    left, right = st.container(key="split").columns([3, 2], gap="medium")
    with left, card("To do", "todo"):
        attention_list(athlete_attention(athlete, s), "You're up to date.")
    with right, card("Coming up", "soon"):
        coming_up(athlete_coming_up(aid, s), "No tests or tournaments in the next 30 days.")
    if not s["loads"].empty and s["loads"].iloc[-28:].sum() > 0:
        with card("Training load, last 4 weeks (AU)", "load4"):
            st.bar_chart(s["loads"].iloc[-28:], height=180, color="#1F4E8C")
    tournaments_entered(s)


def part_clashes(athlete, s=None):
    s = s or athlete_summary(int(athlete["id"]))
    up = core.upcoming(s["tours"], today)
    if up.empty:
        st.info("No upcoming tournaments, so nothing can clash yet.")
    for _, t in up.iterrows():
        cl = s["clash_map"][int(t["id"])]
        summ = core.clash_summary(cl)
        with st.expander(f"{t['name']}  ·  {t['start_date']} to {t['end_date']}  ·  {len(cl)} clashes over "
                         f"{summ['days_affected']} days", expanded=bool(summ["CIE"] or summ["SEE"])):
            if not cl:
                st.success("Clean. Nothing academic falls inside this window.")
                continue
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("SEE exams", summ["SEE"]); m2.metric("CIE tests", summ["CIE"])
            m3.metric("Labs", summ["lab"]); m4.metric("Classes", summ["class"])
            st.dataframe(pd.DataFrame([c.as_dict() for c in cl]).drop(columns=["Severity"]), hide_index=True,
                         width="stretch")


def part_letter(athlete, s=None, read_only=False):
    aid = int(athlete["id"])
    s = s or athlete_summary(aid)
    up = core.upcoming(s["tours"], today)
    if up.empty:
        st.info("No upcoming tournament to write a letter for.")
        return
    opts = {int(t["id"]): f"{t['name']} ({t['start_date']})" for _, t in up.iterrows()}
    tid = st.selectbox("Tournament", list(opts), format_func=opts.get, key=f"letter_t_{aid}")
    t = up[up["id"] == tid].iloc[0].to_dict()
    cl = s["clash_map"][tid]
    first_day, last_day = core.away_window(t)
    st.write(f"Away from **{first_day}** to **{last_day}**, missing **{len(cl)}** items.")
    if cl:
        st.dataframe(pd.DataFrame([c.as_dict() for c in cl]).drop(columns=["Severity", "Tournament"]),
                     hide_index=True, width="stretch")
    docx = letterdoc.make_letter(con, athlete, t, cl)
    st.download_button("Download letter (.docx)", docx, icon=":material/download:", type="primary",
                       file_name=f"exemption_{athlete['usn']}_{t['start_date']}.docx",
                       mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                       key=f"dl_{aid}_{tid}",
                       on_click=None if read_only else feature_call,
                       args=None if read_only else ("letters", "logic", "create_letter", con, aid, tid),
                       kwargs=None if read_only else {"by": user.name})
    mail = letterdoc.make_email(con, athlete, t, cl)
    with st.expander("Email version (same text, to copy)", icon=":material/mail:"):
        st.markdown(f"**To:** {mail['to']}  \n**Cc:** {mail['cc']}")
        st.code(mail["subject"], language=None)
        st.code(mail["body"], language=None, wrap_lines=True)


def part_load(athlete, s=None):
    aid = int(athlete["id"])
    s = s or athlete_summary(aid)
    zone, advice, acwr_df = s["zone"], s["advice"], s["acwr_df"]
    {"High risk": st.error, "Caution": st.warning, "No data yet": st.info}.get(zone, st.success)(
        advice if zone == "No data yet" else f"**{zone}** · {advice}")
    sess = data.sessions(con, aid)
    if sess.empty:
        st.info("No sessions logged yet.")
        return
    st.markdown("**Daily load (AU)**")
    st.bar_chart(acwr_df["daily_load"])
    st.markdown("**Acute (7-day) vs chronic (28-day) average load**")
    st.line_chart(acwr_df[["acute_7d", "chronic_28d"]].dropna(how="all")
                  .rename(columns={"acute_7d": "7-day average", "chronic_28d": "28-day average"}))
    st.markdown("**ACWR over time**")
    r = acwr_df[["acwr"]].dropna().rename(columns={"acwr": "ACWR"})
    if not r.empty:
        r["high-risk line"] = 1.5
        r["sweet-spot floor"] = 0.8
        st.line_chart(r)
    st.markdown("**Recent sessions**")
    st.dataframe(session_table(sess.tail(10).iloc[::-1]), hide_index=True, width="stretch")


def part_wellness(athlete, s=None):
    aid = int(athlete["id"])
    s = s or athlete_summary(aid)
    w = data.wellness(con, aid)
    if w.empty:
        st.info("No check-ins yet.")
        return
    w["date"] = pd.to_datetime(w["date"])
    st.line_chart(w.set_index("date")[["sleep", "soreness", "stress"]])
    last = w.iloc[-1]
    if last["soreness"] >= 4 and s["zone"] in ("High risk", "Caution"):
        st.error("High soreness **and** a load spike in the same week. This is the pattern that precedes most "
                 "overuse injuries. Flag it to the coach.")
    elif last["stress"] >= 4:
        st.warning("Stress is high this week. Check Clashes: an exam or exemption issue may be behind it.")


SESSION_COLS = {"date": "Date", "minutes": "Minutes", "rpe": "RPE", "type": "Type"}


def session_table(sess):
    show = sess.drop(columns=[c for c in ("id", "athlete_id") if c in sess.columns]).rename(columns=SESSION_COLS)
    if "Minutes" in show and "RPE" in show:
        show["Load (AU)"] = (show["Minutes"] * show["RPE"]).astype(int)
    return show


def part_log(athlete):
    aid = int(athlete["id"])
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Log a session", anchor=False)
        with st.form("session"):
            d = st.date_input("Date", today, max_value=today)
            minutes = st.number_input("Minutes", 10, 300, 75, step=5)
            rpe = st.slider("How hard was it? (RPE 1 = very easy, 10 = maximal)", 1, 10, 6)
            stype = st.selectbox("Type", ["Skills", "Conditioning", "Match practice", "Match", "Gym", "Recovery"])
            if st.form_submit_button("Save session", type="primary"):
                data.add_session(con, aid, d, minutes, rpe, stype)
                st.toast(f"Saved: {minutes} min × RPE {rpe} = {int(core.session_load(minutes, rpe))} AU")
                st.rerun()
    with right:
        st.subheader("Weekly wellness check-in", anchor=False)
        with st.form("wellness"):
            d2 = st.date_input("Week of", today, key="wd")
            sleep = st.slider("Sleep quality this week", 1, 5, 3)
            sore = st.slider("Muscle soreness", 1, 5, 2)
            stress = st.slider("Academic / life stress", 1, 5, 2)
            if st.form_submit_button("Save check-in", type="primary"):
                data.add_wellness(con, aid, d2, sleep, sore, stress)
                st.toast("Check-in saved.")
                st.rerun()
    sess = data.sessions(con, aid)
    if not sess.empty:
        st.markdown("**Last few sessions**")
        st.dataframe(session_table(sess.tail(5).iloc[::-1]), hide_index=True, width="stretch")


def part_add_test(athlete):
    aid = int(athlete["id"])
    with st.form("event"):
        d3 = st.date_input("Date", today + timedelta(days=7), key="ed")
        kind = st.selectbox("Type", ["CIE", "SEE", "lab"])
        title = st.text_input("Title", placeholder="Data Structures CIE-3")
        if st.form_submit_button("Save date", type="primary"):
            if not title.strip():
                st.error("Give the test a title, for example the subject and which CIE it is.")
                st.stop()
            data.add_event(con, aid, d3, kind, title.strip())
            st.toast("Saved.")
            st.rerun()
    ev = data.events(con, aid)
    if not ev.empty:
        st.markdown("**Test dates on record**")
        st.dataframe(ev.drop(columns=[c for c in ("id", "athlete_id") if c in ev.columns]), hide_index=True,
                     width="stretch")


def render_athlete_detail(athlete):
    """Staff drill-down on one athlete: the athlete's own screens, read-only, as tabs."""
    aid = int(athlete["id"])
    s = athlete_summary(aid)
    st.subheader(f"{athlete['name']} · {athlete['usn']}", anchor=False)
    st.caption(f"{athlete['sport']} · {athlete['dept']} · {athlete['sem']} sem")
    health = user.role != "faculty"   # faculty never see training load or wellness
    tabs = st.tabs(["Overview", "Clashes", "Exemption letter"] + (["Training load", "Wellness"] if health else []))
    with tabs[0]:
        if health:
            athlete_metrics(athlete, s)
        tournaments_entered(s)
    with tabs[1]:
        part_clashes(athlete, s)
    with tabs[2]:
        part_letter(athlete, s, read_only=True)
    if health:
        with tabs[3]:
            part_load(athlete, s)
        with tabs[4]:
            part_wellness(athlete, s)


def squad_table(ids):
    rows = []
    for aid in ids:
        a = data.athlete(con, aid)
        s = athlete_summary(aid)
        ahead = upcoming_clashes(s)
        up = core.upcoming(s["tours"], today)
        nxt = up.iloc[0] if not up.empty else None
        rows.append({
            "Athlete": a["name"], "USN": a["usn"], "Sport": a["sport"], "Dept": a["dept"], "Sem": a["sem"],
            "Next tournament": nxt["name"] if nxt is not None else "-",
            "Days to go": max((nxt["start_date"] - today).days, 0) if nxt is not None else None,
            "Tests/exams clashing": sum(1 for c in ahead if c.kind in ("CIE", "SEE")), "All clashes": len(ahead),
            "ACWR": round(s["ratio"], 2) if s["ratio"] is not None else None, "Load zone": s["zone"],
            "Week load (AU)": int(s["loads"].iloc[-7:].sum()),
        })
    return pd.DataFrame(rows)


def colour(row):
    if row["Load zone"] == "High risk" or row["Tests/exams clashing"] > 0:
        return ["background-color: #fde2e2"] * len(row)
    if row["Load zone"] == "Caution":
        return ["background-color: #fff4d6"] * len(row)
    return [""] * len(row)


def visible_tournaments():
    tours = data.all_tournaments(con)
    if user.role == "coach" and user.sport:
        tours = tours[tours["sport"].str.lower() == user.sport.lower()]
    return tours


def render_squad(ids):
    if not ids:
        st.info("No athletes in your scope yet. Import the roster first.")
        return
    squad = squad_table(ids)
    st.dataframe(squad.style.apply(colour, axis=1).format({"ACWR": "{:.2f}"}, na_rep="-"), hide_index=True, width="stretch")
    k1, k2, k3 = st.columns(3)
    k1.metric("Athletes with exam clashes", int((squad["Tests/exams clashing"] > 0).sum()))
    k2.metric("Athletes in high-risk load zone", int((squad["Load zone"] == "High risk").sum()))
    k3.metric("Tournaments starting in next 30 days", len(core.starting_within(visible_tournaments(), today, 30)))


def athlete_picker(ids, key):
    if not ids:
        st.info("No athletes in your scope.")
        return None
    names = {aid: f"{a['name']} · {a['usn']}" for aid in ids for a in [data.athlete(con, aid)]}
    aid = st.selectbox("Athlete", ids, format_func=names.get, key=key)
    return data.athlete(con, aid)


def render_tournaments(ids):
    tours = visible_tournaments()
    athletes = data.athletes(con)
    athletes = athletes[athletes["id"].isin(ids)]
    names = dict(zip(athletes["id"].astype(int), athletes["name"] + " · " + athletes["usn"]))

    if not tours.empty:
        show = tours[["name", "sport", "venue", "start_date", "end_date", "travel_before", "travel_after"]].copy()
        show["athletes"] = [len(data.entries(con, t)) for t in tours["id"]]
        st.dataframe(show.rename(columns={"name": "Tournament", "sport": "Sport", "venue": "Venue", "start_date": "Start",
                                          "end_date": "End", "travel_before": "Travel days before",
                                          "travel_after": "Travel days after", "athletes": "Athletes"}),
                     hide_index=True, width="stretch")

        st.markdown("#### Change a tournament")
        opts = {int(t["id"]): f"{t['name']} ({t['start_date']})" for _, t in tours.iterrows()}
        tid = st.selectbox("Tournament", list(opts), format_func=opts.get, key="edit_t")
        t = data.tournament(con, tid)
        with st.form("edit_tourn"):
            name = st.text_input("Name", t["name"])
            venue = st.text_input("Venue", t["venue"])
            c1, c2, c3, c4 = st.columns(4)
            s = c1.date_input("Start", t["start_date"]); e = c2.date_input("End", t["end_date"])
            tb = c3.number_input("Travel days before", 0, 5, int(t["travel_before"]))
            ta = c4.number_input("Travel days after", 0, 5, int(t["travel_after"]))
            current = [a for a in data.entries(con, tid) if a in names]
            who = st.multiselect("Athletes", list(names), default=current, format_func=names.get)
            if st.form_submit_button("Save changes"):
                try:
                    changed = data.update_tournament(con, tid, name=name, venue=venue, start_date=s, end_date=e,
                                                     travel_before=int(tb), travel_after=int(ta))
                    # keep entries outside this coach's scope untouched
                    outside = [a for a in data.entries(con, tid) if a not in names]
                    data.set_entries(con, tid, outside + list(who))
                    st.success("Saved." + (f" Changed: {', '.join(changed)}." if changed else ""))
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))

    st.markdown("#### Add a tournament")
    with st.form("tourn"):
        name = st.text_input("Name", placeholder="Inter-Collegiate Badminton")
        if user.role == "coach" and user.sport:
            sport = user.sport
            st.text_input("Sport", sport, disabled=True)
        else:
            sports = sorted(set(athletes["sport"].dropna()))
            sport = (st.selectbox("Sport", sports) if sports
                     else st.text_input("Sport", help="Import the roster first to pick from your athletes' sports."))
        venue = st.text_input("Venue")
        c1, c2 = st.columns(2)
        s = c1.date_input("Start", today + timedelta(days=14)); e = c2.date_input("End", today + timedelta(days=15))
        c3, c4 = st.columns(2)
        tb = c3.number_input("Travel days before", 0, 5, 0); ta = c4.number_input("Travel days after", 0, 5, 0)
        who = st.multiselect("Athletes", list(names), format_func=names.get)
        if st.form_submit_button("Save tournament"):
            try:
                if not name.strip() or not (sport or "").strip():
                    raise ValueError("Give the tournament a name and a sport.")
                data.add_tournament(con, name, sport, venue, s, e, int(tb), int(ta), who, created_by=user.id)
                st.success("Saved. Entered athletes see the clashes on their next sign-in.")
                st.rerun()
            except ValueError as err:
                st.error(str(err))


def render_roster_import():
    creds = st.session_state.get("roster_credentials")
    if creds:
        with st.container(border=True):
            st.markdown(f"**One-time passwords for {len(creds)} new athlete{'s' if len(creds) > 1 else ''}**")
            st.caption("Shown once. Give each athlete their own password privately.")
            st.download_button("Download one-time passwords (.csv)", roster.credentials_csv(creds),
                               file_name=f"one-time-passwords-{today}.csv", mime="text/csv", type="primary",
                               icon=":material/download:", on_click="ignore")
            st.dataframe(pd.DataFrame(creds).rename(columns={"usn": "USN", "name": "Name", "password": "One-time password"}),
                         hide_index=True, width="stretch")
            if st.button("I've saved them, hide this list"):
                del st.session_state["roster_credentials"]
                st.rerun()
    if st.session_state.get("roster_result"):
        st.success(st.session_state.pop("roster_result"))
    st.download_button("Download a blank template", roster.TEMPLATE_CSV, file_name="roster_template.csv",
                       mime="text/csv", on_click="ignore")
    up = st.file_uploader("Roster file", type=["csv", "xlsx"])
    if not up:
        return
    try:
        df = roster.parse(up)
    except Exception:  # noqa: BLE001 - any parse failure is the file's, not the app's
        log.info("Roster file %r couldn't be read", up.name, exc_info=True)
        st.error("Couldn't read that file. Save it as .csv or .xlsx with one header row and try again.")
        return
    rows, problems = roster.validate(df)
    st.write(f"**{len(rows)}** athletes ready to import, **{len(problems)}** rows need attention.")
    if problems:
        with st.expander("Rows that will be skipped", expanded=True):
            st.markdown("\n".join(f"- {p}" for p in problems))
    if rows:
        preview = pd.DataFrame(rows)
        preview["status"] = ["update" if data.athlete_by_usn(con, r["usn"]) else "new" for r in rows]
        if user.role == "coach" and user.sport:
            other = preview[preview["sport"].str.lower() != user.sport.lower()]
            if not other.empty:
                st.warning(f"{len(other)} rows are for other sports. They will be imported, but only the PED sees them.")
        st.dataframe(preview, hide_index=True, width="stretch")
        if st.button(f"Import {len(rows)} athletes", type="primary"):
            res = roster.apply(con, rows)
            log.info("Roster import by %s: %s new, %s updated", user.username, res["created"], res["updated"])
            if res["credentials"]:
                st.session_state["roster_credentials"] = res["credentials"]
            st.session_state["roster_result"] = (f"Imported: {res['created']} new, {res['updated']} updated, "
                                                 f"{res['accounts']} logins created.")
            st.rerun()


def show_new_password(key):
    """A one-time password made on this page, shown until the admin hides it."""
    shown = st.session_state.get(key)
    if shown:
        who, pw = shown
        with st.container(border=True):
            st.markdown(f"One-time password for **{who}**:")
            st.code(pw, language=None)
            st.caption("Shown once. Give it to them privately.")
            if st.button("Done, hide it", key=f"{key}_hide"):
                del st.session_state[key]
                st.rerun()


def render_users():
    u = auth.users(con)
    u["must_change_password"] = u["must_change_password"].map({1: "One-time", 0: "Set"}).fillna("Set")
    u = u.drop(columns=["id", "athlete_id"]).fillna("").rename(columns={
        "username": "Username", "name": "Name", "role": "Role", "title": "Title", "dept": "Department",
        "sem": "Semester", "section": "Section", "sport": "Sport", "must_change_password": "Password"})
    st.dataframe(u, hide_index=True, width="stretch")
    st.markdown("#### Add a staff account")
    show_new_password("new_user_pw")
    with st.form("add_user"):
        c1, c2 = st.columns(2)
        username = c1.text_input("Username", placeholder="coach.cricket")
        name = c2.text_input("Full name")
        role = c1.selectbox("Role", ["coach", "faculty", "admin"])
        title = c2.selectbox("Title", ["", "coach", "ped", "teacher", "proctor", "hod"],
                             help="Coach with no sport = Physical Education Director.")
        sport = c1.text_input("Sport (coaches; leave blank for PED)")
        dept = c2.text_input("Department (faculty)")
        sem = c1.text_input("Semester (faculty, optional)", placeholder="3rd")
        section = c2.text_input("Section (faculty, optional)")
        if st.form_submit_button("Create account"):
            uname = username.strip().lower()
            if not uname or " " in uname:
                st.error("Choose a username without spaces, for example coach.cricket.")
            elif auth.user_by_username(con, uname):
                st.error(f"The username {uname} is taken.")
            else:
                pw = auth.temporary_password()
                auth.create_user(con, uname, name.strip() or uname, role, pw, title=title, dept=dept or None,
                                 sem=sem or None, section=section or None, sport=sport or None, must_change_password=True)
                log.info("%s created the %s account %s", user.username, role, uname)
                st.session_state["new_user_pw"] = (uname, pw)
                st.rerun()
    st.markdown("#### Change or remove an account")
    show_new_password("reset_pw")
    all_users = auth.users(con)
    opts = dict(zip(all_users["id"].astype(int), all_users["username"] + " (" + all_users["role"] + ")"))
    uid = st.selectbox("Account", list(opts), format_func=opts.get)
    u = auth.get_user(con, uid)
    with st.form("edit_user"):
        c1, c2 = st.columns(2)
        role = c1.selectbox("Role", list(auth.ROLES), index=list(auth.ROLES).index(u.role))
        title = c2.text_input("Title", u.title or "")
        sport = c1.text_input("Sport", u.sport or "")
        dept = c2.text_input("Department", u.dept or "")
        sem = c1.text_input("Semester", u.sem or "")
        section = c2.text_input("Section", u.section or "")
        a, b, c = st.columns(3)
        save = a.form_submit_button("Save")
        reset = b.form_submit_button("Reset password", disabled=(u.id == user.id),
                                     help="Makes a new one-time password and signs them out everywhere.")
        delete = c.form_submit_button("Delete account", disabled=(u.id == user.id))
        try:
            if save:
                auth.update_user(con, uid, role=role, title=title, sport=sport, dept=dept, sem=sem, section=section)
                st.success("Saved.")
                st.rerun()
            if reset:
                st.session_state["reset_pw"] = (u.username, auth.reset_password(con, uid))
                log.info("%s reset the password of %s", user.username, u.username)
                st.rerun()
            if delete:
                auth.delete_user(con, uid)
                log.info("%s deleted the account %s", user.username, u.username)
                st.rerun()
        except ValueError as err:
            st.error(str(err))


def render_backup():
    st.subheader("Backup and restore")
    last = data.get_meta(con, "last_backup_at")
    st.caption(f"Last backup downloaded: {last[:16].replace('T', ' ')}." if last else "No backup downloaded yet.")
    st.download_button("Download a backup", data.backup_bytes(con), icon=":material/download:",
                       file_name=f"planner-backup-{today}.db", mime="application/vnd.sqlite3",
                       on_click=lambda: data.set_meta(con, "last_backup_at", datetime.now().isoformat(timespec="seconds")))
    with st.expander("Restore from a backup"):
        st.warning("Restoring replaces everything in the planner with the backup, including accounts and settings. "
                   "Anything added since that backup is lost, and everyone has to sign in again.")
        with st.form("restore"):
            up = st.file_uploader("Backup file (.db)", type=["db", "sqlite", "sqlite3"])
            confirm = st.text_input('Type "RESTORE" to confirm')
            if st.form_submit_button("Restore", type="primary"):
                if up is None or confirm.strip() != "RESTORE":
                    st.error('Choose the backup file and type RESTORE in capitals.')
                else:
                    try:
                        res = data.restore_bytes(con, up.getvalue())
                    except ValueError as err:
                        st.error(str(err))
                    else:
                        log.info("%s restored a backup: %s", user.username, res)
                        auth.logout_session(con)
                        st.rerun()


def render_settings():
    st.subheader("College rules")
    cur = settings.all(con)
    with st.form("rules"):
        c1, c2 = st.columns(2)
        pct = c1.number_input(settings.LABELS["attendance_min_pct"], 0, 100, int(cur["attendance_min_pct"]))
        relaxed = c2.number_input(settings.LABELS["attendance_relaxed_pct"], 0, 100, int(cur["attendance_relaxed_pct"]),
                                  help="Accepted with the Dean's permission. Ignored when the option below is off.")
        relaxed_on = st.checkbox(settings.LABELS["attendance_relaxed_enabled"], bool(cur["attendance_relaxed_enabled"]),
                                 help="Off: there is a single attendance line, the required percentage.")
        rules = list(settings.ON_DUTY_RULES)
        od_rule = st.selectbox(settings.LABELS["on_duty_from"], rules, index=rules.index(settings.on_duty_rule(con)),
                               format_func=settings.ON_DUTY_RULES.get)
        cap = c1.number_input(settings.LABELS["max_on_duty_days"], 0, 180, int(cur["max_on_duty_days"]))
        c3, c4 = st.columns(2)
        s_start = c3.date_input(settings.LABELS["semester_start"],
                                date.fromisoformat(cur["semester_start"]) if cur["semester_start"] else None)
        s_end = c4.date_input(settings.LABELS["semester_end"],
                              date.fromisoformat(cur["semester_end"]) if cur["semester_end"] else None)
        if st.form_submit_button("Save rules"):
            if s_start and s_end and s_end < s_start:
                st.error("Semester end is before its start.")
            elif relaxed_on and relaxed > pct:
                st.error("The lower attendance can't be above the expected attendance.")
            else:
                for k, v in [("attendance_min_pct", pct), ("attendance_relaxed_pct", relaxed),
                             ("attendance_relaxed_enabled", relaxed_on), ("max_on_duty_days", cap),
                             ("semester_start", s_start.isoformat() if s_start else ""),
                             ("semester_end", s_end.isoformat() if s_end else "")]:
                    settings.set(con, k, v)
                settings.set_on_duty_rule(con, od_rule)
                st.success("Saved.")

    st.subheader("Exemption letter wording")
    with st.form("letter"):
        vals = {"college_name": st.text_input(settings.LABELS["college_name"], cur["college_name"])}
        vals["letter_addressee"] = st.radio(settings.LABELS["letter_addressee"], core.ADDRESSEES, horizontal=True,
                                            index=core.ADDRESSEES.index(cur["letter_addressee"])
                                            if cur["letter_addressee"] in core.ADDRESSEES else 0)
        for k in ("letter_to", "letter_through", "letter_subject", "letter_salutation"):
            vals[k] = st.text_input(settings.LABELS[k], cur[k])
        vals["letter_request"] = st.text_area(settings.LABELS["letter_request"], cur["letter_request"], height=120,
                                              help="Placeholders: {name} {usn} {dept} {sem} {sport} {proctor} "
                                                   "{tournament} {venue} {addressee}")
        vals["letter_closing"] = st.text_input(settings.LABELS["letter_closing"], cur["letter_closing"])
        vals["letter_signatures"] = st.text_input(settings.LABELS["letter_signatures"], cur["letter_signatures"])
        vals["letter_cc"] = st.text_input(settings.LABELS["letter_cc"], cur["letter_cc"])
        a, b = st.columns(2)
        if a.form_submit_button("Save wording"):
            for k, v in vals.items():
                settings.set(con, k, v)
            st.success("Saved. New downloads use this wording.")
        if b.form_submit_button("Restore default wording"):
            for k in vals:
                settings.set(con, k, settings.DEFAULTS[k])
            st.rerun()
    first = data.athletes(con)
    tours = data.all_tournaments(con)
    if not first.empty and not tours.empty:
        a = first.iloc[0].to_dict()
        t = tours.iloc[0].to_dict()
        st.download_button("Preview the letter", letterdoc.make_letter(con, a, t), file_name="letter_preview.docx",
                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                           on_click="ignore", help=f"Uses {a['name']} and {t['name']} to show the wording.")

    st.subheader("App address for QR codes")
    st.write(f"QR codes on letters currently open **{settings.base_url(con)}**.")
    with st.form("baseurl"):
        url = st.text_input(settings.LABELS["base_url"], cur["base_url"], placeholder="http://192.168.1.20:8501")
        if st.form_submit_button("Save address"):
            if url and not url.startswith(("http://", "https://")):
                st.error("Start the address with http:// or https://")
            else:
                settings.set(con, "base_url", url)
                st.rerun()
    try:
        import io

        import qrcode
        img = qrcode.make(settings.base_url(con))
        buf = io.BytesIO(); img.save(buf, format="PNG")
        st.image(buf.getvalue(), width=140)
    except ImportError:
        pass

    st.divider()
    render_backup()


def render_class_view(ids):
    st.subheader("Athletes in your class" if user.sem else f"Athletes in {user.dept or 'your department'}")
    rows = []
    for aid in ids:
        a = data.athlete(con, aid)
        s = athlete_summary(aid)
        for _, t in core.upcoming(s["tours"], today).iterrows():
            cl = s["clash_map"][int(t["id"])]
            first_day, last_day = core.away_window(t.to_dict())
            rows.append({"Athlete": a["name"], "USN": a["usn"], "Sem": a["sem"], "Section": a["section"],
                         "Tournament": t["name"], "Away from": first_day, "Away to": last_day,
                         "CIE/SEE missed": ", ".join(c.title for c in cl if c.kind in ("CIE", "SEE")) or "-",
                         "Labs missed": sum(1 for c in cl if c.kind == "lab")})
    if not rows:
        st.info("No upcoming sport absences for athletes in your scope.")
    else:
        st.dataframe(pd.DataFrame(rows).sort_values("Away from"), hide_index=True, width="stretch")

def staff_attention():
    """What a coach, PED, faculty member or admin should look at, most urgent first, and a few counts for Home."""
    items, counts = [], {"letters": 0, "makeups": 0, "high": 0, "away": 0}
    tours = visible_tournaments()
    upcoming = core.upcoming(tours, today) if not tours.empty else tours
    # Letters waiting for this person's signature or approval.
    waiting = 0
    letters_logic = None
    try:
        from features.letters import logic as letters_logic
    except ImportError:
        pass
    if letters_logic is not None and not upcoming.empty:
        for tid in upcoming["id"].astype(int):
            for r in letters_logic.letters_for_tournament(con, tid, athlete_ids=ids):
                if not r["letter_id"] or r["rejected"] or r["needs_redo"]:
                    continue
                nxt = letters_logic.next_stage(r["stage"])
                if nxt and nxt != "submitted" and letters_logic.can_advance_to(user, nxt, r["athlete_id"], con):
                    waiting += 1
    counts["letters"] = waiting
    if waiting:
        items.append(("red", f"{waiting} exemption letter{'s' if waiting > 1 else ''} waiting for your "
                             "signature or approval.", "letters"))
    reqs = feature_call("squad", "logic", "requests_table", con, ids, ["requested"])
    if reqs is not None and not reqs.empty:
        mine = [r for _, r in reqs.iterrows()
                if feature_call("squad", "logic", "can_decide", con, user, int(r["athlete_id"]))]
        counts["makeups"] = len(mine)
        if mine:
            items.append(("amber", f"{len(mine)} make-up test request{'s' if len(mine) > 1 else ''} to schedule.",
                          "makeups"))
    if auth.can(user, "view_squad"):
        soon = core.starting_within(tours, today, 14) if not tours.empty else tours
        risky, high = 0, []
        for aid in ids:
            s = athlete_summary(aid)
            if any(c.kind in ("CIE", "SEE") for c in upcoming_clashes(s)):
                risky += 1
            if s["zone"] == "High risk":
                high.append(data.athlete(con, aid)["name"])
        counts["high"] = len(high)
        if high:
            items.append(("red", f"High-risk training load: {', '.join(high[:4])}"
                                 f"{f' and {len(high) - 4} more' if len(high) > 4 else ''}.", "squad"))
        if risky:
            items.append(("amber", f"{risky} athlete{'s' if risky > 1 else ''} have tests clashing with an upcoming "
                                   "tournament.", "squad"))
        if len(soon):
            items.append(("blue", f"{len(soon)} tournament{'s start' if len(soon) > 1 else ' starts'} in the next 14 days. "
                                  "Check taper plans and letters.", "taper"))
        silent = feature_call("reminders", "logic", "silent_athletes", con, today, ids) or []
        if silent:
            items.append(("blue", f"{len(silent)} athlete{'s' if len(silent) > 1 else ''} haven't logged training "
                                  "for 3+ days.", "teamload"))
        inj = feature_call("records", "logic", "squad_injury_dashboard", con, ids, today)
        if inj and inj["current"]:
            out = sum(1 for c in inj["current"] if c["status"] == "out")
            items.append(("amber" if out else "blue", f"{out} injured and {len(inj['current']) - out} returning "
                                                      "from injury.", "injuries"))
    if auth.can(user, "view_class"):
        away = feature_call("verification", "logic", "upcoming_absences", con, ids, today, 14)
        if away is not None and not away.empty:
            counts["away"] = int(away["Athlete"].nunique())
            tests = int((away["Tests missed"] != "").sum())
            items.append(("blue", f"{away['Athlete'].nunique()} student{'s' if away['Athlete'].nunique() > 1 else ''} "
                                  f"away for sport in the next 14 days"
                                  f"{f', {tests} with tests to make up' if tests else ''}.", "absences"))
    if auth.can(user, "manage_users"):
        dels = feature_call("records", "logic", "deletion_requests", con) or []
        if dels:
            items.append(("red", f"{len(dels)} data deletion request{'s' if len(dels) > 1 else ''} to carry out.",
                          "privacy"))
        last = data.get_meta(con, "last_backup_at")
        if len(auth.users(con)) <= 1:
            items.append(("blue", "Add staff accounts for coaches and faculty.", "users"))
        if data.get_meta(con, "setting.college_name") is None:
            items.append(("blue", "Set the college name, attendance rules and letter wording.", "settings"))
        if not data.is_empty(con) and (not last or datetime.fromisoformat(last) < datetime.now() - timedelta(days=7)):
            items.append(("amber", "No backup downloaded in the last 7 days. Download one in Settings.", "settings"))
    if not ids and "roster" in page_keys:
        items.append(("blue", "Import the athlete roster.", "roster"))
    elif ids and auth.can(user, "manage_tournaments") and visible_tournaments().empty:
        items.append(("blue", "Add the first tournament.", "tournaments"))
    order = {"red": 0, "amber": 1, "blue": 2}
    return sorted(items, key=lambda i: order[i[0]]), counts


def staff_coming_up(days=30):
    """Tournaments starting soon (coach, PED, admin) or sport absences (faculty), soonest first."""
    rows = []
    if auth.can(user, "view_squad"):
        tours = visible_tournaments()
        soon = core.upcoming(tours, today) if not tours.empty else tours
        for _, t in soon.iterrows():
            if t["start_date"] > today + timedelta(days=days):
                continue
            entered = [a for a in data.entries(con, int(t["id"])) if a in ids]
            n = sum(len(core.find_clashes(t.to_dict(), data.timetable(con, a), data.events(con, a))) for a in entered)
            rows.append((max(t["start_date"], today), "red" if n else "green", t["name"],
                         f"{t['venue'] or t['sport']} · {len(entered)} athlete{'s' if len(entered) != 1 else ''}"
                         + (f" · {n} clashes" if n else "")))
    else:
        away = feature_call("verification", "logic", "upcoming_absences", con, ids, today, 14)
        if away is not None and not away.empty:
            for _, r in away.head(8).iterrows():
                d = r.get("Away from") or r.get("From") or today
                d = d if isinstance(d, date) else date.fromisoformat(str(d)[:10])
                rows.append((d, "amber" if r.get("Tests missed") else "blue", f"{r['Athlete']}",
                             str(r.get("Tournament", "")) + (f" · misses {r['Tests missed']}" if r.get("Tests missed")
                                                             else "")))
    return sorted(rows, key=lambda r: r[0])[:8]


def part_staff_home():
    items, counts = staff_attention()
    c = st.columns(4)
    if auth.can(user, "view_squad"):
        tours = visible_tournaments()
        c[0].metric("Athletes", len(ids))
        c[1].metric("Tournaments in 30 days", len(core.starting_within(tours, today, 30)) if not tours.empty else 0)
        c[2].metric("Letters waiting for you", counts["letters"])
        c[3].metric("High-risk training load", counts["high"])
    else:
        c[0].metric("Students", len(ids))
        c[1].metric("Away in 14 days", counts["away"])
        c[2].metric("Letters waiting for you", counts["letters"])
        c[3].metric("Make-up requests", counts["makeups"])
    left, right = st.container(key="split").columns([3, 2], gap="medium")
    with left, card("To do", "todo"):
        attention_list(items, "Nothing needs your attention.")
    with right, card("Coming up" if auth.can(user, "view_squad") else "Away for sport, next 14 days", "soon"):
        coming_up(staff_coming_up(), "No tournaments in the next 30 days." if auth.can(user, "view_squad")
                  else "Nobody is away for sport in the next two weeks.")


VERSION = "8"


def part_help():
    with card("Support", "support"):
        st.markdown(f"For a forgotten password, a wrong name, USN or class, or anything that doesn't look right, "
                    f"contact the sports office at {settings.get(con, 'college_name')}. Quote the reference number if "
                    "a page showed one.")
    st.caption(f"Dual-Career Planner, version {VERSION}")


# ===================================================================
#                              ROUTING BY ROLE
# ===================================================================
ids = auth.visible_athlete_ids(con, user)
# Daily reminders run on the first page load of the day (the feature dedupes; a failure never blocks the page).
try:
    feature_call("reminders", "logic", "run_if_due", con)
except Exception:  # noqa: BLE001
    log.exception("Daily reminders run failed")


def consent_gate():
    """
    Athletes must agree to the data notice (features/records) before using the app. Until they do,
    or after they withdraw, they only get the privacy page (read the notice, download, ask for deletion).
    Returns True when the normal app may be shown.
    """
    status = feature_call("records", "logic", "consent_status", con, user.athlete_id)
    if status is None or status["current"]:
        return True
    from features.records import logic as records_logic, ui as records_ui
    if not status["answered"] or status["accepted"]:   # never answered, or the notice changed since
        st.title("Before you start")
        if status["answered"]:
            st.info("The data notice changed since you last agreed. Please read it again.")
        st.markdown(records_logic.CONSENT_NOTICE)
        a, b = st.columns(2)
        if a.button("I agree", type="primary", key="gate_yes"):
            records_logic.set_consent(con, user.athlete_id, True)
            st.rerun()
        if b.button("Not now", key="gate_no"):
            st.session_state["consent_declined"] = True
            st.rerun()
        if not st.session_state.get("consent_declined"):
            return False
        st.divider()
    else:
        st.warning("You've withdrawn consent, so the planner is paused for you. You can agree again below, "
                   "download your data, or ask for it to be deleted.")
    run_feature_tab("Privacy & data", records_ui.render_privacy)
    return False


athlete = data.athlete(con, user.athlete_id) if user.role == "athlete" and user.athlete_id else None

feature_tabs = dict(features.tabs_for(user.role))


def core_ok(name):
    """Which core screens this user can open."""
    if name in ("athlete_home", "clashes", "letter", "load", "wellness", "log", "add_test"):
        return user.role == "athlete"
    if name == "staff_home":
        return user.role != "athlete"
    if name == "detail":
        return user.role != "athlete"
    if name == "squad" or name == "tournaments":
        return auth.can(user, "view_squad" if name == "squad" else "manage_tournaments")
    if name == "class_view":   # the basic class list, when the verification feature isn't installed
        return auth.can(user, "view_class") and "Upcoming absences" not in feature_tabs
    if name == "roster":
        return auth.can(user, "import_roster")
    if name in ("users", "settings"):
        return auth.can(user, "manage_users")
    return name in ("help", "privacy_policy", "terms")


def page_detail():
    a = athlete_picker(ids, "detail_pick")
    if a is not None:
        render_athlete_detail(a)


CORE = {
    "athlete_home": lambda: part_athlete_home(athlete),
    "clashes": lambda: part_clashes(athlete),
    "letter": lambda: part_letter(athlete),
    "load": lambda: part_load(athlete),
    "wellness": lambda: part_wellness(athlete),
    "log": lambda: part_log(athlete),
    "add_test": lambda: part_add_test(athlete),
    "staff_home": part_staff_home,
    "squad": lambda: render_squad(ids),
    "class_view": lambda: render_class_view(ids),
    "detail": lambda: page_detail(),
    "tournaments": lambda: render_tournaments(ids),
    "roster": render_roster_import,
    "users": render_users,
    "settings": render_settings,
    "help": part_help,
    "privacy_policy": lambda: legal.render(con, "privacy", show_title=False),
    "terms": lambda: legal.render(con, "terms", show_title=False),
}

pages = nav.build(user.role, feature_tabs, core_ok)
page_keys = {p.key for p in pages}
page = nav.current(pages, st.query_params)

# ----------------------------------------------------------------- sidebar
ROLE_LABEL = {"athlete": "Athlete", "coach": "Coach", "faculty": "Faculty", "admin": "Sports office admin"}
role_label = "Physical Education Director" if user.is_ped else ROLE_LABEL[user.role]
if user.role == "coach" and user.sport:
    role_label += f" · {user.sport}"
if user.role == "faculty":
    role_label = f"{(user.title or 'faculty').upper() if user.title == 'hod' else (user.title or 'faculty').title()}" \
                 + (f" · {user.dept}" if user.dept else "")
if athlete is not None:
    role_label = f"{athlete['usn']} · {athlete['sport']}"
with st.sidebar:
    brand_block()
nav_slot = st.sidebar.container()
st.sidebar.divider()
st.sidebar.html(f'<div class="who"><div class="who-name">{html.escape(user.name or user.username)}</div>'
                f'<div class="who-role">{html.escape(role_label)}</div></div>')
with st.sidebar.container(key="sidefoot"):
    with st.expander("Account", icon=":material/person:"):
        with st.form("chpw", clear_on_submit=True):
            p0 = st.text_input("Current password", type="password")
            p1 = st.text_input("New password", type="password")
            if st.form_submit_button("Change password"):
                try:
                    if auth.authenticate(con, user.username, p0) is None:
                        raise ValueError("Your current password isn't right.")
                    auth.set_password(con, user.id, p1)
                    auth.end_all_sessions(con, user.id, keep_token=st.session_state.get("session_token"))
                    st.success("Password updated. You were signed out on your other devices.")
                except (ValueError, auth.AccountLocked) as e:
                    st.error(str(e))
        if st.button("Sign out on every device"):
            auth.end_all_sessions(con, user.id)
            auth.logout_session(con)
            st.rerun()
    if st.button("Sign out", icon=":material/logout:", type="tertiary"):
        auth.logout_session(con)
        st.rerun()
if features.load_errors and auth.can(user, "manage_users"):
    st.sidebar.warning("Part of the planner didn't load (" + ", ".join(features.load_errors)
                       + "). Its pages are hidden. The details are in the server log.", icon=":material/warning:")

# ----------------------------------------------------------------- the page
if user.role == "athlete":
    if athlete is None:
        st.error("Your account isn't linked to an athlete record yet. Ask the sports office to import you in the roster.")
        st.stop()
    if not consent_gate():
        st.stop()
unread = (feature_call("letters", "logic", "unread_count", con, user.athlete_id) or 0) if athlete is not None else 0
nav.draw_sidebar(nav_slot, pages, page, {"inbox": unread})
nav.draw_topnav(pages, page)
if page.key == "home":   # Home greets by name instead of repeating "Home"
    first = athlete["name"].split()[0] if athlete is not None else (user.name or user.username)
    nav.draw_header(page, f"Hi {first}", kicker=f"{today:%A} {today.day} {today:%B}")
else:
    nav.draw_header(page)


def draw_part(kind, name, label):
    if kind == "core":
        CORE[name]()
    else:
        run_feature_tab(label, feature_tabs[name])


if len(page.parts) == 1:
    draw_part(page.parts[0][1], page.parts[0][2], page.title)
else:
    for (label, kind, name), t in zip(page.parts, st.tabs([p[0] for p in page.parts])):
        with t:
            draw_part(kind, name, label)
