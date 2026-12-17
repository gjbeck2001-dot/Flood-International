(function () {
  var f = document.getElementById('inquiryForm');
  if (!f) return;
  var done = document.getElementById('inquiryDone');
  var msg = f.querySelector('.form-msg');
  var btn = f.querySelector('button[type=submit]');
  var q = new URLSearchParams(location.search);
  btn.disabled = false;
  f.addEventListener('submit', function (e) {
    e.preventDefault();
    var d = Object.fromEntries(new FormData(f).entries());
    if (!d.name || !d.email || !d.company) { msg.textContent = 'Please fill in your name, email and company.'; return; }
    d.page = location.pathname;
    ['utm_source', 'utm_medium', 'utm_campaign'].forEach(function (k) { if (q.get(k)) d[k] = q.get(k); });
    d.referrer = document.referrer;
    btn.disabled = true; msg.textContent = 'Sending...';
    fetch('/api/inquiry', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (x) {
        if (x.j && x.j.pending) { msg.textContent = x.j.message; }
        else if (x.ok) { f.reset(); f.hidden = true; done.hidden = false; done.focus(); }
        else { msg.textContent = (x.j && x.j.error) || 'Something went wrong. Email king@floodinternational.com.'; btn.disabled = false; }
      })
      .catch(function () { msg.textContent = 'We could not reach our server. Email king@floodinternational.com.'; btn.disabled = false; });
  });
})();
