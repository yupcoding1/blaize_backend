# API Testing Guide (using curl)

This guide provides practical, step-by-step curl commands to test every API endpoint in the Django + Supabase backend. Use these commands against a local server running with `python manage.py runserver`. curl is useful because it shows full request/response headers and lets you persist cookies to verify session-based auth.

---

## Prerequisites

- API running locally: `python manage.py runserver`  
- curl installed (Linux/macOS: preinstalled; Windows: use Git Bash or WSL)  
- A terminal where you can save and reuse a cookie file (`cookie.txt`)

---

## Useful curl flags

- `-X POST` : specify HTTP method  
- `-H "Content-Type: application/json"` : set JSON request header  
- `-d '{...}'` : request body data (JSON)  
- `-c cookie.txt` : save cookies from response to file  
- `-b cookie.txt` : send cookies from file with request  
- `-v` : verbose mode (shows request/response headers)

---

## Global notes and tips

- Use `rm -f cookie.txt` at the start of a test run to clear previous sessions.  
- When a command uses `-c cookie.txt` it writes or overwrites cookies; `-b cookie.txt` reads them.  
- Expect JSON responses; error details may be returned in `{"detail": "..."}`
- Replace `testuser@example.com` and `StrongPassword123` with your test credentials as needed.  
- If OTP flows are enabled, check your email or Supabase logs for the one-time code.

---

## Test 1 — Sign Up a New User (creates session)

Deletes any old cookie file, signs up a user, and saves the session cookie.

```bash
rm -f cookie.txt

echo "--- 1. Signing up new user ---"
curl -X POST http://127.0.0.1:8000/auth/signup-email-password/ \
  -H "Content-Type: application/json" \
  -c cookie.txt \
  -d '{
        "email": "testuser@example.com",
        "password": "StrongPassword123"
      }'
```

Expected: JSON confirming login (e.g., `{"message":"Login successful", ...}`) and a `cookie.txt` file with session cookies.

---

## Test 2 — Access Protected Profile (SUCCESS)

Uses saved session cookie to access `/auth/profile/`.

```bash
echo "\n\n--- 2. Accessing protected profile (SUCCESS) ---"
curl -X GET http://127.0.0.1:8000/auth/profile/ \
  -b cookie.txt
```

Expected: JSON with user email and profile data.

---

## Test 3 — Edit Profile (SUCCESS)

PATCH to `/auth/edit-profile/` to update `full_name`.

```bash
echo "\n\n--- 3. Editing protected profile (SUCCESS) ---"
curl -X PATCH http://127.0.0.1:8000/auth/edit-profile/ \
  -H "Content-Type: application/json" \
  -b cookie.txt \
  -d '{
        "full_name": "Test User Name"
      }'
```

Expected: `{"message":"Profile updated successfully.","profile":{"full_name":"Test User Name", ...}}`

---

## Test 4 — Log Out

POST to `/auth/logout/` to clear the session. Overwrite cookie file to capture cleared cookie.

```bash
echo "\n\n--- 4. Logging out ---"
curl -X POST http://127.0.0.1:8000/auth/logout/ \
  -b cookie.txt \
  -c cookie.txt
```

Expected: `{"message":"Logout successful."}` and `cookie.txt` updated (session expired/cleared).

---

## Test 5 — Access Protected Profile (FAILURE)

After logout, a request to a protected endpoint should fail.

```bash
echo "\n\n--- 5. Accessing protected profile (FAILURE) ---"
curl -X GET http://127.0.0.1:8000/auth/profile/ \
  -b cookie.txt
```

Expected: 401-style response, e.g., `{"detail":"Authentication credentials were not provided."}`

---

## Test 6 — Log In (Existing User)

Log in using email + password to get a fresh session cookie.

```bash
echo "\n\n--- 6. Logging in as existing user ---"
curl -X POST http://127.0.0.1:8000/auth/login-email-password/ \
  -H "Content-Type: application/json" \
  -c cookie.txt \
  -d '{
        "email": "testuser@example.com",
        "password": "StrongPassword123"
      }'
```

Expected: `{"message":"Login successful", ...}` and `cookie.txt` updated with a valid session.

---

## Test 7 — Verify New Session

Confirm login by fetching profile again.

```bash
echo "\n\n--- 7. Verifying new session ---"
curl -X GET http://127.0.0.1:8000/auth/profile/ \
  -b cookie.txt
```

Expected: JSON profile data for `testuser@example.com`.

---

## OTP Flow — Email

If your API supports email OTP login, run these steps.

### Step 1 — Send OTP

```bash
echo "\n\n--- Testing Email OTP (Step 1: Send) ---"
curl -X POST http://127.0.0.1:8000/auth/login-email-otp/ \
  -H "Content-Type: application/json" \
  -d '{ "email": "testuser@example.com" }'
```

Expected: `{"message":"OTP sent to email."}` — check email or Supabase Auth logs for the code.

### Step 2 — Verify OTP and save session

Replace `123456` with the OTP you received.

```bash
echo "\n\n--- Testing Email OTP (Step 2: Verify) ---"
curl -X POST http://127.0.0.1:8000/auth/login-email-otp/ \
  -H "Content-Type: application/json" \
  -c cookie.txt \
  -d '{
        "email": "testuser@example.com",
        "otp": "123456"
      }'
```

Expected: `{"message":"Login successful", ...}` and `cookie.txt` with session cookie.

---

## Troubleshooting

- 401 responses: verify `cookie.txt` exists and contains session cookies; ensure server time and session expiry match expectations.  
- 400 responses: check request JSON shape and required fields.  
- OTP not received: check Supabase Auth delivery method (email provider) and Supabase logs.  
- Verbose debugging: add `-v` to curl commands to see headers and raw responses.

---

