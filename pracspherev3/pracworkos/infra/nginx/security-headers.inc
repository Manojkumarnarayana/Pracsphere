# Response headers shared by every PracWorkOS location (nginx add_header is not inherited once a
# location sets its own, so each location includes this file).
# No Content-Security-Policy on purpose: the antd/Vite build uses inline styles; add one only after testing.
add_header X-Content-Type-Options "nosniff" always;
add_header X-Frame-Options "SAMEORIGIN" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
