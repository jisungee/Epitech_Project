from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv

from services.recommendation_service import recommend_menu
from services.ollama_service import resolve_ollama_model
from services.weather_service import fetch_weather


load_dotenv()

st.set_page_config(
    page_title="AI 점심 메뉴 큐레이터",
    page_icon="L",
    layout="centered",
)


def init_state() -> None:
    defaults = {
        "blacklist": set(),
        "reject_count": 0,
        "recommendation": None,
        "weather": None,
        "city": "Seoul",
        "user_message": "",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def run_recommendation(city: str, user_message: str) -> None:
    weather = fetch_weather(city)
    st.session_state.weather = weather
    st.session_state.city = city
    st.session_state.user_message = user_message
    st.session_state.recommendation = recommend_menu(
        weather=weather,
        user_message=user_message,
        blacklist=st.session_state.blacklist,
    )


init_state()

st.title("AI 점심 메뉴 큐레이터")
st.caption("날씨와 한마디만 보고 오늘 점심을 가볍게 골라줍니다.")

with st.sidebar:
    st.header("상태")
    api_ready = bool(os.getenv("OPENWEATHER_API_KEY"))
    llm_model = resolve_ollama_model()
    st.write("날씨:", "실시간 API" if api_ready else "데모 날씨")
    st.write("큐레이션:", llm_model)
    if st.button("초기화", use_container_width=True):
        st.session_state.blacklist = set()
        st.session_state.reject_count = 0
        st.session_state.recommendation = None
        st.session_state.weather = None
        st.session_state.user_message = ""
        st.rerun()

with st.form("lunch_form"):
    city = st.text_input(
        "날씨를 가져올 지역",
        value=st.session_state.city,
        placeholder="예: Seoul, Busan",
    )
    user_message = st.text_input(
        "한마디",
        value=st.session_state.user_message,
        placeholder="예: 아무거나 가볍게, 좀 피곤함, 따뜻한 거",
    )
    submitted = st.form_submit_button("추천받기", use_container_width=True)

if submitted:
    st.session_state.blacklist = set()
    st.session_state.reject_count = 0
    run_recommendation(city, user_message)

weather = st.session_state.weather
recommendation = st.session_state.recommendation

if weather:
    st.info(
        f"{weather.city} · {weather.condition} · "
        f"{weather.temperature:.1f}도 · 습도 {weather.humidity}% "
        f"({weather.source})"
    )

if recommendation:
    selected = recommendation["selected"]
    curation = recommendation["curation"]

    if selected:
        st.subheader(curation.get("menu_name") or selected["display_name"])
        st.write(curation.get("reason") or selected["description"])
        if recommendation.get("context"):
            context = recommendation["context"]
            st.caption(f"해석: {context.summary} · {context.source}")

        if curation.get("caution"):
            st.warning(curation["caution"])

        cols = st.columns(3)
        cols[0].metric("추천 점수", selected["score"])
        cols[1].metric("맵기", f"{selected['spicy_level']} / 5")
        cols[2].metric("든든함", f"{selected['heaviness']} / 5")

        st.caption(f"추천 엔진: {curation.get('source', 'unknown')}")

        accept_col, reject_col = st.columns(2)
        with accept_col:
            if st.button("좋아요", use_container_width=True):
                st.success(f"오늘 점심은 {selected['display_name']}로 결정!")
        with reject_col:
            if st.button("다른 메뉴", use_container_width=True):
                st.session_state.blacklist.add(selected["id"])
                st.session_state.reject_count += 1
                if st.session_state.reject_count >= 3:
                    st.error("추천을 3번 넘겼어요. 초기화하고 다시 받아보세요.")
                else:
                    run_recommendation(
                        st.session_state.city,
                        st.session_state.user_message,
                    )
                    st.rerun()

    with st.expander("후보 보기"):
        for index, food in enumerate(recommendation["candidates"], start=1):
            reasons = " / ".join(food.get("rule_reasons", []))
            st.write(f"{index}. {food['display_name']} · 점수 {food['score']} · {reasons}")
else:
    st.write("지역과 한마디를 입력하면 바로 추천합니다.")
