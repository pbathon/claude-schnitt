---
name: zoom
description: Setzt Zooms an die wichtigen Stellen eines Sprechvideos.
argument-hint: "[video]"
disable-model-invocation: true
---

1. Hol den Text mit Zeiten: Befehl `transkript`.
2. Such die Stellen, die wirklich zählen: Zahl, Pointe, Wendung, Kernaussage. Etwa ein Zoom alle 5 bis 8 Sekunden, jeder 1,5 bis 3 Sekunden lang, nie zwei direkt hintereinander. Beginn auf dem Anfang eines Satzes oder Satzteils, Ende auf seinem Ende.
3. Setz sie: Befehl `zoom --stellen 3.2-5.0,11.4-13.1`. Die Zeiten sind die aus dem Transkript (Original), auch wenn schon Pausen geschnitten sind.
4. Nenn dem Nutzer die gewählten Stellen als kurze Liste.

Werkzeug: `uv run --script "${CLAUDE_SKILL_DIR}/../video-schnitt/schnitt.py" <befehl> [video]`, gestartet im Ordner des Videos.

Regeln:
- Angegebenes Video: $ARGUMENTS (leer heißt: das einzige Video im aktuellen Ordner. Liegen mehrere dort, frag, welches.)
- Fehlt `uv`, sag dem Nutzer kurz, was fehlt, und installiere es nach seinem Okay (Mac: `brew install uv` oder das Installationsskript von astral.sh; Windows: `winget install astral-sh.uv`). ffmpeg bringt das Werkzeug bei Bedarf selbst mit.
- Das Original bleibt unverändert. Das Ergebnis heißt `<name>-fertig.mp4`. Frühere Befehle bleiben erhalten und werden mitgerendert.
- Rendern kann einige Minuten dauern, setz das Zeitlimit auf 10 Minuten.
- Rückgängig: derselbe Befehl mit `--weg`.
- Antworte in der Sprache des Nutzers, höchstens drei Sätze: was gemacht wurde, neue Länge, Dateiname. Nenne nur Zahlen, die das Werkzeug ausgegeben hat.
