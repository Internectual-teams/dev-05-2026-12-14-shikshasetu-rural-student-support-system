# ShikshaSetu Rural Student Support System

**Team-gamma** · Internectual Project Team · Sprint 2026-12-14 to 2026-12-18

## Client: Gramin Shiksha Vikas Foundation

Gramin Shiksha Vikas Foundation operates rural education centers across three states in India. Field coordinators struggle to track student attendance, assessment scores, and resource allocation manually. They need a unified offline-capable system that cleans incoming CSV logs, trains a machine learning pipeline to predict student dropout risks, and provides an agentic retrieval-augmented generation assistant to answer coordinator queries based on curriculum guides.

**Sprint goal:** Build an integrated rural education support system to ingest student records, clean data, provide ML-based performance prediction, and run an RAG-powered query assistant for field coordinators.

## Team and parts

- **Ajithkumar**: ML Model & Prediction Service (integration owner this week)

- **Chaithanya Kumar Mandula**: Agentic AI RAG Assistant

- **Divi Venkata Jeswanth Kumar **: Data Pipeline & CLI Tool

- **Kunal Sable**: Core UI & Dashboard

## Contract between the parts

Repository structure:
- /data_pipeline (Owner: Divi - Python Development)
- /ml_service (Owner: Ajithkumar - AI & Machine Learning)
- /rag_assistant (Owner: Chaithanya - Agentic AI Development)
- /core_ui (Owner: Kunal - Software Development)

Shared files:
- file: data/student_raw.csv | produced by: data_pipeline | used by: ml_service, core_ui | ready by: day 2 | sample copy: student_id,attendance_rate,test_score,state,dropout_risk
- file: data/curriculum_chunks.json | produced by: rag_assistant | used by: core_ui | ready by: day 3 | sample copy: chunk_id,content,embedding

Interfaces:
- ML Prediction API: Python function `predict_dropout(student_record_dict)` returning `{'risk_score': float, 'recommendation': str}`.
- RAG Query API: Python function `query_curriculum(question_str)` returning `{'answer': str, 'citations': list}`.

Running together:
Run `python data_pipeline/cleaner.py` to generate processed records, then run `python ml_service/train_model.py` and `python rag_assistant/retriever.py`, and finally launch the core app via the provided runner script.

## How we work

1. Create a branch named after your ticket key (for example `aiml-07-w5-02`). Never push directly to `main`.

2. Build your ticket in your part's folder. Commit often with clear messages.

3. Open a pull request into `main` and submit the PR link on your ticket in the Internectual workspace.

4. Review one teammate's pull request every week (comment and approve).

5. The integration owner merges approved pull requests, makes everything run together, updates this README with run steps and the live demo link.



_This repository is private during the sprint and becomes public afterwards so you can show it in your portfolio._