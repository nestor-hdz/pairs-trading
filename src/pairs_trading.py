#!/usr/bin/env python3
"""
Pairs Trading Engine — PEP vs KO
Statistical Arbitrage using Z-Score mean-reversion analysis.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import yfinance as yf
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.rule import Rule
from rich.table import Table

# ── Configuration ─────────────────────────────────────────────────────────────
TICKER_A       = "PEP"   # Leg 1 — PepsiCo
TICKER_B       = "KO"    # Leg 2 — Coca-Cola
LOOKBACK_DAYS  = 60      # Calendar days to fetch (padded for weekends)
ROLLING_WINDOW = 20      # Rolling window for Z-Score (trading days)
Z_ENTRY        = 2.0     # Signal threshold  (|Z| ≥ this → trade)
Z_EXIT         = 0.5     # Exit  threshold   (|Z| ≤ this → close)

console = Console()


# ── Data Layer ────────────────────────────────────────────────────────────────
def fetch_prices() -> pd.DataFrame:
    """Download adjusted close prices for both legs, aligned on common dates."""
    end   = datetime.today()
    start = end - timedelta(days=LOOKBACK_DAYS + 40)  # buffer for weekends/holidays

    with Progress(
        SpinnerColumn(),
        TextColumn("[cyan]{task.description}"),
        transient=True,
        console=console,
    ) as prog:
        prog.add_task("Descargando datos de mercado …", total=None)
        raw = yf.download(
            [TICKER_A, TICKER_B],
            start=start,
            end=end,
            progress=False,
            group_by="ticker",
            auto_adjust=True,
        )

    df = pd.DataFrame(
        {TICKER_A: raw[TICKER_A]["Close"], TICKER_B: raw[TICKER_B]["Close"]}
    ).dropna().tail(LOOKBACK_DAYS)

    if len(df) < ROLLING_WINDOW + 5:
        raise RuntimeError(
            f"Datos insuficientes ({len(df)} filas). Se requieren al menos {ROLLING_WINDOW + 5}."
        )
    return df


# ── Signal Engine ─────────────────────────────────────────────────────────────
def compute_spread(df: pd.DataFrame) -> pd.DataFrame:
    """Compute ratio, rolling stats, and Z-Score."""
    out = df.copy()
    out["ratio"]     = out[TICKER_A] / out[TICKER_B]
    out["roll_mean"] = out["ratio"].rolling(ROLLING_WINDOW).mean()
    out["roll_std"]  = out["ratio"].rolling(ROLLING_WINDOW).std()
    out["zscore"]    = (out["ratio"] - out["roll_mean"]) / out["roll_std"]
    return out


def classify_signal(z: float) -> tuple[str, str, str]:
    """Return (action_label, rich_color, icon) for a given Z-Score."""
    if z >= Z_ENTRY:
        return f"VENDER {TICKER_A} / COMPRAR {TICKER_B}", "red",    "🔴"
    if z <= -Z_ENTRY:
        return f"COMPRAR {TICKER_A} / VENDER {TICKER_B}", "green",  "🟢"
    if abs(z) <= Z_EXIT:
        return "CERRAR POSICIÓN (reversión a media)",     "yellow", "🟡"
    return "SIN SEÑAL — rango neutro",                   "dim",    "⚪"


# ── Visual Components ─────────────────────────────────────────────────────────
def _zscore_bar(z: float, lo: float = -3.5, hi: float = 3.5, width: int = 46) -> str:
    """One-line ASCII gauge mapping z onto [lo, hi]."""
    buf = list("─" * width)

    def idx(v: float) -> int:
        return max(0, min(width - 1, int((v - lo) / (hi - lo) * width)))

    buf[idx(-Z_ENTRY)] = "▏"
    buf[idx(0.0)]      = "┼"
    buf[idx(Z_ENTRY)]  = "▏"
    buf[idx(z)]        = "●"
    return "".join(buf)


def render_header() -> None:
    console.print()
    console.print(
        Panel.fit(
            "[bold cyan]PAIRS TRADING ENGINE[/bold cyan]   [dim]v1.0[/dim]\n"
            "[white]Arbitraje Estadístico  ·  "
            "[cyan]PEP[/cyan] vs [cyan]KO[/cyan]  ·  Z-Score mean-reversion[/white]",
            border_style="cyan",
            box=box.DOUBLE,
        )
    )
    console.print()


def render_prices(df: pd.DataFrame) -> None:
    tbl = Table(
        title="[bold]Precios de Cierre Ajustado[/bold]",
        box=box.ROUNDED,
        border_style="cyan",
    )
    tbl.add_column("Ticker",          style="bold cyan", justify="center")
    tbl.add_column("Precio Actual",   justify="right")
    tbl.add_column("Cierre Anterior", justify="right", style="dim")
    tbl.add_column("Cambio 1D",       justify="right")
    tbl.add_column("Cambio 60D",      justify="right")

    def pct(v: float) -> str:
        return f"[green]+{v:.2f}%[/green]" if v >= 0 else f"[red]{v:.2f}%[/red]"

    for t in [TICKER_A, TICKER_B]:
        p0, p1, p60 = df[t].iloc[-1], df[t].iloc[-2], df[t].iloc[0]
        tbl.add_row(t, f"${p0:.2f}", f"${p1:.2f}",
                    pct((p0 - p1) / p1 * 100), pct((p0 - p60) / p60 * 100))
    console.print(tbl)


def render_history(df: pd.DataFrame) -> None:
    valid = df.dropna()
    tbl = Table(
        title="[bold]Histórico del Spread — últimas 15 sesiones[/bold]",
        box=box.ROUNDED,
        border_style="blue",
    )
    for col, style, just in [
        ("Fecha",     "dim",   "center"),
        ("Ratio",     "",      "right"),
        ("Media",     "dim",   "right"),
        ("Desv. Std", "dim",   "right"),
        ("Z-Score",   "bold",  "right"),
        ("Señal",     "",      "left"),
    ]:
        tbl.add_column(col, style=style, justify=just)

    for dt, row in valid.tail(15).iterrows():
        z               = row["zscore"]
        label, clr, ico = classify_signal(z)
        active          = abs(z) >= Z_ENTRY
        z_str = f"[bold {clr}]{z:+.3f}[/bold {clr}]" if active else f"{z:+.3f}"
        sig   = f"{ico}  {label}" if active else f"{ico}  [dim]{label}[/dim]"
        tbl.add_row(
            str(dt.date()),
            f"{row['ratio']:.4f}",
            f"{row['roll_mean']:.4f}",
            f"{row['roll_std']:.4f}",
            z_str, sig,
        )
    console.print(tbl)


def render_gauge(z: float) -> None:
    clr = (
        "red"    if z >=  Z_ENTRY else
        "green"  if z <= -Z_ENTRY else
        "yellow" if abs(z) <= Z_EXIT else
        "white"
    )
    bar = _zscore_bar(z)
    console.print(
        Panel(
            f"  [{clr}]{bar}[/{clr}]\n"
            f"  [dim]─3.5{'':>15}─2.0{'':>8}0{'':>9}+2.0{'':>14}+3.5[/dim]\n\n"
            f"  Z-Score actual : [{clr}][bold]{z:+.4f}[/bold][/{clr}]   "
            f"[dim](umbral entrada ±{Z_ENTRY} │ salida ±{Z_EXIT})[/dim]",
            title="[bold] Medidor Z-Score [/bold]",
            border_style=clr,
            box=box.ROUNDED,
        )
    )


def render_alert(df: pd.DataFrame) -> None:
    row            = df.dropna().iloc[-1]
    z              = row["zscore"]
    label, clr, ico = classify_signal(z)

    console.print()
    console.print(Rule("[bold yellow]━━  SEÑAL DE TRADING  ━━[/bold yellow]"))
    console.print()
    render_gauge(z)
    console.print()

    if abs(z) >= Z_ENTRY:
        long_t  = TICKER_A if z <= -Z_ENTRY else TICKER_B
        short_t = TICKER_B if z <= -Z_ENTRY else TICKER_A
        body = (
            f"[bold {clr}]{ico}  {label}[/bold {clr}]\n\n"
            f"  [green]▲ LONG [/green] →  [bold]{long_t}[/bold]   "
            f"(subvaluado respecto al par)\n"
            f"  [red]▼ SHORT[/red] →  [bold]{short_t}[/bold]   "
            f"(sobrevaluado respecto al par)\n\n"
            f"  [dim]Ratio: {row['ratio']:.4f}  │  "
            f"Media: {row['roll_mean']:.4f}  │  "
            f"Std: {row['roll_std']:.4f}[/dim]\n"
            f"  [dim]Stop-loss sugerido si |Z| supera 3.0[/dim]"
        )
        console.print(
            Panel(
                body,
                title=f"[bold {clr}] ⚡  ALERTA ACTIVA  ⚡ [/bold {clr}]",
                border_style=f"bold {clr}",
                box=box.DOUBLE_EDGE,
            )
        )
    elif abs(z) <= Z_EXIT:
        console.print(
            Panel(
                f"[yellow]{ico}  El spread ha revertido hacia la media.[/yellow]\n"
                f"  [dim]Z-Score: {z:+.4f}  →  "
                f"Cerrar posición abierta si existe.[/dim]",
                title="[yellow] SEÑAL DE SALIDA [/yellow]",
                border_style="yellow",
            )
        )
    else:
        console.print(
            Panel(
                f"[dim]{ico}  Z-Score: {z:+.4f} — "
                f"dentro del rango neutro (±{Z_ENTRY}).[/dim]\n"
                "  Continuar monitoreando. Sin acción requerida.",
                title=" SIN SEÑAL ACTIVA ",
                border_style="dim",
            )
        )
    console.print()


def render_stats(df: pd.DataFrame) -> None:
    valid    = df.dropna()
    signals  = int((valid["zscore"].abs() >= Z_ENTRY).sum())
    corr     = df[TICKER_A].corr(df[TICKER_B])

    tbl = Table(
        title=f"[bold]Estadísticas del Par — Ventana {ROLLING_WINDOW}D[/bold]",
        box=box.SIMPLE_HEAVY,
        border_style="dim",
    )
    tbl.add_column("Métrica",  style="cyan")
    tbl.add_column("Valor",    justify="right", style="bold white")

    rows = [
        ("Sesiones analizadas",              str(len(valid))),
        ("Correlación PEP–KO (60D)",         f"{corr:.4f}"),
        ("Ratio promedio",                   f"{valid['ratio'].mean():.4f}"),
        ("Ratio mín / máx",                  f"{valid['ratio'].min():.4f}  /  {valid['ratio'].max():.4f}"),
        ("Z-Score actual",                   f"{valid['zscore'].iloc[-1]:+.4f}"),
        ("Z-Score mín / máx (período)",      f"{valid['zscore'].min():+.4f}  /  {valid['zscore'].max():+.4f}"),
        (f"Señales activas ≥ |{Z_ENTRY}|",   str(signals)),
    ]
    for m, v in rows:
        tbl.add_row(m, v)
    console.print(tbl)


# ── Entry Point ───────────────────────────────────────────────────────────────
def main() -> None:
    render_header()

    try:
        df_raw = fetch_prices()
    except Exception as exc:
        console.print(f"[bold red]✗ Error al descargar datos:[/bold red] {exc}")
        sys.exit(1)

    df = compute_spread(df_raw)

    console.print(
        f"[dim]✓  {len(df)} sesiones  │  Par: {TICKER_A}/{TICKER_B}  "
        f"│  Ventana: {ROLLING_WINDOW}D  │  {datetime.now():%Y-%m-%d %H:%M}[/dim]\n"
    )

    render_prices(df)
    console.print()
    render_history(df)
    console.print()
    render_stats(df)
    render_alert(df)

    console.print(
        f"[dim]Análisis completado — {datetime.now():%Y-%m-%d %H:%M:%S}[/dim]\n"
    )


if __name__ == "__main__":
    main()
