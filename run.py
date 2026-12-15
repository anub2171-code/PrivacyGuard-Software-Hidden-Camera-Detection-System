"""
run.py
Main entry point for running PrivacyGuard in Visual Studio Code or production.
"""

from backend.app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
