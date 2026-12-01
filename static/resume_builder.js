// Resume builder: add/remove sections dynamically and ask the server for AI wording help.
(function () {
  var initial = JSON.parse(document.getElementById('init-data').textContent);
  var sections = {
    education:  { box: 'edu-list',    tpl: 'tpl-edu',    key: 'education' },
    projects:   { box: 'proj-list',   tpl: 'tpl-proj',   key: 'projects' },
    internships:{ box: 'intern-list', tpl: 'tpl-intern', key: 'internships' },
    experience: { box: 'exp-list',    tpl: 'tpl-exp',    key: 'experience' },
    certs:      { box: 'cert-list',   tpl: 'tpl-cert',   key: 'certifications' }
  };

  function updateEmpty(name) {
    var box = document.getElementById(sections[name].box);
    var hint = box.parentElement.querySelector('.empty-hint');
    if (hint) hint.classList.toggle('d-none', box.children.length > 0);
  }

  function addRow(name, values) {
    var cfg = sections[name];
    var node = document.getElementById(cfg.tpl).content.firstElementChild.cloneNode(true);
    Object.keys(values || {}).forEach(function (field) {
      var input = node.querySelector('[data-field="' + field + '"]');
      if (input) input.value = values[field];
    });
    document.getElementById(cfg.box).appendChild(node);
    updateEmpty(name);
  }

  document.addEventListener('click', function (event) {
    var add = event.target.closest('[data-add]');
    if (add) { addRow(add.getAttribute('data-add'), {}); return; }
    var remove = event.target.closest('[data-remove]');
    if (remove) {
      var entry = remove.closest('.entry');
      var list = entry.parentElement;
      entry.remove();
      Object.keys(sections).forEach(updateEmpty);
      return;
    }
    var ai = event.target.closest('[data-ai]');
    if (ai) { improve(ai); return; }
    var undo = event.target.closest('[data-undo]');
    if (undo) {
      var area = undo.closest('.ai-wrap').querySelector('textarea');
      area.value = undo.dataset.prev || '';
      undo.classList.add('d-none');
    }
    if (event.target.closest('#improve-all')) { improveAll(); }
  });

  function context() {
    var firstEdu = document.querySelector('#edu-list .entry');
    var get = function (root, f) { var el = root && root.querySelector('[data-field="' + f + '"]'); return el ? el.value.trim() : ''; };
    var degree = get(firstEdu, 'degree'), field = get(firstEdu, 'field_of_study');
    return {
      degree: (degree + (field ? ' in ' + field : '')).trim(),
      institution: get(firstEdu, 'institution'),
      skills: document.getElementById('technical_skills').value.split(',').map(function (s) { return s.trim(); }).filter(Boolean),
      projects: Array.prototype.map.call(document.querySelectorAll('#proj-list [data-field="title"]'), function (i) { return i.value.trim(); }).filter(Boolean)
    };
  }

  function improve(button) {
    var wrap = button.closest('.ai-wrap');
    var area = wrap.querySelector('textarea');
    var note = wrap.querySelector('.ai-note');
    var undo = wrap.querySelector('[data-undo]');
    var section = button.getAttribute('data-ai');
    var original = button.innerHTML;
    button.disabled = true;
    button.innerHTML = '<span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>Working';
    note.textContent = '';
    return fetch(window.AI_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify({ section: section, text: area.value, context: context() })
    }).then(function (res) { return res.json().then(function (body) { return { ok: res.ok, body: body }; }); })
      .then(function (r) {
        if (!r.ok) { note.textContent = r.body.error || 'Could not improve this text.'; note.className = 'ai-note text-danger'; return; }
        undo.dataset.prev = area.value;
        area.value = r.body.improved;
        undo.classList.remove('d-none');
        note.className = 'ai-note';
        note.textContent = (r.body.source === 'ai' ? 'Improved by AI' : 'Improved with built-in rules') + '. Review and edit before saving.';
      })
      .catch(function () { note.textContent = 'Network error. Please try again.'; note.className = 'ai-note text-danger'; })
      .finally(function () { button.disabled = false; button.innerHTML = original; });
  }

  function improveAll() {
    var buttons = Array.prototype.slice.call(document.querySelectorAll('[data-ai]')).filter(function (b) {
      return b.closest('.ai-wrap').querySelector('textarea').value.trim() !== '';
    });
    buttons.reduce(function (chain, b) { return chain.then(function () { return improve(b); }); }, Promise.resolve());
  }

  Object.keys(sections).forEach(function (name) {
    (initial[sections[name].key] || []).forEach(function (row) { addRow(name, row); });
    updateEmpty(name);
  });
})();
