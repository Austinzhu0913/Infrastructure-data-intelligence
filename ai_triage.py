"""Evidence-aware project triage with open-source NLI, plus an auditable lexical baseline.

Input is public, manually paraphrased project summaries, not full project documents.
No API keys or paid services are required.
"""
import argparse
import csv
import json
import re
from pathlib import Path

MODEL = "MoritzLaurer/deberta-v3-xsmall-zeroshot-v1.1-all-33"
LABELS = {
    "energy": "electricity, renewable energy, or power infrastructure",
    "transport": "roads, bridges, railways, or transport infrastructure",
    "water and sanitation": "water supply, wastewater, or sanitation services",
    "digital connectivity": "digital connectivity, broadband, or digital services",
    "other": "other public services or infrastructure",
}
TERMS = {
    "energy": r"\b(electricity|power|renewable|transmission|grid)\b",
    "transport": r"\b(road[s]?|bridge[s]?|transport|railway[s]?)\b",
    "water and sanitation": r"\b(water|sanitation|hygiene|wastewater)\b",
    "digital connectivity": r"\b(digital|broadband|telecom)\b",
}


def baseline(text):
    counts = {label: len(re.findall(pattern, text, re.I)) for label, pattern in TERMS.items()}
    best = max(counts.values())
    if best == 0:
        return "other"
    winners = [label for label, n in counts.items() if n == best]
    return winners[0] if len(winners) == 1 else "review"


def validate_records(records):
    seen = set()
    for r in records:
        if r["id"] in seen:
            raise ValueError("Duplicate project ID")
        seen.add(r["id"])
        if r["reference_sector"] not in LABELS or not r["text"].strip():
            raise ValueError("Invalid reference record")
        if not r["source_url"].startswith("https://projects.worldbank.org/"):
            raise ValueError("Missing trusted project provenance")


def sentence_score(sentence, label, classifier):
    result = classifier(sentence, candidate_labels=list(LABELS.values()),
                        hypothesis_template="This project concerns {}.", multi_label=False)
    return dict(zip(result["labels"], result["scores"]))[LABELS[label]]


def extract(record, classifier, threshold=0.50, margin=0.10):
    # Use only the body, without reference label or title, for inference.
    text = record["text"]
    result = classifier(text, candidate_labels=list(LABELS.values()),
                        hypothesis_template="This project concerns {}.",
                        multi_label=False)
    inverse = {v: k for k, v in LABELS.items()}
    scores = {inverse[k]: float(v) for k, v in zip(result["labels"], result["scores"])}
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    best, score = ordered[0]
    gap = score - ordered[1][1]
    decision = best if score >= threshold and gap >= margin else "review"
    # Select a sentence from the actual input as a review aid, not model rationale.
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    evidence = max(sentences, key=lambda s: sentence_score(s, best, classifier)) if len(sentences) > 1 else sentences[0]
    # The input is a paraphrase, so this is never represented as a source quotation.
    assert evidence in text
    return {"project_id": record["id"], "country": record["country"],
            "source_url": record["source_url"], "source_text_type": record["text_type"],
            "reference_sector": record["reference_sector"], "predicted_sector": best,
            "decision": decision, "score": round(score, 6), "margin": round(gap, 6),
            "baseline_sector": baseline(text), "review_evidence": evidence,
            "scores": scores, "model": MODEL}


def evaluate(rows):
    n = len(rows)
    accepted = [r for r in rows if r["decision"] != "review"]
    return {"n": n,
            "top1_accuracy": sum(r["predicted_sector"] == r["reference_sector"] for r in rows)/n,
            "baseline_accuracy": sum(r["baseline_sector"] == r["reference_sector"] for r in rows)/n,
            "accepted_coverage": len(accepted)/n,
            "accepted_accuracy": (sum(r["decision"] == r["reference_sector"] for r in accepted)/len(accepted)
                                  if accepted else None),
            "review_count": n-len(accepted),
            "warning": "Small convenience sample with manual labels; not a representative validation benchmark."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", default="examples/project_summaries.json")
    p.add_argument("--output", default="outputs/ai")
    p.add_argument("--threshold", type=float, default=0.50)
    p.add_argument("--margin", type=float, default=0.10)
    a = p.parse_args()
    if not 0 <= a.threshold <= 1 or not 0 <= a.margin <= 1:
        p.error("Threshold and margin must be in [0, 1]")
    from transformers import pipeline
    records = json.loads(Path(a.input).read_text(encoding="utf-8"))
    validate_records(records)
    if not records:
        raise ValueError("No inputs")
    classifier = pipeline("zero-shot-classification", model=MODEL, device=-1)
    rows = [extract(r, classifier, a.threshold, a.margin) for r in records]
    output = Path(a.output)
    output.mkdir(parents=True, exist_ok=True)
    (output/"predictions.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    summary = evaluate(rows)
    summary.update({"threshold": a.threshold, "margin": a.margin, "model": MODEL})
    (output/"evaluation.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("AI_EVALUATION", json.dumps(summary))
    with (output/"predictions.csv").open("w", newline="", encoding="utf-8") as f:
        keys = [k for k in rows[0] if k != "scores"]
        writer = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
