from riskagent_agenticrag.rag.source_definitions import definition_candidate


def test_only_unique_authorized_definition_is_offered():
    class Registry:
        readers = {"a", "b"}

        def resolve(self, doc, reader):
            if doc not in self.readers or reader != "agentic":
                raise PermissionError
            return dict(
                document_id=doc,
                document_version=7,
                content_hash="v",
                publisher="example",
                effective_from="2024-12-01",
                blocks=[
                    {"text": "Interest rate changes may affect prices.", "line": 1},
                    {"text": "An interest rate is sometimes fixed.", "line": 2},
                    {"text": "Interest rate means an agreed rate.", "line": 5},
                ],
            )

    registry = Registry()

    def lookup(names):
        return definition_candidate("What is interest rate?", names, registry, "agentic")

    assert lookup(["a", "b"]) is None
    result = lookup(["a", "a", "missing"])
    assert result.metadata["start_line"] == 5 and result.metadata["document_version"] == 7
    registry.readers.remove("a")
    assert lookup(["a"]) is None
    assert definition_candidate("What is interest rate?", ["b"], registry, "other") is None
