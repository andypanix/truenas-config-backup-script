# Capability: truenas-api-transport-config

## Purpose
Definire la configurazione esplicita del trasporto API remoto e la classificazione degli errori per il flusso di backup TrueNAS via JSON-RPC.

## Requirements

### Requirement: Configurazione esplicita trasporto API
Il sistema MUST esporre una configurazione esplicita del trasporto API remoto per la connessione JSON-RPC, includendo nome utente API per i flussi di autenticazione che lo richiedono, URI WebSocket (o derivazione deterministica da URL base), policy di verifica TLS e timeout di chiamata/download.

#### Scenario: Configurazione completa fornita
- **WHEN** l'utente configura nome utente API, URI WebSocket, verify SSL e timeout
- **THEN** il sistema usa tali valori senza fallback impliciti

#### Scenario: URI WebSocket non fornito
- **WHEN** l'utente non definisce URI WebSocket esplicito
- **THEN** il sistema lo deriva in modo deterministico dall'URL base del server
- **THEN** registra il valore risolto in log diagnostico

#### Scenario: Nome utente API richiesto dal flusso di autenticazione attivo
- **WHEN** il flusso di autenticazione attivo richiede nome utente insieme alla API key per autenticare la sessione
- **THEN** il sistema richiede che il nome utente API sia configurato prima di tentare chiamate RPC autenticate
- **THEN** usa tale nome utente nella richiesta di autenticazione

### Requirement: Errori di configurazione e trasporto classificati
Il sistema SHALL distinguere almeno le categorie di errore configurazione locale, compatibilita del server, autenticazione, trasporto remoto/download e I/O locale, fornendo messaggi diagnostici chiari per ogni categoria.

#### Scenario: Configurazione mancante
- **WHEN** mancano variabili obbligatorie per autenticazione o endpoint
- **THEN** il sistema fallisce rapidamente prima di tentare chiamate remote
- **THEN** produce un messaggio che identifica la variabile mancante

#### Scenario: Server non compatibile
- **WHEN** il target non espone l'endpoint JSON-RPC supportato o non soddisfa il prerequisito minimo di compatibilita
- **THEN** il sistema classifica l'errore come compatibilita del server
- **THEN** fallisce senza effettuare fallback verso l'endpoint REST deprecato

#### Scenario: Autenticazione rifiutata
- **WHEN** l'endpoint remoto rifiuta l'API key
- **THEN** il sistema classifica l'errore come autenticazione
- **THEN** non continua con il download del file

#### Scenario: Download o scrittura locale falliti
- **WHEN** il recupero del download URL fallisce oppure il file non puo essere scritto localmente
- **THEN** il sistema classifica l'errore rispettivamente come trasporto/download o I/O locale
- **THEN** il messaggio diagnostico identifica la categoria effettiva del guasto