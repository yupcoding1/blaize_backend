# API Documentation

This document provides a formal, technical specification for the Django + Supabase backend API.

---

## Base URLs

- **Local:** `http://127.0.0.1:8000/`  
- **Production:** `http://<YOUR_VM_STATIC_IP>/`

---

## Authentication (overview)

- Authentication is session-based.  
- Successful requests to any `/auth/login-*` or `/auth/signup-*` endpoint return a `Set-Cookie` header containing `sessionid`.  
- The `sessionid` cookie is HttpOnly and represents a Django session that expires after **24 hours**.  
- All protected endpoints require the `sessionid` cookie to be included in requests (browsers and most HTTP clients send this automatically).  
- Missing, invalid, or expired cookies result in `401 Unauthorized`.

---

## Authentication Endpoints

All authentication endpoints are under the `/auth/` prefix.

### Sign Up (Email + Password)

- **Endpoint:** `POST /auth/signup-email-password/`  
- **Request Body (application/json):**

  | Field    | Type   | Required | Description                         |
  |----------|--------|----------|-------------------------------------|
  | email    | string | Yes      | Valid, unique email address         |
  | password | string | Yes      | Password (meet Supabase rules; 6+ chars recommended) |

- **Success (200 OK):**  
  - Response headers include `Set-Cookie: sessionid=...;`  
  - Body:
    ```json
    {
      "message": "Login successful",
      "user_id": "a-uuid-user-id",
      "email": "user@example.com",
      "session_expires_in": 86400
    }
    ```

- **Error (400 Bad Request):**
  ```json
  {
    "detail": "AuthApiError: User already registered"
  }
  ```

---

### Log In (Email + Password)

- **Endpoint:** `POST /auth/login-email-password/`  
- **Request Body (application/json):**

  | Field    | Type   | Required | Description            |
  |----------|--------|----------|------------------------|
  | email    | string | Yes      | Registered email       |
  | password | string | Yes      | User password          |

- **Success (200 OK):**  
  - Same shape as Sign Up; sets `sessionid` cookie.

- **Error (401 Unauthorized):**
  ```json
  {
    "detail": "Invalid credentials or service error."
  }
  ```

---

### Log In (Email + OTP)

A two-step, passwordless flow.

- **Step 1 — Send OTP**  
  - **Endpoint:** `POST /auth/login-email-otp/`  
  - **Request Body:** `{ "email": "user@example.com" }`  
  - **Success (200 OK):**
    ```json
    { "message": "OTP sent to email." }
    ```
  - Check email or Supabase Auth logs to retrieve OTP.

- **Step 2 — Verify OTP**  
  - **Endpoint:** `POST /auth/login-email-otp/`  
  - **Request Body:**
    ```json
    {
      "email": "user@example.com",
      "otp": "123456"
    }
    ```
  - **Success (200 OK):** Sets `sessionid` cookie; response same as Sign Up.  
  - **Error (401 Unauthorized):**
    ```json
    { "detail": "Invalid OTP or service error." }
    ```

---

### Log In (Phone + OTP)

Two-step flow for phone-based, passwordless login (requires Supabase phone provider).

- **Step 1 — Send OTP**  
  - **Endpoint:** `POST /auth/login-phone-otp/`  
  - **Request Body:** `{ "phone": "+11234567890" }`  
  - **Success (200 OK):**
    ```json
    { "message": "OTP sent to phone." }
    ```

- **Step 2 — Verify OTP**  
  - **Endpoint:** `POST /auth/login-phone-otp/`  
  - **Request Body:**
    ```json
    {
      "phone": "+11234567890",
      "otp": "123456"
    }
    ```
  - **Success (200 OK):** Sets `sessionid` cookie; response same as Sign Up.

---

### Log In (Google Sign-In)

OAuth integration typically handled by frontend + Supabase.

- **Step 1 — Get Google Redirect URL**  
  - **Endpoint:** `GET /auth/login-google-init/`  
  - **Success (200 OK):**
    ```json
    {
      "redirect_url": "https://<your-project-ref>.supabase.co/auth/v1/authorize?provider=google&..."
    }
    ```
  - Frontend should redirect the user to `redirect_url`.

- **Step 2 — Handle OAuth Callback**  
  - After Google signs the user in, the frontend captures the `access_token` from the URL fragment and posts it to your backend to create the Django session.  
  - Note: example implementation exists in `core_auth/views.py` (OAuthCallbackView). In production, prefer frontend handling with a secure backend callback endpoint that establishes the Django session.

---

### Log Out

- **Endpoint:** `POST /auth/logout/`  
- **Authentication:** Required (must send `sessionid` cookie).  
- **Success (200 OK):**  
  - Server clears the cookie via `Set-Cookie: sessionid=...; expires=...;`  
  - Body:
    ```json
    { "message": "Logout successful." }
    ```

---

## Protected User Endpoints

These endpoints require a valid, non-expired (24-hour) `sessionid` cookie.

### Get User Profile

- **Endpoint:** `GET /auth/profile/`  
- **Authentication:** Required.  
- **Success (200 OK):**
  ```json
  {
    "email": "user@example.com",
    "profile": {
      "id": "a-uuid-user-id",
      "username": "user",
      "email": "user@example.com",
      "full_name": null,
      "avatar_url": null,
      "updated_at": "2025-11-01T05:45:00.123Z"
    }
  }
  ```
- **Error (401 Unauthorized):**
  ```json
  { "detail": "Authentication credentials were not provided." }
  ```
  - Or: `{ "detail": "Session expired. Please log in again." }` if the 24-hour limit is exceeded.

---

### Edit User Profile

- **Endpoint:** `PATCH /auth/edit-profile/`  
- **Authentication:** Required.  
- **Request Body (application/json):** Send only the fields you want to update.

  | Field      | Type   | Required | Description                 |
  |------------|--------|----------|-----------------------------|
  | username   | string | No       | New unique username         |
  | full_name  | string | No       | User's full name            |
  | avatar_url | string | No       | URL to avatar image         |

- **Example Request Body:**
  ```json
  {
    "username": "new_username",
    "full_name": "New Full Name"
  }
  ```

- **Success (200 OK):**
  ```json
  {
    "message": "Profile updated successfully.",
    "profile": {
      "id": "a-uuid-user-id",
      "username": "new_username",
      "email": "user@example.com",
      "full_name": "New Full Name",
      "avatar_url": null,
      "updated_at": "2025-11-01T05:50:00.456Z"
    }
  }
  ```

- **Error (401 Unauthorized):**
  ```json
  { "detail": "Authentication credentials were not provided." }
  ```

---

## Common Errors and Status Codes

- **200 OK:** Successful requests.  
- **400 Bad Request:** Invalid payload or missing fields.  
- **401 Unauthorized:** Missing, invalid, or expired session cookie.  
- **403 Forbidden:** Insufficient permissions for the requested operation.  
- **500 Internal Server Error:** Unexpected server-side error.

---

## Notes and Operational Tips

- Session lifetime is enforced server-side at 24 hours; tests that rely on sessions should refresh or re-authenticate after expiry.  
- When testing with curl, persist cookies via `-c cookie.txt` and send them with `-b cookie.txt`.  
- For OTP testing, inspect Supabase Auth logs or your configured email/SMS provider for delivered codes.  
- OAuth flows will typically require the frontend to handle the redirect to the provider and to exchange tokens securely with your backend.
