// Small helpers used on every page: validation, loading states, confirmations.
document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('form').forEach(function (form) {
    if (form.hasAttribute('data-validate')) form.setAttribute('novalidate', '');
    form.addEventListener('submit', function (event) {
      var message = form.getAttribute('data-confirm');
      if (message && !window.confirm(message)) { event.preventDefault(); return; }
      if (form.hasAttribute('data-validate')) {
        var matchA = form.querySelector('[data-match]');
        if (matchA) {
          var other = form.querySelector(matchA.getAttribute('data-match'));
          matchA.setCustomValidity(other && matchA.value !== other.value ? 'Passwords do not match' : '');
        }
        if (!form.checkValidity()) { event.preventDefault(); form.classList.add('was-validated'); return; }
      }
      var label = form.getAttribute('data-loading');
      if (label) {
        var button = form.querySelector('button[type=submit]');
        if (button) {
          button.dataset.original = button.innerHTML;
          button.innerHTML = '<span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>' + label;
          setTimeout(function () { button.disabled = true; }, 0);
        }
      }
    });
  });
  // Re-enable buttons if the browser restores the page from cache (Back button).
  window.addEventListener('pageshow', function () {
    document.querySelectorAll('button[data-original]').forEach(function (b) {
      b.disabled = false; b.innerHTML = b.dataset.original;
    });
  });
});

// Used by pages that call the server with fetch(): returns the CSRF token.
function csrfToken() {
  var meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute('content') : '';
}
