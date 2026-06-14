# AI 점심 메뉴 큐레이터 프로토타입

날씨와 사용자의 짧은 한마디만 바탕으로 점심 메뉴를 추천하는 Streamlit 프로토타입입니다.

## 실행 방법

```bash
pip install -r requirements.txt
streamlit run app.py
```

이 워크스페이스에서는 Windows CPython 기반 가상환경 `.venv-win`에 의존성이 설치되어 있습니다.

```powershell
D:\Python\Epitech_Project\.venv-win\Scripts\python.exe -m streamlit run app.py
```

## 환경변수

`.env.example`을 참고해 `.env` 파일을 만들 수 있습니다.

```bash
OPENWEATHER_API_KEY=your_openweathermap_api_key
OLLAMA_MODEL=llama3:latest
```

`OPENWEATHER_API_KEY`가 없으면 데모 날씨로 실행됩니다. LangChain 또는 Ollama가 준비되지 않은 경우에도 규칙 기반 추천으로 fallback됩니다.

## 현재 추천 기준

사용자가 세세한 문진을 입력하지 않아도 되도록, 앱은 아래 두 가지만 봅니다.

- 날씨: 지역의 현재 날씨, 온도, 습도
- 한마디: "아무거나", "가볍게", "피곤함", "따뜻한 거" 같은 짧은 표현

내부적으로는 한마디를 바로 점수화하지 않고, 먼저 `UserContext`로 해석합니다. Ollama가 실행 중이면 LLM이 먼저 문장의 맥락을 구조화하고, 실패할 때만 규칙 기반 해석으로 fallback합니다.

```text
한마디
-> LLM 맥락 해석(UserContext)
-> 실패 시 규칙 기반 fallback
-> 날씨와 음식 데이터 기반 점수화
-> 상위 후보 5개 추출
-> LLM 또는 fallback이 최종 1개 선택
```

현재 해석하는 맥락 예시는 다음과 같습니다.

- "회의 전에 냄새 안 나는 걸로": 냄새/흘림 부담, 빠르게 먹기, 맵지 않게
- "어제 술 마셔서 해장": 해장, 따뜻한 국물
- "입맛 없는데 시원하게": 입맛 없음, 산뜻함, 가벼운 식사
- "든든하지만 무겁진 않게": 중간 포만감
- "돈가스 말고": 특정 메뉴 제외
- "더운 음식", "뜨거운 음식": 더운 날씨가 아니라 뜨겁거나 따뜻한 음식 선호

## 구조

```text
app.py                            Streamlit 화면
data/foods.json                   메뉴 데이터
services/weather_service.py       날씨 API와 fallback
services/context_service.py       한마디 맥락 해석
services/scoring_service.py       날씨와 한마디 기반 점수화
services/llm_service.py           선택적 LangChain/Ollama 큐레이션
services/recommendation_service.py 추천 파이프라인
```
