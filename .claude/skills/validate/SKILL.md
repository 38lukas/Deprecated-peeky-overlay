---
name: validate
description: Führt die Prüfungen des Projekts aus (ruff lint, ruff Formatprüfung, pytest) und meldet eine Zeile je Prüfung. Vor dem Abschluss jeder Änderung verwenden und wenn der Nutzer Prüfungen oder Tests laufen lassen möchte.
argument-hint: "Optional: -Skip lint,format,test  -FullOutput"
---

Im Repository-Wurzelordner ausführen:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\.claude\scripts\validate.ps1 $ARGUMENTS
```

- Bei einem Fehler zeigt das Skript die letzten 40 Zeilen; `-FullOutput` zeigt alles. Einzelne Befehle zum Nachprüfen direkt aufrufen (`uv run ruff check`, `uv run ruff format --check`, `uv run pytest`).
- `format` prüft nur. Umformatieren: `uv run ruff format <Datei>`, nur für Dateien der aktuellen Änderung.
- Je Prüfung melden: bestanden / fehlgeschlagen / nicht gelaufen. Fehler, die nicht von der aktuellen Änderung stammen: melden, nicht beheben.
