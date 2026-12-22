import json

import requests

import main

# The instructions also mention /submit. This is the path used in their code example.
SUBMIT_URL = f"{main.BASE_URL}/submit-assessment"


def Submit(results):
    # Deliberately no automatic retry: there are only 3 attempts.
    response = requests.post(
        SUBMIT_URL,
        headers={"x-api-key": main.API_KEY},
        json=results,
        timeout=30,
    )
    print(f"HTTP {response.status_code}")
    print(response.text)


if __name__ == "__main__":
    results = main.CreateResponse(main.GetAllPatients())

    print(json.dumps(results, indent=2))

    #Submit(results) #Un-comment this out