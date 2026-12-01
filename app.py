"""Start the website and Python API: python app.py --port 8000."""
from flight_explorer.web import create_app, main

# Also supports WSGI hosting, e.g. gunicorn app:application.
application = create_app()

if __name__ == "__main__":
    main()
