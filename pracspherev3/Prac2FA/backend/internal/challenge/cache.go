package challenge

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"time"

	"github.com/redis/go-redis/v9"
)

type Cache struct {
	client *redis.Client
}

func NewCache(client *redis.Client) *Cache {
	return &Cache{client: client}
}

func (c *Cache) ReserveNonce(
	ctx context.Context,
	nonce string,
	challengeID string,
	ttl time.Duration,
) (bool, error) {
	ok, err := c.client.SetNX(
		ctx,
		"prac2fa:nonce:"+nonce,
		challengeID,
		ttl,
	).Result()
	if err != nil {
		return false, fmt.Errorf("reserve challenge nonce: %w", err)
	}

	return ok, nil
}

func (c *Cache) Put(
	ctx context.Context,
	item Challenge,
) error {
	payload, err := json.Marshal(item)
	if err != nil {
		return fmt.Errorf("marshal challenge cache: %w", err)
	}

	ttl := time.Until(item.ExpiresAt) + 5*time.Minute
	if ttl < 5*time.Minute {
		ttl = 5 * time.Minute
	}

	if err := c.client.Set(
		ctx,
		"prac2fa:challenge:"+item.ID,
		payload,
		ttl,
	).Err(); err != nil {
		return fmt.Errorf("cache challenge: %w", err)
	}

	return nil
}

func (c *Cache) Get(
	ctx context.Context,
	id string,
) (Challenge, bool, error) {
	value, err := c.client.Get(
		ctx,
		"prac2fa:challenge:"+id,
	).Bytes()

	if errors.Is(err, redis.Nil) {
		return Challenge{}, false, nil
	}
	if err != nil {
		return Challenge{}, false, fmt.Errorf("get cached challenge: %w", err)
	}

	var item Challenge
	if err := json.Unmarshal(value, &item); err != nil {
		return Challenge{}, false, fmt.Errorf("unmarshal cached challenge: %w", err)
	}

	return item, true, nil
}
