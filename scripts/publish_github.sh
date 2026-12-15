#!/bin/bash
# Legt ein PRIVATES GitHub-Repository an und pusht main, opencode/dev, chatxpr/dev + Tags.
# Einmalige Voraussetzung: gh installiert und per `gh auth login` angemeldet.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
REPO_NAME="${REPO_NAME:-mateo-visible-ai}"

if ! command -v gh >/dev/null 2>&1; then
  echo "GitHub CLI 'gh' fehlt. Installation: brew install gh" >&2
  echo "Danach einmalig: gh auth login --hostname github.com --git-protocol https --web" >&2
  exit 1
fi
if ! gh auth status >/dev/null 2>&1; then
  echo "GitHub CLI ist nicht angemeldet. Einmalig ausführen:" >&2
  echo "  gh auth login --hostname github.com --git-protocol https --web" >&2
  exit 1
fi
if [ -n "$(git status --porcelain)" ] && [ "${ALLOW_DIRTY:-0}" != "1" ]; then
  echo "Arbeitsbaum ist nicht sauber. Bitte zuerst committen oder stashen." >&2
  echo "(Oder bewusst mit ALLOW_DIRTY=1 laufen lassen – gepusht werden nur Commits.)" >&2
  exit 1
fi

if git remote get-url origin >/dev/null 2>&1; then
  ORIGIN_URL="$(git remote get-url origin)"
  echo "Remote origin existiert bereits: $ORIGIN_URL"
else
  echo "Lege privates Repository '$REPO_NAME' an …"
  gh repo create "$REPO_NAME" --private --source "$ROOT" --remote origin --description "VISIBLE AI – Mateo: lokaler Companion (privat, Quellcode)"
fi

git push -u origin main
git push -u origin opencode/dev
git push -u origin chatxpr/dev
git push origin --tags
gh repo edit --default-branch main >/dev/null 2>&1 || true

echo
echo "Fertig. Repository: $(gh repo view --json url -q .url 2>/dev/null || echo "(siehe gh repo view)")"
echo "Bitte auf GitHub für 'main' Branch-Schutz aktivieren: PR-Pflicht, kein Force-Push/Löschen."
echo "ChatXPR als Collaborator einladen und auf Branch 'chatxpr/dev' ansetzen."
