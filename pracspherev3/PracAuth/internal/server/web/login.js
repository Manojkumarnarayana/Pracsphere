// Show/hide toggle for every password field (CSP-safe: built in the DOM, no inline script or style).
(function () {
  var NS = "http://www.w3.org/2000/svg";
  var icon = function (open) {
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("width", "18"); svg.setAttribute("height", "18");
    svg.setAttribute("aria-hidden", "true"); svg.setAttribute("focusable", "false");
    var paths = ["M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z", "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z"];
    if (!open) paths.push("M3 3l18 18");
    paths.forEach(function (d) {
      var p = document.createElementNS(NS, "path");
      p.setAttribute("d", d); p.setAttribute("fill", "none"); p.setAttribute("stroke", "currentColor");
      p.setAttribute("stroke-width", "2"); p.setAttribute("stroke-linecap", "round"); p.setAttribute("stroke-linejoin", "round");
      svg.appendChild(p);
    });
    return svg;
  };
  var inputs = document.querySelectorAll('input[type="password"]');
  Array.prototype.forEach.call(inputs, function (input) {
    var wrap = document.createElement("div");
    wrap.className = "pw-wrap";
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);
    var btn = document.createElement("button");
    btn.type = "button"; btn.className = "pw-toggle";
    var set = function (visible) {
      input.type = visible ? "text" : "password";
      btn.setAttribute("aria-label", visible ? "Hide password" : "Show password");
      btn.setAttribute("aria-pressed", visible ? "true" : "false");
      btn.title = visible ? "Hide password" : "Show password";
      while (btn.firstChild) btn.removeChild(btn.firstChild);
      btn.appendChild(icon(!visible));
    };
    set(false);
    btn.addEventListener("mousedown", function (e) { e.preventDefault(); }); // keep focus and caret in the field
    btn.addEventListener("click", function () { set(input.type === "password"); input.focus(); });
    wrap.appendChild(btn);
    var form = input.form;
    if (form) form.addEventListener("submit", function () { set(false); }); // never submit/leave it in clear text
  });
})();

(function () {
  var $ = function (id) { return document.getElementById(id); };
  var params = new URLSearchParams(location.search);
  var returnTo = params.get("return_to") || "";
  var show = function (id) {
    ["signin", "forgotbox", "signedin", "finishing"].forEach(function (s) { $(s).hidden = s !== id; });
  };
  var post = function (path, body) {
    return fetch(path, { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { status: r.status, body: j }; }); });
  };
  var explain = function (res) {
    if (res.status === 401) return "E-mail or password is incorrect.";
    if (res.status === 429) return "Too many attempts. Wait a minute and try again.";
    if (res.status === 503) return "Sign-in is temporarily unavailable. Try again shortly.";
    return (res.body && res.body.message) || "Sign-in failed. Try again.";
  };
  if (returnTo) {
    try { $("dest").textContent = "Continue to " + new URL(returnTo).hostname; } catch (e) { /* server already validated */ }
  }

  // Second-factor hand-back: /login/finish#ticket=...
  if (location.pathname === "/login/finish") {
    var ticket = new URLSearchParams(location.hash.slice(1)).get("ticket") || "";
    history.replaceState(null, "", location.pathname + location.search);
    show("finishing");
    if (!ticket) { $("finmsg").textContent = "This sign-in link is incomplete. Start again."; return; }
    post("/v1/hosted/finish", { ticket: ticket, return_to: returnTo }).then(function (res) {
      if (res.status === 200 && res.body.redirect) { location.replace(res.body.redirect); return; }
      $("finmsg").textContent = "Two-factor sign-in expired or failed. Start again.";
    }).catch(function () { $("finmsg").textContent = "Sign-in is unreachable. Try again."; });
    return;
  }

  // Already signed in on this browser and no app to go back to: show who.
  if (!returnTo) {
    fetch("/v1/hosted/session", { credentials: "same-origin" }).then(function (r) { return r.json(); }).then(function (j) {
      if (j.signed_in) { $("who").textContent = (j.display_name ? j.display_name + " - " : "") + j.email; show("signedin"); }
    }).catch(function () {});
  }

  $("f").addEventListener("submit", function (e) {
    e.preventDefault();
    var email = $("email").value.trim(), pw = $("pw").value;
    if (!email || !pw) { $("msg").textContent = "Enter your e-mail (or user name) and password."; return; }
    var btn = $("f").querySelector("button");
    btn.disabled = true; $("msg").textContent = "Signing in...";
    post("/v1/hosted/login", { email: email, password: pw, return_to: returnTo }).then(function (res) {
      if ((res.status === 200 || res.status === 202) && res.body.redirect) {
        if (res.body.redirect === "/login") { location.replace("/login"); return; }
        location.assign(res.body.redirect); return;
      }
      btn.disabled = false; $("msg").textContent = explain(res);
    }).catch(function () { btn.disabled = false; $("msg").textContent = "Sign-in is unreachable. Try again."; });
  });

  $("forgot").addEventListener("click", function (e) { e.preventDefault(); $("femail").value = $("email").value.indexOf("@") > 0 ? $("email").value : ""; show("forgotbox"); });
  $("back").addEventListener("click", function (e) { e.preventDefault(); show("signin"); });
  $("ff").addEventListener("submit", function (e) {
    e.preventDefault();
    var email = $("femail").value.trim();
    if (email.indexOf("@") < 1) { $("fmsg").textContent = "Enter your e-mail address."; return; }
    post("/v1/hosted/forgot", { email: email }).then(function (res) {
      $("fmsg").textContent = res.status === 429 ? "Too many requests. Try again later." :
        "If an account exists for that address, a reset link is on its way.";
    }).catch(function () { $("fmsg").textContent = "Sign-in is unreachable. Try again."; });
  });
})();
