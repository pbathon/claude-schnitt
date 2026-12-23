---
name: pausen
description: Schneidet Pausen und Leerstellen aus einem Sprechvideo.
argument-hint: "[video]"
disable-model-invocation: true
---

Schneide die Pausen raus: Befehl `pausen`.

Standard: Pausen ab 0,4 Sekunden fallen weg. Will der Nutzer es knackiger, `--luecke 0.25`, ruhiger `--luecke 0.7`. Versprecher und doppelte Anläufe bleiben drin, sag das dazu, wenn du im Transkript welche siehst.

Werkzeug: `uv run --script "${CLAUDE_SKILL_DIR}/../video-schnitt/schnitt.py" <befehl> [video]`, gestartet im Ordner des Videos.

Regeln:
- Angegebenes Video: $ARGUMENTS (leer heißt: das einzige Video im aktuellen Ordner. Liegen mehrere dort, frag, welches.)
- Fehlt `uv`, sag dem Nutzer kurz, was fehlt, und installiere es nach seinem Okay (Mac: `brew install uv` oder das Installationsskript von astral.sh; Windows: `winget install astral-sh.uv`). ffmpeg bringt das Werkzeug bei Bedarf selbst mit.
- Das Original bleibt unverändert. Das Ergebnis heißt `<name>-fertig.mp4`. Frühere Befehle bleiben erhalten und werden mitgerendert.
- Rendern kann einige Minuten dauern, setz das Zeitlimit auf 10 Minuten.
- Rückgängig: derselbe Befehl mit `--weg`.
- Antworte in der Sprache des Nutzers, höchstens drei Sätze: was gemacht wurde, neue Länge, Dateiname. Nenne nur Zahlen, die das Werkzeug ausgegeben hat.
