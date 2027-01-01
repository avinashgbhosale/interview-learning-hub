"""Core system design concepts, each with a short quiz."""

from __future__ import annotations

from typing import Any


def _q(question: str, options: list[str], answer: int, why: str) -> dict[str, Any]:
    return {"question": question, "options": options, "answer": answer, "why": why}


CONCEPTS: list[dict[str, Any]] = [
    {
        "id": "scalability",
        "title": "Scalability: vertical vs horizontal",
        "summary": (
            "Scaling up means a bigger machine; scaling out means more machines. Scaling out "
            "needs stateless services so any node can serve any request."
        ),
        "points": [
            "Vertical scaling is simple but has a hard ceiling and a single point of failure.",
            "Horizontal scaling needs a load balancer and state moved out of the process "
            "(sessions in a shared store, files in object storage).",
            "Measure first: find the bottleneck (CPU, memory, disk I/O, network, a lock) before adding boxes.",
            "Databases are the hard part: scale reads with replicas and caches, writes with partitioning.",
        ],
        "tradeoffs": [
            "More nodes means more failure modes: partial failure, retries, consistency.",
            "Stateless services are easy to scale; the state still has to live somewhere.",
        ],
        "interview_tip": (
            "Say which tier you are scaling and why. 'Add servers' without naming the bottleneck is a red flag."
        ),
        "quiz": [
            _q(
                "What must be true of an app tier before you can put it behind a load balancer and add nodes freely?",
                [
                    "It uses a NoSQL database",
                    "It keeps no per-user state in process memory",
                    "It is written in a compiled language",
                    "It runs on bigger machines",
                ],
                1,
                "If session state lives in one process, requests routed to another node lose it.",
            ),
            _q(
                "Which is a limit of vertical scaling?",
                [
                    "It requires sharding",
                    "It makes the service stateless",
                    "There is a maximum machine size and it stays a single point of failure",
                    "It increases network hops",
                ],
                2,
                "One bigger box is still one box.",
            ),
        ],
    },
    {
        "id": "load-balancing",
        "title": "Load balancing",
        "summary": (
            "A load balancer spreads requests across healthy backends and hides individual node failures from clients."
        ),
        "points": [
            "Layer 4 balances TCP/UDP connections; layer 7 understands HTTP and can route by path, header or cookie.",
            "Algorithms: round robin, weighted, least connections, and hashing on a key for affinity.",
            "Health checks remove bad nodes; connection draining lets in-flight requests finish.",
            "The balancer itself must be redundant (active-passive pair, or anycast/DNS across several).",
        ],
        "tradeoffs": [
            "Sticky sessions simplify state but unbalance load and hurt failover.",
            "Layer 7 gives smarter routing and TLS termination at the cost of more CPU per request.",
        ],
        "interview_tip": "Mention health checks and what happens to in-flight requests when a node dies.",
        "quiz": [
            _q(
                "Backends hold long-lived connections of very different durations. Which algorithm fits best?",
                ["Round robin", "Least connections", "Random", "DNS round robin"],
                1,
                "Least connections accounts for connections that are still open.",
            ),
            _q(
                "What does a layer 7 load balancer do that a layer 4 one cannot?",
                [
                    "Balance TCP connections",
                    "Route by URL path or HTTP header",
                    "Perform health checks",
                    "Use more than one backend",
                ],
                1,
                "Only layer 7 parses the HTTP request.",
            ),
        ],
    },
    {
        "id": "caching",
        "title": "Caching",
        "summary": (
            "Keep the results of expensive work close to where they are needed. Most systems "
            "are read-heavy with a small hot set, which is exactly what caches exploit."
        ),
        "points": [
            "Layers: browser, CDN, reverse proxy, application cache (Redis/Memcached), database buffer pool.",
            "Cache-aside: read the cache, on a miss read the database and fill the cache. "
            "Write-through writes both; write-behind writes the cache and flushes later.",
            "Eviction: LRU is the usual default; LFU suits stable popularity; TTL bounds staleness.",
            "Invalidate on write (delete the key) rather than updating it, to avoid racing writers.",
            "Failure modes: stampede on a hot key expiring (use locks or early refresh), "
            "penetration by keys that do not exist (cache negatives or use a Bloom filter), "
            "avalanche when many keys expire together (add jitter to TTLs).",
        ],
        "tradeoffs": [
            "A cache trades freshness for latency; decide how stale each kind of data may be.",
            "A cache that the system cannot survive without is a dependency, not an optimisation.",
        ],
        "interview_tip": "State the pattern, the TTL, the eviction policy and how a write invalidates.",
        "quiz": [
            _q(
                "A very hot key expires and thousands of requests hit the database at once. What is this called?",
                ["Cache penetration", "Cache stampede", "Write skew", "Cold start"],
                1,
                "Many concurrent misses recompute the same value; fix with a lock or early refresh.",
            ),
            _q(
                "In cache-aside, what should a write to the database usually do to the cached entry?",
                [
                    "Nothing",
                    "Delete it so the next read refills it",
                    "Double its TTL",
                    "Copy it to another key",
                ],
                1,
                "Deleting avoids two writers leaving a stale value behind.",
            ),
            _q(
                "Requests for ids that do not exist bypass the cache and hammer the database. A cheap defence is:",
                [
                    "A Bloom filter of existing ids",
                    "Larger TTLs",
                    "More replicas",
                    "Sticky sessions",
                ],
                0,
                "A Bloom filter answers 'definitely not present' without touching the database.",
            ),
        ],
    },
    {
        "id": "cdn",
        "title": "Content delivery networks",
        "summary": (
            "A CDN caches content at edge locations near users, cutting latency and taking load off the origin."
        ),
        "points": [
            "Pull CDNs fetch from the origin on the first miss; push CDNs are uploaded to ahead of time.",
            "Control caching with Cache-Control headers and versioned file names (app.3f2a.js) so a deploy never needs a purge.",
            "Good for static assets, images, video segments, and increasingly for cacheable API responses.",
            "Edges also terminate TLS and absorb DDoS traffic.",
        ],
        "tradeoffs": [
            "Purging is slow and eventually consistent; prefer immutable URLs.",
            "Personalised responses are hard to cache; split the page into cacheable and private parts.",
        ],
        "interview_tip": "Whenever the design serves media or static files, put a CDN in front and say how it is invalidated.",
        "quiz": [
            _q(
                "What is the most reliable way to ship a new version of a cached JavaScript bundle?",
                [
                    "Purge the CDN on every deploy",
                    "Set a TTL of zero",
                    "Change the file name to include a content hash",
                    "Disable the CDN for scripts",
                ],
                2,
                "A new URL is a new cache entry; old clients keep the old file, nobody gets a mix.",
            ),
        ],
    },
    {
        "id": "replication",
        "title": "Database replication",
        "summary": (
            "Copies of the same data on several nodes give read scale and survive node loss. "
            "The hard questions are who accepts writes and how far behind replicas may be."
        ),
        "points": [
            "Single-leader: one node takes writes, followers replay its log. Simple, and the usual default.",
            "Synchronous replication loses no acknowledged write but blocks when a replica is slow; "
            "asynchronous is fast but a failover can lose recent writes.",
            "Replication lag causes stale reads; fix read-your-writes by reading the leader for a short while after a write.",
            "Multi-leader and leaderless (quorum: W + R > N) accept writes in more places and must resolve conflicts.",
            "Failover needs a way to pick one new leader and fence the old one, or you get split brain.",
        ],
        "tradeoffs": [
            "Replicas scale reads, not writes.",
            "Stronger durability guarantees cost write latency and availability.",
        ],
        "interview_tip": "Say sync or async, and what a user sees right after they write.",
        "quiz": [
            _q(
                "A user edits their profile, refreshes, and sees the old value. The likely cause is:",
                [
                    "A deadlock",
                    "Reading from a lagging asynchronous replica",
                    "A hash collision",
                    "A full disk",
                ],
                1,
                "The read went to a follower that had not applied the write yet.",
            ),
            _q(
                "With N = 3 replicas, which quorum setting guarantees a read sees the latest acknowledged write?",
                ["W = 1, R = 1", "W = 1, R = 2", "W = 2, R = 2", "W = 2, R = 1"],
                2,
                "W + R > N means the read set and the write set overlap in at least one node.",
            ),
        ],
    },
    {
        "id": "sharding",
        "title": "Partitioning (sharding)",
        "summary": (
            "Split one dataset across nodes so each holds a slice. This is how write volume "
            "and data size scale beyond one machine."
        ),
        "points": [
            "Range partitioning keeps keys ordered (good for scans) but hot ranges overload one shard.",
            "Hash partitioning spreads load evenly but loses range queries.",
            "Choose the shard key from the main query: the common lookups should hit one shard.",
            "Cross-shard joins and transactions are expensive; denormalise or use sagas.",
            "Rebalancing: use many virtual partitions or consistent hashing so adding a node moves little data.",
            "Celebrity or hot keys need special handling: split the key, or cache in front.",
        ],
        "tradeoffs": [
            "Sharding adds operational complexity; exhaust replicas, caching and vertical scaling first.",
            "A shard key is very hard to change later.",
        ],
        "interview_tip": "Name the shard key and walk through the two most common queries against it.",
        "quiz": [
            _q(
                "A chat system shards messages by user_id % 16 and then needs 20 shards. The main problem is:",
                [
                    "Modulo is slow",
                    "Almost every key maps to a different shard, forcing a near-total data move",
                    "user_id cannot be hashed",
                    "16 is not prime",
                ],
                1,
                "Changing the modulus remaps most keys; consistent hashing or fixed virtual partitions avoid this.",
            ),
            _q(
                "Which shard key suits 'show all orders of a customer'?",
                ["order timestamp", "customer id", "random uuid", "product id"],
                1,
                "All of a customer's orders land on one shard, so the query touches one node.",
            ),
        ],
    },
    {
        "id": "consistent-hashing",
        "title": "Consistent hashing",
        "summary": (
            "Place nodes and keys on the same hash ring; a key belongs to the next node "
            "clockwise. Adding or removing a node only moves the keys next to it."
        ),
        "points": [
            "With N nodes, a membership change moves about 1/N of the keys instead of nearly all of them.",
            "Virtual nodes (many ring positions per server) even out the load and let bigger servers take more.",
            "Replicate by also storing a key on the next few distinct nodes on the ring.",
            "Used by distributed caches, Dynamo-style stores and some load balancers.",
        ],
        "tradeoffs": [
            "Lookups need the ring membership, so clients or a proxy must track it.",
            "Without virtual nodes the distribution is badly skewed.",
        ],
        "interview_tip": "Mention virtual nodes unprompted; it is the follow-up question.",
        "quiz": [
            _q(
                "Why are virtual nodes used in consistent hashing?",
                [
                    "To encrypt keys",
                    "To spread each server over many ring positions and balance load",
                    "To make hashing faster",
                    "To avoid replication",
                ],
                1,
                "A few random points per server give uneven arcs; many points average out.",
            ),
            _q(
                "A 10-node ring loses one node. Roughly what share of keys move?",
                ["100%", "50%", "10%", "0%"],
                2,
                "Only the keys owned by the lost node move, about 1/N.",
            ),
        ],
    },
    {
        "id": "cap-theorem",
        "title": "CAP and consistency models",
        "summary": (
            "During a network partition a distributed store must choose: refuse some requests "
            "(stay consistent) or answer with possibly stale data (stay available)."
        ),
        "points": [
            "Partitions happen, so the real choice is C or A while one is in progress.",
            "PACELC adds: even with no partition, you trade latency against consistency.",
            "Strong (linearizable) consistency behaves like a single copy; eventual consistency converges when writes stop.",
            "In between: read-your-writes, monotonic reads, causal consistency.",
            "Pick per feature: payments and inventory want CP; feeds, likes and view counts are fine with AP.",
        ],
        "tradeoffs": [
            "Strong consistency costs latency and availability.",
            "Eventual consistency pushes conflict handling into the application.",
        ],
        "interview_tip": "Do not label the whole system CP or AP; decide per data type and say why.",
        "quiz": [
            _q(
                "During a partition, a CP system will:",
                [
                    "Serve stale data",
                    "Reject or block requests it cannot serve consistently",
                    "Drop the partition tolerance",
                    "Double its replicas",
                ],
                1,
                "It gives up availability on the minority side to avoid divergent data.",
            ),
            _q(
                "Which feature most clearly needs strong consistency?",
                [
                    "A like counter",
                    "A news feed",
                    "Deducting an account balance",
                    "A trending list",
                ],
                2,
                "Double spending is unacceptable; a slightly stale like count is not.",
            ),
        ],
    },
    {
        "id": "message-queues",
        "title": "Message queues and streams",
        "summary": (
            "A queue decouples the service that produces work from the one that does it, "
            "absorbing bursts and letting each side scale and fail independently."
        ),
        "points": [
            "Queues (SQS, RabbitMQ) hand each message to one consumer; logs (Kafka) keep an ordered, replayable stream per partition.",
            "Delivery is at-least-once in practice, so consumers must be idempotent (dedupe on a message id).",
            "Ordering is only guaranteed within a partition; pick the partition key accordingly.",
            "Dead-letter queues hold messages that keep failing; back-pressure stops producers overrunning consumers.",
            "Use for email, notifications, fan-out, media processing, and anything the user need not wait for.",
        ],
        "tradeoffs": [
            "Asynchrony improves resilience but makes the flow eventually consistent and harder to trace.",
            "Exactly-once delivery is really at-least-once plus idempotent processing.",
        ],
        "interview_tip": "When you add a queue, say what happens on consumer failure and on duplicate delivery.",
        "quiz": [
            _q(
                "A consumer crashes after processing a message but before acknowledging it. With at-least-once delivery:",
                [
                    "The message is lost",
                    "The message is delivered again, so processing must be idempotent",
                    "The queue deletes itself",
                    "Ordering is violated globally",
                ],
                1,
                "The broker cannot tell the work was done, so it redelivers.",
            ),
            _q(
                "In Kafka, ordering is guaranteed:",
                [
                    "Across the whole topic",
                    "Within a partition",
                    "Never",
                    "Only with one consumer group",
                ],
                1,
                "Each partition is an ordered log; different partitions are independent.",
            ),
        ],
    },
    {
        "id": "rate-limiting",
        "title": "Rate limiting",
        "summary": (
            "Cap how many requests a client may make in a period to protect the service and share capacity fairly."
        ),
        "points": [
            "Token bucket: tokens refill at a steady rate up to a burst size; simple and allows bursts.",
            "Leaky bucket smooths output to a constant rate.",
            "Fixed window counters are cheap but allow 2x at the window edge; a sliding window log is exact but memory-heavy; "
            "a sliding window counter approximates it cheaply.",
            "In a cluster, keep counters in a shared store (Redis with an atomic script) or accept approximate per-node limits.",
            "Return 429 with Retry-After, and decide whether to fail open or closed when the limiter is down.",
        ],
        "tradeoffs": [
            "Exact global limits cost a network hop per request.",
            "Failing open keeps the service up but removes protection when you may need it most.",
        ],
        "interview_tip": "Pick an algorithm, say where the counter lives and what the client sees when limited.",
        "quiz": [
            _q(
                "Which algorithm lets a client briefly exceed the average rate while keeping the long-run rate bounded?",
                ["Leaky bucket", "Token bucket", "Fixed window", "Round robin"],
                1,
                "Saved-up tokens allow a burst up to the bucket size.",
            ),
            _q(
                "What is the weakness of a fixed window counter?",
                [
                    "It needs a sorted set",
                    "A client can send up to twice the limit across a window boundary",
                    "It cannot be stored in Redis",
                    "It blocks all traffic",
                ],
                1,
                "The end of one window and the start of the next can each carry a full quota.",
            ),
        ],
    },
    {
        "id": "databases",
        "title": "Choosing a database",
        "summary": (
            "Start from the access patterns. Relational databases are the default; reach for "
            "something else when a specific need justifies it."
        ),
        "points": [
            "Relational (Postgres, MySQL): joins, transactions, constraints. Scales further than people assume.",
            "Key-value (Redis, DynamoDB): single-key lookups at very high throughput.",
            "Wide-column (Cassandra, HBase): huge write volumes and time-ordered rows per partition.",
            "Document (MongoDB): nested records read and written as a whole.",
            "Search (Elasticsearch): inverted indexes for text and faceting; keep it as a secondary index, not the source of truth.",
            "Object storage (S3) for blobs; store only the pointer and metadata in the database.",
            "B-trees favour reads and range scans; LSM trees favour writes.",
        ],
        "tradeoffs": [
            "Denormalising speeds reads and complicates writes.",
            "Each extra datastore is another thing to operate, back up and keep consistent.",
        ],
        "interview_tip": "Justify the choice with a query: 'we read all messages of a chat by time, so partition by chat id, cluster by timestamp'.",
        "quiz": [
            _q(
                "Where should user-uploaded videos be stored?",
                [
                    "As BLOBs in the relational database",
                    "In object storage with a pointer in the database",
                    "In Redis",
                    "In the message queue",
                ],
                1,
                "Object stores are cheap, durable and CDN-friendly; databases are not built for large blobs.",
            ),
            _q(
                "Which storage engine design favours very high write rates?",
                ["B-tree", "LSM tree", "Heap file with no index", "Bitmap index"],
                1,
                "LSM trees turn random writes into sequential appends and compact later.",
            ),
        ],
    },
    {
        "id": "indexing",
        "title": "Indexes and query performance",
        "summary": (
            "An index lets the database find rows without scanning the table, at the cost of extra work on every write."
        ),
        "points": [
            "A composite index (a, b) serves filters on a, or a and b, but not on b alone (leftmost prefix).",
            "A covering index contains every column the query needs, so the table is never touched.",
            "Use keyset pagination (WHERE id > last_seen LIMIT n) instead of large OFFSETs.",
            "N+1 queries come from loading children one parent at a time; batch or join.",
            "Read the query plan; do not guess.",
        ],
        "tradeoffs": [
            "Every index slows inserts and updates and takes space.",
            "Low-selectivity columns (a boolean) rarely deserve their own index.",
        ],
        "interview_tip": "When you draw a table, list the indexes its main queries need.",
        "quiz": [
            _q(
                "An index on (country, city) can efficiently serve which filter?",
                [
                    "city = 'Pune'",
                    "country = 'IN' AND city = 'Pune'",
                    "population > 1000",
                    "None of these",
                ],
                1,
                "The leftmost column must be constrained for the index to narrow the search.",
            ),
            _q(
                "Why is OFFSET 1000000 LIMIT 20 slow?",
                [
                    "LIMIT is not indexed",
                    "The database still walks and discards a million rows",
                    "OFFSET locks the table",
                    "It forces a full vacuum",
                ],
                1,
                "Keyset pagination seeks directly to the next page instead.",
            ),
        ],
    },
    {
        "id": "api-design",
        "title": "API design",
        "summary": (
            "The API is the contract of the system. In an interview a handful of well-named "
            "endpoints anchors the rest of the design."
        ),
        "points": [
            "REST over HTTP for public and CRUD-style APIs; gRPC for internal low-latency calls; "
            "WebSockets or server-sent events when the server must push.",
            "Make writes idempotent with a client-supplied idempotency key so retries are safe.",
            "Paginate every list (cursor-based), and version the API from day one.",
            "Authenticate every call (tokens), authorise per resource, and rate limit per client.",
            "Long work returns 202 with a job id rather than holding the connection open.",
        ],
        "tradeoffs": [
            "Chatty fine-grained endpoints are flexible but cost round trips; coarse ones are faster but rigid.",
            "Push channels save polling but hold a connection per client.",
        ],
        "interview_tip": "Write three to five endpoints with request and response fields before drawing boxes.",
        "quiz": [
            _q(
                "A payment request times out and the client retries. What prevents a double charge?",
                [
                    "A longer timeout",
                    "An idempotency key the server deduplicates on",
                    "Using GET instead of POST",
                    "Sticky sessions",
                ],
                1,
                "The server recognises the repeated key and returns the first result.",
            ),
            _q(
                "Which transport fits a chat app that must deliver messages to the client instantly?",
                ["Plain polling every minute", "WebSocket", "Batch file upload", "SMTP"],
                1,
                "A persistent bidirectional connection lets the server push.",
            ),
        ],
    },
    {
        "id": "reliability",
        "title": "Reliability and fault tolerance",
        "summary": ("Assume every dependency fails sometimes. Design so one failure stays small instead of spreading."),
        "points": [
            "Timeouts on every remote call; retries with exponential backoff and jitter, only for idempotent operations.",
            "Circuit breakers stop calling a dependency that is failing, giving it room to recover.",
            "Bulkheads isolate resources (pools, queues) so one slow dependency cannot exhaust everything.",
            "Degrade gracefully: serve cached or partial results rather than an error page.",
            "Redundancy across zones; no single point of failure on the critical path.",
            "Availability maths: 99.9% is about 8.8 hours of downtime a year, 99.99% about 53 minutes; "
            "serial dependencies multiply, so two 99.9% services in a chain give 99.8%.",
        ],
        "tradeoffs": [
            "Retries can turn a small outage into a retry storm; cap and jitter them.",
            "Each extra nine costs far more than the last.",
        ],
        "interview_tip": "For each box you draw, be ready to answer 'what happens when this dies?'.",
        "quiz": [
            _q(
                "Why add jitter to retry backoff?",
                [
                    "To make logs easier to read",
                    "So clients do not all retry at the same instant",
                    "To speed up retries",
                    "To bypass rate limits",
                ],
                1,
                "Synchronised retries hit the recovering service in waves.",
            ),
            _q(
                "A request passes through three services, each 99.9% available. The chain is roughly:",
                ["99.99%", "99.9%", "99.7%", "97%"],
                2,
                "0.999^3 is about 0.997.",
            ),
        ],
    },
    {
        "id": "observability",
        "title": "Observability",
        "summary": (
            "You cannot operate what you cannot see. Metrics, logs and traces answer 'is it broken, where, and why'."
        ),
        "points": [
            "Metrics: the four golden signals are latency, traffic, errors and saturation.",
            "Track percentiles (p50, p95, p99), not averages; tail latency is what users feel.",
            "Structured logs with a request id; distributed traces follow one request across services.",
            "SLI is what you measure, SLO the target, and the error budget what you may spend on risk.",
            "Alert on symptoms users feel, not on every internal cause.",
        ],
        "tradeoffs": [
            "High-cardinality labels make metrics expensive.",
            "Too many alerts are as bad as none.",
        ],
        "interview_tip": "Close a design by naming two or three metrics you would alert on.",
        "quiz": [
            _q(
                "Why report p99 latency instead of the average?",
                [
                    "It is easier to compute",
                    "Averages hide the slow requests a meaningful share of users get",
                    "It is always lower",
                    "It ignores outliers",
                ],
                1,
                "A fine average can coexist with a terrible tail.",
            ),
        ],
    },
    {
        "id": "unique-ids",
        "title": "Unique ID generation",
        "summary": ("Distributed systems need ids that are unique without a central counter on every write."),
        "points": [
            "Auto-increment is simple but ties you to one writer and leaks volume.",
            "UUIDv4 is random and needs no coordination, but is 128 bits and scatters B-tree inserts.",
            "Snowflake-style ids pack timestamp + machine id + sequence into 64 bits: unique, roughly time-ordered, index friendly.",
            "A ticket server hands out id ranges to app nodes, so the central store is hit rarely.",
            "Clock skew matters for time-based ids; refuse to generate if the clock moves backwards.",
        ],
        "tradeoffs": [
            "Time-ordered ids are index friendly but reveal creation time.",
            "Random ids hide information and hurt locality.",
        ],
        "interview_tip": "Say how many bits, what is in them, and how many ids per second that allows.",
        "quiz": [
            _q(
                "What makes Snowflake-style ids friendlier to B-tree indexes than UUIDv4?",
                [
                    "They are shorter strings",
                    "They are roughly increasing, so inserts append instead of landing at random pages",
                    "They are encrypted",
                    "They contain the table name",
                ],
                1,
                "Sequential keys keep writes on the right edge of the tree.",
            ),
        ],
    },
]

_BY_ID = {c["id"]: c for c in CONCEPTS}


def get_concept(concept_id: str) -> dict[str, Any] | None:
    return _BY_ID.get(concept_id)


def concept_summaries() -> list[dict[str, Any]]:
    return [{"id": c["id"], "title": c["title"], "summary": c["summary"]} for c in CONCEPTS]


def grade_quiz(concept_id: str, answers: list[int | None]) -> dict[str, Any]:
    concept = get_concept(concept_id)
    if concept is None:
        raise KeyError(concept_id)
    questions = concept["quiz"]
    if len(answers) != len(questions):
        raise ValueError(f"expected {len(questions)} answers")
    detail = [
        {
            "question": q["question"],
            "chosen": a,
            "answer": q["answer"],
            "correct": a == q["answer"],
            "why": q["why"],
        }
        for q, a in zip(questions, answers, strict=True)
    ]
    return {
        "score": sum(d["correct"] for d in detail),
        "total": len(questions),
        "detail": detail,
    }
