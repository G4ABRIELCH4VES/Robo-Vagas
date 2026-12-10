from unittest.mock import Mock

import pytest
from jobhunter.domain import RuleBasedMatching, searches_for
from jobhunter.jobs.providers import LinkedInProvider
from jobhunter.models import CandidateInput


def configure(candidate):
    preferences = candidate.preferences.model_copy(update={
        'careerTracks': ['BACKEND_JAVA_PYTHON', 'CYBERSECURITY_INTERNSHIP', 'DATA_INTERNSHIP'],
        'desiredRoles': [], 'desiredKeywords': [], 'interestAreas': [], 'excludedAreas': [],
        'locations': [], 'workModes': [], 'seniorities': [], 'minimumScore': 0,
    })
    return candidate.model_copy(update={'preferences': preferences})


@pytest.mark.parametrize('title,description,level,selected', [
    ('Backend Java Jr', 'APIs Java', 'UNSPECIFIED', True),
    ('Back-end Python', 'Python e Django', 'JUNIOR', True),
    ('Estágio em desenvolvimento', 'APIs REST com Python', 'UNSPECIFIED', True),
    ('Estágio em Engenharia de Software', 'APIs REST com Python', 'UNSPECIFIED', True),
    ('Backend Java Junior - Banco de Dados', 'Java e SQL', 'UNSPECIFIED', True),
    ('Desenvolvedor Java Junior', 'Spring e APIs', 'UNSPECIFIED', True),
    ('Backend Java Senior', 'Mentoria de juniors', 'JUNIOR', False),
    ('Backend Java', 'APIs para estagiários', 'UNSPECIFIED', False),
    ('Backend Node.js Jr', 'JavaScript e TypeScript', 'JUNIOR', False),
    ('Frontend React Jr', 'Integração com APIs Java', 'JUNIOR', False),
    ('Desenvolvedor Android Junior', 'Java e APIs', 'JUNIOR', False),
    ('Estagiário de cibersegurança', 'Redes e Linux', 'UNSPECIFIED', True),
    ('Information Security Intern', 'Controles de segurança', 'UNSPECIFIED', True),
    ('SOC Analyst Junior', 'Segurança', 'JUNIOR', False),
    ('Estágio em análise de dados', 'SQL e Excel', 'UNSPECIFIED', True),
    ('Data Science Intern', 'Python', 'UNSPECIFIED', True),
    ('Data Engineer Junior', 'Python e APIs REST', 'JUNIOR', False),
    ('Analista de dados', 'Python', 'ESTAGIO', True),
    ('Analista de dados', 'Python', 'JUNIOR', False),
    ('Estágio Comercial', 'Excel', 'ESTAGIO', False),
])
def test_tracks_keep_role_technology_and_level_together(candidate, job, title, description, level, selected):
    candidate = configure(candidate)
    analysis = RuleBasedMatching().analyze(candidate, job.model_copy(update={'title':title, 'description':description, 'seniority':level, 'requirements':[]}))
    assert (analysis.decision == 'SELECTED') is selected


def test_separate_queries_and_old_profiles_remain_readable(candidate):
    legacy = candidate.model_dump(mode='json', exclude={'id'})
    legacy['preferences'].pop('careerTracks')
    assert CandidateInput.model_validate(legacy).preferences.careerTracks == []
    searches = searches_for(configure(candidate))
    assert len(searches) == 3
    assert all(s.location == '' and s.workModes == [] for s in searches)
    assert searches[0].seniorities == ['ESTAGIO','JUNIOR']
    assert all(s.seniorities == ['ESTAGIO'] for s in searches[1:])
    assert 'Java' not in searches[1].keywords and 'Java' not in searches[2].keywords
    url = LinkedInProvider(Mock()).search_url(searches[0], 0)
    assert 'f_E=1%2C2' in url and 'f_WT' not in url
