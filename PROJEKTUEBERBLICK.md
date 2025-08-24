# Projektdokumentation: wtime Zeiterfassungs-Assistent

Dieses Dokument beschreibt die Architektur und den Entwicklungsplan des `wtime` Zeiterfassungs-Assistenten. Das Projekt wandelt sich von einem reinen Kommandozeilen-Tool zu einer Webanwendung mit einem FastAPI-Backend.

## 1. Projektübersicht

`wtime` ist eine Anwendung, die eine vom Benutzer bereitgestellte CSV-Datei mit Arbeitszeiten entgegennimmt, diese Daten mit Aktivitätsdaten von ActivityWatch anreichert und eine neue, formatierte CSV-Datei für den Arbeitgeber generiert. Die Kernlogik, die im Modul `wtime.core` gekapselt ist, nutzt ein Sprachmodell (LLM), um die Aktivitäten des Benutzers automatisch in vordefinierte Projekte zu kategorisieren.

## 2. Architektur

Wir verfolgen einen Client-Server-Ansatz. Das Backend stellt eine API bereit, die von einem zukünftigen Web-Frontend genutzt werden kann.

-   **Backend (Server):**
    -   **Technologie:** Python mit dem **FastAPI**-Framework.
    -   **Verantwortlichkeiten:**
        1.  Bereitstellung eines API-Endpunkts (z.B. `/process`), der eine CSV-Datei und eine Liste von Projekten entgegennimmt.
        2.  Aufruf der Kernlogik in `wtime.core` zur Verarbeitung der Daten.
        3.  Rückgabe der angereicherten CSV-Datei (inklusive der ursprünglichen Datums-Spalte) als Download.
    -   **Status:** Implementiert.

-   **Frontend (Client):**
    -   **Technologie:** **React** (erstellt mit `create-react-app`).
    -   **Verantwortlichkeiten:**
        1.  Bereitstellung einer Benutzeroberfläche für den Upload der CSV-Datei.
        2.  Ermöglicht dem Benutzer, eine Liste von Projekten zu definieren und zu bearbeiten.
        3.  Sendet die Daten an das Backend und stellt die verarbeitete Datei zum Download bereit.
    -   **Status:** Implementiert.

    -   **Frontend-Details:**
        -   **Implementierung:** Die Anwendung ist eine Single-Page Application (SPA), die in `frontend/src/App.js` implementiert ist. Sie verwendet React Hooks (`useState`) zur Verwaltung des Zustands (ausgewählte Datei, Projekteingabe, Nachrichten, Download-Link).
        -   **Formular:** Ein HTML-Formular ermöglicht den Upload einer CSV-Datei (`<input type="file">`) und die Eingabe von Projektnamen als kommagetrennte Liste (`<textarea>`).
        -   **Kommunikation mit Backend:** Beim Absenden des Formulars wird eine `FormData`-Instanz erstellt und mittels der `fetch`-API ein `POST`-Request an den `/process/`-Endpunkt des FastAPI-Backends (`http://localhost:8000/process/`) gesendet. Die Projekte werden als separate `projects` Felder im `FormData` angehängt, um die Übergabe von Listen an FastAPI zu ermöglichen.
        -   **Fehler- und Erfolgsmeldungen:** Der Status der Verarbeitung (z.B. "Processing...", "Error: ...", "Processing complete!") wird dem Benutzer angezeigt.
        -   **Download:** Bei erfolgreicher Verarbeitung wird ein Download-Link für die generierte CSV-Datei bereitgestellt, indem ein `Blob` aus der Serverantwort erstellt und eine Objekt-URL generiert wird.

-   **Kernlogik (`wtime.core`):**
    -   Ein eigenständiges Python-Modul, das die gesamte Datenverarbeitungslogik enthält.
    -   Liest Konfigurationen (z.B. API-Endpunkte, Einstellungen) aus einer `config.toml`-Datei.
    -   Kann unabhängig vom Web-Server für Tests oder als Kommandozeilen-Tool ausgeführt werden.

## 3. Technische Details

-   **Haupt-Module:**
    -   `wtime/core.py`: Enthält die Kernlogik zur Datenverarbeitung.
    -   `wtime/server.py`: Implementiert den FastAPI-Server und die API-Endpunkte.
    -   `config.toml`: Zentrale Konfigurationsdatei.
    -   `tests/`: Enthält die Tests für den Server.
    -   `frontend/`: Enthält die React-Anwendung.
-   **Abhängigkeiten:**
    -   `fastapi`, `uvicorn`, `python-multipart`, `tomlkit`
    -   `aw-client`, `openai`
-   **Entwicklungs-Abhängigkeiten:**
    -   `pytest`, `httpx`

## 4. Testing

Das Projekt verwendet `pytest` für automatisierte Tests. Die Tests für den FastAPI-Server befinden sich im Verzeichnis `tests/`.

-   **Test-Ausführung:** Die Tests können mit dem Befehl `pytest` im Hauptverzeichnis des Projekts ausgeführt werden.
-   **Mocking:** Die Tests für den API-Endpunkt (`/process`) verwenden `pytest.monkeypatch`, um die aufwändige `process_timesheet_csv`-Funktion aus der Kernlogik zu mocken. Dadurch wird sichergestellt, dass die API-Schicht isoliert getestet wird, ohne dass eine Verbindung zum LLM oder ActivityWatch erforderlich ist.

## 5. Nächste Schritte

1.  **Server starten:** Den FastAPI-Server lokal starten, um die API manuell zu testen.
2.  **Frontend starten:** Die React-Anwendung starten.
3.  **Verfeinerung:**
    a.  Verbesserung der Fehlerbehandlung in der API (z.B. für ungültige CSV-Dateien).
    b.  Weitere Modularisierung des Codes bei Bedarf.
