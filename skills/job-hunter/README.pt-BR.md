# Job Hunter: Fluxo Agentico de Candidaturas em 3 Trilhas

[English Skill Definition](./SKILL.md)

Skill global para operar o CRM `~/projects/job-hunter` e o compilador de curriculos ATS `~/Documents/cv/build_cv.py` dentro do `agy` ou `opencode`.

## Resumo Operacional

1. **Coleta sem custo de tokens:** `cd ~/projects/job-hunter && uv run job-hunter collect --write-digest` (ou `add <url>` / `ingest-email`).
2. **Triagem por trilha (`dados`, `tech-entry`, `atendimento-tech`):** `uv run job-hunter list --status new --format json` e `uv run job-hunter score <id> --score ...`.
3. **Adaptacao cirurgica com fact-check e anti-travessao:** gera `CV_Pedro_Brantes.pdf`, `answers.md` e `outreach_linkedin.md` via `uv run --with reportlab --with pypdf job-hunter pack <id>`.
4. **Submissao assistida (Human-in-the-Loop):** `uv run job-hunter fill <id>` (pausa obrigatoria antes do Enviar) e `uv run job-hunter status <id> applied`.
5. **Superficie A2UI v1.0:** `uv run --with reportlab --with pypdf job-hunter serve --port 8765`.
