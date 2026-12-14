"""Fine-tuning pipeline for indobenchmark/indobert-base-p1 (Intent + Category Classifiers)."""

from __future__ import annotations

import argparse
import json
import os
os.environ.setdefault("TORCHINDUCTOR_CACHE_DIR", "D:/tmp/torchinductor")
os.environ.setdefault("HF_HOME", "D:/tmp/hf-cache")
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import torch
from datasets import Dataset
from sklearn.metrics import accuracy_score, classification_report, f1_score
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    DataCollatorWithPadding,
    EarlyStoppingCallback,
    Trainer,
    TrainingArguments,
)

from .dataset_builder import IndonesianFinancialDatasetBuilder
from .taxonomy import CATEGORY_LABELS, INTENT_LABELS


BASE_MODEL = os.getenv("INDOBERT_BASE_MODEL", "indobenchmark/indobert-base-p1")


def load_jsonl(path: Path) -> List[Dict]:
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def compute_metrics(eval_pred) -> Dict[str, float]:
    logits, labels = eval_pred
    preds = np.argmax(logits, axis=-1)
    return {
        "accuracy": float(accuracy_score(labels, preds)),
        "macro_f1": float(f1_score(labels, preds, average="macro")),
        "weighted_f1": float(f1_score(labels, preds, average="weighted")),
    }


def train_classifier(
    task_name: str,
    train_rows: List[Dict],
    val_rows: List[Dict],
    labels: List[str],
    output_dir: Path,
    base_model: str = BASE_MODEL,
    epochs: int = 4,
    batch_size: int = 16,
    grad_accum: int = 2,
    lr: float = 3e-5,
    max_length: int = 96,
) -> Dict:
    print(f"\n{'=' * 60}")
    print(f"Training IndoBERT {task_name} ({len(train_rows)} train / {len(val_rows)} val / {len(labels)} classes)")
    print(f"Base model: {base_model} | Device: {'cuda' if torch.cuda.is_available() else 'cpu'}")
    print(f"{'=' * 60}")

    id2label = {i: lbl for i, lbl in enumerate(labels)}
    label2id = {lbl: i for i, lbl in enumerate(labels)}

    tokenizer = AutoTokenizer.from_pretrained(base_model)
    model = AutoModelForSequenceClassification.from_pretrained(
        base_model,
        num_labels=len(labels),
        id2label=id2label,
        label2id=label2id,
    )

    train_ds = Dataset.from_list([{"text": r["text"], "label": r["label_id"]} for r in train_rows])
    val_ds = Dataset.from_list([{"text": r["text"], "label": r["label_id"]} for r in val_rows])

    def tokenize_fn(batch):
        return tokenizer(batch["text"], truncation=True, max_length=max_length)

    train_ds = train_ds.map(tokenize_fn, batched=True, remove_columns=["text"])
    val_ds = val_ds.map(tokenize_fn, batched=True, remove_columns=["text"])

    work_dir = output_dir / "_checkpoints"
    use_cuda = torch.cuda.is_available()

    training_args = TrainingArguments(
        output_dir=str(work_dir),
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size * 2,
        gradient_accumulation_steps=grad_accum,
        learning_rate=lr,
        weight_decay=0.01,
        warmup_steps=30,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        metric_for_best_model="macro_f1",
        greater_is_better=True,
        save_total_limit=1,
        fp16=use_cuda,
        logging_steps=25,
        report_to="none",
        seed=42,
        dataloader_num_workers=0,
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_ds,
        eval_dataset=val_ds,
        processing_class=tokenizer,
        data_collator=DataCollatorWithPadding(tokenizer=tokenizer),
        compute_metrics=compute_metrics,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=2)],
    )

    t0 = time.perf_counter()
    trainer.train()
    train_seconds = round(time.perf_counter() - t0, 2)

    # Final evaluation
    pred_output = trainer.predict(val_ds)
    preds = np.argmax(pred_output.predictions, axis=-1)
    y_true = [r["label_id"] for r in val_rows]

    report = classification_report(
        y_true,
        preds,
        target_names=labels,
        output_dict=True,
        zero_division=0,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    trainer.save_model(str(output_dir))
    tokenizer.save_pretrained(str(output_dir))

    # Clean up intermediate checkpoints to save disk space
    if work_dir.exists():
        import shutil
        shutil.rmtree(work_dir, ignore_errors=True)

    metrics = {
        "task": task_name,
        "base_model": base_model,
        "num_labels": len(labels),
        "train_samples": len(train_rows),
        "val_samples": len(val_rows),
        "train_seconds": train_seconds,
        "accuracy": round(float(accuracy_score(y_true, preds)), 4),
        "macro_f1": round(float(f1_score(y_true, preds, average="macro")), 4),
        "weighted_f1": round(float(f1_score(y_true, preds, average="weighted")), 4),
        "per_class_f1": {
            lbl: round(float(report[lbl]["f1-score"]), 4)
            for lbl in labels
            if lbl in report
        },
    }
    print(f"DONE {task_name}: acc={metrics['accuracy']:.4f}, macro_f1={metrics['macro_f1']:.4f}, time={train_seconds}s")
    return metrics


def main():
    parser = argparse.ArgumentParser(description="Fine-tune IndoBERT v2 for Lunance Financial NLU")
    parser.add_argument("--data-dir", type=Path, default=Path("data/generated"))
    parser.add_argument("--output-dir", type=Path, default=Path("models/indobert-financial-v2"))
    parser.add_argument("--base-model", type=str, default=BASE_MODEL)
    parser.add_argument("--intent-samples", type=int, default=320)
    parser.add_argument("--category-samples", type=int, default=160)
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-length", type=int, default=64)
    parser.add_argument("--task", choices=["all", "intent", "category"], default="all")
    args = parser.parse_args()

    # Keep HuggingFace cache on Drive D if HF_HOME is not explicitly set
    os.environ.setdefault("HF_HOME", "D:/tmp/hf-cache")

    if not (args.data_dir / "intent_train.jsonl").exists() or args.task == "all":
        builder = IndonesianFinancialDatasetBuilder(seed=42)
        counts = builder.save_datasets(
            args.data_dir,
            intent_per_class=args.intent_samples,
            category_per_class=args.category_samples,
        )
        print(f"Generated datasets: {counts}")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    report_path = args.output_dir / "evaluation_report.json"
    summary = {}
    if report_path.exists():
        try:
            summary = json.loads(report_path.read_text(encoding="utf-8"))
        except Exception:
            summary = {}

    summary.update({
        "version": "2.0.0",
        "trained_at": datetime.now().isoformat(),
        "base_model": args.base_model,
        "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu",
    })

    if args.task in ("all", "intent"):
        intent_train = load_jsonl(args.data_dir / "intent_train.jsonl")
        intent_val = load_jsonl(args.data_dir / "intent_val.jsonl")
        intent_metrics = train_classifier(
            task_name="intent_classifier",
            train_rows=intent_train,
            val_rows=intent_val,
            labels=INTENT_LABELS,
            output_dir=args.output_dir / "intent_classifier",
            base_model=args.base_model,
            epochs=args.epochs,
            batch_size=args.batch_size,
            max_length=args.max_length,
        )
        summary["intent_classifier"] = intent_metrics
        report_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.task in ("all", "category"):
        cat_train = load_jsonl(args.data_dir / "category_train.jsonl")
        cat_val = load_jsonl(args.data_dir / "category_val.jsonl")
        category_metrics = train_classifier(
            task_name="category_classifier",
            train_rows=cat_train,
            val_rows=cat_val,
            labels=CATEGORY_LABELS,
            output_dir=args.output_dir / "category_classifier",
            base_model=args.base_model,
            epochs=args.epochs,
            batch_size=args.batch_size,
            max_length=args.max_length,
        )
        summary["category_classifier"] = category_metrics
        report_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nSaved full evaluation report to: {report_path}")


if __name__ == "__main__":
    main()
