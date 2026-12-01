package risk

import (
	"testing"

	"github.com/pracsphere/prac2fa/internal/challenge"
)

func TestNormalizePolicyUpdateRejectsThresholdInversion(t *testing.T) {
	input := updateFromDefault()
	input.StepUpThreshold = 80
	input.BlockThreshold = 70

	if _, err := NormalizePolicyUpdate(input); err == nil {
		t.Fatal("expected inverted thresholds to fail")
	}
}

func TestNormalizeNetworkRuleCanonicalizesCIDR(t *testing.T) {
	item, err := NormalizeNetworkRuleInput(NetworkRuleInput{
		CIDR:   "192.168.1.99/24",
		Action: "watch",
		Label:  "office NAT",
	})
	if err != nil {
		t.Fatalf("normalize network rule: %v", err)
	}

	if item.CIDR != "192.168.1.0/24" {
		t.Fatalf("unexpected CIDR %q", item.CIDR)
	}

	if item.Action != "WATCH" {
		t.Fatalf("unexpected action %q", item.Action)
	}
}

func TestHaversineHyderabadToNewYork(t *testing.T) {
	distance := haversineKM(17.3850, 78.4867, 40.7128, -74.0060)

	if distance < 12000 || distance > 14000 {
		t.Fatalf("unexpected distance %.2f km", distance)
	}
}

func TestCalculateScoreClamps(t *testing.T) {
	score := calculateScore([]Signal{
		{Score: 70},
		{Score: 60},
		{Score: -10},
	})

	if score != 100 {
		t.Fatalf("expected score 100, got %d", score)
	}
}

func TestStepUpMethod(t *testing.T) {
	item := Assessment{
		RequiredMethods: []string{
			string(challenge.MethodPasskey),
			string(challenge.MethodPush),
		},
	}

	if !item.MethodSatisfiesStepUp(challenge.MethodPasskey) {
		t.Fatal("passkey should satisfy step-up")
	}

	if item.MethodSatisfiesStepUp(challenge.MethodRecovery) {
		t.Fatal("recovery must not satisfy step-up")
	}
}

func updateFromDefault() UpdatePolicyInput {
	p := DefaultPolicy("tenant", "app")

	return UpdatePolicyInput{
		Enabled: p.Enabled,

		StepUpThreshold: p.StepUpThreshold,
		BlockThreshold:  p.BlockThreshold,

		StrongMethods: p.StrongMethods,

		MaxIdentityFailures15m:               p.MaxIdentityFailures15m,
		MaxIPFailures15m:                     p.MaxIPFailures15m,
		CredentialStuffingDistinctIdentities: p.CredentialStuffingDistinctIdentities,
		MaxPushPrompts10m:                    p.MaxPushPrompts10m,
		MaxPushDenials10m:                    p.MaxPushDenials10m,
		MaxIdentityChallenges10m:             p.MaxIdentityChallenges10m,
		MaxIPChallenges1m:                    p.MaxIPChallenges1m,

		ImpossibleTravelKPH:   p.ImpossibleTravelKPH,
		ImpossibleTravelMinKM: p.ImpossibleTravelMinKM,

		NewIPScore:              p.NewIPScore,
		NewUserAgentScore:       p.NewUserAgentScore,
		UntrustedDeviceScore:    p.UntrustedDeviceScore,
		WatchNetworkScore:       p.WatchNetworkScore,
		RecoveryMethodScore:     p.RecoveryMethodScore,
		SensitivePurposeScore:   p.SensitivePurposeScore,
		TrustedDeviceDiscount:   p.TrustedDeviceDiscount,
		TrustedNetworkDiscount:  p.TrustedNetworkDiscount,
		IdentityFailureScore:    p.IdentityFailureScore,
		IPFailureScore:          p.IPFailureScore,
		CredentialStuffingScore: p.CredentialStuffingScore,
		MFAFatigueScore:         p.MFAFatigueScore,
		ImpossibleTravelScore:   p.ImpossibleTravelScore,
		VelocityScore:           p.VelocityScore,

		CooldownMinutes: p.CooldownMinutes,
	}
}
