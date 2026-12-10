from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, StringConstraints, field_validator

Text100 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Text500 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Text2000 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Terms = Annotated[list[Text100], Field(max_length=50)]
Source = Literal["linkedin", "indeed", "linkedin_indeed", "manual", "arbeitnow"]
Status = Literal["AWAITING_ACTION", "SUBMITTING", "SUBMISSION_UNKNOWN", "SENT", "INTERVIEW", "REJECTED", "HIRED", "WITHDRAWN"]


def now() -> datetime:
    return datetime.now(timezone.utc)


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProfessionalProfile(Model):
    education: Text2000
    skills: Annotated[list[Text100], Field(max_length=100)]
    qualities: Annotated[list[Text500], Field(max_length=100)]
    experiences: Annotated[list[Text2000], Field(max_length=100)]
    projects: Annotated[list[Text2000], Field(max_length=100)]
    certifications: Annotated[list[Text500], Field(max_length=100)]
    summary: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ''
    languages: Terms = Field(default_factory=list)
    links: Annotated[list[HttpUrl], Field(max_length=5)] = Field(default_factory=list)

    @field_validator('links')
    @classmethod
    def public_links(cls, values):
        if any(url.username or url.password for url in values):
            raise ValueError('Links profissionais não podem conter usuário ou senha na URL.')
        return values


class Preferences(Model):
    interestAreas: Terms
    excludedAreas: Terms
    locations: Terms
    workModes: Annotated[list[Annotated[str, StringConstraints(min_length=1, max_length=50)]], Field(max_length=10)]
    seniorities: Annotated[list[Annotated[str, StringConstraints(min_length=1, max_length=50)]], Field(max_length=10)]
    minimumScore: Annotated[int, Field(ge=0, le=100)]
    automaticApplications: bool
    desiredRoles: Terms = Field(default_factory=list)
    desiredKeywords: Terms = Field(default_factory=list)
    careerTracks: Annotated[list[Literal["BACKEND_JAVA_PYTHON", "CYBERSECURITY_INTERNSHIP", "DATA_INTERNSHIP"]], Field(max_length=3)] = Field(default_factory=list)


class CandidateInput(Model):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: Annotated[str, StringConstraints(min_length=1, max_length=150)]
    email: Annotated[EmailStr, Field(max_length=254)]
    phone: Annotated[str, StringConstraints(min_length=1, max_length=40)]
    city: Annotated[str, StringConstraints(min_length=1, max_length=150)]
    profile: ProfessionalProfile
    preferences: Preferences

    @field_validator("email", mode="before")
    @classmethod
    def lower_email(cls, value):
        return value.strip().lower() if isinstance(value, str) else value


class Candidate(CandidateInput):
    id: UUID = Field(default_factory=uuid4)


class JobInput(Model):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    externalId: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    title: Annotated[str, StringConstraints(min_length=1, max_length=250)]
    company: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    description: Annotated[str, StringConstraints(min_length=1, max_length=30000)]
    requirements: Annotated[list[Annotated[str, StringConstraints(min_length=1, max_length=200)]], Field(max_length=100)]
    location: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    workMode: Literal["REMOTE", "HYBRID", "ONSITE", "UNSPECIFIED"]
    seniority: Annotated[str, StringConstraints(min_length=1, max_length=50)]
    url: Annotated[str, StringConstraints(min_length=1, max_length=2000, pattern=r"^https?://[^\s]+$")]
    area: Text100


class Job(JobInput):
    id: UUID = Field(default_factory=uuid4)
    source: str
    collectedAt: datetime = Field(default_factory=now)
    active: bool = True
    automaticSubmissionAllowed: bool = False


class JobSearch(Model):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    keywords: Annotated[str, StringConstraints(min_length=1, max_length=12000)]
    location: Annotated[str, StringConstraints(max_length=200)]
    workModes: Annotated[list[Text100], Field(max_length=10)]
    seniorities: Annotated[list[Text100], Field(max_length=10)]


class JobCollection(Model):
    source: str
    collected: int
    inserted: int
    duplicates: int
    jobs: list[Job]


class RobotConfig(Model):
    intervalMinutes: Annotated[int, Field(ge=5, le=1440)]
    source: Source


class Robot(RobotConfig):
    candidateId: UUID
    state: Literal["PAUSED", "RUNNING", "STOPPED"] = "PAUSED"
    nextRun: datetime | None = None
    lastRun: datetime | None = None
    lastError: str | None = None
    lastScanned: int = 0
    lastSelected: int = 0


class Analysis(Model):
    candidateId: UUID
    job: Job
    score: int
    matchedRequirements: list[str]
    missingRequirements: list[str]
    decision: Literal["SELECTED", "DISCARDED"]
    reason: str
    analyzedAt: datetime = Field(default_factory=now)


class Resume(Model):
    id: UUID = Field(default_factory=uuid4)
    candidateId: UUID
    jobId: UUID
    name: str
    email: str
    phone: str
    city: str
    targetTitle: str
    education: str
    skills: list[str]
    qualities: list[str]
    experiences: list[str]
    projects: list[str]
    certifications: list[str]
    summary: str = ''
    languages: list[str] = Field(default_factory=list)
    links: list[HttpUrl] = Field(default_factory=list)
    targetCompany: str = ''
    templateVersion: Literal['classic','targeted-v1'] = 'classic'
    createdAt: datetime = Field(default_factory=now)


class Application(Model):
    id: UUID = Field(default_factory=uuid4)
    candidateId: UUID
    jobId: UUID
    resumeId: UUID
    title: str
    company: str
    url: str
    source: str
    score: int
    status: Status = "AWAITING_ACTION"
    coverLetter: str
    receipt: str | None = None
    createdAt: datetime = Field(default_factory=now)
    sentAt: datetime | None = None
    automaticAttemptedAt: datetime | None = None
    automaticRequested: bool = False
    resumeReviewPending: bool = False
    submissionNote: str | None = None


class History(Model):
    id: UUID = Field(default_factory=uuid4)
    applicationId: UUID
    status: str
    note: str | None
    at: datetime = Field(default_factory=now)


class StatusInput(Model):
    status: Status
    receipt: Annotated[str | None, Field(max_length=2000)] = None
    note: Annotated[str | None, Field(max_length=2000)] = None


class SubmissionRequest(Model):
    applicationId: UUID
    candidate: Candidate
    resume: Resume
    coverLetter: Annotated[str, Field(max_length=30000)]


class SubmissionResult(Model):
    status: Literal["AWAITING_ACTION", "SUBMISSION_UNKNOWN", "SENT"]
    note: Annotated[str, Field(min_length=1, max_length=2000)]
    receipt: Annotated[str | None, Field(max_length=2000)] = None
