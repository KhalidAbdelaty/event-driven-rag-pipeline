"""
Authentication module for the Knowledge Assistant
Provides user authentication and session management
"""

import streamlit as st
import streamlit_authenticator as stauth
import yaml
from pathlib import Path
from typing import Optional, Tuple


def load_auth_config() -> dict:
    """Load authentication configuration from YAML file."""
    config_path = Path(__file__).parent.parent / "config" / "auth_config.yaml"

    # Default config if file doesn't exist
    if not config_path.exists():
        return {
            "credentials": {
                "usernames": {
                    "admin": {
                        "email": "admin@example.com",
                        "name": "Admin User",
                        # Password: "admin123" (hashed with bcrypt)
                        "password": "$2b$12$KIXqH9YYLgqKfVx1vN8wHOxJ8jMQXk8YYa0FQYMFJxN8KxN8YYa0F"
                    },
                    "demo": {
                        "email": "demo@example.com",
                        "name": "Demo User",
                        # Password: "demo123" (hashed with bcrypt)
                        "password": "$2b$12$XxX8YYLgqKfVx1vN8wHOxJ8jMQXk8YYa0FQYMFJxN8KxN8YYa0X"
                    }
                }
            },
            "cookie": {
                "name": "knowledge_assistant_auth",
                "key": "knowledge_assistant_secret_key_change_in_production",
                "expiry_days": 30
            },
            "preauthorized": {
                "emails": ["newuser@example.com"]
            }
        }

    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def initialize_authenticator() -> stauth.Authenticate:
    """Initialize the authentication handler."""
    config = load_auth_config()

    authenticator = stauth.Authenticate(
        config['credentials'],
        config['cookie']['name'],
        config['cookie']['key'],
        config['cookie']['expiry_days'],
        config.get('preauthorized', {})
    )

    return authenticator


def check_authentication() -> Tuple[Optional[str], Optional[bool], Optional[str]]:
    """
    Check user authentication status.

    Returns:
        Tuple of (name, authentication_status, username)
    """
    # Initialize authenticator
    if 'authenticator' not in st.session_state:
        st.session_state.authenticator = initialize_authenticator()

    authenticator = st.session_state.authenticator

    # Render login form
    name, authentication_status, username = authenticator.login('Login', 'main')

    return name, authentication_status, username


def logout():
    """Handle user logout."""
    if 'authenticator' in st.session_state:
        st.session_state.authenticator.logout('Logout', 'sidebar')


def render_auth_ui():
    """
    Render authentication UI and check access.

    Returns:
        True if authenticated, False otherwise
    """
    name, authentication_status, username = check_authentication()

    if authentication_status is False:
        st.error('Username/password is incorrect')
        return False
    elif authentication_status is None:
        st.warning('Please enter your username and password')

        # Show demo credentials hint
        with st.expander("ℹ️ Demo Credentials"):
            st.markdown("""
            **For demonstration purposes:**
            - Username: `demo`
            - Password: `demo123`

            **Admin access:**
            - Username: `admin`
            - Password: `admin123`

            ⚠️ **Security Note:** In production, change these credentials and use secure password storage!
            """)
        return False

    # User is authenticated
    return True


def get_current_user() -> Optional[str]:
    """Get the currently authenticated username."""
    if 'username' in st.session_state:
        return st.session_state['username']
    return None


def is_admin() -> bool:
    """Check if current user has admin privileges."""
    username = get_current_user()
    return username == 'admin'
