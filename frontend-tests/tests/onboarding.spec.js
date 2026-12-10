import { test, expect } from '@playwright/test';

const candidateId = '00000000-0000-4000-8000-000000000001';
const otherId = '00000000-0000-4000-8000-000000000002';
function candidate(id = candidateId, name = 'Pessoa de teste') {
  return {
    id, name, email: 'teste@example.com', phone: '11900000000', city: 'São Paulo',
    profile: { education: 'Formação de teste', skills: ['Java'], qualities: [], experiences: [], projects: [], certifications: [] },
    preferences: { desiredRoles: ['Backend'], desiredKeywords: ['Java'], interestAreas: [], excludedAreas: ['QA'], locations: [], workModes: ['REMOTE'], seniorities: [], minimumScore: 60, automaticApplications: false }
  };
}
function deferred() {
  let resolve;
  const promise = new Promise(done => { resolve = done; });
  return { promise, resolve };
}

test('preserves career tracks and shows distinct seniority rules in robot summary', async ({page}) => {
  const profile=candidate();
  profile.preferences.careerTracks=['BACKEND_JAVA_PYTHON','CYBERSECURITY_INTERNSHIP','DATA_INTERNSHIP'];
  profile.preferences.desiredRoles=[]; profile.preferences.desiredKeywords=[];
  profile.preferences.excludedAreas=[]; profile.preferences.locations=[]; profile.preferences.workModes=[];
  profile.preferences.minimumScore=0;
  const data=await mockApi(page,{profiles:[profile],active:candidateId});
  await ready(page);
  await lastStep(page);
  const tracks=page.locator('#careerTracks + details');
  await tracks.locator('summary').click();
  await expect(tracks.getByRole('checkbox',{name:'Backend Java/Python — estágio ou júnior',exact:true})).toBeChecked();
  await expect(tracks.getByRole('checkbox',{name:'Cibersegurança — estágio',exact:true})).toBeChecked();
  await expect(tracks.getByRole('checkbox',{name:'Dados — estágio',exact:true})).toBeChecked();
  await tracks.getByRole('button',{name:'Concluir',exact:true}).click();
  await page.locator('#profile-save').click();
  await expect(page).toHaveURL(/#robot$/);
  expect(data.profiles[0].preferences.careerTracks).toEqual(profile.preferences.careerTracks);
  expect(data.profiles[0].preferences.minimumScore).toBe(0);
  await expect(page.locator('#robot-search-summary')).toContainText('Cibersegurança: estágio');
  await expect(page.locator('#robot-search-summary')).toContainText('sem restrição');
});

// All requests are isolated from real profiles, databases and external job sites.
async function mockApi(page, { profiles = [], active = '', saveGate, runGate, listedProfiles, applications = [] } = {}) {
  const data = {
    profiles: structuredClone(profiles), writes: [], analyses: [], applications:structuredClone(applications),
    browser: {state:'CLOSED',site:null,busy:false,remainingSeconds:0,viewerUrl:'http://localhost:7900/vnc.html?autoconnect=true&resize=scale'},
    robot: { candidateId: active, state: 'PAUSED', intervalMinutes: 60, source: 'linkedin_indeed', lastRun: null, nextRun: null, lastError: null, lastScanned: 0, lastSelected: 0 }
  };
  await page.addInitScript(id => { if(id) localStorage.setItem('jobhunter.candidate', id); }, active);
  await page.route('**/api/**', async route => {
    const request = route.request(), url = new URL(request.url()), path = url.pathname, method = request.method();
    const body = method === 'POST' || method === 'PUT' ? request.postDataJSON() : null;
    if(method !== 'GET') data.writes.push({ path, method, body });
    const respond = json => route.fulfill({ json });
    if(path === '/api/browser') return respond(data.browser);
    if(path === '/api/browser/viewer-password') return respond({password:'test-only-viewer-password'});
    if(path.startsWith('/api/browser/')) {
      data.browser.state = {open:'MANUAL',ready:'READY',close:'CLOSED'}[path.split('/').at(-1)];
      return respond(data.browser);
    }
    if(path === '/api/candidates' && method === 'GET') return respond(listedProfiles ?? data.profiles);
    if(path.startsWith('/api/candidates') && (method === 'POST' || method === 'PUT')) {
      if(saveGate) await saveGate.promise;
      const saved = { ...body, id: method === 'POST' ? candidateId : path.split('/').at(-1) };
      data.profiles = [saved, ...data.profiles.filter(c => c.id !== saved.id)];
      return respond(saved);
    }
    if(path.startsWith('/api/candidates/') && method === 'GET') {
      const found = data.profiles.find(c => c.id === path.split('/').at(-1));
      return found ? respond(found) : route.fulfill({ status: 404, json: { detail: 'Perfil não encontrado.' } });
    }
    if(path.endsWith('/analyses')) return respond(data.analyses);
    if(path === '/api/applications') return respond(data.applications);
    if(path.startsWith('/api/applications/') && path.endsWith('/resume/regenerate')) {
      const application=data.applications.find(a=>path.split('/')[3]===a.id);
      Object.assign(application,{automaticRequested:false,submissionNote:'Currículo atualizado com os dados atuais.'});
      return respond(application);
    }
    if(path.startsWith('/api/applications/') && path.endsWith('/submit')) {
      const application=data.applications.find(a=>path.split('/')[3]===a.id);
      Object.assign(application,{status:'SUBMISSION_UNKNOWN',submissionNote:'Confirme o envio no LinkedIn antes de repetir.'});
      return respond(application);
    }
    if(/^\/api\/robots\/[^/]+$/.test(path)) {
      if(method === 'PUT') Object.assign(data.robot, body, { state: 'PAUSED' });
      return respond(data.robot);
    }
    if(path.endsWith('/run')) {
      if(runGate) await runGate.promise;
      Object.assign(data.robot, { lastRun: '2026-01-01T12:00:00Z', lastScanned: 1, lastSelected: 1 });
      data.analyses = [{ candidateId, decision: 'SELECTED', score: 100, reason: 'Habilidade encontrada.', matchedRequirements: ['Java'], missingRequirements: [], job: { id: 'job-test', title: 'Backend Java de teste', company: 'Empresa de teste', source: data.robot.source === 'linkedin_indeed' ? 'linkedin' : data.robot.source, location: 'Remoto', workMode: 'REMOTE', seniority: 'JUNIOR', requirements: ['Java'], description: 'Vaga fictícia de teste.', area: 'Backend' } }];
      return respond(data.robot);
    }
    const command = path.split('/').at(-1);
    if(['start', 'pause', 'stop'].includes(command)) {
      data.robot.state = { start: 'RUNNING', pause: 'PAUSED', stop: 'STOPPED' }[command];
      return respond(data.robot);
    }
    throw new Error('Unexpected API request: ' + method + ' ' + path);
  });
  return data;
}
async function ready(page, hash = '#profile') {
  await page.goto('/' + hash);
  await expect(page.locator('#candidate-select')).toBeEnabled();
  await expect(page.locator('#profile-form')).not.toHaveAttribute('aria-busy', 'true');
}
async function lastStep(page) {
  await page.locator('[data-profile-step="2"]').click();
  await expect(page.locator('#profile-preferences')).toBeVisible();
}

test('shows confirmed and uncertain sends separately and blocks replay of uncertain submissions',async({page})=>{
  const profile=candidate(); profile.preferences.automaticApplications=true;
  const applications=[
    {id:'app-one',title:'Backend Java Jr',company:'Empresa teste',source:'linkedin',status:'AWAITING_ACTION',score:29,url:'https://www.linkedin.com/jobs/view/123/'},
    {id:'app-two',title:'Estágio em dados',company:'Outra empresa',source:'linkedin',status:'SENT',score:14,url:'https://www.linkedin.com/jobs/view/456/',submissionNote:'Envio confirmado pela plataforma.'},
  ];
  const data=await mockApi(page,{profiles:[profile],active:candidateId,applications});
  await ready(page,'#applications');
  await expect(page.getByText('Envio confirmado pela plataforma.',{exact:true})).toBeVisible();
  await expect(page.getByRole('button',{name:'Tentar envio automático',exact:true})).toHaveCount(1);
  await page.getByRole('button',{name:'Tentar envio automático',exact:true}).click();
  await expect(page.getByText('Confirmar envio na plataforma',{exact:true})).toBeVisible();
  await expect(page.getByText('Confirme o envio no LinkedIn antes de repetir.',{exact:true})).toBeVisible();
  await expect(page.getByRole('button',{name:'Tentar envio automático',exact:true})).toHaveCount(0);
  expect(data.writes.filter(w=>w.path.endsWith('/submit'))).toHaveLength(1);
});

test('preserves fixed resume information across profile editing',async({page})=>{
  const profile=candidate();
  profile.profile.summary='Formação e projetos verdadeiros.';
  profile.profile.languages=['Português - nativo','Inglês - básico'];
  profile.profile.links=['https://github.com/example','https://www.linkedin.com/in/example'];
  profile.profile.projects=['Projeto A | Java\nAPI com testes.\nhttps://github.com/example/a','Projeto B | Python\nAplicação de estudo.'];
  profile.profile.experiences=['Atividade acadêmica\nDesenvolvimento de API.','Outro trabalho\nAtendimento.'];
  const data=await mockApi(page,{profiles:[profile],active:candidateId});
  await ready(page);
  await page.locator('[data-profile-step="1"]').click();
  await expect(page.locator('#candidate-summary')).toHaveValue(profile.profile.summary);
  await expect(page.locator('#candidate-links')).toHaveValue(profile.profile.links.join('\n'));
  await expect(page.locator('#candidate-languages')).toHaveValue(profile.profile.languages.join('\n'));
  await page.locator('#candidate-summary').fill('Base profissional revisada pelo candidato.');
  await lastStep(page);
  await page.locator('#profile-save').click();
  await expect(page).toHaveURL(/#robot$/);
  expect(data.profiles[0].profile.summary).toBe('Base profissional revisada pelo candidato.');
  expect(data.profiles[0].profile.links).toEqual(profile.profile.links);
  expect(data.profiles[0].profile.languages).toEqual(profile.profile.languages);
  expect(data.profiles[0].profile.projects).toEqual(profile.profile.projects);
  expect(data.profiles[0].profile.experiences).toEqual(profile.profile.experiences);
});

test('previews current resume separately and only regenerates pending applications',async({page})=>{
  const applications=[
    {id:'draft-app',title:'Backend Java',company:'Empresa teste',status:'AWAITING_ACTION',score:43,url:'https://example.com/jobs/1'},
    {id:'sent-app',title:'Backend Python',company:'Outra empresa',status:'SENT',score:50,url:'https://example.com/jobs/2'},
  ];
  const data=await mockApi(page,{profiles:[candidate()],active:candidateId,applications});
  await ready(page,'#applications');
  await expect(page.getByRole('link',{name:'Prévia com dados atuais ↗',exact:true})).toHaveCount(2);
  await expect(page.locator('a[href="/api/applications/draft-app/resume-preview.pdf"]')).toHaveAttribute('target','_blank');
  await expect(page.getByRole('button',{name:'Atualizar currículo',exact:true})).toHaveCount(1);
  await page.getByRole('button',{name:'Atualizar currículo',exact:true}).click();
  await expect(page.locator('#message')).toContainText('versão anterior foi preservada');
  expect(data.writes.map(w=>w.path)).toEqual(['/api/applications/draft-app/resume/regenerate']);
});

test('guides a new profile through validation, preferences, saving and a search', async ({ page }) => {
  const runGate = deferred();
  const data = await mockApi(page, { runGate });
  await ready(page, '#overview');
  await page.locator('#getting-started-action').click();
  await expect(page.locator('#profile-progress')).toHaveText('Etapa 1 de 3');
  await page.locator('#profile-next').click();
  await expect(page.locator('#profile-personal')).toBeVisible();
  await expect(page.locator('#candidate-name')).toBeFocused();
  await page.locator('#candidate-name').fill('Pessoa de teste');
  await page.locator('#candidate-email').fill('teste@example.com');
  await page.locator('#candidate-phone').fill('11900000000');
  await page.locator('#candidate-city').fill('São Paulo');
  // Enter continues to the next step instead of saving an incomplete profile.
  await page.locator('#candidate-city').press('Enter');
  await expect(page.locator('#profile-progress')).toHaveText('Etapa 2 de 3');
  await page.locator('#candidate-education').fill('Formação de teste');
  await page.locator('#candidate-skills').fill('Java, SQL');
  await page.locator('#profile-next').click();
  await expect(page.locator('#advanced-preferences')).not.toHaveAttribute('open', '');
  const roles = page.locator('#desiredRoles + details');
  await roles.locator('summary').click();
  await roles.getByRole('checkbox', { name: 'Backend', exact: true }).check();
  await roles.getByRole('textbox', { name: /Nova opção/ }).fill('Analista de sistemas');
  await roles.getByRole('button', { name: 'Adicionar', exact: true }).click();
  await roles.getByRole('button', { name: 'Concluir', exact: true }).click();
  await page.locator('#profile-save').click();
  await expect(page).toHaveURL(/#robot$/);
  await expect(page.locator('#robot-heading')).toBeFocused();
  await expect(page.locator('#robot-heading')).toBeInViewport();
  expect(data.profiles[0].preferences.desiredRoles).toEqual(['Backend', 'Analista de sistemas']);
  expect(data.profiles[0].profile.skills).toEqual(['Java', 'SQL']);
  await expect(page.locator('#message')).toContainText('Perfil salvo');
  await page.locator('#robot-source').selectOption('indeed');
  await expect(page.locator('#source-help')).toContainText('Indeed Brasil');
  await page.locator('#robot-search').click();
  await expect(page.locator('#robot-search')).toHaveText('Procurando vagas…');
  await expect(page.locator('#candidate-select')).toBeDisabled();
  await expect(page.locator('#robot-form')).toHaveAttribute('inert', '');
  runGate.resolve();
  await expect(page).toHaveURL(/#opportunities$/);
  await expect(page.locator('#opportunities-heading')).toBeFocused();
  await expect(page.locator('#opportunities-heading')).toBeInViewport();
  await expect(page.locator('#all-jobs')).toContainText('Backend Java de teste');
  expect(data.writes.slice(-2).map(write => [write.method, write.path])).toEqual([
    ['PUT', '/api/robots/' + candidateId], ['POST', '/api/robots/' + candidateId + '/run']
  ]);
  expect(data.writes.at(-2).body.source).toBe('indeed');
});

test('locks profile changes during a pending save and keeps the submitted identity', async ({ page }) => {
  const gate = deferred();
  const data = await mockApi(page, { profiles: [candidate(), candidate(otherId, 'Outro perfil')], active: candidateId, saveGate: gate });
  await ready(page);
  await page.locator('#candidate-name').fill('Nome atualizado');
  await lastStep(page);
  await page.locator('#profile-save').click();
  await expect(page.locator('#candidate-select')).toBeDisabled();
  await expect(page.locator('#profile-form')).toHaveAttribute('inert', '');
  await expect(page.locator('#new-candidate')).toBeDisabled();
  await expect(page.locator('#profile-save')).toHaveText('Salvando perfil…');
  await page.evaluate(() => { location.hash = 'overview'; });
  await expect(page).toHaveURL(/#profile$/);
  gate.resolve();
  await expect(page).toHaveURL(/#robot$/);
  await expect(page.locator('#candidate-select')).toHaveValue(candidateId);
  expect(data.profiles.find(c => c.id === candidateId).name).toBe('Nome atualizado');
  expect(data.profiles.find(c => c.id === otherId).name).toBe('Outro perfil');
  await page.locator('#candidate-select').selectOption(otherId);
  await expect(page.locator('#candidate-select')).toHaveValue(otherId);
  await expect(page.locator('#candidate-name')).toHaveValue('Outro perfil');
});

test('protects unsaved edits when navigating or changing profiles', async ({ page }) => {
  const data = await mockApi(page, { profiles: [candidate(), candidate(otherId, 'Outro perfil')], active: candidateId });
  await ready(page);
  await page.locator('#candidate-name').fill('Rascunho ainda não salvo');
  await page.locator('nav [data-view="robot"]').click();
  await expect(page.locator('#discard-dialog')).toBeVisible();
  await page.getByRole('button', { name: 'Continuar editando' }).click();
  await expect(page).toHaveURL(/#profile$/);
  await expect(page.locator('#candidate-name')).toHaveValue('Rascunho ainda não salvo');
  await page.locator('#candidate-select').selectOption(otherId);
  await page.getByRole('button', { name: 'Continuar editando' }).click();
  await expect(page.locator('#candidate-select')).toHaveValue(candidateId);
  await page.locator('#candidate-select').selectOption(otherId);
  await page.getByRole('button', { name: 'Descartar alterações' }).click();
  await expect(page.locator('#candidate-name')).toHaveValue('Outro perfil');
  expect(data.writes).toHaveLength(0);
});

test('preserves hidden preferences and supports keyboard selection', async ({ page }) => {
  const data = await mockApi(page, { profiles: [candidate()], active: candidateId });
  await ready(page);
  await lastStep(page);
  await expect(page.locator('#advanced-preferences-count')).toHaveText('1 filtro preenchido');
  const modes = page.locator('#workModes + details');
  await modes.locator('summary').focus();
  await page.keyboard.press('Enter');
  await expect(modes).toHaveAttribute('open', '');
  await modes.getByRole('checkbox', { name: 'Híbrido' }).check();
  await page.keyboard.press('Escape');
  await expect(modes).not.toHaveAttribute('open', '');
  await expect(modes.locator('summary')).toBeFocused();
  await page.locator('#profile-save').click();
  await expect(page).toHaveURL(/#robot$/);
  expect(data.profiles[0].preferences.excludedAreas).toEqual(['QA']);
  expect(data.profiles[0].preferences.workModes).toEqual(['REMOTE', 'HYBRID']);
});

test('loads the active profile even when absent from the first list page', async ({ page }) => {
  await mockApi(page, { profiles: [candidate(), candidate(otherId, 'Outro perfil')], listedProfiles: [candidate(otherId, 'Outro perfil')], active: candidateId });
  await ready(page);
  await expect(page.locator('#candidate-select')).toHaveValue(candidateId);
  await expect(page.locator('#candidate-name')).toHaveValue('Pessoa de teste');
});

test('keeps edits after a save failure and allows retrying', async ({ page }) => {
  const data = await mockApi(page, { profiles: [candidate()], active: candidateId });
  const failedSave = route => route.request().method() === 'PUT'
    ? route.fulfill({ status: 503, json: { detail: 'Serviço indisponível no teste.' } }) : route.fallback();
  await page.route('**/api/candidates/' + candidateId, failedSave);
  await ready(page);
  await page.locator('#candidate-name').fill('Edição preservada');
  await lastStep(page);
  await page.locator('#profile-save').click();
  await expect(page.locator('#message')).toContainText('Serviço indisponível');
  await expect(page.locator('#profile-save')).toBeEnabled();
  await expect(page.locator('#candidate-select')).toBeEnabled();
  await expect(page.locator('#candidate-name')).toHaveValue('Edição preservada');
  await expect(page.locator('#profile-save-status')).toContainText('ainda não salvas');
  await page.unroute('**/api/candidates/' + candidateId, failedSave);
  await page.locator('#profile-save').click();
  await expect(page).toHaveURL(/#robot$/);
  expect(data.profiles[0].name).toBe('Edição preservada');
});

test('opens advanced filters to reveal an invalid field before saving', async ({ page }) => {
  const data = await mockApi(page, { profiles: [candidate()], active: candidateId });
  await ready(page);
  await lastStep(page);
  await page.locator('#advanced-preferences > summary').click();
  await page.locator('#minimum-score').fill('101');
  await page.locator('#advanced-preferences > summary').click();
  await page.locator('#profile-save').click();
  await expect(page.locator('#advanced-preferences')).toHaveAttribute('open', '');
  await expect(page.locator('#minimum-score')).toBeFocused();
  expect(data.writes).toHaveLength(0);
});

test('only offers LinkedIn and Indeed and reports blocked collection without demo jobs', async ({ page }) => {
  const data = await mockApi(page, { profiles: [candidate()], active: candidateId });
  data.robot.source = 'demo'; // A stale browser response must not restore the removed option.
  await page.route('**/api/robots/' + candidateId + '/run', route => route.fulfill({ status: 503, json: { detail: 'linkedin: verificação humana. indeed: acesso bloqueado.' } }));
  await ready(page, '#robot');
  expect(await page.locator('#robot-source option').evaluateAll(options => options.map(option => option.value))).toEqual(['linkedin_indeed', 'linkedin', 'indeed']);
  await expect(page.locator('#robot-source')).toHaveValue('linkedin_indeed');
  await expect(page.locator('#fill-demo')).toHaveCount(0);
  await page.locator('#robot-search').click();
  await expect(page.locator('#message')).toContainText('verificação humana');
  await expect(page.locator('#message')).toContainText('acesso bloqueado');
  await expect(page.locator('#candidate-select')).toBeEnabled();
  await expect(page.locator('#all-jobs .job-card')).toHaveCount(0);
  await expect(page).toHaveURL(/#robot$/);
});

test('makes partial collection failures visible next to successful results', async ({ page }) => {
  const data = await mockApi(page, { profiles: [candidate()], active: candidateId });
  data.robot.lastError = 'indeed: acesso bloqueado';
  await ready(page, '#robot');
  await page.locator('#robot-search').click();
  await expect(page).toHaveURL(/#opportunities$/);
  await expect(page.locator('#all-jobs')).toContainText('Backend Java de teste');
  await expect(page.locator('#message')).toContainText('Busca parcial');
  await expect(page.locator('#message')).toContainText('indeed: acesso bloqueado');
});

test('lets the user prepare, confirm and discard manual platform access', async ({ page }) => {
  await page.addInitScript(() => { navigator.clipboard.writeText = async value => { window.testCopiedPassword = value; }; });
  const data = await mockApi(page, { profiles: [candidate()], active: candidateId });
  await ready(page, '#robot');
  await page.locator('[data-browser-action="open"]').click();
  await expect(page.locator('#browser-state')).toContainText('Aguardando seu acesso manual');
  await expect(page.locator('#browser-viewer')).toBeVisible();
  await expect(page.locator('#browser-viewer')).toHaveAttribute('href', /localhost:7900/);
  await expect(page.locator('#robot-search')).toBeDisabled();
  await page.locator('#browser-copy-password').click();
  await expect(page.locator('#message')).toContainText('Senha do visualizador copiada');
  expect(await page.evaluate(() => window.testCopiedPassword)).toBe('test-only-viewer-password');
  await page.locator('[data-browser-action="ready"]').click();
  await expect(page.locator('#browser-state')).toContainText('Disponível');
  await expect(page.locator('#robot-search')).toBeEnabled();
  await page.locator('[data-browser-action="close"]').click();
  await expect(page.locator('#browser-state')).toContainText('não iniciado');
  await expect(page.locator('#browser-viewer')).toBeHidden();
  expect(data.writes.map(write => write.path)).toEqual(['/api/browser/open','/api/browser/ready','/api/browser/close']);
});

test('keeps a denied session paused after an unsuccessful manual confirmation', async ({ page }) => {
  const data = await mockApi(page, { profiles: [candidate()], active: candidateId });
  data.browser.state = 'MANUAL';
  await page.route('**/api/browser/ready', route => route.fulfill({status:409,json:{detail:'A plataforma ainda mostra bloqueio. Conclua o acesso manualmente.'}}));
  await ready(page, '#robot');
  await expect(page.locator('[data-browser-action="ready"]')).toBeEnabled();
  await page.locator('[data-browser-action="ready"]').click();
  await expect(page.locator('#message')).toContainText('ainda mostra bloqueio');
  await expect(page.locator('#robot-search')).toBeDisabled();
  await expect(page.locator('#browser-state')).toContainText('Aguardando seu acesso manual');
});

test('saving settings does not search and periodic search uses the displayed source', async ({ page }) => {
  const data = await mockApi(page, { profiles: [candidate()], active: candidateId });
  await ready(page, '#robot');
  await page.locator('#robot-source').selectOption('linkedin');
  await page.getByRole('button', { name: 'Salvar ajustes', exact: true }).click();
  await expect(page.locator('#message')).toContainText('Ajustes salvos');
  expect(data.writes.map(write => write.method)).toEqual(['PUT']);
  await page.locator('#robot-source').selectOption('indeed');
  await page.locator('.scheduled-controls summary').click();
  await page.locator('[data-robot-action="start"]').click();
  await expect(page.locator('#robot-state')).toHaveText('Em busca');
  expect(data.writes.at(-2).body.source).toBe('indeed');
  expect(data.writes.at(-1).path).toBe('/api/robots/' + candidateId + '/start');
});

for(const width of [320, 390, 768, 1440]) {
  test('keeps onboarding and navigation usable at ' + width + 'px', async ({ page }) => {
    await page.setViewportSize({ width, height: 850 });
    await mockApi(page, { profiles: [candidate()], active: candidateId });
    await ready(page, '#overview');
    for(const view of ['overview', 'profile', 'robot', 'opportunities', 'applications']) {
      await page.locator('nav [data-view="' + view + '"]').click();
      await expect(page.locator('#view-' + view)).toBeVisible();
      await expect(page.locator('#view-' + view + ' h1')).toBeInViewport();
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    }
    await page.locator('nav [data-view="profile"]').click();
    await lastStep(page);
    await expect(page.locator('#profile-save')).toBeInViewport();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  });
}
