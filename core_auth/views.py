from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from blaize_be.settings import supabase
from .utils import get_supabase_user_by_session, create_user_profile_in_db, get_user_profile, update_user_profile
from datetime import datetime, timedelta, timezone

class BaseSupabaseAuthView(APIView):
    permission_classes = [AllowAny]

    def _handle_auth_response(self, request, auth_response):
        """Helper to process successful Supabase auth."""
        if auth_response and auth_response.user and auth_response.session:
            user = auth_response.user
            session = auth_response.session
            
            # Store user details (Requirement 3)
            create_user_profile_in_db(user) 
            
            # Start/Update Django session (Requirement 4)
            request.session['supabase_access_token'] = session.access_token
            # Store the session start time to enforce 24-hour expiry
            request.session['session_start_time'] = datetime.now(timezone.utc).isoformat()
            request.session.set_expiry(timedelta(hours=24)) # Django session expiry as backup
            
            # Return essential details
            return Response({
                'message': 'Login successful',
                'user_id': user.id,
                'email': user.email,
                'session_expires_in': session.expires_in,
            }, status=status.HTTP_200_OK)
        
        return Response({'detail': 'Authentication failed or unexpected response.'}, status=status.HTTP_400_BAD_REQUEST)

# --- Login & Signup (Requirement 1 & 2) ---

class EmailPasswordSignupView(BaseSupabaseAuthView):
    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')
        
        if not email or not password:
            return Response({'detail': 'Email and password required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            # Uses Supabase's built-in sign-up
            auth_response = supabase.auth.sign_up({"email": email, "password": password})
            return self._handle_auth_response(request, auth_response)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

class EmailPasswordLoginView(BaseSupabaseAuthView):
    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')
        
        if not email or not password:
            return Response({'detail': 'Email and password required.'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            auth_response = supabase.auth.sign_in_with_password({"email": email, "password": password})
            return self._handle_auth_response(request, auth_response)
        except Exception as e:
            return Response({'detail': 'Invalid credentials or service error.'}, status=status.HTTP_401_UNAUTHORIZED)

class EmailOTPLoginView(BaseSupabaseAuthView):
    # This requires two steps: one to send, one to verify
    def post(self, request):
        # Step 1: Send OTP
        email = request.data.get('email')
        otp = request.data.get('otp')
        
        if not email:
            return Response({'detail': 'Email required.'}, status=status.HTTP_400_BAD_REQUEST)
            
        if not otp:
            # Trigger sending the OTP
            try:
                supabase.auth.sign_in_with_otp({"email": email})
                return Response({'message': 'OTP sent to email.'}, status=status.HTTP_200_OK)
            except Exception as e:
                return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        else:
            # Step 2: Verify OTP
            try:
                auth_response = supabase.auth.verify_otp(
                    {"email": email, "token": otp, "type": "email"}
                )
                return self._handle_auth_response(request, auth_response)
            except Exception as e:
                return Response({'detail': 'Invalid OTP or service error.'}, status=status.HTTP_401_UNAUTHORIZED)

class PhoneOTPLoginView(BaseSupabaseAuthView):
    # This requires two steps: one to send, one to verify
    def post(self, request):
        # Implementation is similar to EmailOTPLoginView, but uses 'phone' and 'sms' type.
        # Ensure 'phone' is provided in E.164 format (e.g., +14155552671)
        phone = request.data.get('phone')
        otp = request.data.get('otp')
        
        if not phone:
            return Response({'detail': 'Phone number required.'}, status=status.HTTP_400_BAD_REQUEST)
            
        if not otp:
            # Trigger sending the OTP
            try:
                supabase.auth.sign_in_with_otp({"phone": phone})
                return Response({'message': 'OTP sent to phone.'}, status=status.HTTP_200_OK)
            except Exception as e:
                return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        else:
            # Step 2: Verify OTP
            try:
                auth_response = supabase.auth.verify_otp(
                    {"phone": phone, "token": otp, "type": "sms"}
                )
                return self._handle_auth_response(request, auth_response)
            except Exception as e:
                return Response({'detail': 'Invalid OTP or service error.'}, status=status.HTTP_401_UNAUTHORIZED)


class GoogleSignInView(BaseSupabaseAuthView):
    def get(self, request):
        # Supabase does not handle the OAuth redirect on the backend library; 
        # it provides the URL for the frontend to redirect to.
        # This is typically handled directly by the frontend, which then receives a session token.
        
        # A typical flow for the backend is to simply provide the URL:
        # The frontend calls this endpoint to get the URL, then redirects the user.
        # The frontend then catches the redirect back and sends the access token to /login-oauth-callback.
        
        redirect_to = request.query_params.get('redirect_to', 'http://localhost:8000/auth/login-oauth-callback')
        
        auth_url = supabase.auth.sign_in_with_oauth({
            "provider": "google",
            "options": {"redirectTo": redirect_to}
        }).url
        
        return Response({'redirect_url': auth_url}, status=status.HTTP_200_OK)

class OAuthCallbackView(BaseSupabaseAuthView):
    def get(self, request):
        # The frontend redirects here with 'access_token' and 'refresh_token' in URL fragment/query params.
        # In a typical setup, the *frontend* extracts the token and sends it via a POST request to a dedicated backend endpoint.
        # For simplicity, we'll assume the token is in the query params:
        
        access_token = request.query_params.get('access_token')
        
        if not access_token:
            return Response({'detail': 'No access token provided.'}, status=status.HTTP_400_BAD_REQUEST)
            
        # Manually get the user data using the token
        user_response = supabase.auth.get_user(access_token)
        
        # Since we only have the token, we need to manually construct the session response
        class MockSession:
            def __init__(self, token, expires):
                self.access_token = token
                self.expires_in = expires # Supabase default 3600 seconds (1 hour)

        auth_response = type('AuthResponse', (object,), {
            'user': user_response.user,
            'session': MockSession(access_token, 3600)
        })()
        
        return self._handle_auth_response(request, auth_response)

class LogoutView(APIView):
    def post(self, request):
        if 'supabase_access_token' in request.session:
            # Optional: Revoke token in Supabase
            try:
                supabase.auth.sign_out(request.session['supabase_access_token'])
            except Exception:
                pass # Ignore Supabase error if token is already expired/invalid
                
            # Flush the Django session
            request.session.flush()
            return Response({'message': 'Logout successful.'}, status=status.HTTP_200_OK)
        
        return Response({'message': 'No active session.'}, status=status.HTTP_200_OK)

# --- Protected Endpoints (Requirement 5 & 6) ---

class ProfileView(APIView):
    permission_classes = [IsAuthenticated] # Requirement 5: Protected endpoint

    def get(self, request):
        # request.user is the SupabaseUser object created by SupabaseSessionAuthentication
        user_id = request.user.supabase_id
        
        # Fetch profile from the 'profiles' table (Requirement 3)
        profile_data = get_user_profile(user_id)
        
        if profile_data:
            return Response({'email': request.user.email, 'profile': profile_data}, status=status.HTTP_200_OK)
        
        return Response({'detail': 'Profile not found.'}, status=status.HTTP_404_NOT_FOUND)

class EditProfileView(APIView):
    permission_classes = [IsAuthenticated] # Requirement 6: Protected endpoint

    def patch(self, request):
        user_id = request.user.supabase_id
        update_data = request.data
        
        if not update_data:
            return Response({'detail': 'No data provided for update.'}, status=status.HTTP_400_BAD_REQUEST)
            
        # Update the 'profiles' table (Requirement 6)
        updated_profile = update_user_profile(user_id, update_data)
        
        if updated_profile:
            return Response({'message': 'Profile updated successfully.', 'profile': updated_profile[0]}, status=status.HTTP_200_OK)
            
        return Response({'detail': 'Failed to update profile.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)