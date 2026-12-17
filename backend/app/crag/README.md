# CRAG 테스트

## 설정
backend/.env에 OpenAI API 키 넣기 (팀원 그래프 코드와 같은 키 사용)

```
OPENAI_API_KEY=발급받은키
```
- 모델은 crag/config.py의 llm_model 값 (gpt-5.6-luna)
- 그래프: 팀원 그래프 결과(backend/output/export/, 없으면 export/sample/)를 씀. 둘 다 없으면 python -m app.graph.run_all 로 먼저 만들기

## 실행 (backend 폴더에서)
```
pip install -r requirements.txt
python -m app.crag.run "인공지능서비스구현 직무에 필요한 과목과 NCS 능력단위는?"
```
- 질문에 그래프에 있는 직무(세분류)·과목·직업 이름이 들어가야 그래프 근거가 나옴


## 구조
- run.py의 build_pipeline에서 구현체를 만들어 CRAGPipeline에 넣어줌 (의존성 주입)
- CRAGPipeline은 interfaces.py의 Retriever / Evaluator / LLM 인터페이스만 앎 (Strategy)
- 그래프 데이터는 app/repositories/graph_repository.py(그래프 저장소)에서 받음. 배치의 [A] 직업 → 직무, [B] 직무 → 과목과 같이 씀

## 파일
- config.py : 설정 (판정 기준 점수, top_k, 모델)
- models.py : 데이터 구조 (Document, Source, Action, CRAGResult)
- interfaces.py : 인터페이스 (Retriever, Evaluator, LLM)
- graph_retriever.py : 그래프 검색기 (GraphRetriever, 그래프 저장소를 받아서 근거 문장으로 변환)
- web_search.py : 웹 검색기 (DuckDuckGoRetriever)
- evaluator.py : 근거 평가기 (LLMRelevanceEvaluator)
- llm.py : LLM (OpenAILLM)
- pipeline.py : CRAG 흐름 (CRAGPipeline)
- run.py : 조립(build_pipeline) + 터미널 실행
