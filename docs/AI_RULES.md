# AI Coding Rules
# DeviationAssist AI

These rules apply whenever an AI coding assistant is used to develop this project.

## 1. Understand the Project Before Making Changes

Before writing or modifying code:

1. Read `README.md`.
2. Read `docs/PRD.md`.
3. Read `docs/TASK_DISTRIBUTION.md`.
4. Read `CONTRIBUTING.md`.
5. Read the existing code related to the assigned feature.
6. Check the current Git branch and working-tree status.

Do not assume the project is empty or that existing code can be replaced.

## 2. Follow the Assigned Feature

Only implement the feature assigned to the developer.

Do not:
- Rewrite unrelated modules.
- Modify another member's feature without permission.
- Replace the application's architecture unnecessarily.
- Add features that are outside the approved MVP scope.
- Change shared files without checking whether other members depend on them.

If a change outside the assigned feature is necessary, explain why and request approval first.

## 3. Inspect Before Editing

Before making changes:

1. Identify the files that need to be created or modified.
2. Explain the purpose of each proposed change.
3. Identify any shared files or dependencies that may be affected.
4. Wait for developer approval before making significant changes.

Avoid modifying multiple unrelated files in one task.

## 4. Preserve Existing Work

Never delete, overwrite, or replace existing project functionality without a clear reason and approval.

Do not:
- Delete existing database records.
- Recreate the database unnecessarily.
- Replace working modules just to simplify implementation.
- Modify `.env` or other secret files.
- Commit API keys or credentials.
- Change project dependencies without explaining the reason.

## 5. Shared Architecture

Follow the existing project structure and shared interfaces.

Important agreements:

- Use Streamlit for the application interface.
- Use SQLite for persistent data storage.
- Use Pandas when data processing is needed.
- Use the shared database service rather than creating separate databases for each feature.
- Use `services/ai_service.py` for LLM API integration.
- Do not create independent LLM clients in Root Cause Analysis or CAPA Generator.

If a required shared function does not exist, explain the missing dependency before creating an alternative.

## 6. AI Output Requirements

All AI-generated content must be treated as suggestions.

The AI must not:
- Declare a confirmed root cause without human review.
- Approve corrective or preventive actions.
- Claim that a deviation is officially resolved.
- Invent incident details or investigation evidence.
- Claim that the application guarantees GMP compliance.

When information is insufficient, the AI should clearly state that additional information is needed.

## 7. Keep the Implementation Simple

Prioritize:
- Readable Python code.
- Simple functions and interfaces.
- Clear error handling.
- Minimal dependencies.
- Working MVP functionality.

Avoid unnecessary abstractions, complicated architectures, and features outside the project scope.

## 8. Testing Requirements

After implementation:

1. Run the relevant tests.
2. Check that the application still runs.
3. Test the feature using sample data.
4. Check for errors caused by missing inputs or API failures.
5. Report any tests that could not be performed.

Do not claim that a feature is fully tested if it has not actually been tested.

## 9. Completion Report

When finished, provide a report containing:

- Summary of implemented functionality.
- Files created.
- Files modified.
- Dependencies added or changed.
- Tests performed and their results.
- Known limitations or unfinished tasks.
- Any changes that require another member's coordination.

Do not commit or push changes unless the developer explicitly requests it.
