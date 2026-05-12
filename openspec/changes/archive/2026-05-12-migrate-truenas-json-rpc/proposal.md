## Why

TrueNAS segnala che l'integrazione corrente usa la REST API deprecata, che sarà rimossa dalla versione 26.04. Senza migrazione alla JSON-RPC 2.0 via WebSocket, il backup configurazione smetterà di funzionare dopo l'upgrade.

## What Changes

- Sostituire la chiamata REST legacy `/api/v2.0/config/save` con il flusso supportato JSON-RPC (`auth.login_with_api_key` + `core.download` per `config.save`).
- Introdurre configurazione esplicita per endpoint WebSocket e policy TLS del trasporto API.
- Mantenere invariato il comportamento funzionale esistente (naming file, retention, notifiche Telegram, ping Uptime Kuma).
- Rafforzare la classificazione errori di integrazione (connessione, autenticazione, download, scrittura locale).

## Capabilities

### New Capabilities
- `truenas-json-rpc-backup`: backup configurazione TrueNAS tramite JSON-RPC/WebSocket con download tokenizzato da `core.download`.
- `truenas-api-transport-config`: configurazione esplicita del trasporto API remoto (URI WebSocket, SSL verify, timeout).

### Modified Capabilities
- Nessuna.

## Impact

- Codice coinvolto: script principale di backup e strato di integrazione API.
- API esterne: rimozione dipendenza dalla REST deprecata e adozione API JSON-RPC supportata.
- Dipendenze: possibile introduzione del client Python ufficiale TrueNAS per compatibilità auth/versioni.
- Operatività: validazione obbligatoria su istanza target TrueNAS (25.04+ / 26.x) prima di upgrade in produzione.
