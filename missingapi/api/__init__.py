"""Missing API HTTP application."""


def create_app(*args, **kwargs):
    from .routes import create_app as build_app

    return build_app(*args, **kwargs)
