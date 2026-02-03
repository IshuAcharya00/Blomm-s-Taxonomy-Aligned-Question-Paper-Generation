import io
import os
import random
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import streamlit as st

try:
    import pandas as pd
except Exception:  # pragma: no cover - handled in UI
    pd = None

try:
    from fpdf import FPDF
except Exception:  # pragma: no cover - handled in UI
    FPDF = None

try:
    from wordsegment import load as wordsegment_load
    from wordsegment import segment as wordsegment_segment

    wordsegment_load()
    WORDSEGMENT_AVAILABLE = True
except Exception:  # pragma: no cover - handled in UI
    WORDSEGMENT_AVAILABLE = False


DATASET_DIR = os.path.join(os.path.dirname(__file__), "Dataset", "modelGenerated")

CHAPTER_HOURS: Dict[int, int] = {1: 2, 2: 6, 3: 7, 4: 8, 5: 7, 6: 5, 7: 6, 8: 4}
SMALL_MARK_THRESHOLD = 5


@dataclass
class Question:
    chapter: int
    text: str
    marks: int
    qid: str


@dataclass
class CompositeQuestion:
    chapter: int
    parts: List[Question]
    total_marks: int


def find_chapter_file(chapter: int) -> Optional[str]:
    if not os.path.isdir(DATASET_DIR):
        return None
    for name in os.listdir(DATASET_DIR):
        lower = name.lower()
        if lower.startswith(f"chapter{chapter}") and lower.endswith(".xlsx"):
            return os.path.join(DATASET_DIR, name)
    return None


def detect_columns(df: "pd.DataFrame") -> Tuple[str, Optional[str], Optional[str]]:
    lower_cols = {c: str(c).lower() for c in df.columns}

    def find_col(keywords: Tuple[str, ...]) -> Optional[str]:
        for col, lower in lower_cols.items():
            if any(k in lower for k in keywords):
                return col
        return None

    text_col = find_col(("question", "ques", "text"))
    topic_col = find_col(("topic", "short", "note"))
    marks_col = find_col(("mark", "score", "point"))

    if not text_col:
        for col in df.columns:
            if df[col].dtype == "object":
                text_col = col
                break
    if not marks_col:
        for col in df.columns:
            if str(df[col].dtype).startswith("int") or str(df[col].dtype).startswith("float"):
                marks_col = col
                break

    if not text_col:
        raise ValueError("No text column found in dataset.")

    return text_col, marks_col, topic_col


def parse_marks(value: object) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, (int, float)) and not pd.isna(value):
        return int(round(value))
    if isinstance(value, str):
        match = re.search(r"(\d+)", value)
        if match:
            return int(match.group(1))
    return None


BASIC_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "can",
    "computer",
    "define",
    "describe",
    "does",
    "explain",
    "for",
    "from",
    "graphics",
    "how",
    "in",
    "is",
    "it",
    "list",
    "of",
    "on",
    "or",
    "the",
    "to",
    "what",
    "when",
    "where",
    "which",
    "why",
    "with",
}


def _greedy_split_word(word: str, dictionary: set) -> List[str]:
    if not word:
        return []
    idx = 0
    parts: List[str] = []
    lower = word.lower()
    while idx < len(lower):
        match = None
        for end in range(len(lower), idx, -1):
            candidate = lower[idx:end]
            if candidate in dictionary:
                match = candidate
                break
        if match is None:
            parts.append(word[idx])
            idx += 1
        else:
            parts.append(word[idx : idx + len(match)])
            idx += len(match)
    return parts


def fix_spacing(text: str) -> str:
    if not text:
        return text

    tokens = re.findall(r"[A-Za-z]+|[^A-Za-z]+", text)
    fixed_tokens: List[str] = []

    for token in tokens:
        if token.isalpha() and len(token) >= 6:
            if WORDSEGMENT_AVAILABLE:
                parts = wordsegment_segment(token.lower())
                if len(parts) > 1:
                    if token.isupper():
                        fixed_tokens.append(" ".join(p.upper() for p in parts))
                    elif token[0].isupper():
                        parts[0] = parts[0].capitalize()
                        fixed_tokens.append(" ".join(parts))
                    else:
                        fixed_tokens.append(" ".join(parts))
                else:
                    fixed_tokens.append(token)
            else:
                parts = _greedy_split_word(token, BASIC_WORDS)
                if len(parts) > 1:
                    if token.isupper():
                        fixed_tokens.append(" ".join(p.upper() for p in parts))
                    elif token[0].isupper():
                        parts[0] = parts[0].capitalize()
                        fixed_tokens.append(" ".join(parts))
                    else:
                        fixed_tokens.append(" ".join(parts))
                else:
                    fixed_tokens.append(token)
        else:
            fixed_tokens.append(token)

    return "".join(fixed_tokens)


def clean_question_text(text: str) -> str:
    cleaned = text.replace("START_OF_QUESTION", "").replace("END_OF_QUESTION", "")
    cleaned = cleaned.strip()
    cleaned = fix_spacing(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if cleaned and cleaned[0].isalpha():
        cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned


def load_chapter_questions(chapter: int) -> List[Question]:
    if pd is None:
        return []
    file_path = find_chapter_file(chapter)
    if not file_path:
        return []
    df = pd.read_excel(file_path)
    text_col, marks_col, _ = detect_columns(df)

    questions: List[Question] = []
    for idx, row in df.iterrows():
        text = clean_question_text(str(row.get(text_col, "")))
        if not text:
            continue
        marks = parse_marks(row.get(marks_col)) if marks_col else None
        if marks is None:
            marks = parse_marks(text)
        if marks is None:
            continue
        qid = f"c{chapter}-{idx}"
        questions.append(Question(chapter=chapter, text=text, marks=int(marks), qid=qid))
    return questions


def calculate_chapter_marks(hours: Dict[int, int]) -> Dict[int, int]:
    total_hours = sum(hours.values())
    raw = {ch: (h / total_hours) * 100 for ch, h in hours.items()}
    rounded = {ch: int(round(v)) for ch, v in raw.items()}

    diff = 100 - sum(rounded.values())
    if diff != 0:
        order = sorted(raw.items(), key=lambda x: (x[1] - int(round(x[1]))), reverse=diff > 0)
        idx = 0
        step = 1 if diff > 0 else -1
        while diff != 0 and idx < len(order):
            ch = order[idx][0]
            rounded[ch] += step
            diff -= step
            idx = (idx + 1) % len(order)
    return rounded


def pick_best_single(questions: List[Question], target: int, used: set) -> Optional[Question]:
    candidates = [
        q
        for q in questions
        if q.qid not in used and q.marks == target and q.marks >= SMALL_MARK_THRESHOLD
    ]
    return random.choice(candidates) if candidates else None


def pick_best_bundle(
    questions: List[Question],
    target: int,
    used: set,
    min_parts: int = 2,
    max_parts: int = 3,
) -> Optional[CompositeQuestion]:
    candidates = [q for q in questions if q.qid not in used and q.marks <= target]
    if not candidates:
        return None

    best_total = 0
    best_parts: Optional[List[Question]] = None

    def backtrack(start: int, parts: List[Question], total: int) -> None:
        nonlocal best_total, best_parts
        if total > target or len(parts) > max_parts:
            return
        if len(parts) >= min_parts and total > best_total:
            best_total = total
            best_parts = parts.copy()
            if best_total == target:
                return
        for i in range(start, len(candidates)):
            if best_total == target:
                return
            backtrack(i + 1, parts + [candidates[i]], total + candidates[i].marks)

    backtrack(0, [], 0)

    if best_parts:
        return CompositeQuestion(
            chapter=best_parts[0].chapter,
            parts=best_parts,
            total_marks=best_total,
        )
    return None


def greedy_select_for_chapter(questions: List[Question], quota: int, used: set) -> List[CompositeQuestion]:
    selected: List[CompositeQuestion] = []
    remaining = quota
    random.shuffle(questions)

    while remaining > 0:
        if remaining >= SMALL_MARK_THRESHOLD:
            single = pick_best_single(questions, remaining, used)
            if single:
                used.add(single.qid)
                selected.append(
                    CompositeQuestion(chapter=single.chapter, parts=[single], total_marks=single.marks)
                )
                remaining -= single.marks
                continue

        bundle = pick_best_bundle(questions, remaining, used, min_parts=2)
        if bundle:
            for p in bundle.parts:
                used.add(p.qid)
            selected.append(bundle)
            remaining -= bundle.total_marks
            continue

        # Greedy fallback: pick best heavy single <= remaining
        if remaining >= SMALL_MARK_THRESHOLD:
            candidates = [
                q
                for q in questions
                if q.qid not in used and q.marks >= SMALL_MARK_THRESHOLD and q.marks <= remaining
            ]
            if candidates:
                best = max(candidates, key=lambda q: q.marks)
                used.add(best.qid)
                selected.append(
                    CompositeQuestion(chapter=best.chapter, parts=[best], total_marks=best.marks)
                )
                remaining -= best.marks
                continue

        # If nothing fits, break
        break

    return selected


def build_question_paper() -> Tuple[List[CompositeQuestion], Dict[int, int]]:
    chapter_marks = calculate_chapter_marks(CHAPTER_HOURS)
    used: set = set()
    paper: List[CompositeQuestion] = []

    for chapter in sorted(CHAPTER_HOURS.keys()):
        questions = load_chapter_questions(chapter)
        if not questions:
            continue
        selected = greedy_select_for_chapter(questions, chapter_marks[chapter], used)
        paper.extend(selected)

    return paper, chapter_marks


def collect_short_note_topics(limit: int = 3) -> List[str]:
    topics: List[str] = []
    for chapter in sorted(CHAPTER_HOURS.keys()):
        if pd is None:
            continue
        file_path = find_chapter_file(chapter)
        if not file_path:
            continue
        df = pd.read_excel(file_path)
        text_col, _, topic_col = detect_columns(df)
        col = topic_col or text_col
        for value in df[col].dropna().astype(str).tolist():
            val = clean_question_text(value)
            if val:
                topics.append(val)
    random.shuffle(topics)
    unique = []
    seen = set()
    for t in topics:
        if t not in seen:
            unique.append(t)
            seen.add(t)
        if len(unique) >= limit:
            break
    return unique


def render_questions(paper: List[CompositeQuestion]) -> None:
    st.markdown(
        """
<style>
.q-row { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8px; }
.q-text { flex: 1; padding-right: 12px; }
.q-marks { min-width: 48px; text-align: right; font-weight: 600; }
.subpart { margin-left: 16px; }
</style>
""",
        unsafe_allow_html=True,
    )

    qno = 1
    for item in paper:
        if len(item.parts) == 1:
            part = item.parts[0]
            st.markdown(
                f"<div class='q-row'><div class='q-text'>Q.{qno}. {part.text}</div><div class='q-marks'>[{part.marks}]</div></div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"<div class='q-row'><div class='q-text'>Q.{qno}. Answer the following:</div><div class='q-marks'>[{item.total_marks}]</div></div>",
                unsafe_allow_html=True,
            )
            for idx, part in enumerate(item.parts):
                label = chr(ord("a") + idx)
                st.markdown(
                    f"<div class='q-row subpart'><div class='q-text'>({label}) {part.text}</div><div class='q-marks'>[{part.marks}]</div></div>",
                    unsafe_allow_html=True,
                )
        qno += 1


def build_pdf(paper: List[CompositeQuestion], short_notes: List[str]) -> bytes:
    if FPDF is None:
        return b""

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)

    header_lines = [
        "POKHARA UNIVERSITY",
        "Level: Bachelor | Semester: Fall/Spring | Year: 2024",
        "Programme: B.E. (Computer) | Full Marks: 100 | Time: 3hrs",
        "Course: Computer Graphics",
    ]

    def pdf_safe(text: str) -> str:
        return text.encode("latin-1", "replace").decode("latin-1")

    for line in header_lines:
        pdf.cell(0, 6, pdf_safe(line), ln=True, align="C")

    pdf.ln(2)
    pdf.cell(
        0,
        6,
        pdf_safe("Candidates are required to give their answers in their own words as far as practicable."),
        ln=True,
    )
    pdf.cell(0, 6, pdf_safe("The figures in the margin indicate full marks."), ln=True)
    pdf.ln(4)

    qno = 1
    for item in paper:
        if len(item.parts) == 1:
            part = item.parts[0]
            pdf.multi_cell(0, 6, pdf_safe(f"Q.{qno}. {part.text} [{part.marks}]"))
        else:
            pdf.multi_cell(0, 6, pdf_safe(f"Q.{qno}. Answer the following: [{item.total_marks}]"))
            for idx, part in enumerate(item.parts):
                label = chr(ord("a") + idx)
                pdf.multi_cell(0, 6, pdf_safe(f"   ({label}) {part.text} [{part.marks}]"))
        pdf.ln(1)
        qno += 1

    if short_notes:
        pdf.multi_cell(0, 6, pdf_safe(f"Q.{qno}. Write short notes on any TWO: [2 x 5 = 10]"))
        for idx, topic in enumerate(short_notes, start=1):
            pdf.multi_cell(0, 6, pdf_safe(f"   {idx}. {topic}"))

    return pdf.output(dest="S").encode("latin-1", "replace")


def main() -> None:
    st.set_page_config(page_title="PU Computer Graphics Question Paper Generator", layout="wide")

    st.markdown(
        """
<div style='text-align:center;'>
    <div><strong>POKHARA UNIVERSITY</strong></div>
    <div>Level: Bachelor | Semester: Fall/Spring | Year: 2024</div>
    <div>Programme: B.E. (Computer) | Full Marks: 100 | Time: 3hrs</div>
    <div>Course: Computer Graphics</div>
</div>
<hr />
<div>Candidates are required to give their answers in their own words as far as practicable.</div>
<div>The figures in the margin indicate full marks.</div>
<hr />
""",
        unsafe_allow_html=True,
    )

    if pd is None:
        st.error("Pandas is not installed. Please install pandas and openpyxl.")
        return

    if FPDF is None:
        st.warning("FPDF is not installed. PDF download will be disabled.")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Generate Paper", use_container_width=True):
            paper, chapter_marks = build_question_paper()
            st.session_state["paper"] = paper
            st.session_state["short_notes"] = collect_short_note_topics(3)
            st.session_state["chapter_marks"] = chapter_marks

    with col2:
        if st.button("Reshuffle", use_container_width=True):
            paper, chapter_marks = build_question_paper()
            st.session_state["paper"] = paper
            st.session_state["short_notes"] = collect_short_note_topics(3)
            st.session_state["chapter_marks"] = chapter_marks

    paper: List[CompositeQuestion] = st.session_state.get("paper", [])
    short_notes: List[str] = st.session_state.get("short_notes", [])
    chapter_marks: Dict[int, int] = st.session_state.get("chapter_marks", {})

    if chapter_marks:
        st.subheader("Chapter Marks Allocation")
        st.json(chapter_marks)

    if paper:
        st.subheader("Generated Question Paper")
        render_questions(paper)

        if short_notes:
            qno = len(paper) + 1
            st.markdown(
                f"<div class='q-row'><div class='q-text'>Q.{qno}. Write short notes on any TWO: </div><div class='q-marks'>[2 x 5 = 10]</div></div>",
                unsafe_allow_html=True,
            )
            for idx, topic in enumerate(short_notes, start=1):
                st.markdown(f"<div class='q-text subpart'>{idx}. {topic}</div>", unsafe_allow_html=True)

        if FPDF is not None:
            pdf_bytes = build_pdf(paper, short_notes)
            st.download_button(
                "Download PDF",
                data=pdf_bytes,
                file_name="pu_computer_graphics_question_paper.pdf",
                mime="application/pdf",
            )


if __name__ == "__main__":
    main()
