from oauth2client.service_account import ServiceAccountCredentials
import gspread
from gspread.exceptions import APIError, WorksheetNotFound
import logging
import time

logger = logging.getLogger()

# Publish target lives in the season config (inputs.py) — new sheet per season.
from inputs import spreadsheet_key  # noqa: E402

_LAST_PUBLISH_AT = 0.0
_DEFAULT_COOLDOWN_SECONDS = 5

# Cached credentials and spreadsheet object (created once, reused across calls)
_credentials = None
_spreadsheet_cache = {}


def _get_credentials():
    global _credentials
    if _credentials is None:
        scope = ["https://www.googleapis.com/auth/spreadsheets"]
        _credentials = ServiceAccountCredentials.from_json_keyfile_name("secret.json", scope)
    return _credentials


def _get_spreadsheet(spreadsheet_key):
    if not spreadsheet_key:
        raise ValueError('Set FIELDPICK_SPREADSHEET_ID before publishing')
    if spreadsheet_key not in _spreadsheet_cache:
        credentials = _get_credentials()
        gc = gspread.authorize(credentials)
        _spreadsheet_cache[spreadsheet_key] = gc.open_by_key(spreadsheet_key)
    return _spreadsheet_cache[spreadsheet_key]


def _maybe_sleep(cooldown_seconds):
    global _LAST_PUBLISH_AT
    now = time.monotonic()
    elapsed = now - _LAST_PUBLISH_AT
    if elapsed < cooldown_seconds:
        time.sleep(cooldown_seconds - elapsed)
    _LAST_PUBLISH_AT = time.monotonic()


def _is_rate_limit_error(exc):
    message = str(exc)
    return "RESOURCE_EXHAUSTED" in message or "RATE_LIMIT_EXCEEDED" in message or " 429" in message


def _worksheet_dimensions(df, row_names=True, col_names=True):
    rows = len(df.index) + (1 if col_names else 0)
    cols = len(df.columns) + (1 if row_names else 0)
    return max(rows, 1), max(cols, 1)


def _ensure_worksheet(spreadsheet_key, worksheet_name, rows, cols):
    spreadsheet = _get_spreadsheet(spreadsheet_key)
    try:
        worksheet = spreadsheet.worksheet(worksheet_name)
    except WorksheetNotFound:
        worksheet = spreadsheet.add_worksheet(worksheet_name, rows=rows, cols=cols)
        return worksheet
    if worksheet.row_count < rows or worksheet.col_count < cols:
        worksheet.resize(rows=rows, cols=cols)
    return worksheet


def _df_to_rows(df, row_names=True, col_names=True):
    """Convert a DataFrame to a list of lists for gspread batch update."""
    rows = []
    if col_names:
        header = []
        if row_names:
            header.append(df.index.name if df.index.name else "")
        header.extend(str(c) for c in df.columns)
        rows.append(header)
    for idx in df.index:
        row = []
        if row_names:
            row.append(str(idx))
        row.extend(str(v) for v in df.loc[idx])
        rows.append(row)
    return rows


def publish_df_to_gsheet(
    df,
    spreadsheet_key=spreadsheet_key,
    worksheet_name="Full Schedule",
    cooldown_seconds=_DEFAULT_COOLDOWN_SECONDS,
    max_retries=5,
    clean=False,
    row_names=True,
):
    """Publish a dataframe to a Google Sheet using gspread directly.

    row_names=False omits the DataFrame index column (used for the Analysis tab,
    whose index is a meaningless 0..N row counter — spring's tab had Division in
    column A, not an index)."""

    logger.info(
        f"Publishing dataframe to Google Sheet {worksheet_name} - https://docs.google.com/spreadsheets/d/{spreadsheet_key}"
    )
    rows, cols = _worksheet_dimensions(df, row_names=row_names, col_names=True)
    wks = _ensure_worksheet(spreadsheet_key, worksheet_name, rows=rows, cols=cols)

    data = _df_to_rows(df, row_names=row_names, col_names=True)

    for attempt in range(1, max_retries + 1):
        _maybe_sleep(cooldown_seconds)
        try:
            wks.update(values=data, range_name="A1")
            if clean:
                # Trim leftovers from a previous, larger publish only AFTER the
                # new data is in place: a failure between the two calls leaves
                # stale rows below, never a blank tab (clear-then-update did).
                wks.resize(rows=rows, cols=cols)
            return
        except APIError as exc:
            if not _is_rate_limit_error(exc) or attempt == max_retries:
                raise
            backoff = cooldown_seconds * (2 ** (attempt - 1))
            logger.warning("Rate limit hit publishing %s; retrying in %ss", worksheet_name, backoff)
            time.sleep(backoff)
