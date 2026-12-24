
import csv
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "dataset"


def load_json(filename):
    with open(DATA / filename, encoding="utf-8") as f:
        return json.load(f)


def load_csv(filename):
    with open(DATA / filename, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def normalize(csv_value, json_value):
    """Convert CSV strings into the corresponding JSON data types."""

    if isinstance(json_value, bool):
        return csv_value.strip().lower() in ("true", "1", "yes")

    if isinstance(json_value, int) and not isinstance(json_value, bool):
        return int(csv_value)

    if isinstance(json_value, float):
        return float(csv_value)

    if isinstance(json_value, list):
        if not csv_value.strip():
            return []
        return [item.strip() for item in csv_value.split(";")]

    return csv_value


def compare_files(json_file, csv_file, id_field):
    json_records = load_json(json_file)
    csv_records = load_csv(csv_file)

    print(f"\n========== {json_file} vs {csv_file} ==========")
    print("JSON records:", len(json_records))
    print("CSV records:", len(csv_records))

    json_by_id = {r[id_field]: r for r in json_records}
    csv_by_id = {r[id_field]: r for r in csv_records}

    json_ids = set(json_by_id)
    csv_ids = set(csv_by_id)

    print("Missing from CSV:", len(json_ids - csv_ids))
    print("Extra in CSV:", len(csv_ids - json_ids))

    mismatches = []

    for record_id in sorted(json_ids & csv_ids):
        json_record = json_by_id[record_id]
        csv_record = csv_by_id[record_id]

        if set(json_record) != set(csv_record):
            mismatches.append(
                (record_id, "FIELD NAMES", set(json_record), set(csv_record))
            )
            continue

        for field, json_value in json_record.items():
            try:
                csv_value = normalize(csv_record[field], json_value)
            except (ValueError, TypeError):
                mismatches.append(
                    (record_id, field, json_value, csv_record[field])
                )
                continue

            if csv_value != json_value:
                mismatches.append(
                    (record_id, field, json_value, csv_value)
                )

    print("Field mismatches:", len(mismatches))

    for mismatch in mismatches[:10]:
        print("Mismatch:", mismatch)

    if not mismatches and json_ids == csv_ids:
        print("RESULT: MATCH")

    return not mismatches and json_ids == csv_ids


restaurants_match = compare_files(
    "restaurants.json", "restaurants.csv", "id"
)

dishes_match = compare_files(
    "dishes.json", "dishes.csv", "id"
)

print("\n========== FINAL RESULT ==========")

if restaurants_match and dishes_match:
    print("Both CSV files match their JSON counterparts.")
else:
    print("Differences detected. Review the mismatches.")
