"""Render measured tables directly from machine-readable evidence."""
import csv
import json
from src.core import OUT


def write_summary():
    lines = ["# Паспорт эксперимента", ""]
    for filename, title, columns in [
        ("ladder", "Выбор на validation", "model n mae late_n"),
        ("test", "Тест и срезы", "model slice n mae late_n mean_late_h coverage width_h"),
        ("benchmark", "Память, модель и HTTP", "model bytes peak_bytes median_ns p95_ns http_median_ms http_p95_ms worst_run_p95_ms min_completed_rps errors degraded"),
        ("rollout", "Журнал переключений", "day state v1_n v2_n v2_p95_ms v1_missing v2_missing distance_psi reason next_state"),
        ("update_gate", "Проверка обновления", "model slice n mae coverage width_h")
    ]:
        fields = columns.split()
        lines.extend(["## "+title, "", "| "+" | ".join(fields)+" |", "|"+"---|"*len(fields)])
        with (OUT/(filename+".csv")).open() as f:
            for row in csv.DictReader(f):
                values = []
                for key in fields:
                    value = row[key]
                    try:
                        if "." in value:
                            value = f"{float(value):.5f}"
                    except ValueError:
                        pass
                    values.append(value or "—")
                lines.append("| "+" | ".join(values)+" |")
        lines.append("")
    for file in ("bootstrap","optimization","update","environment"):
        lines.extend(["## "+file, "", "```json", (OUT/(file+".json")).read_text().strip(), "```",""])
    (OUT/"summary.md").write_text("\n".join(lines))
