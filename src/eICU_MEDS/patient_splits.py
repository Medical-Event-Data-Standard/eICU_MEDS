"""Make optional MEDS-Extract external splits with all stays of each patient together."""

import argparse
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path


def write_patient_splits(patient_fp: Path, output_fp: Path) -> None:
    """Group hospital stays by uniquepid without writing the patient linkage to the split file."""
    patients: dict[int, str] = {}
    with gzip.open(patient_fp, "rt", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            stay = (row.get("patienthealthsystemstayid") or "").strip()
            patient = (row.get("uniquepid") or "").strip()
            if not stay.isdecimal() or not patient:
                raise ValueError("Every row needs a numeric patienthealthsystemstayid and a uniquepid")
            if patients.setdefault(int(stay), patient) != patient:
                raise ValueError("A hospital stay has conflicting uniquepid values")
    if not patients:
        raise ValueError("No hospital stays in the patient table")

    splits: dict[str, list[int]] = {"train": [], "tuning": [], "held_out": []}
    for stay_id, patient in sorted(patients.items()):
        # A stable bucket per patient, independent of input order and Python's randomized hash.
        bucket = int.from_bytes(hashlib.sha256(patient.encode()).digest(), "big") % 10
        split = "train" if bucket < 8 else "tuning" if bucket == 8 else "held_out"
        splits[split].append(stay_id)

    # Even without uniquepid this contains credentialed stay ids. Never replace an existing file.
    fd = os.open(output_fp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        json.dump(splits, out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("patient_fp", type=Path, help="Raw patient.csv.gz")
    parser.add_argument("output_fp", type=Path, help="New external splits JSON file in a private directory")
    args = parser.parse_args()
    write_patient_splits(args.patient_fp, args.output_fp)
