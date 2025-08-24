# wtime Zeiterfassungs-Assistent

Der `wtime` Zeiterfassungs-Assistent ist eine Webanwendung, die dir hilft, deine Arbeitszeiten zu verwalten und für deinen Arbeitgeber aufzubereiten. Sie reichert deine manuell erfassten Zeiten mit Aktivitätsdaten von ActivityWatch an und kategorisiert diese mithilfe eines Sprachmodells (LLM) automatisch in vordefinierte Projekte.

## Features

-   **CSV-Upload:** Lade deine bestehende Zeiterfassungs-CSV-Datei hoch.
-   **ActivityWatch-Integration:** Automatische Anreicherung der Zeiten mit detaillierten Aktivitätsdaten von deinem lokalen ActivityWatch-Server.
-   **LLM-basierte Kategorisierung:** Intelligente Zuordnung deiner Aktivitäten zu Projekten mithilfe eines konfigurierbaren Sprachmodells.
-   **Anpassbare Projekte:** Definiere deine eigenen Projekte, in die deine Aktivitäten kategorisiert werden sollen.
-   **CSV-Export:** Erhalte eine fertig formatierte CSV-Datei, die du direkt bei deinem Arbeitgeber einreichen kannst.

## Architektur

Das Projekt besteht aus einem Python-Backend (FastAPI) und einem React-Frontend:

-   **Backend (Python/FastAPI):** Verarbeitet die CSV-Dateien, kommuniziert mit ActivityWatch und dem LLM und generiert die angereicherten Ausgabedateien.
-   **Frontend (React):** Eine benutzerfreundliche Weboberfläche für den Upload von Dateien und die Eingabe von Projekten.

## Setup und Installation

Stelle sicher, dass du Python (3.10+) und Node.js/npm installiert hast.

1.  **Repository klonen:**
    ```bash
    git clone https://github.com/dein-username/wtime.git
    cd wtime
    ```

2.  **Python-Abhängigkeiten installieren:**
    Wir verwenden `uv` für das Paketmanagement. Stelle sicher, dass `uv` installiert ist (z.B. `pip install uv`).
    ```bash
    uv sync
    ```

3.  **Node.js-Abhängigkeiten installieren (für Frontend):**
    ```bash
    cd frontend
    npm install
    cd ..
    ```

4.  **Konfiguration (`config.toml`):**
    Erstelle eine Datei `config.toml` im Hauptverzeichnis des Projekts. Eine Beispielkonfiguration findest du unten. Passe die Pfade und LLM-Einstellungen bei Bedarf an.
    ```toml
    # Configuration for the wtime processing script

    [settings]
    # Minimum duration in seconds for an activity to be considered relevant
    min_duration_seconds = 60

    [paths]
    # Directory to store the processed, enriched CSV files.
    output_dir = "data/processed/"

    [services]
    # Base URL for the OpenAI-compatible LLM server (e.g., LM Studio)
    llm_base_url = "http://localhost:1234/v1"
    llm_api_key = "not-needed"
    llm_model = "local-model"

    [activitywatch]
    # Bucket IDs to fetch events from.
    # The {hostname} placeholder will be replaced with the actual hostname.
    bucket_mapping = [
        { source = "browser", id = "aw-watcher-web-chrome" },
        { source = "tmux", id = "aw-watcher-tmux-editor" },
        { source = "vscode", id = "aw-watcher-window_{hostname}" }
    ]
    ```

5.  **ActivityWatch Server:**
    Stelle sicher, dass ein ActivityWatch-Server auf `localhost:5600` läuft und die entsprechenden Watcher (Browser, tmux, window) aktiv sind.

6.  **LLM Server:**
    Stelle sicher, dass ein lokales LLM über einen OpenAI-kompatiblen Endpunkt unter `http://localhost:1234/v1` bereitgestellt wird (z.B. mit [LM Studio](https://lmstudio.ai/)).

## Anwendung starten

1.  **Backend starten:**
    Öffne ein Terminal im Hauptverzeichnis des Projekts und führe aus:
    ```bash
    uvicorn wtime.server:app --reload --host 0.0.0.0
    ```
    Das Backend ist dann unter [http://localhost:8000](http://localhost:8000) erreichbar. Die API-Dokumentation findest du unter [http://localhost:8000/docs](http://localhost:8000/docs).

2.  **Frontend starten:**
    Öffne ein *zweites* Terminal, wechsle in das `frontend`-Verzeichnis und starte die React-Anwendung:
    ```bash
    cd frontend
    npm start
    ```
    Das Frontend ist dann normalerweise unter [http://localhost:3000](http://localhost:3000) erreichbar.

## Tests ausführen

Um die Backend-Tests auszuführen, navigiere zum Hauptverzeichnis des Projekts und führe aus:

```bash
pytest
```
