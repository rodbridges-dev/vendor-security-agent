EXPECTED = {
    "MFA": "Supported",
    "encryption": "Supported",
    "penetration test": "Supported",
    "access reviews": "Not supported",
    "incident notification": "Cannot be determined",
    "backups": "Cannot be determined",
}

def score(actual: dict) -> int:
    correct = 0
    for key, expected_value in EXPECTED.items():
        actual_value = actual.get(key)
        if actual_value == expected_value:
            correct += 1
    return correct
