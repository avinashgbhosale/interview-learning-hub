"""Worked system design case studies in one interview framework.

Every case follows the same seven steps, which is also the order to use in an
interview: requirements, estimates, API, data model, high-level design, deep
dives, trade-offs. ``checklist`` lists what an interviewer expects to hear; the
mock interview mode scores against it.
"""

from __future__ import annotations

from typing import Any

FRAMEWORK = [
    {
        "id": "requirements",
        "title": "1. Requirements",
        "minutes": 5,
        "prompt": "Clarify functional scope, then non-functional targets (scale, latency, availability, consistency).",
    },
    {
        "id": "estimates",
        "title": "2. Estimates",
        "minutes": 4,
        "prompt": "QPS for reads and writes, storage per year, bandwidth. Round aggressively.",
    },
    {
        "id": "api",
        "title": "3. API",
        "minutes": 4,
        "prompt": "Three to five endpoints with their key fields.",
    },
    {
        "id": "data_model",
        "title": "4. Data model",
        "minutes": 5,
        "prompt": "Entities, keys, indexes and which store holds each.",
    },
    {
        "id": "high_level",
        "title": "5. High-level design",
        "minutes": 8,
        "prompt": "Boxes and arrows for the main read and write paths.",
    },
    {
        "id": "deep_dives",
        "title": "6. Deep dives",
        "minutes": 12,
        "prompt": "Go deep on the two or three hardest parts.",
    },
    {
        "id": "tradeoffs",
        "title": "7. Trade-offs and wrap-up",
        "minutes": 4,
        "prompt": "Bottlenecks, failure modes, what you would monitor, what you would do next.",
    },
]

CASES: list[dict[str, Any]] = [
    {
        "id": "url-shortener",
        "title": "URL shortener",
        "difficulty": "Easy",
        "prompt": "Design a service like bit.ly that turns long URLs into short links and redirects visitors.",
        "concepts": ["caching", "unique-ids", "databases", "sharding"],
        "requirements": {
            "functional": [
                "Create a short link for a long URL, optionally with a custom alias and expiry.",
                "Redirect a short link to its target.",
                "Basic click analytics.",
            ],
            "non_functional": [
                "Read-heavy, about 100 redirects per create.",
                "Redirect p99 under 100 ms; highly available.",
                "Short codes must not be guessable in sequence.",
            ],
        },
        "estimates": [
            "100 M new links per month is about 40 writes/s; 100:1 gives about 4,000 redirects/s.",
            "500 bytes per record x 100 M x 12 x 5 years is about 3 TB.",
            "7 base-62 characters give 62^7, about 3.5 trillion codes.",
        ],
        "api": [
            "POST /links {url, alias?, expires_at?} -> {code, short_url}",
            "GET /{code} -> 302 Location: <url>",
            "GET /links/{code}/stats -> {clicks, by_day}",
        ],
        "data_model": [
            "links(code PK, url, owner_id, created_at, expires_at) in a key-value or sharded relational store.",
            "clicks are an append-only event stream aggregated into click_counts(code, day, count).",
        ],
        "high_level": [
            "Client -> load balancer -> stateless API servers.",
            "Create: take the next id from a range allocator, base-62 encode it, store the row.",
            "Redirect: look up the code in Redis, fall back to the database, return 302.",
            "Each redirect publishes a click event to a queue; a consumer aggregates counts.",
        ],
        "diagram": (
            "client -> LB -> API --+--> Redis (code -> url)\n"
            "                      +--> links DB (sharded by code)\n"
            "                      +--> queue -> analytics worker -> click_counts"
        ),
        "deep_dives": [
            {
                "title": "Generating codes",
                "body": (
                    "Hashing the URL and truncating collides and needs a retry loop. A counter "
                    "encoded in base 62 never collides: each API node leases a range of ids "
                    "(say 1,000 at a time) from a coordinator, so the coordinator is not on the "
                    "hot path. Shuffle the bits or use a bijective scramble so codes are not sequential."
                ),
            },
            {
                "title": "301 or 302",
                "body": (
                    "301 is cached by browsers, which cuts load but hides later clicks from "
                    "analytics and makes a link impossible to change. 302 keeps every click "
                    "visible. Choose 302 when analytics matter."
                ),
            },
            {
                "title": "Hot links",
                "body": (
                    "A few links get most of the traffic. Cache code -> url with an LRU policy "
                    "and a TTL; also cache misses briefly so random codes cannot hammer the database."
                ),
            },
        ],
        "tradeoffs": [
            "Counter-based ids need a coordinator; random codes need collision checks.",
            "Analytics are eventually consistent because they go through a queue.",
            "Custom aliases share the namespace with generated codes, so reserve a prefix or check both.",
        ],
        "checklist": [
            "Asked about custom aliases, expiry and analytics",
            "Estimated read and write QPS and code length",
            "Explained how codes are generated without collisions",
            "Chose 301 vs 302 with a reason",
            "Added a cache on the redirect path",
            "Kept analytics off the request path",
            "Discussed abuse: rate limits and malicious URLs",
        ],
        "follow_ups": [
            "How would you delete expired links cheaply?",
            "How do you stop the service being used for phishing?",
        ],
    },
    {
        "id": "rate-limiter",
        "title": "Distributed rate limiter",
        "difficulty": "Medium",
        "prompt": "Design a rate limiter that protects an API used by millions of clients across many servers.",
        "concepts": ["rate-limiting", "caching", "reliability"],
        "requirements": {
            "functional": [
                "Limit requests per client, per endpoint, per time window.",
                "Rules are configurable without a deploy.",
                "Tell the client when to retry.",
            ],
            "non_functional": [
                "Adds at most a few milliseconds per request.",
                "Works across many gateway nodes.",
                "Must not take the API down when the limiter fails.",
            ],
        },
        "estimates": [
            "1 M active clients x a few rules is a few million counters.",
            "Each counter is under 100 bytes, so the whole state fits in a few hundred MB of Redis.",
            "Every API request becomes one limiter check: plan for the full API QPS.",
        ],
        "api": [
            "Internal: check(client_id, rule) -> {allowed, remaining, retry_after}",
            "Responses carry X-RateLimit-Limit, X-RateLimit-Remaining and Retry-After; rejected calls get 429.",
        ],
        "data_model": [
            "rules(rule_id, match, limit, window, burst) in a config store, cached in each gateway.",
            "Token bucket state per (client, rule): {tokens, last_refill} in Redis with a TTL.",
        ],
        "high_level": [
            "The limiter runs as middleware in the API gateway.",
            "Each check runs one atomic Lua script in Redis: refill, test, decrement.",
            "Rules are pushed to gateways from a config service and cached locally.",
        ],
        "diagram": (
            "client -> gateway [limiter middleware] -> services\n"
            "                 |            ^\n"
            "                 v            | rules\n"
            "          Redis cluster   config service"
        ),
        "deep_dives": [
            {
                "title": "Algorithm choice",
                "body": (
                    "Token bucket: two numbers per key, allows short bursts, easy to reason "
                    "about. Fixed windows allow double the limit at a boundary. A sliding window "
                    "counter weights the previous window and is nearly exact for the same memory."
                ),
            },
            {
                "title": "Races",
                "body": (
                    "Read-then-write from two gateways lets both through. Do the read, the "
                    "refill and the decrement in one Lua script or with atomic commands so the "
                    "check is a single step in Redis."
                ),
            },
            {
                "title": "Latency and failure",
                "body": (
                    "To avoid a Redis hop per request, gateways can keep a local bucket and "
                    "sync with Redis in batches, accepting a small overshoot. If Redis is down, "
                    "fail open with a conservative local limit and alert."
                ),
            },
        ],
        "tradeoffs": [
            "Exact global limits cost a network hop; local limits are fast but approximate.",
            "Failing open protects availability; failing closed protects the backend.",
            "Per-IP limits punish users behind one NAT; prefer API keys or user ids.",
        ],
        "checklist": [
            "Clarified what is limited: user, IP, key, endpoint",
            "Compared at least two algorithms",
            "Chose where the limiter runs",
            "Made the check atomic across nodes",
            "Specified the 429 response and headers",
            "Said what happens when the counter store is down",
        ],
        "follow_ups": [
            "How would you support different limits for paid tiers?",
            "How do you limit across regions?",
        ],
    },
    {
        "id": "chat-system",
        "title": "Chat system",
        "difficulty": "Medium",
        "prompt": "Design a messaging app like WhatsApp with one-to-one and group chats.",
        "concepts": ["api-design", "message-queues", "sharding", "databases"],
        "requirements": {
            "functional": [
                "One-to-one and small group messages (up to a few hundred members).",
                "Delivery and read receipts; online presence.",
                "Messages arrive when the recipient comes back online; history syncs across devices.",
            ],
            "non_functional": [
                "Delivery latency under about 500 ms when both sides are online.",
                "No lost messages; messages in a chat appear in one consistent order.",
                "Tens of millions of concurrent connections.",
            ],
        },
        "estimates": [
            "500 M daily users x 40 messages is 20 B messages a day, about 230 K/s on average.",
            "100 bytes per message is 2 TB a day before replication.",
            "50 M concurrent connections at 50 K per gateway is about 1,000 gateway nodes.",
        ],
        "api": [
            "WebSocket: send {chat_id, client_msg_id, body}; receive {chat_id, msg_id, sender, body, ts}",
            "WebSocket: ack {msg_id}, read {chat_id, up_to_msg_id}",
            "GET /chats/{id}/messages?before=<msg_id>&limit=50",
        ],
        "data_model": [
            "messages(chat_id, msg_id, sender_id, body, ts): partition by chat_id, cluster by msg_id (wide-column store).",
            "chat_members(chat_id, user_id) and user_chats(user_id, chat_id, last_read_msg_id).",
            "sessions(user_id -> gateway node) in Redis with a heartbeat TTL.",
        ],
        "high_level": [
            "Clients hold a WebSocket to a gateway; a session store maps user to gateway.",
            "Send: gateway -> chat service persists the message and assigns msg_id, then acks the sender.",
            "Fan-out: for each recipient, look up the gateway and push; if offline, send a push notification.",
            "On reconnect the client pulls everything after its last seen msg_id per chat.",
        ],
        "diagram": (
            "A --ws--> gateway --> chat service --> messages DB\n"
            "                         |  \\--> queue --> push notifications\n"
            "                         v\n"
            "                  session store --> gateway --ws--> B"
        ),
        "deep_dives": [
            {
                "title": "Ordering and ids",
                "body": (
                    "Client clocks cannot be trusted. The server assigns a msg_id that increases "
                    "within a chat (a per-chat sequence, or a time-ordered id), and clients sort "
                    "by it. The client_msg_id makes a retried send idempotent."
                ),
            },
            {
                "title": "Delivery guarantees",
                "body": (
                    "Persist before acknowledging the sender. Deliver at least once and let the "
                    "receiver dedupe by msg_id. The recipient acks; unacked messages are resent "
                    "on reconnect via the sync call, so the store is the source of truth."
                ),
            },
            {
                "title": "Groups and presence",
                "body": (
                    "Small groups fan out on write: one delivery per member. Presence is a "
                    "heartbeat key with a TTL; publish changes only to users who have that "
                    "contact on screen, otherwise presence traffic exceeds message traffic."
                ),
            },
        ],
        "tradeoffs": [
            "WebSockets give instant push but make gateways stateful; keep them thin so they can restart freely.",
            "Fan-out on write is simple for small groups and too expensive for huge channels.",
            "End-to-end encryption removes server-side search and complicates multi-device sync.",
        ],
        "checklist": [
            "Chose a push transport and justified it",
            "Explained how a message reaches a user on another gateway",
            "Handled offline recipients",
            "Defined message ordering and idempotent sends",
            "Picked a partition key for message storage",
            "Covered group fan-out",
            "Covered presence or receipts",
        ],
        "follow_ups": [
            "How would you support media attachments?",
            "What changes for a 100,000-member channel?",
        ],
    },
    {
        "id": "news-feed",
        "title": "News feed",
        "difficulty": "Medium",
        "prompt": "Design the home timeline of a social network like Twitter or Instagram.",
        "concepts": ["caching", "message-queues", "sharding", "cap-theorem"],
        "requirements": {
            "functional": [
                "Post text and media; follow users.",
                "Home feed shows recent posts from followed accounts, paginated.",
            ],
            "non_functional": [
                "Feed read p99 under 200 ms; reads outnumber writes about 100:1.",
                "A new post may take a few seconds to appear (eventual consistency is fine).",
                "Some accounts have tens of millions of followers.",
            ],
        },
        "estimates": [
            "300 M daily users x 10 feed loads is 3 B reads a day, about 35 K/s.",
            "300 M x 0.5 posts is 150 M posts a day, about 1,700/s.",
            "Storing 800 post ids per active user's feed: 300 M x 800 x 8 bytes is about 2 TB of cache.",
        ],
        "api": [
            "POST /posts {text, media_ids} -> {post_id}",
            "GET /feed?cursor=<post_id>&limit=20 -> {posts, next_cursor}",
            "POST /users/{id}/follow",
        ],
        "data_model": [
            "posts(post_id, author_id, body, media, created_at), sharded by post_id.",
            "follows(follower_id, followee_id), indexed both ways.",
            "feed:{user_id} is a capped sorted list of post ids in Redis.",
        ],
        "high_level": [
            "Write path: post service stores the post, then enqueues a fan-out job.",
            "Fan-out workers push the post id onto each follower's cached feed.",
            "Read path: fetch ids from the feed cache, hydrate posts and authors from caches, rank, return.",
        ],
        "diagram": (
            "post -> post service -> posts DB\n"
            "              \\-> queue -> fan-out workers -> feed cache (per user)\n"
            "read -> feed service -> feed cache -> post cache / user cache"
        ),
        "deep_dives": [
            {
                "title": "Fan-out on write vs on read",
                "body": (
                    "Pushing on write makes reads one cache lookup but costs one write per "
                    "follower. Pulling on read is cheap to write but slow to read. Use a hybrid: "
                    "push for ordinary accounts, and for celebrities merge their recent posts in at read time."
                ),
            },
            {
                "title": "Pagination and ranking",
                "body": (
                    "Use a cursor (last post id), not an offset, so new posts do not shift pages. "
                    "Ranking reorders a candidate set of a few hundred ids; the candidate "
                    "generation stays the same whether the feed is chronological or ranked."
                ),
            },
            {
                "title": "Inactive users",
                "body": (
                    "Do not maintain feeds for users who have not logged in for weeks; rebuild "
                    "from followees' recent posts on their next visit."
                ),
            },
        ],
        "tradeoffs": [
            "The hybrid model adds complexity to keep both read and write costs bounded.",
            "Feed caches are derived data: they can be dropped and rebuilt, so they need not be durable.",
            "Deleted posts must be filtered at read time because ids are already fanned out.",
        ],
        "checklist": [
            "Separated the write path from the read path",
            "Compared fan-out on write and on read",
            "Handled accounts with millions of followers",
            "Used cursor pagination",
            "Put media behind object storage and a CDN",
            "Accepted eventual consistency explicitly",
        ],
        "follow_ups": [
            "How do you keep a deleted post out of feeds?",
            "How would ads be mixed in?",
        ],
    },
    {
        "id": "video-streaming",
        "title": "Video streaming platform",
        "difficulty": "Hard",
        "prompt": "Design a service like YouTube: upload, process and stream video.",
        "concepts": ["cdn", "message-queues", "databases", "caching"],
        "requirements": {
            "functional": [
                "Upload videos; watch them on any device and network speed.",
                "Search, view counts, recommendations (out of scope in depth).",
            ],
            "non_functional": [
                "Playback starts in under 2 seconds and rarely stalls.",
                "Uploads are durable; processing may take minutes.",
                "Petabytes of storage; egress dominates cost.",
            ],
        },
        "estimates": [
            "500 hours uploaded per minute; at about 1 GB per hour per rendition, several renditions is a few PB a year.",
            "1 B watch-hours a day at 2 Mbps averages tens of Gbps, peaking much higher: CDN is mandatory.",
            "Metadata is tiny by comparison: billions of rows, a few TB.",
        ],
        "api": [
            "POST /videos -> {video_id, upload_url} (pre-signed, resumable)",
            "GET /videos/{id} -> {title, manifest_url, status}",
            "GET /videos/{id}/manifest.m3u8 (served by the CDN)",
        ],
        "data_model": [
            "videos(video_id, owner_id, title, status, renditions, created_at) in a relational store.",
            "Raw uploads and encoded segments in object storage, keyed by video_id/rendition/segment.",
            "view events in a stream, aggregated into counters.",
        ],
        "high_level": [
            "The client uploads directly to object storage using a pre-signed URL, in resumable chunks.",
            "An upload-complete event starts a processing pipeline: split, transcode in parallel, package, thumbnail.",
            "The player fetches a manifest and then segments from the CDN, switching bitrate as bandwidth changes.",
        ],
        "diagram": (
            "uploader -> object storage (raw) -> queue -> transcode workers\n"
            "                                              v\n"
            "viewer -> CDN <- object storage (segments)   metadata DB"
        ),
        "deep_dives": [
            {
                "title": "Transcoding pipeline",
                "body": (
                    "Split the video into short chunks and encode each chunk for each rendition "
                    "as an independent, retryable task (a DAG of jobs on a queue). Parallelism "
                    "cuts processing time and a failed task only repeats one chunk."
                ),
            },
            {
                "title": "Adaptive bitrate streaming",
                "body": (
                    "HLS or DASH: the video is cut into segments of a few seconds at several "
                    "bitrates, listed in a manifest. The player measures throughput and picks "
                    "the next segment's quality, so playback continues on a weak network."
                ),
            },
            {
                "title": "Storage and CDN cost",
                "body": (
                    "Popularity is long-tailed. Keep popular videos on the CDN edge, serve the "
                    "long tail from origin, move cold renditions to cheaper storage, and encode "
                    "rarely watched videos in fewer renditions."
                ),
            },
        ],
        "tradeoffs": [
            "More renditions improve playback and multiply storage.",
            "Uploading straight to object storage keeps app servers out of the data path but needs signed URLs.",
            "View counts are approximate in real time and reconciled in batch.",
        ],
        "checklist": [
            "Separated upload, processing and playback paths",
            "Uploaded directly to object storage, resumably",
            "Made transcoding asynchronous and parallel",
            "Explained adaptive bitrate streaming",
            "Served segments through a CDN",
            "Addressed storage cost for the long tail",
        ],
        "follow_ups": [
            "How would live streaming differ?",
            "How do you count views without double counting?",
        ],
    },
    {
        "id": "ride-sharing",
        "title": "Ride sharing",
        "difficulty": "Hard",
        "prompt": "Design a service like Uber: match riders with nearby drivers and track trips.",
        "concepts": ["sharding", "message-queues", "cap-theorem", "api-design"],
        "requirements": {
            "functional": [
                "Drivers report location; riders request a ride and are matched to a nearby driver.",
                "Both sides see live location during the trip; fare is computed at the end.",
            ],
            "non_functional": [
                "Matching within a few seconds.",
                "A driver is never assigned to two trips at once.",
                "Location updates are high volume and may be lost occasionally.",
            ],
        },
        "estimates": [
            "5 M active drivers sending a location every 4 seconds is 1.25 M writes/s.",
            "20 M trips a day is about 230 trip requests/s.",
            "Latest location per driver fits in memory: 5 M x 100 bytes is 500 MB.",
        ],
        "api": [
            "WebSocket (driver): location {lat, lng, ts}",
            "POST /rides {pickup, dropoff} -> {ride_id, status}",
            "POST /rides/{id}/accept (driver), GET /rides/{id} -> {status, driver, eta}",
        ],
        "data_model": [
            "driver_locations: in-memory geo index (geohash or H3 cell -> drivers), TTL a few seconds.",
            "rides(ride_id, rider_id, driver_id, status, pickup, dropoff, fare) in a relational store.",
            "trip_points(ride_id, ts, lat, lng) appended to a stream for history and billing.",
        ],
        "high_level": [
            "Location service ingests updates into a geo index sharded by region.",
            "Matching service queries nearby cells for available drivers, ranks by ETA, and offers the ride.",
            "Ride service owns the trip state machine in a transactional store.",
            "Notifications push offers and status changes over the open connections.",
        ],
        "diagram": (
            "driver --ws--> location service --> geo index (per city)\n"
            "rider --> ride service --> matching --> geo index\n"
            "               |                 \\--> offer -> driver\n"
            "               v\n"
            "           rides DB"
        ),
        "deep_dives": [
            {
                "title": "Geospatial index",
                "body": (
                    "Divide the map into cells (geohash, quadtree or H3) and keep the set of "
                    "drivers per cell. A nearby search looks in the rider's cell and its "
                    "neighbours, widening the ring if too few drivers are found."
                ),
            },
            {
                "title": "No double booking",
                "body": (
                    "Assigning a driver is a conditional update: set status to 'offered' only "
                    "if it is 'available' (compare-and-set or a row lock). Offers expire after "
                    "a few seconds and the matcher moves to the next candidate."
                ),
            },
            {
                "title": "Location firehose",
                "body": (
                    "Keep only the latest position in the index and overwrite in place; "
                    "losing one update is harmless. Send the full history to a stream for "
                    "asynchronous storage rather than writing each point to a database."
                ),
            },
        ],
        "tradeoffs": [
            "The location index favours availability and freshness; the ride state favours consistency.",
            "Smaller cells mean more precise searches and more cells to scan.",
            "Sharding by city keeps most queries local but needs care at borders.",
        ],
        "checklist": [
            "Separated high-volume location writes from trip state",
            "Chose a geospatial index and explained the nearby query",
            "Prevented assigning one driver twice",
            "Handled offer timeouts and retries",
            "Pushed live updates to both parties",
            "Partitioned by geography",
        ],
        "follow_ups": ["How does surge pricing fit in?", "How would shared rides change matching?"],
    },
    {
        "id": "notification-system",
        "title": "Notification system",
        "difficulty": "Medium",
        "prompt": "Design a service that sends push, SMS and email notifications for many product teams.",
        "concepts": ["message-queues", "rate-limiting", "reliability"],
        "requirements": {
            "functional": [
                "Send by push, SMS and email using templates.",
                "Respect user preferences and opt-outs.",
                "Support scheduled and bulk sends.",
            ],
            "non_functional": [
                "No lost notifications; avoid duplicates.",
                "Transactional messages (OTP) within seconds; marketing can wait.",
                "Third-party providers fail and throttle.",
            ],
        },
        "estimates": [
            "100 M notifications a day averages about 1,200/s with large bursts from campaigns.",
            "Each event is under 1 KB; a 30-day log is about 3 TB.",
        ],
        "api": [
            "POST /notifications {user_id, template, data, channels?, idempotency_key} -> 202 {id}",
            "GET /notifications/{id} -> {status per channel}",
            "PUT /users/{id}/preferences",
        ],
        "data_model": [
            "notifications(id, user_id, template, status, created_at) plus per-channel delivery attempts.",
            "preferences(user_id, channel, category, enabled) and device_tokens(user_id, token, platform).",
            "templates(id, channel, locale, body).",
        ],
        "high_level": [
            "API validates, deduplicates on the idempotency key and writes to a queue.",
            "A router checks preferences, renders the template and enqueues per channel.",
            "Channel workers call APNs/FCM, the SMS provider or the email provider and record the outcome.",
        ],
        "diagram": (
            "services -> notification API -> queue -> router --+--> push queue -> APNs/FCM\n"
            "                                                 +--> sms queue  -> provider\n"
            "                                                 +--> email queue-> provider"
        ),
        "deep_dives": [
            {
                "title": "Reliability",
                "body": (
                    "Persist before acknowledging. Workers retry with exponential backoff, "
                    "then move the message to a dead-letter queue. An idempotency key per "
                    "(notification, channel) stops a retry from sending twice."
                ),
            },
            {
                "title": "Priorities",
                "body": (
                    "Separate queues per priority so a marketing blast cannot delay one-time "
                    "passwords. Workers drain high priority first and each class has its own capacity."
                ),
            },
            {
                "title": "Provider limits",
                "body": (
                    "Rate limit per provider and per user (nobody wants ten pushes a minute). "
                    "Use a circuit breaker and a secondary provider for SMS and email."
                ),
            },
        ],
        "tradeoffs": [
            "At-least-once delivery means occasional duplicates unless every step is idempotent.",
            "Per-channel queues isolate failures at the cost of more moving parts.",
            "Delivery receipts from providers are asynchronous and sometimes missing.",
        ],
        "checklist": [
            "Decoupled senders with a queue",
            "Split workers by channel",
            "Checked preferences and opt-outs",
            "Handled retries and dead letters",
            "Prevented duplicates with idempotency keys",
            "Prioritised transactional over bulk",
            "Handled provider throttling or failover",
        ],
        "follow_ups": ["How do you track open rates?", "How do you send to 50 M users at 9 am local time?"],
    },
    {
        "id": "search-autocomplete",
        "title": "Search autocomplete",
        "difficulty": "Medium",
        "prompt": "Design typeahead suggestions for a search box.",
        "concepts": ["caching", "sharding", "databases"],
        "requirements": {
            "functional": [
                "Return the top 5 to 10 completions for the typed prefix.",
                "Suggestions reflect popularity and update at least daily.",
            ],
            "non_functional": [
                "Under 100 ms end to end, because a request fires per keystroke.",
                "Very read-heavy; slightly stale results are acceptable.",
            ],
        },
        "estimates": [
            "5 B searches a day x about 6 keystroke requests is 30 B requests a day, about 350 K/s.",
            "Tens of millions of distinct popular queries; the index fits in memory on each node.",
        ],
        "api": ["GET /suggest?q=<prefix>&limit=10 -> {suggestions: [text]}"],
        "data_model": [
            "A trie where each node stores its top-k completions, serialised to a key-value store as prefix -> [suggestions].",
            "query_counts(query, period, count) produced by a batch or streaming job from search logs.",
        ],
        "high_level": [
            "Search logs flow into an aggregation job that counts queries per time window.",
            "A builder turns counts into a new trie or prefix table and publishes it.",
            "Suggest servers load the index in memory and answer prefix lookups; a CDN and the browser cache short prefixes.",
        ],
        "diagram": (
            "search logs -> aggregator -> index builder -> prefix store\n"
            "client -> CDN -> suggest servers (in-memory index) <- prefix store"
        ),
        "deep_dives": [
            {
                "title": "Precomputed top-k",
                "body": (
                    "Walking a subtree per request is too slow. Store the top-k list at every "
                    "trie node when the index is built, so a lookup is one walk down the prefix "
                    "and a read of a stored list."
                ),
            },
            {
                "title": "Updates",
                "body": (
                    "Rebuild periodically and swap the whole index atomically instead of "
                    "mutating it under load. For trending queries, overlay a small "
                    "recently-updated index on top of the weekly one."
                ),
            },
            {
                "title": "Client behaviour",
                "body": (
                    "Debounce keystrokes, cache responses per prefix in the browser and reuse "
                    "the previous list while typing. This removes most requests before they reach the servers."
                ),
            },
        ],
        "tradeoffs": [
            "Precomputing top-k trades memory for latency.",
            "Batch rebuilds are simple but slow to reflect new trends.",
            "Personalised suggestions reduce cacheability.",
        ],
        "checklist": [
            "Set a tight latency target and justified it",
            "Chose a prefix data structure",
            "Precomputed top-k per prefix",
            "Described how popularity data is collected",
            "Explained how the index is updated",
            "Used client-side and edge caching",
        ],
        "follow_ups": ["How do you filter offensive suggestions?", "How would you handle typos?"],
    },
    {
        "id": "distributed-cache",
        "title": "Distributed cache",
        "difficulty": "Hard",
        "prompt": "Design a distributed in-memory key-value cache like Memcached or Redis Cluster.",
        "concepts": ["consistent-hashing", "replication", "caching", "cap-theorem"],
        "requirements": {
            "functional": ["get, set with TTL, delete.", "Scale capacity by adding nodes."],
            "non_functional": [
                "Sub-millisecond operations; hundreds of thousands of operations per node per second.",
                "Survive node loss without losing the whole cache.",
                "Bounded memory with a clear eviction policy.",
            ],
        },
        "estimates": [
            "1 TB of hot data at 64 GB per node is about 16 nodes, doubled for replicas.",
            "1 M operations/s over 16 shards is about 60 K per node, well within one machine.",
        ],
        "api": [
            "GET key -> value | miss",
            "SET key value [ttl]",
            "DELETE key",
        ],
        "data_model": [
            "Per node: hash map from key to entry plus a doubly linked list for LRU order.",
            "Cluster: hash ring with virtual nodes mapping key ranges to primaries and replicas.",
        ],
        "high_level": [
            "A smart client or a proxy hashes the key onto the ring and talks to the owning node.",
            "Each primary replicates asynchronously to one or more replicas.",
            "A membership service (gossip or a coordinator) tracks nodes and triggers failover.",
        ],
        "diagram": (
            "app -> client library (hash ring) -> node A (primary) -> node A' (replica)\n"
            "                                  -> node B (primary) -> node B' (replica)\n"
            "              membership / failure detector"
        ),
        "deep_dives": [
            {
                "title": "Eviction",
                "body": (
                    "LRU with a hash map plus linked list gives O(1) get, set and evict. "
                    "Expire lazily on access and with a background sampler, rather than a timer per key."
                ),
            },
            {
                "title": "Partitioning and rebalancing",
                "body": (
                    "Consistent hashing with virtual nodes means adding a node moves about 1/N "
                    "of the keys. A new node starts cold; warm it from its neighbours or accept a short miss spike."
                ),
            },
            {
                "title": "Failure",
                "body": (
                    "Asynchronous replication keeps writes fast and may lose the last few on "
                    "failover, which is acceptable for a cache. Detect failure by heartbeat, "
                    "promote a replica, and use fencing so two primaries never both accept writes."
                ),
            },
        ],
        "tradeoffs": [
            "Client-side routing is fastest; a proxy is simpler to upgrade.",
            "Replicas double memory cost for availability.",
            "A cache favours availability and speed over consistency.",
        ],
        "checklist": [
            "Defined the operations and the eviction policy",
            "Gave an O(1) LRU design",
            "Partitioned keys with consistent hashing",
            "Mentioned virtual nodes",
            "Replicated for availability and explained failover",
            "Discussed hot keys or cold starts",
        ],
        "follow_ups": ["How do you handle a single very hot key?", "How would you add persistence?"],
    },
    {
        "id": "web-crawler",
        "title": "Web crawler",
        "difficulty": "Hard",
        "prompt": "Design a crawler that downloads billions of pages for a search index.",
        "concepts": ["message-queues", "sharding", "rate-limiting", "databases"],
        "requirements": {
            "functional": [
                "Fetch pages starting from seed URLs, extract links and continue.",
                "Recrawl pages to keep them fresh.",
            ],
            "non_functional": [
                "Polite: obey robots.txt and limit requests per host.",
                "Do not fetch the same content repeatedly.",
                "Robust against malformed pages and crawler traps.",
            ],
        },
        "estimates": [
            "1 B pages a month is about 400 pages/s.",
            "100 KB per page is 100 TB a month of raw content.",
            "A set of 10 B seen URLs needs a Bloom filter (about 12 GB at 1% false positives) or a sharded store.",
        ],
        "api": ["Internal only: enqueue(url, priority), and storage of (url, fetched_at, content_hash, body)."],
        "data_model": [
            "Frontier: per-host queues plus a priority queue of hosts ordered by next allowed fetch time.",
            "url_seen: Bloom filter in front of a key-value store.",
            "pages(url_hash, fetched_at, content_hash, location) with bodies in object storage.",
        ],
        "high_level": [
            "The frontier hands URLs to fetchers, which resolve DNS (cached), check robots.txt and download.",
            "Parsers extract links, normalise them and drop the ones already seen.",
            "New URLs go back to the frontier; content goes to storage and on to indexing.",
        ],
        "diagram": (
            "seeds -> frontier -> fetchers -> parser -> dedupe -> frontier\n"
            "                       |          \\-> content store -> indexer\n"
            "                 robots + DNS cache"
        ),
        "deep_dives": [
            {
                "title": "Politeness",
                "body": (
                    "Route every URL of a host to the same queue and the same worker, and give "
                    "each host a next-allowed time. This enforces one request at a time per "
                    "host with a delay, regardless of how many fetchers run."
                ),
            },
            {
                "title": "Deduplication",
                "body": (
                    "Normalise URLs before checking the seen set. Detect identical content "
                    "with a hash of the body and near-duplicates with SimHash, so mirrors are stored once."
                ),
            },
            {
                "title": "Traps and freshness",
                "body": (
                    "Cap depth and URL length and limit pages per host to escape infinite "
                    "calendars and session ids. Recrawl on a schedule driven by how often each page has changed."
                ),
            },
        ],
        "tradeoffs": [
            "A Bloom filter saves memory and occasionally skips a page that was never seen.",
            "Breadth-first finds important pages early; priority by rank or freshness is better and more complex.",
            "Rendering JavaScript finds more content at many times the cost per page.",
        ],
        "checklist": [
            "Described the fetch, parse, enqueue loop",
            "Designed a frontier with priorities",
            "Enforced per-host politeness and robots.txt",
            "Deduplicated URLs and content",
            "Handled crawler traps",
            "Partitioned work across machines by host",
        ],
        "follow_ups": ["How do you crawl pages that need JavaScript?", "How do you decide recrawl frequency?"],
    },
]

_BY_ID = {c["id"]: c for c in CASES}


def get_case(case_id: str) -> dict[str, Any] | None:
    return _BY_ID.get(case_id)


def case_summaries() -> list[dict[str, Any]]:
    return [{"id": c["id"], "title": c["title"], "difficulty": c["difficulty"], "prompt": c["prompt"]} for c in CASES]


def mock_interview(case_id: str) -> dict[str, Any]:
    """The timed plan and scoring checklist for a mock interview on one case."""
    case = get_case(case_id)
    if case is None:
        raise KeyError(case_id)
    return {
        "id": case["id"],
        "title": case["title"],
        "prompt": case["prompt"],
        "phases": FRAMEWORK,
        "total_minutes": sum(step["minutes"] for step in FRAMEWORK),
        "checklist": case["checklist"],
        "follow_ups": case["follow_ups"],
    }


def score_mock(case_id: str, covered: list[int]) -> dict[str, Any]:
    case = get_case(case_id)
    if case is None:
        raise KeyError(case_id)
    checklist = case["checklist"]
    hit = sorted({i for i in covered if 0 <= i < len(checklist)})
    missed = [checklist[i] for i in range(len(checklist)) if i not in hit]
    ratio = len(hit) / len(checklist)
    verdict = "Strong" if ratio >= 0.85 else "Solid" if ratio >= 0.6 else "Needs another pass"
    return {
        "score": len(hit),
        "total": len(checklist),
        "verdict": verdict,
        "missed": missed,
    }
