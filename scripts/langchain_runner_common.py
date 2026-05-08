#!/usr/bin/env python3

import json
import re
from typing import Any, Callable, Optional

from ai_contract import RunnerFailure


PatchOpsNormalizer = Callable[[list[dict[str, Any]]], list[dict[str, Any]]]
RETRYABLE_HTTP_STATUS_CODES = {408, 409, 500, 502, 503, 504}
QUOTA_ERROR_CODES = {"insufficient_quota", "billing_hard_limit_reached"}
QUOTA_MESSAGE_TOKENS = (
    "insufficient quota",
    "billing hard limit",
    "insufficient balance",
    "balance insufficient",
    "余额不足",
    "账户余额不足",
)


def normalize_langchain_output(
    output: Any,
    *,
    runner_label: str = "LangChain runner",
) -> dict[str, Any]:
    if isinstance(output, dict):
        return output
    if hasattr(output, "model_dump"):
        dumped = output.model_dump()
        if isinstance(dumped, dict):
            return dumped
    raise RunnerFailure(
        category="schema_error",
        message=(
            f"{runner_label} returned unsupported structured output type: "
            f"{type(output).__name__}"
        ),
        retryable=False,
    )


def should_use_plain_json_fallback(exc: RunnerFailure) -> bool:
    return exc.category == "schema_error" and (
        "unsupported structured output type" in exc.message
    )


def invoke_plain_json_fallback(
    llm,
    messages,
    *,
    invalid_json_message: str = "LangChain model did not return valid JSON: {error}",
    no_text_message: str = (
        "LangChain model returned no textual content that could be parsed as JSON"
    ),
) -> dict[str, Any]:
    response = llm.invoke(messages)
    text = extract_response_text(response, no_text_message=no_text_message)
    try:
        return json.loads(strip_code_fence(text))
    except json.JSONDecodeError as exc:
        raise RunnerFailure(
            category="parse_error",
            message=invalid_json_message.format(error=exc),
            retryable=False,
        ) from exc


def extract_response_text(response: Any, *, no_text_message: str) -> str:
    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
                continue
            if isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
                    continue
            text = getattr(item, "text", None)
            if isinstance(text, str):
                parts.append(text)
        if parts:
            return "\n".join(parts)
    raise RunnerFailure(
        category="parse_error",
        message=no_text_message,
        retryable=False,
    )


def strip_code_fence(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```") and stripped.endswith("```"):
        lines = stripped.splitlines()
        if len(lines) >= 3:
            return "\n".join(lines[1:-1]).strip()
    return stripped


def classify_langchain_runtime_failure(
    exc: Exception,
    *,
    runner_label: str,
) -> RunnerFailure:
    detail = str(exc).strip() or type(exc).__name__
    combined = f"{type(exc).__name__} {detail}".lower()

    if "timeout" in combined or "timed out" in combined:
        return RunnerFailure(
            category="timeout",
            message=f"{runner_label} failed: {detail}",
            retryable=True,
        )

    if any(
        token in combined
        for token in (
            "connection error",
            "connectionerror",
            "connect error",
            "apiconnectionerror",
            "connection refused",
            "connection reset",
            "connection aborted",
            "network is unreachable",
            "temporary failure in name resolution",
            "name or service not known",
            "nodename nor servname provided",
            "failed to resolve",
            "dns",
        )
    ):
        return RunnerFailure(
            category="network",
            message=f"{runner_label} failed: {detail}",
            retryable=True,
        )

    http_failure = classify_http_like_runtime_failure(
        exc,
        runner_label=runner_label,
        detail=detail,
    )
    if http_failure is not None:
        return http_failure

    return RunnerFailure(
        category="runner_error",
        message=f"{runner_label} failed: {detail}",
        retryable=False,
    )


def classify_http_like_runtime_failure(
    exc: Exception,
    *,
    runner_label: str,
    detail: str,
) -> Optional[RunnerFailure]:
    status_code = extract_exception_status_code(exc)
    if status_code is None:
        return None

    payload = extract_exception_payload(exc)
    message = extract_http_error_message(payload) or detail or "HTTP error"
    retry_after = extract_exception_retry_after(exc)
    error_code = extract_http_error_code(payload)
    error_type = extract_http_error_type(payload)

    if status_code == 401:
        return RunnerFailure(
            category="auth",
            message=f"{runner_label} failed: {message}",
            retryable=False,
            status_code=status_code,
        )
    if status_code == 403:
        return RunnerFailure(
            category="permission",
            message=f"{runner_label} failed: {message}",
            retryable=False,
            status_code=status_code,
        )
    if status_code == 429:
        if is_quota_error_signal(
            error_code=error_code,
            error_type=error_type,
            message=message,
        ):
            return RunnerFailure(
                category="quota",
                message=f"{runner_label} failed: {message}",
                retryable=False,
                status_code=status_code,
                retry_after=retry_after,
            )
        return RunnerFailure(
            category="rate_limit",
            message=f"{runner_label} failed: {message}",
            retryable=True,
            status_code=status_code,
            retry_after=retry_after,
        )
    if status_code in {400, 404, 422}:
        category = (
            "quota"
            if is_quota_error_signal(
                error_code=error_code,
                error_type=error_type,
                message=message,
            )
            else "invalid_request"
        )
        return RunnerFailure(
            category=category,
            message=f"{runner_label} failed: {message}",
            retryable=False,
            status_code=status_code,
        )
    if status_code in RETRYABLE_HTTP_STATUS_CODES:
        return RunnerFailure(
            category="server_error",
            message=f"{runner_label} failed: {message}",
            retryable=True,
            status_code=status_code,
            retry_after=retry_after,
        )
    return RunnerFailure(
        category="http_error",
        message=f"{runner_label} failed: {message}",
        retryable=False,
        status_code=status_code,
    )


def extract_exception_status_code(exc: Exception) -> Optional[int]:
    status_code = getattr(exc, "status_code", None)
    if isinstance(status_code, int):
        return status_code
    response = getattr(exc, "response", None)
    response_status = getattr(response, "status_code", None)
    if isinstance(response_status, int):
        return response_status
    return None


def extract_exception_payload(exc: Exception) -> Optional[dict[str, Any]]:
    for candidate in (
        getattr(exc, "body", None),
        extract_response_payload(getattr(exc, "response", None)),
    ):
        payload = coerce_json_object(candidate)
        if payload is not None:
            return payload
    return None


def extract_response_payload(response: Any) -> Any:
    if response is None:
        return None
    json_method = getattr(response, "json", None)
    if callable(json_method):
        try:
            return json_method()
        except Exception:
            pass
    text = getattr(response, "text", None)
    if isinstance(text, str):
        return text
    return None


def coerce_json_object(value: Any) -> Optional[dict[str, Any]]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return None
        return parsed if isinstance(parsed, dict) else None
    return None


def extract_http_error_message(payload: Optional[dict[str, Any]]) -> Optional[str]:
    return extract_http_error_field(payload, "message")


def extract_http_error_code(payload: Optional[dict[str, Any]]) -> Optional[str]:
    return extract_http_error_field(payload, "code")


def extract_http_error_type(payload: Optional[dict[str, Any]]) -> Optional[str]:
    return extract_http_error_field(payload, "type")


def extract_http_error_field(
    payload: Optional[dict[str, Any]],
    field_name: str,
) -> Optional[str]:
    if not payload:
        return None
    error = payload.get("error")
    if isinstance(error, dict):
        value = error.get(field_name)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def is_quota_error_signal(
    *,
    error_code: Optional[str],
    error_type: Optional[str],
    message: str,
) -> bool:
    code = (error_code or "").strip().lower()
    if code in QUOTA_ERROR_CODES:
        return True
    error_type_lower = (error_type or "").strip().lower()
    if error_type_lower in QUOTA_ERROR_CODES:
        return True
    message_lower = message.lower()
    return any(token in message_lower for token in QUOTA_MESSAGE_TOKENS)


def extract_exception_retry_after(exc: Exception) -> Optional[float]:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers is None:
        return None
    if isinstance(headers, dict):
        value = headers.get("Retry-After")
    else:
        getter = getattr(headers, "get", None)
        value = getter("Retry-After") if callable(getter) else None
    return parse_retry_after(value)


def parse_retry_after(value: Optional[str]) -> Optional[float]:
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def normalize_contract_response(
    *,
    contract_response: dict[str, Any],
    request_payload: dict[str, Any],
    provider: str,
    model: str,
    patch_ops_normalizer: Optional[
        Callable[[list[dict[str, Any]]], list[dict[str, Any]]]
    ] = None,
) -> dict[str, Any]:
    normalized = coerce_contract_response(
        contract_response=contract_response,
        request_payload=request_payload,
        provider=provider,
        model=model,
    )
    normalized = normalize_expand_like_patch(
        contract_response=normalized,
        request_payload=request_payload,
        patch_ops_normalizer=patch_ops_normalizer,
    )
    synthesize_direct_evidence_from_cited_evidence(
        contract_response=normalized,
        request_payload=request_payload,
    )
    patch = normalized.get("patch")
    if isinstance(patch, dict):
        normalized["summary"] = patch.get("summary")
    return normalized


def coerce_contract_response(
    *,
    contract_response: dict[str, Any],
    request_payload: dict[str, Any],
    provider: str,
    model: str,
) -> dict[str, Any]:
    patch = contract_response.get("patch")
    if not isinstance(patch, dict):
        patch = {}
        contract_response["patch"] = patch
    patch.setdefault("version", request_payload["contract"]["patch_version"])
    patch.setdefault("ops", [])
    if isinstance(patch.get("ops"), list):
        inferred_type_count = 0
        coerced_ops = []
        for item in patch["ops"]:
            coerced_item = coerce_patch_op(item)
            if (
                isinstance(item, dict)
                and not item.get("type")
                and isinstance(coerced_item, dict)
                and coerced_item.get("type")
            ):
                inferred_type_count += 1
            coerced_ops.append(coerced_item)
        patch["ops"] = coerced_ops
        if inferred_type_count:
            append_runner_note(
                contract_response,
                f"runner_normalized:inferred_patch_op_types={inferred_type_count}",
            )

    contract_response.setdefault("version", request_payload["contract"]["version"])
    contract_response.setdefault("kind", request_payload["contract"]["response_kind"])
    contract_response.setdefault("capability", request_payload["capability"])
    contract_response.setdefault("request_node_id", request_payload["target_node"]["id"])
    contract_response.setdefault("status", "ok")
    contract_response.setdefault("summary", patch.get("summary"))
    contract_response.setdefault(
        "generator",
        {
            "provider": provider,
            "model": model,
            "run_id": None,
        },
    )
    contract_response.setdefault("notes", [])

    explanation = contract_response.get("explanation")
    if isinstance(explanation, dict):
        explanation["direct_evidence"] = coerce_direct_evidence(
            explanation.get("direct_evidence"),
            request_payload,
        )
        inferred_suggestions = explanation.get("inferred_suggestions")
        if not isinstance(inferred_suggestions, list):
            inferred_suggestions = []
        else:
            inferred_suggestions = [
                item for item in inferred_suggestions if isinstance(item, str) and item.strip()
            ]
        explanation["inferred_suggestions"] = inferred_suggestions

    return contract_response


def append_runner_note(contract_response: dict[str, Any], note: str) -> None:
    notes = contract_response.setdefault("notes", [])
    if not isinstance(notes, list):
        notes = []
        contract_response["notes"] = notes
    if note not in notes:
        notes.append(note)


def coerce_direct_evidence(
    value: Any,
    request_payload: dict[str, Any],
) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []

    lookup = build_evidence_lookup(request_payload)
    coerced = []
    for item in value:
        if not isinstance(item, dict):
            continue
        source_id = item.get("source_id")
        chunk_id = item.get("chunk_id")
        fallback = lookup.get((source_id, chunk_id)) or lookup.get(chunk_id) or {}
        source_id = source_id or fallback.get("source_id")
        chunk_id = chunk_id or fallback.get("chunk_id")
        if not source_id or not chunk_id:
            continue
        source_name = item.get("source_name") or fallback.get("source_name") or source_id
        label = item.get("label", fallback.get("label"))
        start_line = coerce_line_number(item.get("start_line"), fallback.get("start_line"))
        end_line = coerce_line_number(item.get("end_line"), fallback.get("end_line"), start_line)
        why_it_matters = (
            item.get("why_it_matters")
            or "This cited chunk supports the proposed patch."
        )
        coerced.append(
            {
                "source_id": source_id,
                "source_name": source_name,
                "chunk_id": chunk_id,
                "label": label,
                "start_line": start_line,
                "end_line": end_line,
                "why_it_matters": why_it_matters,
            }
        )
    return coerced


def iter_cited_evidence_chunks(
    request_payload: dict[str, Any],
):
    for source in request_payload.get("cited_evidence") or []:
        if not isinstance(source, dict):
            continue
        source_id = source.get("source_id")
        if not source_id:
            continue
        source_name = source.get("original_name")
        for chunk in source.get("chunks") or []:
            if isinstance(chunk, dict):
                yield source_id, source_name, chunk


def build_evidence_lookup(request_payload: dict[str, Any]) -> dict[Any, dict[str, Any]]:
    lookup: dict[Any, dict[str, Any]] = {}
    for source_id, source_name, chunk in iter_cited_evidence_chunks(request_payload):
        payload = {
            "source_id": source_id,
            "source_name": source_name,
            "chunk_id": chunk.get("chunk_id"),
            "label": chunk.get("label"),
            "start_line": chunk.get("start_line"),
            "end_line": chunk.get("end_line"),
        }
        lookup[(source_id, chunk.get("chunk_id"))] = payload
        if chunk.get("chunk_id"):
            lookup[chunk.get("chunk_id")] = payload
    return lookup


def synthesize_direct_evidence_from_cited_evidence(
    *,
    contract_response: dict[str, Any],
    request_payload: dict[str, Any],
) -> None:
    explanation = contract_response.get("explanation")
    if not isinstance(explanation, dict):
        return

    notes = contract_response.get("notes")
    if not isinstance(notes, list) or not any(
        note in notes
        for note in (
            "runner_normalized:fallback_scaffold_ops",
            "runner_normalized:derived_patch_ops_from_explanation",
        )
    ):
        return

    if explanation.get("direct_evidence"):
        return

    lookup = build_evidence_lookup(request_payload)
    if not lookup:
        return

    target_title = (
        request_payload.get("target_node", {}).get("title") or "the current node"
    )
    synthesized = []
    seen: set[tuple[str, str]] = set()
    for source_id, source_name, chunk in iter_cited_evidence_chunks(request_payload):
        chunk_id = chunk.get("chunk_id")
        if not chunk_id:
            continue
        key = (source_id, chunk_id)
        if key in seen:
            continue
        seen.add(key)
        fallback = lookup.get(key) or {}
        start_line = coerce_line_number(
            chunk.get("start_line"),
            fallback.get("start_line"),
        )
        end_line = coerce_line_number(
            chunk.get("end_line"),
            fallback.get("end_line"),
            start_line,
        )
        synthesized.append(
            {
                "source_id": source_id,
                "source_name": source_name or source_id,
                "chunk_id": chunk_id,
                "label": chunk.get("label", fallback.get("label")),
                "start_line": start_line,
                "end_line": end_line,
                "why_it_matters": (
                    f'This chunk is already cited on "{target_title}" and should '
                    "be treated as direct support if the scaffolded draft depends on it."
                ),
            }
        )

    if synthesized:
        explanation["direct_evidence"] = synthesized
        append_runner_note(
            contract_response,
            "runner_normalized:synthesized_direct_evidence_from_cited_evidence",
        )


def coerce_line_number(
    value: Any,
    fallback: Any,
    secondary_fallback: int = 0,
) -> int:
    if isinstance(value, int):
        return value
    if isinstance(fallback, int):
        return fallback
    return secondary_fallback


def coerce_patch_op(item: Any) -> Any:
    if not isinstance(item, dict):
        return item
    if item.get("type"):
        return item

    inferred_type = infer_patch_op_type(item)
    if inferred_type:
        item = dict(item)
        item["type"] = inferred_type
    return item


def infer_patch_op_type(item: dict[str, Any]) -> Optional[str]:
    if "parent_id" in item and "title" in item:
        return "add_node"
    if "id" in item and "parent_id" in item:
        return "move_node"
    if "id" in item and any(key in item for key in ("title", "body", "kind")):
        return "update_node"
    if "id" in item:
        return "delete_node"
    if "node_id" in item and "source_id" in item:
        return "attach_source"
    if "node_id" in item and "chunk_id" in item and any(
        key in item for key in ("citation_kind", "rationale")
    ):
        return "cite_source_chunk"
    if "node_id" in item and "chunk_id" in item:
        return "attach_source_chunk"
    return None


def normalize_expand_like_patch(
    *,
    contract_response: dict[str, Any],
    request_payload: dict[str, Any],
    patch_ops_normalizer: Optional[
        Callable[[list[dict[str, Any]]], list[dict[str, Any]]]
    ] = None,
) -> dict[str, Any]:
    capability = request_payload.get("capability")
    if capability not in {"expand", "explore"}:
        return contract_response

    patch = contract_response.get("patch")
    if not isinstance(patch, dict):
        return contract_response

    target_node = request_payload.get("target_node") or {}
    target_id = target_node.get("id") or "root"
    normalized_ops = []
    raw_ops = patch.get("ops")
    if isinstance(raw_ops, list):
        for item in raw_ops:
            normalized = normalize_expand_like_op(item=item, target_id=target_id)
            if normalized is not None:
                normalized_ops.append(normalized)

    if not normalized_ops:
        normalized_ops = derive_patch_ops_from_explanation(
            contract_response=contract_response,
            request_payload=request_payload,
        )
        if normalized_ops:
            append_runner_note(
                contract_response,
                "runner_normalized:derived_patch_ops_from_explanation",
            )
        else:
            normalized_ops = fallback_scaffold_ops(request_payload)
            append_runner_note(contract_response, "runner_normalized:fallback_scaffold_ops")

    if patch_ops_normalizer is not None:
        normalized_ops = patch_ops_normalizer(normalized_ops)
        if not normalized_ops:
            normalized_ops = derive_patch_ops_from_explanation(
                contract_response=contract_response,
                request_payload=request_payload,
            )
            if normalized_ops:
                append_runner_note(
                    contract_response,
                    "runner_normalized:derived_patch_ops_from_explanation",
                )
            else:
                normalized_ops = fallback_scaffold_ops(request_payload)
                append_runner_note(
                    contract_response,
                    "runner_normalized:fallback_scaffold_ops",
                )
    else:
        normalized_ops = normalize_patch_ops_for_quality(
            normalized_ops,
            request_payload=request_payload,
        )

    patch["ops"] = normalized_ops
    patch["summary"] = normalize_patch_summary(
        patch.get("summary"),
        request_payload=request_payload,
        patch_ops=patch["ops"],
    )
    contract_response["summary"] = patch["summary"]
    return contract_response


def normalize_expand_like_op(*, item: Any, target_id: str) -> Optional[dict[str, Any]]:
    if not isinstance(item, dict):
        return None

    op_type = item.get("type")
    if op_type == "add_node":
        normalized = dict(item)
        normalized.setdefault("parent_id", target_id)
        return normalized

    if op_type == "update_node":
        op_id = item.get("id")
        if op_id == target_id:
            return dict(item)
        title = item.get("title") or humanize_node_id(op_id) or "New Branch"
        return {
            "type": "add_node",
            "parent_id": target_id,
            "title": title,
            "kind": item.get("kind"),
            "body": item.get("body"),
        }

    if isinstance(op_type, str) and op_type.strip():
        return dict(item)

    return None


def derive_patch_ops_from_explanation(
    *,
    contract_response: dict[str, Any],
    request_payload: dict[str, Any],
) -> list[dict[str, Any]]:
    explanation = contract_response.get("explanation")
    if not isinstance(explanation, dict):
        return []

    target_node = request_payload.get("target_node") or {}
    target_id = target_node.get("id") or "root"
    target_title = str(target_node.get("title") or "").strip()
    existing_titles = {
        str(title).strip().lower()
        for title in target_node.get("child_titles") or []
        if str(title).strip()
    }
    inferred_suggestions = explanation.get("inferred_suggestions")
    candidate_texts = []
    if isinstance(inferred_suggestions, list):
        candidate_texts.extend(
            item.strip() for item in inferred_suggestions if isinstance(item, str) and item.strip()
        )
    rationale = explanation.get("rationale_summary")
    if isinstance(rationale, str) and rationale.strip():
        candidate_texts.append(rationale.strip())

    titles = []
    seen = set()
    for text in candidate_texts:
        for title in [
            *extract_quoted_branch_titles(text),
            *extract_unquoted_branch_titles(text),
        ]:
            normalized_title = normalize_branch_title(title, target_title)
            title_key = normalized_title.lower()
            if not normalized_title or title_key in seen or title_key in existing_titles:
                continue
            if target_title and title_key == target_title.lower():
                continue
            seen.add(title_key)
            titles.append((normalized_title, text))
            if len(titles) >= 5:
                break
        if len(titles) >= 5:
            break

    normalized_ops = []
    for index, (title, source_text) in enumerate(titles):
        item = {
            "type": "add_node",
            "parent_id": target_id,
            "title": title,
            "kind": fallback_kind_for_request(request_payload),
            "body": source_text,
            "position": index,
        }
        item["kind"] = normalize_branch_kind(item, request_payload=request_payload)
        item["body"] = normalize_branch_body(item.get("body"), title, target_title)
        normalized_ops.append(item)
    return normalized_ops


QUOTED_TITLE_PATTERN = re.compile(
    r"[\"'“”‘’「」『』]([^\"'“”‘’「」『』]{2,80})[\"'“”‘’「」『』]"
)
CJK_TOPIC_PATTERN = re.compile(
    r"[\u4e00-\u9fff]{2,12}(?:时代|阶段|影响|议题|问题|应用|脉络|治理|风险|路径|场景|趋势|机制|概念|方法|证据|行动|决策|约束|机会|转折|演进)"
)
CJK_TOPIC_GROUP_PATTERN = re.compile(
    r"(?:按|覆盖(?:当前)?)([\u4e00-\u9fff与和及以及、，,]{2,40})(?:拆分|展开|覆盖|$)"
)


def extract_quoted_branch_titles(text: str) -> list[str]:
    titles = []
    for match in QUOTED_TITLE_PATTERN.finditer(text):
        title = match.group(1).strip()
        if title:
            titles.append(title)
    return titles


def extract_unquoted_branch_titles(text: str) -> list[str]:
    titles = []
    for match in CJK_TOPIC_GROUP_PATTERN.finditer(text):
        titles.extend(split_cjk_title_group(match.group(1)))
    titles.extend(CJK_TOPIC_PATTERN.findall(text))
    return titles


def split_cjk_title_group(value: str) -> list[str]:
    return [
        item.strip()
        for item in re.split(r"(?:以及|与|和|及|、|，|,)", value)
        if item.strip()
    ]


def fallback_scaffold_ops(request_payload: dict[str, Any]) -> list[dict[str, Any]]:
    target_node = request_payload.get("target_node") or {}
    target_id = target_node.get("id") or "root"
    target_title = target_node.get("title") or target_id
    capability = request_payload.get("capability")
    explore_by = request_payload.get("explore_by")

    if capability == "explore":
        title_sets = {
            "risk": ["Risk Triggers", "Failure Modes", "Mitigations"],
            "question": ["Clarifying Questions", "Unknowns", "Tests To Run"],
            "action": ["Immediate Actions", "Dependencies", "Execution Order"],
            "evidence": ["Direct Support", "Evidence Gaps", "Counterpoints"],
        }
        titles = title_sets.get(explore_by, ["Important Angles", "Open Questions", "Next Moves"])
    else:
        titles = fallback_expand_titles(str(target_title))

    return [
        {
            "type": "add_node",
            "parent_id": target_id,
            "title": normalize_branch_title(title, str(target_title)),
            "kind": fallback_kind_for_request(request_payload),
            "body": None,
        }
        for title in titles
    ]


def fallback_expand_titles(target_title: str) -> list[str]:
    if contains_cjk(target_title):
        if "发展" in target_title:
            return ["历史阶段", "关键转折", "未来趋势"]
        return [
            f"{target_title}脉络",
            f"{target_title}关键影响",
            f"{target_title}后续议题",
        ]
    return [
        f"{target_title} Context",
        f"{target_title} Key Angles",
        f"{target_title} Follow-ups",
    ]


def contains_cjk(value: str) -> bool:
    return re.search(r"[\u4e00-\u9fff]", value) is not None


def build_fallback_summary(request_payload: dict[str, Any]) -> str:
    capability = request_payload.get("capability") or "expand"
    target_node = request_payload.get("target_node") or {}
    target_title = target_node.get("title") or target_node.get("id") or "target node"
    if capability == "explore":
        explore_by = request_payload.get("explore_by") or "one angle"
        return f"Explore {target_title} by {explore_by}"
    return f"Expand {target_title}"


def humanize_node_id(value: Any) -> Optional[str]:
    if not isinstance(value, str) or not value.strip():
        return None
    pieces = [piece for piece in value.replace("_", "-").split("-") if piece]
    if not pieces:
        return None
    return " ".join(piece.capitalize() for piece in pieces)


def normalize_patch_ops_for_quality(
    ops: list[dict[str, Any]],
    *,
    request_payload: dict[str, Any],
) -> list[dict[str, Any]]:
    target_node = request_payload.get("target_node") or {}
    target_title = target_node.get("title") or "target node"
    normalized = []
    for index, item in enumerate(ops):
        if not isinstance(item, dict):
            continue
        op_type = item.get("type")
        if op_type != "add_node":
            normalized.append(item)
            continue
        title = normalize_branch_title(item.get("title"), target_title)
        body = normalize_branch_body(item.get("body"), title, target_title)
        kind = normalize_branch_kind(item, request_payload=request_payload)
        normalized_item = dict(item)
        normalized_item["title"] = title
        normalized_item["body"] = body
        normalized_item["kind"] = kind
        if normalized_item.get("position") is None:
            normalized_item["position"] = index
        normalized.append(normalized_item)
    return normalized or fallback_scaffold_ops(request_payload)


def normalize_branch_title(value: Any, target_title: str) -> str:
    if not isinstance(value, str) or not value.strip():
        return "New Branch"
    title = value.strip().replace("\n", " ")
    if title.count(":") == 1 and len(title) > 42:
        title = title.split(":", 1)[0].strip()
    title = title.rstrip(".")
    words = title.split()
    if len(words) > 8:
        title = " ".join(words[:6])
    if len(title) > 64:
        title = title[:64].rstrip(" -,:;")
    if title.lower() == target_title.lower():
        title = f"{title} Detail"
    return title or "New Branch"


def normalize_branch_body(
    value: Any,
    title: str,
    target_title: str,
) -> Optional[str]:
    if not isinstance(value, str) or not value.strip():
        return None
    body = " ".join(value.strip().split())
    body = body.rstrip(".")
    for separator in (". ", "; ", " - "):
        if separator in body:
            body = body.split(separator, 1)[0]
            break
    if len(body) > 140:
        body = body[:140].rstrip(" ,;:-")
    if body.lower() == title.lower() or body.lower() == target_title.lower():
        return None
    return body or None


def normalize_branch_kind(
    item: dict[str, Any],
    *,
    request_payload: dict[str, Any],
) -> str:
    title = str(item.get("title") or "").lower()
    body = str(item.get("body") or "").lower()
    explore_by = request_payload.get("explore_by")
    target_node = request_payload.get("target_node") or {}
    target_title = str(target_node.get("title") or "").lower()
    target_body = str(target_node.get("body") or "").lower()
    branch_text = " ".join([title, body]).lower()
    combined = " ".join([title, body, target_title, target_body]).lower()
    target_context = " ".join([target_title, target_body])
    plan_context = any(
        token in target_context
        for token in ("milestone", "step", "plan", "deliver", "task", "execution")
    )
    research_context = any(
        token in target_context
        for token in (
            "finding",
            "research",
            "study",
            "evidence",
            "confidence",
            "synthesis",
            "claim",
        )
    )
    target_is_question = target_node.get("kind") == "question" or any(
        token in target_title for token in ("question", "unknown", "uncertaint")
    )

    if explore_by == "question" or target_is_question or any(
        token in branch_text
        for token in ("question", "unknown", "uncertaint", "check", "clarify")
    ):
        return "question"
    if research_context and not any(
        token in combined for token in ("question", "unknown", "uncertaint")
    ):
        return "evidence"
    if explore_by == "action" or plan_context or any(
        token in combined
        for token in ("action", "step", "milestone", "task", "deliver", "plan", "execution")
    ):
        return "action"
    if explore_by == "evidence" or any(
        token in combined
        for token in ("evidence", "support", "finding", "claim", "proof", "citation")
    ):
        return "evidence"
    if explore_by == "risk" or any(
        token in combined
        for token in ("risk", "failure", "mitigation", "dependency", "blocker")
    ):
        return "topic"
    raw_kind = item.get("kind")
    if isinstance(raw_kind, str) and raw_kind.strip():
        return raw_kind
    return fallback_kind_for_request(request_payload)


def fallback_kind_for_request(request_payload: dict[str, Any]) -> str:
    explore_by = request_payload.get("explore_by")
    if explore_by == "question":
        return "question"
    if explore_by == "action":
        return "action"
    if explore_by == "evidence":
        return "evidence"

    target_node = request_payload.get("target_node") or {}
    combined = " ".join(
        [
            str(target_node.get("title") or "").lower(),
            str(target_node.get("body") or "").lower(),
        ]
    )
    if any(token in combined for token in ("milestone", "step", "plan", "deliver", "task")):
        return "action"
    if any(token in combined for token in ("finding", "research", "evidence", "study")):
        return "evidence"
    if any(token in combined for token in ("question", "unknown", "uncertaint")):
        return "question"
    return "topic"


def normalize_patch_summary(
    value: Any,
    *,
    request_payload: dict[str, Any],
    patch_ops: list[dict[str, Any]],
) -> str:
    target_node = request_payload.get("target_node") or {}
    target_title = target_node.get("title") or target_node.get("id") or "target node"
    capability = request_payload.get("capability") or "expand"
    count = len(patch_ops)

    if isinstance(value, str) and value.strip():
        summary = " ".join(value.strip().split())
        if len(summary) > 96:
            summary = summary[:96].rstrip(" ,;:-")
    else:
        summary = build_fallback_summary(request_payload)

    if capability == "explore":
        explore_by = request_payload.get("explore_by") or "one angle"
        return f"Explore {target_title} by {explore_by} with {count} branches"
    return f"Expand {target_title} with {count} branches"


__all__ = [
    "coerce_contract_response",
    "coerce_direct_evidence",
    "invoke_plain_json_fallback",
    "normalize_contract_response",
    "normalize_expand_like_patch",
    "normalize_langchain_output",
    "should_use_plain_json_fallback",
]
