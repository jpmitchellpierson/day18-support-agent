import streamlit as st
import json
import uuid
from datetime import datetime
from agent import handle_support_message

st.set_page_config(
    page_title="SaveSmart Support",
    page_icon="💬",
    layout="wide"
)

# --- Session state ---
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())[:8]
if "conversation_history" not in st.session_state:
    st.session_state.conversation_history = []
if "messages" not in st.session_state:
    st.session_state.messages = []
if "escalations" not in st.session_state:
    st.session_state.escalations = []

# --- Layout ---
col1, col2 = st.columns([2, 1])

with col1:
    st.title("💬 SaveSmart Customer Support")
    st.caption(f"Session: {st.session_state.session_id} | {datetime.now().strftime('%B %d, %Y')}")

    st.divider()

    # Chat history
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])

            if message.get("confidence"):
                confidence_colors = {
                    "high": "🟢",
                    "medium": "🟡",
                    "low": "🔴"
                }
                emoji = confidence_colors.get(message["confidence"], "⚪")
                st.caption(f"{emoji} Confidence: {message['confidence']}")

            if message.get("escalated"):
                st.warning(f"⚠️ Escalated to human support | Ticket: {message.get('ticket_id', 'N/A')}")

    # Chat input
    user_input = st.chat_input("Ask a question about SaveSmart...")

    if user_input:
        # Add user message to display
        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })

        with st.chat_message("user"):
            st.write(user_input)

        # Process message
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                answer, meta, escalation = handle_support_message(
                    user_input,
                    st.session_state.conversation_history,
                    st.session_state.session_id
                )

            st.write(answer)

            confidence_colors = {"high": "🟢", "medium": "🟡", "low": "🔴"}
            emoji = confidence_colors.get(meta.get("confidence"), "⚪")
            st.caption(f"{emoji} Confidence: {meta.get('confidence', 'unknown')}")

            if escalation:
                st.warning(f"⚠️ This has been escalated to our support team | Ticket: {escalation['ticket_id']}")
                st.session_state.escalations.append(escalation)

        # Update conversation history
        st.session_state.conversation_history.append({
            "role": "user",
            "content": user_input
        })
        st.session_state.conversation_history.append({
            "role": "assistant",
            "content": answer
        })

        # Add to display messages
        st.session_state.messages.append({
            "role": "assistant",
            "content": answer,
            "confidence": meta.get("confidence"),
            "escalated": escalation is not None,
            "ticket_id": escalation["ticket_id"] if escalation else None
        })

        st.rerun()

with col2:
    st.subheader("📊 Session Stats")

    total = len([m for m in st.session_state.messages if m["role"] == "user"])
    escalated = len(st.session_state.escalations)
    resolved = total - escalated

    col_a, col_b = st.columns(2)
    col_a.metric("Questions", total)
    col_b.metric("Escalated", escalated)

    if total > 0:
        resolution_rate = int((resolved / total) * 100)
        st.progress(resolution_rate / 100)
        st.caption(f"Auto-resolution rate: {resolution_rate}%")

    st.divider()

    st.subheader("🎯 Try These Questions")
    st.caption("Click to copy and paste into chat:")

    sample_questions = [
        "How do I connect my bank account?",
        "Can I get a refund?",
        "Why am I not getting notifications?",
        "How much does SaveSmart cost?",
        "How do I cancel my subscription?",
        "My app keeps crashing, what do I do?",
        "Can you help me negotiate my rent down?",
        "How does SaveSmart make money?"
    ]

    for q in sample_questions:
        st.code(q, language=None)

    st.divider()

    if st.session_state.escalations:
        st.subheader("🚨 Escalation Queue")
        for ticket in st.session_state.escalations:
            with st.expander(f"Ticket {ticket['ticket_id']}"):
                st.write(f"**Reason:** {ticket['reason']}")
                st.write(f"**Summary:** {ticket['summary']}")
                st.write(f"**Status:** {ticket['status']}")

    if st.button("🔄 New Session", use_container_width=True):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()