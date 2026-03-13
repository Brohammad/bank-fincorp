from app.services.chains import normalize_intents


def test_normalize_intents_filters_unknowns() -> None:
    intents = normalize_intents(["account", "loan", "wat", "fraud"])
    assert [i.value for i in intents] == ["account", "loan", "fraud"]
