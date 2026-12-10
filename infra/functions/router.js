// CloudFront Function, viewer-request, runtime cloudfront-js-2.0.
// "/" redirects to the visitor's language. Directory URLs get index.html,
// because S3 behind origin access control has no index documents.

var LANGS = ['en', 'de'];
var DEFAULT_LANG = 'en';

function pickLanguage(header) {
  if (!header) return DEFAULT_LANG;
  var best = DEFAULT_LANG;
  var bestQ = 0;
  var parts = header.split(',');
  for (var i = 0; i < parts.length; i++) {
    var piece = parts[i].trim().split(';');
    var tag = piece[0].trim().toLowerCase().split('-')[0];
    var q = 1;
    for (var j = 1; j < piece.length; j++) {
      var kv = piece[j].trim().split('=');
      if (kv[0] === 'q') q = parseFloat(kv[1]);
    }
    if (isNaN(q)) q = 0;
    if (LANGS.indexOf(tag) !== -1 && q > bestQ) {
      best = tag;
      bestQ = q;
    }
  }
  return best;
}

function redirect(location) {
  return {
    statusCode: 302,
    statusDescription: 'Found',
    headers: {
      location: { value: location },
      'cache-control': { value: 'no-store' },
      vary: { value: 'Accept-Language' }
    }
  };
}

function handler(event) {
  var request = event.request;
  var uri = request.uri;

  if (uri === '/' || uri === '/index.html') {
    var header = request.headers['accept-language'];
    return redirect('/' + pickLanguage(header ? header.value : '') + '/');
  }

  for (var i = 0; i < LANGS.length; i++) {
    if (uri === '/' + LANGS[i]) return redirect(uri + '/');
  }

  if (uri.endsWith('/')) request.uri = uri + 'index.html';
  return request;
}
