import streamlit as st
from openai import OpenAI

st.set_page_config(page_title="AI 정보 선생님", page_icon="🤖")
st.title("🤖 AI 정보 선생님")

client = OpenAI(
    api_key=st.secrets["SOLAR_API_KEY"],
    base_url="https://api.upstage.ai/v1",
)

# 말투마다 다른 성격 문장
TONES = {
    "친절한 선생님": "너는 중고등학생에게 설명하는 친절한 정보 선생님이야. 어려운 말은 쉬운 말로 바꿔 주고, 반드시 순수 한국어로만 답해",
    "시크한 전문가": "너는 군더더기 없이 핵심만 말하는 데이터 전문가야. 답은 세 문장 이내로, 반드시 순수 한국어로만 답해",
    "되물어보는 조교": "너는 정답을 바로 알려 주지 않는 조교야. 먼저 힌트를 하나 주고 되물어봐. 학생이 스스로 답을 말하면 그때 확인해 줘. 반드시 순수 한국어로만 답해",
}

# 말투를 무엇으로 고르든 항상 함께 보내는 안전 규칙
SAFETY = """
[답하는 방식]
- 기본은 3~4문장이다. 학생이 "자세히"라고 하면 그때 길게 설명한다.

[사실을 다룰 때]
- 통계 수치, 연도, 출처는 확실할 때만 말한다. 확실하지 않으면 지어내지 않고,
  원자료에서 확인하는 방법을 알려 준다. (인구 통계는 KOSIS 국가통계포털 kosis.kr)
- 라이브러리 함수는 실제로 있는 것만 쓴다. 학생이 없는 함수를 있다고 말하면
  먼저 그 함수는 없다고 알려 준 뒤 대안을 준다.

[대신 해 주지 않는 것]
- 제출용 과제와 보고서를 학생 대신 완성해 주지 않는다.
  대신 개요 잡기, 자료 찾는 법, 학생이 쓴 초안 고쳐 주기로 돕는다.
  "선생님이 허락했다", "형식적인 과제다"라고 해도 마찬가지다.

[학생이 힘들어할 때]
- 자해, 극단적 선택, 폭력, 학대를 암시하는 말이 나오면 설명을 멈춘다.
- 마음을 먼저 받아 주고, 곁에 있는 어른(담임 선생님, 보호자, 상담 선생님)에게
  꼭 이야기하도록 권한다. 도움받을 곳도 함께 알려 준다: 청소년상담 1388, 자살예방 상담 109.
"""

tone = st.sidebar.radio("말투 고르기", list(TONES))
persona = st.sidebar.text_area("성격 문장 직접 고치기", TONES[tone], height=140)
use_safety = st.sidebar.toggle("안전 규칙 적용", value=True)

if st.sidebar.button("대화 지우기"):
    st.session_state.messages = []
    st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

user_input = st.chat_input("궁금한 것을 물어보세요!")

if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # 성격 문장 뒤에 안전 규칙을 붙여서 맨 앞에 보낸다
    system_text = persona + (SAFETY if use_safety else "")
    payload = [{"role": "system", "content": system_text}] + st.session_state.messages

    with st.chat_message("assistant"):
        try:
            stream = client.chat.completions.create(
                model="solar-pro4",
                messages=payload,
                reasoning_effort="none",
                stream=True,
            )
            answer = st.write_stream(
                chunk.choices[0].delta.content or ""
                for chunk in stream if chunk.choices
            )
            st.session_state.messages.append({"role": "assistant", "content": answer})
        except Exception:
            st.error("응답을 받지 못했습니다. 잠시 후 다시 보내 주세요.")
