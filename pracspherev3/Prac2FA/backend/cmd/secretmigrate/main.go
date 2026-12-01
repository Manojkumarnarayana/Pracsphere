package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"strings"
	"time"

	"github.com/joho/godotenv"

	"github.com/pracsphere/prac2fa/internal/database"
	"github.com/pracsphere/prac2fa/internal/keymanager"
	"github.com/pracsphere/prac2fa/internal/pushtransport"
	"github.com/pracsphere/prac2fa/internal/secretmigration"
	"github.com/pracsphere/prac2fa/internal/secretvault"
	"github.com/pracsphere/prac2fa/internal/securestore"
)

func main() {
	_ = godotenv.Load()

	if len(os.Args) < 2 {
		usage()
		os.Exit(2)
	}

	command := strings.ToLower(strings.TrimSpace(os.Args[1]))
	flags := flag.NewFlagSet(command, flag.ExitOnError)

	resourceValue := flags.String(
		"resource",
		"all",
		"all, TOTP, PASSKEY, WEBHOOK_CURRENT, WEBHOOK_PREVIOUS, or PUSH_ENDPOINT",
	)
	batchSize := flags.Int("batch-size", 100, "migration/verification batch size")
	confirm := flags.String("confirm", "", "explicit confirmation token for destructive/rotation operations")

	if err := flags.Parse(os.Args[2:]); err != nil {
		fatal(err)
	}

	resources, err := secretmigration.ParseResource(*resourceValue)
	if err != nil {
		fatal(err)
	}

	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Minute)
	defer cancel()

	databaseURL := strings.TrimSpace(os.Getenv("DATABASE_URL"))
	if databaseURL == "" {
		fatal(fmt.Errorf("DATABASE_URL is required"))
	}

	db, err := database.Open(ctx, databaseURL)
	if err != nil {
		fatal(err)
	}
	defer db.Close()

	targetProvider, err := keymanager.FromEnvironment(ctx)
	if err != nil {
		fatal(err)
	}

	standardVault, err := buildStandardVault(targetProvider)
	if err != nil {
		fatal(err)
	}

	pushVault, err := buildPushVault(targetProvider)
	if err != nil {
		fatal(err)
	}

	repo := secretmigration.NewRepository(db)
	migrator := secretmigration.NewMigrator(
		repo,
		standardVault,
		pushVault,
		targetProvider,
	)

	switch command {
	case "plan":
		items, err := migrator.Plan(ctx, resources)
		if err != nil {
			fatal(err)
		}
		printJSON(map[string]any{
			"command":   "plan",
			"resources": items,
		})

	case "migrate":
		for _, resource := range resources {
			fmt.Fprintf(os.Stderr, "migrating %s...\n", resource)
			if err := migrator.MigrateLegacy(ctx, resource, *batchSize); err != nil {
				fatal(err)
			}

			verification, err := migrator.Verify(ctx, resource, *batchSize)
			if err != nil {
				fatal(err)
			}
			if verification.Mismatches != 0 {
				fatal(fmt.Errorf(
					"%s verification returned %d mismatches",
					resource,
					verification.Mismatches,
				))
			}
		}

		targetProviderName, targetKeyID, err := secretmigration.TargetDescriptor()
		if err != nil {
			fatal(err)
		}
		if err := repo.ActivateTargetKey(ctx, targetProviderName, targetKeyID); err != nil {
			fatal(err)
		}

		items, err := migrator.Plan(ctx, resources)
		if err != nil {
			fatal(err)
		}
		printJSON(map[string]any{
			"command": "migrate",
			"status":  "complete",
			"plan":    items,
		})

	case "verify":
		results := make([]secretmigration.Verification, 0, len(resources))
		for _, resource := range resources {
			item, err := migrator.Verify(ctx, resource, *batchSize)
			if err != nil {
				fatal(err)
			}
			results = append(results, item)
		}
		printJSON(map[string]any{
			"command": "verify",
			"results": results,
		})

	case "rotate":
		if *confirm != "ROTATE_ENVELOPES" {
			fatal(fmt.Errorf(
				"rotation requires --confirm ROTATE_ENVELOPES",
			))
		}

		for _, resource := range resources {
			fmt.Fprintf(os.Stderr, "rotating %s...\n", resource)
			if err := migrator.Rotate(ctx, resource, *batchSize); err != nil {
				fatal(err)
			}

			verification, err := migrator.Verify(ctx, resource, *batchSize)
			if err != nil {
				fatal(err)
			}
			if verification.Mismatches != 0 {
				fatal(fmt.Errorf(
					"%s post-rotation verification failed",
					resource,
				))
			}
		}

		targetProviderName, targetKeyID, err := secretmigration.TargetDescriptor()
		if err != nil {
			fatal(err)
		}
		if err := repo.ActivateTargetKey(
			ctx,
			targetProviderName,
			targetKeyID,
		); err != nil {
			fatal(err)
		}

		printJSON(map[string]any{
			"command": "rotate",
			"status":  "complete",
			"active_key": map[string]any{
				"provider": targetProviderName,
				"key_id":   targetKeyID,
			},
		})

	case "retire-legacy":
		summary, err := migrator.RetireLegacy(
			ctx,
			resources,
			*batchSize,
			*confirm,
		)
		if err != nil {
			fatal(err)
		}

		printJSON(map[string]any{
			"command":  "retire-legacy",
			"status":   "complete",
			"verified": summary,
		})

	default:
		usage()
		os.Exit(2)
	}
}

func buildStandardVault(
	targetProvider keymanager.Provider,
) (*secretvault.Protector, error) {
	var legacy secretvault.LegacyCipher

	encoded := strings.TrimSpace(os.Getenv("TOTP_ENCRYPTION_KEY"))
	if encoded != "" {
		value, err := securestore.NewAESGCM(encoded)
		if err != nil {
			return nil, err
		}
		legacy = value
	}

	return secretvault.New(legacy, targetProvider)
}

func buildPushVault(
	targetProvider keymanager.Provider,
) (*secretvault.Protector, error) {
	var legacy secretvault.LegacyCipher

	encoded := strings.TrimSpace(os.Getenv("PUSH_TOKEN_ENCRYPTION_KEY"))
	if encoded != "" {
		value, err := pushtransport.NewTokenProtector(encoded)
		if err != nil {
			return nil, err
		}
		legacy = value
	}

	return secretvault.New(legacy, targetProvider)
}

func printJSON(value any) {
	encoded, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		fatal(err)
	}
	fmt.Println(string(encoded))
}

func usage() {
	fmt.Fprintln(
		os.Stderr,
		"usage: secretmigrate <plan|migrate|verify|rotate|retire-legacy> [flags]",
	)
}

func fatal(err error) {
	fmt.Fprintln(os.Stderr, err)
	os.Exit(1)
}
