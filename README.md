# Clinical Insights Agent

An AI agent that answers questions about drugs, side effects and clinical trials using **public data only**.
It decides for each question whether to **query a database (text-to-SQL)**, **search documents (RAG)**, or **do both (hybrid)**, and it always shows its sources.

> **Status:** in progress (started December 2026)

---

## Why this project

Clinical and drug information is split across two kinds of sources:

- **Structured data** (tables): adverse event reports, trial records, approved products
- **Unstructured text** (documents): drug labels, product monographs, trial descriptions

Most chatbots handle only one of them. This agent handles both, and picks the right one for each question.

## Example questions

| Question                                                                                                 | Route  |
| -------------------------------------------------------------------------------------------------------- | ------ |
| "How many adverse event reports mention metformin in 2024?"                                              | SQL    |
| "What does the label say about metformin and kidney problems?"                                           | RAG    |
| "Which diabetes drugs have the most serious adverse event reports, and what do their labels warn about?" | Hybrid |
| "How many phase 3 trials for type 2 diabetes are recruiting in Canada?"                                  | SQL    |

## How it works

```
User question
     │
     ▼
 Router agent (LangGraph)
     │
     ├── SQL agent ──► Database (FAERS, ClinicalTrials.gov, Health Canada DPD)
     ├── RAG agent ──► Vector store (drug labels, product monographs)
     └── Hybrid    ──► both, then combine
     │
     ▼
 Answer + sources (SQL query shown, documents cited)
```

## Data sources (all public)

| Source                                                                                                                                                | Type              | What it holds                |
| ----------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------- | ---------------------------- |
| [openFDA / FAERS](https://open.fda.gov/apis/drug/event/)                                                                                              | Structured        | Drug adverse event reports   |
| [ClinicalTrials.gov API v2](https://clinicaltrials.gov/data-api/api)                                                                                  | Structured + text | Clinical trial records       |
| [Health Canada Drug Product Database](https://www.canada.ca/en/health-canada/services/drugs-health-products/drug-products/drug-product-database.html) | Structured        | Drugs approved in Canada     |
| [openFDA drug labels](https://open.fda.gov/apis/drug/label/)                                                                                          | Text              | Official drug label sections |
| Health Canada product monographs                                                                                                                      | Text              | Detailed drug documents      |

Scope: one therapeutic area first (type 2 diabetes), then grow.

## Tech stack

- **Python**
- **LangGraph / LangChain**: router and agents
- **PostgreSQL**: structured data
- **Vector store** (Chroma or FAISS): document search
- **LLMs**: GPT-4o, plus a small open-source model fine-tuned for text-to-SQL (Hugging Face)
- **Streamlit**: simple demo UI

## Evaluation

The agent is tested on a fixed set of questions with known answers.

| Metric                               | Result        |
| ------------------------------------ | ------------- |
| Router accuracy (SQL / RAG / hybrid) | _coming soon_ |
| SQL accuracy (correct result)        | _coming soon_ |
| RAG answer groundedness              | _coming soon_ |
| Cost per question                    | _coming soon_ |
| Average response time                | _coming soon_ |

Model comparison (GPT-4o vs fine-tuned open-source model): _coming soon_

## Project structure

```
agent/       router and agents (SQL, RAG, hybrid)
sql/         database schema and loading scripts
rag/         document loading, chunking, embeddings
data/        download scripts (raw data is not stored in the repo)
eval/        test questions and evaluation scripts
notebooks/   exploration
app/         Streamlit demo
```

## Getting started

```bash
git clone https://github.com/hanifi1/clinical-insights-agent.git
cd clinical-insights-agent
pip install -r requirements.txt
cp .env.example .env   # add your API keys
```

_More steps will be added as the project grows._

## Roadmap

- [ ] Load FAERS and ClinicalTrials.gov data into PostgreSQL
- [ ] Text-to-SQL agent
- [ ] RAG pipeline on drug labels
- [ ] Router agent (SQL / RAG / hybrid)
- [ ] Evaluation set and first results
- [ ] Fine-tune a small open-source model for text-to-SQL and compare with GPT-4o
- [ ] Streamlit demo

## Disclaimer

This is a learning and portfolio project. It is **not medical advice** and must not be used for medical decisions.
FAERS reports do not prove that a drug caused a side effect.

## Author

**Mahdi Hanifi**, Data Scientist, Montreal
[GitHub](https://github.com/hanifi1)
