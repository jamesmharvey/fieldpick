"""Apply the spring-style visual formatting to the fall Analysis tab.

The spring Analysis tab's look was applied by hand in Google Sheets by a league
official; it was never in the publish code. This reproduces it so every publish of
the fall sheet gets the same formatting:

  * frozen header row + the 3 identity columns (Division / Team / Total Games)
  * narrow count columns set up for VERTICAL headers (bottom-aligned, tall row)
  * a slightly thicker border under each division block
  * discrete value-coloring to highlight numbers (cells publish as strings, so the
    rules are TEXT_EQ): week columns 0/1/2 (green/tan/pink flags byes & double-books),
    matchup "Vs" columns 0=gray (never met) and >=2=error red (impossible in fall,
    since opponents are within 1), and per-field games on a green->red heat scale so
    clustering at one field pops.

The trailing "Shared Coach" column (added in analyze_columns) is left plain/wide.

HEADER ROTATION IS MANUAL, BY DESIGN. The Sheets API for this sheet refuses
`textRotation.angle` (any value is silently stored as unrotated — verified via
gspread, raw HTTP, google-auth, and effectiveFormat); the only rotation the API
accepts is `textRotation.vertical:true`, which stacks one character per line. So
the 90-degree header rotation is applied ONCE by hand (select row 1 -> Format ->
Rotation -> Rotate up). This function NEVER writes the header's textRotation, so
that manual rotation is preserved across every re-publish.

Called at the end of analysis.py (after the Analysis tab is published); also runs
standalone (reads columns from analysis.csv) to re-format without re-publishing.
"""

import logging

import pandas as pd

from gsheets import _get_spreadsheet
from inputs import spreadsheet_key as _default_key

logger = logging.getLogger()

# palette lifted from the reference sheet's conditional-format rules
GREEN = {"red": 0.7176471, "green": 0.88235295, "blue": 0.8039216}   # week 0 (bye)
TAN = {"red": 0.9882353, "green": 0.9098039, "blue": 0.69803923}     # week 1 (normal)
PINK = {"red": 0.95686275, "green": 0.78039217, "blue": 0.7647059}   # week 2 (double-book)
ERROR_RED = {"red": 0.91764706, "green": 0.2627451, "blue": 0.20784314}  # Vs >=2 (impossible)
GRAY = {"red": 0.85, "green": 0.85, "blue": 0.85}                    # Vs 0 (never met)

# field-usage heat scale (a team's games at one field): green = well spread,
# red = clustered. One distinct color per count so the distribution reads at a glance.
FIELD_SCALE = {
    "1": {"red": 0.79, "green": 0.90, "blue": 0.79},   # green
    "2": {"red": 0.88, "green": 0.93, "blue": 0.71},   # yellow-green
    "3": {"red": 0.99, "green": 0.95, "blue": 0.70},   # yellow
    "4": {"red": 0.99, "green": 0.85, "blue": 0.65},   # orange
    "5": {"red": 0.96, "green": 0.74, "blue": 0.66},   # salmon
    "6": {"red": 0.92, "green": 0.60, "blue": 0.58},   # red
}


def _text_eq_rule(sid, col_ranges, nrows, value, color, index):
    return {"addConditionalFormatRule": {"index": index, "rule": {
        "ranges": [{"sheetId": sid, "startRowIndex": 1, "endRowIndex": nrows,
                    "startColumnIndex": a, "endColumnIndex": b} for a, b in col_ranges],
        "booleanRule": {"condition": {"type": "TEXT_EQ", "values": [{"userEnteredValue": value}]},
                        "format": {"backgroundColor": color}}}}}


def _span(cols, pred):
    """Contiguous [start, end) column span for the columns matching pred (or None)."""
    idx = [i for i, c in enumerate(cols) if pred(c)]
    return (idx[0], idx[-1] + 1) if idx else None


def format_analysis_tab(aFrame, spreadsheet_key=_default_key):
    cols = [str(c) for c in aFrame.columns]
    ncols = len(cols)
    nrows = len(aFrame) + 1  # + header row

    ss = _get_spreadsheet(spreadsheet_key)
    ws = ss.worksheet("Analysis")
    sid = ws.id

    freeze_cols = (cols.index("Total Games") + 1) if "Total Games" in cols else 3
    tg_idx = cols.index("Total Games") if "Total Games" in cols else 2
    # the count columns run from just after the identity block up to the (text)
    # "Shared Coach" column, which lives LAST so it never shifts the manually
    # rotated skinny headers. Skinny-header + count formatting stops at sc_idx.
    sc_idx = cols.index("Shared Coach") if "Shared Coach" in cols else ncols

    requests = [
        # freeze header row + identity columns
        {"updateSheetProperties": {
            "properties": {"sheetId": sid, "gridProperties": {
                "frozenRowCount": 1, "frozenColumnCount": freeze_cols}},
            "fields": "gridProperties.frozenRowCount,gridProperties.frozenColumnCount"}},
        # center-align the numeric block (data rows), leaving text columns alone
        {"repeatCell": {
            "range": {"sheetId": sid, "startRowIndex": 1, "startColumnIndex": tg_idx, "endColumnIndex": sc_idx},
            "cell": {"userEnteredFormat": {"horizontalAlignment": "CENTER"}},
            "fields": "userEnteredFormat.horizontalAlignment"}},
        # header alignment for the skinny columns: bottom + centered, which suits the
        # vertical column headers. We deliberately DO NOT set textRotation (see the
        # module docstring) so the one-time manual "Rotate up" survives every re-run.
        {"repeatCell": {
            "range": {"sheetId": sid, "startRowIndex": 0, "endRowIndex": 1,
                      "startColumnIndex": 3, "endColumnIndex": sc_idx},
            "cell": {"userEnteredFormat": {
                "verticalAlignment": "BOTTOM", "horizontalAlignment": "CENTER"}},
            "fields": "userEnteredFormat(verticalAlignment,horizontalAlignment)"}},
        # header row tall enough for the rotated labels
        {"updateDimensionProperties": {
            "range": {"sheetId": sid, "dimension": "ROWS", "startIndex": 0, "endIndex": 1},
            "properties": {"pixelSize": 120}, "fields": "pixelSize"}},
    ]

    # column widths: identity wide, count columns narrow, Shared Coach wide
    for a, b, px in [(0, 1, 110), (1, 2, 130), (2, 3, 80), (3, sc_idx, 30), (sc_idx, ncols, 150)]:
        if a >= b or a >= ncols:
            continue
        requests.append({"updateDimensionProperties": {
            "range": {"sheetId": sid, "dimension": "COLUMNS", "startIndex": a, "endIndex": min(b, ncols)},
            "properties": {"pixelSize": px}, "fields": "pixelSize"}})

    # clear existing conditional-format rules so re-runs don't stack them
    meta = ss.fetch_sheet_metadata(params={"fields": "sheets(properties.sheetId,conditionalFormats)"})
    existing = next((len(sh.get("conditionalFormats", []))
                     for sh in meta["sheets"] if sh["properties"]["sheetId"] == sid), 0)
    for _ in range(existing):
        requests.append({"deleteConditionalFormatRule": {"sheetId": sid, "index": 0}})

    # value-coloring to highlight numbers (cells are strings -> TEXT_EQ). Each block
    # targets a distinct column span, so rule order among them doesn't matter.
    week = _span(cols, lambda c: c.startswith("Week "))
    vs = _span(cols, lambda c: c.startswith("Vs "))
    # field-usage span = "Tepper Home"/"Tepper Away" + the per-field columns, up to
    # (but excluding) the trailing Shared Coach text column.
    field_start = cols.index("Tepper Home") if "Tepper Home" in cols else None
    early = cols.index("Early Starts") if "Early Starts" in cols else None

    rules, idx = [], 0
    if week:  # each team should play exactly 1/week: 0 = bye, 1 = normal, 2 = double-booked
        for val, color in (("0", GREEN), ("1", TAN), ("2", PINK)):
            rules.append(_text_eq_rule(sid, [week], nrows, val, color, idx)); idx += 1
    if vs:    # opponent balance is HARD (within 1): 0 = never met (gray, de-emphasized),
        # 1 = met once (plain). Anything >= 2 is impossible in fall -> error red.
        rules.append(_text_eq_rule(sid, [vs], nrows, "0", GRAY, idx)); idx += 1
        for val in ("2", "3", "4"):
            rules.append(_text_eq_rule(sid, [vs], nrows, val, ERROR_RED, idx)); idx += 1
    if field_start is not None:  # field usage: a distinct color per count (heat scale),
        # green (well spread) -> red (clustered). 0 stays plain; >6 clamps to red.
        for n in range(1, 10):
            color = FIELD_SCALE.get(str(n), FIELD_SCALE["6"])
            rules.append(_text_eq_rule(sid, [(field_start, sc_idx)], nrows, str(n), color, idx)); idx += 1
    if early is not None:  # zero early-start games -> red (usually a team whose shared
        # coach is in a division that only plays in the early slots — check Shared Coach)
        rules.append(_text_eq_rule(sid, [(early, early + 1)], nrows, "0", ERROR_RED, idx)); idx += 1
    requests.extend(rules)

    # slightly thicker separator line under the last row of each division block
    divs = list(aFrame["Division"])
    seps = 0
    for i in range(len(divs) - 1):
        if divs[i] != divs[i + 1]:
            requests.append({"updateBorders": {
                "range": {"sheetId": sid, "startRowIndex": i + 1, "endRowIndex": i + 2,
                          "startColumnIndex": 0, "endColumnIndex": ncols},
                "bottom": {"style": "SOLID_MEDIUM", "color": {"red": 0, "green": 0, "blue": 0}}}})
            seps += 1

    ss.batch_update({"requests": requests})
    logger.info("Formatted Analysis tab: frozen 1/%d, cleared %d old rule(s), %d highlight "
                "rule(s), %d division separators (header rotation left untouched)",
                freeze_cols, existing, len(rules), seps)


if __name__ == "__main__":
    logging.basicConfig(format="%(asctime)s %(levelname)s\t%(message)s", level=logging.INFO)
    format_analysis_tab(pd.read_csv("analysis.csv"))
