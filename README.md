# Claude schneidet deine Videos

Fünf Befehle für Claude, die ein Sprechvideo fertig schneiden. Geschnitten wird auf deinem eigenen Computer, das Video selbst wird nicht hochgeladen. Für Untertitel und Zooms liest Claude den mitgeschriebenen Text.

| Befehl | Was passiert |
|---|---|
| `/pausen` | Pausen und Leerstellen fallen raus |
| `/untertitel` | Untertitel, die Wort für Wort aufpoppen |
| `/zoom` | Das Bild springt an den wichtigen Stellen näher ran |
| `/farbe` | Weicher Film-Look, abgestimmt auf dein Gesicht |
| `/ton` | Stimme überall gleich laut, weniger Rauschen |

## Was du brauchst

- einen Computer mit Mac oder Windows (am Handy geht es nicht)
- die Claude-App mit einem bezahlten Abo, darin den Bereich „Code“

## Installieren

Wechsle in der Claude-App zu „Code“ (nicht „Chat“ oder „Cowork“), wähle als Umgebung „Lokal“ und einen beliebigen Ordner auf deinem Computer. Dann füg das hier ein:

```
Installiere mir die fünf Video-Befehle von https://github.com/pbathon/claude-schnitt
Lies zuerst die README dort und halte dich an den Abschnitt „Für Claude“.
```

Danach eine neue Unterhaltung starten, damit Claude die Befehle kennt.

## Benutzen

1. Leg dein Video in einen eigenen Ordner.
2. Öffne diesen Ordner in Claude im Bereich „Code“, Umgebung „Lokal“.
3. Tippe einen Befehl, zum Beispiel `/pausen`.
4. Das Ergebnis liegt daneben und heißt `dein-video-fertig.mp4`.

Die Befehle bauen aufeinander auf: erst `/pausen`, dann `/untertitel`, dann der Rest. Dein Original bleibt immer unverändert. Willst du etwas zurücknehmen, schreib zum Beispiel „mach die Zooms wieder weg“.

Beim ersten Mal lädt Claude ein paar kostenlose Hilfsprogramme und ein Sprachmodell herunter. Das dauert ein paar Minuten, danach geht es schneller.

## Gut zu wissen

- Versprecher und doppelte Anläufe bleiben drin, es werden nur Pausen geschnitten.
- Rauschen wird leiser, verschwindet aber nicht immer ganz. Hör kurz rein.
- Lies die Untertitel einmal durch, vor allem Namen.
- Auf Windows und mit HDR-Videos vom iPhone ist das noch nicht ausführlich getestet.

## Für Claude

Prüf zuerst, wo du läufst. Du musst direkt auf dem Computer des Nutzers arbeiten und in seinen echten Ordner `~/.claude/skills/` schreiben können. Läufst du in einer Cloud-Umgebung, einer Sandbox oder virtuellen Maschine, oder in „Chat“ oder „Cowork“, dann installier nichts und gib auch keine Terminal-Befehle aus. Antworte nur kurz in diesem Sinn und hör dann auf:

> Hier komme ich nicht an deinen Computer. Wechsle in der Claude-App zu „Code“, wähle als Umgebung „Lokal“ und einen beliebigen Ordner, und schick denselben Prompt dort noch einmal. Dann installiere ich dir alles.

Eine normale Nachfrage nach Erlaubnis ist kein solcher Fall: Frag den Nutzer dann einfach und mach weiter.

So installierst du die Befehle:

1. Lade dieses Repository in einen temporären Ordner (`git clone --depth 1` oder, ohne Git, das ZIP von `https://github.com/pbathon/claude-schnitt/archive/refs/heads/main.zip`).
2. Kopiere die sechs Ordner aus `.claude/skills/` (`pausen`, `untertitel`, `zoom`, `farbe`, `ton`, `video-schnitt`) nach `~/.claude/skills/`, auf Windows nach `%USERPROFILE%\.claude\skills\`. Alle sechs müssen nebeneinander liegen, weil die Befehle das Werkzeug in `video-schnitt` benutzen.
3. Gibt es dort schon einen Ordner mit demselben Namen, überschreib ihn nicht, sondern frag zuerst.
4. Prüf, ob `uv` installiert ist. Fehlt es, erklär kurz, wofür es gebraucht wird, und installiere es erst nach dem Okay des Nutzers.
5. Lösch den temporären Ordner und sag dem Nutzer, dass er eine neue Unterhaltung starten soll und welche fünf Befehle er jetzt hat.

## Rechtliches

Du darfst die Befehle kostenlos nutzen und für dich anpassen, auch beruflich. Benutzung auf eigene Verantwortung. Schrift und Gesichtserkennung haben eigene freie Lizenzen, siehe `.claude/skills/video-schnitt/LIZENZEN.md`.

Kein offizielles Produkt von Anthropic. Von philautomates.
