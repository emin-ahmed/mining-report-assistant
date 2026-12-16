"""The embedding model: turns a text into a list of numbers that stands for its meaning."""

NAME = "BAAI/bge-m3"  # reads French and English, MIT licence
REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # pinned: vectors from two versions cannot be compared
LONGEST = 2560  # tokens. The longest of the 24,893 cards has 2,387. The model itself allows 8,192


def check_lengths(texts: list[str], lengths: list[int]) -> None:
    """The model cuts a long text without a warning, and the end of a table would become unsearchable."""
    for text, length in zip(texts, lengths):
        if length > LONGEST:
            raise ValueError(f"{length} tokens is over the limit of {LONGEST}: {text[:200]}")


class Embedder:
    size = 1024

    def __init__(self):
        import torch
        from sentence_transformers import SentenceTransformer
        gpu = torch.cuda.is_available()
        self.model = SentenceTransformer(NAME, revision=REVISION, device="cuda" if gpu else "cpu",
                                         model_kwargs={"dtype": torch.float16} if gpu else {})
        self.model.max_seq_length = LONGEST

    def passages(self, texts: list[str]):
        check_lengths(texts, [len(ids) for ids in self.model.tokenizer(texts, truncation=False)["input_ids"]])
        longest = max(len(t) for t in texts)
        batch = max(2, min(32, 48_000 // longest))  # long texts need smaller batches to fit in 6 GB
        return self.model.encode(texts, batch_size=batch, normalize_embeddings=True, show_progress_bar=False).tolist()

    def question(self, text: str):
        return self.model.encode(text, normalize_embeddings=True).tolist()
