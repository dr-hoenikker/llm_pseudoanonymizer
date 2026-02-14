from __future__ import annotations

from pathlib import Path
import typer
from rich.console import Console
from rich.panel import Panel

from .lib import PseudonymizationPipeline
from .models import RuntimeConfig

app = typer.Typer(add_completion=False, help="LLM-based reversible pseudonymization for Italian Markdown.")
console = Console()

@app.command()
def anonymize(
    input: Path = typer.Argument(..., exists=True, readable=True, help="Input Markdown file (.md)"),
    out: Path = typer.Option(..., "-o", "--out", help="Output anonymized markdown"),
    mapping: Path = typer.Option(..., "-m", "--mapping", help="Mapping JSON (created/updated)"),
    config: Path = typer.Option(..., "-c", "--config", help="Runtime configuration JSON file"),
    meta: Path = typer.Option(None, "--meta", help="Write anonymization items JSON here"),
):
    if input.suffix.lower() not in [".md", ".markdown"]:
        raise typer.BadParameter("This simple tool currently supports only Markdown files.")
    
    if not config.exists():
        raise typer.BadParameter(f"Configuration file not found: {config}")

    try:
        # Load runtime config and create pipeline
        runtime_config = RuntimeConfig.load(str(config))
        pipeline = PseudonymizationPipeline(runtime_config)
        
        # Use pipeline to anonymize file
        pipeline.anonymize_file(str(input), str(mapping), str(out), str(meta) if meta else None)
        console.print(Panel.fit(f"Anonymized {input.name} → {out}\nMapping saved → {mapping}", title="Done"))
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)

@app.command()
def deanonymize(
    input: Path = typer.Argument(..., exists=True, readable=True, help="Input anonymized Markdown file (.md)"),
    out: Path = typer.Option(..., "-o", "--out", help="Output restored markdown"),
    mapping: Path = typer.Option(..., "-m", "--mapping", help="Mapping JSON created during anonymization"),
):
    if input.suffix.lower() not in [".md", ".markdown"]:
        raise typer.BadParameter("This simple tool currently supports only Markdown files.")
    if not mapping.exists():
        raise typer.BadParameter("Mapping file not found.")

    try:
        # Create minimal pipeline for deanonymization (doesn't need entity config)
        pipeline = PseudonymizationPipeline.__new__(PseudonymizationPipeline)
        pipeline.deanonymize_file(str(input), str(mapping), str(out))
        console.print(Panel.fit(f"Deanonymized {input.name} → {out}", title="Done"))
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)
