package scim

import "testing"

func TestNormalizePage(t *testing.T) {
	page := NormalizePage("0", "9999")
	if page.StartIndex != 1 {
		t.Fatalf("expected startIndex 1, got %d", page.StartIndex)
	}
	if page.Count != 200 {
		t.Fatalf("expected count capped at 200, got %d", page.Count)
	}
}

func TestParseEqFilter(t *testing.T) {
	attr, value, ok := ParseEqFilter(`userName eq "alice@example.com"`)
	if !ok || attr != "userName" || value != "alice@example.com" {
		t.Fatalf("unexpected parse result: %q %q %v", attr, value, ok)
	}
}

func TestNormalizeUserDefaultsExternalID(t *testing.T) {
	active := true
	input, err := NormalizeUserInput(UserInput{
		UserName: "alice@example.com",
		Active:   &active,
	})
	if err != nil {
		t.Fatal(err)
	}
	if input.ExternalID != "alice@example.com" {
		t.Fatalf("expected externalId fallback, got %q", input.ExternalID)
	}
}

func TestNormalizeGroupDeduplicatesMembers(t *testing.T) {
	input, err := NormalizeGroupInput(GroupInput{
		DisplayName: "Finance",
		Members: []Member{
			{Value: "u1"},
			{Value: "u1"},
			{Value: "u2"},
		},
	})
	if err != nil {
		t.Fatal(err)
	}
	if len(input.Members) != 2 {
		t.Fatalf("expected 2 members, got %d", len(input.Members))
	}
}
