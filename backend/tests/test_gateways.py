import httpx
import pytest
from jobhunter.automation.gateways import JobsGateway
from jobhunter.models import JobCollection, JobSearch
from jobhunter.web import AppError


def test_http_protocol_posts_criteria_and_preserves_platform_error(job):
    search = JobSearch(keywords="Java", location="Brasil", workModes=[], seniorities=[])
    def handle(request):
        assert request.method == "POST" and request.url.params["source"] == "linkedin"
        assert b'"keywords":"Java"' in request.content
        return httpx.Response(200, json=JobCollection(source="linkedin", collected=1, inserted=1, duplicates=0, jobs=[job]).model_dump(mode="json"))
    gateway = JobsGateway("http://jobs", transport=httpx.MockTransport(handle))
    assert gateway.collect("linkedin", search) == [job]
    gateway.close()
    for response, expected in [(httpx.Response(503, json={"detail": "Access Denied"}), "Access Denied"),
                               (httpx.Response(200, json={"source": "linkedin"}), "incompatível")]:
        gateway = JobsGateway("http://jobs", transport=httpx.MockTransport(lambda request: response))
        with pytest.raises(AppError, match=expected):
            gateway.collect("linkedin", search)
        gateway.close()
