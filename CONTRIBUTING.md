# Contributing Guidelines
# DeviationAssist AI

This document explains how team members should contribute code to the DeviationAssist AI repository.

All members must follow this workflow to reduce merge conflicts and prevent accidental overwriting of other members' work.

---

## 1. Tools Required

Each member should have:

- A GitHub account.
- Access to the DeviationAssist AI repository.
- GitHub Desktop.
- Python installed.
- Their preferred coding environment (Antigravity or VS Code).

The team can use different IDEs. GitHub is the shared platform for exchanging and reviewing code.

## 2. Repository Structure

Follow the folder structure defined in the project README.

Do not create alternative application folders or duplicate feature modules without approval.

## 3. Branch Naming

Each member must work on their assigned feature branch:

| Member | Branch |
|---|---|
| Natasya | `feature/deviation-management` |
| Marun | `feature/ai-investigation` |
| Afra | `feature/root-cause-analysis` |
| Nashwa | `feature/capa-generator` |
| Keiko | `feature/report-management` |
| Eka | `feature/dashboard` |

The `main` branch contains the integrated project.

**Do not develop features directly on `main`.**

## 4. Initial Setup (First Time Only)

### Step 1 — Accept the GitHub Invitation

Open the repository invitation sent by the repository owner and accept it.

### Step 2 — Install GitHub Desktop

Download and install GitHub Desktop if it is not already installed.

### Step 3 — Clone the Repository

1. Open GitHub Desktop.
2. Sign in to GitHub.
3. Select `File` → `Clone Repository`.
4. Find `deviationassist-ai` under the GitHub.com tab.
5. Select a local folder where the project should be stored.
6. Click `Clone`.

The repository should now appear as a local folder on your computer.

### Step 4 — Open the Project

Open the cloned project folder in Antigravity or VS Code.

Do not create a second independent repository for your feature.

## 5. Starting Development

Before starting new work:

1. Open GitHub Desktop.
2. Select the `main` branch.
3. Click `Fetch origin`.
4. Click `Pull origin` if updates are available.
5. Select your assigned feature branch from the branch menu.
6. If the branch does not exist yet, create it from the latest `main` branch using your assigned branch name.
7. Open the project in your IDE.

If your feature branch already exists, do not recreate it.

## 6. Working on Your Feature

While developing:

- Only modify files related to your assigned feature.
- Follow the agreed project structure.
- Avoid modifying shared files unless necessary.
- Coordinate before changing database structure, shared service interfaces, or application navigation.
- Save and test your work regularly.

Do not commit `.env`, API keys, passwords, local databases, or other sensitive files.

## 7. Committing Changes

When your feature is ready for a checkpoint:

1. Open GitHub Desktop.
2. Review the list of changed files.
3. Make sure the changes belong to your assigned feature.
4. Write a clear commit summary.

Example:

`Add 5 Whys analysis interface`

5. Click `Commit to feature/root-cause-analysis`.

Use clear commit messages describing what changed.

## 8. Pushing Changes

After committing:

1. Click `Push origin`.
2. Wait until GitHub Desktop confirms that the push is complete.
3. Open the GitHub repository in your browser.
4. Check that your changes appear on your assigned branch.

Pushing a branch does not automatically change the `main` branch.

## 9. Creating a Pull Request

When your feature is ready for integration:

1. Open the repository on GitHub.
2. Click `Compare & pull request` if GitHub displays it.
3. Otherwise, open the `Pull requests` tab and select `New pull request`.
4. Set the base branch to `main`.
5. Set the compare branch to your assigned feature branch.
6. Write a short description of the implemented feature.
7. List the tests performed.
8. Create the pull request.

A team member should review the changes before merging.

Do not merge your own pull request without the team's agreed review.

## 10. After a Pull Request Is Merged

Before beginning another development task:

1. Open GitHub Desktop.
2. Switch to `main`.
3. Fetch and pull the latest changes.
4. Switch back to your feature branch.
5. Update your feature branch with the latest `main` changes using GitHub Desktop's branch update or merge workflow.
6. Resolve conflicts carefully if they occur.
7. Continue development only after checking that your existing work is preserved.

Never force-push over shared work.

## 11. Shared Files Requiring Coordination

The following files may affect multiple features:

- `app.py`
- `services/database.py`
- `services/ai_service.py`
- `requirements.txt`
- Shared database models or schemas.

Before modifying these files, coordinate with the members whose features depend on them.

## 12. Security Rules

Never commit:
- `.env` files.
- API keys.
- Passwords.
- Personal access tokens.
- Private credentials.
- Local database files containing private information.

Use `.env.example` to document required environment variable names without including actual secret values.

## 13. Definition of Done

A feature is ready for pull request when:

- Its main functionality works.
- It follows the project requirements.
- It uses shared services where applicable.
- It has been tested with sample data.
- It does not break existing functionality.
- Its changes have been committed and pushed to the correct feature branch.
- The pull request includes a clear description and test results.
