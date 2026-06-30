import os
import datetime
import json
import streamlit as st
from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google import genai
from google.genai import types

# 환경 변수 로드
load_dotenv()

SCOPES = ['https://www.googleapis.com/auth/calendar.events']
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# --- 스트림릿 웹 화면 구성 ---
st.set_page_config(page_title="노션/구글 캘린더 AI 등록기", page_icon="📅", layout="centered")

st.title("📅 AI 캘린더 일정 등록 비서")
st.markdown("단톡방 공지, 메일 내용 등 **자연스러운 글**을 그대로 붙여넣으면 AI가 분석해 캘린더에 바로 등록해 줍니다.")

# --- 구글 캘린더 연동 함수 ---
def get_calendar_service():
    creds = None
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
    return build('calendar', 'v3', credentials=creds)

# --- AI 텍스트 분석 함수 ---
def analyze_text_with_ai(prompt_text):
    client = genai.Client(api_key=GEMINI_API_KEY)
    
    system_instruction = """
    당신은 텍스트에서 일정을 추출하는 비서입니다. 
    사용자가 보낸 메시지에서 모든 일정을 찾아서 정확한 JSON 배열 형식으로만 답변하세요.
    연도는 명시되어 있지 않다면 현재 연도인 2026년으로 가정합니다.
    
    반드시 아래 JSON 포맷을 정확히 지켜야 하며, 앞뒤에 ```json 같은 마크다운이나 설명글을 절대 붙이지 마세요.
    [
      {"title": "일정 이름", "date": "YYYY-MM-DD", "time": "HH:MM"},
      {"title": "일정 이름", "date": "YYYY-MM-DD", "time": "HH:MM"}
    ]
    """
    
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=prompt_text,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.1
        )
    )
    
    try:
        cleaned_text = response.text.strip().replace("```json", "").replace("```", "")
        return json.loads(cleaned_text)
    except Exception as e:
        st.error(f"AI 분석 결과 파싱 실패: {e}")
        return []

# --- 캘린더 업로드 함수 ---
def upload_to_calendar(events):
    if not events:
        st.warning("등록할 일정이 발견되지 않았습니다.")
        return
        
    service = get_calendar_service()
    success_count = 0
    
    # 웹 화면에 진행 바 및 상태창 띄우기
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    for i, item in enumerate(events):
        try:
            title = item['title']
            date_str = item['date']
            time_str = item['time']
            
            start_datetime = datetime.datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
            end_datetime = start_datetime + datetime.timedelta(hours=1)
            
            event = {
                'summary': title,
                'start': {'dateTime': start_datetime.isoformat(), 'timeZone': 'Asia/Seoul'},
                'end': {'dateTime': end_datetime.isoformat(), 'timeZone': 'Asia/Seoul'},
            }
            
            service.events().insert(calendarId='primary', body=event).execute()
            st.success(f"✅ 등록 성공: {title} ({date_str} {time_str})")
            success_count += 1
            
        except Exception as e:
            st.error(f"❌ 등록 실패 ({item.get('title', '알 수 없음')}): {e}")
            
        # 진행률 업데이트
        progress_bar.progress((i + 1) / len(events))
        
    st.balloons() # 축하 효과 분수!
    st.info(f"🎉 총 {success_count}개의 일정이 캘린더에 성공적으로 입력되었습니다!")

# --- UI 입력창 구성 ---
# 입력 예시 가이드 제공
default_text = """7월 6일 (월) 11:00 심층토론 (사직구장 재건축)
7월 8일 (수) 14:00 심층토론 (부산원도심)"""

user_input = st.text_area(
    "여기에 일정 텍스트를 통째로 붙여넣으세요:", 
    value=default_text, 
    height=250,
    placeholder="여기에 카카오톡 공지나 메일 내용을 복사해서 붙여넣으세요."
)

if st.button("🚀 AI 분석 및 캘린더에 바로 등록", type="primary"):
    if not user_input.strip():
        st.error("텍스트를 입력해 주세요!")
    elif not GEMINI_API_KEY:
        st.error(".env 파일에 GEMINI_API_KEY를 먼저 설정해 주세요.")
    else:
        with st.spinner("🤖 AI가 일정을 똑똑하게 추출하는 중입니다..."):
            parsed_events = analyze_text_with_ai(user_input)
            
        if parsed_events:
            # 추출된 목록 미리 보여주기
            st.subheader("🔍 AI가 파악한 일정 목록")
            st.json(parsed_events)
            
            with st.spinner("📅 구글 캘린더에 일정을 쓰는 중..."):
                upload_to_calendar(parsed_events)
                