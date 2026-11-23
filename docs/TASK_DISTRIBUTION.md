# Task Distribution
# DeviationAssist AI

## 1. Team Structure

The project is divided into six feature-based responsibilities. Each member is responsible for developing and testing their assigned feature.

| Member | Assigned Feature | Git Branch |
|---|---|---|
| Natasya | Deviation Management | `feature/deviation-management` |
| Marun | AI Investigation | `feature/ai-investigation` |
| Afra | Root Cause Analysis | `feature/root-cause-analysis` |
| Nashwa | CAPA Generator | `feature/capa-generator` |
| Keiko | Report Management | `feature/report-management` |
| Eka | Dashboard & Navigation | `feature/dashboard` |

Each member should focus on their assigned feature and coordinate with other members when their implementation depends on shared functionality.

## 2. Individual Responsibilities

### 2.1 Natasya — Deviation Management

Responsible for:
- Creating the deviation input form.
- Implementing deviation record creation.
- Displaying saved deviation records.
- Implementing deviation record editing.
- Defining the information fields required for a deviation record.
- Ensuring deviation records can be accessed by other features.

Expected output:
- Functional deviation management page.
- Working integration with the shared database.
- Sample deviation records for testing.

### 2.2 Marun — AI Investigation

Responsible for:
- Implementing the shared AI service interface in `services/ai_service.py`.
- Connecting the application to the selected LLM API.
- Creating prompts for incident summarization.
- Generating potential contributing factors.
- Generating suggested investigation questions.
- Handling API errors and incomplete responses.

Expected output:
- Reusable AI service that other members can call.
- Functional AI investigation page.
- Clear instructions for using the shared AI service.

Important:
Afra and Nashwa must use the shared AI service rather than creating separate LLM API integrations.

### 2.3 Afra — Root Cause Analysis

Responsible for:
- Implementing the preliminary 5 Whys analysis feature.
- Allowing users to enter answers to each Why question.
- Organizing the investigation into a readable structure.
- Providing AI-assisted follow-up questions where appropriate.
- Allowing users to review and edit the analysis.
- Saving the RCA results where applicable.

Expected output:
- Functional Root Cause Analysis page.
- Structured 5 Whys workflow.
- Integration with the shared AI service.

Important:
The application must not automatically present a proposed root cause as a confirmed finding.

### 2.4 Nashwa — CAPA Generator

Responsible for:
- Creating the CAPA generation interface.
- Generating suggested corrective actions.
- Generating suggested preventive actions.
- Using investigation findings as input.
- Allowing users to review and edit suggestions.
- Saving the reviewed CAPA output where applicable.

Expected output:
- Functional CAPA Generator page.
- Clear separation between corrective and preventive actions.
- Integration with the shared AI service.

### 2.5 Keiko — Report Management

Responsible for:
- Collecting relevant information from the investigation workflow.
- Creating a structured investigation report.
- Saving reports.
- Displaying previously saved reports.
- Implementing PDF export.
- Ensuring reports clearly distinguish AI suggestions from user-reviewed findings.

Expected output:
- Functional Report Management page.
- Report saving and retrieval.
- PDF export functionality.

### 2.6 Eka — Dashboard & Navigation

Responsible for:
- Developing the main application entry point in `app.py`.
- Creating the dashboard.
- Implementing navigation to the five feature pages.
- Displaying basic deviation statistics.
- Maintaining a consistent application layout.

Expected output:
- Functional dashboard.
- Working navigation.
- Basic statistics using available deviation records.

Important:
The dashboard is the main entry point of the application. It is not a separate Streamlit application.

## 3. Shared Development Dependencies

The features are connected and should follow these agreements:

1. **Deviation Management is the source of deviation records.** Other modules should use the shared database and agreed record structure rather than creating independent deviation records.

2. **AI Investigation establishes the shared AI service.** Root Cause Analysis and CAPA Generator should reuse `services/ai_service.py`.

3. **Root Cause Analysis and CAPA Generator use investigation data.** Their outputs should be associated with the relevant deviation record whenever possible.

4. **Report Management collects existing results.** It should not create separate versions of the investigation workflow.

5. **Dashboard and Navigation connects the application.** It should link to the feature pages rather than duplicating their functionality.

## 4. Shared Agreements

All members must:
- Follow the project requirements in `PRD.md`.
- Follow the development guidelines in `AI_RULES.md`.
- Follow the Git workflow in `CONTRIBUTING.md`.
- Use the agreed project structure.
- Avoid modifying another member's feature without prior coordination.
- Avoid committing API keys, passwords, or other secrets.
- Test their assigned feature before submitting a pull request.
- Report completed work and any remaining issues.

## 5. Definition of Completion

A feature is considered complete when:
- Its main functionality works.
- It uses the agreed shared database or services where applicable.
- It has been tested using sample data.
- It does not break existing application features.
- Its changes have been pushed to its assigned Git branch.
- A pull request has been created for review and integration.
