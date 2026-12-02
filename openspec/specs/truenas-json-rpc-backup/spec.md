# Capability: truenas-json-rpc-backup

## Purpose
Definire il flusso di backup configurazione TrueNAS via JSON-RPC, eliminando il percorso REST legacy e preservando il comportamento post-download esistente.

## Requirements

### Requirement: Backup configurazione via JSON-RPC
Il sistema MUST eseguire il backup configurazione TrueNAS utilizzando JSON-RPC 2.0 su WebSocket, autenticando la sessione con API key e richiedendo l'output file tramite `core.download` del metodo `config.save`.

#### Scenario: Backup con secretseed abilitato
- **WHEN** il job di backup viene eseguito con `SEC_SEED=true`
- **THEN** il sistema chiama `core.download` per `config.save` con opzioni coerenti
- **THEN** scarica il file dal download URL restituito
- **THEN** salva un backup con estensione `.tar`

#### Scenario: Backup con secretseed disabilitato
- **WHEN** il job di backup viene eseguito con `SEC_SEED=false`
- **THEN** il sistema chiama `core.download` per `config.save` con opzioni coerenti
- **THEN** scarica il file dal download URL restituito
- **THEN** salva un backup con estensione `.db`

### Requirement: Nessun uso del percorso REST deprecato
Il sistema MUST completare il flusso di backup senza effettuare richieste al percorso REST legacy `/api/v2.0/config/save`.

#### Scenario: Backup su target compatibile
- **WHEN** il backup viene eseguito verso un sistema TrueNAS compatibile con JSON-RPC
- **THEN** il sistema usa il flusso documentato `auth.login_with_api_key` e `core.download`
- **THEN** non effettua richieste al percorso REST deprecato `/api/v2.0/config/save`

### Requirement: Invarianza comportamento post-download
Il sistema SHALL mantenere invariati i comportamenti di post-processing del backup rispetto all'implementazione precedente, inclusi retention file, notifica Uptime Kuma su successo e alert Telegram su errore.

#### Scenario: Successo backup
- **WHEN** il download e salvataggio del backup completano senza errori
- **THEN** viene applicata la retention in base a `MAXNR_OF_FILES`
- **THEN** viene inviato ping a Uptime Kuma se configurato
- **THEN** non viene inviato un alert Telegram di errore

#### Scenario: Errore nel flusso backup
- **WHEN** si verifica un errore in autenticazione, chiamata RPC, download o scrittura locale
- **THEN** il job viene marcato come fallito
- **THEN** viene inviato alert Telegram se configurato
- **THEN** non viene inviato ping a Uptime Kuma