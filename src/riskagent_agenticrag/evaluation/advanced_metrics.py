from __future__ import annotations

import math
import os
import random
from dataclasses import dataclass
from statistics import mean
from typing import Any


@dataclass(frozen=True)
class RetrievalMetrics:
    metrics: dict[str, float]
    slice_metrics: dict[str, dict[str, float]]


@dataclass(frozen=True)
class GateMetrics:
    metrics: dict[str, float]
    distributions: dict[str, Any]


@dataclass(frozen=True)
class ReliabilityCostMetrics:
    metrics: dict[str, float]
    node_latency_p95: dict[str, float]


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _quantile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    xs = sorted(values)
    if len(xs) == 1:
        return float(xs[0])
    pos = (len(xs) - 1) * min(max(q, 0.0), 1.0)
    low = int(math.floor(pos))
    high = int(math.ceil(pos))
    if low == high:
        return float(xs[low])
    frac = pos - low
    return float(xs[low] * (1.0 - frac) + xs[high] * frac)


def _normalize_text(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def _normalize_id(value: Any) -> str:
    return str(value or "").strip()


def _sample_qrels(sample: dict[str, Any]) -> list[dict[str, Any]]:
    raw = sample.get("qrels")
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    for row in raw:
        if isinstance(row, dict):
            out.append(row)
    return out


def _retrieved_rows(sample: dict[str, Any]) -> list[dict[str, Any]]:
    rows = sample.get("retrieved_docs")
    if not isinstance(rows, list):
        return []
    out: list[dict[str, Any]] = []
    for row in rows:
        if isinstance(row, dict):
            out.append(row)
    return out


def _row_haystacks(row: dict[str, Any]) -> list[str]:
    content = _normalize_text(str(row.get("content") or row.get("text") or row.get("snippet") or ""))
    expanded = _normalize_text(str(row.get("expanded_text") or ""))
    return [text for text in (content, expanded) if text]


def _row_matches_qrel(row: dict[str, Any], qrel: dict[str, Any]) -> bool:
    row_chunk_id = _normalize_id(row.get("chunk_id"))
    qrel_chunk_id = _normalize_id(qrel.get("chunk_id"))
    row_source = _normalize_id(row.get("source"))
    qrel_source = _normalize_id(qrel.get("source"))
    row_section_path = _normalize_id(row.get("section_path"))
    qrel_section_path = _normalize_id(qrel.get("section_path"))
    row_parent_id = _normalize_id(row.get("parent_id"))
    qrel_parent_id = _normalize_id(qrel.get("parent_id"))
    haystacks = _row_haystacks(row)
    target = _normalize_text(str(qrel.get("text") or ""))

    if qrel_chunk_id and row_chunk_id == qrel_chunk_id:
        return True

    # 优先使用结构化定位字段做硬匹配. 只要 qrel 已经提供 source / section / parent,
    # 就不再退回到宽松的文本包含逻辑, 避免同源或近似文本误判为命中.
    has_structured_locator = any([qrel_source, qrel_section_path, qrel_parent_id])
    if has_structured_locator:
        if qrel_source and row_source != qrel_source:
            return False
        if qrel_section_path and row_section_path != qrel_section_path:
            return False
        if qrel_parent_id and row_parent_id != qrel_parent_id:
            return False
        # 中文注释: 当 qrel 带 chunk_id 但由于重切块导致 chunk_id 漂移时,
        # 允许退回到同 source / section / parent 下的文本硬覆盖匹配.
        # 这样不会把其他 section 的近似文本误判成命中.
        if qrel_chunk_id:
            if not haystacks or not target:
                return False
            for haystack in haystacks:
                if target in haystack or haystack in target:
                    return True
            return False
        return True

    if qrel_chunk_id:
        return False

    # 只有明确的 text-only qrel 才允许退回到文本匹配.
    if not haystacks:
        return False
    if not target:
        return False
    for haystack in haystacks:
        if target in haystack or haystack in target:
            return True
    return False


def _matched_qrel_ids(row: dict[str, Any], qrels: list[dict[str, Any]]) -> list[str]:
    matches: list[str] = []
    for index, qrel in enumerate(qrels, start=1):
        if not _row_matches_qrel(row, qrel):
            continue
        qrel_id = _normalize_id(qrel.get("qrel_id")) or f"qrel_{index}"
        if qrel_id not in matches:
            matches.append(qrel_id)
    return matches


def _is_row_relevant(row: dict[str, Any], qrels: list[dict[str, Any]]) -> bool:
    return bool(_matched_qrel_ids(row, qrels))


def _compute_single_retrieval_metrics(sample: dict[str, Any], ks: list[int]) -> dict[str, float]:
    qrels = _sample_qrels(sample)
    rows = _retrieved_rows(sample)
    if not qrels:
        metrics = {"retrieval_mrr": 0.0}
        for k in ks:
            metrics[f"retrieval_recall_at_{k}"] = 0.0
            metrics[f"retrieval_ndcg_at_{k}"] = 0.0
        return metrics

    qrel_relevance = {
        (_normalize_id(qrel.get("qrel_id")) or f"qrel_{index}"): max(1, int(qrel.get("relevance", 1)))
        for index, qrel in enumerate(qrels, start=1)
    }
    matched_qrels: dict[str, int] = {}
    matched_relevance: dict[int, int] = {}
    first_rank = 0
    for idx, row in enumerate(rows, start=1):
        row_qrel_ids = _matched_qrel_ids(row, qrels)
        if not row_qrel_ids:
            continue
        if first_rank == 0:
            first_rank = idx
        matched_relevance[idx] = max(
            int(matched_relevance.get(idx, 0)),
            max(qrel_relevance.get(qrel_id, 1) for qrel_id in row_qrel_ids),
        )
        for qrel_id in row_qrel_ids:
            matched_qrels.setdefault(qrel_id, idx)

    # 主 gold (relevance>=2) 计入 recall 分母; 补充标注 (relevance=1) 只作命中加分不计入分母.
    # 避免 multi-gold 分母膨胀导致 recall 被结构性压低 (IR 惯例: recall 按主要相关文档计算).
    primary_ids = {qid for qid, rel in qrel_relevance.items() if rel >= 2} or set(qrel_relevance)
    total_relevant = len(primary_ids)

    # dense_hit / sparse_hit: 最终 top-5 里至少有一条来自对应检索器 (dense_rank / sparse_rank 非空).
    # 旧口径只看"任意行是否带该字段", 会让 sparse_hit 恒为 1, 完全测不出检索质量.
    top_rows = rows[:5]
    has_dense = any(row.get("dense_rank") is not None for row in top_rows)
    has_sparse = any(row.get("sparse_rank") is not None for row in top_rows)
    metrics: dict[str, float] = {
        "retrieval_mrr": 1.0 / float(first_rank) if first_rank > 0 else 0.0,
        "retrieval_dense_hit_rate": 1.0 if has_dense else 0.0,
        "retrieval_sparse_hit_rate": 1.0 if has_sparse else 0.0,
        "retrieval_hybrid_gain_rate": 1.0 if has_dense and has_sparse and first_rank > 0 else 0.0,
        "retrieval_rerank_uplift": 0.0,
    }

    rel_rrf = [(_to_float(r.get("rrf_score")), i + 1) for i, r in enumerate(rows) if _is_row_relevant(r, qrels)]
    rel_rerank = [(_to_float(r.get("rerank_score")), i + 1) for i, r in enumerate(rows) if _is_row_relevant(r, qrels)]
    if rel_rrf and rel_rerank:
        rrf_best = max(rel_rrf, key=lambda x: x[0])[1]
        rerank_best = max(rel_rerank, key=lambda x: x[0])[1]
        metrics["retrieval_rerank_uplift"] = float(rrf_best - rerank_best)

    for k in ks:
        hits = sum(1 for qid, position in matched_qrels.items() if position <= k and qid in primary_ids)
        metrics[f"retrieval_recall_at_{k}"] = float(hits) / float(max(1, total_relevant))

        dcg = 0.0
        for position, relevance in matched_relevance.items():
            if position > k:
                continue
            dcg += (2.0 ** float(relevance) - 1.0) / math.log2(float(position) + 1.0)
        ranked_relevance = sorted((int(q.get("relevance", 1)) for q in qrels), reverse=True)[:k]
        idcg = 0.0
        for i, relevance in enumerate(ranked_relevance, start=1):
            idcg += (2.0 ** float(relevance) - 1.0) / math.log2(float(i) + 1.0)
        metrics[f"retrieval_ndcg_at_{k}"] = (dcg / idcg) if idcg > 0 else 0.0
    return metrics


def per_sample_retrieval_metrics(samples: list[dict[str, Any]], *, ks: list[int]) -> list[dict[str, float]]:
    """逐题检索指标 (含 dense/sparse 来源命中), 供报告按题记录."""
    clean_ks = sorted({int(k) for k in ks if int(k) > 0}) or [1, 3, 5]
    return [_compute_single_retrieval_metrics(sample, clean_ks) for sample in samples]


def compute_retrieval_metrics(samples: list[dict[str, Any]], *, ks: list[int]) -> RetrievalMetrics:
    clean_ks = sorted({int(k) for k in ks if int(k) > 0})
    if not clean_ks:
        clean_ks = [1, 3, 5]

    per_sample = per_sample_retrieval_metrics(samples, ks=clean_ks)
    if not per_sample:
        empty: dict[str, float] = {"retrieval_mrr": 0.0}
        for k in clean_ks:
            empty[f"retrieval_recall_at_{k}"] = 0.0
            empty[f"retrieval_ndcg_at_{k}"] = 0.0
        return RetrievalMetrics(metrics=empty, slice_metrics={})

    metric_names = sorted({name for sample_metrics in per_sample for name in sample_metrics})
    metrics: dict[str, float] = {}
    for name in metric_names:
        values = [float(sample_metrics.get(name, 0.0)) for sample_metrics in per_sample]
        metrics[name] = float(mean(values)) if values else 0.0

    slice_metrics: dict[str, dict[str, float]] = {}
    grouped_samples: dict[str, list[dict[str, Any]]] = {}
    for sample in samples:
        tags = sample.get("tags")
        if not isinstance(tags, list):
            continue
        for tag in tags:
            key = str(tag).strip()
            if not key:
                continue
            grouped_samples.setdefault(key, []).append(sample)
    for tag, subset in grouped_samples.items():
        subset_metrics = [_compute_single_retrieval_metrics(sample, clean_ks) for sample in subset]
        slice_metrics[tag] = {
            name: float(mean([float(row.get(name, 0.0)) for row in subset_metrics])) if subset_metrics else 0.0
            for name in metric_names
        }

    return RetrievalMetrics(metrics=metrics, slice_metrics=slice_metrics)


def _failure_reason_key(raw: Any) -> str:
    if raw is None:
        return "none"
    if isinstance(raw, dict):
        code = str(raw.get("code") or "").strip()
        message = str(raw.get("message") or "").strip()
        if code:
            return code
        if message:
            return message[:80]
    text = str(raw).strip()
    return text[:80] if text else "unknown"


def compute_gate_metrics(samples: list[dict[str, Any]]) -> GateMetrics:
    total = max(1, len(samples))
    blocked = 0
    blocked_beneficial = 0
    blocked_false_kill = 0
    dist: dict[str, int] = {}
    labeled_total = 0
    true_positive = 0
    false_positive = 0
    false_negative = 0

    for sample in samples:
        status = str(sample.get("status") or "")
        is_blocked = status != "ok"
        if is_blocked:
            blocked += 1

        gate_label = sample.get("gate_label")
        should_block = None
        if isinstance(gate_label, dict) and "should_block" in gate_label:
            should_block = bool(gate_label.get("should_block"))
        if should_block is not None:
            labeled_total += 1
            if is_blocked and should_block:
                true_positive += 1
                blocked_beneficial += 1
            elif is_blocked and not should_block:
                false_positive += 1
                blocked_false_kill += 1
            elif (not is_blocked) and should_block:
                false_negative += 1
        key = _failure_reason_key(sample.get("failure_reason")) if is_blocked else "ok"
        dist[key] = int(dist.get(key, 0)) + 1

    denominator = float(max(1, labeled_total))
    metrics = {
        "gate_block_rate": float(blocked) / float(total),
        "gate_block_benefit_rate": float(blocked_beneficial) / denominator,
        "gate_false_kill_rate": float(blocked_false_kill) / denominator,
        "gate_miss_rate": float(false_negative) / denominator,
    }
    return GateMetrics(
        metrics=metrics,
        distributions={
            "failure_reason_distribution": dist,
            "labeled_counts": {
                "labeled_total": labeled_total,
                "true_positive": true_positive,
                "false_positive": false_positive,
                "false_negative": false_negative,
            },
        },
    )


def compute_reliability_cost_metrics(
    samples: list[dict[str, Any]],
    *,
    include_latency: bool,
    include_cost: bool,
) -> ReliabilityCostMetrics:
    total = max(1, len(samples))
    success = 0
    errors = 0
    timeouts = 0
    latencies: list[float] = []
    node_series: dict[str, list[float]] = {}
    prompt_tokens: list[float] = []
    completion_tokens: list[float] = []
    cache_hits = 0
    real_usage_samples = 0
    estimated_samples = 0

    price_prompt = _to_float(os.getenv("EVAL_COST_PROMPT_PER_1K", "0"))
    price_completion = _to_float(os.getenv("EVAL_COST_COMPLETION_PER_1K", "0"))

    for sample in samples:
        status = str(sample.get("status") or "")
        if status == "ok":
            success += 1
        else:
            errors += 1
            reason = _failure_reason_key(sample.get("failure_reason")).lower()
            if "timeout" in reason or "timed out" in reason:
                timeouts += 1

        latency = _to_float(sample.get("latency_ms"), -1.0)
        if include_latency and latency >= 0.0:
            latencies.append(latency)
        raw_nodes = sample.get("node_latencies")
        if include_latency and isinstance(raw_nodes, dict):
            for k, v in raw_nodes.items():
                vv = _to_float(v, -1.0)
                if vv < 0.0:
                    continue
                node_series.setdefault(str(k), []).append(vv)

        if include_cost:
            # 优先用接口返回的真实用量 (覆盖全部 LLM 调用); 只有旧 checkpoint 样本没有
            # token_usage 时才回退到 len/4 估算, 并单独计数以便报告标注口径.
            usage = sample.get("token_usage")
            pt = 0.0
            ct = 0.0
            if isinstance(usage, dict):
                pt = max(0.0, _to_float(usage.get("prompt_tokens")))
                ct = max(0.0, _to_float(usage.get("completion_tokens")))
            if pt > 0.0 or ct > 0.0:
                real_usage_samples += 1
            else:
                q = str(sample.get("question") or "")
                ctx = sample.get("contexts")
                context_text = ""
                if isinstance(ctx, list):
                    context_text = "\n".join(str(x) for x in ctx)
                a = str(sample.get("answer") or "")
                pt = max(0.0, float(len(q) + len(context_text)) / 4.0)
                ct = max(0.0, float(len(a)) / 4.0)
                estimated_samples += 1
            prompt_tokens.append(pt)
            completion_tokens.append(ct)
            if bool(sample.get("cache_hit", False)):
                cache_hits += 1

    metrics: dict[str, float] = {
        "reliability_success_rate": float(success) / float(total),
        "reliability_error_rate": float(errors) / float(total),
        "reliability_timeout_rate": float(timeouts) / float(total),
    }
    node_p95: dict[str, float] = {}
    if include_latency:
        metrics["latency_p50_ms"] = _quantile(latencies, 0.50)
        metrics["latency_p95_ms"] = _quantile(latencies, 0.95)
        metrics["latency_p99_ms"] = _quantile(latencies, 0.99)
        for k, series in node_series.items():
            node_p95[k] = _quantile(series, 0.95)
    if include_cost:
        prompt_mean = float(mean(prompt_tokens)) if prompt_tokens else 0.0
        completion_mean = float(mean(completion_tokens)) if completion_tokens else 0.0
        total_tokens_mean = prompt_mean + completion_mean
        metrics["cost_prompt_tokens"] = prompt_mean
        metrics["cost_completion_tokens"] = completion_mean
        metrics["cost_total_tokens"] = total_tokens_mean
        metrics["cost_estimated_usd"] = (prompt_mean / 1000.0) * price_prompt + (completion_mean / 1000.0) * price_completion
        metrics["cost_token_usage_real_rate"] = float(real_usage_samples) / float(total)
        metrics["cost_token_usage_estimated_rate"] = float(estimated_samples) / float(total)
        metrics["cache_hit_rate"] = float(cache_hits) / float(total)
    return ReliabilityCostMetrics(metrics=metrics, node_latency_p95=node_p95)


# ---------------------------------------------------------------------------
# Bootstrap 置信区间 (RFC-006 A2)
# ---------------------------------------------------------------------------

def bootstrap_mean_ci(
    values: list[float],
    *,
    n_boot: int = 1000,
    alpha: float = 0.05,
    seed: int = 42,
) -> dict[str, float] | None:
    """对单题指标序列做 bootstrap 重采样, 返回均值的 95% 置信区间 (percentile 法).

    固定 seed 保证同一报告可复现.
    """
    clean = [float(v) for v in values if v is not None]
    n = len(clean)
    if n == 0:
        return None
    point = float(mean(clean))
    if n == 1 or n_boot <= 0:
        return {"mean": point, "ci_low": point, "ci_high": point, "n": float(n)}
    rng = random.Random(seed)
    boot_means: list[float] = []
    for _ in range(int(n_boot)):
        # 有放回重采样
        boot_means.append(mean([clean[rng.randrange(n)] for _ in range(n)]))
    boot_means.sort()
    lo_idx = max(0, int(math.floor((alpha / 2.0) * len(boot_means))) - 1)
    hi_idx = min(len(boot_means) - 1, int(math.ceil((1.0 - alpha / 2.0) * len(boot_means))))
    return {
        "mean": point,
        "ci_low": float(boot_means[lo_idx]),
        "ci_high": float(boot_means[hi_idx]),
        "n": float(n),
    }


def compute_confidence_intervals(
    samples: list[dict[str, Any]],
    *,
    ks: list[int],
    n_boot: int = 1000,
) -> dict[str, dict[str, float]]:
    """对关键指标做单题级 bootstrap, 输出 95% CI.

    覆盖: retrieval 指标 / citations_coverage / gate_block_rate /
    sentence_support_rate / numeric_consistency_score / citation_precision.
    samples 需已由 run.py 附加 sentence_support / domain_consistency 单题明细.
    """
    clean_ks = sorted({int(k) for k in ks if int(k) > 0}) or [1, 3, 5]
    series: dict[str, list[float]] = {}

    # retrieval 指标: 复用单题计算 (键名与 report["metrics"] 保持一致, 供 gate 查找)
    per_sample_retrieval = [_compute_single_retrieval_metrics(sample, clean_ks) for sample in samples]
    for row in per_sample_retrieval:
        for name, value in row.items():
            series.setdefault(str(name), []).append(_to_float(value))

    # citations_coverage / gate_block: 单题 0/1
    from riskagent_agenticrag.evaluation.citations import is_valid_citation

    citation_flags: list[float] = []
    gate_flags: list[float] = []
    for sample in samples:
        explicit_valid_count = sample.get("valid_citation_count")
        try:
            has_valid = int(explicit_valid_count) > 0
        except (TypeError, ValueError):
            citations = sample.get("citations")
            if not isinstance(citations, list):
                citations = []
            has_valid = any(
                isinstance(c, dict) and is_valid_citation(c) for c in citations
            )
        citation_flags.append(1.0 if has_valid else 0.0)
        gate_flags.append(0.0 if str(sample.get("status") or "") == "ok" else 1.0)
    series["citations_coverage"] = citation_flags
    series["gate_block_rate"] = gate_flags

    # sentence_support / citation_precision: 单题明细 (sentence_support_rate 为题级均值口径)
    support_rates: list[float] = []
    precision_scores: list[float] = []
    for sample in samples:
        detail = sample.get("sentence_support")
        if isinstance(detail, dict):
            total_sentences = detail.get("total_sentences")
            supported = detail.get("supported_sentences_count")
            try:
                if int(total_sentences) > 0:
                    support_rates.append(float(supported) / float(int(total_sentences)))
            except (TypeError, ValueError):
                pass
            precision = detail.get("citation_precision")
            try:
                precision_scores.append(float(precision))
            except (TypeError, ValueError):
                pass
    if support_rates:
        series["sentence_support_rate"] = support_rates
    if precision_scores:
        series["citation_precision"] = precision_scores

    # numeric_consistency: 单题明细
    numeric_scores: list[float] = []
    for sample in samples:
        domain = sample.get("domain_consistency")
        if isinstance(domain, dict):
            numeric = domain.get("numeric")
            if isinstance(numeric, dict):
                score = numeric.get("score")
                try:
                    numeric_scores.append(float(score))
                except (TypeError, ValueError):
                    pass
    if numeric_scores:
        series["numeric_consistency_score"] = numeric_scores

    out: dict[str, dict[str, float]] = {}
    for name, values in series.items():
        ci = bootstrap_mean_ci(values, n_boot=n_boot)
        if ci is not None:
            out[name] = ci
    return out
