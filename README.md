# Saved Radar

Un analizzatore delle tue liste di post salvati.

Quando trovi un post interessante lo condividi in un tuo canale Telegram privato, se vuoi con una nota ("idea per il cliente X"). Ogni lunedì Saved Radar legge il canale, scarica i post, trascrive i video, li fa analizzare da un modello AI e ti manda un report su Telegram e per email. Per ogni post trovi riassunto, punti chiave, considerazioni, possibili sviluppi e fonti.

Oggi legge i post pubblici di Instagram. Gira sul tuo computer, con i tuoi account.

*In English: a self-hosted weekly digest of the social posts you save. Share posts to a private Telegram channel; every Monday they are downloaded, transcribed locally, analyzed by an AI model (Claude or OpenAI) and sent to you by Telegram and email. Reports, messages and docs are in Italian only.*

## Prima di installarlo

- **Solo post pubblici.** I post dei profili privati non si possono leggere. Non serve il login a Instagram e non viene mai chiesto.
- **Il download può smettere di funzionare.** Dipende da [yt-dlp](https://github.com/yt-dlp/yt-dlp) e da come Instagram risponde alle richieste senza login. Un post non scaricato compare nel report come errore e viene ritentato, in tutto fino a tre volte.
- **Termini d'uso di Meta.** Scaricare in automatico contenuti di Instagram, anche pubblici, può violare i suoi termini. Non è stata fatta una verifica legale: leggili e decidi tu. Lo strumento è pensato per uso personale e per pochi post a settimana. Non ripubblicare contenuti di altri.
- **Il computer deve essere acceso** il lunedì mattina. Se è spento, il run parte alla riaccensione su Windows; su Mac parte al risveglio dallo stop, ma non se il computer era spento; su Linux, con cron, si salta. I link restano nel canale; a ogni run vengono controllati gli ultimi 300 messaggi (`TG_INBOX_LOOKBACK`).
- **I report sono in italiano**, anche per i post in altre lingue.
- **Il pulsante "Apri in Claude Code"** nella mail funziona solo su Windows.
- **Dove è stato provato:** è usato su Windows. Su macOS e Linux ci sono i test automatici, ma non è stato provato un run completo.

Progetto indipendente, non affiliato a Meta, Instagram, Telegram, Anthropic o OpenAI, né approvato da loro.

## Con quale AI analizzare i post

Lo scegli durante la configurazione e puoi cambiarlo quando vuoi, con `ANALYSIS_BACKEND` nel file `.env`.

| | `claude-subscription` | `claude-api` | `openai-api` |
|---|---|---|---|
| Cosa serve | Claude Code installato e collegato al tuo account | Chiave API di Anthropic | Chiave API di OpenAI |
| Costo | Nessun costo a parte: consuma i limiti del tuo piano | A consumo | A consumo |
| Modello predefinito | `claude-sonnet-5-6` | `claude-sonnet-5-6` | `gpt-6.2-sol` |
| Provato con post reali | Sì | No, solo test automatici | No, solo test automatici |

**`claude-subscription`** avvia il Claude Code installato sul tuo computer, con il tuo accesso: Saved Radar non vede né conserva le tue credenziali. Per i prodotti rivolti ad altri [Anthropic indica le chiavi API](https://code.claude.com/docs/en/legal-and-compliance) e prevede per i piani un uso individuale e ordinario. La pagina non parla di questo caso specifico. Se vuoi la strada più lineare, scegli `claude-api`.

**L'abbonamento a ChatGPT non è tra le opzioni.** Per le automazioni OpenAI indica le chiavi API. Con le API paghi a parte anche se hai già un abbonamento.

Prezzi ufficiali: [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing), [OpenAI](https://platform.openai.com/docs/pricing). Le ricerche web si pagano a parte. Prima di iniziare, imposta un limite di spesa nel tuo account.

## Installazione guidata

Se usi [Claude Code](https://code.claude.com/docs), scarica il progetto, apri la cartella e scrivi:

```
/setup-saved-radar
```

La skill controlla i requisiti, ti fa scegliere come analizzare i post, compila il file `.env` con te e fa una prova. Password e codici li digiti tu nel terminale.

## Installazione manuale

### 1. Requisiti e download

- [Python](https://www.python.org/downloads/) 3.11 o successivo
- [ffmpeg](https://ffmpeg.org/): `winget install Gyan.FFmpeg` su Windows, `brew install ffmpeg` su macOS, `sudo apt install ffmpeg` su Debian e Ubuntu
- Un account Telegram
- Su Mac: macOS 14 o successivo con chip Apple. Sui Mac Intel una delle librerie non è disponibile.

Windows (PowerShell):

```powershell
git clone https://github.com/ostile17/saved-radar.git
cd saved-radar
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

macOS e Linux:

```bash
git clone https://github.com/ostile17/saved-radar.git
cd saved-radar
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env && chmod 600 .env
```

Al primo video viene scaricato anche il modello Whisper per la trascrizione (alcune centinaia di MB).

### 2. Analisi

Nel file `.env` imposta:

- `ANALYSIS_BACKEND`: uno dei tre valori della tabella
- `ANTHROPIC_API_KEY` oppure `OPENAI_API_KEY`: solo se usi le API
- `READER_PROFILE`: chi sei e cosa ti interessa, in una frase. Il modello adatta riassunti e consigli.

Con `claude-subscription` controlla che Claude Code risponda: `claude -p "rispondi solo ok"`.

### 3. Canale Telegram

1. In Telegram crea un **canale privato** di cui sei l'unico membro, per esempio "Post salvati".
2. Su [my.telegram.org](https://my.telegram.org), in *API development tools*, crea un'app con un nome a piacere. Ti servono `api_id` e `api_hash`.
3. Lancia:

```
python scripts/setup_telegram_inbox.py
```

Lo script chiede `api_id`, `api_hash`, numero di telefono, codice di accesso (arriva dentro Telegram) e, se l'hai attivata, la password della verifica in due passaggi. Poi ti fa scegliere il canale.

> **La cartella `data/tg-session/` dà accesso al tuo account Telegram.** Non condividerla, non metterla in uno zip e non caricarla online. Per revocarla: Telegram, *Impostazioni → Dispositivi*.

Da quel momento, in Instagram: *Condividi → Telegram →* il tuo canale. Il testo aggiunto nello stesso messaggio diventa la nota.

### 4. Dove ricevere il report

Puoi attivare Telegram, email, entrambi o nessuno. Il report resta comunque nella cartella `reports/`.

**Telegram.** È un bot, diverso dal canale del passo 3.
1. Apri [@BotFather](https://t.me/BotFather), scrivi `/newbot` e copia il token in `TELEGRAM_BOT_TOKEN`.
2. Apri il tuo bot e premi **Avvia**.
3. Apri `https://api.telegram.org/bot<TOKEN>/getUpdates` nel browser. Il numero in `"chat":{"id":...}` va in `TELEGRAM_CHAT_ID`.

**Email.** Compila i campi `EMAIL_*`. Con Gmail: attiva la verifica in due passaggi, crea una [password per le app](https://myaccount.google.com/apppasswords), toglile gli spazi e usa host `smtp.gmail.com`, porta `587`, sicurezza `tls`. Per provare: `python scripts/try_email.py`.

### 5. Prova

Condividi un post pubblico nel canale, poi:

```
python scripts/try_analysis.py
```

Analizza un post e mostra il risultato, senza inviare nulla. Per un run completo, con gli invii:

```
python run.py
```

Ogni run elabora al massimo 20 post (`MAX_POSTS_PER_RUN`), gli altri passano al successivo. Per smaltire un arretrato: `python run.py --max-posts 50`.

### 6. Ogni lunedì alle 09:30

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\register_task.ps1
```

macOS e Linux:

```bash
bash scripts/register_task_unix.sh
```

Per togliere la pianificazione aggiungi `-Remove` (Windows) o `--remove` (macOS e Linux).

## Pulsante "Apri in Claude Code" (facoltativo, solo Windows)

Sotto ogni post la mail può mostrare un pulsante che apre una nuova chat nell'app desktop di Claude, con il prompt già scritto. Parte solo quando premi Invio. Funziona sul computer in cui gira Saved Radar.

1. `CHAT_BRIDGE_URL`: indirizzo di una pagina di passaggio, che serve perché i programmi di posta di norma aprono solo link web. Puoi usare `https://ostile17.github.io/saved-radar/open/` oppure pubblicare una tua copia di [`docs/open/index.html`](docs/open/index.html). Titolo e codice del post stanno dopo il `#` dell'indirizzo, che il browser non invia al server.
2. `CHAT_LAB_DIR`: percorso assoluto di una cartella dedicata, per esempio `C:\Users\nome\radar-lab`. Riceve una scheda per ogni post e un `CLAUDE.md` con le regole delle chat, che puoi modificare.
3. `CHAT_CLAUDE_PROFILE_DIR`: solo se usi [più account di Claude Desktop](https://github.com/ostile17/claude-multiprofilo-windows).
4. Registra i link `saved-radar://` per il tuo utente, da una finestra di PowerShell normale (non da un terminale dentro un'altra app):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\register_chat_link.ps1
```

Per toglierli, stesso comando con `-Remove`.

## Problemi comuni

| Problema | Cosa fare |
|---|---|
| Il lunedì non arriva nulla | Guarda `data/logs/run.log`, poi rilancia `python run.py`. |
| "Sessione Telegram non autorizzata" | Rilancia `scripts/setup_telegram_inbox.py`. |
| Tutti i download falliscono | Aggiorna yt-dlp con `pip install -U yt-dlp` e riprova il giorno dopo. |
| Un link `instagram.com/share/...` dà errore | Quel formato non è riconosciuto: apri il post e copia il link da lì. |
| "Trascrizione non riuscita" sotto un post | Il video ha l'audio ma non è stato trascritto. La causa è in `data/logs/run.log`. |
| Errore email `535` | La password per le app è sbagliata o revocata: creane una nuova. |
| "CLI 'claude' non trovata" | Installa Claude Code e fai l'accesso. Su macOS e Linux, poi, registra di nuovo la pianificazione. |
| Il pulsante non apre nulla | Rilancia `register_chat_link.ps1`, anche se hai spostato la cartella del progetto. |

## Dati e sicurezza

Per l'analisi, testo, immagini, trascrizione e nota di ogni post vanno al servizio AI che hai scelto. La trascrizione avviene sul tuo computer e i file scaricati vengono cancellati dopo l'analisi. Il resto è in [SECURITY.md](SECURITY.md).

## Sviluppo

```
pip install -r requirements-dev.txt
python -m pytest
```

I test non usano la rete né i tuoi dati.

## Licenza

[MIT](LICENSE)
