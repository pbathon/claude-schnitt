---
name: farbe
description: Gibt einem Handyvideo einen einheitlichen Film-Look.
argument-hint: "[video]"
disable-model-invocation: true
---

Setz den Look: Befehl `farbe`. Er misst, wie hell das Gesicht ist, und stimmt Helligkeit, Kontrast und Farben darauf ab. Standard ist ein weicher Film-Look. Will der Nutzer es satter oder kräftiger: `--look kraeftig`.

Werkzeug: `uv run --script "${CLAUDE_SKILL_DIR}/../video-schnitt/schnitt.py" <befehl> [video]`, gestartet im Ordner des Videos.

Regeln:
- Angegebenes Video: $ARGUMENTS (leer heißt: das einzige Video im aktuellen Ordner. Liegen mehrere dort, frag, welches.)
- Fehlt `uv`, sag dem Nutzer kurz, was fehlt, und installiere es nach seinem Okay (Mac: `brew install uv` oder das Installationsskript von astral.sh; Windows: `winget install astral-sh.uv`). ffmpeg bringt das Werkzeug bei Bedarf selbst mit.
- Das Original bleibt unverändert. Das Ergebnis heißt `<name>-fertig.mp4`. Frühere Befehle bleiben erhalten und werden mitgerendert.
- Rendern kann einige Minuten dauern, setz das Zeitlimit auf 10 Minuten.
- Rückgängig: derselbe Befehl mit `--weg`.
- Antworte in der Sprache des Nutzers, höchstens drei Sätze: was gemacht wurde, neue Länge, Dateiname. Nenne nur Zahlen, die das Werkzeug ausgegeben hat.
