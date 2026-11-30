"""Production WSGI entry point; never runs Flask's development server."""
import os
from waitress import serve
from . import create_app

if __name__=='__main__':
    serve(create_app(),host=os.environ.get('MATH_HOST','0.0.0.0'),port=int(os.environ.get('MATH_PORT','8088')),
          threads=8,max_request_body_size=6*1024*1024,channel_timeout=60)
