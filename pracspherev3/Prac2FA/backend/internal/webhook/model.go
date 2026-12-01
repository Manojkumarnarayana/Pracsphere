package webhook

import "time"

const (
	StatusActive   = "ACTIVE"
	StatusDisabled = "DISABLED"

	DeliveryPending    = "PENDING"
	DeliveryInProgress = "IN_PROGRESS"
	DeliveryRetrying   = "RETRYING"
	DeliveryDelivered  = "DELIVERED"
	DeliveryDead       = "DEAD"
)

var SupportedEventTypes = []string{
	"challenge.created",
	"challenge.approved",
	"challenge.denied",
	"challenge.cancelled",
	"challenge.expired",
	"identity.changed",
	"factor.changed",
	"device.changed",
	"policy.updated",
	"security.alert",
}

type Subscription struct {
	ID            string   `json:"id"`
	TenantID      string   `json:"tenant_id"`
	ApplicationID string   `json:"application_id"`
	Name          string   `json:"name"`
	URL           string   `json:"url"`
	Status        string   `json:"status"`
	EventTypes    []string `json:"event_types"`
	SecretVersion int      `json:"secret_version"`

	PreviousSecretVersion    *int       `json:"previous_secret_version,omitempty"`
	PreviousSecretValidUntil *time.Time `json:"previous_secret_valid_until,omitempty"`

	TimeoutMS   int `json:"timeout_ms"`
	MaxAttempts int `json:"max_attempts"`

	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

type CreatedSubscription struct {
	Subscription
	Secret string `json:"secret"`
}

type CreateInput struct {
	Name        string   `json:"name"`
	URL         string   `json:"url"`
	EventTypes  []string `json:"event_types"`
	TimeoutMS   int      `json:"timeout_ms,omitempty"`
	MaxAttempts int      `json:"max_attempts,omitempty"`
}

type UpdateInput struct {
	Name        *string   `json:"name,omitempty"`
	URL         *string   `json:"url,omitempty"`
	Status      *string   `json:"status,omitempty"`
	EventTypes  *[]string `json:"event_types,omitempty"`
	TimeoutMS   *int      `json:"timeout_ms,omitempty"`
	MaxAttempts *int      `json:"max_attempts,omitempty"`
}

type RotatedSecret struct {
	Subscription
	Secret string `json:"secret"`
}

type Event struct {
	ID            string         `json:"id"`
	TenantID      string         `json:"tenant_id"`
	ApplicationID string         `json:"application_id"`
	IdentityID    *string        `json:"identity_id,omitempty"`
	ChallengeID   *string        `json:"challenge_id,omitempty"`
	SourceKind    string         `json:"source_kind"`
	SourceID      string         `json:"source_id"`
	EventType     string         `json:"event_type"`
	Data          map[string]any `json:"data"`
	RequestID     string         `json:"request_id,omitempty"`
	CreatedAt     time.Time      `json:"created_at"`
}

type Delivery struct {
	ID                   string     `json:"id"`
	EventID              string     `json:"event_id"`
	SubscriptionID       string     `json:"subscription_id"`
	Status               string     `json:"status"`
	SigningSecretVersion int        `json:"signing_secret_version"`
	AttemptCount         int        `json:"attempt_count"`
	NextAttemptAt        time.Time  `json:"next_attempt_at"`
	FirstAttemptAt       *time.Time `json:"first_attempt_at,omitempty"`
	LastAttemptAt        *time.Time `json:"last_attempt_at,omitempty"`
	DeliveredAt          *time.Time `json:"delivered_at,omitempty"`
	LastStatusCode       *int       `json:"last_status_code,omitempty"`
	LastError            string     `json:"last_error,omitempty"`
	LastResponseSHA256   string     `json:"last_response_sha256,omitempty"`
	LastResponseBytes    int        `json:"last_response_bytes"`
	CreatedAt            time.Time  `json:"created_at"`
	UpdatedAt            time.Time  `json:"updated_at"`
	Event                Event      `json:"event"`
}

type Attempt struct {
	ID                 string    `json:"id"`
	DeliveryID         string    `json:"delivery_id"`
	AttemptNumber      int       `json:"attempt_number"`
	Outcome            string    `json:"outcome"`
	StatusCode         *int      `json:"status_code,omitempty"`
	Error              string    `json:"error,omitempty"`
	DurationMS         int       `json:"duration_ms"`
	SignatureTimestamp int64     `json:"signature_timestamp"`
	ResponseSHA256     string    `json:"response_sha256,omitempty"`
	ResponseBytes      int       `json:"response_bytes"`
	CreatedAt          time.Time `json:"created_at"`
}

type DeliveryQuery struct {
	Status    string
	EventType string
	Limit     int
	Offset    int
}

type ClaimedDelivery struct {
	Delivery
	SubscriptionURL    string
	SubscriptionStatus string
	TimeoutMS          int
	MaxAttempts        int

	CurrentSecretCiphertext []byte
	CurrentSecretNonce      []byte
	CurrentSecretEnvelope   []byte
	CurrentSecretVersion    int

	PreviousSecretCiphertext []byte
	PreviousSecretNonce      []byte
	PreviousSecretEnvelope   []byte
	PreviousSecretVersion    *int
	PreviousSecretValidUntil *time.Time
}

type Envelope struct {
	ID            string         `json:"id"`
	Type          string         `json:"type"`
	CreatedAt     time.Time      `json:"created_at"`
	TenantID      string         `json:"tenant_id"`
	ApplicationID string         `json:"application_id"`
	IdentityID    *string        `json:"identity_id,omitempty"`
	ChallengeID   *string        `json:"challenge_id,omitempty"`
	RequestID     string         `json:"request_id,omitempty"`
	Data          map[string]any `json:"data"`
}
