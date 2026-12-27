"""Only synthetic stay and patient identifiers are used here."""

import gzip
import json

import pytest

from eICU_MEDS.patient_splits import write_patient_splits


def patient_table(tmp_path, rows):
    source = tmp_path / "patient.csv.gz"
    with gzip.open(source, "wt", encoding="utf-8") as f:
        f.write("patienthealthsystemstayid,uniquepid\n")
        f.writelines(row + "\n" for row in rows)
    return source


def test_patient_splits(tmp_path):
    rows = ["5,synthetic-0", "2,synthetic-3", "1,synthetic-0", "4,synthetic-5", "5,synthetic-0"]
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    write_patient_splits(patient_table(tmp_path, rows), first)
    write_patient_splits(patient_table(tmp_path, reversed(rows)), second)

    assert first.read_bytes() == second.read_bytes()
    assert json.loads(first.read_bytes()) == {"train": [1, 5], "tuning": [4], "held_out": [2]}
    with pytest.raises(FileExistsError):
        write_patient_splits(tmp_path / "patient.csv.gz", first)


@pytest.mark.parametrize(
    "rows",
    [
        [],
        ["1,"],
        ["1,   "],
        [",synthetic-3"],
        ["malformed,synthetic-5"],
        ["1,synthetic-0", "1,synthetic-1"],  # same bucket, different patients
    ],
)
def test_invalid_linkage(tmp_path, rows):
    output = tmp_path / "splits.json"
    with pytest.raises(ValueError) as error:
        write_patient_splits(patient_table(tmp_path, rows), output)
    assert "synthetic" not in str(error.value)
    assert not output.exists()
