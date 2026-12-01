package portalsession

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func stub(status int, body string, seen *http.Request) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if seen != nil {
			*seen = *r
		}
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(status)
		_, _ = w.Write([]byte(body))
	})
}

func TestPassThrough(t *testing.T) {
	var seen http.Request
	h := Middleware(true, stub(200, `{"ok":true}`, &seen))
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest("GET", "/api/v1/health", nil))
	if rec.Code != 200 || seen.URL.Path != "/api/v1/health" {
		t.Fatalf("unrelated paths must pass through: %d %s", rec.Code, seen.URL.Path)
	}
}

func TestLoginMovesTokenToCookie(t *testing.T) {
	var seen http.Request
	h := Middleware(true, stub(200, `{"membership":{"id":"m1"},"session":{"session_token":"tok en/1","expires_at":"x"}}`, &seen))
	req := httptest.NewRequest("POST", "/portal-session/admin-access/login", strings.NewReader(`{}`))
	req.Header.Set("Cookie", "evil=1")
	req.Header.Set("X-Prac2FA-Admin-Key", "root")
	req.Header.Set(CSRFHeader, "1")
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)

	if seen.URL.Path != "/api/v1/admin-access/login" {
		t.Fatalf("path = %s", seen.URL.Path)
	}
	if seen.Header.Get("Cookie") != "" || seen.Header.Get("X-Prac2FA-Admin-Key") != "" {
		t.Fatal("cookie / admin key must not be forwarded")
	}
	if strings.Contains(rec.Body.String(), "tok") {
		t.Fatalf("session token leaked in body: %s", rec.Body.String())
	}
	var payload map[string]any
	if err := json.Unmarshal(rec.Body.Bytes(), &payload); err != nil || payload["membership"] == nil {
		t.Fatalf("body not preserved: %s", rec.Body.String())
	}
	cookie := rec.Header().Get("Set-Cookie")
	for _, want := range []string{"__Host-prac2fa_admin=tok%20en%2F1", "Path=/", "HttpOnly", "SameSite=Lax", "Max-Age=28800", "Secure"} {
		if !strings.Contains(cookie, want) {
			t.Fatalf("cookie %q missing %q", cookie, want)
		}
	}
}

func TestAcceptDevelopmentCookieAndFailureNoCookie(t *testing.T) {
	h := Middleware(false, stub(200, `{"session":{"session_token":"abc"}}`, nil))
	rec := httptest.NewRecorder()
	areq := httptest.NewRequest("POST", "/portal-session/admin-access/invitations/i1/accept", strings.NewReader(`{}`))
	areq.Header.Set(CSRFHeader, "1")
	h.ServeHTTP(rec, areq)
	cookie := rec.Header().Get("Set-Cookie")
	if !strings.HasPrefix(cookie, "prac2fa_admin=abc;") || strings.Contains(cookie, "Secure") {
		t.Fatalf("dev cookie = %q", cookie)
	}

	h = Middleware(true, stub(401, `{"error":{"message":"nope"}}`, nil))
	rec = httptest.NewRecorder()
	lreq := httptest.NewRequest("POST", "/portal-session/admin-access/login", strings.NewReader(`{}`))
	lreq.Header.Set(CSRFHeader, "1")
	h.ServeHTTP(rec, lreq)
	if rec.Code != 401 || rec.Header().Get("Set-Cookie") != "" || !strings.Contains(rec.Body.String(), "nope") {
		t.Fatalf("failure must pass through without a cookie: %d %s", rec.Code, rec.Body.String())
	}
}

func TestAdminAccessRejectsOtherMethods(t *testing.T) {
	h := Middleware(true, stub(200, `{}`, nil))
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest("DELETE", "/portal-session/admin-access/login", nil))
	if rec.Code != http.StatusMethodNotAllowed {
		t.Fatalf("code = %d", rec.Code)
	}
}

func TestDelegatedRequiresCookieAndSetsAuthorization(t *testing.T) {
	var seen http.Request
	h := Middleware(true, stub(200, `{"items":[]}`, &seen))

	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest("GET", "/portal-session/delegated/rbac/me", nil))
	if rec.Code != 401 {
		t.Fatalf("missing cookie must be 401, got %d", rec.Code)
	}

	req := httptest.NewRequest("POST", "/portal-session/delegated/tenants?x=1", strings.NewReader(`{}`))
	req.Header.Set("Cookie", "a=b; __Host-prac2fa_admin=tok%2F1")
	req.Header.Set("Authorization", "Admin attacker")
	req.Header.Set("X-Prac2FA-Admin-Key", "root")
	req.Header.Set("X-Prac2FA-Approval-ID", "ap1")
	req.Header.Set(CSRFHeader, "1")
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	if seen.URL.Path != "/api/v1/admin/tenants" || seen.URL.RawQuery != "x=1" {
		t.Fatalf("url = %s", seen.URL.String())
	}
	if seen.Header.Get("Authorization") != "Admin tok/1" {
		t.Fatalf("authorization = %q", seen.Header.Get("Authorization"))
	}
	if seen.Header.Get("X-Prac2FA-Admin-Key") != "" || seen.Header.Get("Cookie") != "" {
		t.Fatal("admin key and cookie must be stripped")
	}
	if seen.Header.Get("X-Prac2FA-Approval-ID") != "ap1" {
		t.Fatal("approval id must be forwarded")
	}
}

func TestDelegatedLogoutClearsCookie(t *testing.T) {
	h := Middleware(true, stub(200, `{"revoked":true}`, nil))
	req := httptest.NewRequest("POST", "/portal-session/delegated/rbac/me/logout", nil)
	req.Header.Set("Cookie", "__Host-prac2fa_admin=tok")
	req.Header.Set(CSRFHeader, "1")
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	cookie := rec.Header().Get("Set-Cookie")
	if !strings.Contains(cookie, "__Host-prac2fa_admin=;") || !strings.Contains(cookie, "Max-Age=0") {
		t.Fatalf("cookie = %q", cookie)
	}
}
