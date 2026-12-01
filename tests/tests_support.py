"""In-process WSGI requests exercise real API paths without binding a port."""
from wsgiref.util import setup_testing_defaults


def request(app, path="/", query="", method="GET", headers=None):
    environ = {}
    setup_testing_defaults(environ)
    environ.update(PATH_INFO=path, QUERY_STRING=query, REQUEST_METHOD=method)
    environ.update(headers or {})
    response = {}

    def start_response(status, result_headers):
        response.update(status=status, headers=dict(result_headers))

    body = b"".join(app(environ, start_response))
    return response["status"], response["headers"], body
