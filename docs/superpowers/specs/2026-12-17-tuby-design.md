# Tuby — ontwerp

*17 december 2026 · voor The Ripple Archive*

## Waarom

The Ripple Archive maakt YouTube Shorts (en later langere documentaires) over micro-history:
kleine momenten met grote gevolgen. Tuby moet het maken van zo'n video grotendeels
automatiseren, maar met **echte archiefbeelden** in plaats van AI-gegenereerde beelden. Echte
foto's en filmfragmenten maken het kanaal geloofwaardig; dat is het hele punt.

## Doelen

- Van een onderwerp naar een uploadbare video met zo min mogelijk handwerk.
- Tuby schrijft het script (met Claude), zoekt archiefbeelden, maakt voice-over en
  ondertitels, rendert de video en uploadt hem.
- Shorts (9:16, < 60 s) eerst; documentaires (16:9, langer) met dezelfde stappen.
- Elke stap kan los opnieuw gedraaid worden, en alles wat Tuby maakt is een gewoon bestand
  in de projectmap dat je met de hand kunt aanpassen.

## Niet-doelen

- Geen AI-gegenereerde beelden of video. Nooit.
- Geen web-app of meerdere gebruikers: het draait op de computer van de kanaaleigenaar.
- Geen geavanceerde montage-editor; wie fijn wil monteren, opent de losse bestanden in een
  echte editor.

## Anti-doelen (mislukt, ook als het technisch werkt)

- **Verzonnen geschiedenis.** Een script met feiten die niet kloppen schaadt het kanaal meer
  dan geen video. Daarom levert Claude bij elk script een lijst met beweringen + bronnen, en
  stopt Tuby na het script zodat de eigenaar het kan nalezen voordat er beelden gezocht worden.
- **Beelden zonder duidelijke rechten.** Tuby gebruikt alleen bronnen met een bekende licentie
  (publiek domein of CC), bewaart per beeld licentie, maker en bron-URL, en zet de
  bronvermelding automatisch in de videobeschrijving. Beelden met een onduidelijke licentie
  worden niet getoond.
- **Geheimen in een openbare repo.** De repo `ripple-archive` is openbaar (GitHub Pages).
  API-sleutels en OAuth-tokens staan alleen lokaal, nooit in git.

## Hoe je het gebruikt

```
tuby nieuw "The typo that sank the Mars Climate Orbiter"   # map + script via Claude
#   → projects/mars-climate-orbiter/script.md  (scènes, zoektermen, beweringen + bronnen)
#   je leest het script na en past het eventueel aan
tuby zoek      # per scène kandidaat-beelden uit archieven, met licentie
tuby kies      # opent een lokale pagina in je browser: per scène beelden aanvinken
tuby stem      # voice-over (tekst-naar-spraak) — of zet je eigen opname in de map
tuby render    # video: 9:16 short (of --formaat doc voor 16:9), ondertitels, muziek
tuby upload    # naar YouTube als 'privé', met titel, tags en bronvermelding
tuby alles "onderwerp"   # alles achter elkaar, met een pauze na het script en na 'kies'
```

## Onderdelen

1. **Script (Claude API).** Model `claude-opus-5-5`, gestructureerde JSON-uitvoer: titel,
   hook, scènes (tekst + 2–4 zoektermen per scène, bij voorkeur in het Engels), beweringen met
   bron, beschrijving en tags. Taal van de video: standaard Engels (het kanaal is Engelstalig),
   instelbaar. Short ≈ 130–160 woorden; documentaire langer, in hoofdstukken.
2. **Zoeken.** Bronnen via hun officiële, gratis API's: Wikimedia Commons, Internet Archive
   (incl. Prelinger-films), Library of Congress, US National Archives. Per kandidaat: voorbeeld,
   type (foto/film), licentie, maker, bron-URL. Gedownload naar `projects/<naam>/media/`.
3. **Kiezen.** Een kleine lokale webpagina (alleen op je eigen computer) met per scène de
   kandidaten; je vinkt aan wat je wilt. Zonder keuze pakt Tuby de best passende.
4. **Stem.** Standaard `edge-tts` (gratis, natuurlijke Engelse stemmen). Eigen opname
   (`voice.wav`) gaat altijd voor. Woord-timing wordt gebruikt voor de ondertitels.
5. **Renderen (ffmpeg).** Foto's met langzame zoom/pan, filmfragmenten bijgesneden naar het
   formaat, scène-lengte volgt de voice-over, ondertitels in beeld, optionele achtergrondmuziek
   (eigen bestand) zacht onder de stem.
6. **Uploaden.** YouTube Data API met de rechten uit het privacybeleid; standaard als 'privé'
   zodat je eerst kijkt. Beschrijving bevat de bronvermelding van alle gebruikte beelden.

## Gemaakte keuzes (door Claude, aan te passen)

- **Python 3.11+, command-line programma**, installeerbaar met `pipx install ./tuby`
  (of `pip install -e tuby`). Vereist ffmpeg op de computer.
- **Code in `tuby/` in deze repo.** Let op: de repo is openbaar. Liever privé? Dan maak je een
  aparte privé-repo en verhuizen we het.
- **Projectmap per video**, alle tussenstappen als leesbare bestanden (`script.md`,
  `script.json`, `media/`, `credits.json`, `voice.mp3`, `output.mp4`).
- **Sleutels:** Claude via `ant auth login` of `ANTHROPIC_API_KEY`; YouTube via een OAuth
  client-bestand van Google Cloud (`client_secret.json`) in `~/.config/tuby/`.
- **Uploads standaard privé.**

## Aanpakken die overwogen zijn

- **A. Command-line programma in Python met losse stappen (gekozen).** Eenvoudig, elke stap
  apart te herhalen, past bij "draait op eigen computer". Nadeel: geen mooie interface, behalve
  de keuzepagina.
- **B. Volledige lokale web-app.** Prettiger voor kiezen en bekijken, maar veel meer bouwwerk
  en onderhoud voor één gebruiker.
- **C. Workflow in een bestaande editor/automatiseringsdienst.** Minder eigen code, maar je
  zit vast aan andermans beeldbronnen (vaak stock/AI) en rechten — botst met het doel.

## Over te laten aan de bouwer

Exacte zoekvolgorde en scoring van kandidaten, stijl van ondertitels, zoom-parameters,
bestandsindeling binnen de projectmap, foutmeldingen.

## Beperking van de bouwomgeving

De cloudomgeving waarin Tuby gebouwd wordt, kan de archieven en YouTube niet bereiken. Die
delen worden getest met nagemaakte antwoorden; de eerste echte run gebeurt op de computer van
de eigenaar.
