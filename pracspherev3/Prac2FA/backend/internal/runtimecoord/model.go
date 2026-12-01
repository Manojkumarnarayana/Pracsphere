package runtimecoord

import (
	"context"
	"errors"
	"fmt"
	"os"
	"strconv"
	"strings"
	"time"
)

type Role string

const (
	RoleAPI      Role = "API"
	RoleWorker   Role = "WORKER"
	RoleMigrator Role = "MIGRATOR"
	RoleAll      Role = "ALL"
)

var (
	ErrInvalidRole     = errors.New("invalid runtime role")
	ErrInvalidInterval = errors.New("invalid worker interval")
)

func ParseRole(value string) (Role, error) {
	role := Role(strings.ToUpper(strings.TrimSpace(value)))
	switch role {
	case RoleAPI, RoleWorker, RoleMigrator, RoleAll:
		return role, nil
	default:
		return "", fmt.Errorf("%w: %q", ErrInvalidRole, value)
	}
}

type Config struct {
	InstanceID        string
	Role              Role
	HeartbeatInterval time.Duration
	JobInterval       time.Duration
	StaleAfter        time.Duration
	RunOnce           bool
	Version           string
}

func ConfigFromEnv(defaultRole Role) (Config, error) {
	role := defaultRole
	if raw := strings.TrimSpace(os.Getenv("PRAC2FA_RUNTIME_ROLE")); raw != "" {
		parsed, err := ParseRole(raw)
		if err != nil {
			return Config{}, err
		}
		role = parsed
	}

	heartbeat, err := envDurationSeconds("WORKER_HEARTBEAT_SECONDS", 15, 5, 300)
	if err != nil {
		return Config{}, err
	}
	interval, err := envDurationSeconds("WORKER_JOB_INTERVAL_SECONDS", 60, 10, 3600)
	if err != nil {
		return Config{}, err
	}
	stale, err := envDurationSeconds("WORKER_STALE_AFTER_SECONDS", 90, 30, 3600)
	if err != nil {
		return Config{}, err
	}

	runOnce := strings.EqualFold(strings.TrimSpace(os.Getenv("WORKER_RUN_ONCE")), "true") ||
		strings.TrimSpace(os.Getenv("WORKER_RUN_ONCE")) == "1"

	return Config{
		InstanceID:        strings.TrimSpace(os.Getenv("WORKER_INSTANCE_ID")),
		Role:              role,
		HeartbeatInterval: heartbeat,
		JobInterval:       interval,
		StaleAfter:        stale,
		RunOnce:           runOnce,
		Version:           strings.TrimSpace(os.Getenv("PRAC2FA_VERSION")),
	}, nil
}

func envDurationSeconds(name string, def, min, max int) (time.Duration, error) {
	raw := strings.TrimSpace(os.Getenv(name))
	value := def
	if raw != "" {
		parsed, err := strconv.Atoi(raw)
		if err != nil {
			return 0, fmt.Errorf("%s must be an integer number of seconds: %w", name, err)
		}
		value = parsed
	}
	if value < min || value > max {
		return 0, fmt.Errorf("%w: %s must be between %d and %d seconds", ErrInvalidInterval, name, min, max)
	}
	return time.Duration(value) * time.Second, nil
}

type Instance struct {
	InstanceID string
	Role       Role
	Hostname   string
	ProcessID  int
	Version    string
	StartedAt  time.Time
	Metadata   map[string]any
}

type Job interface {
	Name() string
	LockName() string
	Run(ctx context.Context) error
}
