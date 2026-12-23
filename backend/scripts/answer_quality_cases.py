
ANSWER_QUALITY_CASES = [
    {
        "question": "Who provides orthodontic treatment?",
        "required_concepts": [
            [
                "dr priya sharma",
            ],
            [
                "orthodontics specialist",
                "specialist in orthodontics",
                "orthodontic specialist",
            ],
        ],
        "forbidden_concepts": [
            [
                "other dentists are orthodontic specialists",
                "all dentists provide orthodontic treatment",
            ],
        ],
    },
    {
        "question": "How early should I arrive before my appointment?",
        "required_concepts": [
            [
                "15 minutes before",
                "15 minutes prior",
                "15 minutes early",
            ],
            [
                "appointment",
                "scheduled appointment",
            ],
        ],
        "forbidden_concepts": [
            [
                "30 minutes before",
                "30 minutes early",
                "must arrive 30 minutes",
            ],
        ],
    },
    {
        "question": "Does the clinic accept dental insurance?",
         "required_concepts": [
    ["accepts dental insurance", "accepts insurance plans", "insurance plans are accepted"],
    ["only after verification", "subject to verification", "after verification"],
     [
    "coverage confirmation",
    "coverage must be verified",
    "verify coverage",
    "coverage verification",
    "for coverage verification",
    "verify the patient's policy is active",
    "whether the patient's policy is active",
    "whether the requested service is covered",
],
    ["before their appointment", "before the appointment", "prior to their appointment"],
],
        "forbidden_concepts": [
            [
                "all insurance providers are accepted",
                "every insurance provider is accepted",
            ],
            [
                "all dental treatments are covered",
                "all treatments are covered by insurance",
            ],
            [
                "insurance acceptance is guaranteed",
                "insurance is always accepted",
            ],
        ],
    },
]
