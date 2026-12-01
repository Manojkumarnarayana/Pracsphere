package scim

import (
	"fmt"
	"net/mail"
	"strconv"
	"strings"
	"time"
)

const (
	SchemaUser  = "urn:ietf:params:scim:schemas:core:2.0:User"
	SchemaGroup = "urn:ietf:params:scim:schemas:core:2.0:Group"
	SchemaList  = "urn:ietf:params:scim:api:messages:2.0:ListResponse"
	SchemaError = "urn:ietf:params:scim:api:messages:2.0:Error"
)

type Connector struct {
	ID            string     `json:"id"`
	TenantID      string     `json:"tenant_id"`
	ApplicationID string     `json:"application_id"`
	Name          string     `json:"name"`
	TokenPrefix   string     `json:"token_prefix"`
	Status        string     `json:"status"`
	LastUsedAt    *time.Time `json:"last_used_at,omitempty"`
	CreatedAt     time.Time  `json:"created_at"`
	UpdatedAt     time.Time  `json:"updated_at"`
	RevokedAt     *time.Time `json:"revoked_at,omitempty"`
}

type ConnectorSecret struct {
	Connector
	BearerToken string `json:"bearer_token"`
	BaseURL     string `json:"base_url"`
}

type Email struct {
	Value   string `json:"value"`
	Type    string `json:"type,omitempty"`
	Primary bool   `json:"primary,omitempty"`
}

type Name struct {
	Formatted  string `json:"formatted,omitempty"`
	FamilyName string `json:"familyName,omitempty"`
	GivenName  string `json:"givenName,omitempty"`
}

type Meta struct {
	ResourceType string    `json:"resourceType"`
	Created      time.Time `json:"created"`
	LastModified time.Time `json:"lastModified"`
	Location     string    `json:"location"`
	Version      string    `json:"version"`
}

type User struct {
	Schemas     []string       `json:"schemas"`
	ID          string         `json:"id"`
	ExternalID  string         `json:"externalId,omitempty"`
	UserName    string         `json:"userName"`
	Name        Name           `json:"name,omitempty"`
	DisplayName string         `json:"displayName,omitempty"`
	Emails      []Email        `json:"emails,omitempty"`
	Active      bool           `json:"active"`
	Meta        Meta           `json:"meta"`
	Attributes  map[string]any `json:"-"`
}

type UserInput struct {
	Schemas     []string       `json:"schemas,omitempty"`
	ExternalID  string         `json:"externalId,omitempty"`
	UserName    string         `json:"userName"`
	Name        Name           `json:"name,omitempty"`
	DisplayName string         `json:"displayName,omitempty"`
	Emails      []Email        `json:"emails,omitempty"`
	Active      *bool          `json:"active,omitempty"`
	Extensions  map[string]any `json:"-"`
}

type Member struct {
	Value   string `json:"value"`
	Display string `json:"display,omitempty"`
	Ref     string `json:"$ref,omitempty"`
}

type Group struct {
	Schemas     []string `json:"schemas"`
	ID          string   `json:"id"`
	ExternalID  string   `json:"externalId,omitempty"`
	DisplayName string   `json:"displayName"`
	Members     []Member `json:"members,omitempty"`
	Meta        Meta     `json:"meta"`
}

type GroupInput struct {
	Schemas     []string `json:"schemas,omitempty"`
	ExternalID  string   `json:"externalId,omitempty"`
	DisplayName string   `json:"displayName"`
	Members     []Member `json:"members,omitempty"`
}

type PatchRequest struct {
	Schemas    []string         `json:"schemas,omitempty"`
	Operations []PatchOperation `json:"Operations"`
}

type PatchOperation struct {
	Op    string `json:"op"`
	Path  string `json:"path,omitempty"`
	Value any    `json:"value,omitempty"`
}

type ListResponse[T any] struct {
	Schemas      []string `json:"schemas"`
	TotalResults int      `json:"totalResults"`
	StartIndex   int      `json:"startIndex"`
	ItemsPerPage int      `json:"itemsPerPage"`
	Resources    []T      `json:"Resources"`
}

type SCIMError struct {
	Schemas  []string `json:"schemas"`
	Status   string   `json:"status"`
	ScimType string   `json:"scimType,omitempty"`
	Detail   string   `json:"detail"`
}

type SyncEvent struct {
	ID            string         `json:"id"`
	ConnectorID   string         `json:"connector_id"`
	TenantID      string         `json:"tenant_id"`
	ApplicationID string         `json:"application_id"`
	ResourceType  string         `json:"resource_type"`
	ResourceID    *string        `json:"resource_id,omitempty"`
	Operation     string         `json:"operation"`
	Result        string         `json:"result"`
	Detail        string         `json:"detail,omitempty"`
	Metadata      map[string]any `json:"metadata"`
	CreatedAt     time.Time      `json:"created_at"`
}

type CreateConnectorInput struct {
	Name string `json:"name"`
}

type Page struct {
	StartIndex int
	Count      int
}

func NormalizePage(startIndexRaw, countRaw string) Page {
	startIndex := 1
	count := 100

	if value, err := strconv.Atoi(strings.TrimSpace(startIndexRaw)); err == nil && value > 0 {
		startIndex = value
	}
	if value, err := strconv.Atoi(strings.TrimSpace(countRaw)); err == nil && value >= 0 {
		count = value
	}
	if count > 200 {
		count = 200
	}

	return Page{StartIndex: startIndex, Count: count}
}

func NormalizeUserInput(input UserInput) (UserInput, error) {
	input.UserName = strings.TrimSpace(input.UserName)
	input.ExternalID = strings.TrimSpace(input.ExternalID)
	input.DisplayName = strings.TrimSpace(input.DisplayName)
	input.Name.Formatted = strings.TrimSpace(input.Name.Formatted)
	input.Name.GivenName = strings.TrimSpace(input.Name.GivenName)
	input.Name.FamilyName = strings.TrimSpace(input.Name.FamilyName)

	if input.UserName == "" {
		return UserInput{}, fmt.Errorf("userName is required")
	}
	if len(input.UserName) > 320 {
		return UserInput{}, fmt.Errorf("userName must be 320 characters or fewer")
	}
	if input.ExternalID == "" {
		input.ExternalID = input.UserName
	}
	if len(input.ExternalID) > 255 {
		return UserInput{}, fmt.Errorf("externalId must be 255 characters or fewer")
	}
	if input.DisplayName == "" {
		input.DisplayName = input.Name.Formatted
	}
	if len(input.DisplayName) > 255 {
		return UserInput{}, fmt.Errorf("displayName must be 255 characters or fewer")
	}

	for i := range input.Emails {
		input.Emails[i].Value = strings.ToLower(strings.TrimSpace(input.Emails[i].Value))
		input.Emails[i].Type = strings.TrimSpace(input.Emails[i].Type)
		if input.Emails[i].Value == "" {
			continue
		}
		parsed, err := mail.ParseAddress(input.Emails[i].Value)
		if err != nil || !strings.EqualFold(parsed.Address, input.Emails[i].Value) {
			return UserInput{}, fmt.Errorf("emails[%d].value is invalid", i)
		}
	}

	return input, nil
}

func NormalizeGroupInput(input GroupInput) (GroupInput, error) {
	input.ExternalID = strings.TrimSpace(input.ExternalID)
	input.DisplayName = strings.TrimSpace(input.DisplayName)

	if input.DisplayName == "" {
		return GroupInput{}, fmt.Errorf("displayName is required")
	}
	if len(input.DisplayName) > 255 {
		return GroupInput{}, fmt.Errorf("displayName must be 255 characters or fewer")
	}

	seen := map[string]struct{}{}
	members := make([]Member, 0, len(input.Members))
	for _, member := range input.Members {
		member.Value = strings.TrimSpace(member.Value)
		if member.Value == "" {
			continue
		}
		if _, ok := seen[member.Value]; ok {
			continue
		}
		seen[member.Value] = struct{}{}
		members = append(members, Member{Value: member.Value})
	}
	input.Members = members

	return input, nil
}

func PrimaryEmail(values []Email) string {
	if len(values) == 0 {
		return ""
	}
	for _, item := range values {
		if item.Primary && strings.TrimSpace(item.Value) != "" {
			return strings.ToLower(strings.TrimSpace(item.Value))
		}
	}
	for _, item := range values {
		if strings.TrimSpace(item.Value) != "" {
			return strings.ToLower(strings.TrimSpace(item.Value))
		}
	}
	return ""
}

func ParseEqFilter(value string) (attribute, expected string, ok bool) {
	value = strings.TrimSpace(value)
	if value == "" {
		return "", "", false
	}

	re := strings.NewReplacer("\t", " ", "\n", " ", "\r", " ")
	value = re.Replace(value)
	parts := strings.SplitN(value, " eq ", 2)
	if len(parts) != 2 {
		return "", "", false
	}

	attribute = strings.TrimSpace(parts[0])
	expected = strings.TrimSpace(parts[1])
	if len(expected) >= 2 && expected[0] == '"' && expected[len(expected)-1] == '"' {
		expected = expected[1 : len(expected)-1]
	}
	if attribute == "" || expected == "" {
		return "", "", false
	}

	return attribute, expected, true
}

func ETag(updatedAt time.Time) string {
	return fmt.Sprintf(`W/"%d"`, updatedAt.UTC().UnixNano())
}
