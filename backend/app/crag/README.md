# CRAG 테스트

## 설정
루트의 .env에 OpenAI API 키 넣기 (platform.openai.com에서 발급)

```
LLM_API_KEY=발급받은키
```
- 모델은 crag/config.py의 llm_model 값 (gpt-5.6-terra)

## 실행 (backend 폴더에서)
```
pip install -r requirements.txt
python -m app.crag.run "백엔드 개발자가 되려면 어떤 과목을 들어야 해?"
```

## 테스트 질문 예시
- CORRECT 예상: 백엔드 개발자가 되려면 어떤 과목을 들어야 해?
- AMBIGUOUS 예상: 웹서버프레임워크는 어떤 NCS 역량이랑 연결돼? (그래프에 연결 없음)
- INCORRECT 예상: 임베디드 개발자는 무슨 과목 들어야 해? (그래프에 없음)

## 단위 테스트 (LLM, 네트워크 없이)
```
python -m unittest discover tests
```

## 구조
- run.py의 build_pipeline에서 구현체를 만들어 CRAGPipeline에 넣어줌 (의존성 주입)
- CRAGPipeline은 interfaces.py의 Retriever / Evaluator / LLM 인터페이스만 앎 (Strategy)
- Neo4j로 바꿀 때: Retriever를 구현한 Neo4jRetriever를 만들고 build_pipeline에서 교체

## 파일
- config.py : 설정 (판정 기준 점수, top_k, 모델)
- models.py : 데이터 구조 (Document, Source, Action, CRAGResult)
- interfaces.py : 인터페이스 (Retriever, Evaluator, LLM)
- graph_retriever.py : 그래프 검색기 (SampleGraphRetriever)
- web_search.py : 웹 검색기 (DuckDuckGoRetriever)
- evaluator.py : 근거 평가기 (LLMRelevanceEvaluator)
- llm.py : LLM (OpenAILLM)
- pipeline.py : CRAG 흐름 (CRAGPipeline)
- run.py : 조립(build_pipeline) + 터미널 실행
- sample_graph.json : 테스트용 샘플 그래프 (실제 NCS 코드 아님)
- backend/tests/test_crag_pipeline.py : 단위 테스트
