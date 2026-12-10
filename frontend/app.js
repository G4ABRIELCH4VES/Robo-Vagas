import { initCheckboxSelects, setCheckboxValues, resetCheckboxSelects, closeCheckboxSelects } from './multiselect.js';
import { ProfileWizard } from './profile-wizard.js';
import { BrowserAccess } from './browser-access.js';

initCheckboxSelects();
const $ = (selector) => document.querySelector(selector);
const state = { candidateId: localStorage.getItem('jobhunter.candidate') || '', candidates: [], analyses: [], applications: [], robot: null, view:'overview', loading:true, saving:false, robotBusy:false, searching:false };
const profileWizard = new ProfileWizard($('#profile-form'));
const browserAccess = new BrowserAccess({api,onMessage:message,onChange:syncControls});
const labels = { overview:'Visão geral', opportunities:'Oportunidades', applications:'Candidaturas', profile:'Meu perfil', robot:'Meu robô' };
const statusLabels = { AWAITING_ACTION:'Aguardando sua ação', SUBMITTING:'Envio em andamento', SUBMISSION_UNKNOWN:'Confirmar envio na plataforma', SENT:'Enviada', INTERVIEW:'Em entrevista', REJECTED:'Não selecionada', HIRED:'Contratado', WITHDRAWN:'Retirada' };
const robotLabels = { PAUSED:'Pausado', RUNNING:'Em busca', STOPPED:'Encerrado' };
const modeLabels = { REMOTE:'Remoto', HYBRID:'Híbrido', ONSITE:'Presencial', UNSPECIFIED:'Não informada' };
const esc = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const date = (value) => value ? new Intl.DateTimeFormat('pt-BR', {dateStyle:'short', timeStyle:'short'}).format(new Date(value)) : 'Ainda não executado';
const csv = (value) => value.split(',').map(s => s.trim()).filter(Boolean);
const lines = (value) => value.split('\n').map(s => s.trim()).filter(Boolean);
const blocks = value => String(value||'').split(/\r?\n\s*\r?\n/).map(s=>s.trim()).filter(Boolean);
function safeUrl(value) { try { const u=new URL(value); return ['https:','http:'].includes(u.protocol) ? u.href : '#'; } catch { return '#'; } }

async function api(path, options={}) {
  let response;
  try { response = await fetch(path, { ...options, headers:{'Content-Type':'application/json',...options.headers} }); }
  catch { throw new Error('Não foi possível conectar aos serviços. Verifique se o Docker está em execução.'); }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const error=new Error((body.detail || 'Não foi possível concluir a operação.') + (body.errors ? ' '+body.errors.join('; ') : ''));
    error.status=response.status;
    throw error;
  }
  return response.status===204 ? null : response.json();
}
function message(text, error=false) {
  const el=$('#message'); el.textContent=text; el.hidden=false; el.classList.toggle('error',error);
  if(error) el.scrollIntoView({behavior:'smooth',block:'nearest'});
}
async function action(button, task) {
  if(button?.disabled) return;
  if(button) button.disabled=true;
  try { await task(); } catch(error) { message(error.message,true); }
  finally { if(button) button.disabled=false; syncControls(); }
}
async function route() {
  closeCheckboxSelects();
  const view=location.hash.slice(1) || 'overview';
  const selected=Object.hasOwn(labels,view) ? view : 'overview';
  if(state.saving && selected!=='profile') { history.replaceState(null,'','#profile'); return; }
  if(state.view==='profile' && selected!=='profile' && profileWizard.dirty) {
    if(!await profileWizard.confirmDiscard()) { history.replaceState(null,'','#profile'); return; }
    fillProfile(state.candidates.find(c=>c.id===state.candidateId));
    if(selected!==(location.hash.slice(1)||'overview')) return;
  }
  const changed=state.view!==selected;
  state.view=selected;
  document.querySelectorAll('.view').forEach(el => el.hidden=el.id!=='view-'+selected);
  document.querySelectorAll('[data-view]').forEach(el => {
    const active=el.dataset.view===selected;
    el.classList.toggle('active',active);
    if(active) el.setAttribute('aria-current','page');
    else el.removeAttribute('aria-current');
  });
  $('#page-label').textContent=labels[selected];
  document.title=labels[selected]+' · JobHunter';
  if(selected==='robot') { renderRobot(true); browserAccess.refresh(); }
  if(changed) {
    const heading=$('#view-'+selected+' h1');
    heading.tabIndex=-1; heading.focus({preventScroll:true});
    window.scrollTo(0,0);
  }
}
window.addEventListener('hashchange',route);
$('.skip-link').addEventListener('click',event=>{
  event.preventDefault();
  $('#main-content').focus();
});
function empty(title, description, link='#profile', linkLabel='Configurar meu perfil') {
  return '<div class="empty"><div class="empty-icon">↗</div><h3>'+esc(title)+'</h3><p>'+esc(description)+'</p><a class="button secondary" href="'+link+'">'+esc(linkLabel)+'</a></div>';
}
function jobCard(a) {
  const j=a.job;
  return '<article class="job-card"><div class="card-top"><div class="company-avatar">'+esc(j.company.charAt(0))+'</div><div><div class="company-name">'+esc(j.company)+'</div><div class="source-tag">'+esc(j.source).toUpperCase()+'</div></div><span class="score '+(!a.selected && a.decision==='DISCARDED'?'discarded':'')+'">'+a.score+'% cobertura</span></div><h3>'+esc(j.title)+'</h3><div class="job-meta"><span>⌖ '+esc(j.location)+'</span><span>·</span><span>'+esc(modeLabels[j.workMode]||j.workMode)+'</span><span>·</span><span>'+esc(({ESTAGIO:'Estágio',JUNIOR:'Júnior',PLENO:'Pleno',SENIOR:'Sênior',LEAD:'Liderança',UNSPECIFIED:'Não informada'})[j.seniority]||j.seniority)+'</span></div><div class="tags">'+(j.requirements.length ? j.requirements.slice(0,4) : [j.area]).map(s=>'<span class="tag">'+esc(s)+'</span>').join('')+'</div><div class="card-bottom"><small>'+(a.decision==='SELECTED'?'Dentro das suas preferências':'Descartada pelas regras')+'</small><button data-analysis="'+esc(j.id)+'">Ver oportunidade ↗</button></div></article>';
}
function renderJobs() {
  const selected=state.analyses.filter(a=>a.decision==='SELECTED');
  $('#selected-count').textContent=selected.length;
  $('#overview-jobs').innerHTML=selected.length ? selected.slice(0,4).map(jobCard).join('') : !state.candidateId
    ? empty('Seu próximo passo começa pelo perfil','Cadastre seu perfil e execute uma busca para encontrar oportunidades.')
    : state.robot?.lastRun
      ? empty('Nenhuma vaga selecionada','Consulte as análises descartadas em Oportunidades ou ajuste suas preferências para uma nova busca.','#opportunities','Ver análises')
      : empty('Seu perfil está pronto para a busca','Escolha uma fonte para encontrar as primeiras oportunidades.','#robot','Fazer primeira busca');
  const query=$('#job-search').value.toLocaleLowerCase('pt-BR');
  const decision=$('#decision-filter').value;
  const filtered=state.analyses.filter(a=>(decision==='ALL'||a.decision===decision) && (a.job.title+' '+a.job.company).toLocaleLowerCase('pt-BR').includes(query));
  $('#all-jobs').innerHTML=filtered.length ? filtered.map(jobCard).join('') : empty('Nenhuma oportunidade neste filtro',state.analyses.length?'Limpe o texto de busca ou escolha “Todas as análises” em Decisão para consultar também as vagas descartadas.':'Execute uma busca para encontrar as primeiras oportunidades.','#robot','Configurar busca');
}
function renderApplications() {
  $('#nav-count').textContent=state.applications.length;
  $('#application-list').innerHTML=state.applications.length ? state.applications.map(a=>'<article class="panel application-card"><div class="company-avatar">'+esc(a.company.charAt(0))+'</div><div class="app-info"><h3>'+esc(a.title)+'</h3><p>'+esc(a.company)+' · '+a.score+'% de cobertura</p>'+(a.submissionNote?'<p>'+esc(a.submissionNote)+'</p>':'')+'</div><span class="status-tag">'+esc(statusLabels[a.status])+'</span><div class="app-actions"><a class="button secondary" href="/api/applications/'+esc(a.id)+'/resume-preview.pdf" target="_blank" rel="noopener noreferrer">Prévia com dados atuais ↗</a>'+(a.status==='AWAITING_ACTION'?'<button class="button secondary" data-regenerate="'+esc(a.id)+'">Atualizar currículo</button>':'')+''+(a.status==='AWAITING_ACTION' && state.candidates.find(c=>c.id===state.candidateId)?.preferences.automaticApplications?'<button class="button secondary" data-submit="'+esc(a.id)+'">Tentar envio automático</button>':'')+'<a class="button secondary" href="/api/applications/'+esc(a.id)+'/resume.pdf" download>↓ Currículo PDF</a><button class="button secondary" data-history="'+esc(a.id)+'">Histórico</button><button class="button secondary" data-status="'+esc(a.id)+'">Atualizar</button>'+'<a class="button primary" href="'+esc(safeUrl(a.url))+'" target="_blank" rel="noopener noreferrer">Abrir vaga ↗</a>'+'</div></article>').join('') : empty('Uma candidatura de cada vez','As vagas selecionadas ganham um currículo personalizado e aparecem aqui.','#robot','Executar primeira busca');
}
function renderRobot(config=false) {
  const r=state.robot;
  const preferences=state.candidates.find(c=>c.id===state.candidateId)?.preferences;
  $('#robot-search-summary').textContent=preferences
    ? (preferences.careerTracks?.length ? 'Trilhas: '+preferences.careerTracks.map(track=>({BACKEND_JAVA_PYTHON:'Backend Java/Python: estágio e júnior',CYBERSECURITY_INTERNSHIP:'Cibersegurança: estágio',DATA_INTERNSHIP:'Dados: estágio'})[track]).join('; ')+'. ' : '')+'Cargos adicionais: '+(preferences.desiredRoles?.join(', ')||'sem restrição')
      +'. Palavras-chave: '+(preferences.desiredKeywords?.join(', ')||'sem restrição')
      +'. Local da coleta: '+(preferences.locations[0]||(preferences.careerTracks?.length?'sem restrição':state.candidates.find(c=>c.id===state.candidateId).city))+'. Áreas adicionais: '+(preferences.interestAreas.join(', ')||'sem restrição')+'.'
    : 'Cadastre seu perfil para definir as vagas desejadas.';
  $('#robot-state').textContent=robotLabels[r?.state] || 'Pausado';
  $('#robot-description').textContent=r?.lastError || (r?.state==='RUNNING' ? 'Próximo ciclo: '+date(r.nextRun) : 'Última busca: '+date(r?.lastRun));
  if(config && r) { $('#robot-source').value=['linkedin','indeed','linkedin_indeed'].includes(r.source)?r.source:'linkedin_indeed'; $('#robot-interval').value=r.intervalMinutes; }
  renderSourceHelp();
}
function renderSourceHelp() {
  const source=$('#robot-source').value;
  $('#source-help').textContent={linkedin:'Consulta as vagas públicas do LinkedIn com Selenium, usando cargos, palavras-chave e localização do seu perfil.',indeed:'Consulta as vagas públicas do Indeed Brasil com Selenium, usando os critérios do seu perfil.',linkedin_indeed:'Consulta LinkedIn e Indeed com Selenium. Se uma fonte falhar, mostra os resultados da outra e informa a falha.'}[source]+' A busca pode levar alguns minutos. Login obrigatório, CAPTCHA ou bloqueios serão informados na tela.';
}
function renderGuidance() {
  const hasProfile=Boolean(state.candidateId), searched=Boolean(state.robot?.lastRun), hasResults=state.analyses.some(a=>a.decision==='SELECTED');
  const next=!hasProfile?{href:'#profile',label:'Criar meu perfil →',description:'Comece pelo seu perfil. Vamos orientar você em três etapas.'}:!searched?{href:'#robot',label:'Fazer primeira busca →',description:'Seu perfil está salvo. Agora escolha uma fonte e faça a primeira busca.'}:{href:'#opportunities',label:'Ver oportunidades →',description:hasResults?'Sua busca já tem resultados. Revise as vagas e os currículos preparados.':'Sua busca foi executada. Consulte as análises ou ajuste os filtros para ampliar as oportunidades.'};
  for(const selector of ['#overview-primary-action','#getting-started-action']) { $(selector).href=next.href; $(selector).textContent=next.label; }
  $('#getting-started-description').textContent=next.description;
  $('#robot-next-step p').textContent=!hasProfile?'Cadastre e salve seu perfil antes de buscar vagas. Use o botão “Escolher tipos de vaga” acima.':searched?'Para uma nova busca, confira a fonte e clique em salvar e buscar vagas.':'Confira seu perfil e escolha LinkedIn, Indeed ou as duas plataformas para procurar vagas reais.';
  for(const [id,done] of [['guide-profile',hasProfile],['guide-search',searched],['guide-results',state.applications.length>0]]) $('#'+id).classList.toggle('is-complete',done);
}
function syncControls() {
  const busy=state.loading||state.saving||state.robotBusy||browserAccess.busy;
  $('#candidate-select').disabled=busy;
  $('#new-candidate').disabled=busy;
  $('#new-candidate').hidden=!state.candidateId;
  profileWizard.setBusy(state.saving||state.loading);
  $('#profile-save').disabled=busy;
  $('#robot-form').inert=busy||!state.candidateId;
  $('#robot-form').setAttribute('aria-busy',String(busy));
  $('#robot-search').textContent=state.searching?'Procurando vagas…':'Salvar e buscar vagas →';
  $('#robot-search').disabled=busy||browserAccess.waiting||!state.candidateId;
  browserAccess.setBusy(state.loading||state.saving||state.robotBusy);
  for(const button of document.querySelectorAll('.run-button')) {
    button.disabled=busy||!state.candidateId||(browserAccess.waiting&&state.robot?.source.startsWith('linkedin'))||(browserAccess.waiting&&state.robot?.source==='indeed');
    button.textContent=state.searching?'Procurando vagas…':'Buscar vagas agora';
    button.setAttribute('aria-busy',String(state.searching));
  }
}
function renderAdvancedCount() {
  const names=['interestAreas','excludedAreas','locations','seniorities'];
  const count=names.filter(name=>$('#profile-form').elements.namedItem(name).selectedOptions.length>0).length+(Number($('#minimum-score').value)!==60?1:0)+($('#automatic-applications').checked?1:0);
  $('#advanced-preferences-count').textContent=count?(count===1?'1 filtro preenchido':count+' filtros preenchidos'):'opcional';
}
function render() {
  $('#metric-scanned').textContent=state.robot?.lastScanned || 0;
  $('#metric-selected').textContent=state.robot?.lastSelected || 0;
  $('#metric-applications').textContent=state.applications.length;
  $('#metric-state').textContent=robotLabels[state.robot?.state] || 'Pausado';
  $('#metric-last-run').textContent=state.robot?.lastRun ? 'Última busca: '+date(state.robot.lastRun) : 'Aguardando a primeira busca';
  renderJobs(); renderApplications(); renderRobot(); renderGuidance(); syncControls();
}
function fillProfile(c) {
  const form=$('#profile-form'); form.reset();
  resetCheckboxSelects(form);
  profileWizard.reset();
  for(const details of form.querySelectorAll('.profile-optional')) details.open=false;
  if(!c) { renderAdvancedCount(); return; }
  const values={...c,...c.profile,...c.preferences};
  for(const [key,value] of Object.entries(values)) {
    const input=form.elements.namedItem(key);
    if(!input) continue;
    if(input.type==='checkbox') input.checked=Boolean(value);
    else if(input.multiple) setCheckboxValues(input,value);
    else if(Array.isArray(value)) input.value=value.join(['experiences','projects'].includes(key)?'\n\n':['certifications','languages','links'].includes(key)?'\n':', ');
    else input.value=value ?? '';
  }
  renderAdvancedCount();
}
function renderCandidateSelector() {
  $('#candidate-select').innerHTML=state.candidates.length ? state.candidates.map(c=>'<option value="'+esc(c.id)+'">'+esc(c.name)+'</option>').join('') : '<option value="">Cadastre seu perfil</option>';
  $('#candidate-select').value=state.candidateId;
}
async function loadCandidates() {
  state.candidates=await api('/api/candidates');
  if(state.candidateId && !state.candidates.some(c=>c.id===state.candidateId)) {
    try { state.candidates.unshift(await api('/api/candidates/'+state.candidateId)); }
    catch(error) { if(error.status!==404) throw error; }
  }
  if(!state.candidates.some(c=>c.id===state.candidateId)) state.candidateId=state.candidates[0]?.id || '';
  localStorage.setItem('jobhunter.candidate',state.candidateId);
  renderCandidateSelector();
  fillProfile(state.candidates.find(c=>c.id===state.candidateId));
}
async function refresh() {
  const id=state.candidateId;
  if(!id) { state.robot=null;state.analyses=[];state.applications=[];render();return; }
  const [robot,analyses,applications]=await Promise.all([
    api('/api/robots/'+id),api('/api/robots/'+id+'/analyses'),api('/api/applications?candidateId='+id)
  ]);
  if(state.candidateId!==id) return;
  Object.assign(state,{robot,analyses:analyses.filter(a=>a.job.source!=='demo'),applications:applications.filter(a=>a.source!=='demo')});render();
}
function requireCandidate() {
  if(!state.candidateId) { location.hash='profile'; throw new Error('Cadastre e salve seu perfil antes de executar a busca.'); }
  return state.candidateId;
}
$('#candidate-select').addEventListener('change',()=>action(null,async()=>{
  const requestedId=$('#candidate-select').value;
  if(!await profileWizard.confirmDiscard()) { $('#candidate-select').value=state.candidateId; return; }
  state.candidateId=requestedId;localStorage.setItem('jobhunter.candidate',state.candidateId);
  fillProfile(state.candidates.find(c=>c.id===state.candidateId));await refresh();renderRobot(true);
}));
$('#profile-form').addEventListener('submit',event=>{
  event.preventDefault();
  if(state.loading||state.saving||state.robotBusy) return;
  if(profileWizard.current<2) { profileWizard.goTo(profileWizard.current+1); return; }
  if(!profileWizard.validateAll()) return;
  action(event.submitter,async()=>{
    const form=new FormData(event.currentTarget);
    const submittedId=state.candidateId;
    const payload={name:form.get('name'),email:form.get('email'),phone:form.get('phone'),city:form.get('city'),
      profile:{summary:form.get('summary'),languages:lines(form.get('languages')),links:lines(form.get('links')),education:form.get('education'),skills:csv(form.get('skills')),qualities:csv(form.get('qualities')),experiences:blocks(form.get('experiences')),projects:blocks(form.get('projects')),certifications:lines(form.get('certifications'))},
      preferences:{careerTracks:form.getAll('careerTracks'),desiredRoles:form.getAll('desiredRoles'),desiredKeywords:form.getAll('desiredKeywords'),interestAreas:form.getAll('interestAreas'),excludedAreas:form.getAll('excludedAreas'),locations:form.getAll('locations'),workModes:form.getAll('workModes'),seniorities:form.getAll('seniorities'),minimumScore:Number(form.get('minimumScore')),automaticApplications:form.get('automaticApplications')==='on'}};
    state.saving=true; syncControls();
    try {
      const candidate=await api('/api/candidates'+(submittedId?'/'+submittedId:''),{method:submittedId?'PUT':'POST',body:JSON.stringify(payload)});
      state.candidateId=candidate.id;
      localStorage.setItem('jobhunter.candidate',candidate.id);
      state.candidates=[candidate,...state.candidates.filter(c=>c.id!==candidate.id)];
      renderCandidateSelector(); fillProfile(candidate);
      state.saving=false; syncControls();
      location.hash='robot';
      try { await refresh(); renderRobot(true); message('Perfil salvo. Agora escolha onde procurar e clique em salvar e buscar vagas.'); }
      catch(error) { message('Seu perfil foi salvo. A busca ainda não está disponível: '+error.message,true); }
    } finally { state.saving=false; syncControls(); }
  });
});
$('#profile-form').addEventListener('change',renderAdvancedCount);
$('#new-candidate').addEventListener('click',async()=>{
  if(!await profileWizard.confirmDiscard()) return;
  state.candidateId='';localStorage.removeItem('jobhunter.candidate');$('#candidate-select').value='';
  state.robot=null;state.analyses=[];state.applications=[];
  fillProfile(null);render();message('Preencha e salve o novo candidato.');
});
function robotConfiguration() {
  const interval=$('#robot-interval');
  if(!interval.checkValidity()) {
    interval.closest('details').open=true;
    interval.reportValidity();
    return null;
  }
  return {source:$('#robot-source').value,intervalMinutes:Number(interval.value)};
}
async function robotActivity(task, searching=false) {
  if(state.robotBusy||state.saving||state.loading) return;
  const id=requireCandidate();
  state.robotBusy=true; state.searching=searching; syncControls();
  try { await task(id); }
  finally { state.robotBusy=false; state.searching=false; syncControls(); browserAccess.refresh(); }
}
async function searchNow(configuration) {
  await robotActivity(async id=>{
    if(configuration) await api('/api/robots/'+id,{method:'PUT',body:JSON.stringify(configuration)});
    else if(state.robot?.state==='STOPPED') await api('/api/robots/'+id+'/pause',{method:'POST'});
    await api('/api/robots/'+id+'/run',{method:'POST'});
    await refresh();
    $('#decision-filter').value='SELECTED'; $('#job-search').value=''; renderJobs();
    if(!profileWizard.dirty) location.hash='opportunities';
    message((state.robot.lastError?'Busca parcial: ':'Busca concluída: ')+state.robot.lastScanned+' vagas analisadas e '+state.robot.lastSelected+' selecionadas. Revise as oportunidades e acompanhe os currículos em Candidaturas.'+(state.robot.lastError?' Atenção: '+state.robot.lastError:''),Boolean(state.robot.lastError));
  },true);
}
$('#robot-form').noValidate=true;
$('#robot-form').addEventListener('submit',event=>{
  event.preventDefault();
  const configuration=robotConfiguration(); if(!configuration) return;
  const saveOnly=event.submitter?.value==='save';
  action(event.submitter,async()=>{
    if(!saveOnly) { await searchNow(configuration); return; }
    await robotActivity(async id=>{
      await api('/api/robots/'+id,{method:'PUT',body:JSON.stringify(configuration)});
      await refresh();renderRobot(true);message('Ajustes salvos. Para procurar agora, clique em salvar e buscar vagas. As buscas periódicas estão pausadas.');
    });
  });
});
document.querySelectorAll('[data-robot-action]').forEach(button=>button.addEventListener('click',()=>action(button,async()=>{
  const command=button.dataset.robotAction;
  const configuration=command==='start'?robotConfiguration():null;
  if(command==='start'&&!configuration) return;
  await robotActivity(async id=>{
    if(configuration) await api('/api/robots/'+id,{method:'PUT',body:JSON.stringify(configuration)});
    await api('/api/robots/'+id+'/'+command,{method:'POST'});
    await refresh();renderRobot(true);message('Robô '+robotLabels[state.robot.state].toLowerCase()+'.');
  });
})));
document.querySelectorAll('.run-button').forEach(button=>button.addEventListener('click',()=>action(button,()=>searchNow())));
$('#robot-source').addEventListener('change',renderSourceHelp);
$('#job-search').addEventListener('input',renderJobs);
$('#decision-filter').addEventListener('change',renderJobs);
$('#reanalyze-jobs').addEventListener('click',event=>action(event.currentTarget,async()=>{
  const id=requireCandidate();
  await api('/api/robots/'+id+'/reanalyze',{method:'POST'});
  await refresh();
  $('#decision-filter').value='ALL'; renderJobs(); location.hash='opportunities';
  message('Catálogo reavaliado: '+state.robot.lastScanned+' vagas e '+state.robot.lastSelected+' selecionadas. A coleta nos sites não foi repetida.');
}));
function dialog(title,body) { $('#dialog-title').textContent=title;$('#dialog-body').innerHTML=body; if(!$('#detail-dialog').open) $('#detail-dialog').showModal(); }
$('#close-dialog').addEventListener('click',()=>$('#detail-dialog').close());
$('#detail-dialog').addEventListener('click',event=>{if(event.target===$('#detail-dialog')) {const r=event.target.getBoundingClientRect();if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom) event.target.close();}});
document.addEventListener('click',event=>{
  const regenerateButton=event.target.closest('[data-regenerate]');
  if(regenerateButton) action(regenerateButton,async()=>{
    await api('/api/applications/'+regenerateButton.dataset.regenerate+'/resume/regenerate',{method:'POST'});
    await refresh();
    message('Currículo atualizado. A versão anterior foi preservada; nenhum envio foi realizado.');
  });
  const submitButton=event.target.closest('[data-submit]');
  if(submitButton) action(submitButton,async()=>{
    await api('/api/applications/'+submitButton.dataset.submit+'/submit',{method:'POST'});
    await refresh();
    await browserAccess.refresh();
    message('Tentativa concluída. Confira o status e o histórico da candidatura.');
  });
  const analysisButton=event.target.closest('[data-analysis]');
  if(analysisButton) {
    const a=state.analyses.find(a=>a.job.id===analysisButton.dataset.analysis);if(!a)return;
    dialog(a.job.title,'<p><strong>'+esc(a.job.company)+'</strong> · '+a.score+'% de cobertura</p><p>'+esc(a.reason)+'</p><h3>Descrição da vaga</h3><p>'+esc(a.job.description)+'</p><h3>Correspondências encontradas</h3><p>'+esc(a.matchedRequirements.join(', ')||'Nenhuma correspondência registrada.')+'</p><h3>Não encontrados</h3><p>'+esc(a.missingRequirements.join(', ')||'Nenhum item registrado.')+'</p><p class="hint">'+('Origem: '+esc(a.job.source))+'</p>');
  }
  const historyButton=event.target.closest('[data-history]');
  if(historyButton) action(historyButton,async()=>{
    const events=await api('/api/applications/'+historyButton.dataset.history+'/history');
    dialog('Histórico da candidatura',events.map(h=>'<div class="history-event"><strong>'+esc(statusLabels[h.status]||h.status)+'</strong><small>'+esc(date(h.at))+'</small><p>'+esc(h.note)+'</p></div>').join(''));
  });
  const statusButton=event.target.closest('[data-status]');
  if(statusButton) {
    const a=state.applications.find(a=>a.id===statusButton.dataset.status);if(!a)return;
    const transitions={SUBMITTING:['SUBMISSION_UNKNOWN'],SUBMISSION_UNKNOWN:['SENT','WITHDRAWN'],AWAITING_ACTION:['SENT','WITHDRAWN'],SENT:['INTERVIEW','REJECTED','HIRED','WITHDRAWN'],INTERVIEW:['REJECTED','HIRED','WITHDRAWN']};
    const next=transitions[a.status]||[];
    if(!next.length){message('Esta candidatura já está encerrada.');return;}
    dialog('Atualizar candidatura','<form id="status-form" data-id="'+esc(a.id)+'"><div class="form-grid"><label class="full">Novo status<select name="status">'+next.map(s=>'<option value="'+s+'">'+esc(statusLabels[s])+'</option>').join('')+'</select></label><label class="full">Comprovante ou referência do envio manual<textarea name="receipt" maxlength="2000" rows="2"></textarea></label><label class="full">Observação<textarea name="note" maxlength="2000" rows="2"></textarea></label><button class="button primary full" type="submit">Registrar atualização</button></div><p class="hint">Marcar como enviada registra um envio que você já realizou. Não envia dados à empresa.</p></form>');
  }
});
document.addEventListener('submit',event=>{
  if(event.target.id!=='status-form')return;
  event.preventDefault();const form=event.target;
  action(event.submitter,async()=>{
    const values=Object.fromEntries(new FormData(form));
    if(values.status==='SENT'&&!values.receipt.trim()) throw new Error('Informe o comprovante do envio manual.');
    await api('/api/applications/'+form.dataset.id+'/status',{method:'PATCH',body:JSON.stringify(values)});
    $('#detail-dialog').close();await refresh();message('Histórico atualizado.');
  });
});
route();render();
await action(null,async()=>{
  try { await loadCandidates();await refresh();renderRobot(true); }
  finally { state.loading=false;syncControls(); }
});
setInterval(()=>{if(state.candidateId&&!document.hidden) refresh().catch(error=>message(error.message,true));},15000);
setInterval(()=>{if(state.view==='robot'&&!document.hidden) browserAccess.refresh();},5000);

