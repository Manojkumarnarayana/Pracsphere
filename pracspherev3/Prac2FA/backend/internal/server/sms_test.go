package server

import (
	"fmt"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/pracsphere/prac2fa/internal/config"
	smsfactor "github.com/pracsphere/prac2fa/internal/factors/sms"
	"github.com/pracsphere/prac2fa/internal/sms"
)

func TestWriteSMSErrorMapping(t *testing.T) {
	cases := []struct {
		err    error
		status int
	}{
		{smsfactor.ErrInvalidCode, http.StatusUnauthorized},
		{fmt.Errorf("wrapped: %w", smsfactor.ErrInvalidCode), http.StatusUnauthorized},
		{smsfactor.ErrInvalidMobile, http.StatusBadRequest},
		{smsfactor.ErrNotFound, http.StatusNotFound},
		{smsfactor.ErrEnrollmentExpired, http.StatusGone},
		{smsfactor.ErrInvalidState, http.StatusConflict},
		{smsfactor.ErrNoLiveCode, http.StatusConflict},
		{smsfactor.ErrFactorMismatch, http.StatusConflict},
		{fmt.Errorf("%w: down", smsfactor.ErrDeliveryFailed), http.StatusBadGateway},
		{&smsfactor.CooldownError{RetryAfter: 12 * time.Second}, http.StatusTooManyRequests},
		{fmt.Errorf("boom"), http.StatusInternalServerError},
	}
	for _, tc := range cases {
		rec := httptest.NewRecorder()
		if !writeSMSError(rec, tc.err) {
			t.Fatalf("%v not handled", tc.err)
		}
		if rec.Code != tc.status {
			t.Fatalf("%v -> %d, want %d", tc.err, rec.Code, tc.status)
		}
	}
	if writeSMSError(httptest.NewRecorder(), nil) {
		t.Fatal("nil must not be handled")
	}
}

func TestNewSMSGatewayFromConfig(t *testing.T) {
	g, err := newSMSGateway(config.Config{Environment: "development"})
	if err != nil || g.Transport() != sms.TransportLog {
		t.Fatalf("dev default: %v %v", g, err)
	}
	g, err = newSMSGateway(config.Config{
		Environment: "production", MSG91AuthKey: "k", MSG91TemplateID: "t", MSG91OTPLength: 6, MSG91OTPExpiry: 5,
	})
	if err != nil || g.Transport() != sms.TransportMSG91 || g.CodeTTL() != 5*time.Minute {
		t.Fatalf("MSG91: %v %v", g, err)
	}
	if _, err := newSMSGateway(config.Config{Environment: "production", SMSTransport: "LOG"}); err == nil {
		t.Fatal("LOG must be refused in production")
	}
}
