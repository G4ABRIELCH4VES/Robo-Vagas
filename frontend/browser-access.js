export class BrowserAccess {
  constructor({ api, onMessage, onChange }) {
    this.api = api;
    this.onMessage = onMessage;
    this.onChange = onChange;
    this.snapshot = null;
    this.busy = false;
    this.externalBusy = false;
    this.revision = 0;
    document.querySelectorAll('[data-browser-action]').forEach(button => {
      button.addEventListener('click', () => this.request(button.dataset.browserAction));
    });
    document.querySelector('#browser-copy-password').addEventListener('click', async () => {
      try {
        const result = await this.api('/api/browser/viewer-password');
        await navigator.clipboard.writeText(result.password);
        this.onMessage('Senha do visualizador copiada. Cole na janela do navegador quando for solicitada.');
      } catch (error) { this.onMessage('Não foi possível copiar a senha do visualizador. Consulte SELENIUM_VNC_PASSWORD em .env. ' + error.message, true); }
    });
    this.render();
  }

  get waiting() { return this.snapshot?.state === 'MANUAL'; }

  setBusy(value) { this.externalBusy = value; this.render(); }

  async refresh() {
    if (this.busy || this.refreshing) return;
    this.refreshing = true;
    const revision = this.revision;
    try {
      const snapshot = await this.api('/api/browser');
      if (revision === this.revision) { this.snapshot = snapshot; this.render(); this.onChange(); }
    } catch {
      if (revision === this.revision) document.querySelector('#browser-state').textContent = 'Não foi possível consultar o navegador. Tente preparar o acesso novamente.';
    } finally { this.refreshing = false; }
  }

  async request(command) {
    if (this.busy || this.externalBusy) return;
    this.busy = true;
    this.revision++;
    this.render(); this.onChange();
    try {
      this.snapshot = await this.api('/api/browser/' + command, { method: 'POST' });
      this.onMessage({open:'Navegador preparado. Abra a janela abaixo, acesse LinkedIn e Indeed normalmente e conclua o login ou a verificação solicitada.',ready:'Sessão liberada por você. Agora clique em salvar e buscar vagas para tentar a coleta.',close:'Navegador encerrado. A sessão de acesso foi descartada.'}[command]);
    } catch (error) { this.onMessage(error.message, true); }
    finally { this.busy = false; this.render(); this.onChange(); }
  }

  render() {
    const snapshot = this.snapshot;
    const labels = { CLOSED:'Navegador não iniciado', MANUAL:'Aguardando seu acesso manual', READY:'Disponível para uma nova busca' };
    const minutes = snapshot?.remainingSeconds ? ' · expira em cerca de ' + Math.ceil(snapshot.remainingSeconds / 60) + ' min' : '';
    document.querySelector('#browser-state').textContent = this.busy ? 'Preparando navegador…' : (labels[snapshot?.state] || 'Consultando navegador…') + minutes;
    const busy = this.busy || this.externalBusy || Boolean(snapshot?.busy);
    for (const button of document.querySelectorAll('[data-browser-action]')) {
      button.disabled = busy || (button.dataset.browserAction === 'ready' && !this.waiting) || (button.dataset.browserAction === 'close' && (!snapshot || snapshot.state === 'CLOSED'));
    }
    const link = document.querySelector('#browser-viewer');
    let url;
    try { url = new URL(snapshot?.viewerUrl); } catch { /* Link stays hidden until a valid local viewer is available. */ }
    const valid = url && ['http:', 'https:'].includes(url.protocol) && ['localhost','127.0.0.1','[::1]'].includes(url.hostname);
    link.hidden = !valid || snapshot.state === 'CLOSED';
    if (valid) link.href = url.href;
  }
}
