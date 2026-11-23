# Product Requirements Document (PRD)
# DeviationAssist AI

**Project Type:** Pharmacy AI Project  
**Application Type:** Web-based prototype  
**Status:** MVP Development

---

## 1. Project Overview

DeviationAssist AI is a web-based application designed to assist pharmaceutical quality assurance (QA) personnel and pharmacy students in documenting and investigating deviations that may occur during pharmaceutical manufacturing.

The application uses an existing Large Language Model (LLM) API to help users summarize deviation incidents, explore potential contributing factors, conduct preliminary Root Cause Analysis (RCA) using the 5 Whys method, and generate suggested Corrective and Preventive Actions (CAPA).

The system functions as an AI-assisted decision-support tool. It does not replace professional judgment or make final QA decisions.

## 2. Problem Statement

Deviation investigations in pharmaceutical manufacturing require structured documentation, systematic investigation, identification of potential root causes, and appropriate CAPA planning.

These processes can be time-consuming, particularly when users are unfamiliar with investigation methods or need assistance organizing incident information.

DeviationAssist AI aims to simplify this process by providing a structured workflow and AI-generated suggestions that users can review and modify.

## 3. Project Objectives

1. Provide a structured platform for recording and managing deviation incidents.
2. Assist users in summarizing incidents and identifying potential contributing factors.
3. Guide users through a preliminary 5 Whys analysis.
4. Generate suggested corrective and preventive actions based on investigation findings.
5. Allow users to save and export investigation reports.
6. Provide a simple dashboard to access features and view basic deviation statistics.

## 4. Target Users

- Pharmacy students learning pharmaceutical quality assurance and deviation investigation.
- QA personnel who need a structured tool for documenting and exploring deviation cases.
- Users evaluating an educational AI-assisted deviation investigation workflow.

## 5. Core Features and Functional Requirements

### 5.1 Deviation Management

Users can:
- Create a new deviation record.
- Enter the deviation title, description, date, category, severity, and other relevant information.
- View existing deviation records.
- Edit existing records.
- Select a deviation record to use in the investigation workflow.

### 5.2 AI Investigation

Users can:
- Select a recorded deviation.
- Generate an AI-assisted summary of the incident.
- Receive potential contributing factors.
- Receive suggested investigation questions.
- Review the generated output before using it.

### 5.3 Root Cause Analysis (RCA)

Users can:
- Conduct a preliminary 5 Whys analysis.
- Enter answers to each Why question.
- Receive AI assistance in formulating follow-up questions or organizing responses.
- Review and edit the proposed analysis.

The system must not automatically declare a confirmed root cause.

### 5.4 CAPA Generator

Users can:
- Generate suggested corrective actions based on investigation findings.
- Generate suggested preventive actions.
- View and edit the suggested actions.
- Save the final user-reviewed CAPA suggestions.

Corrective and preventive actions must be presented as recommendations, not approved actions.

### 5.5 Report Management

Users can:
- View investigation reports.
- Save reports associated with deviation records.
- View previously saved reports.
- Export reports as PDF.

Reports should include relevant deviation information, investigation summaries, RCA findings, and CAPA suggestions where available.

### 5.6 Dashboard and Navigation

The dashboard should:
- Provide access to all main features.
- Display the total number of recorded deviations.
- Display basic deviation statistics, such as deviation categories or statuses.
- Provide a simple and consistent navigation experience.

## 6. Proposed User Workflow

1. User opens the application dashboard.
2. User creates a new deviation record or selects an existing record.
3. User generates an AI-assisted investigation summary.
4. User reviews potential contributing factors and investigation questions.
5. User conducts a preliminary 5 Whys analysis.
6. User generates and reviews suggested CAPA.
7. User saves and exports the investigation report.

Users may revisit and edit their records or investigation results where appropriate.

## 7. AI Implementation

The application will use an existing LLM API.

The AI will assist with:
- Incident summarization.
- Potential contributing factor identification.
- Investigation question generation.
- Preliminary 5 Whys analysis assistance.
- Corrective and preventive action suggestions.

No custom AI model training or fine-tuning is required.

AI outputs must:
- Be based on the information provided by the user.
- Clearly distinguish suggestions from confirmed findings.
- Avoid inventing facts that are not present in the input.
- Indicate when available information is insufficient.
- Be reviewed by the user before being saved as investigation findings or recommendations.

## 8. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| Web application framework | Streamlit |
| Database | SQLite |
| Data processing | Pandas |
| AI integration | Existing LLM API |
| PDF generation | Python PDF generation library |
| Version control | Git and GitHub |

## 9. Minimum Viable Product (MVP)

The initial prototype will focus on:
- Basic deviation record management.
- AI-assisted investigation.
- Preliminary 5 Whys analysis.
- CAPA suggestion generation.
- Report saving and PDF export.
- Dashboard and navigation.

The application should prioritize functionality, usability, and a complete demonstration workflow over advanced features.

## 10. Features Outside the Project Scope

To keep the project feasible within the available development time, the following are excluded:

- Custom LLM training or fine-tuning.
- OCR and computer vision.
- Automated regulatory submissions.
- Integration with actual pharmaceutical manufacturing equipment.
- Complex user authentication and access control.
- Advanced statistical process control.
- Automated approval of deviations or CAPA.
- Automatic determination of final root causes.
- Claims of regulatory compliance or GMP certification.

## 11. Limitations and Safety Considerations

DeviationAssist AI is an educational and demonstrative decision-support prototype.

It is not intended to replace a validated pharmaceutical Quality Management System (QMS), official deviation investigation procedures, or qualified QA personnel.

AI-generated outputs may be incomplete, inaccurate, or unsuitable for a particular situation. All outputs must be critically reviewed by the user.

The application must not claim that an investigation, root cause, or CAPA has been officially approved or confirmed.

## 12. Success Criteria

The MVP will be considered successful when:

1. Users can create, view, and edit deviation records.
2. Users can generate AI-assisted investigation suggestions.
3. Users can conduct and save a preliminary 5 Whys analysis.
4. Users can generate and review CAPA suggestions.
5. Users can save and export investigation reports.
6. Users can access the main features through a functioning dashboard.
7. The application can demonstrate the complete workflow using sample deviation data.
