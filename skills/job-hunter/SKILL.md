---
name: job-hunter
description: Orchestrates the 3-track job hunting pipeline (Data/BI Internship, Tech Entry Support/CRM/CS, Tech Customer Service), SQLite CRM scoring, surgical fact-checked ATS resume tailoring via ~/Documents/cv/build_cv.py, A2UI v1.0 dashboard surfaces, and assisted submission. Use whenever the user asks to hunt jobs, triage openings, tailor a resume for a job, generate an application pack, or check application stats.
---

# Job Hunter: 3-Track Agentic Application Workflow

[Versao em Portugues (PT-BR)](./README.pt-BR.md)

Use this skill to operate the `~/projects/job-hunter` CRM and `~/Documents/cv` resume compiler inside `agy` or `opencode` without wasting tokens on deterministic scraping or PDF layout.

## 1. Tracks and Master Profiles (`~/Documents/cv/`)

Never send an overqualified 2-page engineering CV to entry-level support or customer service roles. Pick the calibrated master profile matching the opening:

| Track ID | Target Roles | Master Profile JSON | Page Budget |
| :--- | :--- | :--- | :--- |
| `dados` (Internship) | Data Analyst Intern, BI Intern, Analytics Intern | `~/Documents/cv/profile.dados-estagio.pt-BR.json` | 1 page |
| `dados` (Jr / Full) | Jr Data Analyst, Analytics Engineer (PT / EN) | `profile.pt-BR.json` / `profile.en-US.json` | 2 pages |
| `tech-entry` | Technical Support N1/N2, Operations, RevOps, Salesforce/CRM, Customer Success | `~/Documents/cv/profile.tech-entry.pt-BR.json` | 1 page |
| `atendimento-tech` | Customer Service, Digital SAC, Chat/WhatsApp Support in tech companies | `~/Documents/cv/profile.atendimento-tech.pt-BR.json` | 1 page |

## 2. Standard Daily Triage Protocol

```mermaid
flowchart LR
    COLLECT["1. job-hunter collect / ingest-email"] --> LIST["2. job-hunter list --status new --format json"]
    LIST --> SCORE["3. Agent Fit Scoring (0-100) + Track Assignment"]
    SCORE --> APPROVE["4. User Picks Top 5-10 Jobs"]
    APPROVE --> TAILOR["5. Tailor Profile JSON + Fact-Check + Anti-Dash QA"]
    TAILOR --> PACK["6. job-hunter pack ID -> PDF + answers + outreach"]
    PACK --> APPLY["7. job-hunter fill ID + job-hunter status ID applied"]
```

### Step 1: Collect or Ingest Openings (Zero LLM Tokens)

```bash
cd ~/projects/job-hunter

# Collect from Gupy public API + Greenhouse/Lever/Ashby boards
uv run job-hunter collect --write-digest

# Add any specific URL shared by the user
uv run job-hunter add "<job_url>"

# Optional: if Gmail CLI is available in agy, export recent job alert messages to JSON and ingest
uv run job-hunter ingest-email path/to/alerts.json
```

### Step 2: Inspect & Score Candidates

Fetch unreviewed openings as JSON:

```bash
cd ~/projects/job-hunter
uv run job-hunter list --status new --min-score 55 --limit 25 --format json
```

For top candidates, read the full description (`uv run job-hunter show <id>`) and refine the score and rationale:

```bash
uv run job-hunter score <id> --score 89 --track dados --status shortlisted --reason "Estagio remoto 30h pedindo SQL, Python, BigQuery e Looker."
```

Scoring rubric:
- **85-100:** Strong match on track, location/remote, UFRJ compatibility, and core tools -> shortlist immediately and prepare tailored pack + LinkedIn outreach.
- **70-84:** Good entry door or partial stack overlap -> apply with calibrated track resume.
- **< 70:** Skip (`uv run job-hunter status <id> skipped`) to focus daily energy on high-conversion applications.

### Step 3: Surgical Tailoring & Application Pack Generation

For each user-approved job (`<id>`):
1. Read `uv run job-hunter show <id>` and the matching master profile JSON from `~/Documents/cv/`.
2. Create a tailored JSON copy (`data/tailored_<id>.json`) adjusting:
   - `header.headline` and `sections.summary` to mirror the exact terminology of the job posting.
   - Ordering of `sections.skills` and selection/phrasing of `experience` bullets so the most relevant evidence appears first.
3. **Mandatory QA before compiling:**
   - **Fact-Check:** Every skill, degree, tool, and project must exist in Pedro's master profiles (`~/Documents/cv/profile.*.json`). Never invent employers, certifications, or metrics.
   - **Anti-AI Check:** Zero em-dashes (`U+2014`) or en-dashes (`U+2013`), zero robotic cliches ("apaixonado por inovacao", "profissional dinamico").
   - **Overqualification Guard:** Keep `tech-entry` and `atendimento-tech` resumes strictly 1 page (`layout.max_pages: 1`) without NixOS/CUDA/local-LLM internals.
4. Compile the Application Pack (ATS PDF + tailored answers + LinkedIn outreach):

```bash
cd ~/projects/job-hunter
uv run --with reportlab --with pypdf job-hunter pack <id> \
  --profile-json data/tailored_<id>.json
```

### Step 4: Assisted Submission & CRM Tracking

```bash
cd ~/projects/job-hunter

# Headed browser pre-fill for Greenhouse/Lever/Ashby (pauses before Submit) or guided checklist for Gupy/LinkedIn
uv run job-hunter fill <id>

# Record submission in SQLite CRM
uv run job-hunter status <id> applied --notes "CV adaptado + mensagem enviada ao tech recruiter"

# Weekly conversion telemetry
uv run job-hunter stats
```

## 3. A2UI v1.0 Declarative CRM Surface

To inspect or serve the interactive A2UI v1.0 Basic Catalog surface:

```bash
cd ~/projects/job-hunter

# Emit and validate A2UI v1.0 JSONL envelopes
uv run job-hunter a2ui --mode stream | python3 ~/.agents/skills/a2ui/scripts/validate_a2ui.py -

# Launch local A2UI v1.0 server + client renderer on http://127.0.0.1:8765
uv run --with reportlab --with pypdf job-hunter serve --port 8765
```
