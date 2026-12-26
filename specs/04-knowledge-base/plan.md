# Plan: Help center knowledge base

- Spec: specs/04-knowledge-base/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
One new file, `copilot/knowledge.py`, holds the whole path: load pages, cut them into chunks, store them, search them. LangChain's text splitters cut the text, and `PineconeVectorStore` stores and searches. The Pinecone client and the embedding model are passed in, never created here, so tests can pass fakes. Two terminal commands use it: `rebuild-index` and `search`.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/knowledge.py` | new | Load, cut, store and search the help pages (K1 to K8) |
| `copilot/config.py` | changed | Adds `get_index_name()` and `get_min_score()` |
| `copilot/cli.py` | changed | Adds `rebuild-index` and `search "question"` |
| `tests/fakes.py` | changed | Adds `FakePinecone`, a small in-memory Pinecone |
| `tests/test_knowledge.py` | new | One test for every acceptance criterion |

## 3. Data
One record in Pinecone:

```
id:       "03-delivery-times-and-fees.md#1"
values:   [0.021, -0.044, ...]            768 numbers
metadata: text    "Delivery times and fees › Delivery fee\nThe delivery fee is Rs 150 ..."
          file    "03-delivery-times-and-fees.md"
          title   "Delivery times and fees"
          heading "Delivery fee"
          source  "Delivery times and fees › Delivery fee"
```

The first line of the text is the source. A short chunk like "Within 7 days of delivery." says little alone; with its title and heading the embedding knows the topic. The 800 characters include this line.

Index: metric cosine, size taken from the embedding model, Pinecone serverless on AWS us-east-1 (the only region of the free plan).

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `load_help_pages(folder="data/help")` | folder | one `Document` per page with `file` and `title` | K1 |
| `split_pages(pages, max_chars=800)` | pages | chunks with `file`, `title`, `heading`, `source` | K2 |
| `build_index(client, embeddings, collection="quickbasket-help", folder="data/help")` | Pinecone client, embedding model, index name, folder | `{"pages": int, "chunks": int}` | K3, K4, K5 |
| `HelpSearch(client, embeddings, collection="quickbasket-help", min_score=0.6)` | same | object with the two methods below | |
| `HelpSearch.top_chunks(query)` | text | the 3 best chunks, with no cutoff | K6 |
| `HelpSearch.search(query)` | text | `{"found", "results", "error"}` | K6, K7, K8 |

The names come from TECH-REQUIREMENTS-PHASE-2 section 4. Pinecone index names cannot contain `_`, so the default is `quickbasket-help`.

Order of a rebuild: load and cut the pages, make one test embedding, and only then delete the old index. If a key is wrong or the folder is empty, the old index stays.

## 5. Screens
Terminal only:
- `uv run python -m copilot.cli rebuild-index` prints `Pages: 20, chunks: 53`.
- `uv run python -m copilot.cli search "How much is delivery?"` prints the 3 best chunks with their scores, the cutoff, and FOUND or NOT FOUND.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_K1a_loads_20_pages_with_titles` | K1-a | `tests/test_knowledge.py` |
| `test_K2a_page_is_cut_at_headings` | K2-a | `tests/test_knowledge.py` |
| `test_K2b_all_pages_give_53_small_chunks` | K2-b | `tests/test_knowledge.py` |
| `test_K2c_long_section_is_cut_with_overlap` | K2-c | `tests/test_knowledge.py` |
| `test_K2d_limit_is_exactly_800` | K2-d | `tests/test_knowledge.py` |
| `test_K2e_text_before_first_heading_is_kept` | Edge case | `tests/test_knowledge.py` |
| `test_K3a_index_size_comes_from_embedding_model` | K3-a | `tests/test_knowledge.py` |
| `test_K5a_build_stores_every_chunk` | K5-a | `tests/test_knowledge.py` |
| `test_K5b_building_twice_gives_no_duplicates` | K5-b | `tests/test_knowledge.py` |
| `test_K5c_empty_folder_keeps_old_index` | K5-c | `tests/test_knowledge.py` |
| `test_K5d_broken_embeddings_keep_old_index` | K5-d | `tests/test_knowledge.py` |
| `test_K6a_exact_text_is_first_with_high_score` | K6-a | `tests/test_knowledge.py` |
| `test_K6b_result_has_exact_parts` | K6-b | `tests/test_knowledge.py` |
| `test_K7a_unrelated_text_is_not_found` | K7-a | `tests/test_knowledge.py` |
| `test_K7b_score_at_and_below_cutoff` | K7-b | `tests/test_knowledge.py` |
| `test_K7c_empty_question_uses_no_ai_call` | Edge case | `tests/test_knowledge.py` |
| `test_K8a_unreachable_database_does_not_crash` | K8-a | `tests/test_knowledge.py` |
| `test_K8b_search_recovers_after_failure` | K8-b | `tests/test_knowledge.py` |
| `test_K5e_rebuild_command_prints_counts` | K5 | `tests/test_knowledge.py` |
| `test_K6c_search_command_prints_scores` | Section 5 | `tests/test_knowledge.py` |

## 7. Risks
- **Fake embeddings have no meaning.** Tests prove that the code is right, not that the search is good. The real check uses the 20 questions in `evals/help_cases.jsonl` and the 10 in `evals/handover_cases.jsonl`.
- **The cutoff of 0.6 may not fit Gemini's scores.** We print the scores of good and bad questions and then choose. Result: section 8.
- **Pinecone needs a moment before new records can be searched.** The rebuild waits until all records are counted.
- **For a few seconds during a rebuild there is no index.** Searches then answer "cannot be reached" (K8).

## 8. Choosing the cutoff (measured 2026-12-26 with gemini-embedding-001, 768 numbers)
The expected page was among the 3 results for 20 of 20 help questions, before any cutoff.

| Questions | Lowest best score | Highest best score |
|---|---|---|
| 20 the help center can answer | 0.640 (next lowest 0.701) | 0.777 |
| 10 it cannot answer | 0.563 | 0.679 |

| Cutoff | Good questions kept | Unanswerable questions rejected |
|---|---|---|
| 0.60 | 20 of 20 | 4 of 10 |
| 0.67 | 19 of 20 | 8 of 10 |
| **0.69** | **19 of 20** | **10 of 10** |
| 0.72 | 16 of 20 | 10 of 10 |

We use **0.69**. The one good question we lose is "Can you deliver to Hawke's Bay?" (0.640). It becomes "not found", which is safer than a made-up answer. The sample is small, so check it again when the pages or the embedding model change.
