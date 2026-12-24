"""Ask the data (bonus): plain-language questions, answered with SQL written by Gemini."""
import datetime as dt

import streamlit as st
from google.genai import errors

from lib import ai

st.set_page_config(page_title="Ask the data | Zippto Night Owl", page_icon="🌙", layout="wide")
PER_VISITOR, PER_DAY = 15, 200              # question limits, to protect the API key


@st.cache_resource(show_spinner="Loading data...")
def database():
    return ai.connect()


@st.cache_resource
def daily_count():
    return {"day": None, "n": 0}


def show(item):
    with st.chat_message("user"):
        st.write(item["question"])
    with st.chat_message("assistant"):
        st.write(item["answer"].replace("$", "\\$"))
        if item["table"] is not None:
            st.dataframe(item["table"], hide_index=True, width="stretch")
        if item["sql"]:
            with st.expander("See the query"):
                if item["note"]:
                    st.caption(item["note"])
                st.code(item["sql"], language="sql")


key = ai.get_setting("GEMINI_API_KEY")
history = st.session_state.setdefault("chat", [])
used = st.session_state.setdefault("asked", 0)

st.title("Ask the data")
st.caption("Gemini writes the query, this app runs it on the cleaned data, and you can always check the query. "
           "AI can misread a question, so check the query before relying on an answer.")

ready = None
for box, q in zip([*st.columns(2), *st.columns(2)], ai.READY):
    if box.button(q, width="stretch"):
        ready = q
if ready:
    history.append({"question": ready, "answer": "Here is the result.", "note": "Ready-made question, no AI used.",
                    "sql": ai.READY[ready], "table": ai.run_sql(database(), ai.READY[ready])})

if not key:
    st.info("The AI chat is turned off. The ready-made questions above still work.")
typed = st.chat_input("Ask about orders, margin, cities, stores or the experiment", max_chars=300, disabled=not key)

for item in history:
    show(item)

if typed:
    count = daily_count()
    if count["day"] != dt.date.today():
        count.update(day=dt.date.today(), n=0)
    if used >= PER_VISITOR or count["n"] >= PER_DAY:
        st.warning("The question limit has been reached. The ready-made questions still work.")
        st.stop()
    st.session_state.asked += 1
    count["n"] += 1
    try:
        with st.spinner("Writing and running a query..."):
            result = ai.ask(ai.Gemini(key, ai.get_setting("GEMINI_MODEL")), database(), typed)
        item = {"question": typed, **result}
        history.append(item)
        show(item)
    except ai.QueryError as e:
        st.error(f"I couldn't answer that. {e}")
    except errors.APIError as e:
        if e.code == 429:
            st.error("The free AI limit has been reached for now. Wait a minute and try again, or use a ready-made question.")
        elif e.code in (400, 401, 403):
            st.error("The AI key or model was not accepted. The ready-made questions still work.")
        else:
            st.error("The AI is not reachable right now. Try again in a minute, or use a ready-made question.")
