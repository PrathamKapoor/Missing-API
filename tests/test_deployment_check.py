import httpx

from scripts.check_deployment import check


def test_static_fallback_is_not_a_working_api():
    def site(request):
        if request.url.path == "/assets/app.js":
            return httpx.Response(200, text="export {}", headers={"content-type": "text/javascript"})
        return httpx.Response(200, text='<div id="root"></div><script src="/assets/app.js"></script>',
                              headers={"content-type": "text/html"})

    with httpx.Client(base_url="https://demo.test", transport=httpx.MockTransport(site)) as client:
        failures = check(client)
    assert len(failures) == 7
    assert all(path.startswith("/api/") for path in failures)
