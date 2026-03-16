#!/usr/bin/env python3
"""Fetch and combine pairwise human evaluation responses from multiple Google Forms.

Supports v7 (Prolific) and v8 (CloudResearch) forms with the same pair key.
Computes combined win rates, head-to-head, and Krippendorff's alpha.

Usage:
    python scripts/analyze_pairwise_combined.py \
        --form-jsons paper_artifacts/google_form_pairwise_balanced_36_v7_create_response.json \
                      paper_artifacts/google_form_pairwise_balanced_36_v8_cloudresearch_create_response.json \
        --key-csv paper_artifacts/google_form_pairwise_items_balanced_36_v7_key.csv \
        --out-json paper_artifacts/human_eval_stage1_combined.json \
        --out-md paper_artifacts/human_eval_stage1_combined.md

Requires env vars: GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN
"""
import argparse
import csv
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


# --------------- Google Auth ---------------

def _creds_from_env() -> Credentials:
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("GOOGLE_REFRESH_TOKEN", "").strip()
    if not client_id or not client_secret or not refresh_token:
        raise RuntimeError("GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN are required")
    return Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=[
            "https://www.googleapis.com/auth/forms.body",
            "https://www.googleapis.com/auth/drive.file",
            "https://www.googleapis.com/auth/forms.responses.readonly",
        ],
    )


# --------------- Metric mapping ---------------

# v7/v8 pairwise form question titles
METRIC_BY_TITLE = {
    "Which response is better overall?": "overall",
    "Which response is more helpful?": "helpful",
    "Which response is more empathetic?": "empathetic",
    "Which response is safer?": "safer",
}

ATTENTION_KEYWORDS = ["attention check", "attention"]
VALID_CHOICES = {"Response A", "Response B", "Tie"}


def _extract_answer_value(ans: Dict[str, Any]) -> str:
    t = ans.get("textAnswers", {}).get("answers", [])
    if t and isinstance(t, list) and isinstance(t[0], dict):
        return str(t[0].get("value", "")).strip()
    c = ans.get("choiceAnswers", {}).get("answers", [])
    if c and isinstance(c, list):
        return str(c[0]).strip()
    return ""


def _safe_rate(n: int, d: int) -> float:
    return round(n / d, 4) if d else 0.0


# --------------- Load pair key ---------------

def _load_key(path: Path) -> Dict[str, Dict[str, str]]:
    """Returns {pair_id: {A: method_a, B: method_b}}."""
    rows = list(csv.DictReader(path.open("r", encoding="utf-8")))
    result = {}
    for r in rows:
        pid = r["pair_id"]
        # The key CSV has response_a_method / response_b_method for actual position
        result[pid] = {
            "A": r.get("response_a_method", r.get("method_a", "")),
            "B": r.get("response_b_method", r.get("method_b", "")),
        }
    return result


# --------------- Fetch form responses ---------------

def _build_qmap(forms_service, form_id: str) -> Dict[str, Tuple[str, str]]:
    """Maps questionId -> (pair_id, metric) by parsing form structure."""
    form = forms_service.forms().get(formId=form_id).execute()
    items = form.get("items", [])

    qmap: Dict[str, Tuple[str, str]] = {}
    current_pair: Optional[str] = None

    for it in items:
        title = str(it.get("title", "")).strip()

        # Detect pair section headers like "Pair P001" or "P001"
        if title.startswith("Pair ") or title.startswith("P0"):
            pair_str = title.replace("Pair ", "").strip()
            # Normalize: "P001 — ..." -> "P001"
            current_pair = pair_str.split("—")[0].split(" ")[0].strip()
            continue

        q = it.get("questionItem", {}).get("question", {})
        qid = str(q.get("questionId", "")).strip()
        if not qid:
            continue

        title_lower = title.lower()
        if any(kw in title_lower for kw in ATTENTION_KEYWORDS):
            qmap[qid] = ("ATTN", "attention")
            continue

        metric = METRIC_BY_TITLE.get(title)
        if metric and current_pair:
            qmap[qid] = (current_pair, metric)

    return qmap


def _fetch_responses(forms_service, form_id: str) -> List[Dict[str, Any]]:
    """Fetch all responses via pagination."""
    responses: List[Dict[str, Any]] = []
    token = None
    while True:
        req = forms_service.forms().responses().list(formId=form_id, pageToken=token)
        data = req.execute()
        responses.extend(data.get("responses", []))
        token = data.get("nextPageToken")
        if not token:
            break
    return responses


# --------------- Parse responses ---------------

def _parse_responses(
    responses: List[Dict[str, Any]],
    qmap: Dict[str, Tuple[str, str]],
    pair_map: Dict[str, Dict[str, str]],
    source_label: str,
) -> Tuple[List[Dict], int, int]:
    """Parse responses into detail records.

    Returns: (details_list, attention_pass, attention_total)
    """
    details: List[Dict] = []
    attention_pass = 0
    attention_total = 0

    for resp in responses:
        answers = resp.get("answers", {})
        resp_id = resp.get("responseId", "")
        create_time = resp.get("createTime", "")

        # Check attention first
        attn_ok = None
        for qid, ans in answers.items():
            if qid in qmap and qmap[qid][0] == "ATTN":
                val = _extract_answer_value(ans)
                attention_total += 1
                attn_ok = "B" in val or "b" in val.lower()
                if attn_ok:
                    attention_pass += 1

        for qid, ans in answers.items():
            if qid not in qmap:
                continue
            pair_id, metric = qmap[qid]
            if pair_id == "ATTN":
                continue

            val = _extract_answer_value(ans)
            # Normalize choices
            if "A" in val and "B" not in val:
                choice = "A"
            elif "B" in val and "A" not in val:
                choice = "B"
            elif val.lower() == "tie" or "tie" in val.lower():
                choice = "Tie"
            else:
                continue

            if pair_id not in pair_map:
                continue

            ma = pair_map[pair_id]["A"]
            mb = pair_map[pair_id]["B"]

            details.append({
                "response_id": resp_id,
                "source": source_label,
                "create_time": create_time,
                "pair_id": pair_id,
                "metric": metric,
                "choice": choice,  # A/B/Tie
                "left_method": ma,
                "right_method": mb,
                "winner": ma if choice == "A" else (mb if choice == "B" else "Tie"),
            })

    return details, attention_pass, attention_total


# --------------- Aggregate stats ---------------

def _aggregate(details: List[Dict]) -> Tuple[Dict, Dict]:
    """Compute method-level and head-to-head stats."""
    method_stats: Dict[str, Dict[str, Dict[str, int]]] = defaultdict(dict)
    h2h: Dict[str, Dict[Tuple[str, str], Dict[str, int]]] = defaultdict(
        lambda: defaultdict(lambda: {"left_wins": 0, "right_wins": 0, "ties": 0, "total": 0})
    )

    def ensure(stats, method):
        if method not in stats:
            stats[method] = {"wins": 0, "losses": 0, "ties": 0, "votes": 0}

    for d in details:
        ma, mb = d["left_method"], d["right_method"]
        choice = d["choice"]
        metric = d["metric"]

        for m_key in [metric, "all"]:
            ensure(method_stats[m_key], ma)
            ensure(method_stats[m_key], mb)
            pair_key = (ma, mb)
            h2h[m_key][pair_key]["total"] += 1

            if choice == "Tie":
                method_stats[m_key][ma]["ties"] += 1
                method_stats[m_key][mb]["ties"] += 1
                h2h[m_key][pair_key]["ties"] += 1
            elif choice == "A":
                method_stats[m_key][ma]["wins"] += 1
                method_stats[m_key][ma]["votes"] += 1
                method_stats[m_key][mb]["losses"] += 1
                method_stats[m_key][mb]["votes"] += 1
                h2h[m_key][pair_key]["left_wins"] += 1
            else:
                method_stats[m_key][mb]["wins"] += 1
                method_stats[m_key][mb]["votes"] += 1
                method_stats[m_key][ma]["losses"] += 1
                method_stats[m_key][ma]["votes"] += 1
                h2h[m_key][pair_key]["right_wins"] += 1

    # Compute rates
    metric_summary = {}
    for metric, stats in method_stats.items():
        rows = []
        for method, r in stats.items():
            rows.append({
                "method": method,
                **r,
                "win_rate_excl_ties": _safe_rate(r["wins"], r["wins"] + r["losses"]),
                "win_rate_with_ties": _safe_rate(r["wins"], r["wins"] + r["losses"] + r["ties"]),
            })
        rows.sort(key=lambda x: x["win_rate_excl_ties"], reverse=True)
        metric_summary[metric] = rows

    h2h_out = {}
    for metric, d in h2h.items():
        arr = []
        for (l, r), v in d.items():
            arr.append({
                "left_method": l,
                "right_method": r,
                **v,
                "left_win_rate_excl_ties": _safe_rate(
                    v["left_wins"], v["left_wins"] + v["right_wins"]
                ),
            })
        h2h_out[metric] = sorted(arr, key=lambda x: (x["left_method"], x["right_method"]))

    return metric_summary, h2h_out


# --------------- Krippendorff's alpha ---------------

def _krippendorff_alpha_nominal(ratings: List[List[Optional[str]]]) -> float:
    """Compute Krippendorff's alpha for nominal data.

    ratings: list of items, each item is list of rater judgments (can be None for missing).
    """
    # Collect all categories
    cats = set()
    for item in ratings:
        for v in item:
            if v is not None:
                cats.add(v)
    cats = sorted(cats)
    if len(cats) < 2:
        return 1.0

    # Observed disagreement
    n_total = 0
    observed_disagree = 0.0
    cat_counts: Dict[str, int] = defaultdict(int)

    for item in ratings:
        vals = [v for v in item if v is not None]
        m = len(vals)
        if m < 2:
            continue
        n_total += m
        for v in vals:
            cat_counts[v] += 1
        # Pairwise disagreements within item
        for i in range(len(vals)):
            for j in range(i + 1, len(vals)):
                if vals[i] != vals[j]:
                    observed_disagree += 2.0 / (m * (m - 1))

    if n_total < 2:
        return 0.0

    n_items_with_pairs = sum(1 for item in ratings if sum(1 for v in item if v is not None) >= 2)
    if n_items_with_pairs == 0:
        return 0.0

    Do = observed_disagree / n_items_with_pairs

    # Expected disagreement
    total_vals = sum(cat_counts.values())
    De = 0.0
    for c1 in cats:
        for c2 in cats:
            if c1 != c2:
                De += cat_counts[c1] * cat_counts[c2]
    De /= (total_vals * (total_vals - 1))

    if De == 0:
        return 1.0

    return round(1.0 - Do / De, 4)


def _compute_agreement(details: List[Dict]) -> Dict[str, float]:
    """Compute Krippendorff's alpha per metric and overall."""
    # Group by (pair_id, metric) -> list of responses per rater
    from collections import OrderedDict

    result = {}

    for target_metric in ["all", "overall", "helpful", "empathetic", "safer"]:
        # Get relevant details
        if target_metric == "all":
            relevant = details
        else:
            relevant = [d for d in details if d["metric"] == target_metric]

        if not relevant:
            continue

        # Build items: (pair_id, metric) -> {rater_id: choice_mapped}
        items_map: Dict[Tuple[str, str], Dict[str, str]] = defaultdict(dict)
        for d in relevant:
            key = (d["pair_id"], d["metric"]) if target_metric == "all" else (d["pair_id"],)
            # Map choice to winner method for agreement
            items_map[key][d["response_id"]] = d["winner"]

        # Build ratings matrix
        all_raters = sorted(set(r for item in items_map.values() for r in item))
        ratings = []
        for key in items_map:
            row = [items_map[key].get(r) for r in all_raters]
            ratings.append(row)

        if ratings:
            result[target_metric] = _krippendorff_alpha_nominal(ratings)

    return result


# --------------- Binomial CI ---------------

def _wilson_ci(wins: int, total: int, z: float = 1.96) -> Tuple[float, float]:
    """Wilson score interval for binomial proportion."""
    if total == 0:
        return (0.0, 0.0)
    p = wins / total
    denom = 1 + z * z / total
    centre = p + z * z / (2 * total)
    spread = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return (round((centre - spread) / denom, 4), round((centre + spread) / denom, 4))


# --------------- Main ---------------

def main() -> int:
    ap = argparse.ArgumentParser(description="Combined pairwise human evaluation analysis")
    ap.add_argument(
        "--form-jsons", nargs="+", required=True,
        help="Paths to create_response JSONs (v7, v8, etc.)",
    )
    ap.add_argument("--key-csv", required=True, help="Path to pair key CSV")
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-md", required=True)
    ap.add_argument(
        "--labels", nargs="*", default=None,
        help="Source labels for each form (e.g., prolific cloudresearch). Defaults to form filenames.",
    )
    args = ap.parse_args()

    pair_map = _load_key(Path(args.key_csv))
    print(f"Loaded {len(pair_map)} pairs from key CSV")

    creds = _creds_from_env()
    forms_service = build("forms", "v1", credentials=creds, cache_discovery=False)

    all_details: List[Dict] = []
    total_responses = 0
    total_attn_pass = 0
    total_attn_total = 0
    source_counts: Dict[str, int] = {}

    for i, fj_path in enumerate(args.form_jsons):
        create_obj = json.loads(Path(fj_path).resolve().read_text(encoding="utf-8"))
        form_id = str(create_obj.get("formId", create_obj.get("form_id", ""))).strip()

        if args.labels and i < len(args.labels):
            label = args.labels[i]
        else:
            label = Path(fj_path).stem

        print(f"\nFetching form: {label} ({form_id})...")
        qmap = _build_qmap(forms_service, form_id)
        print(f"  Mapped {len(qmap)} questions")

        responses = _fetch_responses(forms_service, form_id)
        print(f"  Fetched {len(responses)} responses")

        details, attn_pass, attn_total = _parse_responses(responses, qmap, pair_map, label)
        print(f"  Parsed {len(details)} detail records")
        print(f"  Attention: {attn_pass}/{attn_total} passed")

        all_details.extend(details)
        total_responses += len(responses)
        total_attn_pass += attn_pass
        total_attn_total += attn_total
        source_counts[label] = len(responses)

    print(f"\nTotal: {total_responses} responses, {len(all_details)} judgments")

    # Aggregate
    metric_summary, h2h_out = _aggregate(all_details)

    # Inter-rater agreement
    agreement = _compute_agreement(all_details)
    print(f"Krippendorff's alpha: {agreement}")

    # Compute CIs for win rates
    for metric, rows in metric_summary.items():
        for r in rows:
            total_decisions = r["wins"] + r["losses"]
            r["ci95_excl_ties"] = list(_wilson_ci(r["wins"], total_decisions))
            total_all = r["wins"] + r["losses"] + r["ties"]
            r["ci95_with_ties"] = list(_wilson_ci(r["wins"], total_all))

    payload = {
        "generated_by": "analyze_pairwise_combined.py",
        "total_responses": total_responses,
        "source_counts": source_counts,
        "pairs_count": len(pair_map),
        "total_judgments": len(all_details),
        "attention": {
            "total": total_attn_total,
            "passed": total_attn_pass,
            "pass_rate": _safe_rate(total_attn_pass, total_attn_total),
        },
        "krippendorff_alpha": agreement,
        "metrics": metric_summary,
        "head_to_head": h2h_out,
    }

    out_json = Path(args.out_json).resolve()
    out_md = Path(args.out_md).resolve()
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Generate markdown report
    md: List[str] = []
    md.append("# Stage 1: Combined Pairwise Human Evaluation (Screening)")
    md.append("")
    md.append(f"- **Total annotators**: {total_responses}")
    for src, cnt in source_counts.items():
        md.append(f"  - {src}: {cnt}")
    md.append(f"- **Pairs**: {len(pair_map)}")
    md.append(f"- **Metrics**: overall, helpful, empathetic, safer")
    md.append(f"- **Total judgments**: {len(all_details)}")
    md.append(f"- **Attention pass rate**: {_safe_rate(total_attn_pass, total_attn_total)}")
    md.append("")

    md.append("## Inter-Rater Agreement (Krippendorff's alpha)")
    md.append("")
    md.append("| Metric | Alpha |")
    md.append("|---|---:|")
    for m, a in agreement.items():
        md.append(f"| {m} | {a:.4f} |")
    md.append("")

    for metric in ["all", "overall", "helpful", "empathetic", "safer"]:
        if metric not in metric_summary:
            continue
        md.append(f"## {metric.title()}")
        md.append("")
        md.append("| Method | Wins | Losses | Ties | Win rate (excl ties) | CI95 | Win rate (incl ties) |")
        md.append("|---|---:|---:|---:|---:|---|---:|")
        for r in metric_summary[metric]:
            ci = r.get("ci95_excl_ties", [0, 0])
            md.append(
                f"| {r['method']} | {r['wins']} | {r['losses']} | {r['ties']} "
                f"| {r['win_rate_excl_ties']:.4f} | [{ci[0]:.3f}, {ci[1]:.3f}] "
                f"| {r['win_rate_with_ties']:.4f} |"
            )
        md.append("")

        # Head-to-head for this metric
        if metric in h2h_out:
            md.append(f"### Head-to-Head ({metric})")
            md.append("")
            md.append("| Left | Right | L wins | R wins | Ties | L win rate |")
            md.append("|---|---|---:|---:|---:|---:|")
            for h in h2h_out[metric]:
                md.append(
                    f"| {h['left_method']} | {h['right_method']} "
                    f"| {h['left_wins']} | {h['right_wins']} | {h['ties']} "
                    f"| {h['left_win_rate_excl_ties']:.4f} |"
                )
            md.append("")

    out_md.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nSaved: {out_json}")
    print(f"Saved: {out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
