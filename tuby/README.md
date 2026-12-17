# Tuby

Tuby maakt YouTube-video's (shorts en documentaires) voor The Ripple Archive van **echte
archiefbeelden**: foto's, filmfragmenten en documenten uit Wikimedia Commons, het Internet
Archive (met de Prelinger-collectie) en de Library of Congress. Er komen nooit AI-beelden in.

Claude schrijft het script. Tuby zoekt er beelden bij, maakt een voice-over en ondertitels,
monteert de video en uploadt hem naar je kanaal.

## Installeren (eenmalig)

Je hebt nodig: **Python 3.11 of nieuwer** en **ffmpeg**.

```bash
# macOS (met Homebrew)
brew install python ffmpeg pipx
# Windows: installeer Python van python.org, en ffmpeg met: winget install ffmpeg
#          daarna: py -m pip install --user pipx

git clone https://github.com/NckVgn-dev/ripple-archive.git
cd ripple-archive
pipx install ./tuby
tuby --help
```

### Claude koppelen (voor het script)

```bash
ant auth login          # inloggen via je browser met een Claude Console-account
# of: zet een API-sleutel van console.anthropic.com als ANTHROPIC_API_KEY
```

Elk script kost een paar cent aan API-gebruik.

### YouTube koppelen (voor het uploaden)

1. Ga naar console.cloud.google.com, kies (of maak) het project dat je voor je kanaal gebruikt
   en zet de **YouTube Data API v3** aan.
2. Maak onder *APIs & Services → Credentials* een **OAuth client ID** van het type *Desktop app*.
3. Download het JSON-bestand en zet het hier neer: `~/.config/tuby/client_secret.json`.

De eerste keer dat je uploadt, opent je browser om toestemming te geven. Daarna onthoudt Tuby
dat (in `~/.config/tuby/token.json`). Deze bestanden horen **nooit** in git.

## Een video maken

Werk in een map naar keuze; Tuby maakt daar een map `projects/` aan.

```bash
tuby nieuw "The typo that sank the Mars Climate Orbiter"
```

Claude schrijft het script in `projects/<naam>/script.md`. **Lees het na**, vooral de lijst
met beweringen en bronnen onderaan. Je mag alles aanpassen: tekst, scènes (toevoegen of weghalen)
en de zoektermen per scène. Tuby gebruikt daarna jouw versie.

```bash
tuby zoek      # per scène beelden zoeken (alleen publiek domein, CC0, CC BY, CC BY-SA)
tuby kies      # kiespagina in je browser: vink per scène beelden aan, klik Opslaan
tuby stem      # voice-over maken
tuby render    # de video maken: projects/<naam>/output.mp4
tuby upload    # naar YouTube, als privé
```

Alles in één keer: `tuby alles "onderwerp"`. Dat pauzeert om het script na te lezen en om
beelden te kiezen. Met `--door` slaat het die pauzes over en kiest het de beelden zelf.

### Handige opties

| Wat | Hoe |
|---|---|
| Documentaire in plaats van short | `tuby nieuw "…" --formaat doc` |
| Video in het Nederlands | `tuby nieuw "…" --taal nl` (en kies een Nederlandse stem: `tuby stem --stem nl-NL-MaartenNeural`) |
| Je eigen stem | Zet je opname als `opname.wav`, `opname.mp3` of `opname.m4a` in de projectmap en draai `tuby stem` |
| Achtergrondmuziek | `tuby render --muziek pad/naar/muziek.mp3` (gaat zachter als er gesproken wordt) |
| Beelden automatisch kiezen | `tuby kies --auto` (`--opnieuw` om een eerdere keuze te vervangen) |
| Ander project dan het laatste | `--project projects/<naam>` bij elke opdracht |
| Meteen openbaar uploaden | `tuby upload --openbaar` |

### Wat staat er in een projectmap?

| Bestand | Wat |
|---|---|
| `script.md` / `script.json` | Het script (bewerk `script.md`) |
| `candidates.json` | Gevonden beelden per scène |
| `selection.json` | Jouw keuze |
| `media/` | Gedownloade beelden |
| `credits.json` | Licentie, maker en bron van elk gebruikt beeld |
| `voice.mp3`, `timings.json` | Voice-over en woordtijden |
| `captions.ass` | Ondertitels |
| `output.mp4` | De video |

De bronvermelding van alle beelden komt automatisch in de YouTube-beschrijving.

## Ontwikkelen

```bash
cd tuby
python -m venv .venv && . .venv/bin/activate
pip install -e '.[test]'
pytest
```
