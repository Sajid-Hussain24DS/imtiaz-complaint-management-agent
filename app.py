import streamlit as st
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from agent.graph import graph


st.set_page_config(
    page_title="Imtiaz Complaint Management",
    page_icon="support",
    layout="wide",
)


def _visible_messages(messages: list[BaseMessage]) -> list[BaseMessage]:
    return [
        message
        for message in messages
        if isinstance(message, (HumanMessage, AIMessage)) and message.content
    ]


def _last_assistant_message(messages: list[BaseMessage]) -> AIMessage:
    for message in reversed(messages):
        if isinstance(message, AIMessage) and message.content:
            return message

    return AIMessage(
        content=(
            "I am sorry, I could not complete that request. "
            "Please try again with your order ID."
        )
    )


if "messages" not in st.session_state:
    st.session_state.messages = [
        AIMessage(
            content=(
                "Welcome to Imtiaz Complaint Support. "
                "Share your order ID to check a complaint, or tell me what happened "
                "and I can help register a new complaint."
            )
        )
    ]


with st.sidebar:
    st.header("Complaint Assistant")
    st.caption("Use an order ID such as PK-88421.")

    st.divider()
    st.subheader("Try asking")
    st.markdown("- Check complaint PK-88421")
    st.markdown("- Why was PK-77109 rejected?")
    st.markdown("- My order PK-99999 arrived damaged")
    st.markdown("- Please register complaint for PK-99999")

    st.divider()
    if st.button("Clear chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()


st.title("Imtiaz CRM Complaint Management")
st.caption("Check processed complaints and register new complaints into the pending queue.")


for msg in _visible_messages(st.session_state.messages):
    role = "user" if isinstance(msg, HumanMessage) else "assistant"
    with st.chat_message(role):
        st.markdown(msg.content)


user_input = st.chat_input("Ask about a complaint or describe a new issue...")

if user_input:
    human_message = HumanMessage(content=user_input)
    st.session_state.messages.append(human_message)

    with st.chat_message("user"):
        st.markdown(user_input)

    with st.chat_message("assistant"):
        with st.spinner("Checking complaint records..."):
            try:
                result = graph.invoke({"messages": st.session_state.messages})
                st.session_state.messages = result.get("messages", st.session_state.messages)
                assistant_message = _last_assistant_message(st.session_state.messages)
            except Exception:
                assistant_message = AIMessage(
                    content=(
                        "I am sorry, I am unable to process this request right now. "
                        "Please try again in a moment."
                    )
                )
                st.session_state.messages.append(assistant_message)

        st.markdown(assistant_message.content)
