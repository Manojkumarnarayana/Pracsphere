package ratelimit

import (
	"context"
	"fmt"
	"strconv"
	"strings"
	"time"

	"github.com/redis/go-redis/v9"
)

var fixedWindowScript = redis.NewScript(`
local current = redis.call("INCR", KEYS[1])
if current == 1 then
redis.call("PEXPIRE", KEYS[1], ARGV[1])
end
local ttl = redis.call("PTTL", KEYS[1])
return {current, ttl}
`)

type Limiter struct {
	redis *redis.Client
}

func New(redisClient *redis.Client) *Limiter {
	return &Limiter{redis: redisClient}
}

func (l *Limiter) Allow(
	ctx context.Context,
	namespace string,
	subjectParts []string,
	limit int,
	window time.Duration,
) (Decision, error) {
	if limit < 1 {
		return Decision{}, fmt.Errorf("rate limit must be greater than zero")
	}

	if window <= 0 {
		return Decision{}, fmt.Errorf("rate-limit window must be greater than zero")
	}

	now := time.Now().UTC()
	nowMillis := now.UnixMilli()
	windowMillis := window.Milliseconds()
	windowNumber := nowMillis / windowMillis
	windowResetMillis := (windowNumber + 1) * windowMillis
	initialTTLMillis := windowResetMillis - nowMillis
	if initialTTLMillis < 1 {
		initialTTLMillis = 1
	}

	parts := []string{
		"prac2fa",
		"rate",
		sanitize(namespace),
	}

	for _, part := range subjectParts {
		parts = append(parts, sanitize(part))
	}

	parts = append(parts, strconv.FormatInt(windowNumber, 10))

	key := strings.Join(parts, ":")

	result, err := fixedWindowScript.Run(
		ctx,
		l.redis,
		[]string{key},
		initialTTLMillis,
	).Slice()
	if err != nil {
		return Decision{}, fmt.Errorf("apply Redis rate limit: %w", err)
	}

	if len(result) != 2 {
		return Decision{}, fmt.Errorf("unexpected Redis rate-limit response")
	}

	current, err := asInt64(result[0])
	if err != nil {
		return Decision{}, err
	}

	ttlMillis, err := asInt64(result[1])
	if err != nil {
		return Decision{}, err
	}
	if ttlMillis < 0 {
		ttlMillis = initialTTLMillis
	}

	remaining := limit - int(current)
	if remaining < 0 {
		remaining = 0
	}

	retryAfter := int((ttlMillis + 999) / 1000)
	if retryAfter < 1 {
		retryAfter = 1
	}

	return Decision{
		Allowed:    current <= int64(limit),
		Limit:      limit,
		Remaining:  remaining,
		RetryAfter: retryAfter,
		ResetAt:    now.Add(time.Duration(ttlMillis) * time.Millisecond),
	}, nil
}

func asInt64(value any) (int64, error) {
	switch value := value.(type) {
	case int64:
		return value, nil
	case string:
		result, err := strconv.ParseInt(value, 10, 64)
		if err != nil {
			return 0, fmt.Errorf("parse Redis rate-limit integer: %w", err)
		}
		return result, nil
	default:
		return 0, fmt.Errorf("unexpected Redis rate-limit integer type %T", value)
	}
}

func sanitize(value string) string {
	value = strings.TrimSpace(value)
	value = strings.ReplaceAll(value, ":", "_")
	if value == "" {
		return "_"
	}
	return value
}
