"""Original, synthetic policy examples used by the demo and tests."""

CASES = {
    "supported": {
        "reference": "Employees may request up to five days of paid volunteer leave each calendar year. Requests must be submitted to a manager at least ten days before the leave.",
        "answer": "Staff can ask for as many as five days of paid volunteer leave per calendar year. Requests must go to a manager at least ten days before leave.",
        "expected": ["SUPPORTED", "SUPPORTED"],
    },
    "unsupported": {
        "reference": "Employees may request up to five days of paid volunteer leave each calendar year. Requests must be submitted to a manager at least ten days before the leave.",
        "answer": "Employees receive ten paid sick days each year. The company reimburses travel costs for volunteer events.",
        "expected": ["UNSUPPORTED", "UNSUPPORTED"],
    },
    "mixed": {
        "reference": "Employees may request up to five days of paid volunteer leave each calendar year. Requests must be submitted to a manager at least ten days before the leave.",
        "answer": "Employees may request five days of paid volunteer leave each year. Requests may be submitted one day before leave.",
        "expected": ["SUPPORTED", "CONTRADICTED"],
    },
}
