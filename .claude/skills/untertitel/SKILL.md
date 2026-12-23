---
name: untertitel
description: Brennt Untertitel ein, die Wort für Wort aufpoppen.
argument-hint: "[video]"
disable-model-invocation: true
---

1. Hol den Text: Befehl `transkript`.
2. Lies ihn und korrigiere offensichtliche Hörfehler (Namen, Marken, Fachwörter) direkt in der ausgegebenen JSON-Datei. Ändere nur das Feld `wort`, nie die Zeiten, und erfinde nichts dazu. Hat das Abhören Text erfunden oder doppelt (unsinniger Satz, viele Wörter fast zur selben Zeit), setz `wort` dort auf `""`, dann wird es nicht gezeigt. Bist du bei einem Namen unsicher, nenn ihn am Ende.
3. Brenn ein: Befehl `untertitel`. Andere Farbe für das aktive Wort: `--farbe "#60A5FA"`.

Werkzeug: `uv run --script "${CLAUDE_SKILL_DIR}/../video-schnitt/schnitt.py" <befehl> [video]`, gestartet im Ordner des Videos.

Regeln:
- Angegebenes Video: $ARGUMENTS (leer heißt: das einzige Video im aktuellen Ordner. Liegen mehrere dort, frag, welches.)
- Fehlt `uv`, sag dem Nutzer kurz, was fehlt, und installiere es nach seinem Okay (Mac: `brew install uv` oder das Installationsskript von astral.sh; Windows: `winget install astral-sh.uv`). ffmpeg bringt das Werkzeug bei Bedarf selbst mit.
- Das Original bleibt unverändert. Das Ergebnis heißt `<name>-fertig.mp4`. Frühere Befehle bleiben erhalten und werden mitgerendert.
- Rendern kann einige Minuten dauern, setz das Zeitlimit auf 10 Minuten.
- Rückgängig: derselbe Befehl mit `--weg`.
- Antworte in der Sprache des Nutzers, höchstens drei Sätze: was gemacht wurde, neue Länge, Dateiname. Nenne nur Zahlen, die das Werkzeug ausgegeben hat.
