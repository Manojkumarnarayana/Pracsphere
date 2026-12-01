package policy

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"time"

	"github.com/redis/go-redis/v9"
)

const cacheTTL = 60 * time.Second

type Service struct {
	repo  *Repository
	redis *redis.Client
}

func NewService(
	repo *Repository,
	redisClient *redis.Client,
) *Service {
	return &Service{
		repo:  repo,
		redis: redisClient,
	}
}

func (s *Service) GetEffective(
	ctx context.Context,
	tenantID string,
	applicationID string,
) (Policy, error) {
	cacheKey := policyCacheKey(tenantID, applicationID)

	value, err := s.redis.Get(ctx, cacheKey).Bytes()
	if err == nil {
		var item Policy
		if json.Unmarshal(value, &item) == nil {
			return item, nil
		}
	} else if !errors.Is(err, redis.Nil) {
		return Policy{}, fmt.Errorf("get cached application auth policy: %w", err)
	}

	item, err := s.repo.Get(ctx, tenantID, applicationID)
	if errors.Is(err, ErrNotFound) {
		item = Default(tenantID, applicationID)
	} else if err != nil {
		return Policy{}, err
	}

	if err := s.cache(ctx, item); err != nil {
		return Policy{}, err
	}

	return item, nil
}

func (s *Service) Update(
	ctx context.Context,
	applicationID string,
	input UpdateInput,
) (Policy, error) {
	normalized, err := NormalizeUpdate(input)
	if err != nil {
		return Policy{}, err
	}

	item, err := s.repo.Upsert(ctx, applicationID, normalized)
	if err != nil {
		return Policy{}, err
	}

	if err := s.cache(ctx, item); err != nil {
		return Policy{}, err
	}

	return item, nil
}

func (s *Service) cache(
	ctx context.Context,
	item Policy,
) error {
	payload, err := json.Marshal(item)
	if err != nil {
		return fmt.Errorf("marshal application auth policy cache: %w", err)
	}

	if err := s.redis.Set(
		ctx,
		policyCacheKey(item.TenantID, item.ApplicationID),
		payload,
		cacheTTL,
	).Err(); err != nil {
		return fmt.Errorf("cache application auth policy: %w", err)
	}

	return nil
}

func policyCacheKey(
	tenantID string,
	applicationID string,
) string {
	return "prac2fa:policy:" + tenantID + ":" + applicationID
}
