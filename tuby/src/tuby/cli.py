"""Opdrachten voor de terminal: tuby nieuw / zoek / kies / stem / render / upload / alles."""

from pathlib import Path
from typing import Optional

import typer

from . import TubyError
from .project import Project
from .voice import DEFAULT_VOICE
from .writer import write_script

app = typer.Typer(help="Tuby: maak YouTube-video's van echte archiefbeelden.", no_args_is_help=True,
                  add_completion=False)
PROJECTS = Path("projects")
ProjectOpt = typer.Option(None, "--project", "-p", help="Projectmap (standaard: de laatst gewijzigde).")


def find_project(path: Optional[Path]) -> Project:
    if path:
        if not (path / "script.json").exists() and not path.is_dir():
            raise TubyError(f"Projectmap {path} bestaat niet.")
        return Project(path)
    dirs = [d for d in PROJECTS.glob("*") if d.is_dir()] if PROJECTS.exists() else []
    if not dirs:
        raise TubyError("Nog geen project gevonden. Begin met: tuby nieuw \"onderwerp\"")
    return Project(max(dirs, key=lambda d: d.stat().st_mtime))


def say(msg: str) -> None:
    typer.echo(msg)


def run(fn):
    try:
        return fn()
    except TubyError as e:
        typer.secho(f"Fout: {e}", fg=typer.colors.RED, err=False)
        raise typer.Exit(1)


@app.command()
def nieuw(onderwerp: str,
          formaat: str = typer.Option("short", help="short (9:16, < 1 min) of doc (16:9, documentaire)"),
          taal: str = typer.Option("en", help="Taal van de video, bv. en of nl")):
    """Maak een nieuw project en laat Claude het script schrijven."""
    def go():
        say("Claude schrijft het script…")
        script = write_script(onderwerp, fmt=formaat, language=taal)
        p = Project.create(PROJECTS, onderwerp)
        p.save_script(script)
        say(f"Klaar: {p.script_md}\nLees het na (vooral de beweringen) en pas het gerust aan. Daarna: tuby zoek")
        return p
    return run(go)


@app.command()
def zoek(project: Optional[Path] = ProjectOpt):
    """Zoek per scène archiefbeelden met een open licentie."""
    from .search import search_project
    run(lambda: (search_project(find_project(project), log=say), say("Daarna: tuby kies")))


@app.command()
def kies(project: Optional[Path] = ProjectOpt,
         auto: bool = typer.Option(False, "--auto", help="Niet zelf kiezen: Tuby pakt per scène het beste beeld."),
         opnieuw: bool = typer.Option(False, "--opnieuw", help="Een eerdere keuze overschrijven.")):
    """Kies beelden in je browser en download ze."""
    from .download import download_selection
    from .picker import serve_picker
    from .search import auto_pick, load_candidates, save_selection

    def go():
        p = find_project(project)
        if not p.candidates_json.exists():
            raise TubyError("Nog geen zoekresultaten. Draai eerst `tuby zoek`.")
        if auto:
            if opnieuw or not p.selection_json.exists():
                save_selection(p, auto_pick(load_candidates(p), prefer_video=p.load_script().format == "short"))
        else:
            say("De keuzepagina opent in je browser. Klik op Opslaan als je klaar bent.")
            serve_picker(p, on_ready=lambda url: say(f"(Opent niet vanzelf? Ga naar {url})"))
        say("Beelden downloaden…")
        files = download_selection(p)
        say(f"{len(files)} beelden opgeslagen in {p.media_dir}. Daarna: tuby stem")
    run(go)


@app.command()
def stem(project: Optional[Path] = ProjectOpt,
         stem: str = typer.Option(DEFAULT_VOICE, "--stem", help="Stem voor tekst-naar-spraak.")):
    """Maak de voice-over (of gebruik je eigen opname.wav/.mp3/.m4a in de projectmap)."""
    from .voice import find_own_recording, make_voice

    def go():
        p = find_project(project)
        own = find_own_recording(p)
        say(f"Ik gebruik je eigen opname: {own.name}" if own else "Voice-over maken…")
        audio, words = make_voice(p, voice=stem)
        say(f"Klaar: {audio.name} ({len(words)} woorden). Daarna: tuby render")
    run(go)


@app.command()
def render(project: Optional[Path] = ProjectOpt,
           muziek: Optional[Path] = typer.Option(None, "--muziek", help="Achtergrondmuziek (eigen bestand).")):
    """Zet de video in elkaar."""
    from .render import render_project

    def go():
        p = find_project(project)
        out = render_project(p, music=muziek, log=say)
        say(f"Klaar: {out}. Bekijk hem, en daarna: tuby upload")
    run(go)


@app.command()
def upload(project: Optional[Path] = ProjectOpt,
           openbaar: bool = typer.Option(False, "--openbaar", help="Meteen openbaar in plaats van privé.")):
    """Upload naar YouTube (standaard privé)."""
    from .upload import upload_video

    def go():
        vid = upload_video(find_project(project), privacy="public" if openbaar else "private")
        say(f"Geüpload: https://youtu.be/{vid} ({'openbaar' if openbaar else 'privé'})")
    run(go)


@app.command()
def alles(onderwerp: str,
          formaat: str = typer.Option("short", help="short of doc"),
          taal: str = typer.Option("en"),
          muziek: Optional[Path] = typer.Option(None, "--muziek"),
          stem_naam: str = typer.Option(DEFAULT_VOICE, "--stem", help="Stem voor tekst-naar-spraak."),
          door: bool = typer.Option(False, "--door", help="Niet pauzeren: script niet nalezen en beelden automatisch kiezen.")):
    """Alles achter elkaar: script, beelden, stem, video (en upload na bevestiging)."""
    p = nieuw(onderwerp, formaat, taal)
    if not door:
        typer.confirm(f"Lees {p.script_md} na en pas het aan. Verder?", abort=True)
    zoek(p.root)
    kies(p.root, auto=door, opnieuw=False)
    stem(p.root, stem_naam)
    render(p.root, muziek)
    if door or typer.confirm("Uploaden naar YouTube als privé?"):
        upload(p.root, False)


def main():
    app()
