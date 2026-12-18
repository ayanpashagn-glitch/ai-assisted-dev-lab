import csv
import statistics
import sys
from collections import Counter
from html import escape as html_escape
from pathlib import Path
from typing import Dict, List, Optional, Sequence


SECTION_COLUMN = "Section"
LANGUAGE_COLUMN = "Favourite programming language"
COMFORT_COLUMN = "How comfortable are you with python"
AI_COLUMN = "Do you already use AI tools for coding?"
GIT_COLUMN = "How familiar are you with Git"
REQUIRED_COLUMNS = (
    SECTION_COLUMN,
    LANGUAGE_COLUMN,
    COMFORT_COLUMN,
    AI_COLUMN,
    GIT_COLUMN,
)
SECTIONS = ("7", "8", "9")
AI_RESPONSES = ("Yes", "Sometimes", "No")
EXPORT_COLUMNS = (
    "Feature",
    "Scope",
    "Category",
    "Response",
    "Count",
    "Percentage",
    "Average",
    "Median",
)

RawValue = Optional[str]
ReportRow = Dict[str, object]


# Preserve entirely empty CSV records instead of letting DictReader skip them.
class PreservingDictReader(csv.DictReader):
    def __next__(self) -> dict:
        if self.line_num == 0:
            self.fieldnames
        row = next(self.reader)
        self.line_num = self.reader.line_num
        if row == []:
            row = [self.restval] * len(self.fieldnames)

        result = dict(zip(self.fieldnames, row))
        if len(self.fieldnames) < len(row):
            result[self.restkey] = row[len(self.fieldnames) :]
        elif len(self.fieldnames) > len(row):
            for name in self.fieldnames[len(row) :]:
                result[name] = self.restval
        return result


# Return a label for display while leaving the raw value unchanged for counting.
def display_value(value: RawValue) -> str:
    return "(blank)" if value is None or value == "" else value


# Read all rows with DictReader and fail clearly if the input schema is incomplete.
def read_survey(path: Path) -> List[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as survey_file:
        reader = PreservingDictReader(survey_file)
        headers = reader.fieldnames or []
        missing_columns = [column for column in REQUIRED_COLUMNS if column not in headers]
        if missing_columns:
            raise ValueError(
                "Missing required column(s): " + ", ".join(missing_columns)
            )
        return list(reader)


# Build one consistently shaped row for the exported report tables.
def export_row(
    feature: str,
    scope: str,
    category: str,
    response: str = "",
    count: Optional[int] = None,
    percentage: Optional[float] = None,
    average: Optional[float] = None,
    median: Optional[float] = None,
) -> ReportRow:
    return {
        "Feature": feature,
        "Scope": scope,
        "Category": category,
        "Response": response,
        "Count": "" if count is None else count,
        "Percentage": "" if percentage is None else round(percentage, 2),
        "Average": "" if average is None else round(average, 2),
        "Median": "" if median is None else round(median, 2),
    }


# Print all exact language answers for a section or the whole class.
def print_language_report(
    rows: Sequence[dict], section: Optional[str] = None
) -> List[ReportRow]:
    selected_rows = (
        rows
        if section is None
        else [row for row in rows if row.get(SECTION_COLUMN) == section]
    )
    scope = "Overall" if section is None else "Section " + section
    counts = Counter(
        row.get(LANGUAGE_COLUMN, "") for row in selected_rows
    )
    ranked = sorted(
        counts.items(),
        key=lambda item: (-item[1], display_value(item[0])),
    )
    top_count = ranked[0][1] if ranked else 0

    print("Favourite programming language")
    print("{:<32} {:>7} {:>10}".format("Language", "Count", "Percent"))
    report_rows = []
    for language, count in ranked:
        percentage = count * 100.0 / len(selected_rows) if selected_rows else None
        marker = "  [TOP]" if count == top_count else ""
        percent_text = "{:.1f}%".format(percentage) if percentage is not None else "n/a"
        print(
            "{:<32} {:>7} {:>9}{}".format(
                display_value(language), count, percent_text, marker
            )
        )
        report_rows.append(
            export_row(
                "language",
                scope,
                display_value(language),
                count=count,
                percentage=percentage,
            )
        )
    if not ranked:
        print("(no rows)")
    return report_rows


# Report raw Python comfort scores, with statistics over exact scores from 1 to 5.
def print_comfort_report(rows: Sequence[dict], section: str) -> List[ReportRow]:
    selected_rows = [row for row in rows if row.get(SECTION_COLUMN) == section]
    values = [row.get(COMFORT_COLUMN, "") for row in selected_rows]
    score_counts = Counter(value for value in values if value in ("1", "2", "3", "4", "5"))
    valid_scores = [int(value) for value in values if value in ("1", "2", "3", "4", "5")]
    other_values = Counter(
        value for value in values if value not in ("1", "2", "3", "4", "5")
    )

    average = statistics.mean(valid_scores) if valid_scores else None
    median = statistics.median(valid_scores) if valid_scores else None
    average_text = "{:.2f}".format(average) if average is not None else "n/a"
    median_text = "{:.2f}".format(median) if median is not None else "n/a"
    print("Python comfort (valid scores 1-5; raw values otherwise shown below)")
    print("Average: {}   Median: {}".format(average_text, median_text))
    print("{:<24} {:>7}".format("Score", "Count"))

    report_rows = [
        export_row(
            "python_comfort_summary",
            "Section " + section,
            "Valid scores 1-5",
            count=len(valid_scores),
            average=average,
            median=median,
        )
    ]
    for score in ("1", "2", "3", "4", "5"):
        count = score_counts[score]
        print("{:<24} {:>7}".format(score, count))
        report_rows.append(
            export_row(
                "python_comfort_distribution",
                "Section " + section,
                "Score " + score,
                count=count,
            )
        )
    for value, count in sorted(
        other_values.items(), key=lambda item: display_value(item[0])
    ):
        label = "Other: " + display_value(value)
        print("{:<24} {:>7}".format(label, count))
        report_rows.append(
            export_row(
                "python_comfort_distribution",
                "Section " + section,
                label,
                count=count,
            )
        )
    return report_rows


# Count each observed AI response without normalizing its spelling or spacing.
def print_ai_usage_report(
    rows: Sequence[dict], section: Optional[str] = None
) -> List[ReportRow]:
    selected_rows = (
        rows
        if section is None
        else [row for row in rows if row.get(SECTION_COLUMN) == section]
    )
    scope = "Overall" if section is None else "Section " + section
    counts = Counter(row.get(AI_COLUMN, "") for row in selected_rows)
    observed = [value for value in counts if value not in AI_RESPONSES]
    responses = list(AI_RESPONSES) + sorted(
        observed, key=display_value
    )
    print("AI tools for coding")
    print("{:<24} {:>7} {:>10}".format("Response", "Count", "Percent"))

    report_rows = []
    for response in responses:
        count = counts[response]
        percentage = count * 100.0 / len(selected_rows) if selected_rows else None
        percent_text = "{:.1f}%".format(percentage) if percentage is not None else "n/a"
        print("{:<24} {:>7} {:>9}".format(display_value(response), count, percent_text))
        report_rows.append(
            export_row(
                "ai_usage",
                scope,
                display_value(response),
                count=count,
                percentage=percentage,
            )
        )
    return report_rows


# Cross-tabulate every raw language answer against the three requested AI responses.
def print_language_ai_report(rows: Sequence[dict]) -> List[ReportRow]:
    languages = Counter(row.get(LANGUAGE_COLUMN, "") for row in rows)
    cross_counts = Counter(
        (row.get(LANGUAGE_COLUMN, ""), row.get(AI_COLUMN, "")) for row in rows
    )
    language_values = sorted(languages, key=display_value)
    extra_responses = sorted(
        {
            row.get(AI_COLUMN, "")
            for row in rows
            if row.get(AI_COLUMN, "") not in AI_RESPONSES
        },
        key=display_value,
    )
    responses = list(AI_RESPONSES) + extra_responses

    print("Language vs AI usage (counts)")
    language_width = max(
        32, max((len(display_value(value)) for value in language_values), default=0)
    )
    response_widths = [
        max(7, len(display_value(response))) for response in responses
    ]
    heading = "{:<{}}".format("Language", language_width)
    for response, width in zip(responses, response_widths):
        heading += " {:>{}}".format(display_value(response), width)
    print(heading)
    report_rows = []
    for language in language_values:
        counts = [cross_counts[(language, response)] for response in responses]
        line = "{:<{}}".format(display_value(language), language_width)
        for count, width in zip(counts, response_widths):
            line += " {:>{}}".format(count, width)
        print(line)
        for response, count in zip(responses, counts):
            report_rows.append(
                export_row(
                    "language_vs_ai",
                    "Overall",
                    display_value(language),
                    response=display_value(response),
                    count=count,
                )
            )
    return report_rows


# Print a text bar for each overall language count, scaling bars to the maximum.
def print_language_chart(rows: Sequence[dict]) -> None:
    counts = Counter(row.get(LANGUAGE_COLUMN, "") for row in rows)
    print("Rows used: {}".format(len(rows)))
    if not counts:
        print("(no language answers)")
        return
    maximum = max(counts.values())
    print("{:<32} {:<40} {}".format("Language", "Bar", "Count"))
    for language, count in sorted(
        counts.items(), key=lambda item: (-item[1], display_value(item[0]))
    ):
        bar_length = int(round(count * 40.0 / maximum))
        print(
            "{:<32} {:<40} {}".format(
                display_value(language), "#" * bar_length, count
            )
        )


# Report blank cells in the requested columns and language answers seen once.
def print_data_quality_report(rows: Sequence[dict]) -> List[ReportRow]:
    print("Blank cells by column")
    report_rows = []
    for column in REQUIRED_COLUMNS:
        blank_count = sum(
            1 for row in rows if row.get(column) is None or row.get(column) == ""
        )
        print("{}: {}".format(column, blank_count))
        report_rows.append(
            export_row(
                "blank_cells",
                "Overall",
                column,
                count=blank_count,
            )
        )

    language_counts = Counter(row.get(LANGUAGE_COLUMN, "") for row in rows)
    singletons = sorted(
        (language for language, count in language_counts.items() if count == 1),
        key=display_value,
    )
    print("Language answers appearing once")
    if singletons:
        for language in singletons:
            print("- {}".format(display_value(language)))
            report_rows.append(
                export_row(
                    "language_answer_once",
                    "Overall",
                    display_value(language),
                    count=1,
                )
            )
    else:
        print("(none)")
    return report_rows


# Save all printed tables and data-quality counts as a flat CSV report.
def export_report(path: Path, report_rows: Sequence[ReportRow]) -> None:
    with path.open("w", encoding="utf-8", newline="") as report_file:
        writer = csv.DictWriter(report_file, fieldnames=EXPORT_COLUMNS)
        writer.writeheader()
        writer.writerows(report_rows)


# Create a standalone HTML report from the same table data as the CSV export.
def export_html(
    path: Path,
    report_rows: Sequence[ReportRow],
    row_counts: Dict[str, int],
) -> None:
    feature_titles = {
        "language": "Favourite programming language",
        "python_comfort_summary": "Python comfort summary",
        "python_comfort_distribution": "Python comfort score counts",
        "ai_usage": "AI tools for coding",
        "language_vs_ai": "Language vs AI usage",
        "blank_cells": "Blank cells by column",
        "language_answer_once": "Language answers appearing once",
    }
    grouped_rows = {}
    for row in report_rows:
        key = (str(row["Scope"]), str(row["Feature"]))
        grouped_rows.setdefault(key, []).append(row)

    parts = [
        "<!doctype html>",
        '<html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>Class survey report</title>",
        "<style>",
        "body{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f4f6fa;color:#172033}",
        "main{max-width:1100px;margin:32px auto;padding:0 20px}",
        "h1{margin-bottom:4px}h2{font-size:1.35rem;margin:0 0 12px}",
        "h3{font-size:1.05rem;margin:20px 0 8px}",
        ".scope{background:#fff;border:1px solid #dce2ec;border-radius:12px;padding:20px;margin:18px 0}",
        ".meta{color:#596579;margin:0 0 14px}",
        ".table-wrap{overflow-x:auto}",
        "table{border-collapse:collapse;width:100%;margin:8px 0 16px;background:#fff}",
        "th,td{text-align:left;padding:9px 11px;border-bottom:1px solid #e5e9f0}",
        "th{background:#eef2f8;font-weight:650}td.number,th.number{text-align:right}",
        ".top{font-weight:700;color:#116149}.bar-row{display:grid;grid-template-columns:minmax(120px,220px) 1fr 48px;gap:12px;align-items:center;margin:8px 0}",
        ".bar-track{height:12px;background:#e6ebf3;border-radius:9px;overflow:hidden}",
        ".bar{height:100%;background:#526de5;border-radius:9px}",
        "footer{color:#596579;font-size:.9rem;margin:28px 0}",
        "@media(max-width:600px){main{margin:18px auto;padding:0 12px}.scope{padding:14px}.bar-row{grid-template-columns:110px 1fr 36px;gap:8px}}",
        "</style></head><body><main>",
        "<h1>Class survey report</h1>",
        "<p class=\"meta\">Generated from the raw survey responses. Blank values are shown as (blank); responses are not normalized.</p>",
    ]

    current_scope = None
    for (scope, feature), entries in grouped_rows.items():
        if scope != current_scope:
            if current_scope is not None:
                parts.append("</section>")
            current_scope = scope
            parts.append(
                '<section class="scope"><h2>{}</h2><p class="meta">Rows used: {}</p>'.format(
                    html_escape(scope), row_counts.get(scope, 0)
                )
            )

        title = feature_titles.get(feature, feature)
        parts.append("<h3>{}</h3>".format(html_escape(title)))

        if feature == "language" and scope == "Overall":
            maximum = max((int(row["Count"]) for row in entries), default=0)
            for entry in entries:
                count = int(entry["Count"])
                width = count * 100.0 / maximum if maximum else 0
                parts.append(
                    '<div class="bar-row"><span>{}</span><div class="bar-track">'
                    '<div class="bar" style="width:{:.2f}%"></div></div><span>{}</span></div>'.format(
                        html_escape(entry["Category"]), width, count
                    )
                )

        parts.append('<div class="table-wrap"><table><thead><tr>')
        headers = ("Category", "Response", "Count", "Percentage", "Average", "Median")
        for header in headers:
            number_class = ' class="number"' if header in (
                "Count",
                "Percentage",
                "Average",
                "Median",
            ) else ""
            parts.append(
                "<th{}>{}</th>".format(number_class, html_escape(header))
            )
        parts.append("</tr></thead><tbody>")

        top_count = None
        if feature == "language":
            top_count = max((int(row["Count"]) for row in entries), default=None)
        for entry in entries:
            parts.append("<tr>")
            for header in headers:
                value = entry[header]
                text = "" if value is None else str(value)
                if header == "Percentage" and text:
                    text += "%"
                elif not text:
                    text = "n/a"
                cell_class = ""
                if header == "Category" and top_count is not None:
                    if feature == "language" and int(entry["Count"]) == top_count:
                        cell_class = ' class="top"'
                        text += " [TOP]"
                if header in ("Count", "Percentage", "Average", "Median"):
                    cell_class = ' class="number"'
                parts.append(
                    "<td{}>{}</td>".format(cell_class, html_escape(text))
                )
            parts.append("</tr>")
        parts.append("</tbody></table></div>")

    if current_scope is not None:
        parts.append("</section>")
    parts.append("<footer>Created by survey_report.py</footer></main></body></html>")

    with path.open("w", encoding="utf-8", newline="") as report_file:
        report_file.write("\n".join(parts))


# Load the survey, print reports in the requested order, and export their tables.
def main() -> None:
    input_path = Path(__file__).with_name("Class survey.csv")
    output_path = Path(__file__).with_name("survey_report.csv")
    html_output_path = Path(__file__).with_name("survey_report.html")
    try:
        rows = read_survey(input_path)
    except FileNotFoundError:
        print("Error: could not find '{}'.".format(input_path.name), file=sys.stderr)
        return
    except (OSError, UnicodeError, csv.Error, ValueError) as error:
        print("Error reading survey: {}".format(error), file=sys.stderr)
        return

    report_rows = []
    for section in SECTIONS:
        section_rows = [row for row in rows if row.get(SECTION_COLUMN) == section]
        print("\n=== SECTION {} ===".format(section))
        print("Rows used: {}".format(len(section_rows)))
        report_rows.extend(print_language_report(rows, section))
        report_rows.extend(print_comfort_report(rows, section))
        report_rows.extend(print_ai_usage_report(rows, section))

    print("\n=== OVERALL LANGUAGE ===")
    print("Rows used: {}".format(len(rows)))
    report_rows.extend(print_language_report(rows))

    print("\n=== OVERALL AI USAGE ===")
    print("Rows used: {}".format(len(rows)))
    report_rows.extend(print_ai_usage_report(rows))

    print("\n=== LANGUAGE VS AI USAGE ===")
    print("Rows used: {}".format(len(rows)))
    report_rows.extend(print_language_ai_report(rows))

    print("\n=== OVERALL LANGUAGE BAR CHART ===")
    print_language_chart(rows)

    print("\n=== DATA QUALITY ===")
    print("Rows used: {}".format(len(rows)))
    report_rows.extend(print_data_quality_report(rows))

    row_counts = {"Overall": len(rows)}
    for section in SECTIONS:
        row_counts["Section " + section] = sum(
            1 for row in rows if row.get(SECTION_COLUMN) == section
        )
    try:
        export_report(output_path, report_rows)
        export_html(html_output_path, report_rows, row_counts)
    except OSError as error:
        print("Error writing report files: {}".format(error), file=sys.stderr)
        return
    print("\nReport exported to '{}' and '{}'.".format(
        output_path.name, html_output_path.name
    ))


if __name__ == "__main__":
    main()
