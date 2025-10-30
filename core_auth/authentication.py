from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from django.contrib.sessions.models import Session
from django.conf import settings
from django.contrib.auth import get_user_model
from datetime import datetime, timedelta, timezone
from .utils import get_supabase_user_by_session, create_user_profile_in_db

# Mock Django User for non-DB-backed authentication
class SupabaseUser:
    def __init__(self, supabase_user_data):
        self.id = supabase_user_data.id
        self.is_authenticated = True
        self.is_anonymous = False
        self.email = supabase_user_data.email
        self.supabase_id = supabase_user_data.id

    def __str__(self):
        return self.email

class SupabaseSessionAuthentication(BaseAuthentication):
    """
    Implements session-based authorization valid for 24 hours.
    A valid Supabase JWT (from login) is stored in the Django session.
    """
    
    # 24-hour session expiry
    SESSION_TIMEOUT = timedelta(hours=24)

    def authenticate(self, request):
        session_key = request.session.session_key
        
        if not session_key:
            return None # No session started

        try:
            # 1. Check Django Session for Supabase Access Token
            supabase_access_token = request.session.get('supabase_access_token')
            session_start_time = request.session.get('session_start_time')
            
            if not supabase_access_token or not session_start_time:
                # Session is started but no auth token found (e.g., first access)
                return None

            # 2. Check 24-Hour Expiry (Requirement 4)
            start_time = datetime.fromisoformat(session_start_time).replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) - start_time > self.SESSION_TIMEOUT:
                # Session has expired, clear it
                request.session.flush()
                raise AuthenticationFailed('Session expired. Please log in again.')

            # 3. Validate Token with Supabase (Check if the JWT is still valid)
            supabase_user = get_supabase_user_by_session(supabase_access_token)

            if not supabase_user:
                # Token is invalid or revoked by Supabase (e.g., logout from another device)
                request.session.flush()
                raise AuthenticationFailed('Invalid or revoked session token.')

            # 4. Success: Return the mock user object
            return (SupabaseUser(supabase_user), None) # user, auth
            
        except Session.DoesNotExist:
            return None
        except AuthenticationFailed as e:
            raise e
        except Exception:
            return None