-- Token-bucket rate limiter (atomic refill + consume).
--
-- KEYS[1] = bucket key  (stores: tokens, last_refill_ts)
-- ARGV[1] = max_tokens   (int)
-- ARGV[2] = refill_rate   (tokens per second, float)
-- ARGV[3] = now_ms        (current time in milliseconds, int)
-- ARGV[4] = requested     (tokens to consume, int, default 1)
--
-- Returns: {allowed (0|1), tokens_remaining (int), retry_after_ms (int)}
--
-- TTL = ceil(max_tokens / refill_rate) + 60 seconds.

local key         = KEYS[1]
local max_tokens  = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local now_ms      = tonumber(ARGV[3])
local requested   = tonumber(ARGV[4]) or 1

-- Read current state or initialize
local data = redis.call("HMGET", key, "tokens", "last_refill_ms")
local tokens        = tonumber(data[1])
local last_refill   = tonumber(data[2])

if tokens == nil then
    -- First access: start full
    tokens      = max_tokens
    last_refill = now_ms
end

-- Refill: add tokens proportional to elapsed time
local elapsed_ms = now_ms - last_refill
if elapsed_ms > 0 then
    local refill = (elapsed_ms / 1000.0) * refill_rate
    tokens = math.min(max_tokens, tokens + refill)
    last_refill = now_ms
end

-- Attempt to consume
local allowed = 0
local retry_after_ms = 0

if tokens >= requested then
    tokens  = tokens - requested
    allowed = 1
else
    -- How long until enough tokens are available?
    local deficit = requested - tokens
    retry_after_ms = math.ceil((deficit / refill_rate) * 1000)
end

-- Persist state
redis.call("HSET", key, "tokens", tostring(tokens), "last_refill_ms", tostring(last_refill))

-- TTL: ceil(max_tokens / refill_rate) + 60
local ttl = math.ceil(max_tokens / refill_rate) + 60
redis.call("EXPIRE", key, ttl)

return {allowed, math.floor(tokens), retry_after_ms}
