"""
Streamlit NLP-to-SQL prototype for the Data Pilot case study.
Run with: streamlit run app.py
"""

import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

import claude_client
import db_utils
from example_questions import EXAMPLE_QUESTIONS

st.set_page_config(page_title="Case Study Analytics Assistant", page_icon="chart", layout="wide")

if "history" not in st.session_state:
    st.session_state.history = []
if "pending_question" not in st.session_state:
    st.session_state.pending_question = None


def render_result_visual(df: pd.DataFrame):
    if df.empty:
        return
    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    non_numeric_cols = [c for c in df.columns if c not in numeric_cols]

    if len(df) == 1 and len(numeric_cols) >= 1:
        cols = st.columns(min(len(numeric_cols), 4))
        for i, col in enumerate(numeric_cols[:4]):
            with cols[i % len(cols)]:
                val = df[col].iloc[0]
                st.metric(col, f"{val:,.2f}" if isinstance(val, float) else str(val))
    elif len(numeric_cols) == 1 and len(non_numeric_cols) == 1 and 1 < len(df) <= 30:
        chart_df = df.set_index(non_numeric_cols[0])[numeric_cols]
        st.bar_chart(chart_df)


def run_turn(question: str):
    with st.spinner("Interpreting your question..."):
        try:
            parsed = claude_client.generate_sql(question)
        except RuntimeError as e:
            st.session_state.history.append({"question": question, "status": "config_error", "error": str(e)})
            return
        except Exception as e:
            st.session_state.history.append({"question": question, "status": "api_error", "error": str(e)})
            return

    turn = {"question": question, **parsed}

    if parsed.get("status") == "ok" and parsed.get("sql"):
        with st.spinner("Running query..."):
            result = db_utils.run_query(parsed["sql"])
        turn["result"] = result

        if result.ok:
            with st.spinner("Summarizing result..."):
                try:
                    records = result.df.to_dict("records")
                    turn["grounded_explanation"] = claude_client.explain_result(
                        question, parsed["sql"], records, result.row_count
                    )
                except Exception as e:
                    turn["grounded_explanation"] = f"(Explanation unavailable: {e})"

    st.session_state.history.append(turn)


def render_turn(turn: dict):
    st.markdown(f"**You asked:** {turn['question']}")
    status = turn.get("status")

    if status == "config_error":
        st.error(f"Setup issue: {turn['error']}")
        return
    if status == "api_error":
        st.error(f"The model API call failed: {turn['error']}. Please try again.")
        return
    if status == "error":
        st.warning(turn.get("explanation_of_approach", "Could not interpret the response."))
        return
    if status == "unsafe":
        st.error("This assistant is read-only and can't modify data. " + turn.get("explanation_of_approach", ""))
        return
    if status == "unsupported":
        st.info("The available data can't answer this question. " + turn.get("explanation_of_approach", ""))
        return
    if status == "needs_clarification":
        st.warning(f"Clarification needed: {turn.get('clarification_question', '')}")
        return

    if status == "ok":
        if turn.get("assumptions"):
            with st.expander("Assumptions applied", expanded=False):
                for a in turn["assumptions"]:
                    st.write(f"- {a}")

        with st.expander("Generated SQL", expanded=False):
            st.code(turn["sql"], language="sql")

        result = turn.get("result")
        if result is None:
            st.warning("Query did not execute.")
            return
        if not result.ok:
            st.error(f"Query failed to execute: {result.error}")
            return
        if result.df.empty:
            st.info("The query ran successfully but returned no rows.")
            return

        if turn.get("grounded_explanation"):
            st.success(turn["grounded_explanation"])

        render_result_visual(result.df)
        st.dataframe(result.df, use_container_width=True)

        cap_note = " (capped, more rows available)" if result.truncated else ""
        st.caption(
            f"Tables used: {', '.join(result.tables_used) or 'n/a'} | "
            f"Rows returned: {result.row_count}{cap_note} | "
            f"Query time: {result.elapsed_ms:.0f} ms"
        )


with st.sidebar:
    st.header("About this assistant")
    st.write("Ask questions in plain English about the case study data. Read-only, cannot modify or delete anything.")
    st.divider()
    st.subheader("Try an example")
    for q in EXAMPLE_QUESTIONS:
        if st.button(q, use_container_width=True, key=f"ex_{hash(q)}"):
            st.session_state.pending_question = q
    st.divider()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        st.warning("ANTHROPIC_API_KEY is not set.")
    if st.button("Clear conversation"):
        st.session_state.history = []
        st.rerun()

st.title("Case Study Analytics Assistant")
st.caption("Multi-channel retail & e-commerce data -- natural language to SQL, backed by Claude")

for turn in st.session_state.history:
    with st.container(border=True):
        render_turn(turn)

question = st.chat_input("Ask a question about the data...")
if st.session_state.pending_question:
    question = st.session_state.pending_question
    st.session_state.pending_question = None

if question:
    run_turn(question)
    st.rerun()
