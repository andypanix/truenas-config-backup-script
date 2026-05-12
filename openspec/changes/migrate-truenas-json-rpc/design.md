## Context

L'applicazione esegue backup configurazione TrueNAS con una POST REST legacy verso `/api/v2.0/config/save` e salva localmente il file, poi applica retention e notifiche. TrueNAS avverte che l'autenticazione REST legacy verrà rimossa in 26.04; il trasporto supportato diventa JSON-RPC 2.0 su WebSocket, con job file download tramite `core.download`.

## Goals / Non-Goals

**Goals:**
- Migrare il percorso di backup su JSON-RPC/WebSocket mantenendo comportamento funzionale invariato.
- Separare chiaramente trasporto API da logica di storage/retention/notifiche.
- Introdurre configurazione esplicita per endpoint WebSocket, verify SSL e timeout.
- Fornire error handling distinguibile per auth, trasporto, download e I/O locale.

**Non-Goals:**
- Riscrivere scheduler, retention o integrazioni Telegram/Uptime Kuma.
- Cambiare formato output backup (.tar/.db) oltre alle regole già esistenti.
- Introdurre orchestration multi-node o HA del job di backup.

## Decisions

- Usare endpoint WebSocket TrueNAS `/api/current` per chiamate API supportate.
  - Alternativa considerata: mantenere REST finché disponibile. Scartata perché causa rischio interruzione dopo upgrade.
- Usare il flusso `auth.login_with_api_key` + `core.download("config.save", ...)` come canale ufficiale di backup configurazione.
  - Alternativa: implementare endpoint proprietari/non documentati. Scartata per fragilità e compatibilità futura.
- Mantenere il download finale via URL `_download/...auth_token=...` restituito da `core.download`.
  - Alternativa: buffering locale custom lato server. Scartata perché fuori dal modello API ufficiale.
- Isolare il trasporto API in un componente dedicato per minimizzare il delta sulla funzione `backup()`.
  - Alternativa: modificare inline tutta la funzione. Scartata per ridotta testabilità e maggiore rischio regressioni.
- Introdurre configurazioni dedicate (`API_USERNAME`, `TRUENAS_WS_URI` opzionale, `TRUENAS_VERIFY_SSL`, timeout).
  - Alternativa: inferenza implicita da `SERVER_URL` senza override. Scartata per minore controllabilità operativa.
- Dichiarare un hard cut di compatibilita per target TrueNAS con endpoint `/api/current`; in caso di incompatibilita il sistema fallisce esplicitamente senza fallback REST.
  - Alternativa: mantenere fallback verso la REST legacy. Scartata perché preserva il warning di deprecazione e il rischio di interruzione dopo upgrade.

## Risks / Trade-offs

- [Cambio protocollo di autenticazione su versioni future] -> Mitigazione: uso client ufficiale TrueNAS e pin versione dipendenza.
- [Download URL monouso scade prima del fetch] -> Mitigazione: avvio download immediato e timeout espliciti.
- [Certificati self-signed causano failure in ambienti hardening] -> Mitigazione: flag `TRUENAS_VERIFY_SSL` e documentazione chiara su sicurezza.
- [Regressioni silenziose su retention/notifiche] -> Mitigazione: mantenere invariata la pipeline post-download e validazione one-shot `--now`.
- [Compatibilità con installazioni TrueNAS pre-25.04] -> Mitigazione: dichiarare prerequisito minimo 25.04 per percorso JSON-RPC.

## Migration Plan

1. Aggiungere dipendenza client API TrueNAS e variabili env nuove.
2. Implementare componente trasporto JSON-RPC con autenticazione API key e `core.download`.
3. Reindirizzare la fase di fetch nella funzione di backup al nuovo componente.
4. Eseguire test manuale `--now` su sistema target e validare creazione file + retention.
5. Deploy graduale mantenendo monitoraggio errori Telegram/Uptime Kuma.
6. Rollback: ripristino immagine precedente del container (che usa REST legacy) solo finché la versione TrueNAS lo consente.

## Agent Validation Procedure

Questa procedura descrive il modo esatto in cui un agent puo verificare che
l'implementazione sia valida rispetto a questa change.

### Preconditions

- Il container dell'applicazione e stato ricostruito con il codice aggiornato.
- Il target TrueNAS espone l'endpoint JSON-RPC su `/api/current` ed e raggiungibile dalla macchina che esegue il container.
- Le variabili richieste sono configurate (`SERVER_URL`, `API_KEY`, `API_USERNAME` se richiesto dal target, configurazione TLS/timeout).
- Il mount o percorso di destinazione del backup e scrivibile al momento del test.

### Step 1: Rebuild del container

```bash
docker compose up -d --build
```

Esito atteso:
- il container parte correttamente
- non ci sono errori immediati di import o dipendenze mancanti

### Step 2: Risoluzione della directory di backup effettiva

```bash
docker exec truenas-backup-config python - <<'PY'
import os
from dotenv import load_dotenv

load_dotenv()
print(os.environ.get("BACKUPLOC") or "/app/truenas-backup")
PY
```

Se il percorso risultante e `/app/truenas-backup`, verificarne la scrittura:

```bash
docker exec truenas-backup-config sh -lc 'test -w /app/truenas-backup && echo writable'
```

Esito atteso:
- il percorso effettivo e noto
- la directory e scrivibile

### Step 3: Test positivo con `SEC_SEED=true`

```bash
docker exec truenas-backup-config python truenas-backup.py --now
docker logs --tail 50 truenas-backup-config
```

Esito atteso:
- exit code 0
- presenza nei log di completamento con successo
- creazione di un nuovo file `.tar`
- nessun errore di autenticazione, download o scrittura
- eventuale ping Uptime Kuma solo in questo caso di successo

### Step 4: Test positivo con `SEC_SEED=false`

```bash
docker exec -e SEC_SEED=false truenas-backup-config python truenas-backup.py --now
docker logs --tail 50 truenas-backup-config
```

Esito atteso:
- exit code 0
- creazione di un nuovo file `.db`
- il comportamento post-download resta invariato rispetto al caso `.tar`

### Step 5: Test negativo di autenticazione

```bash
docker exec -e API_KEY=invalid truenas-backup-config python truenas-backup.py --now
docker logs --tail 50 truenas-backup-config
```

Esito atteso:
- exit code non zero
- errore classificato come autenticazione
- nessun nuovo file di backup creato
- nessun ping Uptime Kuma per questa esecuzione
- eventuale alert Telegram di errore se configurato

### Step 6: Test negativo di endpoint/compatibilita

```bash
docker exec -e TRUENAS_WS_URI=ws://invalid-host/api/current truenas-backup-config python truenas-backup.py --now
docker logs --tail 50 truenas-backup-config
```

Esito atteso:
- exit code non zero
- errore classificato come trasporto o compatibilita server
- nessun fallback verso il percorso REST legacy

### Step 7: Verifica statica di assenza REST legacy

```bash
rg -n '/api/v2\.0/config/save|Authorization": f"Bearer' \
  --glob '!openspec/**' \
  --glob '!README.md' \
  /home/andrea/docker/truenas-config-backup-script
```

Esito atteso:
- nessun match nel percorso eseguibile dell'applicazione

### Step 8: Verifica operativa lato TrueNAS

Dopo almeno un'esecuzione riuscita, controllare che TrueNAS non continui a
segnalare uso della REST API deprecata da parte dell'host del container.

Esito atteso:
- nessun nuovo warning di uso REST deprecata associato all'integrazione aggiornata

### Acceptance Criteria

L'implementazione e considerata valida se tutte le seguenti condizioni sono vere:

- test positivo `.tar` riuscito
- test positivo `.db` riuscito
- test negativo auth classificato correttamente
- test negativo endpoint/compatibilita classificato correttamente
- assenza di fallback REST
- assenza di ping Uptime Kuma nei casi di failure
- nessun nuovo warning REST deprecata osservabile lato TrueNAS

## Open Questions

- Confermiamo uso del client Python ufficiale TrueNAS o implementazione WebSocket diretta minimale?
- In produzione `TRUENAS_VERIFY_SSL` deve essere obbligatoriamente `true` con CA trusted?
