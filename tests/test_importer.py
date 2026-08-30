import io
import os
import tempfile
from pathlib import Path

import pytest

os.environ["DATABASE_PATH"] = tempfile.mktemp(suffix=".db")

from database.db import init_db
from services import transaction_service


@pytest.fixture(autouse=True)
def fresh_db():
    os.environ["DATABASE_PATH"] = tempfile.mktemp(suffix=".db")
    init_db()
    yield


def test_categorize_keyword_match():
    assert transaction_service.categorize("Uber ride to office") == "Transportation"
    assert transaction_service.categorize("Netflix monthly subscription") == "Entertainment"
    assert transaction_service.categorize("Completely unknown merchant xyz") == "Other"


def test_normalize_amount_variants():
    assert transaction_service._normalize_amount("1,200") == 1200.0
    assert transaction_service._normalize_amount("₹500") == 500.0
    assert transaction_service._normalize_amount("(300)") == -300.0
    assert transaction_service._normalize_amount("not a number") == 0.0


def test_parse_date_variants():
    assert transaction_service._parse_date("2026-06-01") == "2026-06-01"
    assert transaction_service._parse_date("01-06-2026") == "2026-06-01"
    assert transaction_service._parse_date("06/01/2026") == "2026-06-01"


def test_validate_csv_columns_missing():
    import pandas as pd
    df = pd.DataFrame({"date": ["2026-01-01"], "amount": [100]})
    missing = transaction_service.validate_csv_columns(df)
    assert "description" in missing


def test_import_csv_end_to_end():
    csv_content = (
        "date,description,amount,type\n"
        "2026-06-01,Salary,65000,income\n"
        "2026-06-02,Uber Ride,220,expense\n"
        "2026-06-03,Netflix,499,expense\n"
    )
    result = transaction_service.import_csv(io.StringIO(csv_content))
    assert result["imported"] == 3
    assert result["invalid"] == 0

    df = transaction_service.get_all_transactions()
    assert len(df) == 3
    uber_row = df[df["description"] == "Uber Ride"].iloc[0]
    assert uber_row["category"] == "Transportation"


def test_import_csv_missing_required_column_raises():
    csv_content = "date,amount\n2026-06-01,100\n"
    with pytest.raises(ValueError):
        transaction_service.import_csv(io.StringIO(csv_content))


def test_import_csv_deduplicates_within_file():
    csv_content = (
        "date,description,amount,type\n"
        "2026-06-01,Coffee,100,expense\n"
        "2026-06-01,Coffee,100,expense\n"
    )
    result = transaction_service.import_csv(io.StringIO(csv_content))
    assert result["imported"] == 1
    assert result["duplicates_in_file"] == 1


def test_import_csv_skips_duplicates_already_in_db():
    csv_content = "date,description,amount,type\n2026-06-01,Coffee,100,expense\n"
    first = transaction_service.import_csv(io.StringIO(csv_content))
    assert first["imported"] == 1

    second = transaction_service.import_csv(io.StringIO(csv_content))
    assert second["imported"] == 0
    assert second["duplicates_in_db"] == 1
