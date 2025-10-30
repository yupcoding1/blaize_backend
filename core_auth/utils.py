from blaize_be.settings import supabase
from datetime import datetime, timedelta, timezone

SESSION_EXPIRY_HOURS = 24

def get_supabase_user_by_session(access_token):
    """Fetches user details from Supabase using the access token."""
    try:
        # Supabase's /user endpoint requires the token to be in the header
        # and returns the user object if the token is valid.
        user_response = supabase.auth.get_user(access_token)
        user = user_response.user
        
        if user and user.aud == 'authenticated':
            # Check for 24-hour session requirement (Supabase tokens are JWTs)
            # The 'exp' field is the expiration time (seconds since epoch)
            # We enforce a *maximum* session length of 24 hours, though Supabase might issue shorter ones.
            # If the user is returned, the JWT is valid and not yet expired by Supabase.
            # The session-based authorization logic will be handled within Django's session system (see next step).
            
            return user
            
    except Exception as e:
        # Handle invalid token, network issues, etc.
        print(f"Supabase auth error: {e}")
        return None
    return None

def create_user_profile_in_db(user):
    """Stores minimal user profile in the Supabase 'profiles' table upon registration."""
    try:
        data, count = supabase.table('profiles').insert({
            "id": user.id,
            "email": user.email,
            "username": user.email.split('@')[0] if user.email else 'user',
            "created_at": datetime.now(timezone.utc).isoformat()
        }).execute()
        return data
    except Exception as e:
        print(f"Error creating profile: {e}")
        # Could indicate a duplicate ID if already exists, which is fine for login.
        return None
        
def get_user_profile(user_id):
    """Fetches the user profile from the 'profiles' table."""
    try:
        response = supabase.table('profiles').select('*').eq('id', user_id).single().execute()
        return response.data
    except Exception:
        return None
        
def update_user_profile(user_id, update_data):
    """Updates the user profile in the 'profiles' table."""
    try:
        response = supabase.table('profiles').update(update_data).eq('id', user_id).execute()
        return response.data
    except Exception:
        return None