# DeviationAssist AI — Visual Walkthrough

A guided tour of the app with screenshots, so you can see how it works without installing or running anything. To run it yourself, see [Getting Started in the README](../README.md#5-getting-started).

The tour follows one investigation from start to finish: **Deviation #1, "Tablet coating pan inlet temperature excursion"** (Paracetamol 500mg, Batch B-204), one of the sample deviations the app ships with.

> **About the AI output in these screenshots:** the summaries, contributing factors, questions and CAPA suggestions shown below are illustrative sample responses, prepared for this walkthrough. They were not generated live by the LLM. When you run the app with a Gemini API key, it generates its own output for each deviation. Everything else (layout, workflow, review steps, saved results and the exported PDF) is the real app.
>
> *Screenshots last updated: 7 December 2026, from `main` at commit `8b900cf`.*

## Contents

1. [Home](#1-home)
2. [Step 1 — Record: Deviation Management](#2-step-1--record-deviation-management)
3. [Step 2 — Investigate: AI-Assisted Investigation](#3-step-2--investigate-ai-assisted-investigation)
4. [Step 3 — Root Cause: 5 Whys Analysis](#4-step-3--root-cause-5-whys-analysis)
5. [Step 4 — CAPA Generator](#5-step-4--capa-generator)
6. [Step 5 — Report Management](#6-step-5--report-management)
7. [Home dashboard after an investigation](#7-home-dashboard-after-an-investigation)

---

## 1. Home

The landing page explains the five-step workflow and lists every recorded deviation with its progress. From here you can start a new investigation or open an existing one.

**Deon**, the app's mascot, waves hello at the top of Home. Clicking him makes him wave again.

The sidebar is the same on every page. It has links to **Home**, **All Deviations** and **Reports**, and an **Active Investigation** card that shows which deviation you are working on.

![Home page](screenshots/01_home.png)

---

## 2. Step 1 — Record: Deviation Management

**Deviation Records** lists every deviation. You can search the list and filter it by status. To begin, choose a deviation and click **Select for Investigation Workflow**.

The progress pills in the header (**1 Record → 2 Investigate → 3 Root Cause → 4 CAPA → 5 Report**) appear on every step, and you can click them to jump between steps.

![Deviation records list](screenshots/02_deviation_records.png)

**Create Deviation** records a new incident: title, date, category, severity, status, area/equipment, product/batch, description and the immediate action taken. **Edit Deviation** updates an existing record.

![Create deviation form](screenshots/03_create_deviation.png)

---

## 3. Step 2 — Investigate: AI-Assisted Investigation

With a deviation selected, the AI can draft three things:

- **Incident Summary**: a short factual summary and the key facts it found in the record.
- **Potential Contributing Factors**: hypotheses grouped by category (Equipment, Human, Process…). Each one notes the part of the record it is based on.
- **Investigation Questions**: questions for gathering evidence, each with a short rationale.

Deon sits above the AI buttons and reacts to each request. He shows a thinking animation while the AI works, then reminds you to review the result ("Here's a preliminary suggestion. Please review and verify it before using it."). If a request fails, he looks confused and points you to the error message.

The raw AI suggestions are kept apart from the **Human Review** section. There the investigator copies the suggestions into a draft, edits it, confirms they have reviewed it against the facts, and saves the reviewed findings.

![AI investigation page](screenshots/04_ai_investigation.png)

---

## 4. Step 3 — Root Cause: 5 Whys Analysis

The investigator works through a 5 Whys chain, starting from the problem statement. Each "Why" has a question, an answer and optional supporting evidence. After an answer is entered, the investigator can ask the AI to **suggest follow-up questions** for the next Why and click **Use as Why N** to adopt one.

The **proposed root cause** is written by the investigator, not the AI. It stays a preliminary hypothesis until QA verifies it. The saved analysis appears at the bottom of the page.

![Root cause analysis page](screenshots/05_root_cause.png)

---

## 5. Step 4 — CAPA Generator

The AI uses the deviation, the reviewed investigation findings and the root cause analysis to suggest **corrective actions** (for the immediate issue) and **preventive actions** (to stop it happening again). Each action has a target describing what it addresses.

The investigator copies the suggestions into an editable draft, where they can change, add or remove actions and add QA reviewer notes. They then confirm the review and save. Saved CAPA items are labelled **Preliminary — Pending QA Review**.

![CAPA generator page](screenshots/06_capa.png)

---

## 6. Step 5 — Report Management

The final step brings everything together into one preliminary investigation report. You reach it with **Continue to Report Management →** on the CAPA page, or **Reports** in the sidebar.

**Create / Save Report** builds a draft from the selected deviation and the findings saved in the earlier steps. The draft has six sections: Deviation Details, Incident Summary, Potential Contributing Factors, 5 Whys Root Cause Analysis, Corrective Actions and Preventive Actions. Each section shows where its content came from and has an **I have reviewed this section** checkbox. Sections that have no saved data show "Not yet available". **Save Report** stores the report in the app's SQLite database with the status **Draft - Preliminary**.

![Create / Save Report tab](screenshots/07_report_create.png)

**Saved Reports** lists every saved report and how many of its sections were reviewed. Pick a report to read its full contents, or click **Download Report as PDF**.

![Saved Reports tab](screenshots/08_report_saved.png)

The exported PDF has the same sections, each with its review status. Every page carries a "Preliminary Decision-Support Output Only / Not Approved / Not Confirmed" footer. First page:

<img src="screenshots/10_report_pdf.png" alt="First page of the exported PDF report" width="600">

---

## 7. Home dashboard after an investigation

After working on a deviation, Home shows a **Continue where you left off** card, the progress for each deviation and the **Deviation Overview**: totals and bar charts by status and by category.

Deviation #1 shows 4 of 5 steps here. Steps 1–4 are tracked during the session, but saving a report doesn't yet mark step 5 as done.

![Home dashboard with progress and charts](screenshots/09_home_dashboard.png)

---

## Responsible use

Every AI output in the app is labelled as a preliminary suggestion that needs human review. DeviationAssist AI is an educational decision-support prototype. It does not replace qualified QA personnel or a validated Quality Management System, and it does not approve investigations or CAPA.
