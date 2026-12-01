package telemetry

import "testing"

func TestSanitizeMetadataRedactsSecretsRecursively(t *testing.T) {
	input := map[string]any{
		"secret": "never-log-me",
		"safe":   "visible",
		"nested": map[string]any{
			"authorization": "Bearer abc",
			"challenge_id":  "public-id",
		},
		"items": []any{
			map[string]any{
				"recovery_code": "ABCD-EFGH",
			},
		},
	}

	output := SanitizeMetadata(input)

	if output["secret"] != redactedValue {
		t.Fatal("secret must be redacted")
	}

	if output["safe"] != "visible" {
		t.Fatal("safe value should remain")
	}

	nested := output["nested"].(map[string]any)
	if nested["authorization"] != redactedValue {
		t.Fatal("nested authorization must be redacted")
	}

	if nested["challenge_id"] != "public-id" {
		t.Fatal("identifier should not be redacted")
	}

	items := output["items"].([]any)
	first := items[0].(map[string]any)
	if first["recovery_code"] != redactedValue {
		t.Fatal("nested recovery code must be redacted")
	}
}

func TestSanitizeMetadataKeepsHashesAndThumbprints(t *testing.T) {
	input := map[string]any{
		"signature_hash": "abc",
		"key_thumbprint": "def",
	}

	output := SanitizeMetadata(input)

	if output["signature_hash"] != "abc" {
		t.Fatal("signature hashes are safe telemetry")
	}

	if output["key_thumbprint"] != "def" {
		t.Fatal("thumbprints are safe telemetry")
	}
}
