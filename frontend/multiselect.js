const controls = new Map();
const normalize = value => value.normalize('NFD').replace(/\p{M}/gu, '').trim().toLocaleLowerCase('pt-BR');

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

class CheckboxSelect {
  constructor(source) {
    this.source = source;
    this.label = source.labels[0];
    this.name = this.label.textContent.trim();
    this.limit = Number(source.dataset.maxItems || 50);
    this.allowCustom = source.dataset.custom !== 'false';
    this.details = element('details', 'checkbox-select');
    this.summary = element('summary', 'checkbox-select__trigger');
    this.value = element('span', 'checkbox-select__value');
    this.value.id = source.id + '-value';
    this.count = element('span', 'checkbox-select__count');
    const arrow = element('span', 'checkbox-select__arrow', '⌄');
    arrow.setAttribute('aria-hidden', 'true');
    this.summary.setAttribute('aria-labelledby', this.label.id + ' ' + this.value.id);
    if (source.hasAttribute('aria-describedby')) this.summary.setAttribute('aria-describedby', source.getAttribute('aria-describedby'));
    this.summary.append(this.value, this.count, arrow);
    this.panel = element('div', 'checkbox-select__panel');
    this.panel.id = source.id + '-options';
    this.summary.setAttribute('aria-controls', this.panel.id);
    this.search = element('input', 'checkbox-select__search');
    this.search.type = 'search';
    this.search.placeholder = 'Buscar opções…';
    this.search.autocomplete = 'off';
    this.search.setAttribute('aria-label', 'Filtrar opções de ' + this.name);
    this.options = element('div', 'checkbox-select__options');
    this.options.setAttribute('role', 'group');
    this.options.setAttribute('aria-label', 'Opções de ' + this.name);
    this.optionList = element('div', 'checkbox-select__list');
    this.options.append(this.optionList);
    this.empty = element('p', 'checkbox-select__empty', 'Nenhuma opção encontrada.');
    this.feedback = element('p', 'checkbox-select__feedback');
    this.feedback.setAttribute('role', 'status');
    this.feedback.hidden = true;
    this.panel.append(this.search, this.options, this.empty);
    if (this.allowCustom) {
      const customRow = element('div', 'checkbox-select__custom');
      this.custom = element('input');
      this.custom.type = 'text';
      this.custom.maxLength = Number(source.dataset.optionLength || 100);
      this.custom.placeholder = 'Adicionar outra opção';
      this.custom.setAttribute('aria-label', 'Nova opção de ' + this.name);
      const add = element('button', 'checkbox-select__add', 'Adicionar');
      add.type = 'button';
      add.addEventListener('click', () => this.addCustom());
      this.custom.addEventListener('keydown', event => {
        if (event.key === 'Enter') { event.preventDefault(); this.addCustom(); }
      });
      customRow.append(this.custom, add);
      this.panel.append(customRow);
    }
    const actions = element('div', 'checkbox-select__actions');
    const clear = element('button', 'checkbox-select__clear', 'Limpar seleção');
    clear.type = 'button';
    clear.addEventListener('click', () => {
      for (const option of source.options) option.selected = false;
      this.changed();
    });
    const done = element('button', 'checkbox-select__done', 'Concluir');
    done.type = 'button';
    done.addEventListener('click', () => this.close(true));
    actions.append(clear, done);
    this.panel.append(this.feedback, actions);
    this.details.append(this.summary, this.panel);
    source.after(this.details);
    source.hidden = true;
    this.search.addEventListener('input', () => this.filter());
    this.search.addEventListener('keydown', event => {
      if (event.key === 'Enter') event.preventDefault();
    });
    this.details.addEventListener('toggle', () => {
      if (!this.details.open) return;
      for (const control of controls.values()) if (control !== this) control.close();
      this.search.value = '';
      this.feedback.hidden = true;
      this.filter();
      this.position();
      this.search.focus({ preventScroll: true });
    });
    this.details.addEventListener('keydown', event => {
      if (event.key === 'Escape') {
        event.preventDefault(); event.stopPropagation(); this.close(true);
      }
    });
    this.details.addEventListener('focusout', event => {
      if (event.relatedTarget && !this.details.contains(event.relatedTarget)) this.close();
    });
    this.label.addEventListener('click', event => {
      event.preventDefault(); this.details.open = true;
    });
    source.addEventListener('change', () => this.sync());
    source.form?.addEventListener('reset', () => queueMicrotask(() => this.renderOptions()));
    this.renderOptions();
  }

  position() {
    const bounds = this.summary.getBoundingClientRect();
    const height = window.visualViewport?.height || window.innerHeight;
    const viewportTop = window.visualViewport?.offsetTop || 0;
    const sidebar = document.querySelector('.sidebar').getBoundingClientRect();
    const top = Math.max(viewportTop + 12, window.matchMedia('(max-width: 800px)').matches ? sidebar.bottom + 12 : 12);
    const actions = document.querySelector('.form-actions').getBoundingClientRect();
    let bottom = viewportTop + height - 12;
    if (actions.height > 0 && actions.top > top && actions.top < bottom) bottom = actions.top - 8;
    const below = Math.max(0, bottom - bounds.bottom - 8);
    const above = Math.max(0, bounds.top - top - 8);
    const placement = Math.max(above, below) < 240 ? 'sheet' : below < 340 && above > below ? 'above' : 'below';
    this.details.dataset.placement = placement;
    const space = placement === 'sheet' ? height - 24 : placement === 'above' ? above : below;
    this.details.style.setProperty('--checkbox-menu-space', Math.max(140, Math.floor(space)) + 'px');
    this.details.style.setProperty('--checkbox-menu-top', (viewportTop + 12) + 'px');
  }

  close(focus = false) {
    this.details.open = false;
    if (focus) this.summary.focus({ preventScroll: true });
  }

  renderOptions() {
    this.optionList.replaceChildren();
    for (const option of this.source.options) {
      const row = element('label', 'checkbox-select__option');
      row.dataset.search = normalize(option.label);
      const box = element('input');
      box.type = 'checkbox';
      box.value = option.value;
      box.checked = option.selected;
      box.addEventListener('change', () => {
        if (box.checked && this.source.selectedOptions.length >= this.limit) {
          box.checked = false;
          this.tell('Selecione no máximo ' + this.limit + ' opções.');
          return;
        }
        option.selected = box.checked;
        this.changed();
      });
      row.append(box, element('span', '', option.label));
      this.optionList.append(row);
    }
    this.sync();
    this.filter();
  }

  sync() {
    const selected = [...this.source.selectedOptions];
    this.value.textContent = selected.length ? selected.slice(0, 2).map(option => option.label).join(', ') : this.source.dataset.placeholder || 'Selecionar opções';
    this.summary.title = selected.map(option => option.label).join(', ');
    this.count.textContent = selected.length;
    this.count.hidden = selected.length === 0;
    this.details.classList.toggle('has-selection', selected.length > 0);
    const values = new Set(selected.map(option => option.value));
    for (const box of this.optionList.querySelectorAll('input')) box.checked = values.has(box.value);
  }

  changed() {
    this.feedback.hidden = true;
    this.sync();
    this.source.dispatchEvent(new Event('change', { bubbles: true }));
  }

  filter() {
    const query = normalize(this.search.value);
    let visible = 0;
    for (const row of this.optionList.children) {
      row.hidden = !row.dataset.search.includes(query);
      if (!row.hidden) visible++;
    }
    this.empty.hidden = visible > 0;
  }

  tell(text) {
    this.feedback.textContent = text;
    this.feedback.hidden = false;
  }

  addCustom() {
    const value = this.custom.value.trim();
    if (!value) { this.tell('Digite o nome da opção.'); this.custom.focus(); return; }
    let option = [...this.source.options].find(item => normalize(item.value) === normalize(value) || normalize(item.label) === normalize(value));
    if (!option?.selected && this.source.selectedOptions.length >= this.limit) {
      this.tell('Selecione no máximo ' + this.limit + ' opções.'); return;
    }
    if (!option) {
      option = new Option(value, value);
      option.dataset.custom = 'true';
      this.source.add(option);
    }
    option.selected = true;
    this.custom.value = '';
    this.search.value = '';
    this.renderOptions();
    this.changed();
    this.custom.focus();
  }

  setValues(values) {
    // Preserve arbitrary saved values while keeping each candidate's custom options separate.
    for (const option of [...this.source.options]) {
      if (option.dataset.custom) option.remove();
      else option.selected = false;
    }
    for (const value of values) {
      let option = [...this.source.options].find(item => normalize(item.value) === normalize(value));
      if (!option) {
        option = new Option(value, value);
        option.dataset.custom = 'true';
        this.source.add(option);
      }
      option.selected = true;
    }
    this.search.value = '';
    if (this.custom) this.custom.value = '';
    this.feedback.hidden = true;
    this.close();
    this.renderOptions();
  }
}

export function initCheckboxSelects() {
  for (const source of document.querySelectorAll('select[data-checkbox-select]')) controls.set(source, new CheckboxSelect(source));
  document.addEventListener('pointerdown', event => {
    for (const control of controls.values()) if (!control.details.contains(event.target) && event.target !== control.label) control.close();
  });
  const positionOpenMenus = () => {
    for (const control of controls.values()) if (control.details.open) control.position();
  };
  window.addEventListener('resize', positionOpenMenus);
  window.addEventListener('scroll', positionOpenMenus, { passive: true });
  window.visualViewport?.addEventListener('resize', positionOpenMenus);
}

export function setCheckboxValues(source, values) { controls.get(source)?.setValues(values); }
export function resetCheckboxSelects(form) {
  for (const [source, control] of controls) if (source.form === form) control.setValues([]);
}
export function closeCheckboxSelects() {
  for (const control of controls.values()) control.close();
}
