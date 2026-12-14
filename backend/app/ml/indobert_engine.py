"""Singleton IndoBERT Financial NLU Engine (Intent + Category + Entities + Local Semantic Embeddings)."""

from __future__ import annotations

import logging
import os
os.environ.setdefault("TORCHINDUCTOR_CACHE_DIR", "D:/tmp/torchinductor")
os.environ.setdefault("HF_HOME", "D:/tmp/hf-cache")
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn.functional as F
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from .entity_extractor import ExtractedEntities, IndonesianEntityExtractor
from .taxonomy import CATEGORY_LABELS, INTENT_LABELS, get_budget_type

logger = logging.getLogger(__name__)


@dataclass
class NLUResult:
    text: str
    intent: str
    intent_confidence: float
    top_intents: List[Dict[str, Any]]
    category: Optional[str]
    category_confidence: float
    budget_type: Optional[str]
    entities: Dict[str, Any]
    model_source: str
    latency_ms: float

    @property
    def allocation_bucket(self) -> Optional[str]:
        return self.budget_type

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class IndoBERTFinancialEngine:
    """
    Singleton local NLU engine powered by fine-tuned indobenchmark/indobert-base-p1.
    Loaded once at application startup; supports GPU FP16 or CPU inference + semantic embeddings.
    """

    _instance: Optional["IndoBERTFinancialEngine"] = None

    def __init__(self, model_dir: Optional[str] = None):
        default_dir = Path(__file__).resolve().parents[2] / "models" / "indobert-financial-v2"
        self.model_dir = Path(model_dir or os.getenv("INDOBERT_MODEL_DIR", str(default_dir)))
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.extractor = IndonesianEntityExtractor()

        self.intent_tokenizer = None
        self.intent_model = None
        self.category_tokenizer = None
        self.category_model = None
        self.models_loaded = False
        self._load_models()

    @classmethod
    def get_instance(cls, model_dir: Optional[str] = None) -> "IndoBERTFinancialEngine":
        if cls._instance is None:
            cls._instance = cls(model_dir=model_dir)
        return cls._instance

    def _load_models(self) -> None:
        intent_dir = self.model_dir / "intent_classifier"
        category_dir = self.model_dir / "category_classifier"

        if not intent_dir.exists() or not category_dir.exists():
            logger.warning("IndoBERT v2 fine-tuned weights not found at %s", self.model_dir)
            self.models_loaded = False
            return

        t0 = time.perf_counter()
        self.intent_tokenizer = AutoTokenizer.from_pretrained(str(intent_dir))
        self.intent_model = AutoModelForSequenceClassification.from_pretrained(str(intent_dir))
        self.intent_model.to(self.device).eval()

        self.category_tokenizer = AutoTokenizer.from_pretrained(str(category_dir))
        self.category_model = AutoModelForSequenceClassification.from_pretrained(str(category_dir))
        self.category_model.to(self.device).eval()

        if self.device.type == "cuda":
            self.intent_model.half()
            self.category_model.half()

        self.models_loaded = True
        elapsed = (time.perf_counter() - t0) * 1000
        logger.info("Loaded IndoBERT v2 NLU models on %s in %.1f ms", self.device, elapsed)

    @torch.inference_mode()
    def _classify(
        self,
        text: str,
        tokenizer,
        model,
        fallback_labels: List[str],
        top_k: int = 3,
    ) -> Tuple[str, float, List[Dict[str, Any]]]:
        inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=96).to(self.device)
        outputs = model(**inputs)
        probs = F.softmax(outputs.logits.float(), dim=-1)[0]
        top_probs, top_indices = torch.topk(probs, k=min(top_k, probs.shape[-1]))

        id2label = getattr(model.config, "id2label", None) or {i: l for i, l in enumerate(fallback_labels)}
        top_items = []
        for p, idx in zip(top_probs.tolist(), top_indices.tolist()):
            lbl = id2label.get(idx, id2label.get(str(idx), fallback_labels[idx]))
            top_items.append({"label": lbl, "confidence": round(float(p), 4)})

        return top_items[0]["label"], top_items[0]["confidence"], top_items

    def analyze(self, text: str) -> NLUResult:
        t0 = time.perf_counter()
        entities: ExtractedEntities = self.extractor.extract(text)

        if not self.models_loaded:
            latency_ms = round((time.perf_counter() - t0) * 1000, 2)
            return NLUResult(
                text=text,
                intent="chitchat",
                intent_confidence=0.0,
                top_intents=[],
                category=None,
                category_confidence=0.0,
                budget_type=None,
                entities=entities.to_dict(),
                model_source="unloaded",
                latency_ms=latency_ms,
            )

        intent, intent_conf, top_intents = self._classify(
            text, self.intent_tokenizer, self.intent_model, INTENT_LABELS, top_k=3
        )

        category: Optional[str] = None
        category_conf = 0.0
        budget_type: Optional[str] = None

        if intent in ("record_income", "record_expense", "create_goal"):
            category, category_conf, _ = self._classify(
                text, self.category_tokenizer, self.category_model, CATEGORY_LABELS, top_k=3
            )
            budget_type = get_budget_type(category)

        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        return NLUResult(
            text=text,
            intent=intent,
            intent_confidence=intent_conf,
            top_intents=top_intents,
            category=category,
            category_confidence=category_conf,
            budget_type=budget_type,
            entities=entities.to_dict(),
            model_source=f"indobert-base-p1-v2 ({self.device.type})",
            latency_ms=latency_ms,
        )

    @torch.inference_mode()
    def embed(self, texts: List[str]) -> np.ndarray:
        """Return L2-normalized mean-pooled IndoBERT embeddings for local semantic search."""
        if not self.models_loaded or not texts:
            return np.zeros((len(texts), 768), dtype=np.float32)

        inputs = self.intent_tokenizer(
            texts,
            padding=True,
            truncation=True,
            max_length=96,
            return_tensors="pt",
        ).to(self.device)

        base_encoder = getattr(self.intent_model, "bert", None) or getattr(self.intent_model, "base_model")
        outputs = base_encoder(**inputs)
        token_embeddings = outputs.last_hidden_state.float()
        mask = inputs["attention_mask"].unsqueeze(-1).expand(token_embeddings.size()).float()
        summed = torch.sum(token_embeddings * mask, dim=1)
        counts = torch.clamp(mask.sum(dim=1), min=1e-9)
        pooled = F.normalize(summed / counts, p=2, dim=1)
        return pooled.cpu().numpy()

    def semantic_search(self, query: str, candidates: List[str], top_k: int = 5) -> List[Tuple[int, float]]:
        """Rank candidate Indonesian strings by cosine similarity using IndoBERT embeddings."""
        if not candidates or not self.models_loaded:
            return []
        q_vec = self.embed([query])[0]
        c_vecs = self.embed(candidates)
        scores = c_vecs @ q_vec
        ranked = np.argsort(-scores)[:top_k]
        return [(int(idx), round(float(scores[idx]), 4)) for idx in ranked]

    def get_status(self) -> Dict[str, Any]:
        return {
            "models_loaded": self.models_loaded,
            "model_dir": str(self.model_dir),
            "device": str(self.device),
            "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
            "intent_labels": INTENT_LABELS,
            "category_labels": CATEGORY_LABELS,
        }

    @property
    def is_loaded(self) -> bool:
        return self.models_loaded

    def load(self) -> None:
        if not self.models_loaded:
            self._load_models()

    def predict_category(self, text: str) -> Tuple[str, float]:
        if not self.models_loaded:
            return "Jajan & Kopi", 0.0
        cat, conf, _ = self._classify(
            text, self.category_tokenizer, self.category_model, CATEGORY_LABELS, top_k=1
        )
        return cat, conf


def get_indobert_engine() -> IndoBERTFinancialEngine:
    return IndoBERTFinancialEngine.get_instance()

