import httpx
from pydantic import ValidationError

from jobhunter.models import Candidate, Job, JobCollection, JobSearch, SubmissionResult
from jobhunter.web import AppError, dependency


class HttpGateway:
    def __init__(self, base_url, timeout=30, transport=None):
        self.client = httpx.Client(base_url=base_url, timeout=httpx.Timeout(timeout, connect=5), transport=transport)

    def close(self):
        self.client.close()

    def request(self, method, path, **kwargs):
        try:
            response = self.client.request(method, path, **kwargs)
        except httpx.HTTPError as error:
            raise dependency("Não foi possível conectar ao serviço dependente.") from error
        if response.is_error:
            try:
                detail = response.json().get("detail", "Serviço dependente indisponível.")
            except ValueError:
                detail = "Resposta inválida do serviço dependente."
            raise AppError(response.status_code if response.status_code in {400, 404, 409} else 503, str(detail))
        try:
            return response.json()
        except ValueError as error:
            raise dependency("Serviço dependente retornou uma resposta incompatível.") from error


class ProfilesGateway(HttpGateway):
    def get(self, candidate_id):
        try:
            return Candidate.model_validate(self.request("GET", f"/api/candidates/{candidate_id}"))
        except ValidationError as error:
            raise dependency("Serviço de perfis retornou dados incompatíveis.") from error


class JobsGateway(HttpGateway):
    def browser_status(self):
        return self.request('GET', '/api/browser')

    def get(self, job_id):
        try:
            return Job.model_validate(self.request('GET', f'/api/jobs/{job_id}'))
        except ValidationError as error:
            raise dependency('Serviço de vagas retornou dados incompatíveis.') from error

    def submit(self, job_id, request):
        try:
            return SubmissionResult.model_validate(self.request('POST', f'/api/jobs/{job_id}/submit', json=request.model_dump(mode='json')))
        except ValidationError as error:
            raise dependency('A plataforma retornou um resultado de envio incompatível.') from error

    def collect(self, source: str, search: JobSearch):
        try:
            return JobCollection.model_validate(self.request("POST", "/api/jobs/collect", params={"source": source}, json=search.model_dump(mode="json"))).jobs
        except ValidationError as error:
            raise dependency("A coleta retornou uma resposta incompatível. Atualize os serviços juntos.") from error

    def list(self, source):
        try:
            return [Job.model_validate(item) for item in self.request("GET", "/api/jobs", params={"source": source})]
        except (ValidationError, TypeError) as error:
            raise dependency("Serviço de vagas retornou dados incompatíveis.") from error
