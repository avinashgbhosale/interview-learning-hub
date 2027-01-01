# API rate limits

Every API key has a request limit that depends on the plan.

## Limits by plan

Starter keys may send 60 requests per minute. Team keys may send 600 requests per minute. Enterprise keys start at 6,000 requests per minute and can be raised by contract.

## How limiting works

Limits use a token bucket. The bucket holds up to twice the per-minute limit, so short bursts are allowed, and it refills continuously. When the bucket is empty the API returns HTTP 429 with a Retry-After header giving the number of seconds to wait.

## Headers

Each response includes X-RateLimit-Limit, X-RateLimit-Remaining and X-RateLimit-Reset. Clients should back off exponentially, starting at one second and doubling up to a maximum of 32 seconds.

## Bulk endpoints

The bulk import endpoint counts as 10 requests per call and accepts at most 500 records per call. The export endpoint is limited separately to 5 concurrent jobs per account.
