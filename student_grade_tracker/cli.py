from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from typing import List, Dict, Optional

DATA_DIR = Path("data")
DATA_FILE = DATA_DIR / "grades.csv"
EXPORTS_DIR = Path("exports")


@dataclass
class GradeRow:
    student: str
    module: str
    mark: float


def ensure_layout() -> None:
    """Ensure folders and the main data file exist (with header)."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        with DATA_FILE.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["student", "module", "mark"])  # header


def load_rows() -> List[GradeRow]:
    """Load all grade rows from CSV, skipping malformed lines gracefully."""
    ensure_layout()
    rows: List[GradeRow] = []
    with DATA_FILE.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            try:
                rows.append(GradeRow(
                    student=r["student"].strip(),
                    module=r["module"].strip(),
                    mark=float(r["mark"]),
                ))
            except Exception:
                # Skip malformed lines without crashing the CLI
                continue
    return rows


def append_row(student: str, module: str, mark: float) -> None:
    """Append a single grade row to the CSV with validation."""
    ensure_layout()
    if not (0.0 <= mark <= 100.0):
        raise ValueError("Mark must be between 0 and 100.")
    with DATA_FILE.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([student.strip(), module.strip(), f"{mark:.2f}"])


def averages_by_student(rows: List[GradeRow]) -> Dict[str, float]:
    """Return average mark per student."""
    bucket: Dict[str, List[float]] = {}
    for r in rows:
        bucket.setdefault(r.student, []).append(r.mark)
    return {s: mean(ms) for s, ms in bucket.items()}


def averages_by_module(rows: List[GradeRow]) -> Dict[str, float]:
    """Return average mark per module."""
    bucket: Dict[str, List[float]] = {}
    for r in rows:
        bucket.setdefault(r.module, []).append(r.mark)
    return {m: mean(ms) for m, ms in bucket.items()}


def print_table(title: str, headers: List[str], rows: List[List[str]]) -> None:
    """Print a simple monospaced table suitable for terminals."""
    if not rows:
        print(f"\n{title}\n(no data)\n")
        return
    widths = [max(len(h), *(len(str(r[i])) for r in rows)) for i, h in enumerate(headers)]
    header_line = "  ".join(h.ljust(widths[i]) for i, h in enumerate(headers))
    sep = "  ".join("-" * widths[i] for i in range(len(headers)))
    print(f"\n{title}\n{header_line}\n{sep}")
    for r in rows:
        print("  ".join(str(r[i]).ljust(widths[i]) for i in range(len(headers))))
    print()


# ---------- subcommand handlers ----------

def cmd_add(args: argparse.Namespace) -> None:
    append_row(args.student, args.module, args.mark)
    print(f"Added: {args.student} – {args.module} – {args.mark:.2f}")


def cmd_list(args: argparse.Namespace) -> None:
    rows = load_rows()
    # Raw rows
    raw = [[r.student, r.module, f"{r.mark:.2f}"] for r in rows]
    print_table("All records", ["Student", "Module", "Mark"], raw)
    # Aggregates
    by_student = averages_by_student(rows)
    agg_student = [[s, f"{avg:.2f}"] for s, avg in sorted(by_student.items())]
    print_table("Average by student", ["Student", "Average"], agg_student)
    by_module = averages_by_module(rows)
    agg_module = [[m, f"{avg:.2f}"] for m, avg in sorted(by_module.items())]
    print_table("Average by module", ["Module", "Average"], agg_module)


def cmd_export(args: argparse.Namespace) -> None:
    rows = load_rows()
    out = Path(args.out) if args.out else EXPORTS_DIR / "averages_by_student.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["student", "average", "count"])
        by_student: Dict[str, List[float]] = {}
        for r in rows:
            by_student.setdefault(r.student, []).append(r.mark)
        for s, marks in sorted(by_student.items()):
            writer.writerow([s, f"{mean(marks):.2f}", len(marks)])
    print(f"Exported per-student averages to {out.resolve()}")


# ---------- parser & interactive mode ----------

def build_parser(require_subcommand: bool = False) -> argparse.ArgumentParser:
    """
    If require_subcommand=True, subparsers enforce a command.
    Otherwise they are optional so we can fall back to interactive mode.
    """
    p = argparse.ArgumentParser(
        prog="grades",
        description="Student Grade Tracker – add marks, list records, and export per-student averages."
    )
    sub = p.add_subparsers(dest="command", required=require_subcommand)

    p_add = sub.add_parser("add", help="Add a mark")
    p_add.add_argument("--student", required=True, help="Student name")
    p_add.add_argument("--module", required=True, help="Module name")
    p_add.add_argument("--mark", required=True, type=float, help="Mark (0–100)")
    p_add.set_defaults(func=cmd_add)

    p_list = sub.add_parser("list", help="List records and show averages")
    p_list.set_defaults(func=cmd_list)

    p_export = sub.add_parser("export", help="Export per-student averages to CSV")
    p_export.add_argument("--out", help="Optional output path (default exports/averages_by_student.csv)")
    p_export.set_defaults(func=cmd_export)

    return p


def prompt_choice(prompt: str, options: list[str]) -> str:
    """Prompt until a valid option is chosen (case-insensitive)."""
    opt_lc = {o.lower(): o for o in options}
    while True:
        choice = input(f"{prompt} ({'/'.join(options)}): ").strip().lower()
        if choice in opt_lc:
            return opt_lc[choice]
        print(f"Please enter one of: {', '.join(options)}")


def prompt_float(prompt: str, min_v: Optional[float] = None, max_v: Optional[float] = None) -> float:
    """Prompt for a float with optional inclusive bounds."""
    while True:
        raw = input(f"{prompt}: ").strip()
        try:
            val = float(raw)
        except ValueError:
            print("Please enter a valid number.")
            continue
        if min_v is not None and val < min_v:
            print(f"Value must be >= {min_v}.")
            continue
        if max_v is not None and val > max_v:
            print(f"Value must be <= {max_v}.")
            continue
        return val


def interactive() -> None:
    """
    Interactive mode: ask the user what they want to do (add/list/export),
    then collect any needed fields and run the corresponding command.
    """
    ensure_layout()
    print("Student Grade Tracker (interactive)")
    action = prompt_choice("What do you want to do", ["add", "list", "export"])

    if action == "add":
        student = input("Student name: ").strip()
        module = input("Module name: ").strip()
        mark = prompt_float("Mark (0–100)", 0.0, 100.0)
        append_row(student, module, mark)
        print(f"Added: {student} – {module} – {mark:.2f}")
        return

    if action == "list":
        cmd_list(argparse.Namespace())
        return

    if action == "export":
        default_path = EXPORTS_DIR / "averages_by_student.csv"
        out = input(f"Output CSV path (Enter for default: {default_path}): ").strip()
        args = argparse.Namespace(out=out or None)
        cmd_export(args)
        return


def main(argv: list[str] | None = None) -> None:
    """
    If no subcommand/args are provided, enter interactive mode.
    Otherwise behave like a standard CLI.
    """
    # Build parser without requiring a subcommand so we can detect "no command" and prompt.
    parser = build_parser(require_subcommand=False)
    args = parser.parse_args(argv)

    if getattr(args, "command", None) is None:
        # No subcommand: run interactive prompt.
        interactive()
    else:
        # Subcommand path: delegate to the handler.
        args.func(args)


if __name__ == "__main__":
    main()
