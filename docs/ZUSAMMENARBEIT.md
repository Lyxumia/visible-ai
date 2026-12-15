# Zusammenarbeit über GitHub (OpenCode + ChatXPR)

## Branch-Modell

| Branch | Zweck | Wer darf pushen |
|---|---|---|
| `main` | geschützter, abgestimmter Integrationsstand | nur über Pull Request (kein Direkt-Push) |
| `opencode/dev` | laufende reguläre Mateo-/V5-Entwicklung | OpenCode |
| `chatxpr/dev` | unabhängige Analyse, Messungen, Patch-Vorschläge von ChatXPR | ChatXPR |
| `opencode/<thema>` / `chatxpr/<thema>` | kleine Themenbranches, jeweils vom eigenen Agenten | jeweiliger Agent |

**Regeln gegen gegenseitiges Überschreiben:**

- Jeder Agent arbeitet nur auf seinem eigenen Branch bzw. in seinem eigenen Worktree/Clone.
- Vor Arbeitsbeginn und vor jedem Push: `git fetch origin`, eigenen Branch auf aktuelles `main` rebasen (oder `main` mergen). Keine Force-Pushes auf geteilte Branches.
- Niemals fremde Commits zurücksetzen, Branches löschen, `git stash` beim anderen anwenden oder Dateien überschreiben. Bei Konflikten die betroffene Stelle mit dem Verursacher abgleichen oder als PR-Konflikt sichtbar lassen.
- Geteilte Dateien (`AGENTS.md`, `README.md`, `docs/TESTBERICHT.md`, `app/config.py`, `web/app.js` + `web/static/app.js`) nur mit klarem, kleinen Änderungen anfassen; `AGENTS.md` nur per PR gegen `main`.
- Kleine, thematische Commits mit aussagekräftiger Nachricht; keine Secrets, Daten oder großen Artefakte (siehe `.gitignore`, `.githooks/pre-commit`).

## Lokale Einrichtung (bereits erfolgt)

```bash
cd "$HOME/Visible AI"
git config core.hooksPath .githooks      # Schutz vor Secrets/Artefakten
git status --short
```

## GitHub-Repository veröffentlichen (einmalige Anmeldung durch den Nutzer)

Das lokale Repository ist mit `main`, `opencode/dev` und `chatxpr/dev` vorbereitet. Zum Anlegen des **privaten** GitHub-Repositories ist einmalig eine GitHub-Anmeldung des Nutzers nötig (die Agenten haben und benötigen keine GitHub-Zugangsdaten).

**Einfachster Weg mit GitHub CLI (empfohlen):**

1. Falls `gh` fehlt: `brew install gh`
2. Einmalig im Terminal anmelden und die Anweisung im Browser bestätigen:
   `gh auth login --hostname github.com --git-protocol https --web`
   (Geräte-Code im Browser eingeben; Passwort/Token nicht in Dateien oder Chats kopieren.)
3. Danach im Projektordner das Skript ausführen:
   `./scripts/publish_github.sh`
   Es legt ein **privates** Repository `mateo-visible-ai` an (Name über `REPO_NAME=...` änderbar), setzt `origin`, pusht `main`, `opencode/dev`, `chatxpr/dev` und den Export-Tag. Vorher muss der Arbeitsbaum sauber sein (oder bewusst mit `ALLOW_DIRTY=1` überschrieben werden).
4. Auf GitHub unter **Settings → Branches/Rules** für `main` Branch-Schutz aktivieren: „Require a pull request before merging“, „Do not allow bypassing“ (soweit verfügbar), Force-Push und Löschen verbieten. ChatXPR als Collaborator mit Schreibrechten auf `chatxpr/*` einladen (oder Forks/PRs nutzen).

**Alternativ ohne `gh`:**

1. Auf github.com ein **leeres privates** Repository anlegen (ohne README/.gitignore/Lizenz).
2. Im Projektordner:
   ```bash
   git remote add origin https://github.com/<DEIN-USER>/<REPO>.git
   git push -u origin main
   git push -u origin opencode/dev chatxpr/dev --tags
   ```
3. Branch-Schutz für `main` wie oben aktivieren und ChatXPR einladen.

**ChatXPR-Zugang:** ChatXPR erhält die Repo-URL und arbeitet auf `chatxpr/dev` (oder eigenen `chatxpr/*`-Branches) mit Pull Requests gegen `main`. Es werden keine `data/`-Inhalte, Secrets, Stimmprofile, Modelle oder Rohassets über GitHub geteilt; diese bleiben lokal auf dem Mac. Der kompakte Quellcode-Export auf dem Desktop (`~/Desktop/MATEO_ChatXPR/`) ist die eigenständige Übergabe für den 70-Stunden-Testzugang.
