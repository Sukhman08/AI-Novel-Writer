from typing import Optional
from uuid import UUID

import typer
from rich import print as rprint
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from novel_agent.core.pipeline import PipelineOrchestrator
from novel_agent.database.connection import get_db_context, init_db
from novel_agent.database.repository import ChapterRepository, NovelRepository, PageRepository
from novel_agent.llm.service import MissingAPIKeyError

app = typer.Typer(help="AI Novel Writer CLI: plan, outline, and draft novels locally.")
console = Console()


def _print_chapters_table(chapters) -> None:
    table = Table(title="Chapters")
    table.add_column("#", style="cyan")
    table.add_column("Title")
    table.add_column("Word Count")
    table.add_column("ID", style="dim")

    for ch in chapters:
        table.add_row(str(ch.chapter_number), ch.title, str(ch.word_count), str(ch.id))
    console.print(table)


@app.command()
def init():
    """Initialize the database."""
    init_db()
    rprint("[green]Database initialized successfully.[/green]")


@app.command()
def create(
    genre: str = typer.Option(..., prompt="Genre"),
    idea: str = typer.Option(..., prompt="Rough Idea"),
    target_length: Optional[int] = typer.Option(
        None,
        "--target-length",
        help="Optional target word count for the novel.",
    ),
):
    """Create a new novel concept."""
    with get_db_context() as db:
        with console.status("[bold green]Generating Story Bible... (This may take a moment)"):
            try:
                pipeline = PipelineOrchestrator(db)
                novel = pipeline.create_novel_concept(genre, idea, target_length=target_length)
            except MissingAPIKeyError as e:
                rprint(f"[red]Configuration error:[/red] {e}")
                raise typer.Exit(code=1)
            except Exception as e:
                rprint(f"[red]Error creating novel:[/red] {e}")
                raise typer.Exit(code=1)

        details = [f"[bold]{novel.title}[/bold]", novel.genre]
        if novel.premise:
            details.append("")
            details.append(novel.premise)
        rprint(Panel("\n".join(details), title="Novel Created"))
        rprint(f"ID: {novel.id}")


@app.command("list")
def list_novels():
    """List all novels."""
    with get_db_context() as db:
        repo = NovelRepository(db)
        novels = repo.get_all()

        if not novels:
            rprint("[yellow]No novels found. Run 'novel-agent create' to start one.[/yellow]")
            return

        table = Table(title="Your Novels")
        table.add_column("ID", style="cyan", no_wrap=True)
        table.add_column("Title", style="magenta")
        table.add_column("Genre", style="green")
        table.add_column("Words", justify="right")
        table.add_column("Status")

        for n in novels:
            table.add_row(str(n.id), n.title, n.genre, str(n.current_word_count), n.status)

        console.print(table)


@app.command()
def manage(novel_id: str):
    """Manage a specific novel interactively (outline, write, read)."""
    try:
        n_uuid = UUID(novel_id)
    except ValueError:
        rprint(f"[red]Invalid novel ID '{novel_id}'. Expected a valid UUID.[/red]")
        raise typer.Exit(code=1)

    with get_db_context() as db:
        repo = NovelRepository(db)
        novel = repo.get_with_chapters(n_uuid)

        if not novel:
            rprint(f"[red]Novel not found for ID '{novel_id}'. Run 'novel-agent list' to see available IDs.[/red]")
            raise typer.Exit(code=1)

        rprint(
            Panel(
                f"[bold]{novel.title}[/bold]\n"
                f"Status: {novel.status} | Words: {novel.current_word_count} / {novel.target_length}",
                title="Novel Management",
            )
        )

        chap_repo = ChapterRepository(db)
        page_repo = PageRepository(db)
        chapters = chap_repo.get_by_novel(n_uuid)

        if not chapters:
            if typer.confirm("No chapters found. Generate structure now?"):
                with console.status("[bold green]Generating Structure..."):
                    try:
                        pipeline = PipelineOrchestrator(db)
                        pipeline.generate_structure(n_uuid)
                    except MissingAPIKeyError as e:
                        rprint(f"[red]Configuration error:[/red] {e}")
                        raise typer.Exit(code=1)
                    except Exception as e:
                        rprint(f"[red]Error generating structure:[/red] {e}")
                        raise typer.Exit(code=1)
                rprint("[green]Structure generated![/green]")
                chapters = chap_repo.get_by_novel(n_uuid)
            else:
                return

        _print_chapters_table(chapters)

        while True:
            action = Prompt.ask("Action", choices=["write", "read", "exit"], default="exit")

            if action == "exit":
                break

            if action == "write":
                chap_num = Prompt.ask("Chapter Number to write")
                target_chap = next((c for c in chapters if str(c.chapter_number) == chap_num), None)
                if not target_chap:
                    rprint(f"[red]Chapter '{chap_num}' not found.[/red]")
                    continue

                scene_instruction = Prompt.ask("Scene instruction (optional)", default="").strip() or None
                with console.status(f"[bold green]Writing Chapter {chap_num}..."):
                    try:
                        pipeline = PipelineOrchestrator(db)
                        page = pipeline.write_chapter(
                            n_uuid,
                            target_chap.id,
                            scene_instruction=scene_instruction,
                        )
                    except MissingAPIKeyError as e:
                        rprint(f"[red]Configuration error:[/red] {e}")
                        raise typer.Exit(code=1)
                    except Exception as e:
                        rprint(f"[red]Error writing chapter:[/red] {e}")
                        raise typer.Exit(code=1)

                rprint(
                    Panel(
                        page.content,
                        title=f"Chapter {target_chap.chapter_number}: {target_chap.title} — Page {page.page_number} ({page.word_count} words)",
                    )
                )
                chapters = chap_repo.get_by_novel(n_uuid)
                _print_chapters_table(chapters)

            elif action == "read":
                chap_num = Prompt.ask("Chapter Number to read")
                target_chap = next((c for c in chapters if str(c.chapter_number) == chap_num), None)
                if not target_chap:
                    rprint(f"[red]Chapter '{chap_num}' not found.[/red]")
                    continue

                pages = page_repo.get_by_chapter(target_chap.id)
                if not pages:
                    rprint(
                        f"[yellow]Chapter {target_chap.chapter_number} ({target_chap.title}) has no written pages yet.[/yellow]"
                    )
                    continue

                for page in pages:
                    rprint(
                        Panel(
                            page.content,
                            title=f"Chapter {target_chap.chapter_number}: {target_chap.title} — Page {page.page_number} ({page.word_count} words)",
                        )
                    )


if __name__ == "__main__":
    app()
