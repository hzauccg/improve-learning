"""Production WSGI entry point; never runs Flask's development server."""
import os
from waitress import serve
from . import create_app

if __name__=='__main__':
    app = create_app()
    # Waitress otherwise strips proxy headers before Flask sees them. Trust only
    # the local HTTPS proxy's scheme, never headers arriving from LAN clients.
    proxy = {'trusted_proxy':'127.0.0.1','trusted_proxy_headers':{'x-forwarded-proto'}} if app.config.get('LOCAL_HTTPS') else {}
    serve(app,host=os.environ.get('MATH_HOST','0.0.0.0'),port=int(os.environ.get('MATH_PORT','8088')),
          threads=8,max_request_body_size=6*1024*1024,channel_timeout=60,**proxy)
