# finanzen-prices

Eigenständiges Preis-Backend der Finanz-App. GitHub Actions lädt täglich historische EUR-Schlusskurse von Yahoo Finance nach Supabase. Es gibt keine persönlichen Depottransaktionen in diesem Backend.

## Bestehendes Projekt

Supabase: finance, Projekt-Ref kqbfyxeuwoiyutpmvgdo, Frankfurt. Die vier Tabellen assets, asset_price_sources, historical_prices und price_sync_runs sind eingerichtet. 11.681 historische CSV-Kurse wurden bereits importiert; der Sparbrief wurde entfernt. Keine erneute Migration oder Vollimport erforderlich. Die alten CSV-Dateien bleiben vorerst als eingefrorener Kompatibilitätsbestand im Repo; sie werden nicht mehr aktualisiert.

## Setup

1. Im Supabase SQL Editor ein starkes, nur lokal gespeichertes Passwort für die vorhandene Rolle price_ingestor setzen (ALTER ROLE price_ingestor PASSWORD ...). Die Rolle hat nur die benötigten SELECT/INSERT/UPDATE-Rechte.
2. Unter Supabase > Connect den Session pooler (Port 5432, IPv4-kompatibel) wählen. Benutzername: price_ingestor.kqbfyxeuwoiyutpmvgdo. Passwort ggf. URL-kodieren. Verbindungs-URL mit sslmode=require zusammensetzen.
3. In GitHub unter Settings > Secrets and variables > Actions ein Repository-Secret SUPABASE_DB_URL anlegen. Niemals .env, Passwörter oder Service-Role-Keys committen.
4. PR prüfen und mergen. Unter Actions > Update historical prices > Run workflow den ersten Live-Lauf starten. Der Zeitplan läuft auf dem Default-Branch täglich 06:30 UTC.

## Lokal

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -e '.[dev]'
    cp .env.example .env
    # .env lokal befüllen
    prices assets
    prices status
    prices update
    prices update --asset BTC
    prices update --asset BTC --full
    pytest -q

Der Import liest die aktiven Markt-Assets samt aktiver Quelle aus der Datenbank. Bei vorhandenen Kursen werden ab dem letzten gespeicherten Datum minus 14 Kalendertagen bis ausschließlich heute Kurse geladen, damit Korrekturen berücksichtigt werden. Ein neues Asset ohne Kurse erhält die gesamte verfügbare Historie. Der Upsert ist idempotent und überschreibt nur geänderte Beobachtungen. Nicht-Handelstage werden nicht künstlich erzeugt; historische fortgeschriebene CSV-Kurse bleiben bestehen. Die SQL-View v_historical_prices_daily liefert die durchgehende Zeitreihe. Erfolgsstatus und Kursänderungen werden in derselben Transaktion geschrieben. Fehler je Asset werden protokolliert, weitere Assets trotzdem bearbeitet und der Workflow bei Fehlern mit Exitcode 1 beendet.

## Weiteren ETF hinzufügen

Im Supabase Table Editor einen Eintrag in assets anlegen (asset_id=ISIN, name, asset_type=etf, currency=EUR, price_mode=market, active=true), anschließend in asset_price_sources dieselbe asset_id, provider=yahoo_finance, ticker passend zum Handelsplatz und active=true. Das Backend erkennt die Serie beim nächsten Lauf. Je Asset ist genau eine aktive Quelle erlaubt. Währung und Ticker vorab prüfen. Keine neuen Python-Dateien notwendig.

## Architektur

src/prices/providers: Kursanbieter; repositories: SQL-Datenzugriff; services: Importfenster, Validierung und Retry; cli: Kommandozeile. Das spätere Finance-Backend liest aus derselben Datenbank, ohne Zugriff auf den Import-Worker zu benötigen. Legacy-CSV-Bestände dürfen nicht als neue echte Handelsdaten interpretiert werden. Die Live-Verbindung muss beim ersten Lauf geprüft werden.
