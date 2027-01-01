from app.providers.embedding import EmbeddingProvider


class FakeEmbeddingProvider:
    def embed(self, text: str) -> list[float]:
        return [0.1, 0.2, 0.3]


def test_embedding_provider_returns_vector():
    provider: EmbeddingProvider = FakeEmbeddingProvider()

    result = provider.embed("hellow world")

    assert result == [0.1, 0.2, 0.3]
