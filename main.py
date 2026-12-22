import json
import os
import time

import requests
from models import Patient

BASE_URL = "https://assessment.ksensetech.com/api"
PAGE_SIZE = 10
MAX_PAGES = 100
API_KEY = os.environ["API_KEY"]

def GetPatients(path, params = None, attempts = 5):
    problem = None
    
    for attempt in range(attempts):

        # Sleep on subsequent attempts - skip on first attempt
        if attempt:
            time.sleep(2 ** (attempt - 1))

        #Call API
        try:
            response = requests.get(
                f"{BASE_URL}{path}",
                headers={"x-api-key": API_KEY},
                params=params,
                timeout=10,
            )
        except (
            requests.ConnectionError,
            requests.Timeout,
            requests.exceptions.ChunkedEncodingError,
        ) as error:
            problem = error
            continue

        if response.status_code in (429, 500, 502, 503, 504) and attempt < attempts - 1:
            problem = f"HTTP {response.status_code}"
            continue
        response.raise_for_status()

        try:
            return response.json()
        except (ValueError, RecursionError):
            problem = "response was not valid JSON"
    
    raise RuntimeError(f"Gave up after {attempts} attempts: {problem}")

def GetRecords(payload):
    if isinstance(payload, dict):
        for key in ("data", "patients"):
            if isinstance(payload.get(key), list):
                return payload[key]
    raise ValueError("Unexpected response shape: no patient list.")

def GetTotalPages(payload):
    if not isinstance(payload, dict):
        raise ValueError("Unexpected response shape: not an object.")

    totalPages = None
    pagination = payload.get("pagination")
    if isinstance(pagination, dict):
        totalPages = pagination.get("totalPages")
    else:
        total, perPage = payload.get("total_records"), payload.get("per_page")
        if type(total) is int and type(perPage) is int and total >= 0 and perPage > 0:
            totalPages = (total + perPage - 1) // perPage  # divide, rounding up

    if type(totalPages) is not int or not 0 <= totalPages <= MAX_PAGES:
        raise ValueError("Unexpected response: page count is missing or invalid.")
    return totalPages

def GetAllPatients():
    records = []

    # Fetch first page to get totalPages
    payload = GetPatients("/patients", params={"limit": PAGE_SIZE, "page": 1})

    #Count Total Pages
    totalPages = GetTotalPages(payload)

    for page in range(1, totalPages + 1):
        if page != 1:
            payload = GetPatients("/patients", params={"limit": PAGE_SIZE, "page": page})

        #print(json.dumps(payload, indent=2))
        patients = GetRecords(payload)
        
        if not patients:
            raise ValueError(f"Page {page}: empty, but more records were expected.")
        
        records.extend(patients)

    return [Patient.from_dict(record) for record in records]

def CalculateRiskScores(patients):
    for patient in patients:
        score = 0

        if patient.blood_pressure is not None:
            systolic, diastolic = patient.blood_pressure

            if systolic >= 140 or diastolic >= 90:
                score += 3
            elif (systolic >= 130 and systolic <= 139) or (diastolic >= 80 and diastolic <= 89):
                score += 2
            elif systolic >= 120 and systolic <= 129 and diastolic < 80:
                score += 1
            
        if patient.temperature is not None:
            if patient.temperature >= 101:
                score += 2
            elif patient.temperature >= 99.6:
                score += 1

        if patient.age is not None:
            if patient.age > 65:
                score += 2
            elif patient.age >= 40:
                score += 1

        patient.risk_score = score

def CreateResponse(patients):
    #Put flagged patients in a list
    data_quality_issues = [p.patient_id for p in patients if p.data_issues and p.patient_id]

    #Check for duplicates COMMENTED OUT AS THE REQUIREMENTS NEVER ASKED FOR IT
    #ids = [p.patient_id for p in patients if p.patient_id]
    #duplicates = sorted({i for i in ids if ids.count(i) > 1})
    #data_quality_issues.extend(duplicates)

    CalculateRiskScores(patients)

    return {
        "high_risk_patients": [p.patient_id for p in patients if p.risk_score >= 4 and p.patient_id],
        "fever_patients": [p.patient_id for p in patients if p.temperature and p.temperature >= 99.6 and p.patient_id],
        "data_quality_issues": list(dict.fromkeys(data_quality_issues))  # removes duplicates, keeps order
    }

if __name__ == "__main__":
    patients = GetAllPatients()
    response = CreateResponse(patients)
    #print(json.dumps(response, indent=2))
