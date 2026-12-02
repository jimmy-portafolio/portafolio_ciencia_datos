// Chat flotante + manejador único de acciones (leer, preguntar, buscar).
// Todo el estado vive en la página; no se guarda nada en el navegador salvo un aviso "ya mostré la burbuja".
(function () {
  function el(id) { return document.getElementById(id); }
  function recordar(k, v) { try { if (v === undefined) return sessionStorage.getItem(k); sessionStorage.setItem(k, v); } catch (e) {} return null; }

  var IC = window.InfoChat = {
    abierto: false,
    abrir: function () {
      var w = el('chat-widget'); if (!w) return;
      w.classList.add('abierto'); IC.abierto = true; IC.ocultarBurbuja();
      var f = el('chat-fab'); if (f) f.setAttribute('aria-expanded', 'true');
      setTimeout(function () { var t = w.querySelector('textarea'); if (t) t.focus(); }, 180);
    },
    cerrar: function () {
      var w = el('chat-widget'); if (!w) return;
      w.classList.remove('abierto'); IC.abierto = false;
      var f = el('chat-fab'); if (f) { f.setAttribute('aria-expanded', 'false'); f.focus({ preventScroll: true }); }
    },
    ocultarBurbuja: function () { var b = el('chat-burbuja'); if (b) b.classList.remove('visible'); },
    enviar: function (texto) {
      IC.abrir();
      if (window.Shiny && Shiny.setInputValue) Shiny.setInputValue('enviar_chat', texto, { priority: 'event' });
    }
  };

  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-accion], #chat-fab, #chat-burbuja, #chat-cerrar');
    if (!t) return;
    if (t.id === 'chat-fab' || t.id === 'chat-burbuja') return IC.abrir();
    if (t.id === 'chat-cerrar') return IC.cerrar();
    var a = t.getAttribute('data-accion');
    if (a === 'leer')      Shiny.setInputValue('leer_url', t.getAttribute('data-url'), { priority: 'event' });
    if (a === 'preguntar') IC.enviar(t.getAttribute('data-texto'));
    if (a === 'buscar') {
      var i = el('buscar'); if (!i) return;
      i.value = t.getAttribute('data-texto'); i.dispatchEvent(new Event('input', { bubbles: true }));
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  });

  document.addEventListener('keydown', function (e) {
    var enCampo = /^(input|textarea|select)$/i.test((e.target.tagName || '')) || e.target.isContentEditable;
    if (e.key === 'Escape' && IC.abierto) { IC.cerrar(); }
    else if (e.key === '/' && !enCampo && !e.ctrlKey && !e.metaKey) { e.preventDefault(); IC.abrir(); }
  });

  document.addEventListener('DOMContentLoaded', function () {
    var f = el('chat-fab'); if (f) f.classList.add('pulso');
    // Burbuja de invitación: una sola vez por sesión del navegador
    if (!recordar('infochat_burbuja')) {
      setTimeout(function () {
        if (IC.abierto) return;
        var b = el('chat-burbuja'); if (b) { b.classList.add('visible'); recordar('infochat_burbuja', '1'); }
        setTimeout(IC.ocultarBurbuja, 14000);
      }, 5000);
    }
  });

  $(document).on('shiny:connected', function () {
    // Shiny exige que el manejador reciba exactamente un argumento
    Shiny.addCustomMessageHandler('abrir_chat', function (msg) { IC.abrir(); });
    Shiny.addCustomMessageHandler('pensando', function (msg) { var p = el('chat-pensando'); if (p) p.hidden = !msg.on; });
  });
})();
