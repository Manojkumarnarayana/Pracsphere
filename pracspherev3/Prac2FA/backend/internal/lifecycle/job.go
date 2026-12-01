package lifecycle

import (
	"context"
	"fmt"
	"log"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"
)

type Job struct {
	repo   *Repository
	config Config
}

func NewJob(pool *pgxpool.Pool, config Config) *Job {
	return &Job{
		repo:   NewRepository(pool),
		config: config,
	}
}

func (j *Job) Name() string {
	return "data-lifecycle"
}

func (j *Job) LockName() string {
	return "prac2fa:worker:data-lifecycle"
}

func (j *Job) Run(ctx context.Context) (runErr error) {
	if !j.config.Enabled {
		return nil
	}

	run, due, err := j.repo.BeginRunIfDue(ctx, j.config)
	if err != nil {
		return err
	}
	if !due {
		return nil
	}

	summary := Summary{}
	defer func() {
		finishCtx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()

		if err := j.repo.FinishRun(finishCtx, run, summary, runErr); err != nil {
			log.Printf("lifecycle finish evidence failed run=%s: %v", run.ID, err)
			if runErr == nil {
				runErr = err
			}
		}
	}()

	remainingBudget := j.config.DeleteBudget

	for _, policy := range Catalog() {
		summary.PoliciesConsidered++

		if IsProtectedTable(policy.Table) {
			return fmt.Errorf(
				"security invariant violation: lifecycle catalog references protected table %s",
				policy.Table,
			)
		}

		setting, err := j.repo.PolicySetting(ctx, policy)
		if err != nil {
			return err
		}

		cutoff := time.Now().UTC().
			Add(-time.Duration(setting.RetentionDays) * 24 * time.Hour).
			Add(-j.config.SafetyLag)

		if !setting.Enabled {
			if err := j.repo.RecordItem(ctx, run.ID, ItemResult{
				ResourceKey:   policy.Key,
				TableName:     policy.Table,
				RetentionDays: setting.RetentionDays,
				Status:        "SKIPPED_DISABLED",
				CutoffAt:      cutoff,
				Message:       "policy disabled",
			}); err != nil {
				return err
			}
			continue
		}

		compatible, reason, err := j.repo.TableCompatible(ctx, policy)
		if err != nil {
			return err
		}
		if !compatible {
			if err := j.repo.RecordItem(ctx, run.ID, ItemResult{
				ResourceKey:   policy.Key,
				TableName:     policy.Table,
				RetentionDays: setting.RetentionDays,
				Status:        "SKIPPED_MISSING",
				CutoffAt:      cutoff,
				Message:       reason,
			}); err != nil {
				return err
			}
			continue
		}

		if remainingBudget <= 0 && j.config.Mode == ModeApply {
			if err := j.repo.RecordItem(ctx, run.ID, ItemResult{
				ResourceKey:   policy.Key,
				TableName:     policy.Table,
				RetentionDays: setting.RetentionDays,
				Status:        "SKIPPED_BUDGET",
				CutoffAt:      cutoff,
				Message:       "per-run deletion budget exhausted",
			}); err != nil {
				return err
			}
			continue
		}

		countLimit := j.config.DeleteBudget
		if countLimit < j.config.BatchSize {
			countLimit = j.config.BatchSize
		}

		candidates, err := j.repo.CandidateCount(ctx, policy, cutoff, countLimit)
		if err != nil {
			_ = j.repo.RecordItem(ctx, run.ID, ItemResult{
				ResourceKey:   policy.Key,
				TableName:     policy.Table,
				RetentionDays: setting.RetentionDays,
				Status:        "FAILED",
				CutoffAt:      cutoff,
				Message:       err.Error(),
			})
			return err
		}

		summary.CandidateRows += candidates

		if j.config.Mode == ModeDryRun {
			if err := j.repo.RecordItem(ctx, run.ID, ItemResult{
				ResourceKey:   policy.Key,
				TableName:     policy.Table,
				RetentionDays: setting.RetentionDays,
				Status:        "DRY_RUN",
				CandidateRows: candidates,
				DeletedRows:   0,
				CutoffAt:      cutoff,
				Message:       "candidate count only; no rows deleted",
			}); err != nil {
				return err
			}
			continue
		}

		var deleted int64
		for remainingBudget > 0 {
			batch := j.config.BatchSize
			if batch > remainingBudget {
				batch = remainingBudget
			}

			rows, err := j.repo.DeleteBatch(ctx, policy, cutoff, batch)
			if err != nil {
				_ = j.repo.RecordItem(ctx, run.ID, ItemResult{
					ResourceKey:   policy.Key,
					TableName:     policy.Table,
					RetentionDays: setting.RetentionDays,
					Status:        "FAILED",
					CandidateRows: candidates,
					DeletedRows:   deleted,
					CutoffAt:      cutoff,
					Message:       err.Error(),
				})
				return err
			}

			deleted += rows
			remainingBudget -= int(rows)

			if rows < int64(batch) {
				break
			}
		}

		summary.DeletedRows += deleted

		status := "DELETED"
		message := "retention policy applied"
		if deleted == 0 {
			message = "no eligible rows required deletion"
		}

		if err := j.repo.RecordItem(ctx, run.ID, ItemResult{
			ResourceKey:   policy.Key,
			TableName:     policy.Table,
			RetentionDays: setting.RetentionDays,
			Status:        status,
			CandidateRows: candidates,
			DeletedRows:   deleted,
			CutoffAt:      cutoff,
			Message:       message,
		}); err != nil {
			return err
		}
	}

	log.Printf(
		"data lifecycle complete run=%s mode=%s policies=%d candidates=%d deleted=%d",
		run.ID,
		run.Mode,
		summary.PoliciesConsidered,
		summary.CandidateRows,
		summary.DeletedRows,
	)

	return nil
}
