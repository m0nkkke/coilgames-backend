from fastapi_users.authentication import CookieTransport

# cookie_transport = CookieTransport(cookie_max_age=3600, cookie_path="/", cookie_httponly=True)

cookie_transport = CookieTransport(
    cookie_name="auth",
    cookie_max_age=3600,
    cookie_path="/",
    cookie_secure=False,  # dev: False, prod: True
)
