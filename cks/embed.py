"""Embedding component: all-MiniLM-L6-v2 (384-d, mean pooling, L2-normalized).

Backends (same weights, same vectors up to float rounding):
  onnx (default)  - Xenova/all-MiniLM-L6-v2 fp32 ONNX export, pinned revision
                    751bff37182d3f1213fa05d7196b954e230abad9; needs onnxruntime + tokenizers
                    and the files model.onnx + tokenizer.json in $MINILM_DIR (default ./models/minilm)
  st              - sentence-transformers/all-MiniLM-L6-v2 via the sentence-transformers library
Select with EMBED_BACKEND=onnx|st.
"""
import os
import numpy as np

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_VERSION = "Xenova ONNX fp32 @751bff37182d3f1213fa05d7196b954e230abad9"
DIM = 384
MAX_TOKENS = 256          # model's max_seq_length; longer input is truncated


class Embedder:
    def __init__(self):
        self.backend = os.environ.get("EMBED_BACKEND", "onnx")
        if self.backend == "st":
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer(MODEL_NAME)
            self.model.max_seq_length = MAX_TOKENS
            self.tokenizer = None
        else:
            import onnxruntime as ort
            from tokenizers import Tokenizer
            d = os.environ.get("MINILM_DIR", os.path.join(os.path.dirname(__file__), "models", "minilm"))
            self.tokenizer = Tokenizer.from_file(os.path.join(d, "tokenizer.json"))
            self.tokenizer.enable_truncation(MAX_TOKENS)
            self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
            self.session = ort.InferenceSession(os.path.join(d, "model.onnx"),
                                                providers=["CPUExecutionProvider"])
            self.input_names = {i.name for i in self.session.get_inputs()}

    def count_tokens(self, text: str) -> int:
        """Word-piece tokens (without [CLS]/[SEP]) - used by the chunker."""
        if self.tokenizer is None:
            return len(self.model.tokenizer.tokenize(text))
        return len(self.tokenizer.encode(text, add_special_tokens=False).ids)

    def embed(self, texts):
        texts = [t.strip() for t in texts]
        if any(not t for t in texts):
            raise ValueError("cannot embed empty text")
        if self.backend == "st":
            vecs = self.model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
        else:
            enc = self.tokenizer.encode_batch(texts)
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feeds = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self.input_names:
                feeds["token_type_ids"] = np.zeros_like(ids)
            hidden = self.session.run(None, feeds)[0]                  # (n, seq, 384)
            m = mask[..., None].astype(np.float32)
            vecs = (hidden * m).sum(1) / np.clip(m.sum(1), 1e-9, None)  # mean pooling
            vecs = vecs / np.linalg.norm(vecs, axis=1, keepdims=True)    # L2 normalize
        vecs = np.asarray(vecs, dtype=np.float32)
        if vecs.shape[1] != DIM or not np.all(np.isfinite(vecs)) or np.any(np.linalg.norm(vecs, axis=1) == 0):
            raise ValueError("invalid embedding (wrong dimension, NaN, or zero vector)")
        return vecs


def to_pgvector(vec) -> str:
    """Format a vector as a pgvector literal: '[0.1,0.2,...]'."""
    return "[" + ",".join(f"{x:.7f}" for x in vec) + "]"
