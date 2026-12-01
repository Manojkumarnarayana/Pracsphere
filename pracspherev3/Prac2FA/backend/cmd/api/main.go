package main

import (
	"context"
	"log"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/pracsphere/prac2fa/internal/cache"
	"github.com/pracsphere/prac2fa/internal/config"
	"github.com/pracsphere/prac2fa/internal/database"
	"github.com/pracsphere/prac2fa/internal/observability"
	"github.com/pracsphere/prac2fa/internal/secretvault"
	"github.com/pracsphere/prac2fa/internal/securestore"
	"github.com/pracsphere/prac2fa/internal/server"
)

func main() {
	cfg := config.Load()

	logger := observability.NewLogger()
	slog.SetDefault(logger)
	log.SetFlags(0)
	log.SetOutput(observability.NewLegacyLogWriter(logger))

	if cfg.AdminAPIKey == "" {
		log.Fatal("ADMIN_API_KEY must be configured")
	}

	storageMode, err := secretvault.ModeFromEnvironment()
	if err != nil {
		log.Fatal(err)
	}

	if storageMode != secretvault.ModeEnvelopeOnly &&
		cfg.TOTPEncryptionKey == "" {
		log.Fatal(
			"TOTP_ENCRYPTION_KEY is required until SECRET_STORAGE_MODE=ENVELOPE_ONLY",
		)
	}

	ctx := context.Background()

	shutdownCtx, stop := signal.NotifyContext(
		context.Background(),
		os.Interrupt,
		syscall.SIGTERM,
	)
	defer stop()

	db, err := database.Open(ctx, cfg.DatabaseURL)
	if err != nil {
		log.Fatal(err)
	}
	defer db.Close()

	redisClient, err := cache.Open(
		ctx,
		cfg.RedisAddr,
		cfg.RedisPassword,
	)
	if err != nil {
		log.Fatal(err)
	}
	defer func() {
		_ = redisClient.Close()
	}()

	var legacyProtector secretvault.LegacyCipher
	if cfg.TOTPEncryptionKey != "" {
		protector, err := securestore.NewAESGCM(
			cfg.TOTPEncryptionKey,
		)
		if err != nil {
			log.Fatal(err)
		}
		legacyProtector = protector
	}

	apiServer, err := server.New(
		shutdownCtx,
		cfg,
		db,
		redisClient,
		legacyProtector,
	)
	if err != nil {
		log.Fatal(err)
	}

	handler := apiServer.Handler()

	httpServer := &http.Server{
		Addr:              cfg.HTTPAddr,
		Handler:           handler,
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       15 * time.Second,
		WriteTimeout:      15 * time.Second,
		IdleTimeout:       60 * time.Second,
	}

	go func() {
		<-shutdownCtx.Done()

		apiServer.MarkDraining()

		drainSeconds := 5
		if raw := strings.TrimSpace(os.Getenv("DRAIN_SECONDS")); raw != "" {
			if parsed, err := strconv.Atoi(raw); err == nil &&
				parsed >= 0 &&
				parsed <= 60 {
				drainSeconds = parsed
			}
		}

		logger.Info(
			"shutdown_started",
			slog.Int("drain_seconds", drainSeconds),
		)

		if drainSeconds > 0 {
			time.Sleep(time.Duration(drainSeconds) * time.Second)
		}

		ctx, cancel := context.WithTimeout(
			context.Background(),
			15*time.Second,
		)
		defer cancel()

		if err := httpServer.Shutdown(ctx); err != nil {
			logger.Error(
				"http_shutdown_error",
				slog.String("error", err.Error()),
			)
		}
	}()

	logger.Info(
		"api_starting",
		slog.String("environment", cfg.Environment),
		slog.String("http_addr", cfg.HTTPAddr),
	)

	if err := httpServer.ListenAndServe(); err != nil &&
		err != http.ErrServerClosed {
		log.Fatal(err)
	}
}
