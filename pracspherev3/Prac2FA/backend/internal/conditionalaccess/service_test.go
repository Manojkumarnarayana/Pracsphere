package conditionalaccess

import (
	"testing"
	"time"
)

func intPtr(v int) *int { return &v }

func TestMethodStrengthOrdering(t *testing.T) {
	cases := []struct {
		method   string
		required string
		want     bool
	}{
		{"RECOVERY", StrengthAny, true},
		{"RECOVERY", StrengthMFA, false},
		{"TOTP", StrengthMFA, true},
		{"TOTP", StrengthDeviceBound, false},
		{"PUSH", StrengthDeviceBound, true},
		{"PUSH", StrengthPhishingResistant, false},
		{"PASSKEY", StrengthPhishingResistant, true},
	}

	for _, tc := range cases {
		if got := MethodSatisfies(tc.method, tc.required); got != tc.want {
			t.Fatalf(
				"MethodSatisfies(%q,%q)=%v want %v",
				tc.method,
				tc.required,
				got,
				tc.want,
			)
		}
	}
}

func TestNormalizeConditionsRejectsInvalidCIDR(t *testing.T) {
	_, err := NormalizeConditions(Conditions{
		IPCidrs: []string{"not-a-cidr"},
	})
	if err == nil {
		t.Fatal("expected invalid CIDR to fail validation")
	}
}

func TestMinuteInWindowOvernight(t *testing.T) {
	if !minuteInWindow(23*60, 22*60, 6*60) {
		t.Fatal("23:00 should match overnight window")
	}
	if !minuteInWindow(5*60, 22*60, 6*60) {
		t.Fatal("05:00 should match overnight window")
	}
	if minuteInWindow(12*60, 22*60, 6*60) {
		t.Fatal("12:00 should not match overnight window")
	}
}

func TestMatchesDeterministicConditions(t *testing.T) {
	input := EvaluationInput{
		IdentityID:           "identity-1",
		ExternalUserID:       "employee-1",
		Method:               "PASSKEY",
		Purpose:              "LOGIN",
		IPAddress:            "203.0.113.10",
		Country:              "IN",
		FederationProviderID: "provider-1",
		RiskScore:            72,
		RiskLevel:            "HIGH",
		RiskDecision:         "STEP_UP",
		Now: time.Date(
			2026, 9, 4, 12, 30, 0, 0, time.UTC,
		),
	}
	groupSet := map[string]struct{}{"group-1": {}}

	ok, reason := matches(
		Conditions{
			IdentityIDs:           []string{"identity-1"},
			SCIMGroupIDs:          []string{"group-1"},
			IPCidrs:               []string{"203.0.113.0/24"},
			Countries:             []string{"IN"},
			DeviceTrust:           []string{"TRUSTED"},
			RiskDecisions:         []string{"STEP_UP"},
			MinRiskScore:          intPtr(70),
			MaxRiskScore:          intPtr(80),
			FederationProviderIDs: []string{"provider-1"},
			Purposes:              []string{"LOGIN"},
			Methods:               []string{"PASSKEY"},
			DaysOfWeek:            []int{5}, // 2026-09-04 is Friday.
			StartMinuteUTC:        intPtr(12 * 60),
			EndMinuteUTC:          intPtr(13 * 60),
		},
		input,
		groupSet,
		"TRUSTED",
	)
	if !ok {
		t.Fatalf("expected match, reason=%s", reason)
	}
}
