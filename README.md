# OOP Agent

**Agent pro sledování návrhů opatření obecné povahy na úřední desce.**

Tento projekt periodicky čte úřední desku, filtruje oznámení z oblasti dopravy a pomocí AI analyzuje, zda jde o opatření obecné povahy vydávané za účelem návrhu trvalé změny místního dopravního značení. Pokud agent takové opatření najde, může poslat e-mailové upozornění.

Agent má implentovány následující úřední desky:
- Městská část Praha 5

(další lze přidat)

## Co přesně agent dělá

Při jednom běhu agent provede tyto kroky:

1. Prohlédne danou úřední desku.
2. Vybere jen položky z cílového data (výchozí datum je předchozí den).
3. Ponechá jen položky, které pochází z odboru dopravy.
4. Načte detail každé takové položky.
5. Z detailu vyčte kategorii a odkazy na přiložené PDF soubory.
6. Vybere jen návrhy opatření obecné povahy.
7. Stáhne PDF přílohy, převede je na text a analyzuje je pomocí AI (OpenAI API).
8. Vyhodnotí, zda jde o návrh trvalé změny místního dopravního značení a zda opatření není určeno pouze pro invalidy.
9. Vytvoří JSON report.
10. Pokud byly nalezeny relevantní položky, pošle e-mail s jejich přehledem, AI shrnutím a odůvodněním.

## Jak agent rozhoduje

Za relevantní je označeno jen takové opatření, u kterého AI vrátí:

- `is_permanent_local_signage_change_proposal = true`
- `is_for_disabled_only = false`
- `is_relevant_measure = true`

Ve výstupu agent ukládá i:

- základní metadata oznámení,
- kategorii z detailové stránky,
- seznam PDF příloh,
- AI shrnutí a odůvodnění rozhodnutí


## Požadavky

Pro běh jsou potřeba:

- `python3`
- `pdftotext`
- přístup k internetu
- OpenAI API klíč
- SMTP přístup, pokud chceš posílat e-maily

## Instalace

1. Ověř, že máš k dispozici `python3` a nástroj `pdftotext`, případně jej nainstaluj
```bash
sudo apt install poppler-utils
```

2. Naklonuj projekt z repozitáře

```bash
git clone <URL_REPOZITARE>
cd oop-agent
```

3. Vytvoř lokální konfigurační soubor z připravené šablony:

```bash
cp .env.agent.example .env.agent
```

4. Doplň do `.env.agent` vlastní hodnoty, hlavně:

- `OPENAI_API_KEY`
- `LOCAL_TIMEZONE_NAME`
- `DEFAULT_NOTICE_SOURCE_TYPE`
- `PRAHA5_NOTICEBOARD_RSS_URL`
- `DEFAULT_TARGET_AUTHOR`
- `DEFAULT_TARGET_CATEGORY`
- `OPENAI_RESPONSES_API_URL`
- `DEFAULT_OPENAI_MODEL`
- `DEFAULT_OPENAI_REASONING_EFFORT`
- `OPENAI_NOTICE_ANALYSIS_INSTRUCTIONS`
- `OPENAI_NOTICE_ANALYSIS_TEXT_TEMPLATE`
- `OPENAI_MAX_ATTACHMENT_CHARS`
- `OPENAI_MAX_TOTAL_ATTACHMENT_CHARS`
- `NOTICE_EMAIL_RECIPIENT`
- `NOTICE_EMAIL_SENDER`
- `NOTICE_SMTP_HOST`
- `NOTICE_SMTP_PORT`
- `NOTICE_SMTP_USERNAME`
- `NOTICE_SMTP_PASSWORD`
- `NOTICE_SMTP_USE_STARTTLS`

5. Otestuj ruční spuštění:

```bash
python3 src/oop-agent.py --output report.json
```

Pokud agent doběhne bez chyby, je projekt připravený i pro spouštění z cronu přes `run_agent.sh`.

## Konfigurace

### Proměnné prostředí

Před spuštěním agenta zkonfiguruj potřebné proměnné prostředí. Veškeré nastavení se načítá z environment proměnných, výchozí hodnoty najdeš v `config.py`.

Každá env volba má zároveň odpovídající CLI přepínač při spuštění `python3 src/oop-agent.py --help`. Například `OPENAI_API_KEY` lze předat i jako `--openai-api-key` a `PRAHA5_NOTICEBOARD_RSS_URL` jako `--praha5-rss-url`.

Zdrojové adaptéry si navíc přidávají vlastní CLI volby samy. To znamená, že jiný `NoticeSource` může mít úplně jiné argumenty než Praha 5, aniž by se kvůli tomu musel měnit [main.py](/home/bursa/priv/ai-agents/praha5-uredni-deska/src/oop_agent/main.py).

Výchozí hodnoty jsou v `config.py`.

Hlavní výchozí nastavení:

- RSS feed: `https://eud.praha5.cz/pub/rss/13000002/MC05AWO0A02N/`
- autor: `Odbor dopravy`
- kategorie: `Opatření obecné povahy`
- datum: předchozí den v časové zóně `Europe/Prague`
- OpenAI model: `gpt-4.1`

Citlivé údaje se mají nastavovat přes proměnné prostředí.

### Základní nastavení agenta

```bash
export LOCAL_TIMEZONE_NAME="Europe/Prague"
export DEFAULT_NOTICE_SOURCE_TYPE="praha5_rss"
export PRAHA5_NOTICEBOARD_RSS_URL="https://eud.praha5.cz/pub/rss/13000002/MC05AWO0A02N/"
export DEFAULT_TARGET_AUTHOR="Odbor dopravy"
export DEFAULT_TARGET_CATEGORY="Opatření obecné povahy"
```

### OpenAI

```bash
export OPENAI_API_KEY="..."
export OPENAI_RESPONSES_API_URL="https://api.openai.com/v1/responses"
export DEFAULT_OPENAI_MODEL="gpt-4.1"
export DEFAULT_OPENAI_REASONING_EFFORT="medium"
export OPENAI_NOTICE_ANALYSIS_INSTRUCTIONS="You are a precise legal-document analyst.\nUse only the supplied notice metadata and PDF attachments.\nIf the documents do not provide enough evidence, be conservative and set is_relevant_measure to false."
export OPENAI_NOTICE_ANALYSIS_TEXT_TEMPLATE="Analyze this municipal notice...\n\nNotice title: {title}\nPublished at: {published_at}\nAuthor: {author}\nCategory: {category}\nDetail URL: {detail_url}"
export OPENAI_MAX_ATTACHMENT_CHARS="12000"
export OPENAI_MAX_TOTAL_ATTACHMENT_CHARS="30000"
```

`OPENAI_NOTICE_ANALYSIS_INSTRUCTIONS` je volitelná. Pokud ji nastavíš v `.env.agent`, můžeš použít `\n` pro zalomení řádků.

`OPENAI_NOTICE_ANALYSIS_TEXT_TEMPLATE` je volitelná. Pokud ji nastavíš v `.env.agent`, můžeš použít `\n` pro zalomení řádků. V šabloně musí zůstat placeholdery jako `{title}`, `{published_at}`, `{author}`, `{category}` a `{detail_url}`.

### E-mail

```bash
export NOTICE_EMAIL_RECIPIENT="recipient@example.com"
export NOTICE_EMAIL_SENDER="agent@example.com"
export NOTICE_SMTP_HOST="smtp.example.com"
export NOTICE_SMTP_PORT="587"
export NOTICE_SMTP_USERNAME="smtp-user"
export NOTICE_SMTP_PASSWORD="smtp-password"
export NOTICE_SMTP_USE_STARTTLS="true"
```

## Ruční spuštění

Nejjednodušší je spouštět agenta přímo z lokálního `src` layoutu bez instalace balíčku:

```bash
cd /home/bursa/priv/ai-agents/praha5-uredni-deska
python3 src/oop-agent.py
```

Uložení reportu do souboru:

```bash
python3 src/oop-agent.py --output out/report.json
```

Spuštění pro konkrétní datum:

```bash
python3 src/oop-agent.py --date 2026-03-22 --output out/report.json
```

Přepsání všech hlavních filtrů:

```bash
python3 src/oop-agent.py \
  --praha5-rss-url "https://eud.praha5.cz/pub/rss/13000002/MC05AWO0A02N/" \
  --date 2026-03-22 \
  --author "Odbor dopravy" \
  --category "Opatření obecné povahy" \
  --output out/report.json
```

Pokud si někde jinde můžeš balíček normálně nainstalovat, zůstává k dispozici i CLI entrypoint `oop-agent` definovaný v [pyproject.toml](/home/bursa/priv/ai-agents/praha5-uredni-deska/pyproject.toml). Pro tento server ale není potřeba.

`main.py` zůstává uvnitř balíčku v [main.py](/home/bursa/priv/ai-agents/praha5-uredni-deska/src/oop_agent/main.py) a [oop-agent.py](/home/bursa/priv/ai-agents/praha5-uredni-deska/src/oop-agent.py) je jen tenký wrapper pro pohodlné spuštění z příkazové řádky.

## Výstup

Agent vrací JSON report obsahující mimo jiné:

- `processed_at`
- `source_url`
- `target_date`
- `total_notices_in_feed`
- `published_date_filtered_notices`
- `author_filtered_notices`
- `category_filtered_notices`
- `ai_relevant_notices`
- `notices`

Pokud je nalezeno relevantní opatření, každá položka v `notices` obsahuje i:

- `attachments`
- `ai_analysis.summary`
- `ai_analysis.evidence`

## Cron skript

V kořeni projektu je připraven skript `run_agent.sh`, který je určen pro spouštění z `cron`.

Skript:

- přepne se do kořene projektu,
- načte volitelný soubor `.env.agent`,
- vytvoří složku `out/`,
- uloží report do souboru `out/report-YYYY-MM-DD.json`,
- spustí agenta přes `python3 src/oop-agent.py` s výchozím datem, tedy pro předchozí den.

### Doporučený soubor `.env.agent`

V kořeni projektu můžeš vytvořit soubor `.env.agent`, který bude obsahovat všechny potřebné proměnné prostředí:

```bash
OPENAI_API_KEY="..."
NOTICE_EMAIL_RECIPIENT="recipient@example.com"
NOTICE_EMAIL_SENDER="agent@example.com"
NOTICE_SMTP_HOST="smtp.example.com"
NOTICE_SMTP_PORT="587"
NOTICE_SMTP_USERNAME="smtp-user"
NOTICE_SMTP_PASSWORD="smtp-password"
NOTICE_SMTP_USE_STARTTLS="true"
```

Skript `run_agent.sh` tenhle soubor načte automaticky, pokud existuje.

### Ruční otestování cron skriptu

```bash
./run_agent.sh
```

### Instalace do cronu

Otevři crontab:

```bash
crontab -e
```

Příklad denního běhu každý den v 7:00:

```cron
0 20 * * * /home/bursa/priv/ai-agents/praha5-uredni-deska/run_agent.sh >> /tmp/praha5_agent.log 2>&1
```

Tento zápis:

- spustí agenta každý den v `20:00`,
- všechny logy uloží do `/tmp/praha5_agent.log`,
- vytvoří denní JSON report do `out/report-YYYY-MM-DD.json`.

### Doporučení pro cron

- Používej absolutní cesty.
- Udržuj citlivé údaje v `.env.agent`, ne přímo v crontabu.
- Jednou ručně otestuj `./run_agent.sh`, než ho přidáš do cronu.
- Průběžně kontroluj `/tmp/praha5_agent.log`.


## Další směr

V dalších iteracích lze doplnit:

- přesnější právní a věcnou klasifikaci,
- lepší deduplikaci oznámení mezi dny,
- archivaci stažených dokumentů,
- retry logiku pro AI a SMTP,
- monitoring a health checks.
