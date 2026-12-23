import html
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd
import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[1]
STATE_FILE = PROJECT_ROOT / "runtime" / "synapse_state.json"
COMMAND_FILE = PROJECT_ROOT / "runtime" / "synapse_command.json"
BENCHMARK_FILE = PROJECT_ROOT / "benchmarks" / "benchmark_results.json"

st.set_page_config(
    page_title="Synapse — AI Computer-Use Agent",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Clean, restrained dark theme styling (no decorative animations)
st.markdown(
    """
    <style>
    .stApp {
        background-color: #0e1117;
        color: #e6edf3;
    }
    section[data-testid="stSidebar"] {
        background-color: #161b22;
        border-right: 1px solid #30363d;
    }
    .synapse-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 1rem 1.25rem;
        background-color: #161b22;
        border: 1px solid #30363d;
        border-radius: 10px;
        margin-bottom: 1rem;
    }
    .synapse-title {
        font-size: 1.5rem;
        font-weight: 700;
        color: #f0f6fc;
        margin: 0;
        letter-spacing: -0.02em;
    }
    .synapse-subtitle {
        font-size: 0.875rem;
        color: #8b949e;
        margin: 0.15rem 0 0 0;
    }
    .status-badge {
        display: inline-block;
        padding: 0.3rem 0.75rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
        letter-spacing: 0.03em;
        border: 1px solid transparent;
    }
    .status-running {
        background-color: rgba(46, 160, 67, 0.15);
        color: #3fb950;
        border-color: rgba(63, 185, 80, 0.4);
    }
    .status-stopped {
        background-color: rgba(248, 81, 73, 0.15);
        color: #f85149;
        border-color: rgba(248, 81, 73, 0.4);
    }
    .status-warn {
        background-color: rgba(210, 153, 34, 0.15);
        color: #d29922;
        border-color: rgba(210, 153, 34, 0.4);
    }
    .info-card {
        background-color: #161b22;
        border: 1px solid #30363d;
        border-radius: 8px;
        padding: 0.9rem 1rem;
        margin-bottom: 0.75rem;
    }
    .info-label {
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #8b949e;
        margin-bottom: 0.25rem;
    }
    .info-value {
        font-size: 0.98rem;
        color: #f0f6fc;
        font-weight: 500;
        word-break: break-word;
    }
    .mock-banner {
        background-color: rgba(210, 153, 34, 0.10);
        border: 1px solid rgba(210, 153, 34, 0.4);
        border-radius: 8px;
        padding: 0.65rem 1rem;
        color: #e3b341;
        font-size: 0.875rem;
        margin-bottom: 1rem;
    }
    div[data-testid="stMetric"] {
        background-color: #161b22;
        border: 1px solid #30363d;
        border-radius: 8px;
        padding: 0.85rem 1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def load_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def send_command(payload: Dict[str, Any]) -> None:
    COMMAND_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = COMMAND_FILE.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(tmp_path, COMMAND_FILE)


def is_actively_running(state: Optional[Dict[str, Any]]) -> bool:
    if not state or not state.get("running"):
        return False
    updated_at = float(state.get("updated_at", 0.0))
    return (time.time() - updated_at) < 5.0


def start_synapse_process(
    backend: str,
    enable_voice: bool,
    duration: int,
    interval: float,
    delay: float,
) -> subprocess.Popen:
    cmd = [
        sys.executable,
        "-m",
        "app.main",
        "--backend",
        backend,
        "--duration",
        str(duration),
        "--interval",
        str(interval),
        "--delay",
        str(delay),
        "--state-file",
        str(STATE_FILE),
        "--command-file",
        str(COMMAND_FILE),
    ]
    if not enable_voice:
        cmd.append("--no-voice")
    return subprocess.Popen(
        cmd,
        cwd=str(PROJECT_ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def render_info_card(label: str, value: str) -> None:
    safe_label = html.escape(str(label))
    safe_value = html.escape(str(value))
    st.markdown(
        f"""
        <div class="info-card">
            <div class="info-label">{safe_label}</div>
            <div class="info-value">{safe_value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    state = load_json(STATE_FILE)
    running = is_actively_running(state)
    bench = load_json(BENCHMARK_FILE)

    # Track brief startup window after clicking Start so UI auto-polls until heartbeat arrives
    starting_since = st.session_state.get("starting_since")
    if running:
        st.session_state.pop("starting_since", None)
        starting = False
    elif starting_since is not None and (time.time() - float(starting_since)) < 10.0:
        starting = True
    else:
        st.session_state.pop("starting_since", None)
        starting = False

    # Sidebar controls
    with st.sidebar:
        st.markdown("### Controls")
        backend = st.selectbox(
            "Vision Backend",
            options=["auto", "mock", "ollama"],
            index=0,
            help="auto uses a local Ollama vision model (e.g. moondream) if installed, otherwise MockVisionAgent.",
        )
        enable_voice = st.checkbox("Enable Voice Input (Vosk)", value=False)
        duration = st.number_input("Run Duration (s, 0 = continuous)", min_value=0, max_value=3600, value=60, step=10)
        interval = st.number_input("Capture Interval (s)", min_value=0.05, max_value=2.0, value=0.1, step=0.05)
        delay = st.number_input("Mock Delay (s)", min_value=0.0, max_value=5.0, value=1.0, step=0.25)

        col_start, col_stop = st.columns(2)
        with col_start:
            if st.button("Start", width="stretch", disabled=(running or starting), type="primary"):
                start_synapse_process(
                    backend=backend,
                    enable_voice=enable_voice,
                    duration=int(duration),
                    interval=float(interval),
                    delay=float(delay),
                )
                st.session_state["starting_since"] = time.time()
                st.rerun()
        with col_stop:
            if st.button("Stop", width="stretch", disabled=not running):
                send_command({"stop": True})
                st.session_state.pop("starting_since", None)
                time.sleep(0.5)
                st.rerun()

        st.divider()
        st.markdown("### Send Command")
        st.caption("Commands pass through CommandFilter, ActionMapper, and ActionValidator before execution.")
        command_text = st.text_input(
            "Instruction",
            placeholder="open calculator / open notepad / describe what is visible on my screen",
            label_visibility="collapsed",
        )
        if st.button("Send Instruction", width="stretch", disabled=not running or not command_text.strip()):
            send_command({"command": command_text.strip()})
            time.sleep(0.3)
            st.rerun()

        st.divider()
        auto_refresh = st.checkbox("Auto-refresh (1s)", value=(running or starting))
        if st.button("Refresh Now", width="stretch"):
            st.rerun()

    # Header
    if running:
        status_class = "status-running"
        status_label = "RUNNING"
    elif starting:
        status_class = "status-warn"
        status_label = "STARTING"
    else:
        status_class = "status-stopped"
        status_label = "STOPPED"
    st.markdown(
        f"""
        <div class="synapse-header">
            <div>
                <p class="synapse-title">Synapse</p>
                <p class="synapse-subtitle">See. Listen. Understand. Act. — Local Agent Telemetry</p>
            </div>
            <span class="status-badge {html.escape(status_class)}">{html.escape(status_label)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if state is None:
        st.info(
            "No live runtime state found yet (`runtime/synapse_state.json`). "
            "Start Synapse from the sidebar or run `python -m app.main --no-voice` to populate real metrics."
        )
    else:
        # Honest backend notice
        if state.get("agent_is_mock"):
            safe_backend = html.escape(str(state.get("agent_backend")))
            safe_model = html.escape(str(state.get("agent_model")))
            st.markdown(
                f"""
                <div class="mock-banner">
                    <strong>Simulated Vision Backend:</strong> Active backend is
                    <code>{safe_backend} ({safe_model})</code>.
                    No actual visual understanding is performed. Install a small local model with
                    <code>ollama pull moondream</code> to enable local VLM inference.
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.success(
                f"Real Local Vision Backend Active: `{state.get('agent_backend')} ({state.get('agent_model')})`"
            )

        # Primary Pipeline State
        st.subheader("Pipeline State")
        s1, s2, s3 = st.columns(3)
        with s1:
            render_info_card(
                "Current User Instruction",
                f"{state.get('current_instruction') or 'None'}  (v{state.get('instruction_version', 0)})",
            )
        with s2:
            cmd_val = state.get("latest_recognized_command") or "None"
            accepted = state.get("latest_command_accepted")
            cmd_msg = state.get("latest_command_message")
            if accepted is True:
                cmd_display = f"{cmd_val} — ACCEPTED" + (f" ({cmd_msg})" if cmd_msg else "")
            elif accepted is False:
                cmd_display = f"{cmd_val} — REJECTED" + (f" ({cmd_msg})" if cmd_msg else "")
            else:
                cmd_display = str(cmd_val)
            render_info_card("Latest Recognized Command", cmd_display)
        with s3:
            act = state.get("latest_action")
            if isinstance(act, dict):
                app_part = f" ({act.get('application')})" if act.get("application") else ""
                act_str = f"{act.get('action_type')}{app_part} • frame #{act.get('frame_sequence')}"
            else:
                act_str = "None"
            render_info_card("Current Action", act_str)

        v1, v2, v3 = st.columns(3)
        with v1:
            val_ok = state.get("validation_valid")
            val_label = "PASSED" if val_ok is True else ("REJECTED" if val_ok is False else "PENDING")
            render_info_card(
                "Frame Action Validation",
                f"{val_label} — {state.get('validation_message', 'N/A')}",
            )
        with v2:
            render_info_card(
                "Frame Execution Status",
                f"{str(state.get('execution_status', 'idle')).upper()} — {state.get('execution_message', 'N/A')}",
            )
        with v3:
            render_info_card("Voice Input", str(state.get("voice_status", "unknown")))

        # Core Counters & Performance Metrics
        st.subheader("Live Performance Metrics")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Frames Captured", int(state.get("frames_captured", 0)))
        m2.metric("Frames Processed", int(state.get("frames_processed", 0)))
        m3.metric("Frames Dropped", int(state.get("frames_dropped", 0)))
        m4.metric("Processing Throughput", f"{float(state.get('throughput_fps', 0.0)):.2f} FPS")

        l1, l2, l3, l4 = st.columns(4)
        l1.metric("Avg Inference Time", f"{float(state.get('average_inference', 0.0)):.4f} s")
        l2.metric("Avg Queue Delay", f"{float(state.get('average_queue_delay', 0.0)):.4f} s")
        l3.metric("Avg Frame Age", f"{float(state.get('average_frame_age', 0.0)):.4f} s")
        l4.metric("P95 Inference Latency", f"{float(state.get('p95_inference', 0.0)):.4f} s")

        # Latency chart from actual recorded measurements
        recent_metrics = state.get("recent_metrics") or []
        if recent_metrics:
            st.subheader("Frame Latency Trend")
            df = pd.DataFrame(recent_metrics)
            chart_cols = [c for c in ["inference_time", "queue_delay", "frame_age"] if c in df.columns]
            if "frame" in df.columns and chart_cols:
                df_chart = df.set_index("frame")[chart_cols].rename(
                    columns={
                        "inference_time": "Inference (s)",
                        "queue_delay": "Queue Delay (s)",
                        "frame_age": "Frame Age (s)",
                    }
                )
                st.line_chart(df_chart, height=240)

        # Latest response & event log
        col_resp, col_events = st.columns([1, 1])
        with col_resp:
            st.subheader("Latest Agent Response")
            resp = state.get("latest_response")
            if resp:
                st.json(resp)
            else:
                st.caption("No vision response recorded yet.")
        with col_events:
            st.subheader("Recent Events")
            events = state.get("events") or []
            if events:
                st.dataframe(pd.DataFrame(events[::-1]), width="stretch", hide_index=True, height=240)
            else:
                st.caption("No events recorded yet.")

    # Benchmark section (strictly from real JSON file)
    st.divider()
    st.subheader("Benchmark Comparison (Measured)")
    if bench is None:
        st.caption(
            "No benchmark file found yet (`benchmarks/benchmark_results.json`). "
            "Run `python -m benchmarks.results` to generate measured comparisons."
        )
    else:
        meta = bench.get("metadata", {})
        seq = bench.get("sequential", {}).get("means", {})
        con = bench.get("concurrent", {}).get("means", {})
        seq_sd = bench.get("sequential", {}).get("stdevs", {})
        con_sd = bench.get("concurrent", {}).get("stdevs", {})
        st.caption(
            f"Run: {meta.get('timestamp')} | Backend: {meta.get('backend')} ({meta.get('model')}) | "
            f"Mock: {meta.get('is_mock')} | Repetitions: {meta.get('repetitions')} | "
            f"Duration: {meta.get('duration_seconds')} s"
        )
        rows = [
            ("Total execution time (s)", "total_time", ".2f"),
            ("Frames captured", "frames_captured", ".1f"),
            ("Frames processed", "frames_processed", ".1f"),
            ("Frames dropped", "frames_dropped", ".1f"),
            ("Processing throughput (FPS)", "throughput_fps", ".2f"),
            ("Average inference time (s)", "average_inference", ".4f"),
            ("Average queue delay (s)", "average_queue_delay", ".4f"),
            ("Average frame age (s)", "average_frame_age", ".4f"),
            ("P95 inference latency (s)", "p95_inference", ".4f"),
        ]
        table = [
            {
                "Metric": label,
                "Sequential": f"{seq.get(key, 0.0):{fmt}} ± {seq_sd.get(key, 0.0):{fmt}}",
                "Concurrent": f"{con.get(key, 0.0):{fmt}} ± {con_sd.get(key, 0.0):{fmt}}",
            }
            for label, key, fmt in rows
        ]
        st.dataframe(pd.DataFrame(table), width="stretch", hide_index=True)

    if auto_refresh and (running or starting):
        time.sleep(1.0)
        st.rerun()


if __name__ == "__main__":
    main()
