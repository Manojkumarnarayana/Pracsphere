package transactionauth

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/pracsphere/prac2fa/internal/challenge"
)

type AssuranceLevel string

const (
	AssuranceUnverified AssuranceLevel = "UNVERIFIED"
	AssuranceDeclared   AssuranceLevel = "DECLARED"
	AssuranceVerified   AssuranceLevel = "VERIFIED"
	AssuranceHigh       AssuranceLevel = "HIGH_ASSURANCE"
)

type Strength string

const (
	StrengthAny               Strength = "ANY"
	StrengthMFA               Strength = "MFA"
	StrengthDeviceBound       Strength = "DEVICE_BOUND"
	StrengthPhishingResistant Strength = "PHISHING_RESISTANT"
)

type TransactionType string

const (
	TypePayment      TransactionType = "PAYMENT"
	TypeAdminAction  TransactionType = "ADMIN_ACTION"
	TypeDocumentSign TransactionType = "DOCUMENT_SIGN"
	TypeCustom       TransactionType = "CUSTOM"
)

type Status string

const (
	StatusPending   Status = "PENDING"
	StatusBound     Status = "BOUND"
	StatusApproved  Status = "APPROVED"
	StatusCancelled Status = "CANCELLED"
	StatusExpired   Status = "EXPIRED"
)

type IdentityAssurance struct {
	TenantID              string         `json:"tenant_id"`
	ApplicationID         string         `json:"application_id"`
	IdentityID            string         `json:"identity_id"`
	Level                 AssuranceLevel `json:"level"`
	Source                string         `json:"source,omitempty"`
	VerifiedAttributes    []string       `json:"verified_attributes"`
	EvidenceReferenceHash string         `json:"evidence_reference_hash,omitempty"`
	VerifiedAt            *time.Time     `json:"verified_at,omitempty"`
	ExpiresAt             *time.Time     `json:"expires_at,omitempty"`
	UpdatedAt             time.Time      `json:"updated_at"`
}

type UpsertAssuranceInput struct {
	Level              AssuranceLevel `json:"level"`
	Source             string         `json:"source"`
	VerifiedAttributes []string       `json:"verified_attributes,omitempty"`
	EvidenceReference  string         `json:"evidence_reference,omitempty"`
	ExpiresAt          *time.Time     `json:"expires_at,omitempty"`
}

type Policy struct {
	TenantID                 string         `json:"tenant_id"`
	ApplicationID            string         `json:"application_id"`
	Enabled                  bool           `json:"enabled"`
	MinimumIdentityAssurance AssuranceLevel `json:"minimum_identity_assurance"`
	DefaultRequiredStrength  Strength       `json:"default_required_strength"`
	PaymentRequiredStrength  Strength       `json:"payment_required_strength"`
	AdminRequiredStrength    Strength       `json:"admin_required_strength"`
	DocumentRequiredStrength Strength       `json:"document_required_strength"`
	AllowRecovery            bool           `json:"allow_recovery"`
	TransactionTTLSeconds    int            `json:"transaction_ttl_seconds"`
	AssertionTTLSeconds      int            `json:"assertion_ttl_seconds"`
	Version                  int            `json:"version"`
	UpdatedAt                time.Time      `json:"updated_at"`
}

type UpdatePolicyInput struct {
	Enabled                  bool           `json:"enabled"`
	MinimumIdentityAssurance AssuranceLevel `json:"minimum_identity_assurance"`
	DefaultRequiredStrength  Strength       `json:"default_required_strength"`
	PaymentRequiredStrength  Strength       `json:"payment_required_strength"`
	AdminRequiredStrength    Strength       `json:"admin_required_strength"`
	DocumentRequiredStrength Strength       `json:"document_required_strength"`
	AllowRecovery            bool           `json:"allow_recovery"`
	TransactionTTLSeconds    int            `json:"transaction_ttl_seconds"`
	AssertionTTLSeconds      int            `json:"assertion_ttl_seconds"`
}

type Transaction struct {
	ID               string          `json:"id"`
	TenantID         string          `json:"tenant_id"`
	ApplicationID    string          `json:"application_id"`
	IdentityID       string          `json:"identity_id"`
	ExternalUserID   string          `json:"external_user_id,omitempty"`
	Type             TransactionType `json:"type"`
	Status           Status          `json:"status"`
	RequiredStrength Strength        `json:"required_strength"`
	AssuranceLevel   AssuranceLevel  `json:"identity_assurance"`
	Payload          map[string]any  `json:"payload"`
	Display          map[string]any  `json:"display"`
	Digest           string          `json:"digest_sha256"`
	ChallengeID      *string         `json:"challenge_id,omitempty"`
	ChallengeMethod  string          `json:"challenge_method,omitempty"`
	Assertion        string          `json:"assertion,omitempty"`
	AssertionKeyID   string          `json:"assertion_key_id,omitempty"`
	ExpiresAt        time.Time       `json:"expires_at"`
	ApprovedAt       *time.Time      `json:"approved_at,omitempty"`
	CancelledAt      *time.Time      `json:"cancelled_at,omitempty"`
	CreatedAt        time.Time       `json:"created_at"`
	UpdatedAt        time.Time       `json:"updated_at"`
}

type CreateTransactionInput struct {
	IdentityID       string          `json:"identity_id,omitempty"`
	ExternalUserID   string          `json:"external_user_id,omitempty"`
	Type             TransactionType `json:"type"`
	RequiredStrength Strength        `json:"required_strength,omitempty"`
	ExpiresInSeconds int             `json:"expires_in_seconds,omitempty"`
	Payload          map[string]any  `json:"payload"`
	Display          map[string]any  `json:"display,omitempty"`
}

type BindChallengeInput struct {
	ChallengeID string `json:"challenge_id"`
}

type ChallengeTemplate struct {
	IdentityID     string             `json:"identity_id"`
	Purpose        challenge.Purpose  `json:"purpose"`
	Metadata       map[string]any     `json:"metadata"`
	AllowedMethods []challenge.Method `json:"allowed_methods"`
}

type CreateTransactionResult struct {
	Transaction       Transaction       `json:"transaction"`
	ChallengeTemplate ChallengeTemplate `json:"challenge_template"`
}

type SigningKey struct {
	ID            string     `json:"id"`
	TenantID      string     `json:"tenant_id"`
	ApplicationID string     `json:"application_id"`
	KeyID         string     `json:"kid"`
	Status        string     `json:"status"`
	PublicKey     []byte     `json:"-"`
	CreatedAt     time.Time  `json:"created_at"`
	RetiredAt     *time.Time `json:"retired_at,omitempty"`
}

type JWK struct {
	Kty string `json:"kty"`
	Crv string `json:"crv"`
	Use string `json:"use"`
	Alg string `json:"alg"`
	Kid string `json:"kid"`
	X   string `json:"x"`
}

type JWKS struct {
	Keys []JWK `json:"keys"`
}

type AssertionClaims struct {
	Issuer             string          `json:"iss"`
	Subject            string          `json:"sub"`
	Audience           string          `json:"aud"`
	JTI                string          `json:"jti"`
	TransactionID      string          `json:"txn_id"`
	TransactionHash    string          `json:"txn_hash"`
	TransactionType    TransactionType `json:"txn_type"`
	AuthenticationTime int64           `json:"auth_time"`
	AMR                []string        `json:"amr"`
	ACR                string          `json:"acr"`
	IdentityAssurance  AssuranceLevel  `json:"identity_assurance"`
	IssuedAt           int64           `json:"iat"`
	ExpiresAt          int64           `json:"exp"`
}

func NormalizeAssuranceInput(in UpsertAssuranceInput) (UpsertAssuranceInput, error) {
	in.Level = AssuranceLevel(strings.ToUpper(strings.TrimSpace(string(in.Level))))
	switch in.Level {
	case AssuranceUnverified, AssuranceDeclared, AssuranceVerified, AssuranceHigh:
	default:
		return UpsertAssuranceInput{}, fmt.Errorf("level must be UNVERIFIED, DECLARED, VERIFIED, or HIGH_ASSURANCE")
	}
	in.Source = strings.TrimSpace(in.Source)
	if in.Level != AssuranceUnverified && in.Source == "" {
		return UpsertAssuranceInput{}, fmt.Errorf("source is required for non-UNVERIFIED assurance")
	}
	seen := map[string]struct{}{}
	attrs := make([]string, 0, len(in.VerifiedAttributes))
	for _, value := range in.VerifiedAttributes {
		value = strings.TrimSpace(value)
		if value == "" {
			continue
		}
		if len(value) > 128 {
			return UpsertAssuranceInput{}, fmt.Errorf("verified attribute is too long")
		}
		if _, ok := seen[value]; ok {
			continue
		}
		seen[value] = struct{}{}
		attrs = append(attrs, value)
	}
	sort.Strings(attrs)
	in.VerifiedAttributes = attrs
	in.EvidenceReference = strings.TrimSpace(in.EvidenceReference)
	if len(in.EvidenceReference) > 2048 {
		return UpsertAssuranceInput{}, fmt.Errorf("evidence_reference is too long")
	}
	return in, nil
}

func NormalizePolicyInput(in UpdatePolicyInput) (UpdatePolicyInput, error) {
	if in.MinimumIdentityAssurance == "" {
		in.MinimumIdentityAssurance = AssuranceUnverified
	}
	in.MinimumIdentityAssurance = AssuranceLevel(strings.ToUpper(strings.TrimSpace(string(in.MinimumIdentityAssurance))))
	if assuranceRank(in.MinimumIdentityAssurance) < 0 {
		return UpdatePolicyInput{}, fmt.Errorf("invalid minimum_identity_assurance")
	}
	for name, value := range map[string]*Strength{
		"default_required_strength":  &in.DefaultRequiredStrength,
		"payment_required_strength":  &in.PaymentRequiredStrength,
		"admin_required_strength":    &in.AdminRequiredStrength,
		"document_required_strength": &in.DocumentRequiredStrength,
	} {
		if *value == "" {
			*value = StrengthMFA
		}
		*value = Strength(strings.ToUpper(strings.TrimSpace(string(*value))))
		if strengthRank(*value) < 0 {
			return UpdatePolicyInput{}, fmt.Errorf("invalid %s", name)
		}
	}
	if in.TransactionTTLSeconds == 0 {
		in.TransactionTTLSeconds = 600
	}
	if in.TransactionTTLSeconds < 60 || in.TransactionTTLSeconds > 3600 {
		return UpdatePolicyInput{}, fmt.Errorf("transaction_ttl_seconds must be between 60 and 3600")
	}
	if in.AssertionTTLSeconds == 0 {
		in.AssertionTTLSeconds = 300
	}
	if in.AssertionTTLSeconds < 60 || in.AssertionTTLSeconds > 900 {
		return UpdatePolicyInput{}, fmt.Errorf("assertion_ttl_seconds must be between 60 and 900")
	}
	return in, nil
}

func NormalizeCreateInput(in CreateTransactionInput) (CreateTransactionInput, error) {
	in.IdentityID = strings.TrimSpace(in.IdentityID)
	in.ExternalUserID = strings.TrimSpace(in.ExternalUserID)
	if (in.IdentityID == "") == (in.ExternalUserID == "") {
		return CreateTransactionInput{}, fmt.Errorf("provide exactly one of identity_id or external_user_id")
	}
	in.Type = TransactionType(strings.ToUpper(strings.TrimSpace(string(in.Type))))
	switch in.Type {
	case TypePayment, TypeAdminAction, TypeDocumentSign, TypeCustom:
	default:
		return CreateTransactionInput{}, fmt.Errorf("type must be PAYMENT, ADMIN_ACTION, DOCUMENT_SIGN, or CUSTOM")
	}
	if in.RequiredStrength != "" {
		in.RequiredStrength = Strength(strings.ToUpper(strings.TrimSpace(string(in.RequiredStrength))))
		if strengthRank(in.RequiredStrength) < 0 {
			return CreateTransactionInput{}, fmt.Errorf("invalid required_strength")
		}
	}
	if in.ExpiresInSeconds < 0 || in.ExpiresInSeconds > 3600 {
		return CreateTransactionInput{}, fmt.Errorf("expires_in_seconds cannot exceed 3600")
	}
	if in.Payload == nil {
		in.Payload = map[string]any{}
	}
	if in.Display == nil {
		in.Display = map[string]any{}
	}
	if encoded, _ := json.Marshal(in.Payload); len(encoded) > 32*1024 {
		return CreateTransactionInput{}, fmt.Errorf("payload cannot exceed 32 KiB")
	}
	if encoded, _ := json.Marshal(in.Display); len(encoded) > 16*1024 {
		return CreateTransactionInput{}, fmt.Errorf("display cannot exceed 16 KiB")
	}
	return in, nil
}

func assuranceRank(v AssuranceLevel) int {
	switch v {
	case AssuranceUnverified:
		return 0
	case AssuranceDeclared:
		return 1
	case AssuranceVerified:
		return 2
	case AssuranceHigh:
		return 3
	default:
		return -1
	}
}

func AssuranceSatisfies(actual, required AssuranceLevel) bool {
	return assuranceRank(actual) >= assuranceRank(required)
}

func strengthRank(v Strength) int {
	switch v {
	case StrengthAny:
		return 0
	case StrengthMFA:
		return 1
	case StrengthDeviceBound:
		return 2
	case StrengthPhishingResistant:
		return 3
	default:
		return -1
	}
}

func Stronger(a, b Strength) Strength {
	if strengthRank(a) >= strengthRank(b) {
		return a
	}
	return b
}

func StrengthSatisfiedByMethod(required Strength, method challenge.Method) bool {
	actual := StrengthAny
	switch method {
	case challenge.MethodTOTP:
		actual = StrengthMFA
	case challenge.MethodPush:
		actual = StrengthDeviceBound
	case challenge.MethodPasskey:
		actual = StrengthPhishingResistant
	case challenge.MethodRecovery:
		actual = StrengthAny
	}
	return strengthRank(actual) >= strengthRank(required)
}

func MethodsForStrength(required Strength, allowRecovery bool) []challenge.Method {
	all := []challenge.Method{
		challenge.MethodPasskey,
		challenge.MethodPush,
		challenge.MethodTOTP,
	}
	if allowRecovery {
		all = append(all, challenge.MethodRecovery)
	}
	out := make([]challenge.Method, 0, len(all))
	for _, method := range all {
		if StrengthSatisfiedByMethod(required, method) {
			out = append(out, method)
		}
	}
	return out
}

func PurposeForType(t TransactionType) challenge.Purpose {
	if t == TypePayment {
		return challenge.PurposePayment
	}
	return challenge.PurposeAdminAction
}

func PolicyStrength(p Policy, t TransactionType) Strength {
	switch t {
	case TypePayment:
		return p.PaymentRequiredStrength
	case TypeAdminAction:
		return p.AdminRequiredStrength
	case TypeDocumentSign:
		return p.DocumentRequiredStrength
	default:
		return p.DefaultRequiredStrength
	}
}

func EvidenceHash(value string) string {
	value = strings.TrimSpace(value)
	if value == "" {
		return ""
	}
	sum := sha256.Sum256([]byte(value))
	return hex.EncodeToString(sum[:])
}

func TransactionDigest(
	tenantID, applicationID, identityID string,
	t TransactionType,
	payload, display map[string]any,
) (string, error) {
	envelope := map[string]any{
		"version":        1,
		"tenant_id":      tenantID,
		"application_id": applicationID,
		"identity_id":    identityID,
		"type":           t,
		"payload":        payload,
		"display":        display,
	}
	canonical, err := CanonicalJSON(envelope)
	if err != nil {
		return "", err
	}
	sum := sha256.Sum256(canonical)
	return hex.EncodeToString(sum[:]), nil
}

func CanonicalJSON(value any) ([]byte, error) {
	var normalized any
	switch value := value.(type) {
	case []byte:
		dec := json.NewDecoder(bytes.NewReader(value))
		dec.UseNumber()
		if err := dec.Decode(&normalized); err != nil {
			return nil, fmt.Errorf("decode JSON: %w", err)
		}
	default:
		raw, err := json.Marshal(value)
		if err != nil {
			return nil, fmt.Errorf("marshal JSON: %w", err)
		}
		dec := json.NewDecoder(bytes.NewReader(raw))
		dec.UseNumber()
		if err := dec.Decode(&normalized); err != nil {
			return nil, fmt.Errorf("decode JSON: %w", err)
		}
	}
	var buf bytes.Buffer
	if err := writeCanonical(&buf, normalized); err != nil {
		return nil, err
	}
	return buf.Bytes(), nil
}

func writeCanonical(buf *bytes.Buffer, value any) error {
	switch v := value.(type) {
	case nil:
		buf.WriteString("null")
	case bool:
		if v {
			buf.WriteString("true")
		} else {
			buf.WriteString("false")
		}
	case string:
		raw, _ := json.Marshal(v)
		buf.Write(raw)
	case json.Number:
		if _, err := strconv.ParseFloat(string(v), 64); err != nil {
			return fmt.Errorf("invalid JSON number %q", v)
		}
		buf.WriteString(string(v))
	case float64:
		buf.WriteString(strconv.FormatFloat(v, 'g', -1, 64))
	case []any:
		buf.WriteByte('[')
		for i, item := range v {
			if i > 0 {
				buf.WriteByte(',')
			}
			if err := writeCanonical(buf, item); err != nil {
				return err
			}
		}
		buf.WriteByte(']')
	case map[string]any:
		keys := make([]string, 0, len(v))
		for key := range v {
			keys = append(keys, key)
		}
		sort.Strings(keys)
		buf.WriteByte('{')
		for i, key := range keys {
			if i > 0 {
				buf.WriteByte(',')
			}
			raw, _ := json.Marshal(key)
			buf.Write(raw)
			buf.WriteByte(':')
			if err := writeCanonical(buf, v[key]); err != nil {
				return err
			}
		}
		buf.WriteByte('}')
	default:
		raw, err := json.Marshal(v)
		if err != nil {
			return err
		}
		return writeCanonical(buf, raw)
	}
	return nil
}
