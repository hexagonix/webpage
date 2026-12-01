// Terminal da página inicial: digita o comando escolhido e mostra a saída
// guardada no <template> correspondente.

(function () {
  var terminal = document.querySelector(".hx-terminal");
  if (!terminal) return;

  var tela = terminal.querySelector("pre");
  var botoes = terminal.querySelectorAll("[data-comando]");
  var prompt = '<span class="p">root@Hexagonix#</span> ';
  var calmo = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var rodando = null;

  function executar(botao) {
    var comando = botao.getAttribute("data-comando");
    var saida = terminal.querySelector('template[data-saida="' + botao.getAttribute("data-alvo") + '"]').innerHTML;
    var base = tela.innerHTML.replace(/<span class="cursor"[^>]*><\/span>$/, "");
    var i = 0;

    clearTimeout(rodando);
    botoes.forEach(function (b) { b.setAttribute("aria-pressed", b === botao ? "true" : "false"); });

    function digitar() {
      tela.innerHTML = base + comando.slice(0, i) + '<span class="cursor"></span>';
      if (i++ < comando.length) {
        rodando = setTimeout(digitar, calmo ? 0 : 45);
        return;
      }
      tela.innerHTML = base + comando + "\n" + saida + prompt + '<span class="cursor"></span>';
      tela.scrollTop = tela.scrollHeight;
    }
    digitar();
  }

  botoes.forEach(function (botao) {
    botao.hidden = false;
    botao.addEventListener("click", function () { executar(botao); });
  });
  terminal.querySelector(".comandos").hidden = false;
})();
