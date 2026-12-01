// Package portalsession is the server-side session bridge of the Prac2FA web portal.
//
// The portal frontend is a static Vite single-page app, so it cannot hold an HttpOnly cookie
// or inject credentials itself. Two flows that used to be Next.js route handlers
// (web/src/app/api/admin-access and web/src/app/api/delegated) live here instead, because they
// handle administrator session credentials:
//
//	GET|POST /portal-session/admin-access/{path}
//	    forwarded to /api/v1/admin-access/{path}; on a successful login or invitation accept the
//	    session token is removed from the JSON body and set as an HttpOnly cookie, so browser
//	    JavaScript never sees it.
//	ANY /portal-session/delegated/{path}
//	    reads that cookie and forwards to /api/v1/admin/{path} as "Authorization: Admin <token>";
//	    rbac/me/logout also clears the cookie, and so does any 401 (expired or revoked session).
//
// The portal nginx maps EVERY /api/admin/* request to /portal-session/delegated/*. There is no root admin key in the
// portal any more: an administrator must hold a delegated session (invitation + approved MFA challenge, see
// docs/delegated-admin-rbac.md), the Go API validates it on every call and enforces role and scope. Requests without a
// valid session never reach an admin handler. State-changing requests must also carry the custom header
// "X-Prac2FA-Portal: 1" (CSRFHeader): a cross-site page cannot set it without a CORS preflight, which the API never
// grants, so the cookie alone cannot be used to forge admin writes.
//
// The middleware rewrites the request path and hands it to the normal router, so the usual
// middleware chain (request id, metrics, hardening, rate limits, admin RBAC) still applies.
package portalsession

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/url"
	"strconv"
	"strings"
)

const (
	adminAccessPrefix = "/portal-session/admin-access/"
	delegatedPrefix   = "/portal-session/delegated/"
	cookieMaxAge      = 28800 // 8 hours, same as the Next.js route handler it replaces

	// CSRFHeader must be present (any non-empty value) on POST/PUT/PATCH/DELETE through this bridge.
	CSRFHeader = "X-Prac2FA-Portal"
)

// csrfOK reports whether a request is allowed to change state: safe methods always, others need CSRFHeader.
func csrfOK(r *http.Request) bool {
	switch r.Method {
	case http.MethodGet, http.MethodHead, http.MethodOptions:
		return true
	}
	return strings.TrimSpace(r.Header.Get(CSRFHeader)) != ""
}

// CookieName is the administrator session cookie. In production it carries the __Host- prefix
// (which requires Secure and Path=/), matching the previous Next.js behaviour.
func CookieName(production bool) string {
	if production {
		return "__Host-prac2fa_admin"
	}
	return "prac2fa_admin"
}

// Middleware wraps next (the API router). Requests outside /portal-session/ pass through untouched.
func Middleware(production bool, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch {
		case strings.HasPrefix(r.URL.Path, adminAccessPrefix):
			adminAccess(production, next, w, r)
		case strings.HasPrefix(r.URL.Path, delegatedPrefix):
			delegated(production, next, w, r)
		default:
			next.ServeHTTP(w, r)
		}
	})
}

func writeJSONError(w http.ResponseWriter, status int, message string) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(map[string]any{"error": map[string]any{"message": message}})
}

// capture buffers a downstream response so it can be rewritten.
type capture struct {
	header http.Header
	status int
	body   bytes.Buffer
}

func newCapture() *capture {
	return &capture{header: http.Header{}, status: http.StatusOK}
}

func (c *capture) Header() http.Header         { return c.header }
func (c *capture) WriteHeader(status int)      { c.status = status }
func (c *capture) Write(p []byte) (int, error) { return c.body.Write(p) }

func (c *capture) flush(w http.ResponseWriter, body []byte) {
	for name, values := range c.header {
		if name == "Content-Length" {
			continue
		}
		for _, v := range values {
			w.Header().Add(name, v)
		}
	}
	w.WriteHeader(c.status)
	_, _ = w.Write(body)
}

func rewritePath(r *http.Request, apiPath string) *http.Request {
	out := r.Clone(r.Context())
	u := *r.URL
	u.Path = apiPath
	u.RawPath = ""
	out.URL = &u
	out.RequestURI = u.RequestURI()
	return out
}

func encodeCookieValue(v string) string {
	return strings.ReplaceAll(url.QueryEscape(v), "+", "%20")
}

func cookieHeader(production bool, value string, maxAge int) string {
	secure := ""
	if production {
		secure = "; Secure"
	}
	return CookieName(production) + "=" + value + "; Path=/; HttpOnly; SameSite=Lax; Max-Age=" +
		strconv.Itoa(maxAge) + secure
}

func adminAccess(production bool, next http.Handler, w http.ResponseWriter, r *http.Request) {
	rest := strings.TrimPrefix(r.URL.Path, adminAccessPrefix)
	if r.Method != http.MethodGet && r.Method != http.MethodPost {
		writeJSONError(w, http.StatusMethodNotAllowed, "method not allowed")
		return
	}
	if !csrfOK(r) {
		writeJSONError(w, http.StatusForbidden, "missing "+CSRFHeader+" header")
		return
	}
	in := rewritePath(r, "/api/v1/admin-access/"+rest)
	// Browser cookies and admin keys never reach the API through this bridge.
	in.Header.Del("Cookie")
	in.Header.Del("X-Prac2FA-Admin-Key")

	rec := newCapture()
	next.ServeHTTP(rec, in)

	var payload any
	raw := bytes.TrimSpace(rec.body.Bytes())
	if len(raw) > 0 {
		if err := json.Unmarshal(raw, &payload); err != nil {
			payload = rec.body.String()
		}
	}

	last := rest[strings.LastIndex(rest, "/")+1:]
	ok := rec.status >= 200 && rec.status < 300
	if ok && (last == "accept" || rest == "login") {
		if obj, isObj := payload.(map[string]any); isObj {
			if session, isSess := obj["session"].(map[string]any); isSess {
				if token, isStr := session["session_token"].(string); isStr && token != "" {
					delete(session, "session_token")
					rec.header.Add("Set-Cookie", cookieHeader(production, encodeCookieValue(token), cookieMaxAge))
				}
			}
		}
	}
	out, _ := json.Marshal(payload)
	rec.header.Set("Content-Type", "application/json")
	rec.flush(w, out)
}

func readCookie(r *http.Request, name string) string {
	for _, part := range strings.Split(r.Header.Get("Cookie"), ";") {
		k, v, found := strings.Cut(strings.TrimSpace(part), "=")
		if found && k == name {
			if dec, err := url.PathUnescape(v); err == nil {
				return dec
			}
			return v
		}
	}
	return ""
}

func delegated(production bool, next http.Handler, w http.ResponseWriter, r *http.Request) {
	token := readCookie(r, CookieName(production))
	if token == "" {
		writeJSONError(w, http.StatusUnauthorized, "delegated administrator session required")
		return
	}
	if !csrfOK(r) {
		writeJSONError(w, http.StatusForbidden, "missing "+CSRFHeader+" header")
		return
	}
	rest := strings.TrimPrefix(r.URL.Path, delegatedPrefix)
	in := rewritePath(r, "/api/v1/admin/"+rest)
	// The cookie becomes the Authorization header; nothing else the browser sent (admin key,
	// another Authorization value) can override it.
	in.Header.Del("Cookie")
	in.Header.Del("X-Prac2FA-Admin-Key")
	in.Header.Del(CSRFHeader)
	in.Header.Set("Authorization", "Admin "+token)

	rec := newCapture()
	next.ServeHTTP(rec, in)
	if rest == "rbac/me/logout" || rec.status == http.StatusUnauthorized {
		rec.header.Add("Set-Cookie", cookieHeader(production, "", 0))
	}
	rec.flush(w, rec.body.Bytes())
}
