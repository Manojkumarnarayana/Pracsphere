package policy

import (
	"testing"

	"github.com/pracsphere/prac2fa/internal/challenge"
)

func TestNormalizeUpdate(t *testing.T) {
	input, err := NormalizeUpdate(UpdateInput{
		Enabled: true,
		AllowedMethods: []string{
			"totp",
			"TOTP",
			"passkey",
		},
		AllowedPurposes: []string{
			"login",
			"LOGIN",
		},
		MaxChallengeTTLSeconds:         180,
		MaxChallengeAttempts:           4,
		ChallengesPerIdentityPerMinute: 8,
		APIRequestsPerMinute:           500,
	})
	if err != nil {
		t.Fatalf("NormalizeUpdate() error = %v", err)
	}

	if len(input.AllowedMethods) != 2 {
		t.Fatalf("AllowedMethods len = %d, want 2", len(input.AllowedMethods))
	}

	if len(input.AllowedPurposes) != 1 {
		t.Fatalf("AllowedPurposes len = %d, want 1", len(input.AllowedPurposes))
	}
}

func TestValidateChallenge(t *testing.T) {
	p := Default("tenant", "application")
	p.AllowedMethods = []string{"TOTP"}
	p.AllowedPurposes = []string{"LOGIN"}
	p.MaxChallengeTTLSeconds = 120
	p.MaxChallengeAttempts = 3

	err := p.ValidateChallenge(challenge.CreateInput{
		Purpose:     challenge.PurposeLogin,
		Method:      challenge.MethodTOTP,
		ExpiresIn:   120,
		MaxAttempts: 3,
	})
	if err != nil {
		t.Fatalf("ValidateChallenge() error = %v", err)
	}

	err = p.ValidateChallenge(challenge.CreateInput{
		Purpose:     challenge.PurposeLogin,
		Method:      challenge.MethodPush,
		ExpiresIn:   120,
		MaxAttempts: 3,
	})
	if err == nil {
		t.Fatal("expected blocked PUSH method")
	}

	err = p.ValidateChallenge(challenge.CreateInput{
		Purpose:     challenge.PurposeLogin,
		Method:      challenge.MethodTOTP,
		ExpiresIn:   121,
		MaxAttempts: 3,
	})
	if err == nil {
		t.Fatal("expected TTL policy violation")
	}
}
