## 1. Preparazione tecnica
- [ ] 1.1 Aggiornare dipendenze Python includendo client TrueNAS JSON-RPC/WebSocket e documentare il pin versione compatibile.
- [ ] 1.2 Estendere `.env.template` con variabili di trasporto (`API_USERNAME`, `TRUENAS_WS_URI`, `TRUENAS_VERIFY_SSL`, timeout) e default sicuri.
- [ ] 1.3 Introdurre validazione locale della configurazione prima di aprire la connessione remota.

## 2. Implementazione del trasporto JSON-RPC
- [ ] 2.1 Introdurre componente/funzione dedicata per autenticazione API key su WebSocket (`/api/current`).
- [ ] 2.2 Gestire il requisito `API_USERNAME` quando richiesto dal target TrueNAS e validarne la presenza prima della connessione.
- [ ] 2.3 Implementare richiesta `core.download` per `config.save` con opzioni allineate a `SEC_SEED`.
- [ ] 2.4 Implementare download del file da URL tokenizzato e gestione timeout.
- [ ] 2.5 Implementare rilevamento esplicito di incompatibilita del server target e fail-fast senza fallback REST.

## 3. Integrazione nel flusso backup esistente
- [ ] 3.1 Sostituire il blocco REST legacy nella funzione `backup()` con il nuovo trasporto JSON-RPC.
- [ ] 3.2 Mantenere invariati naming file, retention, Uptime Kuma e Telegram.
- [ ] 3.3 Introdurre classificazione errori (configurazione, compatibilita server, autenticazione, trasporto/download, I/O locale).
- [ ] 3.4 Garantire che in caso di failure non venga inviato ping a Uptime Kuma.

## 4. Validazione agente end-to-end
- [ ] 4.1 Verificare mount e directory di backup effettiva secondo la procedura descritta in `design.md`.
- [ ] 4.2 Eseguire backup one-shot `--now` con `SEC_SEED=true` e verificare output `.tar`.
- [ ] 4.3 Eseguire backup one-shot `--now` con `SEC_SEED=false` e verificare output `.db`.
- [ ] 4.4 Eseguire un test con API key invalida e verificare classificazione errore, assenza nuovo backup e assenza ping Uptime Kuma.
- [ ] 4.5 Eseguire un test con endpoint WebSocket invalido o target incompatibile e verificare fail-fast senza fallback REST.
- [ ] 4.6 Verificare via ricerca nel codice che il percorso `/api/v2.0/config/save` non sia piu usato dal percorso eseguibile.
- [ ] 4.7 Verificare che non compaiano piu warning di uso REST deprecata nei log TrueNAS dopo almeno un ciclo di esecuzione riuscito.

## 5. Documentazione e chiusura
- [ ] 5.1 Aggiornare README con prerequisito TrueNAS >= 25.04 e note migrazione dalla REST legacy.
- [ ] 5.2 Mantenere allineata la procedura di validazione in `design.md` con i test realmente usati durante l'implementazione.
