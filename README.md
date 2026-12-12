# DeviationAssist AI

An AI-assisted web application prototype for pharmaceutical deviation documentation and investigation.

**👀 Just want to see it?** Read the [visual walkthrough with screenshots](docs/WALKTHROUGH.md). No setup needed.

![DeviationAssist AI home page](docs/screenshots/01_home.png)

## 1. About the Project

DeviationAssist AI is designed to assist users in documenting pharmaceutical manufacturing deviations and conducting structured preliminary investigations.

Using an existing Large Language Model (LLM) API, the application provides assistance with incident summarization, potential contributing factor identification, 5 Whys analysis, and Corrective and Preventive Action (CAPA) suggestions.

The application is intended as an educational and demonstrative decision-support prototype.

## 2. Features

- **Deviation Management:** Create, view, and edit deviation records.
- **AI Investigation:** Generate incident summaries, potential contributing factors, and investigation questions.
- **Root Cause Analysis:** Conduct a preliminary 5 Whys analysis.
- **CAPA Generator:** Generate suggested corrective and preventive actions.
- **Report Management:** Save, view, and export investigation reports as PDF.
- **Dashboard:** Access application features and view basic deviation statistics.

## 3. Technology Stack

- Python
- Streamlit
- SQLite
- Pandas
- Google Gemini API (`google-genai`)
- fpdf2 (PDF report export)

## 4. Project Structure

```text
deviationassist-ai/
├── app.py
├── pages/
├── services/
├── data/
├── docs/
├── tests/
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
└── CONTRIBUTING.md
```

## 5. Getting Started

### Prerequisites

Install:
- Python 3.10 or a compatible newer version.
- GitHub Desktop.
- Git.

### Step 1 — Clone the Repository

```bash
git clone <repository-url>
cd deviationassist-ai
```

Replace `<repository-url>` with the actual GitHub repository URL.

### Step 2 — Create a Virtual Environment

On Windows:

```bash
python -m venv .venv
.venv\Scripts\activate
```

On macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Step 3 — Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4 — Configure Environment Variables

Create a local `.env` file based on `.env.example`.

Fill in the required API key and other configuration values locally.

**Never commit `.env` or expose API keys on GitHub.**

### Step 5 — Run the Application

```bash
streamlit run app.py
```

The application should open in your default browser.

## 6. Documentation

Additional project documentation:

- `docs/WALKTHROUGH.md` — Screenshot tour of the full investigation workflow.
- `docs/PRESENTATION.md` — Presentation companion: the investigation workflow by feature and presenter, with screenshots.
- `docs/PRD.md` — Product requirements and project scope.
- `docs/TASK_DISTRIBUTION.md` — Team responsibilities and feature ownership.
- `docs/AI_RULES.md` — Guidelines for AI coding assistants.
- `CONTRIBUTING.md` — GitHub collaboration and contribution workflow.

## 7. AI Usage Disclaimer

AI-generated investigation summaries, contributing factors, root cause analysis assistance, and CAPA suggestions are preliminary recommendations only.

Users must review and verify all generated outputs.

DeviationAssist AI does not replace qualified QA personnel, official investigation procedures, or a validated pharmaceutical Quality Management System (QMS).

The application does not guarantee GMP compliance and does not provide automatic approval of investigations or CAPA.

## 8. Project Status

Currently under development as a Pharmacy AI Project prototype.
