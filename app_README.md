Pokhara University Computer Graphics Question Paper Generator

Overview
This Streamlit app generates a 100-mark Computer Graphics question paper for Pokhara University using chapter hour weights and a greedy selection strategy. It reads chapter datasets from Dataset/modelGenerated, assembles questions with flexible marking (single or multi-part), adds a fixed short-notes question, and offers PDF download.

Key Features

- Official header section rendered in centered HTML.
- Chapter-wise weighted allocation to reach a total of 100 marks.
- Greedy selection with exact-match, combination, and fallback logic.
- Multi-part questions when a single item cannot meet the remaining marks.
- Fixed final question: short notes (2 x 5 = 10) with 3 random options.
- PDF export via FPDF (if installed).
- Automatic text cleanup and spacing fixes for model-generated questions.

Project Structure

- Main app: [app.py](app.py)
- Datasets: [Dataset/modelGenerated](Dataset/modelGenerated)
- Readme: [appReadme](appReadme)

Requirements

- Python 3.9+ recommended
- Dependencies:
  - streamlit
  - pandas
  - openpyxl
  - fpdf
  - wordsegment (optional but improves text spacing)

Install

1. Create and activate a virtual environment (optional but recommended).
2. Install dependencies:

   pip install streamlit pandas openpyxl fpdf wordsegment

Run
From the workspace root:

streamlit run app.py

Dataset Format
Place Excel files in Dataset/modelGenerated with names like:

- chapter1_all_blooms_questions.xlsx
- chapter2_all_blooms_questions.xlsx
  ... through chapter8_all_blooms_questions.xlsx

Column detection is automatic:

- Question text: columns containing question/ques/text or the first object column.
- Marks: columns containing mark/score/point or the first numeric column.
- Short-note topics: columns containing topic/short/note (falls back to question text).

Selection Logic (Greedy)

1. Compute chapter marks using (Hours/TotalHours) \* 100, rounded to total 100.
2. For each chapter:
   - Prefer a single question matching remaining marks (>= 5).
   - Otherwise, try a multi-part bundle (2–3 questions) that best fits.
   - Fallback to the largest single question not exceeding the remainder.
3. If no suitable fit exists, the chapter stops early.

User Interface

- Generate Paper: creates a new paper and short-note options.
- Reshuffle: regenerates with different random selections.
- Chapter Marks Allocation: displays computed mark distribution.
- Download PDF: available when FPDF is installed.

Output Format

- Questions are numbered Q.1, Q.2, ... with marks right-aligned in square brackets.
- Multi-part questions are labeled (a), (b), (c).
- Final question: short notes with 3 options, attempt any two.
- PDF output includes the full paper with the official header.

Configuration
You can adjust chapter weights or thresholds in [app.py](app.py):

- Chapter hours: CHAPTER_HOURS
- Minimum marks for a single question: SMALL_MARK_THRESHOLD
- Dataset location: DATASET_DIR

Troubleshooting

- Missing pandas or openpyxl: the app stops and shows an error.
- Missing FPDF: PDF download is disabled with a warning.
- Missing chapter files: those chapters are skipped.
- Poor spacing in model-generated text: install wordsegment for best results.

Notes

- This project is designed for a fixed 100-mark paper with a 10-mark short-notes section.
- If you change chapter hours, the allocation will automatically re-balance to 100.

License
No license has been specified yet. Add a LICENSE file if you plan to distribute this project.
