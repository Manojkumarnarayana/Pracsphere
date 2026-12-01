// Package mailer sends transactional e-mail (one-time passcodes, diagnostics).
//
// Three transports exist: SMTP (STARTTLS required, e.g. Gmail on 587), LOG
// (development only; writes the whole message to the process log) and
// DISABLED (every send fails with ErrDisabled). Message bodies and SMTP
// credentials must never be logged outside the development LOG transport.
package mailer

import (
	"context"
	"errors"
	"fmt"
	"net/mail"
	"strings"
	"sync"
)

const (
	TransportSMTP     = "SMTP"
	TransportLog      = "LOG"
	TransportDisabled = "DISABLED"
)

var (
	ErrDisabled       = errors.New("e-mail transport is not configured")
	ErrInvalidMessage = errors.New("invalid e-mail message")
)

// Message is a plain-text transactional message.
type Message struct {
	To      string
	Subject string
	Body    string
}

// Mailer delivers a message. Implementations must be safe for concurrent use.
type Mailer interface {
	Send(ctx context.Context, message Message) error
	// Transport reports SMTP, LOG, CAPTURE or DISABLED.
	Transport() string
}

// Config selects and configures a transport. Password is never logged.
type Config struct {
	Transport   string
	Host        string
	Port        int
	Username    string
	Password    string
	From        string
	FromName    string
	ReplyTo     string
	Environment string
}

// New builds the transport selected by cfg.
//
//	Transport == "" : SMTP when Host is set, LOG outside production, otherwise DISABLED.
//	LOG in production is refused, because the LOG transport prints message bodies.
func New(cfg Config, logf func(format string, args ...any)) (Mailer, error) {
	transport := strings.ToUpper(strings.TrimSpace(cfg.Transport))
	production := strings.EqualFold(strings.TrimSpace(cfg.Environment), "production")

	if transport == "" {
		switch {
		case strings.TrimSpace(cfg.Host) != "":
			transport = TransportSMTP
		case !production:
			transport = TransportLog
		default:
			transport = TransportDisabled
		}
	}

	switch transport {
	case TransportSMTP:
		return NewSMTP(cfg)
	case TransportLog:
		if production {
			return nil, errors.New("MAIL_TRANSPORT=LOG is not allowed when APP_ENV=production")
		}
		return NewLog(logf), nil
	case TransportDisabled:
		return Disabled{}, nil
	default:
		return nil, fmt.Errorf("unsupported MAIL_TRANSPORT %q (use SMTP, LOG or DISABLED)", cfg.Transport)
	}
}

// Disabled rejects every message.
type Disabled struct{}

func (Disabled) Send(context.Context, Message) error { return ErrDisabled }
func (Disabled) Transport() string                   { return TransportDisabled }

// Log writes the full message to the log. Development only.
type Log struct {
	logf func(format string, args ...any)
}

func NewLog(logf func(format string, args ...any)) *Log {
	return &Log{logf: logf}
}

func (m *Log) Send(_ context.Context, message Message) error {
	to, err := ValidateAddress(message.To)
	if err != nil {
		return err
	}
	if err := validateHeaderValue(message.Subject); err != nil {
		return err
	}
	if m.logf != nil {
		m.logf("mailer[log] DEV ONLY to=%s subject=%q body=%q", to, message.Subject, message.Body)
	}
	return nil
}

func (*Log) Transport() string { return TransportLog }

// Capture keeps messages in memory for tests.
type Capture struct {
	mu       sync.Mutex
	messages []Message
	// FailWith, when set, makes Send fail without recording the message.
	FailWith error
}

func NewCapture() *Capture { return &Capture{} }

func (c *Capture) Send(_ context.Context, message Message) error {
	if c.FailWith != nil {
		return c.FailWith
	}
	to, err := ValidateAddress(message.To)
	if err != nil {
		return err
	}
	if err := validateHeaderValue(message.Subject); err != nil {
		return err
	}
	message.To = to

	c.mu.Lock()
	defer c.mu.Unlock()
	c.messages = append(c.messages, message)
	return nil
}

func (*Capture) Transport() string { return "CAPTURE" }

func (c *Capture) Messages() []Message {
	c.mu.Lock()
	defer c.mu.Unlock()
	return append([]Message(nil), c.messages...)
}

func (c *Capture) Last() (Message, bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if len(c.messages) == 0 {
		return Message{}, false
	}
	return c.messages[len(c.messages)-1], true
}

func (c *Capture) Reset() {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.messages = nil
}

// ValidateAddress returns the bare address when value is a single, plain
// RFC 5322 mailbox. Display names, lists, control characters and anything that
// could break out of a header are rejected.
func ValidateAddress(value string) (string, error) {
	value = strings.TrimSpace(value)
	if value == "" || len(value) > 254 {
		return "", fmt.Errorf("%w: address length", ErrInvalidMessage)
	}
	if err := validateHeaderValue(value); err != nil {
		return "", err
	}
	parsed, err := mail.ParseAddress(value)
	if err != nil || parsed.Name != "" || parsed.Address != value {
		return "", fmt.Errorf("%w: address", ErrInvalidMessage)
	}
	at := strings.LastIndex(parsed.Address, "@")
	if at < 1 || at == len(parsed.Address)-1 || !strings.Contains(parsed.Address[at+1:], ".") {
		return "", fmt.Errorf("%w: address", ErrInvalidMessage)
	}
	return parsed.Address, nil
}

// validateHeaderValue is the header-injection guard: no CR, LF, NUL or other
// control characters may reach a header.
func validateHeaderValue(value string) error {
	for _, r := range value {
		if r < 0x20 || r == 0x7f {
			return fmt.Errorf("%w: control character in header value", ErrInvalidMessage)
		}
	}
	return nil
}
