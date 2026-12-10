export class ProfileWizard {
  constructor(form) {
    this.form = form;
    this.sections = [...form.querySelectorAll(':scope > fieldset.form-section')];
    this.steps = [...document.querySelectorAll('[data-profile-step]')];
    this.current = 0;
    this.dirty = false;
    this.busy = false;
    this.form.noValidate = true;
    this.steps.forEach(button => button.addEventListener('click', () => this.goTo(Number(button.dataset.profileStep))));
    document.querySelector('#profile-next').addEventListener('click', () => this.goTo(this.current + 1));
    document.querySelector('#profile-prev').addEventListener('click', () => this.goTo(this.current - 1));
    const changed = event => {
      if (!event.target.name) return;
      this.dirty = true; this.updateStatus();
    };
    form.addEventListener('input', changed);
    form.addEventListener('change', changed);
    window.addEventListener('beforeunload', event => {
      if (this.dirty) { event.preventDefault(); event.returnValue = ''; }
    });
    this.render();
  }

  render() {
    this.sections.forEach((section, index) => { section.hidden = index !== this.current; });
    this.steps.forEach((button, index) => {
      button.disabled = this.busy;
      button.classList.toggle('is-complete', index < this.current);
      if (index === this.current) button.setAttribute('aria-current', 'step');
      else button.removeAttribute('aria-current');
    });
    document.querySelector('#profile-progress').textContent = 'Etapa ' + (this.current + 1) + ' de ' + this.sections.length;
    document.querySelector('#profile-prev').hidden = this.current === 0;
    document.querySelector('#profile-next').hidden = this.current === this.sections.length - 1;
    const save = document.querySelector('#profile-save');
    save.hidden = this.current !== this.sections.length - 1;
    save.textContent = this.busy ? 'Salvando perfil…' : 'Salvar perfil e continuar →';
    this.updateStatus();
  }

  updateStatus() {
    document.querySelector('#profile-save-status').textContent = this.busy
      ? 'Aguarde enquanto salvamos suas informações.'
      : this.dirty ? 'Você tem alterações ainda não salvas.' : 'Seu perfil é salvo ao concluir as três etapas.';
  }

  show(index, focus = true) {
    this.current = Math.max(0, Math.min(index, this.sections.length - 1));
    this.render();
    if (focus) {
      const legend = this.sections[this.current].querySelector('legend');
      legend.tabIndex = -1;
      legend.focus({ preventScroll: true });
      document.querySelector('#profile-steps').scrollIntoView({ block: 'start' });
    }
  }

  validateStep(index) {
    const invalid = [...this.sections[index].querySelectorAll('input,textarea,select')]
      .find(input => input.willValidate && !input.checkValidity());
    if (!invalid) return true;
    this.show(index);
    for (let parent = invalid.parentElement; parent && parent !== this.form; parent = parent.parentElement) {
      if (parent.tagName === 'DETAILS') parent.open = true;
    }
    invalid.reportValidity();
    return false;
  }

  goTo(index) {
    if (this.busy) return;
    if (index > this.current) {
      for (let step = 0; step < index; step++) if (!this.validateStep(step)) return;
    }
    this.show(index);
  }

  validateAll() {
    for (let step = 0; step < this.sections.length; step++) if (!this.validateStep(step)) return false;
    return true;
  }

  reset() {
    this.dirty = false;
    this.show(0, false);
  }

  setBusy(busy) {
    this.busy = busy;
    this.form.inert = busy;
    this.form.setAttribute('aria-busy', String(busy));
    this.render();
  }

  async confirmDiscard() {
    if (!this.dirty) return true;
    if (this.discardPending) return this.discardPending;
    const dialog = document.querySelector('#discard-dialog');
    dialog.returnValue = 'keep';
    this.discardPending = new Promise(resolve => {
      dialog.addEventListener('close', () => {
        this.discardPending = null;
        resolve(dialog.returnValue === 'discard');
      }, { once: true });
    });
    dialog.showModal();
    return this.discardPending;
  }
}
