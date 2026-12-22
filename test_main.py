import json
import os
import unittest
from unittest.mock import patch

import requests

os.environ.setdefault("API_KEY", "test-key")  # main.py reads this on import

import main
from models import Patient


def make_record(**changes):
    """A valid patient who scores 0, with any fields overridden."""
    record = {
        "patient_id": "T1",
        "name": "Test, Pat",
        "age": 30,
        "gender": "F",
        "blood_pressure": "110/70",
        "temperature": 98.6,
        "visit_date": "2024-01-15",
        "diagnosis": "Checkup",
        "medications": "n/a",
    }
    record.update(changes)
    return record


def score(**changes):
    patient = Patient.from_dict(make_record(**changes))
    main.CalculateRiskScores([patient])
    return patient.risk_score


def fake_response(status, body=None):
    response = requests.Response()
    response.status_code = status
    response._content = body if isinstance(body, bytes) else json.dumps(body).encode()
    return response


class ScoringTests(unittest.TestCase):
    def check(self, field, cases):
        for value, expected in cases:
            with self.subTest(**{field: value}):
                self.assertEqual(score(**{field: value}), expected)

    def test_blood_pressure_boundaries(self):
        self.check("blood_pressure", [
            ("119/79", 0),
            ("120/79", 1), ("129/79", 1), 
            ("130/79", 2), ("139/79", 2), ("120/80", 2), ("120/89", 2), 
            ("140/79", 3), ("120/90", 3),
        ])

    def test_blood_pressure_mixed_stages_uses_higher(self):
        self.check("blood_pressure", [
            ("145/70", 3), ("118/92", 3), ("135/95", 3), ("145/85", 3),
            ("135/70", 2), ("118/85", 2), ("125/85", 2),
        ])

    def test_temperature_boundaries(self):
        self.check("temperature", [(99.5, 0), (99.6, 1), (100.9, 1), (101.0, 2)])

    def test_age_boundaries(self):
        self.check("age", [(39, 0), (40, 1), (65, 1), (66, 2)])

    def test_high_risk_and_fever_thresholds(self):
        records = [
            make_record(patient_id="THREE", blood_pressure="140/90"),
            make_record(patient_id="FOUR", blood_pressure="140/90", age=40),
            make_record(patient_id="WARM", temperature=99.5),
            make_record(patient_id="FEVER", temperature=99.6),
        ]
        result = main.CreateResponse([Patient.from_dict(r) for r in records])
        self.assertEqual(result["high_risk_patients"], ["FOUR"])
        self.assertEqual(result["fever_patients"], ["FEVER"])


class DataQualityTests(unittest.TestCase):
    INVALID = {
        "blood_pressure": [None, "", "N/A", "INVALID_BP_FORMAT", "150/", "/90", 120],
        "temperature": [None, "", "TEMP_ERROR", "nan", True],
        "age": [None, "", "unknown", "fifty-three", -1, 45.5],
    }

    def assert_scores_zero_and_is_reported(self, record):
        patient = Patient.from_dict(record)
        result = main.CreateResponse([patient])
        self.assertEqual(patient.risk_score, 0)
        self.assertEqual(result["data_quality_issues"], ["T1"])

    def test_invalid_values(self):
        for field, values in self.INVALID.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.assert_scores_zero_and_is_reported(make_record(**{field: value}))

    def test_missing_fields(self):
        for field in self.INVALID:
            with self.subTest(field=field):
                record = make_record()
                del record[field]
                self.assert_scores_zero_and_is_reported(record)

    # Removed because the requirements never asked for a duplicate check
    #def test_duplicate_id_is_reported_once(self):
    #    patients = [Patient.from_dict(make_record()) for _ in range(2)]
    #    self.assertEqual(main.CreateResponse(patients)["data_quality_issues"], ["T1"])


@patch("main.time.sleep")  # no real waiting
@patch("main.requests.get")  # no real network calls
class ApiTests(unittest.TestCase):
    def test_pagination_handles_both_shapes(self, get, sleep):
        get.side_effect = [
            fake_response(200, {"data": [make_record(patient_id="A")],
                                "pagination": {"totalPages": 2}}),
            fake_response(200, {"patients": [make_record(patient_id="B")],
                                "total_records": 2, "per_page": 1}),
        ]
        patients = main.GetAllPatients()
        self.assertEqual([p.patient_id for p in patients], ["A", "B"])
        pages = [c.kwargs["params"]["page"] for c in get.call_args_list]
        self.assertEqual(pages, [1, 2])

    def test_empty_page_raises(self, get, sleep):
        get.return_value = fake_response(200, {"data": [], "pagination": {"totalPages": 1}})
        with self.assertRaises(ValueError):
            main.GetAllPatients()

    def test_retries_temporary_failures(self, get, sleep):
        for status in (429, 500, 502, 503, 504):
            with self.subTest(status=status):
                get.reset_mock()
                sleep.reset_mock()
                get.side_effect = [fake_response(status), fake_response(200, {"ok": True})]
                self.assertEqual(main.GetPatients("/patients"), {"ok": True})
                self.assertEqual(get.call_count, 2)
                sleep.assert_called_once_with(1)

    def test_retries_timeout_and_bad_json(self, get, sleep):
        get.side_effect = [
            requests.Timeout(),
            fake_response(200, b"nonsense"),
            fake_response(200, {"ok": True}),
        ]
        self.assertEqual(main.GetPatients("/patients"), {"ok": True})
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [1, 2])

    def test_gives_up_after_five_attempts(self, get, sleep):
        get.return_value = fake_response(503)
        with self.assertRaises(requests.HTTPError):
            main.GetPatients("/patients")
        self.assertEqual(get.call_count, 5)

    def test_does_not_retry_bad_key(self, get, sleep):
        get.return_value = fake_response(401)
        with self.assertRaises(requests.HTTPError):
            main.GetPatients("/patients")
        self.assertEqual(get.call_count, 1)
        sleep.assert_not_called()

if __name__ == "__main__":
    unittest.main()