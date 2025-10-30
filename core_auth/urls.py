from django.urls import path
from .views import (
    EmailPasswordSignupView, EmailPasswordLoginView, EmailOTPLoginView, PhoneOTPLoginView,
    GoogleSignInView, OAuthCallbackView, LogoutView,
    ProfileView, EditProfileView
)

urlpatterns = [
    # Auth Endpoints
    path('signup-email-password/', EmailPasswordSignupView.as_view(), name='signup-email-password'),
    path('login-email-password/', EmailPasswordLoginView.as_view(), name='login-email-password'),
    path('login-email-otp/', EmailOTPLoginView.as_view(), name='login-email-otp'),
    path('login-phone-otp/', PhoneOTPLoginView.as_view(), name='login-phone-otp'),
    path('login-google-init/', GoogleSignInView.as_view(), name='login-google-init'), # Init Google Sign-In
    path('login-oauth-callback/', OAuthCallbackView.as_view(), name='login-oauth-callback'), # OAuth Callback
    path('logout/', LogoutView.as_view(), name='logout'),
    
    # Protected Endpoints (Prefix /auth/ used as per requirement)
    path('profile/', ProfileView.as_view(), name='profile'), # Requirement 5
    path('edit-profile/', EditProfileView.as_view(), name='edit-profile'), # Requirement 6
]