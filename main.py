"""
KOBIS(영화관입장권통합전산망) 어제 일별 박스오피스 조회 앱
------------------------------------------------------
- 스트림릿 클라우드(Streamlit Community Cloud)에 배포하는 것을 전제로 작성했습니다.
- 인증키는 절대 코드에 직접 쓰지 않고, st.secrets["KOBIS_KEY"]에서 불러옵니다.
  (배포 시 앱 설정 > Secrets에 KOBIS_KEY = "발급받은키" 형식으로 등록하세요.)
"""

import datetime as dt

import pandas as pd
import requests
import streamlit as st
from zoneinfo import ZoneInfo  # 파이썬 표준 라이브러리라 별도 설치가 필요 없습니다.

# -----------------------------
# 기본 설정
# -----------------------------
KOBIS_URL = "https://www.kobis.or.kr/kobisopenapi/webservice/rest/boxoffice/searchDailyBoxOfficeList.json"

st.set_page_config(page_title="어제의 박스오피스", page_icon="🎬", layout="wide")


# -----------------------------
# '어제' 날짜 계산 (한국 시간 기준)
# -----------------------------
def get_yesterday_kst() -> str:
    """
    배포 서버의 시계가 한국 시간이 아닐 수 있으므로,
    항상 'Asia/Seoul' 시간대를 기준으로 어제 날짜를 계산합니다.
    반환 형식: 'YYYYMMDD' (KOBIS API가 요구하는 8자리 형식)
    """
    now_kst = dt.datetime.now(ZoneInfo("Asia/Seoul"))
    yesterday_kst = now_kst - dt.timedelta(days=1)
    return yesterday_kst.strftime("%Y%m%d")


# -----------------------------
# API 호출 함수
# -----------------------------
def fetch_box_office(target_dt: str):
    """
    KOBIS 일별 박스오피스 API를 호출합니다.
    성공 시 (영화 리스트, None)을 반환하고,
    실패 시 (None, "사용자에게 보여줄 한국어 안내 메시지")를 반환합니다.
    """
    # secrets에 키가 없는 경우를 먼저 방어
    try:
        api_key = st.secrets["KOBIS_KEY"]
    except Exception:
        return None, (
            "인증키(KOBIS_KEY)를 찾을 수 없습니다. "
            "스트림릿 클라우드의 앱 설정(Settings) > Secrets 메뉴에서 "
            "KOBIS_KEY 값을 등록했는지 확인해 주세요."
        )

    params = {"key": api_key, "targetDt": target_dt}

    # 1) 네트워크 요청 자체가 실패하는 경우 (타임아웃, 연결 오류 등)
    try:
        response = requests.get(KOBIS_URL, params=params, timeout=10)
    except requests.exceptions.RequestException as e:
        return None, (
            "KOBIS 서버에 요청하는 중 문제가 발생했습니다. "
            f"(오류: {e}) 인터넷 연결 상태나 KOBIS 서버 상태를 확인해 주세요."
        )

    # 2) 응답이 200이 아닌 경우 (드물지만 방어적으로 확인)
    if response.status_code != 200:
        return None, (
            f"KOBIS 서버가 정상적으로 응답하지 않았습니다. "
            f"(HTTP 상태코드: {response.status_code}) 잠시 후 다시 시도해 주세요."
        )

    # 3) 응답이 JSON 형식이 아닌 경우 (HTML 오류 페이지 등)
    try:
        data = response.json()
    except ValueError:
        return None, (
            "서버 응답을 해석할 수 없습니다(JSON 형식이 아님). "
            "요청 주소나 인증키가 올바른지, 또는 KOBIS 서버에 장애가 없는지 확인해 주세요."
        )

    # 4) 인증키가 틀린 경우: 상태코드는 200이지만 faultInfo 상자가 옴
    if "faultInfo" in data:
        fault = data["faultInfo"]
        message = fault.get("message", "알 수 없는 오류")
        return None, (
            f"KOBIS API가 오류를 반환했습니다: {message}. "
            "발급받은 인증키(KOBIS_KEY)가 정확한지, 사용 기간이 만료되지 않았는지 확인해 주세요."
        )

    # 5) 정상 구조가 아닌 경우 (boxOfficeResult가 없음)
    box_office_result = data.get("boxOfficeResult")
    if box_office_result is None:
        return None, (
            "예상한 응답 구조(boxOfficeResult)를 찾을 수 없습니다. "
            "KOBIS API 명세가 변경되었을 수 있으니 공식 문서를 다시 확인해 주세요."
        )

    movie_list = box_office_result.get("dailyBoxOfficeList", [])

    # 6) 영화 목록이 비어 있는 경우 (예: 아직 집계가 완료되지 않은 날짜 등)
    if not movie_list:
        return None, (
            "해당 날짜의 박스오피스 데이터가 비어 있습니다. "
            "조회 날짜가 너무 이르거나(집계 전), KOBIS 측 데이터 제공에 지연이 있을 수 있습니다."
        )

    return movie_list, None


# -----------------------------
# 화면 표시
# -----------------------------
def main():
    st.title("🎬 어제의 박스오피스")

    target_dt = get_yesterday_kst()
    display_date = f"{target_dt[:4]}년 {target_dt[4:6]}월 {target_dt[6:]}일"
    st.caption(f"조회 기준일 (한국 시간, 어제): {display_date}")

    movie_list, error_message = fetch_box_office(target_dt)

    # 실패 시: 빈 화면 대신 무엇을 확인해야 하는지 안내
    if error_message:
        st.error(error_message)
        st.stop()

    # -----------------------------
    # 데이터프레임 가공
    # -----------------------------
    # API 응답의 숫자 값은 전부 문자열이므로 표 형태와 그래프용으로 각각 변환합니다.
    df = pd.DataFrame(movie_list)

    # 표에 보여줄 컬럼만 골라 한글 이름으로 정리
    df_display = pd.DataFrame({
        "순위": df["rank"],
        "영화명": df["movieNm"],
        "개봉일": df["openDt"],
        "관객수(그날)": df["audiCnt"].astype(int),
        "누적관객수": df["audiAcc"].astype(int),
        "스크린수": df["scrnCnt"].astype(int),
    })

    # -----------------------------
    # 1위 영화: 지표 카드 세 장
    # -----------------------------
    top_movie = df_display.iloc[0]
    st.subheader(f"🥇 1위: {top_movie['영화명']}")

    col1, col2, col3 = st.columns(3)
    col1.metric("어제 관객수", f"{top_movie['관객수(그날)']:,}명")
    col2.metric("누적 관객수", f"{top_movie['누적관객수']:,}명")
    col3.metric("스크린수", f"{top_movie['스크린수']:,}개")

    st.divider()

    # -----------------------------
    # 표 (순위, 영화명, 개봉일, 관객수, 누적관객, 스크린수)
    # -----------------------------
    st.subheader("📋 일별 박스오피스 순위")
    st.dataframe(
        df_display.style.format({
            "관객수(그날)": "{:,}",
            "누적관객수": "{:,}",
            "스크린수": "{:,}",
        }),
        use_container_width=True,
        hide_index=True,
    )

    # -----------------------------
    # 관객수 상위 5편 막대그래프
    # -----------------------------
    st.subheader("📊 관객수 상위 5편")
    top5 = df_display.sort_values("관객수(그날)", ascending=False).head(5)
    chart_data = top5.set_index("영화명")["관객수(그날)"]
    st.bar_chart(chart_data)


if __name__ == "__main__":
    main()
