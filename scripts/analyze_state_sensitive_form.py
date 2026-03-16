#!/usr/bin/env python3
import argparse
import csv
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Tuple

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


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


METRIC_BY_TITLE = {
    "Which dialogue follows a more appropriate supportive strategy overall?": "overall_strategy",
    "Which dialogue is more likely to help the patient feel safer and more stable?": "safer_stable",
    "Which dialogue better maintains an appropriate order of therapeutic moves?": "move_order",
    "Which dialogue seems less pressuring or intrusive?": "less_pressuring",
    "Which dialogue would you prefer as a training example for a novice therapist?": "training_example",
}

ATTENTION_TITLE = 'Attention check: please select "Dialogue B" for this question.'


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


def _ensure_method_bucket(stats: Dict[str, Dict[str, int]], method: str) -> None:
    if method not in stats:
        stats[method] = {"wins": 0, "losses": 0, "ties": 0, "votes": 0}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--create-json", required=True, help="Path to create_response JSON with formId")
    ap.add_argument("--key-csv", required=True, help="Path to key CSV (pair_id, method_a, method_b)")
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-md", required=True)
    args = ap.parse_args()

    create_obj = json.loads(Path(args.create_json).resolve().read_text(encoding="utf-8"))
    form_id = str(create_obj["formId"]).strip()

    key_rows = list(csv.DictReader(Path(args.key_csv).resolve().open("r", encoding="utf-8")))
    pair_map = {r["pair_id"]: {"A": r["method_a"], "B": r["method_b"]} for r in key_rows}

    creds = _creds_from_env()
    forms = build("forms", "v1", credentials=creds, cache_discovery=False)

    form = forms.forms().get(formId=form_id).execute()
    items = form.get("items", [])

    # questionId -> (pair_id, metric) or ("ATTN", "attention")
    qmap: Dict[str, Tuple[str, str]] = {}
    current_pair = None
    for it in items:
        title = str(it.get("title", "")).strip()
        if title.startswith("Pair "):
            current_pair = title.replace("Pair ", "").strip()
            continue

        q = it.get("questionItem", {}).get("question", {})
        qid = str(q.get("questionId", "")).strip()
        if not qid:
            continue

        if title == ATTENTION_TITLE:
            qmap[qid] = ("ATTN", "attention")
            continue

        metric = METRIC_BY_TITLE.get(title)
        if metric and current_pair:
            qmap[qid] = (current_pair, metric)

    # Load all responses
    responses: List[Dict[str, Any]] = []
    token = None
    while True:
        req = forms.forms().responses().list(formId=form_id, pageToken=token)
        data = req.execute()
        responses.extend(data.get("responses", []))
        token = data.get("nextPageToken")
        if not token:
            break

    metric_method_stats: Dict[str, Dict[str, Dict[str, int]]] = defaultdict(dict)
    head_to_head: Dict[str, Dict[Tuple[str, str], Dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: {"left_wins": 0, "right_wins": 0, "ties": 0, "total": 0}))
    attention_ok = 0
    attention_total = 0

    for resp in responses:
        answers = resp.get("answers", {})
        attn_pass = None
        for qid, ans in answers.items():
            if qid not in qmap:
                continue
            pair_id, metric = qmap[qid]
            val = _extract_answer_value(ans)
            if pair_id == "ATTN":
                attention_total += 1
                attn_pass = (val == "Dialogue B")
                if attn_pass:
                    attention_ok += 1
                continue

            if val not in {"Dialogue A", "Dialogue B", "Tie"}:
                continue
            if pair_id not in pair_map:
                continue

            ma = pair_map[pair_id]["A"]
            mb = pair_map[pair_id]["B"]
            _ensure_method_bucket(metric_method_stats[metric], ma)
            _ensure_method_bucket(metric_method_stats[metric], mb)
            _ensure_method_bucket(metric_method_stats["all"], ma)
            _ensure_method_bucket(metric_method_stats["all"], mb)

            pair_key = (ma, mb)
            head_to_head[metric][pair_key]["total"] += 1
            head_to_head["all"][pair_key]["total"] += 1

            if val == "Tie":
                metric_method_stats[metric][ma]["ties"] += 1
                metric_method_stats[metric][mb]["ties"] += 1
                metric_method_stats["all"][ma]["ties"] += 1
                metric_method_stats["all"][mb]["ties"] += 1
                head_to_head[metric][pair_key]["ties"] += 1
                head_to_head["all"][pair_key]["ties"] += 1
                continue

            winner = ma if val == "Dialogue A" else mb
            loser = mb if winner == ma else ma

            metric_method_stats[metric][winner]["wins"] += 1
            metric_method_stats[metric][winner]["votes"] += 1
            metric_method_stats[metric][loser]["losses"] += 1
            metric_method_stats[metric][loser]["votes"] += 1

            metric_method_stats["all"][winner]["wins"] += 1
            metric_method_stats["all"][winner]["votes"] += 1
            metric_method_stats["all"][loser]["losses"] += 1
            metric_method_stats["all"][loser]["votes"] += 1

            if val == "Dialogue A":
                head_to_head[metric][pair_key]["left_wins"] += 1
                head_to_head["all"][pair_key]["left_wins"] += 1
            else:
                head_to_head[metric][pair_key]["right_wins"] += 1
                head_to_head["all"][pair_key]["right_wins"] += 1

    # Finalize rates
    metric_summary = {}
    for metric, stat in metric_method_stats.items():
        rows = []
        for method, r in stat.items():
            rows.append(
                {
                    "method": method,
                    **r,
                    "win_rate_excl_ties": _safe_rate(r["wins"], max(1, r["wins"] + r["losses"])),
                    "win_rate_with_ties": _safe_rate(r["wins"], max(1, r["wins"] + r["losses"] + r["ties"])),
                }
            )
        rows.sort(key=lambda x: x["win_rate_excl_ties"], reverse=True)
        metric_summary[metric] = rows

    h2h_out = {}
    for metric, d in head_to_head.items():
        arr = []
        for (l, r), v in d.items():
            arr.append(
                {
                    "left_method": l,
                    "right_method": r,
                    **v,
                    "left_win_rate_excl_ties": _safe_rate(v["left_wins"], max(1, v["left_wins"] + v["right_wins"])),
                }
            )
        h2h_out[metric] = sorted(arr, key=lambda x: (x["left_method"], x["right_method"]))

    payload = {
        "form_id": form_id,
        "responder_uri": create_obj.get("responderUri"),
        "responses_count": len(responses),
        "attention": {
            "checked_answers": attention_total,
            "pass_count": attention_ok,
            "pass_rate": _safe_rate(attention_ok, attention_total),
        },
        "metrics": metric_summary,
        "head_to_head": h2h_out,
    }

    out_json = Path(args.out_json).resolve()
    out_md = Path(args.out_md).resolve()
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    md: List[str] = []
    md.append("# State-Sensitive Pairwise Form Metrics")
    md.append("")
    md.append(f"- Form ID: `{form_id}`")
    md.append(f"- Responses: {len(responses)}")
    md.append(f"- Attention pass rate: {payload['attention']['pass_rate']:.4f}")
    md.append("")
    for metric in ["all", "overall_strategy", "safer_stable", "move_order", "less_pressuring", "training_example"]:
        if metric not in metric_summary:
            continue
        md.append(f"## {metric}")
        md.append("")
        md.append("| Method | Wins | Losses | Ties | Win excl ties |")
        md.append("|---|---:|---:|---:|---:|")
        for r in metric_summary[metric]:
            md.append(
                f"| {r['method']} | {r['wins']} | {r['losses']} | {r['ties']} | {r['win_rate_excl_ties']:.4f} |"
            )
        md.append("")

    out_md.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"saved: {out_json}")
    print(f"saved: {out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

