import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt
from rich import print as rprint
from typing import Optional
from uuid import UUID

from src.novel_agent.database.connection import get_db_context, init_db
from src.novel_agent.core.pipeline import PipelineOrchestrator
from src.novel_agent.database.repository import NovelRepository, ChapterRepository

app = typer.Typer()
console = Console()

@app.command()
def init():
    """Initialize the database."""
    init_db()
    rprint("[green]Database initialized successfully.[/green]")

@app.command()
def create(
    genre: str = typer.Option(..., prompt="Genre"),
    idea: str = typer.Option(..., prompt="Rough Idea")
):
    """Create a new novel concept."""
    with get_db_context() as db:
        pipeline = PipelineOrchestrator(db)
        with console.status("[bold green]Generating Story Bible... (This may take a moment)"):
            try:
                novel = pipeline.create_novel_concept(genre, idea)
                rprint(Panel(f"[bold]{novel.title}[/bold]\n\n{novel.genre}", title="Novel Created"))
                rprint(f"ID: {novel.id}")
            except Exception as e:
                rprint(f"[red]Error:[/red] {e}")

@app.command()
def list():
    """List all novels."""
    with get_db_context() as db:
        repo = NovelRepository(db)
        novels = repo.get_all()

        table = Table(title="Your Novels")
        table.add_column("ID", style="cyan", no_wrap=True)
        table.add_column("Title", style="magenta")
        table.add_column("Genre", style="green")
        table.add_column("Status")

        for n in novels:
            table.add_row(str(n.id), n.title, n.genre, n.status)

        console.print(table)

@app.command()
def manage(novel_id: str):
    """Manage a specific novel."""
    try:
        n_uuid = UUID(novel_id)
    except ValueError:
        rprint("[red]Invalid UUID[/red]")
        return

    with get_db_context() as db:
        repo = NovelRepository(db)
        novel = repo.get_with_chapters(n_uuid)

        if not novel:
            rprint("[red]Novel not found[/red]")
            return

        rprint(Panel(f"[bold]{novel.title}[/bold]\nStatus: {novel.status}", title="Novel Management"))

        # Check if structure exists
        chap_repo = ChapterRepository(db)
        chapters = chap_repo.get_by_novel(n_uuid)

        if not chapters:
            if typer.confirm("No chapters found. Generate structure now?"):
                with console.status("[bold green]Generating Structure..."):
                    pipeline = PipelineOrchestrator(db)
                    pipeline.generate_structure(n_uuid)
                rprint("[green]Structure generated![/green]")
                # Refresh
                chapters = chap_repo.get_by_novel(n_uuid)

        # List chapters
        table = Table(title="Chapters")
        table.add_column("#", style="cyan")
        table.add_column("Title")
        table.add_column("Word Count")
        table.add_column("ID", style="dim")

        for ch in chapters:
            table.add_row(str(ch.chapter_number), ch.title, str(ch.word_count), str(ch.id))
        console.print(table)

        # Actions
        action = Prompt.ask("Action", choices=["write", "read", "exit"], default="exit")

        if action == "write":
            chap_num = Prompt.ask("Chapter Number to write")
            target_chap = next((c for c in chapters if str(c.chapter_number) == chap_num), None)

            if target_chap:
                with console.status(f"[bold green]Writing Chapter {chap_num}..."):
                    pipeline = PipelineOrchestrator(db)
                    page = pipeline.write_chapter(n_uuid, target_chap.id)
                rprint(Panel(page.content, title=f"Page {page.page_number} Content"))
            else:
                rprint("[red]Chapter not found[/red]")

if __name__ == "__main__":
    app()
