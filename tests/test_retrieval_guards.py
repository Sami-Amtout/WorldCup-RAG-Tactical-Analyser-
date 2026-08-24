from src.llm.prompt_builder import build_prompt
from src.retrieval.retriever import build_metadata_filter


def test_final_question_is_constrained_to_2018_final() -> None:
    question = (
        "what tactics did france use in the final against croatia "
        "in the 2018 world cup"
    )

    assert build_metadata_filter(question) == {
        "$and": [{"year": "2018"}, {"stage": "final"}]
    }


def test_semifinal_is_not_misread_as_final() -> None:
    assert build_metadata_filter("France in the 2018 semifinal") == {
        "$and": [{"year": "2018"}, {"stage": "semifinal"}]
    }


def test_prompt_does_not_fall_back_to_weak_evidence() -> None:
    results = {
        "documents": [["France lost an unrelated match."]],
        "metadatas": [[{"year": "2018", "stage": "semifinal"}]],
        "distances": [[0.9]],
    }

    prompt = build_prompt("What happened in the final?", results)

    assert "France lost an unrelated match." not in prompt
    assert "No retrieved chunk passed the relevance threshold." in prompt


def test_prompt_exposes_authoritative_match_metadata() -> None:
    results = {
        "documents": [["France started in a 4-4-2."]],
        "metadatas": [[{
            "document_id": "2018_final_france_vs_croatia",
            "year": "2018",
            "stage": "final",
            "section_heading": "4. France Tactical Profile",
            "team_a": "France",
            "team_b": "Croatia",
            "score": "4-2",
        }]],
        "distances": [[0.2]],
    }

    prompt = build_prompt("What tactics did France use?", results)

    assert "2018_final_france_vs_croatia" in prompt
    assert "4. France Tactical Profile" in prompt
    assert "Score (Team A-Team B):\n4-2" in prompt
