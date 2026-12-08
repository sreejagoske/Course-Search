"""Start the web app at http://127.0.0.1:5000  (python run.py).

HOST and PORT can be changed with environment variables; Docker sets HOST=0.0.0.0.
"""
import os

from app import app

if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 5000)), debug=False)
