---
name: jujutsu
description: Guide for using Jujutsu (jj) colocated with Git repositories for conflict-safe parallel AI agent editing, automatic rebasing, and clean commit curation.
---

# Jujutsu (`jj`) Version Control

Jujutsu (`jj`, `https://docs.jj-vcs.dev/`) is a Git-compatible VCS built around Google/Piper-inspired workflows: no staging index, the working copy is always a commit (`@`), conflicts are stored safely in commits rather than halting rebases, and `jj op log` lets you undo any mistake.

## Daily & Multi-Agent Workflow

- **Colocated Repo Setup:** Run `jj git init --colocate` inside an existing Git repo so both `jj` and Git tools (`gh`, CI, Nix flakes) read `.git` seamlessly.
- **Working-Copy Commit Model:** Edit files directly; changes amend `@` automatically. Use `jj describe -m "type(scope): summary"` to title work and `jj new` to start the next change on top.
- **Clean History Editing:** Use `jj squash` to fold fixes into a parent commit, `jj split` to break apart mixed edits, and `jj rebase -d main` to restack descendant commits automatically.
- **Safety Net (`jj op log` / `jj undo`):** Every repo operation is recorded; `jj undo` immediately reverses a bad rebase or squash.
- **GitHub Sync:** Manage named branches as bookmarks (`jj bookmark set feat-x -r @-`) and publish cleanly with `jj git push --bookmark feat-x`.

## Nix Flakes & Agent Caveats

- **Detached HEAD in Git Tools:** Colocated `jj` leaves Git HEAD detached; scripts relying on `git branch --show-current` need explicit bookmark targets or Git worktrees.
- **Snapshot Discipline:** Exclude build artifacts and caches in `.gitignore` BEFORE running `jj status`, because `jj` auto-snapshots untracked non-ignored files on every invocation.

## Live Documentation Protocol

1. Query `context7` MCP (`jj-vcs/jj`) and check `https://docs.jj-vcs.dev/` for revset syntax and bookmark commands.
2. Run `jj --version` and `jj <subcommand> --help` on the Nix-installed binary (commands evolve across `0.x` releases).
