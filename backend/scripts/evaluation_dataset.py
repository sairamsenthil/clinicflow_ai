EVALUATION_CASES = [
    {
        "question": "What are the clinic opening hours?",
        "expected_document": "DOC-01",
        "relevant_chunks": [
            "CHUNK-00003",
            "CHUNK-00072",
        ],
    },
    {
        "question": "How much does a general dental consultation cost?",
        "expected_document": "DOC-02",
        "relevant_chunks": [
            "CHUNK-00007",
            "CHUNK-00074",
        ],
    },
    {
        "question": "What is the cancellation policy?",
        "expected_document": "DOC-03",
        "relevant_chunks": [
            "CHUNK-00012",
            "CHUNK-00013",
            "CHUNK-00014",
            "CHUNK-00015",
            "CHUNK-00016",
            "CHUNK-00017",
        ],
    },
    {
        "question": "Can I get a refund after cancelling my appointment?",
        "expected_document": "DOC-04",
        "relevant_chunks": [
            "CHUNK-00019",
            "CHUNK-00020",
            "CHUNK-00021",
        ],
    },
    {
        "question": "How early should I arrive before my appointment?",
        "expected_document": "DOC-08",
        "relevant_chunks": ["CHUNK-00058"],
    },
    {
    "question": "Which dentist provides orthodontic treatment?",
    "expected_document": "DOC-06",
    "relevant_chunks": ["CHUNK-00039", "CHUNK-00040"],
},
    {
        "question": "Does the clinic accept dental insurance?",
        "expected_document": "DOC-07",
        "relevant_chunks": ["CHUNK-00047"],
    },
    {
    "question": "What should I do during a dental emergency?",
    "expected_document": "DOC-09",
    "relevant_chunks": [
        "CHUNK-00064",
        "CHUNK-00065",
        "CHUNK-00066",
        "CHUNK-00070",
        "CHUNK-00084",
    ],
},
]