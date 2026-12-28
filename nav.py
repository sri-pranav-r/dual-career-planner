"""
Navigation: which pages each role gets and how they are grouped. Each page's
one-line blurb is not shown in the app; it is the summary used by Help and by
docs/USER_GUIDE.md.

A page is made of one or more parts. A part is either a core screen drawn by
app.py ("core:<name>") or a feature tab by its label ("feature:<label>", see
docs/ARCHITECTURE.md). A page shows only the parts the signed-in role can use, as
sub-tabs when there are several. A page with no usable parts is left out.
Any feature tab that no page claims is still shown, under "More", so a new
feature is never unreachable.

The page in view is kept in the URL (?p=<key>).
"""
from __future__ import annotations

from dataclasses import dataclass, field

PARAM = "p"


@dataclass
class Page:
    key: str
    title: str
    icon: str                                # a Material icon, e.g. ":material/home:"
    blurb: str                               # what the page shows and what to do there
    parts: list[tuple[str, str]]             # [(sub-tab label, "core:<name>" | "feature:<label>")]
    section: str = ""
    roles: set[str] = field(default_factory=lambda: {"athlete", "coach", "faculty", "admin"})


def _p(key, title, icon, blurb, parts, roles=None):
    if isinstance(parts, str):
        parts = [(title, parts)]
    return Page(key, title, icon, blurb, parts, roles=set(roles) if roles else {"athlete", "coach", "faculty", "admin"})


# --------------------------------------------------------------------------- athlete
ATHLETE = [
    ("Today", [
        _p("home", "Home", ":material/home:",
           "Your week at a glance: what needs doing, your next tournament, clashes and training load.", "core:athlete_home"),
        _p("plan", "Next 14 days", ":material/event_note:",
           "A day-by-day plan that balances tests, travel and training. Tick whether you followed yesterday's advice.",
           "feature:Next 14 days"),
        _p("calendar", "Calendar", ":material/calendar_month:",
           "Classes, tests, tournaments and training on one month view. Pick a day to see what's on it.",
           "feature:Calendar"),
        _p("inbox", "Notifications", ":material/notifications:",
           "Messages about your tournaments and letters, such as a date change or a signature.",
           "feature:Notifications"),
    ]),
    ("Academics", [
        _p("clashes", "Clashes", ":material/warning:",
           "Every class, lab, CIE and SEE that falls inside a tournament window, travel days included.",
           "core:clashes"),
        _p("letters", "Exemption letters", ":material/description:",
           "Download the letter to the Dean of Student Affairs (or copy its email version), then follow it from "
           "the PED to the Dean's approval.",
           [("Download", "core:letter"), ("Sign-off progress", "feature:Letter status"),
            ("Faculty decisions", "feature:Letter approvals")]),
        _p("makeups", "Make-up tests", ":material/assignment_late:",
           "Ask for a make-up for each test a tournament makes you miss, and see when it's scheduled.",
           "feature:Make-up tests"),
        _p("attendance", "Attendance", ":material/percent:",
           "Your projected attendance once tournament days are counted, against the college's attendance rule.",
           "feature:Attendance risk"),
        _p("timetable", "Timetable and tests", ":material/table_view:",
           "Import your weekly timetable and add CIE, SEE or lab dates, so clashes are found automatically.",
           [("Timetable", "feature:Import timetable"), ("Add a test date", "core:add_test")]),
    ]),
    ("Training and health", [
        _p("log", "Log training", ":material/edit_note:",
           "Record each session (minutes and how hard it felt) and a 30-second weekly wellness check-in.",
           "core:log"),
        _p("load", "Training load", ":material/monitoring:",
           "Your daily load and the acute-to-chronic ratio (ACWR) that signals injury risk, plus wellness trends.",
           [("Load", "core:load"), ("Wellness", "core:wellness")]),
        _p("injuries", "Injuries", ":material/healing:",
           "Log an injury and follow a safe return-to-play ramp. Your coach sees these; faculty don't.",
           "feature:Injuries"),
        _p("taper", "Taper plan", ":material/trending_down:",
           "How to ease training before your next tournament so you arrive fresh.", "feature:Taper plan"),
    ]),
    ("You", [
        _p("summary", "Semester summary", ":material/summarize:",
           "Tournaments, missed classes, letters and training for the semester, as a downloadable report.",
           "feature:Semester summary"),
        _p("reminders", "Reminder settings", ":material/phone_iphone:",
           "Choose whether reminders also reach your phone by WhatsApp or SMS.", "feature:Reminder settings"),
        _p("privacy", "Privacy and data", ":material/shield_person:",
           "The data notice you agreed to, a download of everything stored about you, and deletion.",
           "feature:Privacy & data"),
        _p("help", "Help", ":material/help:",
           "What every page does, how the numbers are worked out, and the privacy policy and terms of use.",
           [("Help", "core:help"), ("Privacy policy", "core:privacy_policy"), ("Terms of use", "core:terms")]),
    ]),
]

# --------------------------------------------------------------------------- staff (coach, PED, faculty, admin)
STAFF = [
    ("Overview", [
        _p("home", "Home", ":material/home:",
           "What needs your attention today, with a shortcut to each item.", "core:staff_home"),
        _p("squad", "Squad", ":material/groups:",
           "Every athlete's next tournament, test clashes and training-load zone. Red rows need a conversation this week.",
           "core:squad", roles={"coach", "admin"}),
        _p("absences", "Upcoming absences", ":material/event_busy:",
           "Students away for sport in the coming weeks and the tests they will miss, to plan make-ups.",
           [("Upcoming absences", "feature:Upcoming absences"), ("Class list", "core:class_view")],
           roles={"faculty", "admin"}),
        _p("detail", "Athlete detail", ":material/person_search:",
           "Pick one athlete to see their clashes, letter, training load and wellness.", "core:detail"),
        _p("calendar", "Calendar", ":material/calendar_month:",
           "One athlete's classes, tests, tournaments and training on a month view.", "feature:Calendar"),
    ]),
    ("Tournaments and letters", [
        _p("tournaments", "Tournaments", ":material/emoji_events:",
           "Add tournaments and change dates or entries. Entered athletes' clashes update and they're notified.",
           "core:tournaments", roles={"coach", "admin"}),
        _p("selection", "Squad selection", ":material/how_to_reg:",
           "Choose who to enter with each athlete's clashes and load side by side, cleanest picks first.",
           "feature:Squad selection"),
        _p("letters", "Letters", ":material/description:",
           "Where every exemption letter is in the sign-off chain, with the step you can take next.",
           [("Sign-off board", "feature:Letter status"), ("Faculty decisions", "feature:Letter approvals"),
            ("Bulk download", "feature:Bulk letters")]),
        _p("reminders", "Reminders", ":material/notifications_active:",
           "Tournament reminders and logging nudges sent to athletes. Nothing leaves the app unless it's switched on.",
           "feature:Reminders"),
    ]),
    ("Academics", [
        _p("makeups", "Make-up tests", ":material/assignment_late:",
           "Make-up requests for tests missed for sport. Schedule or reject each one.", "feature:Make-up tests"),
        _p("attendance", "Attendance risk", ":material/percent:",
           "Who could fall below the college's attendance rule once tournament days are counted.",
           "feature:Attendance risk"),
        _p("exam_import", "Import exam calendar", ":material/upload_file:",
           "Upload the college calendar once a semester; CIE, SEE and lab dates go to every student in scope.",
           "feature:Import exam calendar"),
        _p("timetable", "Import timetable", ":material/table_view:",
           "Upload a class timetable for a whole class or one student.", "feature:Import timetable"),
    ]),
    ("Training and health", [
        _p("plan", "Next 14 days", ":material/event_note:",
           "One athlete's day-by-day plan balancing tests, travel and training, with the rule behind each tip.",
           "feature:Next 14 days"),
        _p("teamload", "Team load report", ":material/monitoring:",
           "This week's load per athlete: who spiked and who stopped logging.", "feature:Team load report"),
        _p("injuries", "Injuries", ":material/healing:",
           "Who is injured or returning, and the squad's injury pattern by month and body part.",
           "feature:Injuries"),
        _p("taper", "Taper plans", ":material/trending_down:",
           "Taper targets for athletes leaving for a tournament in the next 14 days.", "feature:Taper plan"),
        _p("pilot", "Pilot results", ":material/science:",
           "Whether athletes follow the Next 14 days suggestions, by rule and by athlete.",
           "feature:Pilot results"),
    ]),
    ("Reports and setup", [
        _p("summary", "Semester summary", ":material/summarize:",
           "Semester totals per athlete: tournaments, missed classes, letters and training.",
           "feature:Semester summary"),
        _p("export", "Export", ":material/download:",
           "Download everything you're allowed to see as CSV files.", "feature:Export"),
        _p("roster", "Roster import", ":material/group_add:",
           "Upload the sports roster spreadsheet. New athletes get a login and a one-time password to hand out.",
           "core:roster"),
        _p("users", "Users", ":material/manage_accounts:",
           "Staff accounts and roles: add, change or remove them, and reset a forgotten password.", "core:users"),
        _p("settings", "Settings", ":material/settings:",
           "College rules, letter wording, the app address used in QR codes, and backups.", "core:settings"),
        _p("privacy", "Privacy and consent", ":material/shield_person:",
           "Which athletes agreed to the data notice, and deletion requests to carry out.",
           "feature:Privacy & data"),
        _p("help", "Help", ":material/help:",
           "What every page does, how the numbers are worked out, and the privacy policy and terms of use.",
           [("Help", "core:help"), ("Privacy policy", "core:privacy_policy"), ("Terms of use", "core:terms")]),
    ]),
]

MORE = "More"


def catalog(role: str):
    return ATHLETE if role == "athlete" else STAFF


def build(role: str, feature_tabs: dict, core_ok) -> list[Page]:
    """
    The pages for a role, in menu order, with parts resolved.
    feature_tabs: {label: render_fn} for the role (features.tabs_for).
    core_ok(name) -> bool: whether a core part is available to this user.
    Each returned Page's parts are [(label, kind, target)] with kind "core" or "feature".
    """
    pages, claimed = [], set()
    for section, items in catalog(role):
        for p in items:
            if role not in p.roles:
                continue
            parts = []
            for label, src in p.parts:
                kind, name = src.split(":", 1)
                if kind == "feature" and name in feature_tabs:
                    parts.append((label, "feature", name))
                    claimed.add(name)
                elif kind == "core" and core_ok(name):
                    parts.append((label, "core", name))
            if parts:
                pages.append(Page(p.key, p.title, p.icon, p.blurb, parts, section, p.roles))
    for label in feature_tabs:
        if label not in claimed:
            key = "x-" + "".join(c if c.isalnum() else "-" for c in label.lower())
            pages.append(Page(key, label, ":material/extension:", f"{label}.", [(label, "feature", label)], MORE))
    return pages


def sections(pages: list[Page]) -> list[tuple[str, list[Page]]]:
    out: list[tuple[str, list[Page]]] = []
    for p in pages:
        if not out or out[-1][0] != p.section:
            out.append((p.section, []))
        out[-1][1].append(p)
    return out


def current(pages: list[Page], params) -> Page:
    key = params.get(PARAM)
    for p in pages:
        if p.key == key:
            return p
    return pages[0]


# --------------------------------------------------------------------------- drawing (Streamlit)
# The look: theme colours and fonts live in .streamlit/config.toml; this sheet does layout and the few
# things the theme can't (cards, the sidebar menu, the page header, phone layout).
CSS = """<style>
:root { --ink: #14213D; --muted: #5B6B82; --line: #DCE3EC; --card: #FFFFFF; --brand: #1F4E8C;
  --brand-soft: #E8EFF8; --red: #C0392B; --amber: #B7701C; --green: #2E7D4F; }
.block-container { padding-top: 2.2rem; padding-bottom: 4rem; max-width: 1280px; }
[data-testid="stMainBlockContainer"] h1, [data-testid="stMainBlockContainer"] h2 { letter-spacing: -0.015em; }
[data-testid="stMainBlockContainer"] h3 { font-size: 1.15rem; }
[data-testid="stMainBlockContainer"] h4 { font-size: 1rem; font-weight: 600; margin-top: 0.4rem; }

/* Page header: section name above the title, a rule below it. */
.page-kicker { font-size: 0.74rem; font-weight: 600; letter-spacing: 0.07em; text-transform: uppercase;
  color: var(--muted); margin-bottom: -1rem; }
.st-key-pagehead { border-bottom: 1px solid var(--line); padding-bottom: 0.7rem; margin-bottom: 0.8rem; }
.st-key-pagehead h2 { font-size: 1.75rem; }

/* Cards: metric tiles, bordered containers, forms and expanders sit on white. */
[data-testid="stMetric"] { background: var(--card); border: 1px solid var(--line); border-radius: 10px;
  padding: 0.85rem 1rem 0.8rem; height: 100%; }
[data-testid="stMetricLabel"] p { font-size: 0.8rem; font-weight: 500; color: var(--muted); }
[data-testid="stMetricValue"] { line-height: 1.25; }
[data-testid="stMetricValue"] > div { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
[data-testid="stMetricDelta"] { border-radius: 4px !important; font-size: 0.8rem; }
[data-testid="stForm"], [data-testid="stExpander"] details, [data-testid="stVerticalBlockBorderWrapper"][class*="st-key-"],
div[class*="st-key-card"] { background: var(--card); }
[data-testid="stForm"] { border-color: var(--line); border-radius: 10px; }
[data-testid="stExpander"] details { border-color: var(--line); border-radius: 10px; }
div[class*="st-key-card"] { border: 1px solid var(--line); border-radius: 10px; padding: 1rem 1.1rem; }
.card-title { font-size: 0.8rem; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase;
  color: var(--muted); margin: 0 0 0.2rem; }
[data-testid="stDataFrame"] { background: var(--card); border-radius: 8px; }
[data-testid="stAlert"] { border-radius: 8px; }
[data-testid="stTabs"] [data-baseweb="tab-list"] { gap: 1.4rem; border-bottom: 1px solid var(--line); }
[data-testid="stTabs"] [data-baseweb="tab"] { padding-left: 0; padding-right: 0; }
[data-testid="stTabs"] [data-baseweb="tab"] p { font-weight: 500; }

/* Rows in a list (to-dos, coming up): a coloured mark, the text, an action on the right. */
div[class*="st-key-row_"] { border-top: 1px solid var(--line); padding: 0.55rem 0 0.45rem; }
div[class*="st-key-row_0"] { border-top: none; }
.row-text { margin: 0; line-height: 1.4; }
.row-sub { margin: 0.1rem 0 0; font-size: 0.85rem; color: var(--muted); }
.dot { display: inline-block; width: 0.55rem; height: 0.55rem; border-radius: 2px; margin-right: 0.55rem;
  vertical-align: 0.08rem; }
.dot-red { background: var(--red); } .dot-amber { background: var(--amber); } .dot-blue { background: var(--brand); }
.dot-green { background: var(--green); }
.empty { color: var(--muted); margin: 0.3rem 0 0.2rem; }
.cu-row { display: flex; gap: 0.9rem; padding: 0.55rem 0; border-top: 1px solid var(--line); }
.cu-row:first-child { border-top: none; padding-top: 0.2rem; }
.cu-date { flex: 0 0 4.6rem; font-size: 0.85rem; font-weight: 600; color: var(--muted); padding-top: 0.05rem; }

/* Sidebar: brand, the grouped menu, the signed-in person at the bottom. */
[data-testid="stSidebarHeader"] { display: none; }
[data-testid="stSidebarUserContent"] { padding-top: 1.2rem; }
.brand { display: flex; align-items: center; gap: 0.65rem; padding: 0 0.4rem 0.4rem; }
.brand img { width: 34px; height: 34px; border-radius: 7px; }
.brand-name { font-weight: 700; font-size: 1rem; line-height: 1.15; color: var(--ink); }
.brand-org { font-size: 0.78rem; color: var(--muted); line-height: 1.2; }
.st-key-sidenav { gap: 0.05rem; }
.st-key-sidenav button { justify-content: flex-start !important; padding: 0.15rem 0.65rem !important;
  min-height: 2.05rem; border-radius: 7px; border: none !important; }
.st-key-sidenav button > div { justify-content: flex-start !important; }
.st-key-sidenav button p { font-size: 0.92rem; color: var(--ink); }
.st-key-sidenav button[data-testid="stBaseButton-tertiary"]:hover { background: #F0F3F8; }
.st-key-sidenav button[data-testid="stBaseButton-secondary"] { background: var(--brand-soft) !important; }
.st-key-sidenav button[data-testid="stBaseButton-secondary"] p { color: var(--brand); font-weight: 600; }
.st-key-sidenav button[data-testid="stBaseButton-secondary"] span { color: var(--brand); }
.nav-section { font-size: 0.7rem; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase;
  color: var(--muted); margin: 1rem 0 0.15rem 0.65rem; }
.who { padding: 0.2rem 0.4rem; }
.who-name { font-weight: 600; font-size: 0.92rem; }
.who-role { font-size: 0.8rem; color: var(--muted); }
.st-key-sidefoot button { justify-content: flex-start !important; }

/* Sign-in and setup screens: a centred card. */
[data-testid="stMainBlockContainer"]:has(.auth-brand) {
  max-width: 460px; margin: 6vh auto 2rem; background: var(--card); border: 1px solid var(--line);
  border-radius: 12px; padding: 1.8rem 1.8rem 1.2rem; }
[data-testid="stMainBlockContainer"]:has(.auth-brand) [data-testid="stForm"] { border: none; padding: 0; }
[data-testid="stMainBlockContainer"]:has(.auth-brand) h1 { font-size: 1.45rem; padding: 0.2rem 0 0.6rem; }
.auth-brand { display: flex; align-items: center; gap: 0.7rem; margin-bottom: 1.1rem; }
.auth-brand img { width: 40px; height: 40px; border-radius: 8px; }
.auth-title { font-size: 1.05rem; font-weight: 700; margin: 0; line-height: 1.2; }
.auth-sub { color: var(--muted); font-size: 0.9rem; margin: 0; }

/* Phones: the sidebar is tucked away, so a brand bar and a "Go to" menu sit at the top of the page. */
.st-key-topnav { display: none; }
@media (max-width: 640px) {
  .st-key-topnav { display: block; }
  .block-container { padding-top: 3.2rem; padding-left: 1rem; padding-right: 1rem; }
  .st-key-pagehead h2 { font-size: 1.4rem; }
  [data-testid="stMainBlockContainer"]:has(.auth-brand) { margin: 1rem auto; max-width: calc(100% - 2rem);
    padding: 1.3rem 1.1rem 0.8rem; }
  [data-testid="stMetricValue"] { font-size: 1.3rem; }
  div[class*="st-key-row_"] button { justify-content: flex-start !important; padding-left: 0 !important; }
  .st-key-split > div > [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
  div[class*="st-key-row_"] [data-testid="stColumn"], [class*="st-key-step_"] [data-testid="stColumn"] {
    flex: 1 1 100% !important; min-width: 100% !important; }
}
</style>"""


def go(key: str) -> None:
    import streamlit as st
    st.query_params[PARAM] = key


def draw_sidebar(parent, pages: list[Page], here: Page, counts: dict | None = None) -> None:
    """The grouped menu, drawn into `parent` (a container in the sidebar). counts: {page key: number to show}."""
    import streamlit as st
    counts = counts or {}
    with parent.container(key="sidenav"):
        for section, items in sections(pages):
            st.html(f'<div class="nav-section">{section}</div>')
            for p in items:
                label = f"{p.title} ({counts[p.key]})" if counts.get(p.key) else p.title
                st.button(label, key=f"nav_{p.key}", icon=p.icon, on_click=go, args=(p.key,),
                          type="secondary" if p.key == here.key else "tertiary", width="stretch")


def draw_topnav(pages: list[Page], here: Page) -> None:
    import streamlit as st

    def pick():
        go(st.session_state[f"topnav_{here.key}"])

    keys = [p.key for p in pages]
    names = {p.key: f"{p.section} · {p.title}" for p in pages}
    with st.container(key="topnav"):
        st.selectbox("Go to", keys, index=keys.index(here.key), format_func=names.get,
                     key=f"topnav_{here.key}", on_change=pick, label_visibility="collapsed")


def draw_header(page: Page, title: str | None = None, kicker: str | None = None) -> None:
    """The kicker (menu section, or a date on Home) and the page title. Explanations live in the guide."""
    import html

    import streamlit as st
    with st.container(key="pagehead"):
        if kicker or page.section:
            st.html(f'<div class="page-kicker">{html.escape(kicker or page.section)}</div>')
        st.header(title or page.title, anchor=False)
