"""Credentials helper for debug scripts.

Provides a secure way to load credentials from multiple sources with fallback:
1. Local credentials.py file (git-ignored)
2. Environment variables
3. Default test values (for CI/testing)
"""

import os


def get_credentials():
    """Get Ambientika API credentials from multiple sources.

    Priority order:
    1. Local credentials.py file (if exists)
    2. Environment variables AMBIENTIKA_USERNAME and AMBIENTIKA_PASSWORD
    3. Default fallback values (for testing only)

    Returns:
        tuple: (username, password)

    """
    # Try to load from local credentials file first
    try:
        from . import credentials

        return credentials.AMBIENTIKA_USERNAME, credentials.AMBIENTIKA_PASSWORD
    except ImportError:
        pass

    # Try environment variables
    username = os.getenv("AMBIENTIKA_USERNAME")
    password = os.getenv("AMBIENTIKA_PASSWORD")

    if username and password:
        return username, password

    # Fallback for testing (should not be used in production)
    print("WARNING: Using fallback credentials. Please set up proper credentials!")
    print("Create debug/credentials.py from debug/credentials.py.template")
    return "test@example.com", "test_password"


def load_credentials_dict():
    """Load credentials as a dictionary.

    Returns:
        dict: Dictionary with 'username' and 'password' keys

    """
    username, password = get_credentials()
    return {
        "username": username,
        "password": password,
    }
