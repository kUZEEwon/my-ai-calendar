import os
import datetime
import json
import streamlit as st
from google.oauth2 import service_account
from googleapiclient.discovery import build
from google import genai
from google.genai import types

# --- 스트림릿 웹 화면 구성 (아까 그 예쁜 UI) ---
st.set_page_config(page_title="노션/구글 캘린더 AI 등록기", page_icon="📅", layout="centered")

st.title("📅 AI 캘린더 일정 등록 비서")
st.markdown("단톡방 공지, 메일 내용 등 **자연스러운 글**을 그대로 붙여넣으면 AI가 분석해 캘린더에 바로 등록해 줍니다.")

# --- 구글 캘린더 연동 (서비스 계정 방식) ---
def get_calendar_service():
    # Streamlit Secrets에서 구글 키 정보를 안전하게 가져옵니다.
    google_secrets = json.loads(st.secrets["GOOGLE_CREDENTIALS"])
    creds = service_account.Credentials.from_service_account_info(
        google_secrets, 
        scopes=['https://www.googleapis.com/auth/calendar.events']
    )
    return build('calendar', 'v3', credentials=creds)

# --- AI 텍스트 분석 함수 ---
def analyze_text_with_ai(prompt_text):
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    
    system_instruction = """
    당신은 텍스트에서 일정을 추출하는 비서입니다. 
    사용자가 보낸 메시지에서 모든 일정을 찾아서 정확한 JSON 배열 형식으로만 답변하세요.
    연도는 명시되어 있지 않다면 현재 연도인 2026년으로 가정합니다.
    
    반드시 아래 JSON 포맷을 정확히 지켜야 하며, 앞뒤에 마크다운 기호를 절대 붙이지 마세요.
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
    progress_bar = st.progress(0)
    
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
            
        progress_bar.progress((i + 1) / len(events))
        
    st.balloons() # 🎉 화면에 풍선 터지는 효과!
    st.info(f"🎉 총 {success_count}개의 일정이 캘린더에 성공적으로 입력되었습니다!")

# --- UI 입력창 구성 ---
user_input = st.text_area("여기에 일정 텍스트를 통째로 붙여넣으세요:", height=250)

if st.button("🚀 AI 분석 및 캘린더에 바로 등록", type="primary"):
    if not user_input.strip():
        st.error("텍스트를 입력해 주세요!")
    else:
        with st.spinner("🤖 AI가 일정을 똑똑하게 추출하는 중입니다..."):
            parsed_events = analyze_text_with_ai(user_input)
            
        if parsed_events:
            st.subheader("🔍 AI가 파악한 일정 목록")
            st.json(parsed_events)
            
            with st.spinner("📅 구글 캘린더에 일정을 쓰는 중..."):
                upload_to_calendar(parsed_events)
