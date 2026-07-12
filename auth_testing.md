# Auth Testing Playbook (from Emergent Google Auth playbook)

## Step 1: Create test user & session (MongoDB direct)
```
mongosh --eval "
use('paris_compliance');
var userId = 'test-user-' + Date.now();
var sessionToken = 'test_session_' + Date.now();
db.users.insertOne({
  id: userId,
  email: 'test.user.' + Date.now() + '@example.com',
  password_hash: '',
  name: 'Test Google User',
  role: 'captain',
  picture: 'https://via.placeholder.com/150',
  auth_provider: 'google',
  created_at: new Date().toISOString()
});
print('User ID: ' + userId);
"
```

## Step 2: Backend API smoke test
```
curl -X GET "$REACT_APP_BACKEND_URL/api/auth/me" \
  -H "Authorization: Bearer <JWT_FROM_LOGIN>"
```

## Step 3: Google flow (manual)
1. Visit `/login`
2. Click "Continue with Google"
3. Complete Google auth
4. Land back at `/dashboard#session_id=<session_id>` — AuthCallback exchanges it via POST `/api/auth/google/session` → JWT issued → cookie + localStorage token set
5. Confirm `/api/auth/me` returns the new user

## Checklist
- [ ] User document created with `id` (uuid), `email`, `auth_provider: "google"`, empty `password_hash`
- [ ] `/api/auth/me` returns the user (200)
- [ ] Dashboard renders without redirect
- [ ] Logout clears cookie + localStorage; back to /login
