from __future__ import annotations

import html
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st

from agent import AgentRun, ResearchAgent
from env_loader import load_lab_env
from providers import make_provider
from tools import load_tool_declarations, to_openai_tools


ROOT = Path(__file__).parent
ARTIFACTS_DIR = ROOT / "artifacts"
DATA_DIR = ROOT / "data"
RUNS_DIR = ROOT / "runs"
TRANSCRIPT_DIR = ROOT / "transcripts"

DEFAULT_PROMPT = ARTIFACTS_DIR / "system_prompt.md"
DEFAULT_TOOLS = ARTIFACTS_DIR / "tools.yaml"
SUITES = {
    "base": DATA_DIR / "eval_base.json",
    "group": DATA_DIR / "eval_group.json",
    "extension": DATA_DIR / "eval_research_extension.json",
    "cross": DATA_DIR / "eval_cross.json",
}

load_lab_env(ROOT)
RUNS_DIR.mkdir(exist_ok=True)
TRANSCRIPT_DIR.mkdir(exist_ok=True)


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def list_run_files() -> list[Path]:
    return sorted(RUNS_DIR.glob("*.json"), key=lambda item: item.stat().st_mtime, reverse=True)


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_cases(path: Path) -> list[dict[str, Any]]:
    data = load_json(path)
    return data.get("cases", [])


def summarize_failures(run: dict[str, Any]) -> list[dict[str, Any]]:
    failures = []
    for item in run.get("results", []):
        result = item.get("result", {})
        if result.get("passed"):
            continue
        failures.append(
            {
                "id": item.get("id"),
                "failure_type": result.get("failure_type"),
                "observed": result.get("observed_mismatch"),
                "failures": "; ".join(result.get("failures", [])),
                "actual_tool_calls": result.get("actual_tool_calls", []),
            }
        )
    return failures


def run_eval_command(
    *,
    version: str,
    provider: str,
    model: str,
    suite: str,
    system_prompt: Path,
    tools: Path,
    eval_cases: Path,
    timeout_seconds: int,
) -> tuple[subprocess.CompletedProcess[str], Path | None]:
    before = {path.name for path in list_run_files()}
    command = [
        sys.executable,
        "run_eval.py",
        "--phase",
        "B",
        "--suite",
        suite,
        "--version",
        version,
        "--provider",
        provider,
        "--system-prompt",
        rel(system_prompt),
        "--tools",
        rel(tools),
        "--eval-cases",
        rel(eval_cases),
    ]
    if model.strip():
        command.extend(["--model", model.strip()])

    completed = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
    )
    after = list_run_files()
    new_runs = [path for path in after if path.name not in before]
    return completed, new_runs[0] if new_runs else (after[0] if after else None)


def build_agent(provider_name: str, model: str, system_prompt: Path, tools: Path) -> ResearchAgent:
    provider = make_provider(provider_name)
    prompt_text = system_prompt.read_text(encoding="utf-8")
    declarations = load_tool_declarations(tools)
    openai_tools = to_openai_tools(declarations)
    return ResearchAgent(
        provider,
        system_prompt=prompt_text,
        tools=openai_tools,
        model=model.strip() or None,
    )


def run_chat(messages: list[dict[str, str]], provider: str, model: str, prompt: Path, tools: Path, require_tool: bool) -> AgentRun:
    agent = build_agent(provider, model, prompt, tools)
    return agent.run(messages, tool_choice="required" if require_tool else None)


def save_transcript(messages: list[dict[str, str]], tool_logs: list[dict[str, Any]]) -> Path:
    timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
    path = TRANSCRIPT_DIR / f"streamlit_{timestamp}.transcript.json"
    payload = {
        "app": "research_agent_pipeline",
        "created_at_utc": timestamp,
        "messages": messages,
        "tool_logs": tool_logs,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def short_text(value: Any, limit: int = 420) -> str:
    text = "" if value is None else str(value).strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "..."


def render_badge(label: str, value: Any) -> str:
    return (
        "<span class='tool-badge'>"
        f"<span>{html.escape(label)}</span>"
        f"<strong>{html.escape(short_text(value, 80))}</strong>"
        "</span>"
    )


def render_args(args: dict[str, Any] | None) -> None:
    if not args:
        st.caption("No arguments")
        return
    badges = "".join(render_badge(key, value) for key, value in args.items())
    st.markdown(f"<div class='tool-badge-row'>{badges}</div>", unsafe_allow_html=True)


def render_item_card(item: dict[str, Any], index: int) -> None:
    title = item.get("title") or item.get("summary") or item.get("url") or f"Item {index + 1}"
    source_bits = [item.get("source"), item.get("date")]
    source = " | ".join(str(bit) for bit in source_bits if bit)
    summary = item.get("summary") or item.get("text") or item.get("content") or ""
    url = item.get("url")

    with st.container(border=True):
        st.markdown(f"**{html.escape(short_text(title, 180))}**")
        if source:
            st.caption(source)
        if summary and summary != title:
            st.write(short_text(summary, 700))
        if url:
            st.link_button("Open source", str(url))


def render_admissions_result(result: dict[str, Any], args: dict[str, Any]) -> None:
    institution = result.get("institution") or args.get("institution") or "Admissions"
    program = result.get("program") or args.get("program")
    year = result.get("year") or args.get("year")
    country = result.get("country") or args.get("country")
    items = result.get("items") or []

    st.markdown(
        f"""
        <div class='admission-hero'>
          <div>
            <span>Admissions brief</span>
            <h3>{html.escape(short_text(institution, 90))}</h3>
          </div>
          <strong>{len(items)} sources</strong>
        </div>
        """,
        unsafe_allow_html=True,
    )

    facts = []
    if program:
        facts.append(render_badge("Program", program))
    if year:
        facts.append(render_badge("Cycle", year))
    if country:
        facts.append(render_badge("Region", country))
    if result.get("query"):
        facts.append(render_badge("Query", result.get("query")))
    if facts:
        st.markdown(f"<div class='tool-badge-row'>{''.join(facts)}</div>", unsafe_allow_html=True)

    highlights = result.get("highlights") or []
    deadlines = result.get("deadlines") or []
    tuition = result.get("tuition") or []
    scholarships = result.get("scholarships") or []

    summary_cols = st.columns(3)
    summary_cols[0].metric("Deadlines found", len(deadlines))
    summary_cols[1].metric("Tuition hints", len(tuition))
    summary_cols[2].metric("Scholarship hints", len(scholarships))

    if highlights:
        with st.container(border=True):
            st.markdown("**Key notes**")
            for note in highlights[:4]:
                st.write(f"- {note}")

    detail_cols = st.columns(3)
    with detail_cols[0]:
        with st.container(border=True):
            st.markdown("**Deadlines**")
            if deadlines:
                for item in deadlines:
                    st.write(short_text(item, 240))
            else:
                st.caption("No deadline snippet found yet.")
    with detail_cols[1]:
        with st.container(border=True):
            st.markdown("**Tuition and fees**")
            if tuition:
                for item in tuition:
                    st.write(short_text(item, 240))
            else:
                st.caption("No tuition snippet found yet.")
    with detail_cols[2]:
        with st.container(border=True):
            st.markdown("**Scholarships**")
            if scholarships:
                for item in scholarships:
                    st.write(short_text(item, 240))
            else:
                st.caption("No scholarship snippet found yet.")

    st.markdown("**Sources to verify**")
    for item_index, item in enumerate(items[:6]):
        if not isinstance(item, dict):
            continue
        title = item.get("title") or item.get("url") or f"Source {item_index + 1}"
        url = item.get("url")
        source = item.get("source")
        summary = item.get("summary")
        official_score = item.get("official_score", 0)
        badges = [
            render_badge("Source", source or "unknown"),
            render_badge("Official signal", official_score),
        ]
        with st.container(border=True):
            st.markdown(f"**{short_text(title, 180)}**")
            st.markdown(f"<div class='tool-badge-row'>{''.join(badges)}</div>", unsafe_allow_html=True)
            if summary:
                st.write(short_text(summary, 650))
            hint_cols = st.columns(3)
            if item.get("deadline_hint"):
                hint_cols[0].caption("Deadline")
                hint_cols[0].write(short_text(item["deadline_hint"], 180))
            if item.get("tuition_hint"):
                hint_cols[1].caption("Tuition")
                hint_cols[1].write(short_text(item["tuition_hint"], 180))
            if item.get("scholarship_hint"):
                hint_cols[2].caption("Scholarship")
                hint_cols[2].write(short_text(item["scholarship_hint"], 180))
            if url:
                st.link_button("Open admissions source", str(url))


def status_for_result(entry: dict[str, Any]) -> tuple[str, str]:
    result = entry.get("result")
    if entry.get("error"):
        return "error", "Error"
    if isinstance(result, dict) and result.get("error"):
        return "error", "Error"
    if result in (None, "", [], {}):
        return "empty", "Empty"
    return "success", "Success"


def render_status_pill(status: str, label: str) -> str:
    return f"<span class='status-pill status-{html.escape(status)}'>{html.escape(label)}</span>"


def render_json_expander(title: str, payload: Any, *, expanded: bool = False) -> None:
    with st.expander(title, expanded=expanded):
        st.json(payload)


def render_kv_summary(data: dict[str, Any], keys: list[str]) -> None:
    badges = []
    for key in keys:
        value = data.get(key)
        if value not in (None, "", []):
            badges.append(render_badge(key, value))
    if badges:
        st.markdown(f"<div class='tool-badge-row'>{''.join(badges)}</div>", unsafe_allow_html=True)


def render_tool_calls(tool_calls: list[dict[str, Any]]) -> None:
    if not tool_calls:
        st.info("No tool calls yet.")
        return

    for index, call in enumerate(tool_calls, start=1):
        name = call.get("name", "tool")
        args = call.get("args") or {}

        with st.container(border=True):
            st.markdown(
                f"""
                <div class='tool-card-title'>
                  <span>Tool call #{index}</span>
                  <strong>{html.escape(name)}</strong>
                </div>
                """,
                unsafe_allow_html=True,
            )
            render_args(args)
            render_json_expander("Raw tool call JSON", call)


def render_generic_result_body(result: Any) -> None:
    if isinstance(result, dict):
        render_kv_summary(
            result,
            [
                "query",
                "screenname",
                "topic",
                "timeframe",
                "search_type",
                "limit",
                "total_results",
                "url",
                "status",
            ],
        )

        visible = {
            key: value
            for key, value in result.items()
            if key not in {"items", "error", "message"}
            and value not in (None, "", [])
        }

        if visible:
            with st.container(border=True):
                st.markdown("**Structured result**")
                for key, value in visible.items():
                    if isinstance(value, (dict, list)):
                        st.caption(key)
                        st.json(value)
                    else:
                        st.markdown(
                            f"<div class='result-row'><span>{html.escape(str(key))}</span><strong>{html.escape(short_text(value, 650))}</strong></div>",
                            unsafe_allow_html=True,
                        )
        else:
            st.caption("Tool returned no structured fields besides items.")
    else:
        st.write(short_text(result, 1200))


def render_items(items: list[Any]) -> None:
    st.markdown(f"**Returned items ({len(items)})**")

    for item_index, item in enumerate(items[:6]):
        if isinstance(item, dict):
            render_item_card(item, item_index)
        else:
            with st.container(border=True):
                st.write(short_text(item, 900))

    if len(items) > 6:
        st.caption(f"{len(items) - 6} more result(s) hidden. Open raw JSON to inspect all fields.")


def render_tool_results(tool_results: list[dict[str, Any]]) -> None:
    if not tool_results:
        st.info("No tool results yet.")
        return

    for index, entry in enumerate(tool_results, start=1):
        name = entry.get("tool", "tool")
        args = entry.get("args") or {}
        result = entry.get("result")
        status, status_label = status_for_result(entry)

        if isinstance(result, dict):
            error = result.get("error") or entry.get("error")
            items = result.get("items")
        else:
            error = entry.get("error")
            items = None

        with st.container(border=True):
            st.markdown(
                f"""
                <div class='tool-result-card'>
                  <div>
                    <div class='tool-result-eyebrow'>Tool result #{index}</div>
                    <div class='tool-result-name'>{html.escape(name)}</div>
                  </div>
                  {render_status_pill(status, status_label)}
                </div>
                """,
                unsafe_allow_html=True,
            )

            st.markdown("**Arguments**")
            render_args(args)

            if error:
                message = result.get("message") if isinstance(result, dict) else None
                st.error(f"{error}: {message or 'Tool execution failed.'}")
                render_json_expander("Raw result JSON", entry)
                continue

            if isinstance(result, dict) and result.get("tool") == "admissions_lookup":
                render_admissions_result(result, args)
                render_json_expander("Raw result JSON", entry)
                continue

            if isinstance(items, list) and items:
                render_kv_summary(
                    result if isinstance(result, dict) else {},
                    ["query", "screenname", "topic", "timeframe", "total_results", "url"],
                )
                render_items(items)
            elif isinstance(result, dict):
                render_generic_result_body(result)
            else:
                render_generic_result_body(result)

            render_json_expander("Raw result JSON", entry)


st.set_page_config(page_title="Research Agent Pipeline", page_icon="RA", layout="wide")

st.markdown(
    """
    <style>
      .tool-card-title {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
        margin-bottom: 0.65rem;
      }
      .tool-card-title span {
        color: rgba(250, 250, 250, 0.62);
        font-size: 0.86rem;
      }
      .tool-card-title strong {
        background: rgba(61, 148, 246, 0.16);
        border: 1px solid rgba(61, 148, 246, 0.28);
        border-radius: 999px;
        color: #9fcbff;
        padding: 0.2rem 0.6rem;
      }
      .tool-badge-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem;
        margin: 0.25rem 0 0.75rem;
      }
      .tool-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 999px;
        background: rgba(255, 255, 255, 0.045);
        padding: 0.24rem 0.58rem;
        max-width: 100%;
      }
      .tool-badge span {
        color: rgba(250, 250, 250, 0.58);
        font-size: 0.8rem;
      }
      .tool-badge strong {
        color: rgba(250, 250, 250, 0.92);
        font-size: 0.84rem;
        overflow-wrap: anywhere;
      }
      .admission-hero {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1rem;
        border: 1px solid rgba(66, 153, 225, 0.28);
        border-radius: 0.5rem;
        background:
          linear-gradient(135deg, rgba(66, 153, 225, 0.16), rgba(47, 133, 90, 0.12)),
          rgba(255, 255, 255, 0.035);
        padding: 1rem 1.1rem;
        margin: 0.35rem 0 0.85rem;
      }
      .admission-hero span {
        color: rgba(250, 250, 250, 0.68);
        font-size: 0.82rem;
        text-transform: uppercase;
        letter-spacing: 0;
      }
      .admission-hero h3 {
        margin: 0.1rem 0 0;
        font-size: 1.25rem;
      }
      .admission-hero strong {
        border-radius: 999px;
        background: rgba(255, 255, 255, 0.09);
        border: 1px solid rgba(255, 255, 255, 0.12);
        padding: 0.32rem 0.7rem;
        white-space: nowrap;
      }

      .tool-result-card {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 1rem;
        border: 1px solid rgba(255, 255, 255, 0.10);
        border-radius: 0.7rem;
        background:
          linear-gradient(135deg, rgba(61, 148, 246, 0.12), rgba(255, 255, 255, 0.025));
        padding: 0.85rem 0.95rem;
        margin-bottom: 0.8rem;
      }
      .tool-result-eyebrow {
        color: rgba(250, 250, 250, 0.56);
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.05rem;
      }
      .tool-result-name {
        color: rgba(250, 250, 250, 0.96);
        font-size: 1.1rem;
        font-weight: 700;
        margin-top: 0.12rem;
      }
      .status-pill {
        border-radius: 999px;
        padding: 0.24rem 0.66rem;
        font-size: 0.78rem;
        font-weight: 700;
        border: 1px solid rgba(255, 255, 255, 0.14);
        white-space: nowrap;
      }
      .status-success {
        color: #b7f7c4;
        background: rgba(34, 197, 94, 0.16);
        border-color: rgba(34, 197, 94, 0.28);
      }
      .status-error {
        color: #fecaca;
        background: rgba(239, 68, 68, 0.16);
        border-color: rgba(239, 68, 68, 0.28);
      }
      .status-empty {
        color: #fde68a;
        background: rgba(245, 158, 11, 0.16);
        border-color: rgba(245, 158, 11, 0.28);
      }
      .result-row {
        display: grid;
        grid-template-columns: minmax(100px, 170px) 1fr;
        gap: 0.75rem;
        border-bottom: 1px solid rgba(255, 255, 255, 0.07);
        padding: 0.42rem 0;
      }
      .result-row:last-child {
        border-bottom: none;
      }
      .result-row span {
        color: rgba(250, 250, 250, 0.58);
        font-size: 0.84rem;
      }
      .result-row strong {
        color: rgba(250, 250, 250, 0.92);
        font-size: 0.9rem;
        font-weight: 500;
        overflow-wrap: anywhere;
      }

    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Research Agent Pipeline")
st.caption("Run baseline evals, inspect failures, and test tool routing from one Streamlit UI.")

with st.sidebar:
    st.header("Configuration")
    provider = st.selectbox("Provider", ["openrouter", "openai", "anthropic", "gemini"], index=0)
    model = st.text_input("Model", value="openai/gpt-4o-mini")
    version = st.text_input("Version label", value="v3")
    suite = st.selectbox("Suite", list(SUITES), index=0)
    eval_cases = SUITES[suite]
    system_prompt = Path(st.text_input("System prompt", value=rel(DEFAULT_PROMPT)))
    tools_path = Path(st.text_input("Tools YAML", value=rel(DEFAULT_TOOLS)))
    if not system_prompt.is_absolute():
        system_prompt = ROOT / system_prompt
    if not tools_path.is_absolute():
        tools_path = ROOT / tools_path
    timeout_seconds = st.slider("Eval timeout seconds", 60, 900, 300, step=30)

    st.divider()
    st.write("Files")
    st.code(f"prompt: {rel(system_prompt)}\ntools:  {rel(tools_path)}\ncases:  {rel(eval_cases)}")

tab_run, tab_runs, tab_chat = st.tabs(["Run Eval", "Runs", "Chat Test"])

with tab_run:
    cases = load_cases(eval_cases)
    left, right, third = st.columns(3)
    left.metric("Suite", suite)
    right.metric("Cases", len(cases))
    third.metric("Phase", "B")

    st.subheader("Baseline Pipeline")
    st.write("Runs `run_eval.py` with the selected prompt, tools, provider, model, and eval case file.")

    if st.button("Run baseline eval", type="primary"):
        with st.spinner("Running eval pipeline..."):
            try:
                completed, run_path = run_eval_command(
                    version=version,
                    provider=provider,
                    model=model,
                    suite=suite,
                    system_prompt=system_prompt,
                    tools=tools_path,
                    eval_cases=eval_cases,
                    timeout_seconds=timeout_seconds,
                )
                st.session_state.latest_completed = {
                    "returncode": completed.returncode,
                    "stdout": completed.stdout,
                    "stderr": completed.stderr,
                    "run_path": str(run_path) if run_path else None,
                }
            except subprocess.TimeoutExpired as exc:
                st.session_state.latest_completed = {
                    "returncode": "timeout",
                    "stdout": exc.stdout or "",
                    "stderr": exc.stderr or "",
                    "run_path": None,
                }

    completed_state = st.session_state.get("latest_completed")
    if completed_state:
        st.write(f"Return code: `{completed_state['returncode']}`")
        if completed_state.get("run_path"):
            run_path = Path(completed_state["run_path"])
            st.success(f"Saved run: {rel(run_path)}")
            run = load_json(run_path)
            summary = run.get("summary", {})
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Passed", summary.get("passed_cases"))
            c2.metric("Accuracy", summary.get("case_accuracy"))
            c3.metric("Routing", summary.get("tool_routing_accuracy"))
            c4.metric("Arguments", summary.get("argument_accuracy"))
            failures = summarize_failures(run)
            if failures:
                st.subheader("Failures")
                st.dataframe(failures, use_container_width=True)
            else:
                st.success("All cases passed.")

        with st.expander("stdout"):
            st.code(completed_state.get("stdout") or "(empty)")
        with st.expander("stderr"):
            st.code(completed_state.get("stderr") or "(empty)")

with tab_runs:
    st.subheader("Saved Runs")
    run_files = list_run_files()
    if not run_files:
        st.info("No run files yet.")
    else:
        selected_run = st.selectbox("Run file", run_files, format_func=lambda path: path.name)
        run = load_json(selected_run)
        summary = run.get("summary", {})
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Passed", summary.get("passed_cases"))
        c2.metric("Accuracy", summary.get("case_accuracy"))
        c3.metric("Multiturn", summary.get("multiturn_accuracy"))
        c4.metric("Provider errors", summary.get("provider_error_cases"))

        st.write("Metadata")
        st.json(
            {
                "run_id": run.get("run_id"),
                "artifact_version": run.get("artifact_version"),
                "provider": run.get("provider"),
                "model": run.get("model"),
                "eval_cases": run.get("eval_cases"),
                "generated_at": run.get("generated_at"),
            }
        )

        failures = summarize_failures(run)
        st.subheader("Failures")
        if failures:
            st.dataframe(failures, use_container_width=True)
        else:
            st.success("No failures in this run.")

        with st.expander("Full run JSON"):
            st.json(run)

with tab_chat:
    st.subheader("Manual Tool-Routing Test")
    require_tool = st.checkbox("Force at least one tool call", value=False)

    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "tool_logs" not in st.session_state:
        st.session_state.tool_logs = []

    controls = st.columns([1, 1, 4])
    if controls[0].button("Clear chat"):
        st.session_state.messages = []
        st.session_state.tool_logs = []
        st.rerun()
    if controls[1].button("Save transcript"):
        path = save_transcript(st.session_state.messages, st.session_state.tool_logs)
        st.toast(f"Saved {rel(path)}")

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_input = st.chat_input("Ask the research agent...")
    if user_input:
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        with st.chat_message("assistant"):
            with st.spinner("Routing..."):
                try:
                    run = run_chat(
                        st.session_state.messages,
                        provider=provider,
                        model=model,
                        prompt=system_prompt,
                        tools=tools_path,
                        require_tool=require_tool,
                    )
                    tool_calls = [{"name": call.name, "args": call.args} for call in run.tool_calls]
                    assistant_text = run.text or "Tool call completed."
                    st.markdown(assistant_text)
                    if tool_calls:
                        st.caption("Tool calls")
                        render_tool_calls(tool_calls)
                    st.session_state.messages.append({"role": "assistant", "content": assistant_text})
                    st.session_state.tool_logs.append(
                        {
                            "user": user_input,
                            "assistant": assistant_text,
                            "tool_calls": tool_calls,
                            "tool_results": run.tool_results,
                        }
                    )
                except Exception as exc:
                    text = f"Error while running agent: `{type(exc).__name__}: {exc}`"
                    st.error(text)
                    st.session_state.messages.append({"role": "assistant", "content": text})

    st.divider()
    left, right = st.columns(2)
    with left:
        st.subheader("Last Tool Calls")
        render_tool_calls(st.session_state.tool_logs[-1]["tool_calls"] if st.session_state.tool_logs else [])
    with right:
        st.subheader("Last Tool Results")
        render_tool_results(st.session_state.tool_logs[-1]["tool_results"] if st.session_state.tool_logs else [])
