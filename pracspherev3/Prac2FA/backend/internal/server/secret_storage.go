package server

import (
	"net/http"
	"os"
	"strings"

	"github.com/pracsphere/prac2fa/internal/secretmigration"
	"github.com/pracsphere/prac2fa/internal/secretvault"
)

func (s *Server) secretStorageReport(
	w http.ResponseWriter,
	r *http.Request,
) {
	repo := secretmigration.NewRepository(s.db)

	counts := make([]secretmigration.Count, 0)
	for _, resource := range secretmigration.Resources() {
		item, err := repo.Count(r.Context(), resource)
		if err != nil {
			writeError(
				w,
				http.StatusInternalServerError,
				"secret storage report unavailable",
			)
			return
		}
		counts = append(counts, item)
	}

	mode, err := secretvault.ModeFromEnvironment()
	if err != nil {
		writeError(
			w,
			http.StatusInternalServerError,
			"secret storage mode invalid",
		)
		return
	}

	keyProvider := strings.ToUpper(strings.TrimSpace(os.Getenv("KEY_PROVIDER")))
	if keyProvider == "" {
		keyProvider = "LOCAL"
	}

	keyID := ""
	switch keyProvider {
	case "LOCAL":
		keyID = strings.TrimSpace(os.Getenv("LOCAL_MASTER_KEY_ID"))
	case "AWS_KMS":
		keyID = strings.TrimSpace(os.Getenv("AWS_KMS_KEY_ID"))
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"mode":         mode,
		"key_provider": keyProvider,
		"key_id":       keyID,
		"resources":    counts,
		"secrets": map[string]any{
			"key_material_exposed": false,
		},
	})
}
