#!/usr/bin/env python3
import json
import math
import random
import statistics
import sys
from itertools import combinations
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _mean(values: List[float]) -> float:
    return float(sum(values) / len(values)) if values else 0.0


def _bootstrap_ci(values: List[float], *, n_boot: int = 2000, seed: int = 42) -> Tuple[float, float, float, float]:
    if not values:
        return 0.0, 0.0, 0.0, 0.0
    rng = random.Random(seed)
    m = _mean(values)
    if len(values) == 1:
        return m, m, m, 0.0
    samples: List[float] = []
    n = len(values)
    for _ in range(n_boot):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        samples.append(_mean(sample))
    samples.sort()
    lo = samples[int(0.025 * len(samples))]
    hi = samples[int(0.975 * len(samples))]
    std = statistics.pstdev(values)
    return m, lo, hi, std


def _paired_permutation_pvalue(diffs: List[float], *, n_perm: int = 10000, seed: int = 42) -> float:
    if not diffs:
        return 1.0
    observed = abs(_mean(diffs))
    rng = random.Random(seed)
    count = 0
    for _ in range(n_perm):
        signed = [d if rng.random() < 0.5 else -d for d in diffs]
        if abs(_mean(signed)) >= observed:
            count += 1
    return (count + 1) / (n_perm + 1)


def _cohen_d_paired(diffs: List[float]) -> float:
    if len(diffs) < 2:
        return 0.0
    mu = _mean(diffs)
    sd = statistics.stdev(diffs)
    if sd == 0:
        return 0.0
    return mu / sd


def _cliffs_delta(a: List[float], b: List[float]) -> float:
    if not a or not b:
        return 0.0
    gt = 0
    lt = 0
    for x in a:
        for y in b:
            if x > y:
                gt += 1
            elif x < y:
                lt += 1
    n = len(a) * len(b)
    return (gt - lt) / n if n else 0.0


def _rows_by_case(rows: List[Dict[str, Any]], metric_key: str) -> Dict[str, List[float]]:
    out: Dict[str, List[float]] = {}
    for r in rows:
        case_id = str(r.get("case_id", ""))
        if not case_id:
            continue
        if metric_key == "verifier_pass":
            val = 1.0 if bool(r.get("verifier_pass", False)) else 0.0
        else:
            try:
                val = float(r.get(metric_key, 0.0))
            except Exception:
                val = 0.0
        out.setdefault(case_id, []).append(val)
    return out


def _provider_rows(exp_dir: Path, provider: str) -> List[Dict[str, Any]]:
    p = exp_dir / f"{provider}.json"
    if not p.exists():
        return []
    data = _read_json(p)
    rows = data.get("rows", [])
    return rows if isinstance(rows, list) else []


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: stats_report.py <multi_model_dir>", file=sys.stderr)
        return 2
    exp_dir = Path(sys.argv[1]).resolve()
    if not exp_dir.exists():
        print(f"Directory not found: {exp_dir}", file=sys.stderr)
        return 2

    providers_txt = exp_dir / "providers.txt"
    providers = ["openrouter_gpt", "openrouter_deepseek", "openrouter_qwen"]
    if providers_txt.exists():
        raw = providers_txt.read_text(encoding="utf-8").strip()
        if raw:
            providers = [x.strip() for x in raw.split(",") if x.strip()]

    metrics = [
        "verifier_pass",
        "adherence_score",
        "repair_success",
        "adherence_delta",
        "citation_coverage",
        "citation_precision",
        "citation_relevance",
    ]
    provider_stats: Dict[str, Any] = {}
    rows_cache: Dict[str, List[Dict[str, Any]]] = {}

    for provider in providers:
        rows = _provider_rows(exp_dir, provider)
        rows_cache[provider] = rows
        provider_stats[provider] = {"turn_level": {}, "case_level": {}}
        for metric in metrics:
            turn_vals: List[float] = []
            for r in rows:
                if metric == "verifier_pass":
                    turn_vals.append(1.0 if bool(r.get("verifier_pass", False)) else 0.0)
                elif metric == "repair_success":
                    turn_vals.append(1.0 if bool(r.get("repair_success", False)) else 0.0)
                else:
                    val = r.get(metric)
                    if val is None or val == "":
                        continue
                    try:
                        turn_vals.append(float(val))
                    except Exception:
                        continue
            m, lo, hi, std = _bootstrap_ci(turn_vals, n_boot=2000, seed=42)
            provider_stats[provider]["turn_level"][metric] = {
                "mean": round(m, 4),
                "ci95_low": round(lo, 4),
                "ci95_high": round(hi, 4),
                "std": round(std, 4),
                "n": len(turn_vals),
            }

            case_map = _rows_by_case(rows, metric)
            case_means = [_mean(v) for v in case_map.values() if v]
            m2, lo2, hi2, std2 = _bootstrap_ci(case_means, n_boot=2000, seed=42)
            provider_stats[provider]["case_level"][metric] = {
                "mean": round(m2, 4),
                "ci95_low": round(lo2, 4),
                "ci95_high": round(hi2, 4),
                "std": round(std2, 4),
                "n_cases": len(case_means),
            }

    pairwise: Dict[str, Any] = {}
    pair_metrics = [
        "verifier_pass",
        "adherence_score",
        "repair_success",
        "citation_coverage",
        "citation_precision",
        "citation_relevance",
    ]
    for a, b in combinations(providers, 2):
        key = f"{a}_vs_{b}"
        pairwise[key] = {}
        rows_a = rows_cache.get(a, [])
        rows_b = rows_cache.get(b, [])
        for metric in pair_metrics:
            case_a = {k: _mean(v) for k, v in _rows_by_case(rows_a, metric).items() if v}
            case_b = {k: _mean(v) for k, v in _rows_by_case(rows_b, metric).items() if v}
            common = sorted(set(case_a.keys()) & set(case_b.keys()))
            vals_a = [case_a[c] for c in common]
            vals_b = [case_b[c] for c in common]
            diffs = [x - y for x, y in zip(vals_a, vals_b)]
            p = _paired_permutation_pvalue(diffs, n_perm=10000, seed=42)
            pairwise[key][metric] = {
                "n_cases": len(common),
                "mean_diff": round(_mean(diffs), 4),
                "p_value_perm": round(p, 6),
                "cohen_d_paired": round(_cohen_d_paired(diffs), 4),
                "cliffs_delta": round(_cliffs_delta(vals_a, vals_b), 4),
            }

    payload = {
        "providers": providers,
        "provider_stats": provider_stats,
        "pairwise": pairwise,
    }
    (exp_dir / "stats_report.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    lines: List[str] = []
    lines.append("# Statistical Report")
    lines.append("")
    lines.append("## Turn-level (mean, 95% CI)")
    lines.append("| provider | verifier_pass | adherence | repair_success | cit_cov | cit_prec | cit_rel |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for p in providers:
        t = provider_stats[p]["turn_level"]
        vp = t["verifier_pass"]
        ad = t["adherence_score"]
        rs = t["repair_success"]
        cc = t["citation_coverage"]
        cp = t["citation_precision"]
        cr = t["citation_relevance"]
        lines.append(
            f"| {p} | {vp['mean']:.4f} [{vp['ci95_low']:.4f},{vp['ci95_high']:.4f}] | "
            f"{ad['mean']:.4f} [{ad['ci95_low']:.4f},{ad['ci95_high']:.4f}] | "
            f"{rs['mean']:.4f} [{rs['ci95_low']:.4f},{rs['ci95_high']:.4f}] | "
            f"{cc['mean']:.4f} [{cc['ci95_low']:.4f},{cc['ci95_high']:.4f}] | "
            f"{cp['mean']:.4f} [{cp['ci95_low']:.4f},{cp['ci95_high']:.4f}] | "
            f"{cr['mean']:.4f} [{cr['ci95_low']:.4f},{cr['ci95_high']:.4f}] |"
        )

    lines.append("")
    lines.append("## Pairwise tests (case-level paired permutation)")
    lines.append("| pair | metric | n_cases | mean_diff | p_value | cohen_d_paired | cliffs_delta |")
    lines.append("|---|---|---:|---:|---:|---:|---:|")
    for pair, d in pairwise.items():
        for metric, st in d.items():
            lines.append(
                f"| {pair} | {metric} | {st['n_cases']} | {st['mean_diff']:.4f} | {st['p_value_perm']:.6f} | "
                f"{st['cohen_d_paired']:.4f} | {st['cliffs_delta']:.4f} |"
            )

    (exp_dir / "stats_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Written: {exp_dir / 'stats_report.md'}")
    print(f"Written: {exp_dir / 'stats_report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
