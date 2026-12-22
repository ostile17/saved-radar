# Sicurezza e dati

## Cosa resta sul tuo computer

| File | Contenuto | Se finisce in mani altrui |
|---|---|---|
| `data/tg-session/` | Sessione del tuo account Telegram | **Accesso al tuo account Telegram**, non solo al canale |
| `.env` | Chiavi API, token del bot, password SMTP | Uso dei tuoi account e del tuo credito |
| `data/state.db`, `reports/`, `data/logs/` | Post elaborati, note, report, errori | Si vede cosa hai salvato |
| `CHAT_LAB_DIR` | Schede dei post, se usi il pulsante nella mail | Come sopra |

`.gitignore` esclude `.env`, `data/` e i report. Non copiarli in uno zip, in una cartella condivisa o in una issue. Sono file normali, non cifrati: chi usa il tuo utente del computer può leggerli.

Se pensi che la sessione Telegram sia stata copiata, chiudila subito da Telegram: *Impostazioni → Dispositivi*.

## Cosa esce dal tuo computer

| Verso | Cosa |
|---|---|
| Telegram | Lettura del canale, invio del report se hai configurato il bot |
| Instagram | Richieste per scaricare i post, senza login né cookie. Vede il tuo indirizzo IP |
| Anthropic oppure OpenAI | Testo, immagini, trascrizione e nota di ogni post, più `READER_PROFILE`. Con OpenAI la richiesta chiede di non conservare la risposta (`store: false`); valgono comunque le regole del servizio sui dati |
| Il tuo server email | Il report, se hai configurato l'email |
| Hugging Face | Download del modello Whisper al primo uso |
| Pagina di passaggio | Solo se usi il pulsante: GitHub, che la ospita, vede l'apertura della pagina. Titolo e codice del post restano nel browser |

Non ci sono statistiche di uso né server del progetto.

## I post sono testo di sconosciuti

Un post può contenere istruzioni scritte per ingannare un modello AI. Le contromisure:

- **`claude-subscription`**: Claude Code può solo leggere i file della cartella del post e cercare sul web. Non ha comandi, scritture, plugin, server MCP o impostazioni dell'utente, e non riceve i segreti del `.env`.
- **`claude-api` e `openai-api`**: il modello non ha accesso al tuo computer. Può solo cercare sul web.
- Nel prompt i dati del post sono separati dalle istruzioni. La risposta viene controllata: si tengono solo i campi previsti e le fonti `http(s)`, e il testo viene protetto prima di entrare nella mail.

Queste misure riducono il rischio, non lo eliminano. **Un post può comunque influenzare il proprio riassunto o le fonti suggerite**: controlla i link prima di aprirli e verifica le informazioni importanti.

Se usi il pulsante "Apri in Claude Code", nella chat Claude ha invece gli strumenti e i permessi della tua app. Non usare lì modalità che approvano tutto da sole, soprattutto per provare software citato in un post.

## Link `saved-radar://`

Lo script `register_chat_link.ps1` registra il link in `HKCU\Software\Classes\saved-radar`, solo per il tuo utente. Qualsiasi pagina web può provare ad aprire un link di questo tipo, e il browser di norma chiede conferma. Dal link si accetta solo il codice di una scheda: deve rispettare un formato fisso ed esistere già nella tua cartella. Prompt, cartella e account sono decisi sul tuo computer. Il prompt inizia con il titolo della scheda, scritto dal modello a partire dal post e quindi influenzabile da chi lo ha pubblicato: leggilo prima di premere Invio, perché la chat parte solo allora.

## Segnalare un problema

Usa **Security → Report a vulnerability** su GitHub, non una issue pubblica. Non allegare `.env`, sessioni o log senza averli controllati.
