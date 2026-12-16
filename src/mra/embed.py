"""The embedding model: turns a text into a list of numbers that stands for its meaning."""

NAME = "BAAI/bge-m3"  # reads French and English, MIT licence
REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # pinned: vectors from two versions cannot be compared
LONGEST = 2048  # tokens. Every passage fits; see docs/design.md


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
        longest = max(len(t) for t in texts)
        batch = max(2, min(32, 48_000 // longest))  # long texts need smaller batches to fit in 6 GB
        return self.model.encode(texts, batch_size=batch, normalize_embeddings=True, show_progress_bar=False).tolist()

    def question(self, text: str):
        return self.model.encode(text, normalize_embeddings=True).tolist()
