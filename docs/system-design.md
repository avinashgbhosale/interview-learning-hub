# System design guide

## The framework

Every case study and mock interview follows the same seven phases (about 42 minutes):

| Phase | Minutes | Goal |
| --- | --- | --- |
| 1. Requirements | 5 | Functional scope, then scale, latency, availability, consistency |
| 2. Estimates | 4 | Read and write QPS, storage, bandwidth |
| 3. API | 4 | Three to five endpoints |
| 4. Data model | 5 | Entities, keys, indexes, which store |
| 5. High-level design | 8 | Boxes and arrows for the main paths |
| 6. Deep dives | 12 | The two or three hardest parts |
| 7. Trade-offs | 4 | Bottlenecks, failures, monitoring, next steps |

## Concepts

16 concepts in `learning_hub/sysdesign/concepts.py`: scalability, load balancing, caching, CDN, replication, sharding, consistent hashing, CAP, message queues, rate limiting, databases, indexing, API design, reliability, observability and unique IDs.

Each has key points, trade-offs, an interview tip and a short quiz. Quiz scores are saved; the best score shows on the concept card.

## Case studies

10 worked designs in `learning_hub/sysdesign/cases.py`: URL shortener, rate limiter, chat, news feed, video streaming, ride sharing, notifications, search autocomplete, distributed cache and web crawler.

## Mock interviews

Open a case and choose **Start a mock interview**:

1. Start the timer. The current phase is highlighted as time passes.
2. Talk out loud and sketch on paper. Do not open the worked design.
3. Afterwards tick what you covered and press **Score my interview**. You get a verdict and the points you missed.
4. Compare with the worked design, then re-read the linked concepts.

## AI interviewer

Open a case and choose **Practise with the AI interviewer**:

1. Press **Start interview**. The interviewer opens with the problem and asks one question at a time.
2. Type your answer (Ctrl+Enter sends it). It follows the seven phases, and probes answers that are vague or have no numbers. An interview is at most 12 answers.
3. Press **End interview and get feedback**. You get a verdict, a 1–5 score and comment for each phase, strengths, improvements, and which checklist points you covered or missed. The result is saved with your other mock interviews.

Use a real model for this: it reacts to what you actually said. Treat the grade as a second opinion rather than a verdict; models sometimes bundle questions or miss a point you made, so check the missed list against the worked design. The offline mock model walks the phases in a fixed order and grades by keyword overlap and answer length, which is only good enough to try the flow. The transcript lives in your browser, so reloading the page starts over.

## The estimator

**System design → Open the estimation calculator** turns assumptions into numbers:

- daily writes and reads, average and peak QPS, read-to-write ratio
- storage per day, over the retention period, and with replication
- ingress and egress bandwidth
- cache size for the hot fraction of daily reads
- app servers needed at peak

```python
from learning_hub.sysdesign.estimator import EstimateInput, estimate

result = estimate(EstimateInput(daily_active_users=50_000_000, writes_per_user_per_day=40))
for line in result["summary"]:
    print(line["label"], line["value"])
```

Numbers worth memorising: a day is about 86,400 seconds, so 1 million requests a day is roughly 12 per second; 1 KB × 1 billion is 1 TB.

## Add a concept

Append a dictionary to `CONCEPTS` with `id`, `title`, `summary`, `points`, `tradeoffs`, `interview_tip` and `quiz`. Build quiz questions with `_q(question, options, answer_index, why)`.

## Add a case study

Append a dictionary to `CASES` with these keys:

| Key | Content |
| --- | --- |
| `id`, `title`, `difficulty`, `prompt` | Identity and the interviewer's opening line |
| `concepts` | Ids of related concepts (must exist) |
| `requirements` | `{"functional": [...], "non_functional": [...]}` |
| `estimates`, `api`, `data_model`, `high_level`, `tradeoffs` | Lists of short lines |
| `diagram` | ASCII diagram |
| `deep_dives` | List of `{"title", "body"}` |
| `checklist` | At least five points a strong answer covers; used for mock scoring |
| `follow_ups` | Questions an interviewer might ask next |

Run `pytest tests/test_sysdesign.py` to check the structure.
