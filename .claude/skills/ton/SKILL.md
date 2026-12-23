---
name: ton
description: Macht die Stimme überall gleich laut und nimmt Rauschen raus.
argument-hint: "[video]"
disable-model-invocation: true
---

Bearbeite den Ton: Befehl `ton`. Er dämpft gleichmäßiges Rauschen, gleicht laute und leise Stellen an und hebt alles auf Social-Media-Lautstärke. Du kannst nicht hören: Behaupte nicht, wie es klingt, sondern bitte den Nutzer, kurz reinzuhören.

Werkzeug: `uv run --script "${CLAUDE_SKILL_DIR}/../video-schnitt/schnitt.py" <befehl> [video]`, gestartet im Ordner des Videos.

Regeln:
- Angegebenes Video: $ARGUMENTS (leer heißt: das einzige Video im aktuellen Ordner. Liegen mehrere dort, frag, welches.)
- Fehlt `uv`, sag dem Nutzer kurz, was fehlt, und installiere es nach seinem Okay (Mac: `brew install uv` oder das Installationsskript von astral.sh; Windows: `winget install astral-sh.uv`). ffmpeg bringt das Werkzeug bei Bedarf selbst mit.
- Das Original bleibt unverändert. Das Ergebnis heißt `<name>-fertig.mp4`. Frühere Befehle bleiben erhalten und werden mitgerendert.
- Rendern kann einige Minuten dauern, setz das Zeitlimit auf 10 Minuten.
- Rückgängig: derselbe Befehl mit `--weg`.
- Antworte in der Sprache des Nutzers, höchstens drei Sätze: was gemacht wurde, neue Länge, Dateiname. Nenne nur Zahlen, die das Werkzeug ausgegeben hat.
