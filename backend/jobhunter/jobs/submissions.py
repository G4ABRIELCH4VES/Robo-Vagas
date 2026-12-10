import re
import tempfile
from pathlib import Path

from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.remote.file_detector import LocalFileDetector
from selenium.webdriver.support.ui import WebDriverWait

from jobhunter.automation.pdf import render_pdf
from jobhunter.domain import RuleBasedMatching, normalize, verify_resume
from jobhunter.models import SubmissionResult
from jobhunter.web import AppError

from .browser import blocked
from .providers import Card, LinkedInProvider


def pending(note):
    return SubmissionResult(status="AWAITING_ACTION", note=note)


class LinkedInSubmitter:
    def __init__(self, browser):
        self.browser = browser

    def submit(self, job, request):
        if not request.candidate.preferences.automaticApplications:
            raise AppError(409, "O envio automático não está autorizado no perfil.")
        if request.resume.candidateId != request.candidate.id or request.resume.jobId != job.id:
            raise AppError(400, "Currículo e candidatura não correspondem ao perfil e à vaga.")
        verify_resume(request.candidate, request.resume)
        if RuleBasedMatching().analyze(request.candidate, job).decision != "SELECTED":
            raise AppError(409, "A vaga não atende às preferências atuais.")
        if job.source != "linkedin":
            return pending("Esta fonte ainda exige envio manual na plataforma. Nenhum envio foi realizado.")
        card = Card(job.externalId, job.title, job.company, job.location, job.url)
        try:
            with self.browser.collection() as browser:
                LinkedInProvider(browser).read_detail(browser, card)
                driver = browser.driver
                buttons = driver.find_elements("css selector", "button")
                easy = [
                    button
                    for button in buttons
                    if button.is_displayed()
                    and normalize(job.title) in normalize(button.get_attribute('aria-label') or '')
                    and normalize(job.company) in normalize(button.get_attribute('aria-label') or '')
                    and any(
                        term in normalize((button.get_attribute("aria-label") or "") + " " + button.text)
                        for term in ["candidatura simplificada", "easy apply"]
                    )
                ]
                if not easy:
                    return pending(
                        "Não foi identificado um botão de Candidatura simplificada associado ao título e à empresa desta vaga. Abra a vaga para concluir na plataforma."
                    )
                easy[0].click()
                WebDriverWait(driver, 10).until(lambda d: self.dialog(d))
                return self.complete_form(driver, request)
        except (AppError, WebDriverException) as error:
            detail = (
                error.detail if isinstance(error, AppError) else "O navegador não respondeu antes do envio."
            )
            return pending(str(detail)[:1800])

    @staticmethod
    def dialog(driver):
        return next(
            (
                el
                for el in driver.find_elements("css selector", '[role="dialog"], .jobs-easy-apply-modal')
                if el.is_displayed()
            ),
            None,
        )

    @staticmethod
    def field_label(driver, field):
        return (
            driver.execute_script(
                "return Array.from(arguments[0].labels || []).map(x => x.innerText).join(' ')", field
            )
            or field.get_attribute("aria-label")
            or field.get_attribute("placeholder")
            or ""
        )

    def fill_fields(self, driver, dialog, request, pdf_path):
        person = request.candidate
        for field in dialog.find_elements("css selector", "input, textarea, select"):
            kind = (field.get_attribute("type") or "").lower()
            if not field.is_enabled() or (not field.is_displayed() and kind != "file"):
                continue
            if kind in {"hidden", "submit", "button"}:
                continue
            label = re.sub(r"[\s*]+$", "", normalize(self.field_label(driver, field)))
            if kind == "file":
                if re.search(r"curriculo|resume|\bcv\b", label + " " + (field.get_attribute("name") or "")):
                    field.send_keys(str(pdf_path))
                elif field.get_attribute("required") is not None:
                    return "Há um anexo obrigatório que precisa ser identificado e enviado manualmente."
                continue
            answer = None
            if kind not in {"checkbox", "radio"}:
                autocomplete = field.get_attribute("autocomplete") or ""
                known = {
                    "name": person.name,
                    "given-name": person.name.split()[0],
                    "family-name": " ".join(person.name.split()[1:]),
                    "email": str(person.email),
                    "tel": person.phone,
                    "address-level2": person.city,
                }
                answer = known.get(autocomplete)
                if answer is None:
                    if label in {"nome completo", "full name", "nome"}:
                        answer = person.name
                    elif label in {"primeiro nome", "first name"}:
                        answer = person.name.split()[0]
                    elif label in {"sobrenome", "last name"}:
                        answer = " ".join(person.name.split()[1:])
                    elif label in {"email", "e-mail", "email address", "endereco de e-mail"}:
                        answer = str(person.email)
                    elif label in {
                        "telefone",
                        "celular",
                        "mobile phone number",
                        "phone number",
                        "numero de telefone",
                    }:
                        answer = person.phone
                    elif label in {"cidade", "city"}:
                        answer = person.city
                    elif label in {"cover letter", "carta de apresentacao"}:
                        answer = request.coverLetter
                if answer and field.tag_name == "select":
                    from selenium.webdriver.support.ui import Select

                    options = [
                        option
                        for option in Select(field).options
                        if normalize(option.text) == normalize(answer)
                        or normalize(option.get_attribute("value") or "") == normalize(answer)
                    ]
                    if options:
                        options[0].click()
                    else:
                        return "O campo não oferece uma opção correspondente aos seus dados: " + label[:120]
                elif answer:
                    field.clear()
                    field.send_keys(answer)
            required = (
                field.get_attribute("required") is not None or field.get_attribute("aria-required") == "true"
            )
            if required and not answer:
                return (
                    "Há uma pergunta ou declaração obrigatória não registrada nos seus dados: " + label[:120]
                )
            if not driver.execute_script("return arguments[0].checkValidity()", field) or (
                required and not field.get_attribute("value")
            ):
                return "Há uma pergunta obrigatória sem resposta válida nos seus dados: " + label[:120]
        return None

    def complete_form(self, driver, request):
        clicked = False

        def manual(note):
            self.browser.state = "MANUAL"
            return pending(note)

        try:
            driver.file_detector = LocalFileDetector()
            with tempfile.TemporaryDirectory(prefix="jobhunter-resume-") as folder:
                pdf = Path(folder) / "curriculo.pdf"
                pdf.write_bytes(render_pdf(request.resume))
                pdf.chmod(0o600)
                for _ in range(8):
                    if blocked(driver.page_source, driver.current_url):
                        self.browser.state = "MANUAL"
                        return pending("A plataforma exige login ou verificação manual antes do envio.")
                    dialog = self.dialog(driver)
                    if dialog is None:
                        return manual(
                            "O formulário de candidatura não foi reconhecido. Nenhum envio foi confirmado."
                        )
                    problem = self.fill_fields(driver, dialog, request, pdf)
                    if problem:
                        self.browser.state = "MANUAL"
                        return pending(problem)
                    buttons = [
                        button
                        for button in dialog.find_elements("css selector", "button")
                        if button.is_displayed() and button.is_enabled()
                    ]
                    submit = next(
                        (
                            button
                            for button in buttons
                            if normalize(button.text) in {"enviar candidatura", "submit application"}
                        ),
                        None,
                    )
                    if submit:
                        prior_text = normalize(dialog.text)
                        success = r"candidatura (foi )?enviada|application (was )?sent"
                        if re.search(success, prior_text):
                            return manual(
                                "O diálogo já contém uma mensagem de envio. Confira o histórico na plataforma antes de continuar."
                            )
                        # Uncheck only the optional "follow company" action, never declarations.
                        for follow in dialog.find_elements("css selector", 'input[id*="follow-company"]'):
                            if follow.is_selected():
                                follow.click()
                        clicked = True
                        submit.click()
                        try:
                            WebDriverWait(driver, 12).until(
                                lambda d: (
                                    self.dialog(d) is not None
                                    and normalize(self.dialog(d).text) != prior_text
                                    and re.search(success, normalize(self.dialog(d).text))
                                )
                            )
                        except TimeoutException:
                            self.browser.state = "MANUAL"
                            return SubmissionResult(
                                status="SUBMISSION_UNKNOWN",
                                note="O botão de envio foi acionado, mas não houve confirmação. Verifique no LinkedIn antes de qualquer nova tentativa.",
                            )
                        return SubmissionResult(
                            status="SENT",
                            note="Envio confirmado pela mensagem de sucesso do LinkedIn.",
                            receipt="LinkedIn confirmou a candidatura em " + driver.current_url,
                        )
                    advance = next(
                        (
                            button
                            for button in buttons
                            if normalize(button.text) in {"avancar", "next", "revisar", "review"}
                        ),
                        None,
                    )
                    if advance is None:
                        return manual(
                            "Etapa de candidatura não reconhecida. Continue manualmente no navegador."
                        )
                    previous = dialog.get_attribute("innerHTML")
                    advance.click()
                    try:
                        WebDriverWait(driver, 8).until(
                            lambda d: (
                                self.dialog(d) is not None
                                and self.dialog(d).get_attribute("innerHTML") != previous
                            )
                        )
                    except TimeoutException:
                        return manual(
                            "O formulário não avançou. Confira as perguntas e mensagens no navegador."
                        )
            return manual("O formulário excedeu o limite de etapas. Continue manualmente no navegador.")
        except WebDriverException:
            self.browser.state = "MANUAL"
            return SubmissionResult(
                status="SUBMISSION_UNKNOWN" if clicked else "AWAITING_ACTION",
                note="A sessão foi interrompida após o envio; confirme no site antes de repetir."
                if clicked
                else "A sessão foi interrompida antes do envio.",
            )
