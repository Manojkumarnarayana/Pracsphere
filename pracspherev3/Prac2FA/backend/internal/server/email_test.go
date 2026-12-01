package server

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/pracsphere/prac2fa/internal/config"
	emailfactor "github.com/pracsphere/prac2fa/internal/factors/email"
)

func TestEmailOTPKeyResolution(t *testing.T) {
	explicit := strings.Repeat("e", 40)
	key, err := emailOTPKey(config.Config{EmailOTPKey: explicit, Environment: "production"})
	if err != nil || string(key) != explicit {
		t.Fatalf("explicit key not used: %v", err)
	}

	if _, err := emailOTPKey(config.Config{EmailOTPKey: "short"}); err == nil {
		t.Fatal("a short explicit key must be refused")
	}

	derivedA, err := emailOTPKey(config.Config{TOTPEncryptionKey: "totp-key-a", Environment: "production"})
	if err != nil || len(derivedA) != 32 {
		t.Fatalf("derivation failed: %v", err)
	}
	derivedB, _ := emailOTPKey(config.Config{TOTPEncryptionKey: "totp-key-b", Environment: "production"})
	if bytes.Equal(derivedA, derivedB) {
		t.Fatal("different master keys must derive different OTP keys")
	}
	if bytes.Equal(derivedA, []byte("totp-key-a")) {
		t.Fatal("the OTP key must not equal the TOTP key")
	}

	if _, err := emailOTPKey(config.Config{Environment: "production"}); err == nil {
		t.Fatal("production without any key must fail")
	}
	if key, err := emailOTPKey(config.Config{Environment: "development"}); err != nil || len(key) != 32 {
		t.Fatalf("development must fall back to an ephemeral key: %v", err)
	}
}

func TestWriteEmailErrorMapping(t *testing.T) {
	cases := []struct {
		err    error
		status int
	}{
		{emailfactor.ErrInvalidCode, http.StatusUnauthorized},
		{fmt.Errorf("wrapped: %w", emailfactor.ErrInvalidCode), http.StatusUnauthorized},
		{emailfactor.ErrInvalidEmail, http.StatusBadRequest},
		{emailfactor.ErrNotFound, http.StatusNotFound},
		{emailfactor.ErrEnrollmentExpired, http.StatusGone},
		{emailfactor.ErrInvalidState, http.StatusConflict},
		{emailfactor.ErrFactorMismatch, http.StatusConflict},
		{fmt.Errorf("%w: smtp auth failed", emailfactor.ErrDeliveryFailed), http.StatusBadGateway},
		{errors.New("database exploded"), http.StatusInternalServerError},
	}
	for _, tc := range cases {
		recorder := httptest.NewRecorder()
		if !writeEmailError(recorder, tc.err) {
			t.Fatalf("%v must be handled", tc.err)
		}
		if recorder.Code != tc.status {
			t.Fatalf("%v -> %d, want %d", tc.err, recorder.Code, tc.status)
		}
		// Internal detail and SMTP error text must not reach the client.
		if strings.Contains(recorder.Body.String(), "exploded") || strings.Contains(recorder.Body.String(), "smtp auth") {
			t.Fatalf("response leaks internal detail: %s", recorder.Body.String())
		}
	}

	if writeEmailError(httptest.NewRecorder(), nil) {
		t.Fatal("nil must not be handled")
	}
}

func TestWriteEmailErrorCooldownSetsRetryAfter(t *testing.T) {
	recorder := httptest.NewRecorder()
	writeEmailError(recorder, &emailfactor.CooldownError{RetryAfter: 12 * time.Second})

	if recorder.Code != http.StatusTooManyRequests {
		t.Fatalf("status = %d", recorder.Code)
	}
	if recorder.Header().Get("Retry-After") != "12" {
		t.Fatalf("Retry-After = %q", recorder.Header().Get("Retry-After"))
	}
	var body struct {
		Error struct {
			RetryAfter int `json:"retry_after_seconds"`
		} `json:"error"`
	}
	if err := json.Unmarshal(recorder.Body.Bytes(), &body); err != nil || body.Error.RetryAfter != 12 {
		t.Fatalf("body = %s (%v)", recorder.Body.String(), err)
	}
}
