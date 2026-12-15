from src.compliance import find_missing_tags, evaluate_resources


def test_all_present():
    assert find_missing_tags({"tags": {"Owner": "sam", "Environment": "dev"}}) == []


def test_missing_empty_and_whitespace():
    assert find_missing_tags({"tags": {"Owner": "", "Environment": "   "}}) == ["Owner", "Environment"]


def test_case_sensitive():
    assert find_missing_tags({"tags": {"owner": "sam", "Environment": "dev"}}) == ["Owner"]


def test_custom_required_tags():
    assert find_missing_tags({"tags": {"Owner": "sam"}}, ["Owner", "CostCenter"]) == ["CostCenter"]


def test_evaluate_non_compliant():
    out = evaluate_resources([{"id": "i-1", "tags": {}}])
    assert out[0]["compliance"] == "non_compliant"
    assert out[0]["missing_tags"] == ["Owner", "Environment"]


def test_evaluate_unknown_when_tags_unreadable():
    out = evaluate_resources([{"id": "b-1", "tags": {}, "tag_status": "error:AccessDenied"}])
    assert out[0]["compliance"] == "unknown"
