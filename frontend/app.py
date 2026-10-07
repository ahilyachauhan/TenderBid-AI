import streamlit as st
import requests


# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="TenderBid AI",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)

BACKEND_URL = "http://127.0.0.1:8000"
REQUEST_TIMEOUT = 180


# ============================================================
# SESSION STATE
# ============================================================

if "page" not in st.session_state:
    st.session_state.page = "Dashboard"

if "uploaded_tender" not in st.session_state:
    st.session_state.uploaded_tender = None

if "company_profile" not in st.session_state:
    st.session_state.company_profile = None

if "analysis_result" not in st.session_state:
    st.session_state.analysis_result = None

if "selected_tender_id" not in st.session_state:
    st.session_state.selected_tender_id = None


# ============================================================
# PREMIUM THEME
# ============================================================

st.markdown(
    """
    <style>

    /* ========================================================
       GLOBAL
    ======================================================== */

    .stApp {
        background:
            radial-gradient(
                circle at 80% 0%,
                rgba(37, 99, 235, 0.07),
                transparent 30%
            ),
            #070b12;
        color: #e5e7eb;
    }

    .main .block-container {
        max-width: 1450px;
        padding-top: 2rem;
        padding-bottom: 4rem;
    }

    h1, h2, h3, h4 {
        color: #f8fafc !important;
        letter-spacing: -0.4px;
    }

    p {
        color: #94a3b8;
    }

    hr {
        border-color: #182334;
    }


    /* ========================================================
       SIDEBAR
    ======================================================== */

    section[data-testid="stSidebar"] {
        background: #04070d;
        border-right: 1px solid #182334;
    }

    section[data-testid="stSidebar"] > div {
        padding-top: 1.4rem;
    }

    section[data-testid="stSidebar"] .stButton button {
        background: transparent;
        border: 1px solid transparent;
        color: #8b98aa;
        text-align: left;
        font-weight: 600;
        border-radius: 9px;
        min-height: 42px;
    }

    section[data-testid="stSidebar"] .stButton button:hover {
        background: #0d1420;
        border-color: #1e2e44;
        color: #ffffff;
    }

    section[data-testid="stSidebar"]
    .stButton button[kind="primary"] {
        background: #10213b;
        border-color: #28528d;
        color: #ffffff;
    }


    /* ========================================================
       BRAND
    ======================================================== */

    .brand {
        font-size: 24px;
        font-weight: 850;
        letter-spacing: -0.7px;
        color: #f8fafc;
    }

    .brand-mark {
        color: #60a5fa;
    }

    .brand-subtitle {
        color: #64748b;
        font-size: 9px;
        font-weight: 800;
        letter-spacing: 2px;
        margin-top: 3px;
    }


    /* ========================================================
       PREMIUM CARDS
    ======================================================== */

    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: #0a1019;
        border: 1px solid #1a2637;
        border-radius: 14px;
    }


    /* ========================================================
       BUTTONS
    ======================================================== */

    .stButton button {
        background: #0c1421;
        border: 1px solid #26364d;
        color: #dbe4ef;
        border-radius: 9px;
        min-height: 42px;
        font-weight: 650;
    }

    .stButton button:hover {
        background: #101d31;
        border-color: #3b82f6;
        color: #ffffff;
    }

    .stButton button[kind="primary"] {
        background: #2563eb;
        border-color: #3b82f6;
        color: #ffffff;
    }

    .stButton button[kind="primary"]:hover {
        background: #1d4ed8;
    }


    /* ========================================================
       INPUTS
    ======================================================== */

    input,
    textarea {
        background: #080e17 !important;
        color: #e5e7eb !important;
        border-color: #263449 !important;
    }

    div[data-baseweb="select"] > div {
        background: #080e17;
        border-color: #263449;
    }


    /* ========================================================
       FILE UPLOADER
    ======================================================== */

    section[data-testid="stFileUploaderDropzone"] {
        background: #080e17;
        border: 1px dashed #30435f;
        border-radius: 12px;
    }


    /* ========================================================
       METRICS
    ======================================================== */

    div[data-testid="stMetric"] {
        background: #0a1019;
        border: 1px solid #1a2637;
        border-radius: 12px;
        padding: 15px;
    }

    div[data-testid="stMetricLabel"] {
        color: #718096 !important;
    }

    div[data-testid="stMetricValue"] {
        color: #f8fafc !important;
    }


    /* ========================================================
       PROGRESS
    ======================================================== */

    div[data-testid="stProgressBar"] {
        height: 8px;
    }


    /* ========================================================
       TABLE
    ======================================================== */

    [data-testid="stDataFrame"] {
        border: 1px solid #1a2637;
        border-radius: 12px;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# API HELPERS
# ============================================================

def backend_status():

    try:

        response = requests.get(
            f"{BACKEND_URL}/health",
            timeout=3
        )

        return response.status_code == 200

    except Exception:

        return False


def get_api(endpoint):

    try:

        response = requests.get(
            f"{BACKEND_URL}{endpoint}",
            timeout=30
        )

        return response

    except requests.exceptions.ConnectionError:

        return None

    except Exception:

        return None


def post_api(endpoint, **kwargs):

    try:

        response = requests.post(
            f"{BACKEND_URL}{endpoint}",
            timeout=REQUEST_TIMEOUT,
            **kwargs
        )

        return response

    except requests.exceptions.ConnectionError:

        st.error(
            "Cannot connect to TenderBid backend. "
            "Please start FastAPI on port 8000."
        )

        return None

    except requests.exceptions.Timeout:

        st.error(
            "Backend request timed out."
        )

        return None

    except Exception as error:

        st.error(
            f"Request failed: {error}"
        )

        return None


# ============================================================
# ANALYSIS HELPERS
# ============================================================

def get_matches(result):

    if not isinstance(result, dict):
        return []

    if isinstance(
        result.get("matches"),
        list
    ):

        return result["matches"]

    analysis = result.get("analysis")

    if isinstance(
        analysis,
        dict
    ):

        if isinstance(
            analysis.get("matches"),
            list
        ):

            return analysis["matches"]

    return []


def get_status(item):

    return str(
        item.get(
            "status",
            item.get(
                "result",
                item.get(
                    "match_status",
                    ""
                )
            )
        )
    )


def is_match(status):

    status = status.lower()

    return any(
        word in status
        for word in [
            "match",
            "fit",
            "pass",
            "eligible",
            "yes"
        ]
    )


def is_gap(status):

    status = status.lower()

    return any(
        word in status
        for word in [
            "gap",
            "fail",
            "no",
            "not"
        ]
    )


# ============================================================
# LOAD TENDERS
# ============================================================

def load_tenders():

    response = get_api("/tenders")

    if response is None:
        return []

    if not response.ok:
        return []

    try:

        data = response.json()

        if isinstance(data, list):
            return data

        if isinstance(data, dict):

            if isinstance(
                data.get("tenders"),
                list
            ):

                return data["tenders"]

            if isinstance(
                data.get("data"),
                list
            ):

                return data["data"]

        return []

    except Exception:

        return []


# ============================================================
# NORMALIZE TENDER
# ============================================================

def normalize_tender(tender):

    return {
        "id": tender.get(
            "id",
            tender.get(
                "tender_id",
                "—"
            )
        ),

        "title": tender.get(
            "title",
            tender.get(
                "filename",
                "Untitled Tender"
            )
        ),

        "source": tender.get(
            "source",
            "Uploaded"
        ),

        "status": tender.get(
            "status",
            "Uploaded"
        ),

        "requirements": tender.get(
            "requirements",
            tender.get(
                "requirement_count",
                "—"
            )
        ),

        "decision": tender.get(
            "decision",
            tender.get(
                "recommendation",
                "Pending"
            )
        ),

        "score": tender.get(
            "score",
            tender.get(
                "match_score",
                "—"
            )
        ),

        "risk": tender.get(
            "risk",
            "Not assessed"
        ),

        "deadline": tender.get(
            "deadline",
            tender.get(
                "submission_deadline",
                "—"
            )
        ),
    }


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:

    st.markdown(
        """
        <div class="brand">
            <span class="brand-mark">◈</span> TenderBid
        </div>

        <div class="brand-subtitle">
            BID DECISION INTELLIGENCE
        </div>
        """,
        unsafe_allow_html=True
    )

    st.markdown(
        "<br>",
        unsafe_allow_html=True
    )

    online = backend_status()

    if online:

        st.success(
            "● SYSTEM ONLINE"
        )

    else:

        st.error(
            "● BACKEND OFFLINE"
        )

    st.divider()

    st.caption(
        "WORKSPACE"
    )

    navigation = [
        ("Dashboard", "⌂"),
        ("Tender Portfolio", "▦"),
        ("New Tender", "＋"),
        ("Company Profile", "◎"),
        ("Analysis Results", "◫"),
    ]

    for page_name, icon in navigation:

        if st.button(
            f"{icon}  {page_name}",
            key=f"nav_{page_name}",
            use_container_width=True,
            type=(
                "primary"
                if st.session_state.page == page_name
                else "secondary"
            )
        ):

            st.session_state.page = page_name

            st.rerun()

    st.divider()

    st.caption(
        "PREFERENCES"
    )

    st.toggle(
        "Compact mode",
        value=False
    )

    st.toggle(
        "Show technical details",
        value=True
    )

    st.divider()

    st.caption(
        "TECHNOLOGY"
    )

    st.caption("FastAPI")
    st.caption("PostgreSQL")
    st.caption("Qdrant")
    st.caption("LLM + RAG")

    st.divider()

    st.caption(
        "TenderBid AI · Internal Prototype"
    )


# ============================================================
# DASHBOARD
# ============================================================

if st.session_state.page == "Dashboard":

    tender = st.session_state.uploaded_tender

    company = st.session_state.company_profile

    analysis = st.session_state.analysis_result

    matches = get_matches(
        analysis
    )

    matched = 0
    gaps = 0
    review = 0
    readiness = None

    if matches:

        for item in matches:

            status = get_status(item)

            if is_match(status):

                matched += 1

            elif is_gap(status):

                gaps += 1

            else:

                review += 1

        readiness = round(
            matched /
            len(matches) *
            100
        )

    # HEADER

    left_header, right_header = st.columns(
        [4, 1]
    )

    with left_header:

        st.title(
            "Bid Intelligence"
        )

        st.caption(
            "Executive view of tender qualification and pursuit readiness."
        )

    with right_header:

        if online:

            st.success(
                "SYSTEM ONLINE"
            )

        else:

            st.error(
                "BACKEND OFFLINE"
            )

    st.divider()

    # MAIN DECISION

    decision_col, summary_col = st.columns(
        [1.55, 1],
        gap="large"
    )

    with decision_col:

        with st.container(
            border=True
        ):

            st.caption(
                "AI PURSUIT ASSESSMENT"
            )

            st.subheader(
                "Should we pursue this tender?"
            )

            st.write(
                "TenderBid evaluates tender requirements, "
                "company capability alignment and qualification "
                "gaps to support evidence-based bid decisions."
            )

            if readiness is None:

                st.info(
                    "NOT ANALYZED"
                )

                st.caption(
                    "Run an analysis to generate the pursuit assessment."
                )

            elif readiness >= 80:

                st.success(
                    "RECOMMENDED DECISION: BID"
                )

                st.metric(
                    "Capability Alignment",
                    f"{readiness}%"
                )

            elif readiness >= 60:

                st.warning(
                    "RECOMMENDED DECISION: REVIEW"
                )

                st.metric(
                    "Capability Alignment",
                    f"{readiness}%"
                )

            else:

                st.error(
                    "RECOMMENDED DECISION: NO-BID"
                )

                st.metric(
                    "Capability Alignment",
                    f"{readiness}%"
                )

    with summary_col:

        with st.container(
            border=True
        ):

            st.caption(
                "ACTIVE TENDER"
            )

            if tender:

                st.subheader(
                    tender.get(
                        "filename",
                        "Tender"
                    )
                )

                st.caption(
                    f'Tender ID: '
                    f'{tender.get("tender_id", "—")}'
                )

                st.divider()

                st.metric(
                    "Requirements",
                    tender.get(
                        "requirements",
                        0
                    )
                )

                if company:

                    st.success(
                        "Company profile ready"
                    )

                else:

                    st.warning(
                        "Company profile required"
                    )

            else:

                st.subheader(
                    "No tender selected"
                )

                st.caption(
                    "Upload a tender to begin."
                )

                st.divider()

                st.metric(
                    "Requirements",
                    0
                )

                st.info(
                    "Tender portfolio is empty."
                )

    st.markdown(
        "###"
    )

    if not tender:

        if st.button(
            "＋  Upload New Tender",
            type="primary",
            use_container_width=True
        ):

            st.session_state.page = "New Tender"

            st.rerun()

    elif not company:

        if st.button(
            "◎  Configure Company Profile",
            type="primary",
            use_container_width=True
        ):

            st.session_state.page = "Company Profile"

            st.rerun()

    elif not matches:

        if st.button(
            "Run AI Assessment →",
            type="primary",
            use_container_width=True
        ):

            st.session_state.page = "Analysis Results"

            st.rerun()

    else:

        if st.button(
            "Open Full Analysis →",
            type="primary",
            use_container_width=True
        ):

            st.session_state.page = "Analysis Results"

            st.rerun()

    # PIPELINE

    st.subheader(
        "Decision Pipeline"
    )

    p1, p2, p3, p4 = st.columns(4)

    steps = [
        (
            p1,
            "01",
            "DOCUMENT",
            "Tender uploaded",
            bool(tender)
        ),
        (
            p2,
            "02",
            "EXTRACTION",
            "Requirements identified",
            bool(
                tender and
                tender.get(
                    "requirements",
                    0
                )
            )
        ),
        (
            p3,
            "03",
            "MATCHING",
            "Capability evaluated",
            bool(matches)
        ),
        (
            p4,
            "04",
            "DECISION",
            "Pursuit recommendation",
            bool(matches)
        ),
    ]

    for column, number, title, caption, complete in steps:

        with column:

            with st.container(
                border=True
            ):

                if complete:

                    st.success(
                        "✓"
                    )

                else:

                    st.info(
                        number
                    )

                st.markdown(
                    f"**{title}**"
                )

                st.caption(
                    caption
                )

    # INTELLIGENCE

    st.subheader(
        "Tender Intelligence"
    )

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        st.metric(
            "Requirements",
            tender.get(
                "requirements",
                0
            )
            if tender
            else "—"
        )

        st.caption(
            "Extracted requirements"
        )

    with c2:

        st.metric(
            "Matched",
            matched
            if matches
            else "—"
        )

        st.caption(
            "Capability alignment"
        )

    with c3:

        st.metric(
            "Gaps",
            gaps
            if matches
            else "—"
        )

        st.caption(
            "Potential issues"
        )

    with c4:

        st.metric(
            "Review",
            review
            if matches
            else "—"
        )

        st.caption(
            "Human validation"
        )

    # READINESS

    st.subheader(
        "Decision Readiness"
    )

    if readiness is None:

        st.info(
            "Upload a tender, configure the company profile "
            "and run AI analysis to calculate bid readiness."
        )

    else:

        st.progress(
            readiness / 100
        )

        st.caption(
            f"Capability alignment: {readiness}%"
        )


# ============================================================
# TENDER PORTFOLIO
# ============================================================

elif st.session_state.page == "Tender Portfolio":

    st.title(
        "Tender Portfolio"
    )

    st.caption(
        "Central workspace for discovering, prioritizing and managing tenders."
    )

    # --------------------------------------------------------
    # LOAD DATABASE TENDERS
    # --------------------------------------------------------

    tenders = load_tenders()

    normalized_tenders = [
        normalize_tender(tender)
        for tender in tenders
    ]

    # Also include currently uploaded tender
    # if it is not returned by the backend.

    current = st.session_state.uploaded_tender

    if current:

        current_id = current.get(
            "tender_id"
        )

        already_exists = any(
            str(item["id"]) ==
            str(current_id)
            for item in normalized_tenders
        )

        if not already_exists:

            normalized_tenders.insert(
                0,
                normalize_tender(
                    current
                )
            )

    # --------------------------------------------------------
    # PORTFOLIO KPI
    # --------------------------------------------------------

    total_tenders = len(
        normalized_tenders
    )

    bid_count = 0
    review_count = 0
    no_bid_count = 0

    for tender_item in normalized_tenders:

        decision = str(
            tender_item.get(
                "decision",
                ""
            )
        ).upper()

        if "BID" == decision:

            bid_count += 1

        elif "REVIEW" in decision:

            review_count += 1

        elif "NO-BID" in decision:

            no_bid_count += 1

    k1, k2, k3, k4 = st.columns(4)

    with k1:

        st.metric(
            "TOTAL TENDERS",
            total_tenders
        )

    with k2:

        st.metric(
            "BID OPPORTUNITIES",
            bid_count
        )

    with k3:

        st.metric(
            "REVIEW",
            review_count
        )

    with k4:

        st.metric(
            "NO-BID",
            no_bid_count
        )

    st.markdown(
        "###"
    )

    # --------------------------------------------------------
    # FILTER BAR
    # --------------------------------------------------------

    search_col, status_col, source_col, sort_col = st.columns(
        [2.2, 1, 1, 1.2]
    )

    with search_col:

        search = st.text_input(
            "Search",
            placeholder="Search tender name or ID...",
            label_visibility="collapsed"
        )

    with status_col:

        status_filter = st.selectbox(
            "Status",
            [
                "All",
                "BID",
                "REVIEW",
                "NO-BID",
                "Pending"
            ],
            label_visibility="collapsed"
        )

    with source_col:

        source_options = ["All"]

        for item in normalized_tenders:

            source = str(
                item.get(
                    "source",
                    "Uploaded"
                )
            )

            if source not in source_options:

                source_options.append(
                    source
                )

        source_filter = st.selectbox(
            "Source",
            source_options,
            label_visibility="collapsed"
        )

    with sort_col:

        sort_option = st.selectbox(
            "Sort",
            [
                "Latest",
                "Highest Match",
                "Lowest Match",
                "A-Z"
            ],
            label_visibility="collapsed"
        )

    # --------------------------------------------------------
    # FILTER
    # --------------------------------------------------------

    filtered = []

    for item in normalized_tenders:

        title = str(
            item.get(
                "title",
                ""
            )
        ).lower()

        tender_id = str(
            item.get(
                "id",
                ""
            )
        ).lower()

        decision = str(
            item.get(
                "decision",
                "Pending"
            )
        ).upper()

        source = str(
            item.get(
                "source",
                "Uploaded"
            )
        )

        # SEARCH

        if search:

            search_lower = search.lower()

            if (
                search_lower not in title
                and
                search_lower not in tender_id
            ):

                continue

        # STATUS

        if status_filter != "All":

            if status_filter == "Pending":

                if decision in [
                    "BID",
                    "REVIEW",
                    "NO-BID"
                ]:

                    continue

            elif status_filter not in decision:

                continue

        # SOURCE

        if source_filter != "All":

            if source != source_filter:

                continue

        filtered.append(
            item
        )

    # --------------------------------------------------------
    # SORT
    # --------------------------------------------------------

    if sort_option == "A-Z":

        filtered.sort(
            key=lambda x: str(
                x.get(
                    "title",
                    ""
                )
            ).lower()
        )

    elif sort_option == "Highest Match":

        filtered.sort(
            key=lambda x: float(
                x.get(
                    "score",
                    0
                )
                if str(
                    x.get(
                        "score",
                        ""
                    )
                ).replace(
                    ".",
                    "",
                    1
                ).isdigit()
                else 0
            ),
            reverse=True
        )

    elif sort_option == "Lowest Match":

        filtered.sort(
            key=lambda x: float(
                x.get(
                    "score",
                    0
                )
                if str(
                    x.get(
                        "score",
                        ""
                    )
                ).replace(
                    ".",
                    "",
                    1
                ).isdigit()
                else 0
            )
        )

    # --------------------------------------------------------
    # RESULTS
    # --------------------------------------------------------

    st.caption(
        f"Showing {len(filtered)} of {total_tenders} tenders"
    )

    if not filtered:

        with st.container(
            border=True
        ):

            st.info(
                "No tenders match the selected filters."
            )

            if st.button(
                "＋ Upload First Tender",
                type="primary"
            ):

                st.session_state.page = "New Tender"

                st.rerun()

    else:

        for tender_item in filtered:

            tender_id = tender_item.get(
                "id",
                "—"
            )

            title = tender_item.get(
                "title",
                "Untitled Tender"
            )

            source = tender_item.get(
                "source",
                "Uploaded"
            )

            requirements = tender_item.get(
                "requirements",
                "—"
            )

            score = tender_item.get(
                "score",
                "—"
            )

            risk = tender_item.get(
                "risk",
                "Not assessed"
            )

            deadline = tender_item.get(
                "deadline",
                "—"
            )

            decision = str(
                tender_item.get(
                    "decision",
                    "Pending"
                )
            ).upper()

            with st.container(
                border=True
            ):

                title_col, decision_col = st.columns(
                    [4, 1]
                )

                with title_col:

                    st.subheader(
                        title
                    )

                    st.caption(
                        f"Tender #{tender_id}  ·  {source}"
                    )

                with decision_col:

                    if decision == "BID":

                        st.success(
                            "BID"
                        )

                    elif decision == "REVIEW":

                        st.warning(
                            "REVIEW"
                        )

                    elif "NO-BID" in decision:

                        st.error(
                            "NO-BID"
                        )

                    else:

                        st.info(
                            "PENDING"
                        )

                m1, m2, m3, m4 = st.columns(4)

                with m1:

                    st.caption(
                        "REQUIREMENTS"
                    )

                    st.write(
                        f"**{requirements}**"
                    )

                with m2:

                    st.caption(
                        "MATCH SCORE"
                    )

                    st.write(
                        f"**{score}**"
                    )

                with m3:

                    st.caption(
                        "RISK"
                    )

                    st.write(
                        f"**{risk}**"
                    )

                with m4:

                    st.caption(
                        "DEADLINE"
                    )

                    st.write(
                        f"**{deadline}**"
                    )

                st.divider()

                action_col, spacer = st.columns(
                    [1, 3]
                )

                with action_col:

                    if st.button(
                        "View Analysis →",
                        key=f"view_{tender_id}",
                        use_container_width=True
                    ):

                        st.session_state.selected_tender_id = tender_id

                        st.session_state.page = "Analysis Results"

                        st.rerun()


# ============================================================
# NEW TENDER
# ============================================================

elif st.session_state.page == "New Tender":

    st.title(
        "New Tender"
    )

    st.caption(
        "Upload a tender document and start document intelligence."
    )

    with st.container(
        border=True
    ):

        st.subheader(
            "Tender Document"
        )

        st.caption(
            "Supported format: PDF"
        )

        uploaded_file = st.file_uploader(
            "Upload tender",
            type=["pdf"]
        )

        if uploaded_file:

            st.info(
                f"Selected: {uploaded_file.name}"
            )

            file_size_mb = (
                uploaded_file.size /
                1024 /
                1024
            )

            st.caption(
                f"File size: {file_size_mb:.2f} MB"
            )

            if st.button(
                "Run Document Intelligence →",
                type="primary",
                use_container_width=True
            ):

                with st.spinner(
                    "Processing tender document..."
                ):

                    response = post_api(
                        "/upload-tender",
                        files={
                            "file": (
                                uploaded_file.name,
                                uploaded_file.getvalue(),
                                "application/pdf"
                            )
                        }
                    )

                if response and response.ok:

                    data = response.json()

                    st.session_state.uploaded_tender = data

                    st.session_state.analysis_result = None

                    st.success(
                        "Tender uploaded and indexed successfully."
                    )

                    st.rerun()

                elif response:

                    st.error(
                        f"Backend error "
                        f"{response.status_code}: "
                        f"{response.text}"
                    )

    if st.session_state.uploaded_tender:

        data = st.session_state.uploaded_tender

        st.subheader(
            "Processing Summary"
        )

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "Tender ID",
            data.get(
                "tender_id",
                "—"
            )
        )

        c2.metric(
            "Pages",
            data.get(
                "pages",
                "—"
            )
        )

        c3.metric(
            "Chunks",
            data.get(
                "chunks",
                "—"
            )
        )

        c4.metric(
            "Requirements",
            data.get(
                "requirements",
                "—"
            )
        )


# ============================================================
# COMPANY PROFILE
# ============================================================

elif st.session_state.page == "Company Profile":

    st.title(
        "Company Profile"
    )

    st.caption(
        "Define the capabilities used for tender qualification."
    )

    left, right = st.columns(
        [1.2, .8]
    )

    with left:

        with st.container(
            border=True
        ):

            st.subheader(
                "Company Information"
            )

            company_name = st.text_input(
                "Company Name",
                placeholder="Example: L&T Technology Services"
            )

            c1, c2 = st.columns(2)

            with c1:

                years = st.number_input(
                    "Years of Experience",
                    min_value=0,
                    value=0
                )

            with c2:

                turnover = st.number_input(
                    "Annual Turnover",
                    min_value=0.0,
                    value=0.0
                )

            domains = st.text_area(
                "Business Domains",
                placeholder=(
                    "Automotive, Manufacturing, Engineering..."
                )
            )

            certifications = st.text_area(
                "Certifications",
                placeholder=(
                    "ISO, CMMI, SOC..."
                )
            )

            projects = st.text_area(
                "Completed Projects",
                placeholder=(
                    "Relevant projects and references..."
                )
            )

            if st.button(
                "Save Company Profile →",
                type="primary",
                use_container_width=True
            ):

                if not company_name.strip():

                    st.warning(
                        "Please enter the company name."
                    )

                else:

                    response = post_api(
                        "/company-profile",
                        params={
                            "company_name": company_name,
                            "years_of_experience": int(years),
                            "annual_turnover": float(turnover),
                            "domains": domains,
                            "certifications": certifications,
                            "completed_projects": projects
                        }
                    )

                    if response and response.ok:

                        data = response.json()

                        st.session_state.company_profile = {
                            **data,
                            "years_of_experience": int(years),
                            "annual_turnover": float(turnover),
                            "domains": domains,
                            "certifications": certifications,
                            "completed_projects": projects
                        }

                        st.success(
                            "Company profile saved successfully."
                        )

                        st.rerun()

                    elif response:

                        st.error(
                            f"Backend error "
                            f"{response.status_code}: "
                            f"{response.text}"
                        )

    with right:

        with st.container(
            border=True
        ):

            st.subheader(
                "Profile Status"
            )

            profile = (
                st.session_state.company_profile
            )

            if profile:

                st.success(
                    "PROFILE ACTIVE"
                )

                st.metric(
                    "Company ID",
                    profile.get(
                        "company_id",
                        "—"
                    )
                )

                st.metric(
                    "Experience",
                    f'{profile.get("years_of_experience", 0)} years'
                )

                st.metric(
                    "Annual Turnover",
                    profile.get(
                        "annual_turnover",
                        "—"
                    )
                )

                with st.expander(
                    "View capabilities"
                ):

                    st.write(
                        "**Domains**"
                    )

                    st.write(
                        profile.get(
                            "domains",
                            "Not specified"
                        )
                    )

                    st.write(
                        "**Certifications**"
                    )

                    st.write(
                        profile.get(
                            "certifications",
                            "Not specified"
                        )
                    )

                    st.write(
                        "**Projects**"
                    )

                    st.write(
                        profile.get(
                            "completed_projects",
                            "Not specified"
                        )
                    )

            else:

                st.warning(
                    "PROFILE NOT CONFIGURED"
                )

                st.caption(
                    "Create a company profile before running analysis."
                )


# ============================================================
# ANALYSIS RESULTS
# ============================================================

elif st.session_state.page == "Analysis Results":

    st.title(
        "Bid Analysis"
    )

    st.caption(
        "Evaluate tender requirements against company capabilities."
    )

    tender = st.session_state.uploaded_tender

    company = st.session_state.company_profile

    # --------------------------------------------------------
    # IF PORTFOLIO ITEM SELECTED
    # --------------------------------------------------------

    selected_id = (
        st.session_state.selected_tender_id
    )

    if selected_id and tender:

        if str(
            tender.get(
                "tender_id"
            )
        ) != str(selected_id):

            st.info(
                "The selected portfolio tender is stored in the "
                "database. Open its analysis once the backend "
                "analysis retrieval endpoint is available."
            )

    if not tender:

        st.warning(
            "Upload a tender first."
        )

        if st.button(
            "Go to New Tender →",
            type="primary"
        ):

            st.session_state.page = "New Tender"

            st.rerun()

    elif not company:

        st.warning(
            "Configure the company profile first."
        )

        if st.button(
            "Go to Company Profile →",
            type="primary"
        ):

            st.session_state.page = "Company Profile"

            st.rerun()

    else:

        with st.container(
            border=True
        ):

            st.subheader(
                "Active Tender"
            )

            st.write(
                tender.get(
                    "filename",
                    "Tender document"
                )
            )

            st.caption(
                f'Tender ID: '
                f'{tender.get("tender_id", "—")}'
            )

        if st.button(
            "Run AI Capability Analysis →",
            type="primary",
            use_container_width=True
        ):

            with st.spinner(
                "Running AI capability analysis..."
            ):

                response = post_api(
                    f"/ai-match/"
                    f"{tender.get('tender_id')}/"
                    f"{company.get('company_id')}"
                )

            if response and response.ok:

                st.session_state.analysis_result = (
                    response.json()
                )

                st.success(
                    "AI analysis completed."
                )

                st.rerun()

            elif response:

                st.error(
                    f"Backend error "
                    f"{response.status_code}: "
                    f"{response.text}"
                )

        result = (
            st.session_state.analysis_result
        )

        matches = get_matches(
            result
        )

        if matches:

            total = len(matches)

            matched = sum(
                is_match(
                    get_status(item)
                )
                for item in matches
            )

            gaps = sum(
                is_gap(
                    get_status(item)
                )
                for item in matches
            )

            review = (
                total -
                matched -
                gaps
            )

            readiness = round(
                matched /
                total *
                100
            )

            if readiness >= 80:

                st.success(
                    "RECOMMENDED DECISION: BID"
                )

            elif readiness >= 60:

                st.warning(
                    "RECOMMENDED DECISION: REVIEW"
                )

            else:

                st.error(
                    "RECOMMENDED DECISION: NO-BID"
                )

            st.metric(
                "Capability Alignment",
                f"{readiness}%"
            )

            c1, c2, c3, c4 = st.columns(4)

            c1.metric(
                "Requirements",
                total
            )

            c2.metric(
                "Matched",
                matched
            )

            c3.metric(
                "Gaps",
                gaps
            )

            c4.metric(
                "Review",
                review
            )

            st.subheader(
                "Requirement Assessment"
            )

            for index, item in enumerate(
                matches,
                start=1
            ):

                requirement = item.get(
                    "requirement",
                    item.get(
                        "requirement_text",
                        item.get(
                            "text",
                            "Requirement"
                        )
                    )
                )

                status = get_status(
                    item
                )

                score = item.get(
                    "score",
                    item.get(
                        "match_score",
                        "—"
                    )
                )

                evidence = item.get(
                    "evidence",
                    item.get(
                        "reason",
                        item.get(
                            "explanation",
                            "No evidence available."
                        )
                    )
                )

                if is_match(status):

                    status_label = "🟢 MATCH"

                elif is_gap(status):

                    status_label = "🔴 GAP"

                else:

                    status_label = "🟠 REVIEW"

                with st.container(
                    border=True
                ):

                    st.markdown(
                        f"**{index}. {requirement}**"
                    )

                    c1, c2 = st.columns(2)

                    with c1:

                        st.write(
                            status_label
                        )

                    with c2:

                        st.write(
                            f"Score: **{score}**"
                        )

                    with st.expander(
                        "View evidence / reasoning"
                    ):

                        st.write(
                            evidence
                        )

        elif result:

            st.warning(
                "Analysis returned no requirement matches."
            )

            st.json(
                result
            )


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.caption(
    "TenderBid AI · AI-Assisted Bid Decision Intelligence"
)