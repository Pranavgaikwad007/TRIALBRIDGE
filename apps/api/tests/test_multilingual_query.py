from app.services.multilingual_query import understand_query


def test_hindi_and_marathi_retrieval_preserve_source():
    for phrase in ("शुगर की बीमारी के लिए", "मधुमेहाचा अभ्यास आहे"):
        result = understand_query(phrase)
        assert result.original_query == phrase
        assert "diabetes" in result.retrieval_query
        assert result.candidates[0].original in phrase


def test_mixed_and_transliterated_queries():
    result = understand_query("मधुमेह trials")
    assert result.detected_language == "mixed"
    assert "diabetes" in result.retrieval_query
    assert "diabetes" in understand_query("sugar ki bimari trials").retrieval_query


def test_negation_and_numbers_are_preserved():
    query = "मधुमेह नाही HbA1c 7% पेक्षा कमी"
    result = understand_query(query)
    assert result.retrieval_query == query
    assert result.detected_language == "mixed"


def test_unknown_and_english_fallback():
    assert understand_query("ব্যথা").detected_language == "unknown"
    assert understand_query("heart-related disease").retrieval_query == "heart-related disease"
